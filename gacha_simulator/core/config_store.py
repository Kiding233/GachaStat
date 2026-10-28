import datetime as _dt
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any

from .overflow import OverflowBand
from .resource_lifecycle import ResourceLifecycleConfig

# P61：秒/天换算——Banner 时间窗口（秒，§3.13.4）与展平视图 start_day/end_day（天）换算。
# 每个模块自带一份（banner.py/resource_gain.py 等同口径），config_store 展平视图消费。
DAY = 86400


class ConfigError(ValueError):
    """配置解析或校验错误。"""


@dataclass
class PoolDistEntry:
    card_id: str
    probability: float
    rarity: str = 'R'
    featured: bool = False
    resources_gained: Dict[str, float] = field(default_factory=dict)


def derive_pool_type_from_distribution(dist) -> str:
    """由展平视图 distribution 推导旧 pool_type 三值（§3.13.1，ISSUE-002）。

    与 core/pool.py 的 output/random 推导语义等价，但消费扁平 PoolEntry.distribution
    （PoolDistEntry，概率百分制）：
      output = 'resource' if 全部 card_id == '_no_card' else 'card'（空列表同样视作 resource）
      random = bool(dist) and (len(dist) > 1 or dist[0].probability < 100.0)
    output='resource' → '资源'；output='card' and not random → '兑换'；其余 → '角色'。
    """
    output = 'resource' if all(d.card_id == '_no_card' for d in dist) else 'card'
    random = bool(dist) and (len(dist) > 1 or dist[0].probability < 100.0)
    if output == 'resource':
        return '资源'
    if output == 'card' and not random:
        return '兑换'
    return '角色'


@dataclass
class PoolEntry:
    enabled: bool = True
    pool_id: str = ''
    name: str = ''
    start_day: int = 0
    end_day: int = 21
    cost: str = 'draw_resource:160'
    distribution_template: str = ''
    bindings: Dict[str, str] = field(default_factory=dict)
    target_specs: List[tuple] = field(default_factory=list)
    exchange_card_id: Optional[str] = None
    distribution: List[PoolDistEntry] = field(default_factory=list)
    batch_size: int = 1
    # 2026-10-28（第三道 debug）：worst_impact 合成池需要它们，此前展平视图丢弃，
    # 参照池的 excludes_all_pity / max_draws 在派生池上退化为默认值。
    excludes_all_pity: bool = False
    max_draws: Optional[int] = None
    featured_card_ids: List[str] = field(default_factory=list)
    epitomizable_cards: List[str] = field(default_factory=list)      # ← P56


# ── P61（Ph3）：Banner 数据模型 ─────────────────────────────────────
# store.banner 是运行时唯一数据源（D3/D4 裁决）。pool_type/rerun_of 已退役
# （§3.13.1 类型→推导属性 output/random、§3.13.2 复刻→卡出现时间线），
# BannerPoolEntry 不建模这两个字段。

@dataclass
class BannerPoolEntry:
    """Banner 内部池——从 TOML [[banner.pool]] 解析"""
    id: str                              # "main" | "free_10pull" | "step2"
    cost: str                            # TOML 字符串，如 "orundum:600"（必填）
    batch_size: int = 1                  # 每次抽取连数
    excludes_all_pity: bool = False
    max_draws: Optional[int] = None     # None=无上限；TOML/UI 层「0=无限制」在解析边界归一化为 None
    exchange_card_id: Optional[str] = None                  # 兑换快捷方式（同旧 [[pools]]，写入后生成 100% 单卡分布）
    epitomizable_cards: List[str] = field(default_factory=list)  # P56 定轨候选卡
    rewards: List[dict] = field(default_factory=list)       # [[banner.pool.reward]] 解析——元素统一为 dict
                                                            # （card_id/probability/rarity/featured/resources_gained）；
                                                            # 一次性迁移后 rewards 统一 dict 表示（ISSUE-304）
    # output/random 不配置——从 rewards 推导（见 §3.13.1）


@dataclass
class LifecycleRuleEntry:
    """声明式转换规则——从 TOML [[banner.lifecycle]] 解析"""
    condition: str                       # "pool_draws" | "banner_draws"
                                         # | "card_obtained" | "pool_exhausted"
                                         # | "time_window"
    pool: Optional[str] = None           # 条件关联的 pool id（card_obtained 时为匹配目标）
    at: float = 0.0                      # 阈值（pool_draws/banner_draws 为整数抽数；time_window 为浮点【秒】——
                                         # TOML/UI 层以「模拟内相对天数」书写、解析边界 *DAY 换算为秒）
    match: str = "card_id"               # card_obtained 的匹配方式："card_id" | "rarity"
    action: str = "switch_to"            # "switch_to" | "exhaust_banner"
    target: Optional[str] = None         # 切换目标 pool id（action=switch_to 时必填）


@dataclass
class BannerEntry:
    """单个 Banner 定义——从 TOML [[banner]] 解析"""
    id: str
    name: str
    enabled: bool = True            # banner 模式 enabled 语义：[[banner]] 的 pool 默认 enabled=True
    max_draws: Optional[int] = None     # None=无上限；TOML/UI 层「0=无限制」在解析/保存边界归一化为 None
    available_from: Optional[float] = None
    available_until: Optional[float] = None
    pools: List[BannerPoolEntry] = field(default_factory=list)
    lifecycle: List[LifecycleRuleEntry] = field(default_factory=list)
    # P77：归一前原始「永久池」标记（TOML 缺 end_day）。归一后 available_until 恒非 None，
    # 无法据此区分永久池，故保留原始标记供 expire_with_banner 校验与 GUI 下拉过滤同口径判定。
    _is_permanent: bool = False


@dataclass
class BannerConfig:
    """Banner 配置容器"""
    banners: List[BannerEntry] = field(default_factory=list)


def resolve_banner_end_time(banners) -> float:
    """由 banner 列表求模拟时间线终点（秒）——P79 5.5 定死的单一实现点。

    GUI（读 ``ConfigStore.end_time``）、``SimulationEnvBuilder.from_config_store``
    与解析期校验三处一律调用本函数，**不得各自复制公式**——否则形成第二真相源，
    GUI 侧与 builder 侧各引一处即分叉。

    规则：取所有 banner 的 ``available_until`` 最大值；``available_until`` 为
    ``None`` 者按 ``available_from + 21 * DAY`` 兜底；空输入返回 ``0.0``。

    **21 天兜底分支是防御性保留，当前无可达生产路径。**
    ``_normalize_permanent_banners``（config_toml）有三个调用点
    （``load_toml`` 经 ``_build_banners`` 内部末尾、``ConfigPanel.set_config``、
    ``ConfigPanel.apply_to_store``），已覆盖全部 ``ConfigStore`` 生产路径，归一后
    所有 banner 的 ``available_until`` 均非 None。若将来有调用方在归一化前读原始
    banner 列表、或归一化位置被提前，该分支即生效。

    入参为鸭子类型：``BannerEntry``（``ConfigStore.banner.banners``）与
    ``PoolSchedule``（``from_config_store`` 内的日程表）都满足该接口。
    """
    ends = []
    for b in (banners or []):
        until = getattr(b, 'available_until', None)
        if until is not None:
            ends.append(until)
        else:
            ends.append((getattr(b, 'available_from', None) or 0) + 21 * DAY)
    return max(ends) if ends else 0.0


@dataclass
class PityDef:
    """P55 扁平化：全部独立类型字段（由 P55 之前的 6 字段旧格式 + param 分裂而来）。

    旧字段（params/target_distribution/reset_condition）已移除。
    counter_init 从 PityConfig 全局移至每条 PityDef。

    **字段数以 `dataclasses.fields(PityDef)` 为准**，本注释不再复述具体数字——
    P64 AUDIT-BREAK-1 之前「按数字复述」的写法是「枚举式透传」的同源病根：
    每加一个字段就要改四处注释与三处透传点，漏一处即静默落回默认值。
    配置到引擎的三处透传点（`batch_simulator` 的 `pentry` / `_PityDef` 重建、
    `retreat_config` 的浅拷贝）已改造为字段驱动，见 §3.6 AUDIT-BREAK-1。
    """
    name: str
    btype: str = 'soft'
    # ── 核心参数（按 btype 选填） ──
    scope: str = 'ssr'
    target_featured: bool = False
    deltas: Optional[tuple] = None             # soft_step 专用——RLE 分段
    threshold: Optional[int] = None            # hard 专用
    # ── 初始状态 ──
    counter_init: int = 0
    guaranteed_init: bool = False              # rotating 家族大保底初始状态
    fate_points_init: int = 0                  # targeted 家族命定值初始值
    selected_card_init: Optional[str] = None   # P56：targeted 家族初始定轨卡片 ID
    # ── 语法糖参数（解析后展开为 deltas） ──
    soft_start: Optional[int] = None           # soft_interval / soft_additive
    soft_end: Optional[int] = None             # soft_interval
    soft_increment: Optional[float] = None     # soft_additive
    soft_deltas: Optional[tuple] = None        # 展开前的原始 deltas
    # ── 事件驱动型参数（P56） ──
    cr_counter_threshold: Optional[int] = None
    cr_base_rate: Optional[float] = None
    cr_state_probs: Optional[tuple] = None
    fate_threshold: Optional[int] = None
    switch_allowed: bool = True
    switch_resets_progress: bool = True
    # ── 池子绑定 ──
    pools: tuple = ('*',)
    # ── 生命周期 ──
    retire_on_scope_draw: bool = False
    depends_on: Optional[str] = None
    # 触发次数上限（0 = 不限，零值约定与 MilestoneDef.max_triggers 一致）。
    # 它是 §3.1.3 退役维 `AfterN(N)` 的配置来源，与 `depends_on`（激活维）
    # **正交**：两者同时配置时 `build_lifecycle` 产出 `DependentFiniteActive`，
    # 不存在覆盖关系（§3.1.3 的四组合表）。旧 `retire_on_scope_draw` 是它在
    # N=1 时的特例，且不计数。负值由 `config_toml._build_pity` 拒收。
    max_triggers: int = 0
    # ── 重置条件 ──
    reset: str = ''                            # '' → scope fallback
    # ── 管道顺序（G5 / §3.6） ──
    # **前向声明**：S4b 只落地本字段的定义 / 解析 / 写回，两个消费点尚未接线。
    # 将作为 `PityEngine._resolve_order` 排序键的一环（稀有度 rank 之后、type order
    # 之前）：全 0 时排序结果与接线后默认序一致，显式值覆盖 type 顺序。
    # 消费点（**均属后续块**）：S4-2 的 `Pity(..., priority=pdef.priority)` 构造形参、
    # S6b 的 `_resolve_order` 排序键。接线前全库无 `_priority` 读取点（S4b 审查 low）。
    priority: int = 0


@dataclass
class PityConfig:
    enabled: bool = True
    pities: List[PityDef] = field(default_factory=list)
    # P55：counter_init 已移至每个 PityDef.counter_init


@dataclass
class MilestoneDef:
    """单条里程碑定义——从 TOML [[milestone]] 解析（P58）。

    threshold 触发阈值（抽数）；repeat=False 一次性（at=N）、repeat=True 周期（every=N）；
    max_triggers 最大触发次数（0=无限）；bonus_reward 三字段任意组合
    （cards / resources / random_cards）；banner 精确指向一个 Banner（空 = 全部，P61 协作）。
    P78：alternate_rewards 交替奖励序列（周期触发时按索引循环取奖励，空=原行为）；
    offset 首节点相位偏移（首节点 = threshold + offset，后续每 threshold，仅首节点生效）。
    """
    name: str
    threshold: int = 40
    repeat: bool = False
    max_triggers: int = 0
    bonus_reward: dict = field(default_factory=dict)
    banner: str = ""
    # ── P78 新增（全部带默认值，向后兼容）──
    alternate_rewards: List[dict] = field(default_factory=list)  # 交替奖励序列（空=原行为）
    offset: int = 0            # 首节点相位偏移（0=从 threshold 起，仅首节点生效）


@dataclass
class SelectVoucherDef:
    """自选券候选集定义（P78）——资源 id → 可兑换卡片显式列表。"""
    voucher: str            # 关联资源 id
    cards: List[str] = field(default_factory=list)   # 候选卡片显式列表


@dataclass
class MilestoneConfig:
    """里程碑配置容器（P58）。"""
    enabled: bool = True
    milestones: List[MilestoneDef] = field(default_factory=list)


@dataclass
class GainRule:
    rule_type: str = 'every_n_days'
    param: str = '1'
    gains: Dict[str, float] = field(default_factory=dict)


@dataclass
class DayOverride:
    day: int = 0
    gains: Dict[str, float] = field(default_factory=dict)


@dataclass
class TargetCardEntry:
    card_id: str
    quantity: int = 1
    pool_ids: List[str] = field(default_factory=list)


@dataclass
class CardDefEntry:
    card_id: str
    name: str = ''
    rarity: str = 'r'
    pools: List[str] = field(default_factory=list)
    initial_count: int = 0
    tags: Dict[str, str] = field(default_factory=dict)               # P65：单值标签
    list_tags: Dict[str, List[str]] = field(default_factory=dict)     # P65：多值标签
    overflow_bands: Optional[List[OverflowBand]] = None               # P63：卡片溢出分段表


@dataclass
class CardWeightEntry:
    desire_weight: float = 1.0
    miss_cost_weight: float = 1.0
    card_value: float = 1.0


@dataclass
class ConfigStore:
    card_defs: List[CardDefEntry] = field(default_factory=list)
    resource_defs: Dict[str, str] = field(default_factory=dict)
    banner: BannerConfig = field(default_factory=BannerConfig)
    pity: PityConfig = field(default_factory=PityConfig)
    milestone: MilestoneConfig = field(default_factory=MilestoneConfig)  # ← P58
    select_vouchers: List[SelectVoucherDef] = field(default_factory=list)  # ← P78：自选券候选集
    resource_lifecycle: ResourceLifecycleConfig = field(default_factory=ResourceLifecycleConfig)  # ← P77：限时货币生命周期
    gain_rules: List[GainRule] = field(default_factory=list)
    day_overrides: List[DayOverride] = field(default_factory=list)
    initial_resources: Dict[str, float] = field(default_factory=dict)
    target_cards: List[TargetCardEntry] = field(default_factory=list)
    strategy_key: str = 'smart'
    strategy_params: Dict[str, Any] = field(default_factory=dict)
    _unknown_strategy_raw: Optional[Dict[str, Any]] = None  # 未知 key 降级保留
    # P79：递归条件树（None = 空树 = 仅引擎硬边界收口）。三形态见计划 5.6——
    # 复合节点 {mode: any|all, conditions: [...]}、否定节点 {mode: 'not',
    # conditions: [恰 1 项]}、叶子节点 {type: <registry key>, ...平铺参数}。
    stop_condition: Optional[dict] = None
    # P79：解析期校验告警的载体（5.4 告警通道）。config_toml 的 warnings.warn 只落
    # stderr、gui 目录内无任何捕获，故加载期校验结果一律经此上浮、由 MainWindow 展示。
    load_warnings: List[str] = field(default_factory=list)
    auto_wait: bool = True
    card_weights: Dict[str, CardWeightEntry] = field(default_factory=dict)
    sim_start_date: str = field(default_factory=lambda: _dt.date.today().isoformat())
    simulation_count: int = 1000
    max_workers: int = 4
    seed: int = 42
    _distribution_templates: List[dict] = field(default_factory=list)
    rarity_rank: Dict[str, int] = field(default_factory=dict)       # ← P60：稀有度 → 层级（0=最高）
    rarity_defaults: Dict[str, Any] = field(default_factory=dict)    # ← P63：稀有度默认溢出规则（键名 .lower()）
    card_overflow_map: Dict[str, List[OverflowBand]] = field(default_factory=dict)  # ← P63：card_id → 分段表

    def __post_init__(self):
        # P69：strategy_type 字段已删除，strategy_name → strategy_key。
        # 旧 type→key 映射逻辑不再需要——TOML [strategy] 段直接使用 key。
        pass

    def clear(self):
        self.card_defs.clear()
        self.resource_defs.clear()
        self.banner.banners.clear()
        self.pity = PityConfig()
        self.milestone = MilestoneConfig()                            # ← P58
        self.select_vouchers.clear()                                   # ← P78
        self.resource_lifecycle = ResourceLifecycleConfig()            # ← P77：避免二次加载残留
        self.gain_rules.clear()
        self.day_overrides.clear()
        self.initial_resources.clear()
        self.target_cards.clear()
        self.strategy_key = 'smart'
        self.strategy_params.clear()
        self._unknown_strategy_raw = None
        # P79：字段为可变 dict，须显式置 None。漏改不报错——ConfigStore 无
        # __slots__，写旧字段名会静默新建游离属性，复用同一 store 的二次加载
        # （main_window 导入配置 / webui）会残留上一次的停止条件树。
        self.stop_condition = None
        self.load_warnings.clear()
        self.auto_wait = True
        self.card_weights.clear()
        self.sim_start_date = _dt.date.today().isoformat()
        self.simulation_count = 1000
        self.max_workers = 4
        self.seed = 42
        self._distribution_templates.clear()
        self.rarity_rank.clear()                                      # ← P60
        self.rarity_defaults.clear()                                  # ← P63
        self.card_overflow_map.clear()                                # ← P63

    # ── P79：时间线终点（只读派生值）────────────────────────────────
    @property
    def end_time(self) -> float:
        """模拟时间线终点（秒）。

        P79 5.5：GUI（读 ``self._store.end_time``）与解析期校验的统一读口，
        内部调 ``resolve_banner_end_time``；面板内不得重算。面板 ``_store``
        未就绪时由调用方处理（GUI 侧显示「—」）。
        """
        # 2026-10-28（审查 F6）：与运行时同口径——disabled banner 不参与模拟，
        # 也不应把终点抬高（此前 GUI 显示与加载期校验的终点可能晚于实际模拟终点）。
        _enabled = [b for b in self.banner.banners if getattr(b, 'enabled', True)]
        return resolve_banner_end_time(_enabled)


    # ── P78 读取接口（ISSUE-603 契约）────────────────────────────────
    # GUI 回填（ISSUE-004）与校验（ISSUE-111/116）一律经此接口、禁止直读
    # store.select_vouchers 列表自行扫描。未注册 voucher id 与空候选集
    # 统一返回空列表 []（不抛异常），返回副本（不污染 store）。

    def get_select_voucher_candidates(self, voucher_id: str) -> List[str]:
        """按资源 id 取自选券候选集——未注册/空候选集返回空列表 []，返回副本。"""
        for sv in self.select_vouchers:
            if sv.voucher == voucher_id:
                return list(sv.cards)
        return []

    def is_select_voucher(self, voucher_id: str) -> bool:
        """该资源 id 是否注册为自选券。"""
        return any(sv.voucher == voucher_id for sv in self.select_vouchers)

    # ── P61（Ph3/D3 裁决）：store.pools 只读展平视图 ────────────────
    # store.banner 是运行时唯一数据源；pools 为只读 @property，遍历
    # banner.banners[*].pools[*] 展平为 PoolEntry 列表，供旧读侧消费方
    # （analysis_panel/gacha_panel/gdr 等）零改动读取。无 setter——
    # 写侧统一走 store.banner（config_toml/config_panel/retreat_config）。

    @property
    def pools(self) -> List[PoolEntry]:
        """只读展平视图：遍历 banner.banners[*].pools[*] → PoolEntry 列表。

        - pool_id = {banner_id}.{pool_id}（全限定键，与 card_defs.pools 同键空间，ISSUE-310）
        - name = banner.name（Banner 级 name 唯一，ISSUE-324）
        - start_day/end_day 由 available_from/until（秒）// DAY 换算（ISSUE-333）；
          end_day=None 透传（永久 Banner，ISSUE-002）
        - enabled/distribution/featured_card_ids/epitomizable_cards/exchange_card_id 逐项透传（ISSUE-314）
        - bindings 不透传（BannerPoolEntry 无该字段，ISSUE-334）
        """
        result: List[PoolEntry] = []
        for b in self.banner.banners:
            for bp in b.pools:
                result.append(self._flatten_banner_pool(b, bp))
        return result

    def _flatten_banner_pool(self, b: BannerEntry, bp: BannerPoolEntry) -> PoolEntry:
        """单个 banner pool → 展平 PoolEntry。"""
        return PoolEntry(
            enabled=b.enabled,
            pool_id=f"{b.id}.{bp.id}",
            name=b.name,
            start_day=int(b.available_from // DAY) if b.available_from is not None else 0,
            end_day=int(b.available_until // DAY) if b.available_until is not None else None,
            cost=bp.cost,
            distribution_template='',
            bindings={},
            target_specs=[],
            exchange_card_id=bp.exchange_card_id,
            distribution=[
                PoolDistEntry(
                    card_id=r['card_id'],
                    probability=r['probability'],
                    rarity=r.get('rarity', 'r'),
                    featured=r.get('featured', False),
                    resources_gained=dict(r.get('resources_gained', {})),
                )
                for r in bp.rewards
            ],
            batch_size=bp.batch_size,
            excludes_all_pity=bool(bp.excludes_all_pity),
            max_draws=bp.max_draws,
            featured_card_ids=[r['card_id'] for r in bp.rewards if r.get('featured')],
            epitomizable_cards=list(bp.epitomizable_cards),
        )

    # ── GDR 权重便捷属性 ──────────────────────────────────────────
    # 从 card_weights 提取，供 make_gdr_calculator() 使用。
    # 调用方通过 store.xxx_weights 取值，无需手动搬运 UI 控件。

    @property
    def desire_weights(self):
        """Dict[str, float]: 每张目标卡的抽取意愿权重"""
        return {cid: cw.desire_weight for cid, cw in self.card_weights.items()}

    @property
    def miss_cost_weights(self):
        """Dict[str, float]: 每张目标卡的错失代价权重"""
        return {cid: cw.miss_cost_weight for cid, cw in self.card_weights.items()}

    @property
    def card_value_weights(self):
        """Dict[str, float]: 每张卡的卡牌价值权重"""
        return {cid: cw.card_value for cid, cw in self.card_weights.items()}

    # ── P60 新增：推导属性 + 稀有度解析 ──

    def _parse_rarities(self, data: dict) -> None:
        """从 TOML [rarities].ranks 生成 rarity_rank 映射。
        同一 rank 数组内为平级；rank 0 = 最高。
        默认值：[["SSR"], ["SR"], ["R"]]。
        """
        ranks = data.get("rarities", {}).get("ranks", [["SSR"], ["SR"], ["R"]])
        for rank_idx, tier in enumerate(ranks):
            for rarity_name in tier:
                self.rarity_rank[rarity_name.upper()] = rank_idx
        # 内部格式不变式校验——确保 rank 值连续无空洞
        assert max(self.rarity_rank.values(), default=-1) + 1 == len(set(self.rarity_rank.values())), \
            f"rarity_rank 值不连续：{self.rarity_rank}"
