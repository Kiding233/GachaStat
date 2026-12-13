"""TOML 配置文件读写——替代旧 config_io.py + pool_config.py 的 txt 解析器。

P61（Ph4）：池子配置段已从旧 [[pools]]（含 distribution_template/bindings 模板引用）
一次性迁移为 [[banner]]（D3/D4 裁决，无兼容双路径）。分布模板系统已移除
（§3.10.6）——模板在迁移时展开为内联 [[banner.pool.reward]]。
"""

import copy as _copy
import dataclasses as _dataclasses
import datetime as _dt
import warnings
from typing import Dict, List, Optional

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

from .stop_condition import (   # P79：同轴条件的阈值参数键 + 形态问题检查（单一真相源）
    COAXIAL_THRESHOLD_KEYS,
    stop_condition_shape_issues,
)
from .pity_primitives import TARGETED_TYPES
from .config_store import (
    BannerEntry,
    BannerPoolEntry,
    CardDefEntry,
    CardWeightEntry,
    ConfigError,
    ConfigStore,
    DayOverride,
    GainRule,
    LifecycleRuleEntry,
    MilestoneConfig,
    MilestoneDef,
    PityConfig,
    PityDef,
    SelectVoucherDef,   # ← P78
    TargetCardEntry,
)
from .overflow import OverflowBand, expand_sugar_to_bands

# P61：秒/天换算——Banner 时间窗口（秒）与 TOML start_day/end_day（天）在解析/保存边界换算
DAY = 86400

# ══════════════════════════════════════════════════════════════════
# 公开接口
# ══════════════════════════════════════════════════════════════════


def load_toml(path: str, store: Optional[ConfigStore] = None) -> ConfigStore:
    """从 TOML 文件加载配置。

    Args:
        path: config.toml 文件路径。
        store: 可选——已有 ConfigStore 实例（调用 clear() 后重新填充）。
               传入 None 则创建新实例。

    Returns:
        填充后的 ConfigStore。

    Raises:
        ConfigError: 配置非法（各 `_build_*` 校验）。**P64 S4c：失败时传入的
            store 逐字段回滚到调用前状态**（原实现是半装：已构建的段落留下、
            未构建的段落已清空，banner 8→0 / pity 1→0 实测可复现）。

    **两条边界（S4c 审查 low）**：① 快照走 `copy.deepcopy(store)`，要求 store 的字段
    取值全部可深拷贝（现状成立：取值均来自 TOML / GUI 基本类型）。将来若有字段持不可
    深拷贝的对象（如 module），本函数会在 `clear()` **之前**以 `TypeError` 失败，此时
    store 未被改动、异常直接冒泡。② 回滚只保证**字段内容**与加载前一致，**不保证**
    调用前取到的可变容器别名的身份与内容（回滚赋的是快照的深拷贝）。
    """
    if store is None:
        store = ConfigStore()
        _snapshot = None
    else:
        # P64 S4c：失败原子性——先留快照，任一步抛错即整体回滚
        # （`_restore_config_store()`）。原实现是先 `store.clear()`
        # 再逐段构建，中途抛错即停在半装状态。
        _snapshot = _copy.deepcopy(store)
        store.clear()

    try:
        _fill_store_from_toml(path, store)
    except BaseException:
        if _snapshot is not None:
            _restore_config_store(store, _snapshot)
        raise
    return store


def _fill_store_from_toml(path: str, store: ConfigStore) -> None:
    """`load_toml` 的填充主体（P64 S4c 自 `load_toml` 原样抽出，无独立调用者）。

    抽出只为让 `load_toml` 能把「打开文件 → 各段构建 → 校验」整体包进
    try/except：填充全程在**传入的 store 上原地进行**（各 `_build_*` 直接
    追加/覆盖字段，且依赖 `load_toml` 已 `clear()`），中途抛错即半装，
    故必须整体回滚而不是局部补偿。
    """
    with open(path, 'rb') as f:
        data = tomllib.load(f)

    # P60：稀有度层级解析（必须在 _build_pity 之前——§0.1 AUDIT-BREAK-1）
    store._parse_rarities(data)

    # 各段构建
    _build_resources(data, store)
    _build_cards(data, store)
    _build_select_voucher(data, store)   # P78：[[select_voucher]] 自选券候选集段（ISSUE-129——须在 _build_resources L65 之后、_build_cards L66 之后：voucher id setdefault 补全需 resource_defs 就绪、候选卡校验需 card_defs 就绪）
    _build_gain_rules(data, store)
    _build_day_overrides(data, store)
    _build_pity(data, store)        # 依赖 rarity_rank 完成 scope 校验
    _build_milestone(data, store)   # P58：[[milestone]] 累抽奖励段（依赖 card_defs 做引用校验）
    _build_targets(data, store)
    _build_weights(data, store)

    # P69：策略段
    _build_strategy(data, store)

    # Banner 段（[[banner]] + [[banner.pool]] + [[banner.lifecycle]]）
    _build_banners(data, store)

    # P61（ISSUE-004）：旧 [[pools]] 段残留检测——解析器只认 [[banner]]，
    # 残留段不解析。banner 为空且检测到残留时显式警告，避免静默 end_time=0/模拟 0 抽。
    if data.get('pools') and not store.banner.banners:
        warnings.warn(
            "检测到旧 [[pools]] 段（已弃用）——当前解析出 0 个 Banner。"
            "请将配置一次性迁移为 [[banner]] 格式（P61），否则模拟将无池可抽。"
        )

    # 回填 card_defs.pools：从池子分布逆向推导每张卡属于哪些池子
    _backfill_card_pools(store)

    # 2026-10-27：定轨目标合法性（selected_card_init 必须是绑定池 scope 内的 featured 卡）
    _validate_selected_card_init(store)

    # 2026-10-27：定轨保底跨多 banner 的配置纪律提示（命定值跨期不继承，官方 :206）
    _warn_targeted_cross_banner(store)

    # P63：解析稀有度默认溢出规则（键名统一 .lower()）
    _build_rarity_defaults(data, store)

    # P63：构建 card_overflow_map（必须在 _build_cards 和 _build_rarity_defaults 之后）
    _build_card_overflow_map(store)

    # P77：资源生命周期段（须在 _build_banners/_normalize_permanent_banners 之后，依赖永久池标记）
    _build_resource_lifecycle(data, store)

    # P79：[stop_condition] 段（须在 _build_banners/_normalize_permanent_banners 之后，依赖永久池标记）
    # ——解析期校验（死规则 / 语义陷阱 / 同轴阈值 / 非白名单值）同样依赖归一化后的
    # end_time，故一并落在本调用点之后，不得按 TOML 段序前移。
    _build_stop_condition(data, store)
    _validate_stop_condition_config(data, store)


def _restore_config_store(store: ConfigStore, snapshot: ConfigStore) -> None:
    """把 `snapshot` 的全部字段写回 `store`（P64 S4c：`load_toml` 失败回滚）。

    逐字段**现取**（`dataclasses.fields`）而非手写清单：手写清单漏一项即静默
    留下半装状态，而 `ConfigStore` 自 P58 起已多次加字段（P60/P63/P77/P78/P79）
    且以后还会加。写回的是 `load_toml` 开头那份深拷贝的字段值，故回滚后
    「与加载前逐字段相同」是构造上的直接结果，不依赖逐字段比对。

    原地赋值而非返回新对象：调用方（GUI 的 `self._store`、webui 的
    `self._store`）持有的是同一个 ConfigStore 引用，换对象等于没修。
    """
    for _f in _dataclasses.fields(ConfigStore):
        setattr(store, _f.name, getattr(snapshot, _f.name))


def save_toml(store: ConfigStore, path: str) -> None:
    """将 ConfigStore 保存为 TOML 文件。

    P61（Ph4）：池子段以 [[banner]] 格式写出（见 _save_banners）。分布模板系统
    已移除（§3.10.6）——rewards 一律内联，不写 [[distribution_templates]]。
    """
    import tomli_w

    data: dict = {}

    # resources
    data['resources'] = {
        'defs': dict(store.resource_defs),
        'initial': dict(store.initial_resources),
        # P85 I2（2026-10-01）：模拟起始日期（day=0 对应的日历日）。它只影响
        # monthly_day / weekly / monthly_week 这类按**日历**展开的收入规则，但会改变
        # 模拟结果，故属配置身份的一部分，必须落盘（此前完全不读写，GUI 那个控件改了存不住）。
        # **总是写**：写盘这一刻把当天固化成显式值——存过一次的配置，之后哪天跑都是同一天，
        # 「同配置同种子跨天结果不同」这件事由此收口（缺省语义仍是 ConfigStore 的当天）。
        'sim_start_date': str(getattr(store, 'sim_start_date', '') or _dt.date.today().isoformat()),
    }

    # gain_rules
    if store.gain_rules:
        data['resources']['gain_rules'] = [
            {'type': r.rule_type, 'param': r.param, 'gains': dict(r.gains)}
            for r in store.gain_rules
        ]

    # day_overrides
    if store.day_overrides:
        data['resources']['day_overrides'] = [
            {'day': d.day, 'gains': dict(d.gains)}
            for d in store.day_overrides
        ]

    # cards（P65：段名 [[card]]，字段 card_id）
    data['card'] = []
    for c in store.card_defs:
        entry = {
            'card_id': c.card_id,
            'name': c.name,
            'rarity': c.rarity,
            'initial_count': c.initial_count,
        }
        if c.tags:
            filtered = {k: v for k, v in c.tags.items() if v}
            if filtered:
                entry['tags'] = filtered
        if c.list_tags:
            lt = {k: v for k, v in c.list_tags.items() if v}
            if lt:
                entry['list_tags'] = lt
        # P63：卡片溢出分段表——统一写 bands 数组（与内部表示一致、round-trip 无损）
        if c.overflow_bands:
            entry['overflow_bands'] = [
                {
                    'range': [b.min, 'inf' if b.max is None else b.max],
                    'resources': dict(b.resources),
                }
                for b in c.overflow_bands
            ]
        data['card'].append(entry)

    # P61：Banner 段（[[banner]] + [[banner.pool]] + [[banner.pool.reward]] + [[banner.lifecycle]]）
    _save_banners(store, data)

    # P77：资源生命周期段（两档条件写键）
    _save_resource_lifecycle(store, data)

    # P79：[stop_condition] 段（空树省略段）
    _save_stop_condition(store, data)

    # pity（P55 扁平化格式）
    # 2026-10-28（E 面 F1）：enabled 用显式顶层键表达，关闭时**仍写出定义**——
    # 此前「关闭即省略整段」，保存一次就把全部保底定义永久删掉。
    if store.pity.pities:
        data['pity'] = [_pitydef_to_toml(p) for p in store.pity.pities]
    if not store.pity.enabled:
        data['pity_enabled'] = False

    # milestone（P58：[[milestone]] 累抽奖励段——独立于保底体系）
    if store.milestone.enabled and store.milestone.milestones:
        data['milestone'] = []
        for m in store.milestone.milestones:
            entry = {
                'name': m.name,
                'threshold': m.threshold,
                'repeat': m.repeat,
                'max_triggers': m.max_triggers,
                'banner': m.banner,
                'bonus_reward': m.bonus_reward,
            }
            # P78 条件写键纪律（ISSUE-113）——空列表/零偏移省略键：
            # 显式空 alternate_rewards=[]/offset=0 写出会在下次 load_toml 命中
            # ISSUE-112 规则 1/ISSUE-007 抛 ConfigError（GUI 保存→重载断裂）。
            if m.alternate_rewards:
                entry['alternate_rewards'] = m.alternate_rewards
            if m.offset:
                entry['offset'] = m.offset
            data['milestone'].append(entry)

    # select_voucher（P78：[[select_voucher]] 自选券候选集段——独立 gate，ISSUE-118：
    # 与 milestone 的 enabled-and-milestones gate 无关，防 milestone 禁用/为空时段被整体跳过）
    if store.select_vouchers:
        data['select_voucher'] = [
            {'voucher': v.voucher, 'cards': list(v.cards)}
            for v in store.select_vouchers
        ]

    # strategy（P69：key + params 格式）
    if store.strategy_key:
        strategy_entry: dict = {'key': store.strategy_key}
        # 仅写入与默认值不同的参数
        from .strategy import STRATEGY_REGISTRY
        meta = STRATEGY_REGISTRY.get(store.strategy_key)
        if meta and meta.params and store.strategy_params:
            non_default = {}
            for pdesc in meta.params:
                user_val = store.strategy_params.get(pdesc.key)
                if user_val is not None and user_val != pdesc.default:
                    non_default[pdesc.key] = user_val
            if non_default:
                strategy_entry['params'] = non_default
        data['strategy'] = strategy_entry

    # plugins（P69 阶段 4d：持久化禁用状态）
    from .strategy import STRATEGY_REGISTRY as _sr
    disabled_keys = [
        key for key, m in _sr.items()
        if m.disabled and not m.internal
    ]
    if disabled_keys:
        data['plugins'] = {'disabled': disabled_keys}

    # targets
    if store.target_cards:
        data['targets'] = [
            {'card_id': t.card_id, 'quantity': t.quantity,
             'pool_ids': list(t.pool_ids)}
            for t in store.target_cards
        ]

    # weights —— [[weights]] 数组表格式
    if store.card_weights:
        data['weights'] = [
            {'card_id': cid, 'desire': cw.desire_weight,
             'miss_cost': cw.miss_cost_weight, 'card_value': cw.card_value}
            for cid, cw in store.card_weights.items()
        ]

    # rarities —— P60 新增：往返对称（load_toml 已解析 → 写入保证不丢失）
    if store.rarity_rank:
        # rarity_rank 是 name→rank 的反向映射（如 {"SSR": 0, "SR": 1, "R": 2}）
        # 逆转为 ranks 分组格式：[[names_at_rank_0], [names_at_rank_1], ...]
        # dict 分桶替代 range 预分配——消除极端 rank 值的 O(max_rank) 膨胀
        buckets = {}
        for name, rank_idx in store.rarity_rank.items():
            buckets.setdefault(rank_idx, []).append(name)
        ranks = [buckets[r] for r in sorted(buckets)]
        data['rarities'] = {'ranks': ranks}

    # P63：稀有度默认溢出规则——与解析路径双向对称
    if store.rarity_defaults:
        rd_data = {}
        for rarity_key, rd_entry in store.rarity_defaults.items():
            bands = rd_entry.get('overflow_bands', [])
            if bands:
                rd_data[rarity_key] = {
                    'overflow_bands': [
                        {
                            'range': [b.min, 'inf' if b.max is None else b.max],
                            'resources': dict(b.resources),
                        }
                        for b in bands
                    ]
                }
        if rd_data:
            data['rarity_defaults'] = rd_data

    header = (
        '# ============================================================\n'
        '# GachaStat 统一配置文件 —— 由 GachaStat GUI 自动生成\n'
        '# ============================================================\n'
        '# 语法速查：\n'
        '#   key = value          标量（整数/浮点/布尔/字符串）\n'
        '#   [section]            表（字典）—— . 号嵌套子表\n'
        '#   [[array]]            数组表——每个 [[array]] 是数组中的一个元素\n'
        '#   { k = v, k = v }     内联表——写在一行的小字典\n'
        '# ============================================================\n'
        '# 完整格式说明见 GUI 帮助→关于→配置文件指南\n'
        '\n'
    )
    body = tomli_w.dumps(data)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(header)
        f.write(body)


# ══════════════════════════════════════════════════════════════════
# Banner 保存辅助
# ══════════════════════════════════════════════════════════════════


def _save_banners(store: ConfigStore, data: dict) -> None:
    """从 store.banner.banners 写 [[banner]] 段（D3/D4 一次性迁移，无双路径分支）。

    - start_day/end_day（天）由 available_from/until（秒）// DAY 换算（与展平视图同口径）
    - max_draws None 不写；0 保存边界同样归一化为 None（ISSUE-331）
    - rewards 统一内联写 [[banner.pool.reward]]（BannerPoolEntry 无 distribution_template 字段，
      一次性迁移后模板已展开为内联，保存不写 [[distribution_templates]]）
    - lifecycle time_window.at（秒）保存回天（/ DAY，ISSUE-001）
    """
    banners = []
    for b in store.banner.banners:
        b_dict: dict = {'id': b.id, 'name': b.name}
        if not b.enabled:
            b_dict['enabled'] = False
        if b.max_draws is not None:
            b_dict['max_draws'] = b.max_draws
        if b.available_from is not None:
            b_dict['start_day'] = int(b.available_from // DAY)
        if b.available_until is not None:
            b_dict['end_day'] = int(b.available_until // DAY)

        if b.pools:
            pools = []
            for bp in b.pools:
                bp_dict: dict = {'id': bp.id, 'cost': bp.cost}
                if bp.batch_size != 1:
                    bp_dict['batch_size'] = bp.batch_size
                if bp.excludes_all_pity:
                    bp_dict['excludes_all_pity'] = True
                if bp.max_draws is not None:
                    bp_dict['max_draws'] = bp.max_draws
                if bp.exchange_card_id:
                    bp_dict['exchange_card_id'] = bp.exchange_card_id
                if bp.epitomizable_cards:
                    bp_dict['epitomizable_cards'] = list(bp.epitomizable_cards)
                if bp.rewards:
                    bp_dict['reward'] = [
                        {
                            'card_id': r['card_id'],
                            'probability': r['probability'],
                            'rarity': r.get('rarity', 'r'),
                            'featured': r.get('featured', False),
                            **({'resources_gained': dict(r['resources_gained'])}
                               if r.get('resources_gained') else {}),
                        }
                        for r in bp.rewards
                    ]
                pools.append(bp_dict)
            b_dict['pool'] = pools

        if b.lifecycle:
            lifecycle = []
            for lc in b.lifecycle:
                lc_dict: dict = {'condition': lc.condition}
                if lc.pool is not None:
                    lc_dict['pool'] = lc.pool
                lc_dict['at'] = lc.at / DAY if lc.condition == 'time_window' else lc.at
                if lc.match != 'card_id':
                    lc_dict['match'] = lc.match
                if lc.action != 'switch_to':
                    lc_dict['action'] = lc.action
                if lc.target is not None:
                    lc_dict['target'] = lc.target
                lifecycle.append(lc_dict)
            b_dict['lifecycle'] = lifecycle

        banners.append(b_dict)

    data['banner'] = banners


# ══════════════════════════════════════════════════════════════════
# 各段 _build_* helper
# ══════════════════════════════════════════════════════════════════


def _check_pity_format(pity_list: list) -> None:
    """P81 B11：阻断 P55 之前的旧 [[pity]] 写法。

    旧格式自动迁移已于 P81 删除，原因是**该迁移本身产出错误配置**：它把
    ``reset='featured_ssr'`` 原样保留，而新引擎 ``_should_reset`` 只对
    ``'featured'`` 特判、其余值与稀有度字符串比较，该值恒 False，导致迁移
    过来的保底计数器**永不重置**（无报错、无日志）。

    与 P65 的 ``_check_card_format`` 同口径：仅旧格式 → ConfigError 提示手工
    升级；新旧混用 → ConfigError 报告歧义。
    """
    if not pity_list:
        return

    legacy, modern = [], []
    for e in pity_list:
        keys = set(e.keys())
        if ('start' in keys and 'scope' not in keys) or 'func' in keys:
            legacy.append(e)
        else:
            modern.append(e)

    if not legacy:
        return

    names = '、'.join(str(e.get('name', '?')) for e in legacy)
    if modern:
        raise ConfigError(
            f"[[pity]] 段内混用新旧格式：条目「{names}」仍是 P55 之前的写法，"
            f"其余条目已是新格式。请统一改写为新格式（旧格式自动迁移已于 P81 删除）。"
        )
    # 判据两条（二者之一即旧）：① 带 start 但缺 scope；② 含 func。
    # 提示语须与本判据一致——旧稿写「含 start/end/func 等字段」，紧接着又建议
    # 「软保底爬升用 start + end」，把 start/end 同时当旧格式标志与正确写法。
    has_func = any('func' in e for e in legacy)
    func_hint = (
        " 其中含 func 字段的条目：func 自 P55 起不再支持（软保底只有 linear 一种"
        "爬升形态），请删除该字段；需要非线性爬升就直接写 deltas。"
    ) if has_func else ""
    raise ConfigError(
        f"[[pity]] 条目「{names}」使用 P55 之前的旧格式（判据：带 start 却缺 scope，"
        f"或含 func 字段）。已不再支持自动迁移——原迁移会把 reset='featured_ssr' "
        f"原样保留，使保底计数器永不重置。请手工改写为新格式：每条须带 scope；"
        f"type 用 soft_interval / soft_additive / hard 等；软保底爬升用 "
        f"start + end + increment（或直接写 deltas）。{func_hint}"
    )


def _check_card_format(data: dict) -> None:
    """P65：防御性检测——阻断旧格式卡片段，避免静默数据丢失。

    检测旧段名 [[cards]]（复数）和旧字段名 id（应为 card_id）。
    仅旧格式 → ConfigError 提示手动升级。
    新旧并存 → ConfigError 报告歧义。
    """
    has_old = 'cards' in data
    has_new = 'card' in data

    if has_old and not has_new:
        raise ConfigError(
            "检测到旧格式卡片段 [[cards]]。\n"
            "P65 已将卡片段升级为 [[card]] + card_id 字段。\n"
            "请手动升级 config.toml：\n"
            "  1. [[cards]] → [[card]]\n"
            "  2. id → card_id\n"
            "  3. rarity 保留在顶层\n"
            "  4. 其他维度按需移入 [card.tags] 和 [card.list_tags]"
        )
    if has_old and has_new:
        raise ConfigError(
            "config.toml 中同时存在 [[cards]]（旧格式）和 [[card]]（新格式）段。\n"
            "请移除 [[cards]] 段，仅保留 [[card]] 段。"
        )

    # 字段级检测：[[card]] 段中条目含 id 但缺 card_id
    for i, c in enumerate(data.get('card', [])):
        if 'id' in c and 'card_id' not in c:
            raise ConfigError(
                f"[[card]] 第 {i+1} 个条目使用了旧字段名 'id'，应为 'card_id'。\n"
                f"请将所有卡片条目中的 id 改为 card_id。"
            )
        # ISSUE-014: id 和 card_id 同时存在——歧义场景
        if 'id' in c and 'card_id' in c:
            raise ConfigError(
                f"[[card]] 第 {i+1} 个条目同时包含 'id'（旧字段名，值={c['id']}）和 "
                f"'card_id'（新字段名，值={c['card_id']}）。"
                f"请删除 'id' 字段，仅保留 'card_id'。"
            )


def _warn_cross_table_keys(tags: dict, list_tags: dict, card_id: str) -> None:
    """TOML 加载时检测跨表同名 key——[card.tags] 和 [card.list_tags] 中重复的 key。

    检测逻辑：set(tags.keys()) & set(list_tags.keys())，排除空字符串。
    以单值 tags 为准（多值表中冲突 key 不删除，由用户裁决）。
    """
    overlap = set(tags.keys()) & set(list_tags.keys())
    overlap.discard('')
    if overlap:
        warnings.warn(
            f"卡片 '{card_id}' 的 [card.tags] 和 [card.list_tags] 中存在同名 key："
            f"{', '.join(sorted(overlap))}。将以单值标签为准。"
        )


def _build_cards(data: dict, store: ConfigStore) -> None:
    """[[card]] → store.card_defs（P65：新格式）"""
    _check_card_format(data)
    for c in data.get('card', []):
        # ── 顶层字段 ──
        card_id = c['card_id']
        name = c.get('name', card_id)
        rarity = c.get('rarity', 'r')
        ic = c.get('initial_count', 0)

        # ── 标签 ──
        tags = dict(c.get('tags', {}))
        list_tags: Dict[str, List[str]] = {}
        raw_lt = c.get('list_tags', {})
        for k, v in raw_lt.items():
            if isinstance(v, list):
                list_tags[k] = [str(x) for x in v]
            else:
                list_tags[k] = [str(v)]

        # P65：跨表同名 key 检测
        _warn_cross_table_keys(tags, list_tags, card_id)

        # ── P63：卡片溢出规则解析 ──
        overflow_bands = None
        # 高级模式：[[card.overflow_bands]] 数组——与语法糖不共存
        raw_bands = c.get('overflow_bands')
        if raw_bands:
            parsed_bands = _parse_overflow_bands_array(raw_bands)
            if parsed_bands is not None:
                overflow_bands = parsed_bands
        else:
            # 语法糖模式：[card.overflow] 三字段
            overflow_raw = c.get('overflow')
            if overflow_raw:
                first = overflow_raw.get('first_time_bonus')
                nth_raw = overflow_raw.get('nth_time_bonus')
                # 将 TOML 的整数键还原为 int（tomllib 可能保留为 int）
                nth = None
                if nth_raw:
                    nth = {int(k): v for k, v in nth_raw.items()}
                excess = overflow_raw.get('excess_bonus')
                overflow_bands = expand_sugar_to_bands(
                    first_time_bonus=first,
                    nth_time_bonus=nth,
                    excess_bonus=excess,
                )
                if not overflow_bands:
                    overflow_bands = None  # 全部为空 → 无规则

        store.card_defs.append(CardDefEntry(
            card_id=card_id,
            name=name,
            rarity=rarity,
            initial_count=ic,
            tags=tags,
            list_tags=list_tags,
            overflow_bands=overflow_bands,
        ))


def _build_resources(data: dict, store: ConfigStore) -> None:
    """[resources.defs] + [resources.initial] + [resources.sim_start_date]"""
    res = data.get('resources', {})
    store.resource_defs.update(res.get('defs', {}))
    store.initial_resources.update(res.get('initial', {}))

    # P85 I2（2026-10-01）：模拟起始日期。**缺键即保持 ConfigStore 的默认（当天）**——
    # 「模拟从今天开始」是既有裁决，落盘不改变该默认，只是让用户的显式设定能存下来。
    # 非法值**显式告警**而不是静默回退：`_build_resource_gain` 对解析失败的兜底是
    # 「取当天」（batch_simulator.py 的 except 分支），不报的话用户会以为自己的设定生效了。
    raw = res.get('sim_start_date')
    if raw:
        try:
            _dt.date.fromisoformat(str(raw))
        except (ValueError, TypeError):
            msg = (f"[resources].sim_start_date 取值 {raw!r} 不是合法日期（需 YYYY-MM-DD），"
                   f"已回退为当天。")
            store.load_warnings.append(msg)
            warnings.warn(msg)
        else:
            store.sim_start_date = str(raw)


def _build_gain_rules(data: dict, store: ConfigStore) -> None:
    """[[resources.gain_rules]] → store.gain_rules"""
    res = data.get('resources', {})
    for r in res.get('gain_rules', []):
        rule_type = r['type']
        # P81 B8：旧写法把参数嵌在类型串里（如 "every_n_days:3"），该兼容分支已删除。
        # 命中时只告警、不改写——GUI 对未识别的类型统一显示为「每天」，用户无从察觉，
        # 故必须在此报出（口径同 A5/B7：清理 + 让失效可见）。
        if ':' in rule_type:
            msg = (f"[[resources.gain_rules]] 的 type='{rule_type}' 使用 P55 之前的旧写法"
                   f"（参数嵌在类型串中，已不再支持）。请改为 type + param 两个字段；"
                   f"当前该规则在界面上会显示为「每天」，与配置不符。")
            store.load_warnings.append(msg)
            warnings.warn(msg)
        store.gain_rules.append(GainRule(
            rule_type=rule_type,
            param=str(r.get('param', '1')),
            gains=dict(r.get('gains', {})),
        ))


def _build_day_overrides(data: dict, store: ConfigStore) -> None:
    """[[resources.day_overrides]] → store.day_overrides"""
    res = data.get('resources', {})
    for d in res.get('day_overrides', []):
        store.day_overrides.append(DayOverride(
            day=d['day'],
            gains=dict(d.get('gains', {})),
        ))


# G5 排序键 `priority` 的量程（2026-10-27，§五 5.17）：GUI 与解析侧取同一常量。
PRIORITY_MIN = -999
PRIORITY_MAX = 999


def legal_reset_values(rarity_rank_map: dict) -> set:
    """`[[pity]].reset` 的合法取值集合（G16-1 / ISSUE-928）。

    五类：空串（不透传给 `create_behavior` → `_should_reset` 落回
    `reward_rarity == scope` 的兜底分支，即「出 scope 稀有度即重置」）/
    `'featured'`（抽到 featured 卡即重置，**不限定稀有度**——`CounterTracker`
    的 `featured` 分支只看 `is_featured`、无 scope 门控，池内 featured 的 SR 卡
    同样触发）/ `'never'`（永不重置，G16）/
    `'on_effective'`（**仅本抽该保底真的改动了分布时重置**，2026-10-15 用户裁定；
    类型面另有一道硬拒，只有阈值触发型 `hard` / `hard_exclude_owned_*` 可用，
    见 `core/pity.py` 的 `create_behavior`）/
    **稀有度名**（即 `[rarities].ranks` 的键）。

    参数 `rarity_rank_map` 须为**小写归一**后的 `{稀有度名: rank}`（与
    `_build_pity` 内的同名局部变量一致；`store.rarity_rank` 的键是大写，
    调用点统一 `.lower()` 后传入）。

    **取值集合随 map 浮动**，且该 map 在上方 `scope` 校验与 `reset` 校验中
    **形态不完全对称**（2026-10-10 实测界定）：

    - `scope` 校验带 `if rarity_rank_map and ...` 守卫——map 为空时整条跳过；
    - `reset` 无此守卫——map 为空时集合收缩为前四类，`reset='ssr'` 亦被拒。

    不对称的**可达性有限**：TOML 路径下 `ConfigStore._parse_rarities()` 在
    缺 `[rarities]` 段时补默认三级（`[["SSR"], ["SR"], ["R"]]`），故 map
    不可能为空；空 map 只手构 `ConfigStore()`（字段默认 `{}`）或
    `ConfigStore.clear()` 之后可达，而这两条路径都不经过 `_build_pity`。
    保留不对称是有意的：scope 缺 map 时无从校验、只能跳过；reset 即使缺 map
    也仍能校验前四类，收紧一侧不致放行拼写错误（`'nevr'` 在任何配置下都被拒）。

    **本函数是取值面、不是类型面**：`'on_effective'` 对全部 type 都是「合法取值」，
    「哪些 type 真正可用」由 `create_behavior` 的类型级硬拒把关（与 `on_effective`
    的 type 白名单同形：取值白名单与类型白名单是两道互补的防线，不合并）。

    **调用点与测试共用本函数**，避免白名单在两处各写一份（曾在
    `tests/gui/test_config_panel_pity.py` 复制过一份常量）。
    """
    return {'', 'featured', 'never', 'on_effective'} | set(rarity_rank_map)


# ══════════════════════════════════════════════════════════════════
# P64 S4c：`[[pity]]` 的 TOML 键契约（**全篇唯一契约源**）
# ══════════════════════════════════════════════════════════════════
# 读侧 `_build_pity` 对未声明键是**静默忽略**（`p.get(...)` 取不到即落默认值），
# 写侧 `_pitydef_to_toml` 是条件式逐字段书写——两者叠加的后果是：键名笔误
# （如 `max_tirggers`）与「该类型根本不消费的键」（如 `soft_step` 写 `end`）
# 都**零信号地**改变配置语义。故此处建表，`_build_pity` 按表硬拒、
# `_pitydef_to_toml` 按表过滤产出。
#
# **白名单不得改取 `BEHAVIOR_REGISTRY[btype]['params']`**（2026-10-10 实测确认）：
# 那是 GUI 控件声明面，比真键契约**窄**——`rotating_soft` 缺 `end`、
# `rotating_cr` 缺 `cr_state_probs`、四个 init 键与 `reset` / `pools` /
# `lifecycle` / `target_featured` 均不在其中，照抄会把合法键报成未知。
#
# **扩表编辑点只有两处**：S6a 的 `rotating_inverse`（已落地）、S9-3 的
# `hard_exclude_owned_skip` / `hard_exclude_owned_any`（已落地）入 `_PITY_TYPE_KEYS`。
# （原「三处」中的 S4-4 之 `max_triggers` 已于 2026-10-11 落地，见 `_PITY_COMMON_KEYS`。）
#
# **S9-3 订正（2026-10-14）**：本注释原写 S9-3 两条的「键集含 `on_all_owned`」，该句是
# **pre-ruling 设计的残留**，与 §3.10.4 末段「双实现的形态选择」冲突（该段明写形态由
# 两个 type 承载、**不在 `PityDef` 上加枚举字段**）。实测判定：`PityDef` 无
# `on_all_owned` 字段、`_build_pity` 不读该键，形态由 type key 本身与 preset 工厂
# 硬编码决定，故**它不是配置键**；若登记入表，`TestPityKeyContract` 的
# `test_contract_subset_of_build_pity_read_face`（契约 ⊆ 读侧）会把它判为幽灵键。
# 两条的键集因此与 `hard` 同形（`threshold`）。
# 写侧产出按本表过滤，故扩表后写侧自动跟随，无需第二处编辑。

# 跨类型的通用键（任何 btype 均合法）。
_PITY_COMMON_KEYS = frozenset({
    # 标识
    'name', 'type',
    # 语义与绑定
    'scope', 'target_featured', 'reset', 'pools',
    # 管道顺序（G5 / §3.6，S4b；非默认才写回）
    'priority',
    # 生命周期（嵌套键形态见 _PITY_TYPE_KEYS 的 lifecycle.* 项）
    'lifecycle',
    # 触发次数上限（ISSUE-032，S4-4；非默认才写回）。跨 type 通用：它是
    # `build_lifecycle` 退役维的配置来源，与驱动类型无关（§3.1.3）。
    'max_triggers',
    # 四个初始状态键
    'counter_init', 'guaranteed_init', 'fate_points_init', 'selected_card_init',
})

# 嵌套键（写侧形态为 `[pity.lifecycle]` 子表）。对**全部** btype 放行。
# **P64 S6a（H3）订正**：原注写「`retire_on_scope_draw=true` 配事件驱动型应由
# `_build_pity` 的专条拒绝」，该专条已随 S6a 删除（Lifecycle 统一后事件驱动型
# 同样可配），故「对全部 btype 放行」自此不再有例外分支，理由只剩「这两个键
# 与驱动类型无关」（`build_lifecycle` 对全部类型同形消费）。
_PITY_LIFECYCLE_KEYS = frozenset({
    'lifecycle.retire_on_scope_draw', 'lifecycle.depends_on',
})

# 每 btype 的类型专用键集（含嵌套键）——与写侧 `_pitydef_to_toml` 的各类型分支
# **一一对应**：表里有的键写侧必能产出、写侧产出的键必在表内（一致性测试钉住）。
# `soft_interval` / `soft_additive` 的差异是实质的：前者的 `increment` 与后者的
# `end` 都不参与 `_expand_soft_to_deltas()` 的展开、也都不被写侧写回，写进 TOML
# 只会静默丢失，故**不入表**（写它即报未知键）。
_PITY_TYPE_KEYS = {
    # ── counter 驱动型 ──
    'soft_interval': frozenset({'start', 'end', 'deltas'}),
    'soft_additive': frozenset({'start', 'increment', 'deltas'}),
    'soft_step': frozenset({'deltas'}),
    'hard': frozenset({'threshold'}),
    # P64 S9-3（G3 双实现）：键集与 `hard` 同形。**`on_all_owned` 不入表**——它是
    # 两个 type 的**形态差异**，写进 type key 本身（TOML 里自解释），由 preset
    # 工厂各自硬编码；`PityDef` 无该字段、`_build_pity` 不读它（详见上方「扩表
    # 编辑点」处的 S9-3 订正）。
    'hard_exclude_owned_skip': frozenset({'threshold'}),
    'hard_exclude_owned_any': frozenset({'threshold'}),
    # ── 事件驱动型 ──
    'rotating': frozenset(),
    # P64 S6a（G1）：键集同 `rotating`。本类型无类型专用 PityDef 字段
    # （`forced_loss` 是 preset 内部标志，无对应初值字段），故只余通用键。
    'rotating_inverse': frozenset(),
    'rotating_soft': frozenset({'start', 'end', 'increment', 'deltas'}),
    'rotating_cr': frozenset({'cr_counter_threshold', 'cr_base_rate',
                              'cr_state_probs'}),
    'rotating_cr_soft': frozenset({'start', 'end', 'increment', 'deltas',
                                   'cr_counter_threshold', 'cr_base_rate',
                                   'cr_state_probs'}),
    'targeted': frozenset({'fate_threshold', 'switch_allowed',
                           'switch_resets_progress'}),
    'targeted_soft': frozenset({'start', 'end', 'increment', 'deltas',
                                'fate_threshold', 'switch_allowed',
                                'switch_resets_progress'}),
}
_PITY_TYPE_KEYS = {_bt: _ks | _PITY_LIFECYCLE_KEYS
                   for _bt, _ks in _PITY_TYPE_KEYS.items()}


def _pity_declared_keys(btype: str) -> frozenset:
    """某 btype 的合法 `[[pity]]` 键全集 = 通用键 ∪ 该类型键。

    未注册的 btype（如 S6a 扩表前的 `rotating_inverse`）只剩通用键，
    与「该类型暂无类型专用键」等价。btype 本身是否已注册**不在本表职责内**
    （`create_behavior` 在装配期对未注册类型报错）。
    """
    return _PITY_COMMON_KEYS | _PITY_TYPE_KEYS.get(btype, frozenset())


def pity_key_issues(pity_list: list) -> List[str]:
    """`[[pity]]` 列表的**未声明键**清单（加载期与保存闸门共用，单一实现点）。

    形态照 `stop_condition_shape_issues`：**不抛、只读**（不修改传入的 list 与
    其中的 dict）、返回人类可读的消息列表。输入非法（非 list、条目非 dict）时
    静默跳过——那是 `_build_pity` 既有校验的报错面，不由本函数代劳。

    报三类「配置没按你写的生效」：

    1. **条目含未声明键。** 读侧 `p.get(key)` 取不到就落默认值，键名笔误
       （`max_tirggers`）与跨类型误写（`soft_step` 写 `threshold`）都零信号。
    2. **`[pity.lifecycle]` 子表含未声明键。** 同理，写错了只会静默落
       `False` / `None`。
    3. **`type` 不是字符串。** 见函数体内注释（S4c 审查 minor）。

    合法键集由 `_pity_declared_keys(btype)` 给出，错误信息里点名列全，
    用户无需查文档即可改对。
    """
    if not isinstance(pity_list, list):
        return []

    issues: List[str] = []
    for entry in pity_list:
        if not isinstance(entry, dict):
            continue
        # 2026-10-27（复核）：归一前移——键白名单按小写登记，大写 type 不得被当成未知类型。
        btype = str(entry.get('type', 'soft_interval')).lower()
        name = entry.get('name', '?')
        if not isinstance(btype, str):
            # S4c 审查 minor：TOML 写成 `type = ["soft_interval"]` 这类非字符串取值时，
            # `_PITY_TYPE_KEYS.get(btype)` 会抛 `TypeError: unhashable type`，破坏本函数
            # 「不抛、只读、返回消息列表」的契约（对照 `stop_condition_shape_issues`）。
            # 本函数是保存闸门的守卫，抛 TypeError 会让闸门以 Python 内部错误失败而不是
            # 给出配置讯息。故改为报一条 issue（`_build_pity` 消费该列表并抛
            # `ConfigError`），不代 `_build_pity` 判类型合法性。
            issues.append(
                f"[[pity]] 条目 name='{name}' 的 type 取值 {btype!r} 不是字符串"
                f"（合法类型：{sorted(_PITY_TYPE_KEYS)}）")
            continue
        declared = _pity_declared_keys(btype)
        flat = sorted(k for k in declared if not k.startswith('lifecycle.'))
        nested = sorted(k.split('.', 1)[1] for k in declared
                        if k.startswith('lifecycle.'))

        unknown = sorted(k for k in entry if k not in declared)
        if unknown:
            issues.append(
                f"[[pity]] 条目 name='{name}'（type='{btype}'）含未声明键 {unknown}。"
                f"这些键在解析时被忽略、配置不会按写的生效"
                f"（该 type 的合法键集：{flat}；"
                f"另有 [pity.lifecycle] 的 {nested}）"
            )

        lifecycle = entry.get('lifecycle')
        if isinstance(lifecycle, dict):
            nested_unknown = sorted(k for k in lifecycle
                                    if f'lifecycle.{k}' not in declared)
            if nested_unknown:
                issues.append(
                    f"[[pity]] 条目 name='{name}'（type='{btype}'）的 "
                    f"[pity.lifecycle] 含未声明键 {nested_unknown}。"
                    f"这些键在解析时被忽略（合法：[pity.lifecycle] 的 {nested}）"
                )

    return issues


_COUNTER_RESET_CONSUMERS = frozenset({
    'soft_interval', 'soft_additive', 'soft_step',
    'hard', 'hard_exclude_owned_skip', 'hard_exclude_owned_any',
    'rotating_soft', 'rotating_cr_soft', 'targeted_soft',
})


def _validate_pity_values(p: dict, name: str) -> None:
    """[[pity]] 的值级契约（2026-10-28，E 面 F3/F4/F5）。

    `threshold` / `fate_threshold` / `cr_counter_threshold` 必须是非 bool 的整数且
    满足下界；`counter_init` / `fate_points_init` 必须是非负整数；`cr_base_rate` 必须是
    [0, 1] 内的数值；`name` / `scope` / `depends_on` 必须是字符串；`btype` 必须已注册；
    `deltas` 必须是 [[正整数, 数值], ...]。
    """
    from .pity import BEHAVIOR_REGISTRY

    _btype = p.get('type', 'soft_interval')
    if not isinstance(_btype, str):
        raise ConfigError(f"[[pity]] '{name}' 的 type 必须是字符串，实测 {_btype!r}")
    if _btype.lower() not in BEHAVIOR_REGISTRY:
        raise ConfigError(
            f"[[pity]] '{name}' 的 type='{_btype}' 未注册；合法取值："
            f"{sorted(BEHAVIOR_REGISTRY)}")

    for _fk, _lo in (('threshold', 0), ('fate_threshold', 0), ('cr_counter_threshold', 1)):
        if _fk not in p:
            continue
        _v = p[_fk]
        if isinstance(_v, bool) or not isinstance(_v, int):
            raise ConfigError(f"[[pity]] '{name}' 的 {_fk} 必须是整数，实测 {_v!r}")
        if _v < _lo:
            raise ConfigError(f"[[pity]] '{name}' 的 {_fk} 必须 >= {_lo}，实测 {_v}")
    for _fk in ('counter_init', 'fate_points_init', 'max_triggers', 'priority'):
        if _fk not in p:
            continue
        _v = p[_fk]
        if isinstance(_v, bool) or not isinstance(_v, int):
            raise ConfigError(f"[[pity]] '{name}' 的 {_fk} 必须是整数，实测 {_v!r}")
        if _fk in ('counter_init', 'fate_points_init') and _v < 0:
            raise ConfigError(f"[[pity]] '{name}' 的 {_fk} 必须 >= 0，实测 {_v}")
    if 'cr_base_rate' in p:
        _v = p['cr_base_rate']
        if isinstance(_v, bool) or not isinstance(_v, (int, float)):
            raise ConfigError(f"[[pity]] '{name}' 的 cr_base_rate 必须是数值，实测 {_v!r}")
        if not (0.0 <= float(_v) <= 1.0):
            raise ConfigError(
                f"[[pity]] '{name}' 的 cr_base_rate 必须在 [0, 1] 内（分数口径），实测 {_v}")
    for _fk in ('name', 'scope'):
        if _fk in p and not isinstance(p[_fk], str):
            raise ConfigError(f"[[pity]] '{name}' 的 {_fk} 必须是字符串，实测 {p[_fk]!r}")
    if 'depends_on' in p and not isinstance(p['depends_on'], str):
        raise ConfigError(
            f"[[pity]] '{name}' 的 depends_on 必须是字符串，实测 {p['depends_on']!r}")
    if 'lifecycle' in p and not isinstance(p['lifecycle'], dict):
        raise ConfigError(
            f"[[pity]] '{name}' 的 lifecycle 必须是表（[pity.lifecycle]），实测 {p['lifecycle']!r}")
    if 'deltas' in p:
        _dl = p['deltas']
        if not isinstance(_dl, (list, tuple)) or not _dl:
            raise ConfigError(f"[[pity]] '{name}' 的 deltas 必须是非空 [[抽数, 增量], ...] 列表")
        for _seg in _dl:
            if not isinstance(_seg, (list, tuple)) or len(_seg) != 2:
                raise ConfigError(
                    f"[[pity]] '{name}' 的 deltas 每段必须是 [抽数, 增量]，实测 {_seg!r}")
            _n, _inc = _seg
            if isinstance(_n, bool) or not isinstance(_n, int) or _n <= 0:
                raise ConfigError(
                    f"[[pity]] '{name}' 的 deltas 段长为正整数，实测 {_n!r}")
            if isinstance(_inc, bool) or not isinstance(_inc, (int, float)):
                raise ConfigError(
                    f"[[pity]] '{name}' 的 deltas 增量必须数值，实测 {_inc!r}")

def _build_pity(data: dict, store: ConfigStore) -> None:
    """[[pity]] → store.pity（P55 扁平化 PityDef 格式）。"""
    # 2026-10-28（审查 F5）：
    _enabled = data.get('pity_enabled', True)
    if not isinstance(_enabled, bool):
        raise ConfigError(
            f"pity_enabled 必须是布尔值（true/false），实测 {_enabled!r}——"
            f"字符串 \"false\" 会被当成真值，保底静默保持启用")
    pity_list = data.get('pity', [])
    if not pity_list:
        store.pity = PityConfig(enabled=_enabled)
        # P81 §4.1-6：声明了 pity 段却零条定义时保底静默不生效，加载期报出
        if 'pity' in data:
            msg = ("配置含 pity 段但没有任何保底定义（[[pity]] 条目为空），"
                   "保底将完全不生效。若本意即无保底，请删除该段以消除本告警。")
            store.load_warnings.append(msg)
            warnings.warn(msg)
        return

    # P81 B11：旧格式不再自动迁移，改为显式拒绝（口径同 P65 _check_card_format）
    _check_pity_format(pity_list)

    # P64 S4c：键契约硬拒（原先未声明键被静默忽略，见 `_PITY_COMMON_KEYS` 处说明）。
    # 排在 `_check_pity_format` 之后：旧格式（含 func / 带 start 却缺 scope）的
    # 提示语比「未声明键」更贴题，故旧格式优先报出。
    _key_issues = pity_key_issues(pity_list)
    if _key_issues:
        raise ConfigError(
            "[[pity]] 配置含未声明的键，加载已中止（整份配置未被采用）：\n"
            + '\n'.join(_key_issues)
        )

    # 稀有度 rank map（小写归一化——ISSUE-023/§0.2）
    rarity_rank_map = {k.lower(): v for k, v in store.rarity_rank.items()}

    pities = []
    names_seen: set = set()
    for p in pity_list:
        name = p.get('name', '').strip()
        # ISSUE-037: name 非空校验（TOML 层第一道防线）
        if not name:
            raise ConfigError("[[pity]] 条目缺少 'name' 字段或 name 为空字符串")
        if name in names_seen:
            raise ConfigError(
                f"[[pity]] 条目 name='{name}' 重复——每个保底行为必须有唯一的 name"
            )
        names_seen.add(name)

        btype = str(p.get('type', 'soft_interval')).lower()
        scope = p.get('scope', 'ssr').lower()
        # scope 白名单校验（与上方 name 校验同层，硬拒）。
        # 原为 AUDIT-BREAK-1/2 修复引入的 warning 软校验，2026-09-16 升级为 ConfigError：
        # scope 写错时会被 PityEngine 原样采用，而 behavior 的 _scope 永远匹配不到任何
        # 槽位（scope_slots 只含 [rarities].ranks 定义的稀有度），该保底静默失效。
        # 仅 warning 不足以阻断（用户不读日志），故与新增校验合并为一处硬拒。
        if rarity_rank_map and scope not in rarity_rank_map:
            raise ConfigError(
                f"[[pity]] 条目 name='{name}' 的 scope='{scope}' 未在 [rarities] 中注册"
                f"（可用：{', '.join(sorted(rarity_rank_map))}），"
                f"该保底匹配不到任何槽位，概率修正不会生效"
            )

        # reset 取值白名单（G16-1 / ISSUE-928，与上方 scope 校验同层同形态的硬拒）。
        # 合法取值五类：空串（create_behavior 不外传 → 回退 scope 兜底分支，
        # 即「出 scope 稀有度即重置」）、'featured'（抽到 featured 卡即重置，
        # 不限定稀有度）、稀有度名（[rarities].ranks 的键）、'never'（永不重置，G16）、
        # 'on_effective'（仅本抽真的改动了分布时重置，2026-10-15；类型面另有
        # create_behavior 的硬拒，只有阈值触发型可用）。
        # 未知值（含拼写错误如 'nevr'）经 _should_reset 的兜底分支
        # `reward_rarity == reset` 恒 False，即静默等价于 'never'，两种语义
        # 不可区分且不报错，故与 scope 同样升级为硬拒。
        # 大小写归一（与上方 scope 的 `.lower()` 同形态）：`reward_rarity` 由
        # `PityEngine._infer_rarity` 统一小写返回，`reset` 侧不做归一则同一份
        # TOML 里 `scope='SSR'` 合法、`reset='SSR'` 被拒——两处白名单形态不一致。
        reset_raw = p.get('reset', '')
        reset = reset_raw.lower() if isinstance(reset_raw, str) else reset_raw
        _legal_reset = legal_reset_values(rarity_rank_map)
        if reset not in _legal_reset:
            _avail = ', '.join(repr(v) for v in sorted(_legal_reset))
            raise ConfigError(
                f"[[pity]] 条目 name='{name}' 的 reset='{reset}' 不是合法取值"
                f"（可用：{_avail}）。未知值会让该保底永不重置，"
                f"与 reset='never' 行为不可区分"
            )

        # 触发次数上限（ISSUE-032 / §3.1.3 的退役维）：0 = 不限，负值抛 ConfigError。
        # 负值若不拒，`build_lifecycle` 的 `_n > 0` 判据会把它静默当成 0：「触发
        # 上限」变成「不限」，与配置者写的字面意思相反且无任何信号。
        # 非整数一并拒：字符串取值会让 `_n > 0` 抛 `TypeError`，而该异常被
        # `PityEngine.__init__` 的构造兜底吞成 `logger.warning`、整条保底静默消失；
        # bool 是 `int` 的子类（`max_triggers = true` 会被静默当成 1），故显式排除。
        max_triggers = p.get('max_triggers', 0)
        if isinstance(max_triggers, bool) or not isinstance(max_triggers, int):
            raise ConfigError(
                f"[[pity]] 条目 name='{name}' 的 max_triggers="
                f"{max_triggers!r} 不是整数（0 = 不限，须为非负整数）"
            )
        if max_triggers < 0:
            raise ConfigError(
                f"[[pity]] 条目 name='{name}' 的 max_triggers={max_triggers} 是负值"
                f"（0 = 不限，须为非负整数）。负值会让「触发次数上限」静默变成「不限」"
            )

        # 解析 deltas / 语法糖参数
        deltas = None
        soft_start = p.get('start')
        soft_end = p.get('end')
        soft_increment = p.get('increment')

        # ISSUE-034：start >= end 前置校验——在静默修正前报错
        if btype == 'soft_interval' and soft_start is not None and soft_end is not None:
            if soft_start >= soft_end:
                raise ConfigError(
                    f"保底 '{name}'：soft_start ({soft_start}) 必须小于 "
                    f"soft_end ({soft_end})"
                )

        # 2026-11-02（03-审计第 15 条）：`soft_additive` 的增量必须为正。
        # increment<=0 会展开成零增量/负增量，`_cumulative_boost` 只封顶 100、不封底，
        # `SoftModifier` 于是恒返 None——软保底静默失效、无任何提示。
        if btype == 'soft_additive':
            if soft_increment is None:
                raise ConfigError(
                    f"保底 '{name}'：type='soft_additive' 必须写 increment（每抽增量，正数）；"
                    f"缺省会让软保底静默失效")
            if soft_increment <= 0:
                raise ConfigError(
                    f"保底 '{name}'：type='soft_additive' 的 increment ({soft_increment}) "
                    f"必须为正数；零或负数会让软保底静默失效（增量封顶 100、不封底）")

        if 'deltas' in p:
            deltas = _parse_deltas_value(p['deltas'])
        elif btype in ('soft_interval', 'soft_additive') and soft_start is not None:
            # 语法糖展开：soft_interval / soft_additive → deltas
            deltas = _expand_soft_to_deltas(btype, soft_start, soft_end,
                                            soft_increment, p.get('func', 'linear'))

        # 生命周期参数
        lifecycle_raw = p.get('lifecycle', {})
        retire_on_scope_draw = lifecycle_raw.get('retire_on_scope_draw', False)
        depends_on = lifecycle_raw.get('depends_on')

        # ── P64 S6a（H3）：事件驱动型的 retire_on_scope_draw 拒绝分支已删除 ──
        # P56 时该开关只对 counter 驱动型开放，理由是「事件驱动型没有阈值前提前
        # 命中的概念」。P64 的 Lifecycle（§3.1.3）把退役判定统一为
        # `should_deactivate(ctx, state, name, fired)`，`fired` 取
        # `any(tr.did_reset(...))`（M4 统一语义，§3.1.1），对**全部类型同形**，
        # 故事件驱动型自此同样可配。删除的是**配置面的拒绝**，不是引擎能力：
        # 旧配置的接受面只增不减，M1 等价性口径不受影响。
        # 本模块的 `_EVENT_DRIVEN_TYPES` 拷贝自此**无消费点**，按
        # `TestDuplicatedConstants` 的「不得删」纪律保留为防漂移守卫。

        # 构造扁平化 PityDef
        # G5 量程（2026-10-27，§五 5.17）：此前解析侧无类型/范围校验——TOML 写
        # `priority = 5000` 经 GUI 打开加保存被静默夹成 999，写 `1.5` 会让排序键
        # 比较抛 TypeError。GUI 量程与这里取同一常量。
        _priority = p.get('priority', 0)
        if isinstance(_priority, bool) or not isinstance(_priority, int):
            raise ConfigError(
                f"[[pity]] '{name}' 的 priority 必须是整数，实测 {_priority!r}")
        if not (PRIORITY_MIN <= _priority <= PRIORITY_MAX):
            raise ConfigError(
                f"[[pity]] '{name}' 的 priority 超出量程 "
                f"[{PRIORITY_MIN}, {PRIORITY_MAX}]：{_priority}")

        _btype_norm = str(btype).lower() if btype is not None else ''
        _pools_raw = p.get('pools', ('*',))
        _pools_norm = (tuple(_pools_raw) if isinstance(_pools_raw, (list, tuple))
                       else (_pools_raw,))
        for _ptn in _pools_norm:
            if not isinstance(_ptn, str):
                raise ConfigError(
                    f"[[pity]] '{name}' 的 pools 元素必须是字符串，实测 {_ptn!r}")
        # 2026-10-28（E 面 F2）：布尔键必须是真的 bool——此前 "false" 被 truthiness
        # 当成真值，且保存时固化成 true。
        for _bk in ('target_featured', 'guaranteed_init', 'retire_on_scope_draw',
                    'switch_allowed', 'switch_resets_progress'):
            if _bk in p and not isinstance(p[_bk], bool):
                raise ConfigError(
                    f"[[pity]] '{name}' 的 {_bk} 必须是布尔值，实测 {p[_bk]!r}")
        # 2026-10-28（E 面 F3/F4/F5）：数值/引用/形状/类型契约集中校验——此前
        # `threshold="90"` 能加载、首抽才抛 TypeError；`deltas` 畸形静默退化成默认软保底；
        # 未注册 btype 直到引擎构造才报错且报错方向误导。
        _validate_pity_values(p, name)
        # 2026-10-28（第三道 debug）：reset 只对 counter 驱动型有消费者——事件驱动型
        # 配置它静默无效，加载期给出提示（不硬拒：通用键契约不按类型收窄）。
        if 'reset' in p and str(p.get('type', '')).lower() not in _COUNTER_RESET_CONSUMERS:
            _msg = (f"[[pity]] '{name}'（type='{p.get('type')}'）不消费 reset 键——"
                    f"该类型没有 CounterTracker，reset 配置不会生效。")
            store.load_warnings.append(_msg)
            warnings.warn(_msg)
        pities.append(PityDef(
            name=name,
            btype=_btype_norm,
            scope=scope,
            target_featured=p.get('target_featured', False),
            deltas=deltas,
            threshold=p.get('threshold'),
            counter_init=p.get('counter_init', 0),
            guaranteed_init=p.get('guaranteed_init', False),
            fate_points_init=p.get('fate_points_init', 0),
            selected_card_init=p.get('selected_card_init'),
            soft_start=soft_start,
            soft_end=soft_end,
            soft_increment=soft_increment,
            soft_deltas=_parse_deltas_value(p['deltas']) if 'deltas' in p else None,
            cr_counter_threshold=p.get('cr_counter_threshold'),
            cr_base_rate=p.get('cr_base_rate'),
            cr_state_probs=_parse_state_probs(p.get('cr_state_probs')),
            fate_threshold=p.get('fate_threshold'),
            switch_allowed=p.get('switch_allowed', True),
            switch_resets_progress=p.get('switch_resets_progress', True),
            pools=_pools_norm,
            retire_on_scope_draw=retire_on_scope_draw,
            depends_on=depends_on,
            # ISSUE-032（§3.1.3 退役维）：与 `depends_on` 正交，0 = 不限。
            max_triggers=max_triggers,
            reset=reset,
            # G5（§3.6）：管道排序键的显式覆盖入口。缺省 0 = 不覆盖 type 顺序。
            priority=_priority,
        ))

    store.pity = PityConfig(enabled=_enabled, pities=pities)


def _validate_reward_dict(reward: dict, known_card_ids: set, allow_empty: bool = False) -> dict:
    """校验单个 reward dict（cards / resources / random_cards 三字段，P78 ISSUE-131）。

    供 `_build_milestone` 的 bonus_reward（allow_empty=True——空 {} 合法，ISSUE-503）
    与 alternate_rewards 每个交替项（allow_empty=False——空 {} 拒，ISSUE-112 规则 2）
    共用——与引擎侧 `_resolve_bonus_from(reward)` 同构（交替项与 bonus_reward 同为
    卡片/资源/随机池三字段）。set_config 恢复路径亦经此（ISSUE-114/116 同构校验）。

    **校验 + 规范化写回一体（ISSUE-701）**：非纯校验——对 random_cards 的
    weights/count 原地规范化写回（与 _build_milestone 原 L696-708/L717 行为一致），
    保证 set_config 入口对字符串数值权重同样规范化、引擎 rng.choices 收到 float
    权重不崩溃。副作用声明：原地修改调用方传入的 dict（幂等无害）。

    Args:
        reward: 待校验的 reward dict（cards/resources/random_cards）。
        known_card_ids: 已知卡 id 集合（cards/random_cards 存在性校验）。
        allow_empty: True 时空 {} 直接通过（bonus_reward 合法空奖励里程碑）；
            False 时空 {} 抛 ConfigError（alternate_rewards 空项，ISSUE-112 规则 2）。

    Returns:
        校验后的 reward dict（含 cards/resources/random_cards 三键，规范化后的
        random_cards 写回原 dict）。若 allow_empty=True 且 reward 为空 {} 则原样返回。
    """
    # ISSUE-503：bonus_reward={} 空奖励里程碑是既有合法语义（纯计数/统计锚点）
    if allow_empty and not reward:
        return reward
    if not isinstance(reward, dict):
        raise ConfigError(
            f"奖励项必须是表（dict），当前为 {type(reward).__name__}")

    # ── cards 校验（存在性 + 类型）──
    cards = reward.get('cards', [])
    if not isinstance(cards, list):
        raise ConfigError(
            f"奖励项 cards 必须是数组，当前为 {type(cards).__name__}")
    for cid in cards:
        if cid not in known_card_ids:
            raise ConfigError(f"奖励项 cards 引用不存在的 card_id: '{cid}'")

    # ── resources 校验（类型 + 值数值——ISSUE-303）──
    resources = reward.get('resources', {})
    if not isinstance(resources, dict):
        raise ConfigError(
            f"奖励项 resources 必须是键值对，当前为 {type(resources).__name__}")
    for _rk, _rv in resources.items():
        if not isinstance(_rv, (int, float)) or isinstance(_rv, bool):
            raise ConfigError(
                f"奖励项 resources['{_rk}'] 值必须为数值（int/float），"
                f"当前为 {type(_rv).__name__}")

    # ── random_cards 校验（类型 + candidates 存在性 + weights 数值 + count ≥1）──
    random_cards = reward.get('random_cards', [])
    if not isinstance(random_cards, list):
        raise ConfigError(
            f"奖励项 random_cards 必须是数组，当前为 {type(random_cards).__name__}")
    for i, rc in enumerate(random_cards):
        # ISSUE-606：rc['candidates'] 缺键 KeyError 兜底——显式报错而非裸 KeyError
        if not isinstance(rc, dict):
            raise ConfigError(f"奖励项 random_cards[{i}] 必须是表（dict）")
        candidates = rc.get('candidates')
        if candidates is None:
            raise ConfigError(f"奖励项 random_cards[{i}] 缺少 candidates 字段")
        if not candidates:
            raise ConfigError(f"奖励项 random_cards[{i}].candidates 不得为空")
        for cid in candidates:
            if cid not in known_card_ids:
                raise ConfigError(
                    f"奖励项 random_cards[{i}].candidates 引用不存在的 card_id: '{cid}'")
        if 'weights' in rc and len(rc['weights']) != len(candidates):
            raise ConfigError(
                f"奖励项 random_cards[{i}].weights 长度({len(rc['weights'])})"
                f"与 candidates({len(candidates)})不匹配")
        # ISSUE-302：权重逐项 float 数值校验 + 规范化写回
        wlist = rc.get('weights', [1.0] * len(candidates))
        w_norm: list = []
        for w in wlist:
            try:
                w_norm.append(float(w))
            except (TypeError, ValueError):
                raise ConfigError(
                    f"奖励项 random_cards[{i}].weights 含非数字值 '{w}'"
                    f"（类型 {type(w).__name__}）——必须为数值")
        if w_norm and all(w == 0.0 for w in w_norm):
            raise ConfigError(
                f"奖励项 random_cards[{i}].weights 全为零——random.choices 无法抽样，至少一个权重 > 0")
        rc['weights'] = w_norm
        # ISSUE-301：count 解析期校验 + 规范化写回（ISSUE-701）
        try:
            count = int(rc.get('count', 1))
        except (TypeError, ValueError):
            raise ConfigError(f"奖励项 random_cards[{i}].count 必须为整数")
        if count < 1:
            raise ConfigError(
                f"奖励项 random_cards[{i}].count 必须 ≥ 1（正整数），当前为 {count}")
        rc['count'] = count

    return {
        'cards': list(cards),
        'resources': dict(resources),
        'random_cards': list(random_cards),
    }


def _build_select_voucher(data: dict, store: ConfigStore) -> None:
    """[[select_voucher]] → store.select_vouchers（P78 自选券候选集段）。

    候选集定义——资源 id → 可兑换卡片显式列表。纯元数据声明（模拟结算不消费，
    仅供查询/展示层）。依赖 store.resource_defs（_build_resources 已先执行）做
    voucher id 自动补全、store.card_defs（_build_cards 已先执行）做候选卡存在性校验。
    """
    sv_list = data.get('select_voucher', [])
    if not sv_list:
        store.select_vouchers = []
        return

    known_card_ids = {c.card_id for c in store.card_defs}
    seen_vouchers: set = set()
    vouchers = []
    for i, item in enumerate(sv_list):
        if not isinstance(item, dict):
            raise ConfigError(f"select_voucher[{i}] 必须是表（dict），当前为 {type(item).__name__}")
        raw_voucher = item.get('voucher', '')
        if not isinstance(raw_voucher, str):
            raise ConfigError(f"select_voucher[{i}] voucher 字段必须是字符串，当前为 {type(raw_voucher).__name__}")
        voucher = raw_voucher.strip()
        if not voucher:
            raise ConfigError(f"select_voucher[{i}] 缺少 voucher 字段")
        # ISSUE-111：voucher id 唯一性
        if voucher in seen_vouchers:
            raise ConfigError(f"select_voucher voucher id 重复: '{voucher}'")
        seen_vouchers.add(voucher)

        cards = item.get('cards', [])
        if not isinstance(cards, list):
            raise ConfigError(f"select_voucher '{voucher}' cards 必须是数组，当前为 {type(cards).__name__}")
        # ISSUE-111：候选卡存在性校验
        for cid in cards:
            if not isinstance(cid, str) or cid not in known_card_ids:
                raise ConfigError(
                    f"select_voucher '{voucher}' cards 引用不存在的 card_id: '{cid}'")
        # ISSUE-111：空候选集允许（可兑换空集，模拟不崩溃）但发 warning（ISSUE-105 通道）
        if not cards:
            warnings.warn(
                f"select_voucher '{voucher}' 候选集为空（cards = []）——可兑换空集，"
                "确认是否笔误（P78，ISSUE-105 通道）")
        # ISSUE-005/119：voucher id 自动补全 resource_defs——setdefault 保留既有显示名
        store.resource_defs.setdefault(voucher, voucher)

        vouchers.append(SelectVoucherDef(voucher=voucher, cards=list(cards)))

    store.select_vouchers = vouchers


def _validate_milestone_dict(md_dict: dict, known_card_ids: set) -> MilestoneDef:
    """校验单个里程碑 dict 并构造 MilestoneDef（P78 ISSUE-114/606）。

    供 set_config 恢复路径（config_panel 跨模块复用，ISSUE-125 契约——与
    `_normalize_permanent_banners` 先例同构）构造 MilestoneDef 前校验——校验范围
    与 `_build_milestone` 全量同构（name/threshold/max_triggers/repeat/banner/
    bonus_reward/alternate_rewards/offset），保证「同一非法配置经 TOML 与
    set_config 两入口均被拒」；D6/D7/ISSUE-120 warning 亦同强度复跑（ISSUE-707）。

    Args:
        md_dict: 里程碑配置 dict（get_config 输出或外部 JSON 恢复源）。
        known_card_ids: 已知卡 id 集合（cards/random_cards 存在性校验，ISSUE-201）。

    Returns:
        校验后的 MilestoneDef 实例。

    Raises:
        ConfigError: 任一字段非法（与 _build_milestone 同强度）。
    """
    # ISSUE-606：与 _build_milestone 同构——非 dict 类型守卫（set_config 注入 None/str
    # 时抛 ConfigError 而非裸 AttributeError，两入口错误通道一致）
    if not isinstance(md_dict, dict):
        raise ConfigError(
            f"里程碑配置项必须是表（dict），当前为 {type(md_dict).__name__}")
    # name
    raw_name = md_dict.get('name', '')
    if not isinstance(raw_name, str):
        raise ConfigError(
            f"里程碑 name 字段必须是字符串，当前为 {type(raw_name).__name__}")
    name = raw_name.strip()
    if not name:
        raise ConfigError("里程碑缺少 name 字段")

    # threshold/max_triggers——拒 bool/float（ISSUE-606 全量同构）
    for field, default in (('threshold', 40), ('max_triggers', 0)):
        val = md_dict.get(field, default)
        if isinstance(val, bool) or not isinstance(val, int):
            raise ConfigError(
                f"里程碑 '{name}' {field} 必须为整数，当前为 {type(val).__name__}"
                f"（值 {val!r}）")
    threshold = md_dict['threshold'] if 'threshold' in md_dict else 40
    max_triggers = md_dict['max_triggers'] if 'max_triggers' in md_dict else 0
    if threshold < 1:
        raise ConfigError(f"里程碑 '{name}' 阈值必须 ≥ 1，当前为 {threshold}")
    if max_triggers < 0:
        raise ConfigError(
            f"里程碑 '{name}' max_triggers 必须 ≥ 0（0=无限触发），当前为 {max_triggers}")

    # repeat——拒字符串 truthy
    repeat = md_dict.get('repeat', False)
    if not isinstance(repeat, bool):
        raise ConfigError(
            f"里程碑 '{name}' repeat 必须是布尔值，当前为 {type(repeat).__name__}")

    # banner——类型
    raw_banner = md_dict.get('banner', '')
    if not isinstance(raw_banner, str):
        raise ConfigError(f"里程碑 '{name}' banner 字段必须是字符串（空 = 全部）")

    # bonus_reward——委托 _validate_reward_dict（allow_empty=True，空 {} 合法，ISSUE-503）
    br = md_dict.get('bonus_reward', {})
    if not isinstance(br, dict):
        raise ConfigError(
            f"里程碑 '{name}' bonus_reward 必须是表（dict），当前为 {type(br).__name__}")
    bonus_reward = _validate_reward_dict(br, known_card_ids, allow_empty=True)

    # alternate_rewards——与 _build_milestone 同构（ISSUE-112/120）
    alt_key_present = 'alternate_rewards' in md_dict
    alt_raw = md_dict.get('alternate_rewards', [])
    if alt_key_present and not isinstance(alt_raw, list):
        raise ConfigError(
            f"里程碑 '{name}' alternate_rewards 必须是数组，当前为 {type(alt_raw).__name__}")
    if alt_key_present and len(alt_raw) == 0:
        raise ConfigError(
            f"里程碑 '{name}' 显式配置了空 alternate_rewards = []——"
            "交替奖励为空却声明该键（与未配置等效却易误导），请删除该键或填写交替项")
    if len(alt_raw) == 1:
        warnings.warn(
            f"里程碑 '{name}' alternate_rewards 仅 1 项——单元素交替列表等价于 "
            "bonus_reward（% len(...) 恒返回同一项），确认是否笔误（P78，ISSUE-105 通道）")
    alternate_rewards: list = []
    for _i, item in enumerate(alt_raw):
        if not isinstance(item, dict):
            raise ConfigError(
                f"里程碑 '{name}' alternate_rewards[{_i}] 必须是表（dict），"
                f"当前为 {type(item).__name__}")
        if not item:
            raise ConfigError(
                f"里程碑 '{name}' alternate_rewards[{_i}] 为空项 {{}}——"
                "至少含 cards/resources/random_cards 之一")
        alternate_rewards.append(
            _validate_reward_dict(item, known_card_ids, allow_empty=False))

    # offset——ISSUE-007（int、≥0、threshold+offset≥1）
    offset = md_dict.get('offset', 0)
    if isinstance(offset, bool) or not isinstance(offset, int):
        raise ConfigError(
            f"里程碑 '{name}' offset 必须为整数，当前为 {type(offset).__name__}"
            f"（值 {offset!r}）")
    if offset < 0:
        raise ConfigError(
            f"里程碑 '{name}' offset 必须 ≥ 0（负 offset 非法——首节点不得早于 threshold），"
            f"当前为 {offset}")
    if threshold + offset < 1:
        raise ConfigError(
            f"里程碑 '{name}' threshold + offset 必须 ≥ 1，当前为 {threshold + offset}")

    # D6/D7 warning 同强度复跑（ISSUE-707）
    if offset != 0 and not repeat:
        warnings.warn(
            f"里程碑 '{name}' 配置了 offset={offset} 但 repeat=False（at=N 单次触发）——"
            "offset 仅推后单次触发点（首节点 = threshold+offset），确认语义正确（P78，ISSUE-105 通道）")
    if alternate_rewards and not repeat:
        warnings.warn(
            f"里程碑 '{name}' 配置了 alternate_rewards 但 repeat=False（at=N 单次触发）——"
            "交替序列仅触发一次、只取第一项 A，B 及后续永不使用，确认是否笔误（P78，ISSUE-105 通道）")

    return MilestoneDef(
        name=name,
        threshold=threshold,
        repeat=repeat,
        max_triggers=max_triggers,
        bonus_reward=bonus_reward,
        banner=raw_banner,
        alternate_rewards=alternate_rewards,
        offset=offset,
    )


def _validate_select_voucher_dict(sv_list: list, known_card_ids: set) -> list:
    """校验 select_voucher 条目列表并返回 SelectVoucherDef 列表（P78 ISSUE-116）。

    供 set_config 恢复路径跨模块复用——校验范围与 `_build_select_voucher` 全量同构
    （voucher 类型/空/去重 + cards 类型/候选卡存在性 + 空候选集 warning），保证
    「同一非法配置经 TOML 与 set_config 两入口均被拒」且 warning 强度一致。

    Args:
        sv_list: select_voucher 条目 dict 列表（get_config 输出或外部 JSON 恢复源，
            条目格式与 TOML `[[select_voucher]]` 段同构：{'voucher', 'cards'}）。
        known_card_ids: 已知卡 id 集合（ISSUE-201）。

    Returns:
        校验后的 SelectVoucherDef 列表。

    Raises:
        ConfigError: 任一条目非法。
    """
    if not isinstance(sv_list, list):
        raise ConfigError(
            f"select_voucher 必须是数组，当前为 {type(sv_list).__name__}")
    seen_vouchers: set = set()
    result = []
    for i, item in enumerate(sv_list):
        if not isinstance(item, dict):
            raise ConfigError(
                f"select_voucher[{i}] 必须是表（dict），当前为 {type(item).__name__}")
        raw_voucher = item.get('voucher', '')
        if not isinstance(raw_voucher, str):
            raise ConfigError(
                f"select_voucher[{i}] voucher 字段必须是字符串，当前为 {type(raw_voucher).__name__}")
        voucher = raw_voucher.strip()
        if not voucher:
            raise ConfigError(f"select_voucher[{i}] 缺少 voucher 字段")
        if voucher in seen_vouchers:
            raise ConfigError(f"select_voucher voucher id 重复: '{voucher}'")
        seen_vouchers.add(voucher)

        cards = item.get('cards', [])
        if not isinstance(cards, list):
            raise ConfigError(
                f"select_voucher '{voucher}' cards 必须是数组，当前为 {type(cards).__name__}")
        for cid in cards:
            if not isinstance(cid, str) or cid not in known_card_ids:
                raise ConfigError(
                    f"select_voucher '{voucher}' cards 引用不存在的 card_id: '{cid}'")
        if not cards:
            warnings.warn(
                f"select_voucher '{voucher}' 候选集为空（cards = []）——可兑换空集，"
                "确认是否笔误（P78，ISSUE-105 通道）")
        result.append(SelectVoucherDef(voucher=voucher, cards=list(cards)))
    return result


def _build_milestone(data: dict, store: ConfigStore) -> None:
    """[[milestone]] → store.milestone（P58 累抽奖励段）。

    独立于保底体系——milestone 不操作概率、旁路注入。依赖 store.card_defs
    （_build_cards 已先执行）做 cards/random_cards 引用存在性校验。
    """
    ml_list = data.get('milestone', [])
    if not ml_list:
        store.milestone = MilestoneConfig(enabled=True)
        return

    # card_id 引用校验集合（ISSUE-101：store.card_defs 是 List[CardDefEntry]，
    # 禁止 `cid not in store.card_defs`——str in 列表恒 False）
    known_card_ids = {c.card_id for c in store.card_defs}

    seen_names: set = set()
    milestones = []
    for m in ml_list:
        # ISSUE-012：全部输入校验统一走 ConfigError 通道（禁止裸 KeyError/ValueError）
        # 代码审查 F1（2026-08-05）：m 非 dict / name 非 str → ConfigError 而非裸 AttributeError
        if not isinstance(m, dict):
            raise ConfigError(f"里程碑配置项必须是表（dict），当前为 {type(m).__name__}")
        raw_name = m.get('name', '')
        if not isinstance(raw_name, str):
            raise ConfigError(
                f"里程碑 name 字段必须是字符串，当前为 {type(raw_name).__name__}")
        name = raw_name.strip()
        if not name:
            raise ConfigError("里程碑缺少 name 字段")
        if name in seen_names:
            raise ConfigError(f"里程碑名称重复: '{name}'")
        seen_names.add(name)

        # 代码审查 F3（2026-08-05）：threshold/max_triggers 拒绝 bool 与 float 截断（静默误配置）
        for field, val in (('threshold', m.get('threshold', 40)),
                           ('max_triggers', m.get('max_triggers', 0))):
            if isinstance(val, bool) or not isinstance(val, int):
                raise ConfigError(
                    f"里程碑 '{name}' {field} 必须为整数，当前为 {type(val).__name__}"
                    f"（值 {val!r}）")
        threshold = m['threshold'] if 'threshold' in m else 40
        max_triggers = m['max_triggers'] if 'max_triggers' in m else 0

        if threshold < 1:
            raise ConfigError(f"里程碑 '{name}' 阈值必须 ≥ 1，当前为 {threshold}")

        # 代码审查 F2（2026-08-05）：max_triggers 负数 → 触发一次即永久停用的静默行为偏离
        if max_triggers < 0:
            raise ConfigError(
                f"里程碑 '{name}' max_triggers 必须 ≥ 0（0=无限触发），当前为 {max_triggers}")

        br = m.get('bonus_reward', {})
        if not isinstance(br, dict):
            raise ConfigError(
                f"里程碑 '{name}' bonus_reward 必须是表（dict），当前为 {type(br).__name__}")

        # ── bonus_reward 校验（P78 委托 _validate_reward_dict，allow_empty=True——空 {} 合法，ISSUE-503）──
        bonus_reward = _validate_reward_dict(br, known_card_ids, allow_empty=True)

        # ── P78: alternate_rewards 解析（交替奖励序列——ISSUE-006/112）──
        # 区分「键存在与否」：显式空列表抛 ConfigError（用户写了以为在交替、实际静默
        # 回退 bonus_reward），键缺失走默认值 []（不配置旧 TOML 行为完全不变）。
        alt_key_present = 'alternate_rewards' in m
        alternate_rewards_raw = m.get('alternate_rewards', [])
        if alt_key_present and not isinstance(alternate_rewards_raw, list):
            raise ConfigError(
                f"里程碑 '{name}' alternate_rewards 必须是数组，当前为 {type(alternate_rewards_raw).__name__}")
        if alt_key_present and len(alternate_rewards_raw) == 0:
            raise ConfigError(
                f"里程碑 '{name}' 显式配置了空 alternate_rewards = []——"
                "交替奖励为空却声明该键（与未配置等效却易误导），请删除该键或填写交替项")
        # ISSUE-120：单元素交替列表发 warning（等价于 bonus_reward，疑似笔误）
        if len(alternate_rewards_raw) == 1:
            warnings.warn(
                f"里程碑 '{name}' alternate_rewards 仅 1 项——单元素交替列表等价于 "
                "bonus_reward（% len(...) 恒返回同一项），确认是否笔误（P78，ISSUE-105 通道）")
        # 逐项校验（allow_empty=False——空 {} 项拒，ISSUE-112 规则 2）
        alternate_rewards: list = []
        for _i, item in enumerate(alternate_rewards_raw):
            if not isinstance(item, dict):
                raise ConfigError(
                    f"里程碑 '{name}' alternate_rewards[{_i}] 必须是表（dict），"
                    f"当前为 {type(item).__name__}")
            # ISSUE-112 规则 2：空项 {}（无 cards/resources/random_cards 任一）抛 ConfigError
            if not item:
                raise ConfigError(
                    f"里程碑 '{name}' alternate_rewards[{_i}] 为空项 {{}}——"
                    "至少含 cards/resources/random_cards 之一")
            alternate_rewards.append(
                _validate_reward_dict(item, known_card_ids, allow_empty=False))

        # 代码审查 F3（2026-08-05）：repeat 拒绝字符串 truthy（如 repeat = "false" 被当 True）
        # P78：提前到 offset/alternate_rewards 之前——D6/D7 warning 需判断 repeat
        repeat = m.get('repeat', False)
        if not isinstance(repeat, bool):
            raise ConfigError(
                f"里程碑 '{name}' repeat 必须是布尔值，当前为 {type(repeat).__name__}")

        # ── P78: offset 解析（ISSUE-007——int 拒 bool/float、offset ≥ 0、threshold+offset ≥ 1）──
        offset = m.get('offset', 0)
        if isinstance(offset, bool) or not isinstance(offset, int):
            raise ConfigError(
                f"里程碑 '{name}' offset 必须为整数，当前为 {type(offset).__name__}"
                f"（值 {offset!r}）")
        # ISSUE-501：显式 offset ≥ 0（原「threshold+offset ≥ 1 兜底」数学上不成立——threshold+offset
        # 恒 = 首次触发，GUI 已保证 ≥ 1，永不触发拒绝；须显式 offset ≥ 0 拒绝负 offset）
        if offset < 0:
            raise ConfigError(
                f"里程碑 '{name}' offset 必须 ≥ 0（负 offset 非法——首节点不得早于 threshold），"
                f"当前为 {offset}")
        if threshold + offset < 1:
            raise ConfigError(
                f"里程碑 '{name}' threshold + offset 必须 ≥ 1，当前为 {threshold + offset}")

        # D6：offset × at=N（repeat=False）语义易混淆 → warning（非 ConfigError）
        if offset != 0 and not repeat:
            warnings.warn(
                f"里程碑 '{name}' 配置了 offset={offset} 但 repeat=False（at=N 单次触发）——"
                "offset 仅推后单次触发点（首节点 = threshold+offset），确认语义正确（P78，ISSUE-105 通道）")
        # D7：alternate_rewards × repeat=False 只取 A → warning（非 ConfigError）
        if alternate_rewards and not repeat:
            warnings.warn(
                f"里程碑 '{name}' 配置了 alternate_rewards 但 repeat=False（at=N 单次触发）——"
                "交替序列仅触发一次、只取第一项 A，B 及后续永不使用，确认是否笔误（P78，ISSUE-105 通道）")

        # ── banner 过滤（类型检查；存在性校验推迟到 M9——P61 已落地，见计划）──
        raw_banner = m.get('banner', '')
        if not isinstance(raw_banner, str):
            raise ConfigError(f"里程碑 '{name}' banner 字段必须是字符串（空 = 全部）")

        milestones.append(MilestoneDef(
            name=name,
            threshold=threshold,
            repeat=repeat,
            max_triggers=max_triggers,
            bonus_reward=bonus_reward,
            banner=raw_banner,
            # ── P78 新增（解析期已校验）──
            alternate_rewards=alternate_rewards,
            offset=offset,
        ))

    store.milestone = MilestoneConfig(enabled=True, milestones=milestones)


def validate_resource_lifecycle_rules(rules_raw, resource_ids, banner_until,
                                      permanent_ids=None, enabled=True):
    """校验规则列表并构造 ResourceLifecycleConfig（P77 两入口共用）。

    解析期（_build_resource_lifecycle）与 GUI/外部 config 恢复路径共用同一实现，
    保证「同一非法配置经两入口均被拒」（与 P78 的 _validate_milestone_dict 同纪律）。
    九类校验：到期时刻二选一 / banner 引用与永久池拒绝 / resource_id 存在性 /
    去重 / on_expire 两态 / convert_to 存在性与自环 / 到期与动作成对 / from,to 正整数。

    Args:
        rules_raw: 规则 dict 列表（TOML 解析结果或 config 注入的 dict 列表）。
        resource_ids: 已知资源 id 集合（resource_id 与 convert_to 存在性校验）。
        banner_until: banner id 映射到 available_until（秒）。
        permanent_ids: 归一前永久池 id 集合（拒绝作为到期对齐目标）。
        enabled: 全局开关。

    Returns:
        校验后的 ResourceLifecycleConfig。

    Raises:
        ConfigError: 任一规则非法（显式报错而非静默漂移）。
    """
    from .resource_lifecycle import ResourceLifecycle, ResourceLifecycleConfig

    if not isinstance(rules_raw, list):
        raise ConfigError("resources.lifecycle.rules 必须是数组")

    permanent_ids = set(permanent_ids or set())
    banner_ids = set(banner_until.keys())
    seen_resource: set = set()
    rules: List[ResourceLifecycle] = []
    for idx, item in enumerate(rules_raw):
        if not isinstance(item, dict):
            raise ConfigError(f"resources.lifecycle.rules[{idx}] 必须是表（dict）")
        rid = item.get('resource_id', '')
        if not isinstance(rid, str) or not rid.strip():
            raise ConfigError(f"resources.lifecycle.rules[{idx}] 缺少 resource_id")
        rid = rid.strip()
        if rid in seen_resource:
            raise ConfigError(f"resources.lifecycle: resource_id '{rid}' 重复，一个资源只允许一条生命周期")
        seen_resource.add(rid)
        if rid not in resource_ids:
            raise ConfigError(
                f"resources.lifecycle.rules[{idx}] 的 resource_id '{rid}' 未在 [resources.defs] 中定义")

        has_at = item.get('expire_at') is not None
        has_banner = bool(item.get('expire_with_banner'))
        if has_at == has_banner:
            raise ConfigError(
                f"resources.lifecycle.rules[{idx}] 的 expire_at 与 expire_with_banner 必须二选一")

        expire_at_sec = None
        expire_with_banner = None
        if has_at:
            try:
                expire_at_sec = float(item['expire_at']) * DAY
            except (TypeError, ValueError):
                raise ConfigError(
                    f"resources.lifecycle.rules[{idx}] 的 expire_at 必须为数值（天）")
        else:
            eb = str(item.get('expire_with_banner', '')).strip()
            if not eb:
                raise ConfigError(
                    f"resources.lifecycle.rules[{idx}] 的 expire_with_banner 必须为非空字符串")
            if eb not in banner_ids:
                raise ConfigError(
                    f"resources.lifecycle.rules[{idx}] 的 expire_with_banner '{eb}' 不存在")
            if eb in permanent_ids:
                raise ConfigError(
                    f"resources.lifecycle.rules[{idx}] 的 expire_with_banner '{eb}' 指向永久 Banner"
                    "（归一前无结束时间，需为该 Banner 显式配置 end_day）")
            if banner_until.get(eb) is None:
                raise ConfigError(
                    f"resources.lifecycle.rules[{idx}] 的 expire_with_banner '{eb}' 无可用结束时间")
            expire_with_banner = eb

        on_expire = item.get('on_expire')
        if not isinstance(on_expire, dict) or not on_expire:
            raise ConfigError(
                f"resources.lifecycle.rules[{idx}] 缺少 on_expire 或 on_expire 既不是转换也不是清零"
                "，到期时间与 on_expire 必须成对出现")
        has_convert = 'convert_to' in on_expire
        has_clear = 'clear' in on_expire
        if has_convert == has_clear:
            raise ConfigError(
                f"resources.lifecycle.rules[{idx}] 的 on_expire 必须二选一："
                "转换（convert_to+from/to）或清零（clear）")
        if has_convert:
            tgt = on_expire.get('convert_to', '')
            if not isinstance(tgt, str) or not tgt.strip():
                raise ConfigError(
                    f"resources.lifecycle.rules[{idx}] 的 on_expire.convert_to 必须为非空字符串")
            tgt = tgt.strip()
            if tgt == rid:
                raise ConfigError(
                    f"resources.lifecycle.rules[{idx}] 的 convert_to 不能与 resource_id 相同（自环无意义）")
            if tgt not in resource_ids:
                raise ConfigError(
                    f"resources.lifecycle.rules[{idx}] 的 convert_to '{tgt}' 未在 [resources.defs] 中定义"
                    "（转换目标须为已声明资源，避免 GUI 回填时静默改写目标）")
            fval = on_expire.get('from')
            tval = on_expire.get('to')
            if isinstance(fval, bool) or not isinstance(fval, int):
                raise ConfigError(
                    f"resources.lifecycle.rules[{idx}] 的 on_expire.from 必须为正整数")
            if isinstance(tval, bool) or not isinstance(tval, int):
                raise ConfigError(
                    f"resources.lifecycle.rules[{idx}] 的 on_expire.to 必须为正整数")
            if fval < 1 or tval < 1:
                raise ConfigError(
                    f"resources.lifecycle.rules[{idx}] 的 on_expire.from/to 必须不小于 1")
            on_expire_norm = {'convert_to': tgt, 'from': int(fval), 'to': int(tval)}
        else:
            on_expire_norm = {'clear': True}

        rules.append(ResourceLifecycle(
            resource_id=rid,
            expire_at=expire_at_sec,
            expire_with_banner=expire_with_banner,
            on_expire=on_expire_norm,
        ))

    return ResourceLifecycleConfig(enabled=bool(enabled), rules=rules)


def _save_stop_condition(store: ConfigStore, data: dict) -> None:
    """将 ``store.stop_condition`` 写回 ``data['stop_condition']``（P79 5.6）。

    空树（``None`` / 空字典）**省略段**——不写空表头，load 侧据此规范化为
    ``None``。写出形态由 ``tomli_w`` 自行决定：复合子节点写
    ``[[stop_condition.conditions]]`` 表头，``mode='not'`` 一类节点的子数组可能
    写成内联 ``conditions = [{...}]``，两者**解析后结构相等而 TOML 文本不同**，
    故 8.2 的「写入 → 读取 → 再写入」按解析后的结构比对、不按文本比对。
    """
    tree = getattr(store, 'stop_condition', None)
    if tree:
        data['stop_condition'] = tree


# P79 5.5 第 5 类：resource_threshold 的运算符白名单。
# ResourceThresholdCondition.check 只对这三个值分支求值，其余值（含 => / =< /
# 中文别名 / 空串）一律静默 return False——条件永不成立，用户看不到任何提示。
_RESOURCE_THRESHOLD_OPERATORS = ('<=', '>=', '==')


def _iter_stop_condition_leaves(node):
    """深度优先遍历条件树，产出所有叶子节点。

    带 ``conditions`` 的节点是复合 / 否定节点，不产出自身（其参数区并非叶子参数）。
    """
    if not isinstance(node, dict):
        return
    children = node.get('conditions')
    if children is None:
        yield node
        return
    for child in children:
        yield from _iter_stop_condition_leaves(child)


def _validate_stop_condition_config(data: dict, store: ConfigStore) -> None:
    """P79 5.5 的加载期轻量校验——**一律报 warning、不抛错**。

    抛错会改变既有加载行为（超出本次范围）；校验结果同时写入
    ``store.load_warnings`` 与 stderr——``warnings.warn`` 只落 stderr 且 gui 目录内
    无任何捕获，故必须经前者上浮供 MainWindow 展示。

    ``end_time`` 一律取 ``store.end_time``（core 层共用函数），**不在此复制公式**，
    否则形成第二真相源。本函数必须排在 ``_build_banners`` 之后调用——排在之前时
    ``store.end_time`` 走空输入分支返回 0，下列校验会全量误报。
    """
    def warn(msg: str) -> None:
        store.load_warnings.append(msg)
        warnings.warn(msg)

    end_time = store.end_time

    # ── 形态问题（未声明叶子键 / mode 缺 conditions）──
    # 与保存闸门共用 core 层纯函数，不在此复刻。二者均属「配置没按你写的生效」
    # 而非结构非法，故取「只告警、不阻断加载」的口径，与本节其余校验一致。
    for issue in stop_condition_shape_issues(getattr(store, 'stop_condition', None)):
        warn(issue)

    # ── 校验项 2：死规则（配置白写）──
    if end_time > 0:
        for rule in getattr(store.resource_lifecycle, 'rules', []):
            if rule.expire_at is not None and rule.expire_at > end_time:
                warn(
                    f"[resources.lifecycle] 「{rule.resource_id}」的 expire_at"
                    f"（{rule.expire_at / DAY:.1f} 天）晚于模拟终点"
                    f"（{end_time / DAY:.1f} 天）——该规则永不触发")
        for b in store.banner.banners:
            for lc in getattr(b, 'lifecycle', []):
                if lc.condition == 'time_window' and lc.at > end_time:
                    warn(
                        f"[[banner.lifecycle]] 「{b.id}」的 time_window at"
                        f"（{lc.at / DAY:.1f} 天）晚于模拟终点"
                        f"（{end_time / DAY:.1f} 天）——该规则永不触发")

    # ── 用户条件相关校验（校验项 3 / 第 4 类）──
    for leaf in _iter_stop_condition_leaves(getattr(store, 'stop_condition', None)):
        ctype = leaf.get('type')

        if ctype == 'resource_threshold':
            # 校验项 3：语义陷阱——resource_threshold 以 <= 比较 0
            if leaf.get('operator') == '<=' and leaf.get('threshold') == 0:
                warn(
                    "停止条件 resource_threshold 以 <= 比较 0：资源耗尽在当前引擎中是"
                    "暂态（收入日程会回血），该条件表达的是「首次暂时没钱就收工」而非"
                    "「注定失败」。若需终局判据，请叠加时间维度，如 "
                    "all(资源耗尽, 时间已到某点)")

            # 第 5 类：operator / resource 非白名单值（本项由 4a6 交付）
            # 二者在 GUI 参数区渲染为自由文本（StrParam → QLineEdit），打错一个字
            # 即形成「配了却永不生效的停止条件」。处置取保守方案：解析期记入
            # load_warnings 并给出合法取值集合与当前值，**不改 check() 的求值语义**
            # （非白名单 operator 仍返回 False）、**不在解析期抛错**。
            op = leaf.get('operator')
            if op not in _RESOURCE_THRESHOLD_OPERATORS:
                warn(
                    f"停止条件 resource_threshold 的 operator 取值 {op!r} 不在白名单内"
                    f"（合法取值：{' / '.join(_RESOURCE_THRESHOLD_OPERATORS)}）——"
                    f"该条件将恒不成立，模拟只能由硬边界收口")
            res = leaf.get('resource')
            if isinstance(res, str) and res not in store.resource_defs:
                warn(
                    f"停止条件 resource_threshold 的 resource 取值 {res!r} 不在已定义"
                    f"资源中（可用：{', '.join(sorted(store.resource_defs)) or '（无）'}）"
                    f"——查询恒取 0，该条件将退化为常量判据")

        elif ctype in COAXIAL_THRESHOLD_KEYS:
            # 第 4 类：与硬边界同轴条件的阈值早于硬边界
            pkey = COAXIAL_THRESHOLD_KEYS[ctype]
            val = leaf.get(pkey)
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                if val <= 0:
                    warn(
                        f"停止条件 {ctype} 的 {pkey} 为 {val}（未设置或为 0）——"
                        f"模拟将在第 0 轮结束，final_time = 0，_obtainable 系列 GDR "
                        f"的分母随之收窄")
                elif end_time > 0 and val < end_time:
                    warn(
                        f"停止条件 {ctype} 的 {pkey}（{val / DAY:.1f} 天）早于硬边界"
                        f"（{end_time / DAY:.1f} 天）——模拟将提前结束")


def _build_resource_lifecycle(data: dict, store: ConfigStore) -> None:
    """[resources.lifecycle] 解析为 store.resource_lifecycle（P77）。

    只做 TOML 段定位与 store 上下文提取，九类校验委托
    validate_resource_lifecycle_rules（与 GUI/外部 config 恢复路径共用）。
    """
    from .resource_lifecycle import ResourceLifecycleConfig

    raw = data.get('resources', {}).get('lifecycle')
    if raw is None:
        store.resource_lifecycle = ResourceLifecycleConfig(enabled=True, rules=[])
        return
    if not isinstance(raw, dict):
        raise ConfigError("resources.lifecycle 必须是表（dict）")
    enabled = raw.get('enabled', True)
    if not isinstance(enabled, bool):
        raise ConfigError("resources.lifecycle.enabled 必须是布尔值")

    store.resource_lifecycle = validate_resource_lifecycle_rules(
        raw.get('rules', []),
        set(store.resource_defs.keys()),
        {b.id: b.available_until for b in store.banner.banners},
        {b.id for b in store.banner.banners if getattr(b, '_is_permanent', False)},
        enabled,
    )


def _normalize_stop_condition_node(node):
    """递归规范化条件树节点（P79 5.6「空树规范化」）。

    ``conditions`` 为空数组（或所有子节点都被规范化为空）的节点整支丢弃、返回
    ``None``——**不构造空复合节点**。否则 ``mode='all'`` 下 ``all([]) == True``
    会让内层恒真，外层 ``any(用户条件, 硬边界)`` 短路，模拟在 iteration 0 结束
    （``final_time = 0`` / ``total_draws = 0``，``_obtainable`` 系列 GDR 的分母
    随之塌缩为 1）。

    注：``mode='not'`` 节点的唯一子节点若被规范化为空，该否定节点一并丢弃——
    保守取向是「少一个分支」而非「把否定变成恒真」。
    """
    if not isinstance(node, dict):
        raise ConfigError(
            f"stop_condition 的节点必须是表（dict），收到 {type(node).__name__}")

    if not node:
        # 空表 = 无节点。顶层命中「裸表头」（[stop_condition] 下无任何键，TOML 解析
        # 为 {}）；子节点命中 conditions 里的空表项。**必须在此收口**：否则 {} 会被
        # 下方当作「叶子节点」原样返回，store.stop_condition 变成 {}——运行时行为与
        # None 相同（create_stop_condition 对 falsy 返回 None），但规范化摘要不同
        # （'{}' vs ''），两个行为一致的配置因而得到不同 config_hash，可比性分析
        # 误判为「配置不同」（计划 5.6「空树规范化」三形态之二）。
        return None

    children = node.get('conditions')
    if children is None:
        return dict(node)          # 叶子节点：type + 平铺参数

    if not isinstance(children, list):
        raise ConfigError("stop_condition 的 conditions 必须是数组")

    kept = []
    for child in children:
        norm = _normalize_stop_condition_node(child)
        if norm is not None:
            kept.append(norm)
    if not kept:
        return None

    out = dict(node)
    out['conditions'] = kept
    return out


def _build_stop_condition(data: dict, store: ConfigStore) -> None:
    """``[stop_condition]`` 段解析为 ``store.stop_condition``（P79 5.6）。

    存**递归嵌套表**（不存表达式字符串——表达式只是 GUI 的编辑视图）：复合节点带
    ``mode``（``any`` / ``all``）+ ``conditions``，否定节点 ``mode='not'`` 恰带一个
    子节点，叶子节点带 ``type`` + 平铺参数（无 ``conditions``）。

    **空树规范化**：段缺失 / 顶层节点为空 / ``conditions`` 为空数组一律置
    ``None``，使 ``env.stop_condition`` 为 ``None``、由 ``_run_single`` 退化为单一
    硬边界——与接线前逐字段等价。
    """
    raw = data.get('stop_condition')
    if raw is None:
        store.stop_condition = None
        return
    if not isinstance(raw, dict):
        raise ConfigError(
            f"stop_condition 必须是表（dict），收到 {type(raw).__name__}")
    store.stop_condition = _normalize_stop_condition_node(raw)


def _save_resource_lifecycle(store: ConfigStore, data: dict) -> None:
    """将 store.resource_lifecycle 写回 data['resources']['lifecycle']（P77）。

    两档条件写键：
    - enabled==False 恒写（保留关闭态，避免往返丢失）
    - enabled==True 且 rules 非空才写段，空列表省略段
    """
    lc = getattr(store, 'resource_lifecycle', None)
    if lc is None:
        return
    if not lc.enabled:
        # 关闭态恒写（rules 可空亦保留开关）
        rules_out = []
        for r in lc.rules:
            item = {'resource_id': r.resource_id}
            if r.expire_at is not None:
                item['expire_at'] = float(r.expire_at) / DAY
            elif r.expire_with_banner:
                item['expire_with_banner'] = r.expire_with_banner
            item['on_expire'] = dict(r.on_expire) if r.on_expire else {}
            rules_out.append(item)
        data['resources']['lifecycle'] = {'enabled': False, 'rules': rules_out}
        return
    if not lc.rules:
        return
    rules_out = []
    for r in lc.rules:
        item = {'resource_id': r.resource_id}
        if r.expire_at is not None:
            item['expire_at'] = float(r.expire_at) / DAY
        elif r.expire_with_banner:
            item['expire_with_banner'] = r.expire_with_banner
        item['on_expire'] = dict(r.on_expire) if r.on_expire else {}
        rules_out.append(item)
    data['resources']['lifecycle'] = {'enabled': True, 'rules': rules_out}


def _expand_soft_to_deltas(btype: str, start, end, increment, func: str = 'linear') -> tuple:
    """将 soft_interval / soft_additive 语法糖展开为 deltas。

    deltas 为 RLE 格式 ((段长, 每抽增量), ...)，增量单位为「百分点」，由
    SoftStepBehavior._cumulative_boost() 消费：第 n 抽的 boost = 前 n 段累计
    （段内线性，逐抽递增）。

    首段长度为 start-1 而非 start（§3.4.1 修正 ②：start 含首抽）：
    counter == start-1 时 boost 仍为 0，counter == start 时已拿到第一档增量。

    两种语法糖的端点语义不同（2026-10-06 用户裁决）：

    soft_interval（指定头尾）：`start` 是开始提升的那一抽，`end` 是**到达
      100% 的那一抽**，两端都含，故档数 n_steps = end - start + 1，
      inc = 100/n_steps。100% 恰好落在 `end`。
      例：start=73, end=90 → ((72, 0.0), (18, 5.555556))，第 73 抽起、
      第 90 抽满。end < start 时兜底为 e = s（单档 100%）。
      边界：start=0 与 start=1 的首段都被 max(0, ...) 夹为 0 长，二者的
      差别只在档数，即 start=0 等价于「start=1 且 end 加 1」。

    soft_additive（指定起始点与增量）：只按 increment 累加，**哪一抽累计到
      100% 就是哪一抽**，不设终点。n_steps = int(100/increment) + 1，
      即跨过 100% 所需的档数再多一档，使末档不被 _cumulative_boost() 的
      min(boost, 100) 提前截断（多出的一档在封顶后无副作用）。
      increment <= 0 时退化为单档 n_steps=1。
    """
    if btype == 'soft_interval':
        s = int(start) if start else 0
        e = int(end) if end else 90
        if e < s:
            e = s                    # 非法区间兜底：退化为单档 100%
        n_steps = e - s + 1          # 两端都含：首档落 start，100% 落 end
        inc = 100.0 / n_steps
        return ((max(0, s - 1), 0.0), (n_steps, round(inc, 6)))

    if btype == 'soft_additive':
        s = int(start) if start is not None else 0
        inc = float(increment) if increment is not None else 6.0
        # 计算达到 100% 所需的抽数（封顶）
        if inc > 0:
            n_steps = int(100.0 / inc) + 1
        else:
            n_steps = 1
        return ((max(0, s - 1), 0.0), (n_steps, inc))

    # func 参数在 P55 后不再支持——仅 linear
    return ()


def _parse_deltas_value(value) -> Optional[tuple]:
    """解析 deltas 值 → tuple[tuple[int, float], ...] 或 None。"""
    if value is None:
        return None
    if isinstance(value, (tuple, list)):
        result = []
        for seg in value:
            if isinstance(seg, (tuple, list)) and len(seg) >= 2:
                result.append((int(seg[0]), float(seg[1])))
        return tuple(result) if result else None
    return None


def _parse_state_probs(value) -> Optional[tuple]:
    """解析 cr_state_probs → tuple[float, ...] 或 None。"""
    if value is None:
        return None
    if isinstance(value, (tuple, list)):
        return tuple(float(v) for v in value)
    return None


def _deltas_to_soft_interval(deltas: tuple) -> tuple:
    """deltas → (soft_start, soft_end) 反向还原。

    仅当 deltas 符合 soft_interval 模式时可用：((N, 0.0), (M, inc))，
    即恰两段、首段增量为 0（首段是「未起步」区间，其长度即 start-1）。
    返回 (start, end) 或 None（若无法还原）。

    例：((72, 0.0), (18, 5.555556)) → (73, 90)

    边界：首段长为 0 时无从判断它来自 start=0 还是 start=1（两者都被
    max(0, ...) 夹为 0），一律还原为 start=1，并把 end 同步加 1 以保住
    档数 n_steps。还原结果与原始 start=0 展开出的 deltas 逐段相同，
    故行为不变（例：(0, 10) → (1, 11)，两者 deltas 均为 ((0, 0.0), (11, 100/11))）。

    调用方：当前仅测试（生产路径的 TOML 写回直接取 PityDef.soft_start/
    soft_end，不经本函数）。
    """
    if not deltas or len(deltas) != 2:
        return None
    n1, inc1 = deltas[0]
    n2, inc2 = deltas[1]
    if inc1 != 0.0:
        return None  # 首段增量非零——非 soft_interval 模式
    return (n1 + 1, n1 + n2)


# ── 与 pity.py 重复的两组 btype 集合（各存一份，靠测试防漂移）──
# 软保底后缀型：deltas 由 SoftPityMixin 独立展开，不经 PityDef.deltas。
# 事件驱动型：S6a 之前 `retire_on_scope_draw` 对其不适用（`_build_pity` 据此硬拒）；
# H3 删除该拒绝分支后本拷贝**已无消费点**，按 `TestDuplicatedConstants` 的
# 「不得删、也不得改内容」纪律保留（AUDIT-BREAK-10），作用退化为防漂移守卫。
# 对应 `pity.py` 的模块级 `_SOFT_SUFFIX_TYPES` / `pity_primitives._EVENT_DRIVEN_TYPES`，
# 两者由 tests/core/test_pity_config_toml.py::TestDuplicatedConstants 钉住相等。
# P64 S1a：pity 侧两个 `_*_TYPES` 已升为 `pity_primitives` 的模块级常量，
# `_EVENT_DRIVEN_TYPES` 的内容按 ISSUE-105 追加了 `rotating_inverse`（通用机制补充，
# 不对应任何游戏；事件驱动型），本拷贝**同批补齐**以维持等值断言——副作用只有一条：
# S6a 之前「`rotating_inverse` + `retire_on_scope_draw`」也走本文件的 H3 硬拒；
# S6a 起两者都放行（语义一致，该类型本就是事件驱动型），本拷贝的消费分支已在 S6a 删除。
_SOFT_SUFFIX_TYPES = frozenset({'rotating_soft', 'rotating_cr_soft', 'targeted_soft'})
_EVENT_DRIVEN_TYPES = frozenset({'rotating', 'rotating_soft', 'rotating_cr',
                                 'rotating_cr_soft', 'targeted', 'targeted_soft',
                                 'rotating_inverse'})


def _sugar_matches_deltas(p, btype: str) -> bool:
    """语法糖参数展开后是否与 p.deltas 逐段相同（读写优先级一致性守卫）。

    读取侧 `if 'deltas' in p:` 优先于语法糖展开；若写回侧无条件优先语法糖，
    则「同时写了 deltas 与 start/end」的配置经一次往返就丢掉 deltas、改用
    语法糖，引擎行为随之改变（实测 soft_interval + deltas=[[10,1.0],[5,2.0]]
    + start=73/end=90：往返前 ((10,1.0),(5,2.0))，往返后 ((72,0.0),(18,5.555556))）。
    故写回语法糖的前提是它展开后与 p.deltas 逐段相同；否则改走 deltas 分支。

    `start` 缺失时返回 False（无语法糖可写）。`end` / `increment` 缺失时
    按读取侧同样的默认值展开，从而保住「只写了 start」这类配置的形式。
    """
    if p.deltas is None or p.soft_start is None:
        return False
    if btype == 'soft_interval':
        expanded = _expand_soft_to_deltas(btype, p.soft_start, p.soft_end, None)
    else:
        expanded = _expand_soft_to_deltas(btype, p.soft_start, None, p.soft_increment)
    return expanded == p.deltas


def _write_sugar_form(p, btype: str) -> bool:
    """写回侧用语法糖（start / end / increment）表达 p 的爬升是否无损。

    两种情形成立（其余情形写回 `deltas` 本体）：

    ① **`p.deltas is None`**——此时语法糖是**唯一**可写的形态。读取侧的
       `_build_pity` 只在 `deltas` 键缺席时才用语法糖展开，故写回语法糖后
       重载得到同一份 deltas。GUI 内部构造的 `PityDef` 恒属此类（`deltas`
       由 TOML 解析期的 `_expand_soft_to_deltas()` 产生，GUI 只填
       `soft_start` / `soft_end` / `soft_increment`，见 `apply_to_store`）。
       不写回则 start / end 双双丢失：重载后 `_build_pity` 展开不出 deltas，
       `create_behavior()` 不给 `SoftStepBehavior` 传 deltas 实参 → TypeError
       → `PityEngine` 静默丢弃该保底（2026-10-10 实测：GUI 新建的保底保存
       一次再打开，`engine._behavior_list == []`）。
    ② **`_sugar_matches_deltas(p, btype)`**——已有 deltas 且与语法糖展开逐段
       相同，形式可无损换写。

    `soft_start` 缺失时一律 False（无语法糖可写，且 `entry['start']` 会写 None）。
    """
    if p.soft_start is None:
        return False
    return p.deltas is None or _sugar_matches_deltas(p, btype)


def _pitydef_to_toml(p) -> dict:
    """P55：PityDef → TOML dict（round-trip 可逆）。"""
    entry = {'name': p.name, 'type': p.btype, 'scope': p.scope}

    # 核心参数
    if p.threshold is not None:
        entry['threshold'] = p.threshold
    if p.target_featured:
        entry['target_featured'] = True
    if p.reset:
        entry['reset'] = p.reset
    if p.pools != ('*',):
        # P61（ISSUE-328）：pools=()（空勾选 = 不绑定任何池）必须显式写出 pools = []
        # ——否则重载默认 ('*',) 语义反转（不绑定 → 绑定全部池）
        entry['pools'] = list(p.pools)
    # ISSUE-923：条件式逐字段书写，**新字段不会自动带上**。不补这一行，凡不经本
    # 函数之外的路径（CLI / 脚本 / 手工编辑的直读直写）都会在保存时丢掉手写的
    # priority（默认值 0 与「缺键」在解析侧等价，丢失无任何报错）。非默认才写
    # （round-trip 纪律）。
    # **注意丢失点的位置**（S4-4 审查 minor 订正）：写成「GUI 加载 → 保存」是不准的。
    # GUI 路径上该字段在**更早**的两处字段表就没了（`config_panel.py` 的
    # `apply_to_store` 逐字段重建 `PityDef` 与 `_refresh_from_store_impl` 的字段表），
    # 根本走不到本行。GUI 侧的同批改造归 S7a（ISSUE-911），本行的作用面只到
    # 本函数的调用方。
    if p.priority:
        entry['priority'] = p.priority
    # ISSUE-032（S4-4）：触发次数上限。与 `priority` 同为「非默认才写」的标量，
    # 同属条件式逐字段书写的漏写面（缺键与 0 在解析侧等价，丢失无任何报错；
    # ISSUE-923 先例，丢失点位置的说明同上）。
    if p.max_triggers:
        entry['max_triggers'] = p.max_triggers

    # 语法糖参数（写出直观形式，前提是它能还原出同一份 deltas；否则写 deltas）
    if p.btype in _SOFT_SUFFIX_TYPES and p.deltas is None and (
            p.soft_start is not None or p.soft_end is not None
            or p.soft_increment is not None):
        # 后缀型的软保底不经 PityDef.deltas 展开——由 SoftPityMixin 在
        # create_behavior() 时独立消费 soft_start / soft_end / soft_increment。
        # 不写回则重载后这三项全为 None，mixin 落到注册表默认值（start=74 /
        # end=90），用户配置被静默改写且无任何提示。
        # 三键各自独立写出：只给 increment 或只给 end 也是合法配置。
        if p.soft_start is not None:
            entry['start'] = p.soft_start
        if p.soft_end is not None:
            entry['end'] = p.soft_end
        if p.soft_increment is not None:
            entry['increment'] = p.soft_increment
    elif p.btype == 'soft_interval' and _write_sugar_form(p, 'soft_interval'):
        entry['start'] = p.soft_start
        if p.soft_end is not None:
            entry['end'] = p.soft_end
    elif p.btype == 'soft_additive' and _write_sugar_form(p, 'soft_additive'):
        entry['start'] = p.soft_start
        if p.soft_increment is not None:
            entry['increment'] = p.soft_increment
    elif p.deltas is not None:
        entry['deltas'] = [list(seg) for seg in p.deltas]

    # 初始状态
    if p.counter_init:
        entry['counter_init'] = p.counter_init
    if p.guaranteed_init:
        entry['guaranteed_init'] = True
    if p.fate_points_init:
        entry['fate_points_init'] = p.fate_points_init
    if p.selected_card_init:
        entry['selected_card_init'] = p.selected_card_init

    # 事件驱动型参数
    if p.cr_counter_threshold is not None:
        entry['cr_counter_threshold'] = p.cr_counter_threshold
    if p.cr_base_rate is not None:
        entry['cr_base_rate'] = p.cr_base_rate
    if p.cr_state_probs is not None:
        entry['cr_state_probs'] = list(p.cr_state_probs)
    if p.fate_threshold is not None:
        entry['fate_threshold'] = p.fate_threshold
    # `is not None` 判据不可省（S4c 审查 minor）：两字段的读侧是 `p.get(k, True)`，而
    # GUI 的缺键形态会给到 `None`（`pd.get('switch_allowed')`）。只写
    # `if not p.switch_allowed` 会把 `None` 当成「非默认」写成 `false`，重载后读成
    # `False`，即「允许中途切换」被往返成「禁止切换」（引擎侧 `None` 的语义是默认
    # True）。与本块写侧过滤修的是同一类「写盘 → 重载自破」。
    if p.switch_allowed is not None and not p.switch_allowed:
        entry['switch_allowed'] = False
    if p.switch_resets_progress is not None and not p.switch_resets_progress:
        entry['switch_resets_progress'] = False

    # 生命周期
    lifecycle = {}
    if p.retire_on_scope_draw:
        lifecycle['retire_on_scope_draw'] = True
    if p.depends_on:
        lifecycle['depends_on'] = p.depends_on
    if lifecycle:
        entry['lifecycle'] = lifecycle

    # P64 S4c：产出按**键契约**过滤（唯一契约源见 `_PITY_COMMON_KEYS` 处说明）。
    # 本函数对 cr_* / fate_* / switch_* / threshold 等类型专用字段是**逐字段无条件
    # 书写**（只看字段是否非默认，不看 btype），而读侧自 S4c 起对未声明键硬拒——
    # 不过滤则「写盘 → 重载」自破。可达路径不止手构 PityDef：GUI 兜底条目经
    # `PityDef(switch_allowed=None)` 让 `not None` 为真，给 soft_interval 条目写出
    # `switch_allowed = false`（2026-10-10 实测）。
    # 被过滤掉的字段对该 btype 本就无消费者（引擎按 btype 取键），故行为不变。
    declared = _pity_declared_keys(p.btype)
    for _key in [k for k in entry if k not in declared]:
        del entry[_key]
    _lc = entry.get('lifecycle')
    if isinstance(_lc, dict):
        for _key in [k for k in _lc if f'lifecycle.{k}' not in declared]:
            del _lc[_key]
        if not _lc:
            del entry['lifecycle']

    return entry


def _build_rarity_defaults(data: dict, store: ConfigStore) -> None:
    """[rarity_defaults] → store.rarity_defaults。

    稀有度键名统一 .lower() 归一化存储——与 rarity_rank 的 .upper() 方向互补。
    .lower() 用于 TOML 段名查找（不分大小写），.upper() 用于展示/排序。

    TOML 格式：
      [rarity_defaults.ssr]
      [[rarity_defaults.ssr.overflow_bands]]
      range = [1, 7]
      resources = { starglitter = 10 }
    """
    raw = data.get('rarity_defaults', {})
    if not raw:
        return

    store.rarity_defaults.clear()
    for rarity_name, rd_config in raw.items():
        key = rarity_name.lower()
        entry: dict = {}
        raw_bands = rd_config.get('overflow_bands', [])
        if raw_bands:
            bands = _parse_overflow_bands_array(raw_bands)
            if bands:
                entry['overflow_bands'] = bands
        if entry:
            store.rarity_defaults[key] = entry


def _build_targets(data: dict, store: ConfigStore) -> None:
    """[[targets]] → store.target_cards"""
    from .config_store import ConfigError
    for t in data.get('targets', []):
        raw_quantity = t.get('quantity', 1)
        if isinstance(raw_quantity, bool) or not isinstance(raw_quantity, int):
            raise ConfigError(
                f'target {t.get("card_id")!r} quantity must be an integer, '
                f'got {raw_quantity!r}'
            )
        quantity = raw_quantity
        if quantity <= 0:
            raise ConfigError(
                f'target {t.get("card_id")!r} quantity must be positive, got {quantity}'
            )
        store.target_cards.append(TargetCardEntry(
            card_id=t['card_id'],
            quantity=quantity,
            pool_ids=list(t.get('pool_ids', [])),
        ))


def _build_strategy(data: dict, store: ConfigStore) -> None:
    """[strategy] → store.strategy_key + store.strategy_params（P69：key + params 格式）。

    P81 §4.1-6：旧 name 格式的兼容分支已删除（save_toml 恒写 key，该分支只对手写旧 TOML
    可达，且会造成「静默换策略」）。命中旧格式或缺 key 时**只告警、不改写**：strategy_key
    保持原值（新建 store 时即为字段默认 'smart'），故加载行为与删除前逐字节等价。
    """
    strat = data.get('strategy', {})
    if not strat:
        return

    # 新格式：key + params
    if 'key' in strat:
        store.strategy_key = str(strat['key'])
        store.strategy_params = dict(strat.get('params', {}))
        return

    # P81 §4.1-6：旧 name 格式不再兼容——只告警、不改写（保留原 fall-through 语义）
    if 'name' in strat:
        msg = (f"strategy 段使用旧 name 格式（name='{strat['name']}'），已不再支持；"
               f"策略将回退默认值 'smart'。请改写为 key = \"...\"。")
    else:
        msg = "strategy 段缺少 key，策略将回退默认值 'smart'。"
    store.load_warnings.append(msg)
    warnings.warn(msg)


def _build_plugins(data: dict, store: ConfigStore) -> None:
    """[plugins] → 设置 StrategyMeta.disabled = True（P69 阶段 4d）。"""
    plugins = data.get('plugins', {})
    disabled_list = plugins.get('disabled', [])
    if not disabled_list:
        return

    from .strategy import STRATEGY_REGISTRY
    for key in disabled_list:
        meta = STRATEGY_REGISTRY.get(key)
        if meta is not None and not meta.internal:
            meta.disabled = True


def _build_weights(data: dict, store: ConfigStore) -> None:
    """[[weights]] 数组表 → store.card_weights"""
    for w in data.get('weights', []):
        cid = w['card_id']
        store.card_weights[cid] = CardWeightEntry(
            desire_weight=float(w.get('desire', 1.0)),
            miss_cost_weight=float(w.get('miss_cost', 1.0)),
            card_value=float(w.get('card_value', 1.0)),
        )


def _build_banners(data: dict, store: ConfigStore) -> None:
    """[[banner]] → store.banner.banners。

    只认 [[banner]]（D3/D4 一次性迁移，无自动包装路径）；旧 [[pools]] 段残留不解析
    （load_toml 检测到残留时显式警告，ISSUE-004）。
    - start_day/end_day（天）→ available_from/until（秒，*DAY，ISSUE-001）
    - max_draws=0（「0=无限制」合法写法）归一化为 None（ISSUE-331）
    - lifecycle time_window.at（模拟内相对天数）*DAY 换算为秒
    - rewards 统一 dict 表示（ISSUE-304）；exchange_card_id 快捷方式 → 100% 单卡分布
    - pool_type/rerun_of 旧键解析时忽略（不报错，ISSUE-012）
    """
    for b in data.get('banner', []):
        banner_id = b['id']
        _raw_end_day = b.get('end_day')
        banner_entry = BannerEntry(
            id=banner_id,
            name=b.get('name', banner_id),
            enabled=b.get('enabled', True),
            max_draws=_normalize_max_draws(b.get('max_draws')),
            available_from=_days_to_sec(b.get('start_day')),
            available_until=_days_to_sec(_raw_end_day),
            # P77：记录归一前永久池标记（end_day 缺省）——归一后 available_until 恒非 None
            _is_permanent=(_raw_end_day is None),
        )

        for bp in b.get('pool', []):
            rewards = _parse_pool_rewards(bp)
            banner_entry.pools.append(BannerPoolEntry(
                id=bp['id'],
                cost=bp.get('cost', 'draw_resource:160'),
                batch_size=bp.get('batch_size', 1),
                excludes_all_pity=bp.get('excludes_all_pity', False),
                max_draws=_normalize_max_draws(bp.get('max_draws')),
                exchange_card_id=bp.get('exchange_card_id'),
                epitomizable_cards=_parse_epitomizable_cards(bp, rewards, banner_id),
                rewards=rewards,
            ))

        for lc in b.get('lifecycle', []):
            banner_entry.lifecycle.append(LifecycleRuleEntry(
                condition=lc['condition'],
                pool=lc.get('pool'),
                at=_lifecycle_at(lc),
                match=lc.get('match', 'card_id'),
                action=lc.get('action', 'switch_to'),
                target=lc.get('target'),
            ))

        store.banner.banners.append(banner_entry)

    # P61（2026-08-04 用户决策）：永久 Banner（available_until=None）解析归一为有限池，
    # 运行时不再出现 None（消除 streaming/pool_end_times/worst_impact_panel 的 None 守卫族）。
    _normalize_permanent_banners(store.banner.banners)


def _normalize_permanent_banners(banners) -> None:
    """永久 Banner（available_until=None）解析归一为有限池（2026-08-04 用户决策）。

    把 available_until=None 的 Banner 归一为「最后一个有结束时间的 Banner 的
    available_until」——运行时按有限池处理，无 None、无需额外守卫。
    全永久组合（无任何有结束时间的 Banner）无法确定模拟期参照 → 拒绝加载。
    空配置（无 banner）跳过——由 load_toml 的空 banner 旧格式警告处理。
    """
    if not banners:
        return
    finite_ends = [b.available_until for b in banners if b.available_until is not None]
    if not finite_ends:
        raise ConfigError(
            "配置中所有 Banner 均为永久（无结束时间 end_day），至少需要一个有 "
            "available_until 的 Banner 作为模拟期参照。")
    last_end = max(finite_ends)
    for b in banners:
        if b.available_until is None:
            b.available_until = last_end


def _normalize_max_draws(value) -> Optional[int]:
    """TOML/UI 层「0=无限制」归一化为运行时 None 哨兵（ISSUE-331）。

    max_draws=0 直接落引擎则 _total_draws >= 0 恒 True、首抽即自动 exhaust，与语义相反。
    """
    if value is None:
        return None
    v = int(value)
    return None if v <= 0 else v


def _days_to_sec(value) -> Optional[float]:
    """天 → 秒（ISSUE-001）；None（永久 Banner/无窗口）透传 None。"""
    if value is None:
        return None
    return float(value) * DAY


def _lifecycle_at(lc: dict) -> float:
    """lifecycle 阈值解析：time_window 条件以「模拟内相对天数」书写 → 秒（*DAY）。

    P61（ISSUE-009）：抽数条件（pool_draws / banner_draws）的 at 必须为整数——
    浮点阈值会在 int() 截断处产生 1 抽偏差（at=10.5 实际 11 抽才满足、
    pending_transitions 却 int() 截断显示 10），配置错误显式报错而非静默漂移。
    """
    at = lc.get('at', 0.0)
    if lc.get('condition') == 'time_window':
        return float(at) * DAY
    if isinstance(at, float) and not at.is_integer():
        raise ValueError(
            f"lifecycle {lc.get('condition', '')} 的阈值必须为整数抽数，实际 {at}")
    return float(at)


def _parse_pool_rewards(bp: dict) -> List[dict]:
    """[[banner.pool.reward]] → List[dict]（card_id/probability/rarity/featured/resources_gained）。

    exchange_card_id 快捷方式 → 100% 单卡分布。
    """
    if bp.get('exchange_card_id'):
        return [{
            'card_id': bp['exchange_card_id'],
            'probability': 100.0,
            'rarity': 'ssr',
            'featured': True,
        }]
    rewards = []
    for r in bp.get('reward', []):
        entry = {
            'card_id': r['card_id'],
            'probability': r['probability'],
            'rarity': r.get('rarity', 'r'),
            'featured': r.get('featured', False),
        }
        if r.get('resources_gained'):
            entry['resources_gained'] = dict(r['resources_gained'])
        rewards.append(entry)
    return rewards


def _parse_epitomizable_cards(bp: dict, rewards: List[dict], banner_id: str) -> List[str]:
    """epitomizable_cards 解析 + 校验（card_id 在 rewards 中，P56）。"""
    raw = bp.get('epitomizable_cards', [])
    if not raw:
        return []
    reward_ids = {r['card_id'] for r in rewards}
    for cid in raw:
        if cid not in reward_ids:
            raise ConfigError(
                f"池子 '{banner_id}.{bp['id']}' 的 epitomizable_cards 中包含 "
                f"未在 distribution 中出现的卡牌 '{cid}'——请检查卡牌 ID 拼写或将该卡加入池子分布"
            )
    return list(raw)


def _parse_overflow_bands_array(raw_bands: list) -> Optional[List[OverflowBand]]:
    """解析 [[card.overflow_bands]] 数组 → List[OverflowBand]。

    TOML 格式：
      [[card.overflow_bands]]
      range = [1, 1]
      resources = { yellow_cert = 1 }

    range[1] 可以是整数或字符串 "inf"（→ None）。
    返回 None 若数组为空或全部区间无效。
    """
    bands: List[OverflowBand] = []
    for entry in raw_bands:
        rng = entry.get('range', [])
        if not rng or len(rng) < 2:
            continue
        min_val = int(rng[0])
        max_raw = rng[1]
        if isinstance(max_raw, str) and max_raw.strip().lower() == 'inf':
            max_val = None
        else:
            max_val = int(max_raw)
        resources = dict(entry.get('resources', {}))
        bands.append(OverflowBand(min=min_val, max=max_val, resources=resources))
    return bands if bands else None


def _build_card_overflow_map(store: ConfigStore) -> None:
    """构建 card_overflow_map——确定每张卡的最终分段表。

    优先级：卡片显式配置 > 稀有度默认。
    稀有度默认键名已统一为 .lower()——查找时同样 .lower() 归一化。
    """
    store.card_overflow_map.clear()
    rarity_defaults = store.rarity_defaults  # 键名已 .lower()

    for card_def in store.card_defs:
        if card_def.overflow_bands:
            store.card_overflow_map[card_def.card_id] = list(card_def.overflow_bands)
        else:
            rarity_key = card_def.rarity.lower()
            rd = rarity_defaults.get(rarity_key, {})
            default_bands = rd.get('overflow_bands', [])
            if default_bands:
                store.card_overflow_map[card_def.card_id] = list(default_bands)


def _validate_selected_card_init(store) -> None:
    """定轨目标必须是绑定池 `scope` 内的卡（2026-10-27 口径，不要求 featured）。

    `targeted` 同时承载「UP 定轨」（目标为 UP 卡）与「自选」（目标常是常驻卡，池里不标
    featured），故只要求目标 ∈ 该池该稀有度的卡集；若该池声明 `epitomizable_cards`，则候选集
    是权威、目标须 ∈ 该集合。池外卡在加载期硬拒。`pools` 通配匹配到的**每个**池都必须含该目标。
    排除 `_no_card`（资源池/兑换池的占位卡）。匹配不到任何池时只记 warning；注意该配置随后仍会被
    `PityEngine` 的「未绑定保底」守卫硬拒（retreat 截断后会裁掉这类保底）。
    """
    import fnmatch
    from .config_store import ConfigError
    banners = getattr(getattr(store, 'banner', None), 'banners', None) or []
    for pdef in (getattr(getattr(store, 'pity', None), 'pities', None) or []):
        if getattr(pdef, 'btype', '') not in TARGETED_TYPES:
            continue
        sel = getattr(pdef, 'selected_card_init', None)
        if not sel:  # 2026-10-27：'' / 0 等 falsy 视为「未定轨」（与 _build_pity_state_init / PityEngine 同口径）
            continue
        if sel == '_no_card':
            raise ConfigError(
                f"保底 '{pdef.name}' 的 selected_card_init='_no_card' 非法：_no_card 是资源池/兑换池占位卡")
        pats = getattr(pdef, 'pools', ('*',)) or ('*',)
        scope = getattr(pdef, 'scope', 'ssr')
        matched = 0
        for b in banners:
            for bp in getattr(b, 'pools', []) or []:
                key = f"{b.id}.{bp.id}"
                if not any(fnmatch.fnmatch(key, p) for p in pats):
                    continue
                matched += 1
                # 2026-10-27 口径（用户裁定）：定轨目标只需 ∈ 该池该稀有度的**卡集**，
                # 不要求 featured——targeted 同时承载「UP 定轨」与「自选」（自选目标常是常驻卡）。
                # 若该池声明了 epitomizable_cards，则候选集是权威，目标须 ∈ 该集合。
                scope_cards = {r.get('card_id') for r in (bp.rewards or [])
                               if str(r.get('rarity', '')).lower() == scope}
                if sel not in scope_cards:
                    raise ConfigError(
                        f"保底 '{pdef.name}' 的 selected_card_init='{sel}' 不是池 '{key}' 的 "
                        f"scope='{scope}' 卡；定轨目标必须选该池该稀有度的卡")
                _epi = set(getattr(bp, 'epitomizable_cards', []) or [])
                if _epi and sel not in _epi:
                    raise ConfigError(
                        f"保底 '{pdef.name}' 的 selected_card_init='{sel}' 不在池 '{key}' 的 "
                        f"epitomizable_cards 中；定轨目标必须是该池可定轨候选之一")

        if matched == 0:
            store.load_warnings.append(
                f"保底 '{pdef.name}' 的 pools={pats!r} 未匹配到任何池；定轨目标 '{sel}' 不会生效")


def _warn_targeted_cross_banner(store) -> None:
    """定轨保底绑定到多个 banner 时提示「每期一个独立保底名」。

    官方「神铸定轨」的命定值**不跨期继承**（手册 :206）。本引擎的保底状态按 pity 名
    存放、默认无条件继承，故跨期隔离由**配置纪律**表达：每个 banner 配一个独立保底名。
    一个 targeted 保底的 `pools` 匹配到多个 banner 时，命定值会跨期继承，与官方口径不符，
    故在加载期给出可执行的提示（不硬拒——共享命定值在某些建模下可能是有意的）。
    """
    import fnmatch
    banners = getattr(getattr(store, 'banner', None), 'banners', None) or []
    if len(banners) <= 1:
        return
    for pdef in (getattr(getattr(store, 'pity', None), 'pities', None) or []):
        if getattr(pdef, 'btype', '') not in TARGETED_TYPES:
            continue
        pats = getattr(pdef, 'pools', ('*',)) or ('*',)
        hit = set()
        for b in banners:
            for bp in getattr(b, 'pools', []) or []:
                key = f"{b.id}.{bp.id}"
                if any(fnmatch.fnmatch(key, p) for p in pats):
                    hit.add(b.id)
        if len(hit) > 1:
            store.load_warnings.append(
                f"保底 '{pdef.name}'（{pdef.btype}）绑定到 {len(hit)} 个 banner（{sorted(hit)}）；"
                "定轨命定值不跨期继承，建议每个 banner 配置一个独立保底名，"
                "否则命定值会继承到下一期。")


def _backfill_card_pools(store: ConfigStore) -> None:
    """从池子分布逆向推导每张卡属于哪些池子，回填 card_defs[i].pools。

    旧 schedule.txt → _load_schedule 的等价逻辑：
    pool.distribution 中每出现一张卡，就把该 pool_id 加入对应的
    card_defs 条目。distribution 已在 _build_banners 中展开为具体
    卡牌 ID（含 exchange_card_id 快捷方式展开），因此无需再做展开。
    """
    card_index = {cd.card_id: i for i, cd in enumerate(store.card_defs)}
    for pool in store.pools:
        for dist_entry in pool.distribution:
            cid = dist_entry.card_id
            if cid in card_index and cid != '_no_card':
                idx = card_index[cid]
                if pool.pool_id not in store.card_defs[idx].pools:
                    store.card_defs[idx].pools.append(pool.pool_id)
