import copy
import dataclasses
import datetime as _dt
from typing import Dict
from .config_store import (
    ConfigStore, PityConfig, PityDef, GainRule, DayOverride,
    TargetCardEntry, CardDefEntry, BannerEntry, BannerPoolEntry,
    LifecycleRuleEntry, MilestoneConfig, MilestoneDef,   # P58（ISSUE-005/306）：里程碑透传
    SelectVoucherDef,   # P78（ISSUE-130）：截断透传 select_vouchers
)

# P61：秒/天换算——截断后时间窗口以秒写入 store.banner（与 config_store/config_toml 同口径）
DAY = 86400


class RetreatConfigBuilder:
    @staticmethod
    def build(
        original_store: ConfigStore,
        from_pool_id: str,
        initial_resources: Dict[str, float],
        pity_counter_init: Dict[str, int],
    ) -> ConfigStore:
        # P72 ISSUE-129：falsy 守卫——from_pool_id=None/''（起始池「(从头开始)」或调用方未传）
        # 时统一走 ValueError，避免下方 `'.' not in from_pool_id` 对 None 裸抛 TypeError；
        # 错误消息与 L40 既有「Pool ... not found in config」统一
        if not from_pool_id:
            raise ValueError(f"Pool '{from_pool_id}' not found in config")
        from_pool = None
        for p in original_store.pools:
            if p.pool_id == from_pool_id:
                from_pool = p
                break
        if from_pool is None and '.' not in from_pool_id:
            # P61（ISSUE-101）兜底：展平视图 pool_id 为全限定键 {banner_id}.main，
            # 兼容调用方传裸 banner id 的场景
            for p in original_store.pools:
                if p.pool_id.split('.')[0] == from_pool_id:
                    from_pool = p
                    break

        if from_pool is None:
            raise ValueError(f"Pool '{from_pool_id}' not found in config")

        # P61（ISSUE-333）：end_day=None（永久 Banner）时按永久池语义回退 start_day + 21。
        # 2026-11-02（复核 5.29-4 #7）：此前用 `end_day > 0` 判永久，把 0 当成「未设置」，
        # 但 0 是合法时刻（第 0 天结束）；改为只认 None。
        offset_day = (from_pool.end_day
                      if from_pool.end_day is not None
                      else (from_pool.start_day + 21))

        truncated = ConfigStore()

        # Phase 2: 复制原始 sim_start_date 并偏移 offset_day 天
        original_start_str = getattr(original_store, 'sim_start_date', None)
        if not original_start_str:
            original_start = _dt.date.today()
        else:
            try:
                original_start = _dt.date.fromisoformat(original_start_str)
            except (ValueError, TypeError):
                original_start = _dt.date.today()
        truncated_start = original_start + _dt.timedelta(days=offset_day)
        truncated.sim_start_date = truncated_start.isoformat()

        # P61（2026-08-04 修复 D3/D4）：遍历 store.banner.banners 保持多池结构——
        # 不遍历展平视图（否则多池 banner 拆出重复 id，GachaService 构造桥 dict 收纳
        # 后者覆盖前者、丢池）；同时复制原 banner 的 lifecycle 规则（D4）。
        truncated.banner.banners = []
        for b in original_store.banner.banners:
            # 2026-11-02（复核 5.29-4 #9）：按秒精确平移，不做整日 floor。
            # 此前 `available_from // DAY` 丢精度（如 63.5 天被平移成 63.0，窗口提前 0.5 天）。
            _from = b.available_from if b.available_from is not None else 0.0
            # 2026-11-02（用户裁决 3A）：只丢弃「在截断点之前就已结束」的 banner。
            # 跨截断点仍开放的长驻池保留（起始日夹到截断点 = 相对 0），否则退路分析会把
            # 「目标卡只能在长驻池抽到」的场景误判不可达。P91 重构后本截断逻辑可能整体重做。
            if b.available_until is not None and b.available_until <= offset_day * DAY:
                continue
            if _from < offset_day * DAY:
                _from = offset_day * DAY
            pools = [
                BannerPoolEntry(
                    id=p.id,
                    cost=p.cost,
                    batch_size=p.batch_size,
                    excludes_all_pity=p.excludes_all_pity,
                    max_draws=p.max_draws,
                    exchange_card_id=p.exchange_card_id,
                    epitomizable_cards=list(p.epitomizable_cards),
                    rewards=[
                        {
                            'card_id': d.get('card_id', ''),
                            'probability': d.get('probability', 0),
                            'rarity': d.get('rarity', 'R'),
                            'featured': d.get('featured', False),
                            **({'resources_gained': dict(d.get('resources_gained', {}))}
                               if d.get('resources_gained') else {}),
                        }
                        for d in p.rewards
                    ],
                )
                for p in b.pools
            ]
            # D4：复制 lifecycle 规则（截断配置的 switch_to/exhaust 转换不丢失）。
            # D3（2026-08-04）：time_window 条件 at 为绝对秒时刻，随窗口整体 -offset_day
            # 偏移（保持相对 banner 开池时机不变）；pool_draws 等抽数条件 at 是计数、原样复制。
            lifecycle = [
                LifecycleRuleEntry(
                    condition=lc.condition, pool=lc.pool,
                    at=(lc.at - offset_day * DAY) if lc.condition == 'time_window' else lc.at,
                    match=lc.match, action=lc.action, target=lc.target,
                )
                for lc in (b.lifecycle or [])
            ]
            truncated.banner.banners.append(BannerEntry(
                id=b.id,
                name=b.name,
                enabled=b.enabled,
                max_draws=b.max_draws,  # 复审查发现：banner 级抽数上限（新手池自动 exhaust）不丢失
                available_from=_from - offset_day * DAY,
                available_until=(b.available_until - offset_day * DAY
                                 if b.available_until is not None else None),
                pools=pools,
                lifecycle=lifecycle,
            ))

        # P55：PityDef 扁平化——浅拷贝（dataclass 字段不可变）
        # P64 S4b（AUDIT-BREAK-1）：原为逐字段显式列举（曾漏拷 selected_card_init，
        # 即 ISSUE-132），现由 `dataclasses.fields(PityDef)` 驱动，新增字段自动带上。
        # 唯一的改写点是 counter_init——per-behavior 覆盖优先于字段原值。
        pities = []
        for pd in original_store.pity.pities:
            # 应用 per-behavior counter_init 覆盖
            custom_init = pity_counter_init.get(pd.name)
            fields_kwargs = {f.name: getattr(pd, f.name) for f in dataclasses.fields(pd)}
            fields_kwargs['counter_init'] = (
                custom_init if custom_init is not None else pd.counter_init)
            pities.append(PityDef(**fields_kwargs))

        # 2026-10-27：per-banner 定轨（pools=["b1.main"]）在 b1 被截掉后会绑定不到任何剩余池，
        # 而 PityEngine 对未绑定保底抛 ConfigError；退避配置里这些保底确实不会执行，故裁掉。
        import fnmatch
        _remaining_keys = [f"{b.id}.{bp.id}"
                           for b in truncated.banner.banners for bp in b.pools]
        _kept = []
        for pd in pities:
            _pats = getattr(pd, 'pools', ('*',)) or ('*',)
            if tuple(_pats) == ('*',) or any(
                    fnmatch.fnmatch(k, p) for k in _remaining_keys for p in _pats):
                _kept.append(pd)
        pities = _kept

        # 2026-10-27（B 面 F3）：级联裁掉 depends_on 指向已裁保底的条目——否则 PityEngine
        # 的激活图构造会因「引用了不存在的 behavior」直接 ConfigError，退路搜索不可用。
        # 只对「原本存在但被裁掉」的依赖级联裁剪；指向从未存在的名字保持原样（由引擎报错，
        # 与原行为一致，避免把非法配置静默修好）。
        _original_names = {pd.name for pd in original_store.pity.pities}
        _names = {pd.name for pd in pities}
        _changed = True
        while _changed:
            _changed = False
            _keep2 = []
            for pd in pities:
                _dep = getattr(pd, 'depends_on', None)
                if _dep and _dep in _original_names and _dep not in _names:
                    _changed = True
                    continue
                _keep2.append(pd)
            pities = _keep2
            _names = {p.name for p in pities}

        truncated.pity = PityConfig(
            enabled=original_store.pity.enabled,
            pities=pities,
        )

        truncated.initial_resources = dict(initial_resources)

        truncated.gain_rules = [
            GainRule(
                rule_type=gr.rule_type,
                param=gr.param,
                gains=dict(gr.gains),
            )
            for gr in original_store.gain_rules
        ]

        truncated.day_overrides = []
        for dor in original_store.day_overrides:
            new_day = dor.day - offset_day
            if new_day >= 0:
                truncated.day_overrides.append(DayOverride(
                    day=new_day,
                    gains=dict(dor.gains),
                ))

        truncated.target_cards = [
            TargetCardEntry(
                card_id=tc.card_id,
                quantity=tc.quantity,
                pool_ids=list(tc.pool_ids),
            )
            for tc in original_store.target_cards
        ]

        truncated.card_defs = [
            CardDefEntry(
                card_id=cd.card_id,
                name=cd.name,
                rarity=cd.rarity,
                pools=list(cd.pools),
                initial_count=cd.initial_count,
                tags=dict(cd.tags),
                list_tags={k: list(v) for k, v in cd.list_tags.items()},
                overflow_bands=list(cd.overflow_bands) if cd.overflow_bands is not None else None,  # P58（ISSUE-306）：截断模式赠卡溢出不丢失
            )
            for cd in original_store.card_defs
        ]

        truncated.resource_defs = dict(original_store.resource_defs)
        truncated.strategy_key = original_store.strategy_key
        # 2026-10-28（排查 B5/B2）：策略参数与停止条件也要复制——此前截断 store 恒为空，
        # 方案搜索 st=run_batch_parallel 时会被空 dict 覆盖，fixed_count 的 count 回落 100。
        truncated.strategy_params = dict(original_store.strategy_params)
        truncated.stop_condition = (copy.deepcopy(original_store.stop_condition)
                                    if original_store.stop_condition is not None else None)
        truncated.auto_wait = original_store.auto_wait

        # P58（REVIEW-R1-FIX: ISSUE-005 + ISSUE-306）：截断模式透传 milestone + 溢出数据——
        # 否则截断分支（from_pool_id 指定）truncated_store 恒空 milestone，与完整时间线分支
        # （含 milestone）GDR/最少资源/Pareto 搜索结果不一致；空 card_overflow_map 下赠卡溢出
        # 资源不触发，「截断与完整模式一致」验收项不成立。
        truncated.milestone = MilestoneConfig(
            enabled=original_store.milestone.enabled,
            milestones=[
                MilestoneDef(
                    name=m.name, threshold=m.threshold, repeat=m.repeat,
                    max_triggers=m.max_triggers, bonus_reward=dict(m.bonus_reward),
                    banner=m.banner,
                    # P78（ISSUE-107 全量透传纪律）：截断分支重建须携带新字段——
                    # 否则「最少资源/Pareto 搜索」走截断分支时里程碑退化为空交替+零偏移，
                    # 与完整时间线分支结果不一致。
                    alternate_rewards=[dict(a) for a in m.alternate_rewards],
                    offset=m.offset,
                )
                for m in original_store.milestone.milestones
            ],
        )
        # P78（ISSUE-130）：截断 store 复制 select_vouchers——截断与完整分支查询层一致
        truncated.select_vouchers = [
            SelectVoucherDef(voucher=sv.voucher, cards=list(sv.cards))
            for sv in original_store.select_vouchers
        ]
        truncated.card_overflow_map = dict(original_store.card_overflow_map)
        truncated.rarity_defaults = dict(original_store.rarity_defaults)
        # P64 S4-2 审查 important：`rarity_rank` 必须一并复制。截断路径不过 TOML
        # 往返（`RetreatSearch._build_env` 直接把它喂 `SimulationEnvBuilder`），故
        # 此前 `ConfigStore()` 的空表会一路带到引擎；旧 `SoftStepBehavior` 从 dist
        # 键推导量来源、不依赖本表，新 `SoftModifier` 的 `_lower_rarities` 依赖它，
        # 空表下 `pool == 0` 直接返回恒等，即**软保底静默失效**（退避点/最少资源
        # 搜索会低估保底效果、高估资源需求，且不报错）。实测 `from_pool_id='pool_c1'`
        # 端到端：修复前 `before_draw` 分布等于原始分布，修复后与旧类逐字段一致。
        truncated.rarity_rank = dict(original_store.rarity_rank)

        # 2026-10-28（全系统排查 B2）：`resource_lifecycle` 也必须复制——P77 字段晚于本
        # 构造器加入，此前截断 store 恒为空表，退路搜索/脆弱性生成配置里所有到期转换/清零
        # 静默失效。`expire_at` 是绝对秒，截断后按 offset_day 平移；`expire_with_banner`
        # 跟随保留 banner 的 available_until（已同批平移），不重复平移。
        from .resource_lifecycle import ResourceLifecycle, ResourceLifecycleConfig
        truncated.resource_lifecycle = ResourceLifecycleConfig(
            enabled=original_store.resource_lifecycle.enabled,
            rules=[
                ResourceLifecycle(
                    resource_id=r.resource_id,
                    expire_at=((r.expire_at - offset_day * DAY)
                               if r.expire_at is not None else None),
                    expire_with_banner=r.expire_with_banner,
                    on_expire=dict(r.on_expire) if r.on_expire else None,
                )
                for r in original_store.resource_lifecycle.rules
            ],
        )

        return truncated
