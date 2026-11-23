from typing import List, Dict, Set, Optional, Callable, Any, NamedTuple, Union, Tuple, TYPE_CHECKING
from dataclasses import dataclass, field
import logging
import math

from .result_types import CompactResult

if TYPE_CHECKING:
    from .config_store import ConfigStore

logger = logging.getLogger(__name__)


class GDRUndefinedError(ValueError):
    """批次中存在未定义样本，标量分析结果不可用。"""


@dataclass(frozen=True)
class GDRResult:
    """GDR 求值结果。

    ``defined=False`` 表示该 GDR 在当前输入上没有定义（空目标、零分母等），
    不是 0，也不是 1，更不是 inf。``value`` 只在 ``defined=True`` 时有意义。
    """

    defined: bool
    value: Optional[float] = None
    reason: str = ''

    @classmethod
    def ok(cls, value: float, reason: str = '') -> 'GDRResult':
        """构造有定义的结果。只接受有限值；inf/nan 不是实值结果。"""
        v = float(value)
        if not math.isfinite(v):
            raise ValueError(
                f'GDRResult.ok requires a finite value, got {v!r}; '
                'use GDRResult.undefined() for a missing value'
            )
        return cls(defined=True, value=v, reason=reason)

    @classmethod
    def undefined(cls, reason: str) -> 'GDRResult':
        return cls(defined=False, value=None, reason=reason)

    def as_float(self) -> float:
        """兼容旧 float API：未定义返回 NaN，调用方必须显式处理。"""
        return self.value if self.defined and self.value is not None else float('nan')


@dataclass(frozen=True)
class GDRBatchResult:
    """一个 GDR 在一批轨道上的结果。

    标量 GDR 是部分函数：只要有一条轨道未定义，整批的标量分布就不存在。
    批次门不剔除未定义样本，而是把整批标为未定义。
    """

    defined: bool
    n_total: int
    n_defined: int
    n_undefined: int
    values: Optional[Tuple[float, ...]] = None
    reasons: Tuple[str, ...] = ()
    reason: str = ''

    @classmethod
    def ok(cls, values, reasons=()) -> 'GDRBatchResult':
        vals = tuple(float(v) for v in values)
        if not vals:
            return cls.undefined(0, 0, 0, reason='empty batch')
        for v in vals:
            if not math.isfinite(v):
                raise ValueError(f'GDRBatchResult.ok requires finite values, got {v!r}')
        return cls(
            defined=True,
            n_total=len(vals),
            n_defined=len(vals),
            n_undefined=0,
            values=vals,
            reasons=tuple(reasons),
        )

    @classmethod
    def undefined(cls, n_total: int, n_defined: int, n_undefined: int,
                  reasons=(), reason: str = '') -> 'GDRBatchResult':
        return cls(
            defined=False,
            n_total=n_total,
            n_defined=n_defined,
            n_undefined=n_undefined,
            values=None,
            reasons=tuple(reasons),
            reason=reason,
        )


@dataclass(frozen=True)
class GDRSuccessResult:
    """一个 GDR 阈值判定在一批轨道上的结果。

    未定义样本既不算成功，也不算失败。只要存在未定义样本，整批成功率未定义。
    """

    defined: bool
    n_total: int
    n_defined: int
    n_undefined: int
    n_success: int
    n_failure: int
    success_rate: Optional[float] = None
    reasons: Tuple[str, ...] = ()
    reason: str = ''

    @classmethod
    def ok(cls, n_total: int, n_success: int, reasons=()) -> 'GDRSuccessResult':
        if n_total < 0 or n_success < 0 or n_success > n_total:
            raise ValueError(
                f'invalid success counts: n_success={n_success}, n_total={n_total}'
            )
        if n_total == 0:
            return cls.undefined(0, 0, 0, reasons=reasons, reason='empty batch')
        return cls(
            defined=True,
            n_total=n_total,
            n_defined=n_total,
            n_undefined=0,
            n_success=n_success,
            n_failure=n_total - n_success,
            success_rate=n_success / n_total,
            reasons=tuple(reasons),
        )

    @classmethod
    def undefined(cls, n_total: int, n_defined: int, n_undefined: int,
                  reasons=(), reason: str = '',
                  n_success: int = 0) -> 'GDRSuccessResult':
        return cls(
            defined=False,
            n_total=n_total,
            n_defined=n_defined,
            n_undefined=n_undefined,
            n_success=n_success,
            n_failure=max(n_defined - n_success, 0),
            success_rate=None,
            reasons=tuple(reasons),
            reason=reason,
        )


@dataclass
class GDRContext:
    target_specs: Dict[str, int]
    ssr_ids: Set[str]
    all_drawable_ids: List[str]
    initial_resources: Dict[str, float]
    resource_gain_per_day: Dict[str, float]
    collection_sets: Dict[str, Set[str]] = field(default_factory=dict)
    weapon_character_map: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """序列化为 JSON 兼容的 dict。Set 类型字段转为 list。"""
        return {
            'target_specs': dict(self.target_specs),
            'ssr_ids': list(self.ssr_ids),
            'all_drawable_ids': list(self.all_drawable_ids),
            'initial_resources': dict(self.initial_resources),
            'resource_gain_per_day': dict(self.resource_gain_per_day),
            'collection_sets': {k: list(v) for k, v in self.collection_sets.items()},
            'weapon_character_map': dict(self.weapon_character_map),
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> 'GDRContext':
        """从 dict 反序列化。list 字段转回 set。"""
        return cls(
            target_specs={str(k): int(v) for k, v in d.get('target_specs', {}).items()},
            ssr_ids=set(d.get('ssr_ids', [])),
            all_drawable_ids=[str(x) for x in d.get('all_drawable_ids', [])],
            initial_resources={str(k): float(v) for k, v in d.get('initial_resources', {}).items()},
            resource_gain_per_day={str(k): float(v) for k, v in d.get('resource_gain_per_day', {}).items()},
            collection_sets={str(k): set(v) for k, v in d.get('collection_sets', {}).items()},
            weapon_character_map={str(k): str(v) for k, v in d.get('weapon_character_map', {}).items()},
        )


def _holding(compact, cid: str) -> int:
    """最终持有总数 = 初始持有 + 本次新获得（2026-10-28，D 面 S2）。"""
    return (int(compact.get('initial_counts', {}).get(cid, 0) or 0)
            + int(compact.get('card_counts', {}).get(cid, 0) or 0))


def _resource_id_known(compact, resource_id: str) -> bool:
    """资源 key 是否在样本里出现过；用于区分“零余额”与“资源 key 拼错”。"""
    for section in ('final_resources', 'total_consumed', 'total_gained',
                    'initial_resources'):
        values = compact.get(section, {})
        if isinstance(values, dict) and resource_id in values:
            return True
    return False


def _positive_targets(target_specs):
    return {cid: qty for cid, qty in target_specs.items() if qty > 0}


def _gdr_target_achievement(compact, target_specs, **kwargs):
    positive = _positive_targets(target_specs)
    total = sum(positive.values())
    if total == 0:
        # 兼容旧 float 入口；定义域判断由 compute_gdr_result 的 wrapper 负责。
        return 0.0
    achieved = sum(min(_holding(compact, cid), qty) for cid, qty in positive.items())
    return achieved / total


def _gdr_target_collection(compact, target_specs, **kwargs):
    positive = _positive_targets(target_specs)
    total_kinds = len(positive)
    if total_kinds == 0:
        # 兼容旧 float 入口；定义域判断由 compute_gdr_result 的 wrapper 负责。
        return 0.0
    collected = sum(1 for cid in positive if _holding(compact, cid) > 0)
    return collected / total_kinds


def _gdr_all_targets(compact, target_specs, **kwargs):
    for cid, qty in _positive_targets(target_specs).items():
        if _holding(compact, cid) < qty:
            return 0.0
    return 1.0


def _gdr_ssr_collection(compact, target_specs, ssr_ids=None, **kwargs):
    # 2026-10-28（审查 F3）：收集率口径是「最终持有」，含初始持有。
    if not ssr_ids:
        return 0.0
    collected = sum(1 for cid in ssr_ids if _holding(compact, cid) > 0)
    return collected / len(ssr_ids)


def _gdr_resource_remaining(compact, **kwargs):
    final_resources = compact.get('final_resources', {})
    resource_id = kwargs.get('resource_id', 'draw_resource')
    return final_resources.get(resource_id, 0)


def _gdr_extra_target(compact, target_specs, **kwargs):
    if not target_specs:
        return 0.0
    extra = 0
    for cid, qty in target_specs.items():
        got = _holding(compact, cid)
        if got > qty:
            extra += got - qty
    return float(extra)


# 2026-10-28（用户裁决）：`pity_triggers` 的语义是「本抽使某保底回到初始状态」
# （重置事件，`Pity.did_fire`），不是「本抽分布被保底改动」。
# 对 counter 型：出 scope/featured 即重置；对事件驱动型：出定轨卡即重置；
# `reset='never'` 恒不触发（与「永不重置」一致）。
def _gdr_non_pity_draws(compact, **kwargs):
    total_draws = compact.get('total_draws', 0)
    pity_triggers = compact.get('pity_triggers', 0)
    return float(total_draws - pity_triggers)


def _gdr_pity_draws(compact, **kwargs):
    return float(compact.get('pity_triggers', 0))


def _gdr_resource_efficiency(compact, target_specs, **kwargs):
    card_counts = compact.get('card_counts', {})
    total_consumed = compact.get('total_consumed', {})
    achieved = sum(min(card_counts.get(cid, 0), qty) for cid, qty in target_specs.items())
    resource_id = kwargs.get('resource_id', 'draw_resource')
    consumed = total_consumed.get(resource_id, 0)
    return achieved / consumed if consumed > 0 else 0.0


def _gdr_per_pool_draw_rate(compact, target_specs, **kwargs):
    pool_draw_counts = compact.get('pool_draw_counts', {})
    pool_card_counts = compact.get('pool_card_counts', {})
    target_ids = set(target_specs.keys())
    pools_with_draws = sum(1 for c in pool_draw_counts.values() if c > 0)
    if pools_with_draws == 0:
        return 0.0
    total_target_draws = sum(
        sum(cnt for cid, cnt in pool_cards.items() if cid in target_ids)
        for pool_cards in pool_card_counts.values()
    )
    return total_target_draws / pools_with_draws


def _gdr_weapon_character_ratio(compact, weapon_character_map=None, **kwargs):
    if not weapon_character_map:
        return 0.0
    card_counts = compact.get('card_counts', {})
    char_ids = set(weapon_character_map.values())
    char_count = sum(card_counts.get(cid, 0) for cid in char_ids)
    if char_count == 0:
        return 0.0
    weapon_count = 0
    for weapon_id, char_id in weapon_character_map.items():
        if card_counts.get(char_id, 0) > 0:
            weapon_count += card_counts.get(weapon_id, 0)
    return weapon_count / char_count


def _gdr_weighted_satisfaction(compact, target_specs, desire_weights=None, miss_cost_weights=None, **kwargs):
    # 2026-10-28（审查 F3）：目标满意度口径是「最终持有」，含初始持有——
    # 与 target_achievement 同源，否则初始已持有的目标在两类指标里一个算满足一个算未满足。
    if not target_specs:
        return 0.0
    if desire_weights is None:
        desire_weights = {cid: 1.0 for cid in target_specs}
    if miss_cost_weights is None:
        miss_cost_weights = {cid: 1.0 for cid in target_specs}
    satisfaction = 0.0
    for card_id, qty in target_specs.items():
        _held = _holding(compact, card_id)
        got = min(_held, qty)
        missed = max(qty - _held, 0)
        satisfaction += got * desire_weights.get(card_id, 1.0)
        satisfaction -= missed * miss_cost_weights.get(card_id, 1.0)
    return satisfaction


def _gdr_total_card_value(compact, target_specs, card_value_weights=None, **kwargs):
    card_counts = compact.get('card_counts', {})
    if card_value_weights is None:
        card_value_weights = {cid: 1.0 for cid in target_specs}
    total_value = 0.0
    for card_id, cnt in card_counts.items():
        total_value += cnt * card_value_weights.get(card_id, 0.0)
    return total_value


def _gdr_target_card_draws(compact, target_specs, **kw):
    """不去重计数：所有目标卡的出现次数之和。用于 per_pool_target 判定。"""
    return sum(
        compact.get('card_counts', {}).get(cid, 0)
        for cid in target_specs
    )


def _obtained_target_count(compact, target_specs) -> int:
    """按目标需求封顶的新获得数；resource_per_card 的分母。"""
    card_counts = compact.get('card_counts', {})
    return sum(min(card_counts.get(cid, 0), qty) for cid, qty in target_specs.items())


def _gdr_resource_per_card(compact, target_specs, **kw):
    """每张目标卡的资源消耗。越低越好。"""
    resource_id = kw.get('resource_id', 'draw_resource')
    consumed = compact.get('total_consumed', {}).get(resource_id, 0)
    obtained = _obtained_target_count(compact, target_specs)
    if obtained <= 0:
        return float('nan')
    return consumed / obtained


def _gdr_resource_consumed(compact, target_specs, **kw):
    """总资源消耗。越低越好。"""
    resource_id = kw.get('resource_id', 'draw_resource')
    return compact.get('total_consumed', {}).get(resource_id, 0)


def _gdr_draw_conversion_efficiency(compact, target_specs,
                                     cost_per_draw=160, **kw):
    """抽数转化效率 = 实际抽数 / (资源消耗 / 每抽成本)。越高越好。

    只计入类型为「角色」或「武器」的抽卡池的抽数，兑换池和资源池不计入。
    pool_type 为空时默认视为「角色」（计入）。
    """
    resource_consumed = compact.get('total_consumed', {}).get('draw_resource', 0)
    if resource_consumed <= 0 or cost_per_draw <= 0:
        return 0.0
    pool_types = compact.get('pool_types', {})
    pool_draw_counts = compact.get('pool_draw_counts', {})
    draw_pool_draws = 0
    for pid, cnt in pool_draw_counts.items():
        pt = pool_types.get(pid, '角色')
        # P61（§3.13.1）：转化效率白名单 = 普通抽卡池——pool_types 由 output/random
        # 推导填充（Ph7），'角色' ⟺ output=='card' and random（兑换/资源池不计分母）。
        # 旧字面 '角色','武器','' 中 '武器'/'' 为 derive_type 不产出的死分支，已去除。
        if pt == '角色':
            draw_pool_draws += cnt
    # 没有普通抽卡池抽数时，分子为 0；不能用 total_draws 回退，否则兑换池/资源池
    # 的抽数会被计入“抽数转化效率”，与 docstring 的白名单矛盾。
    return (draw_pool_draws * cost_per_draw) / resource_consumed


# ═══════════════════════════════════════════════════════════════
# P62 可达目标卡筛选
# ═══════════════════════════════════════════════════════════════

class ReachabilityIndex:
    """静态卡池开放时间索引。

    一次构建，按 ``final_time`` 过滤目标集。对「到结束时是否曾经开放」的语义，
    只需每个卡最早的可开放时刻；关闭时刻不参与。
    """

    __slots__ = ('_card_min_open',)

    def __init__(self, card_min_open: Dict[str, float]):
        self._card_min_open = dict(card_min_open)

    @classmethod
    def from_store(cls, store) -> Optional['ReachabilityIndex']:
        if store is None:
            return None
        card_pools: Dict[str, set] = {}
        for cd in getattr(store, 'card_defs', []) or []:
            cid = str(getattr(cd, 'card_id', ''))
            card_pools[cid] = set(getattr(cd, 'pools', []) or [])

        pool_start: Dict[str, float] = {}
        banner_cfg = getattr(store, 'banner', None)
        for b in getattr(banner_cfg, 'banners', []) or []:
            if not getattr(b, 'enabled', True):
                continue
            from_sec = getattr(b, 'available_from', None)
            if from_sec is None:
                from_sec = 0.0
            for p in getattr(b, 'pools', []) or []:
                pool_start[f"{getattr(b, 'id', '')}.{getattr(p, 'id', '')}"] = float(from_sec)

        card_min_open: Dict[str, float] = {}
        for cid, pools in card_pools.items():
            starts = [pool_start[p] for p in pools if p in pool_start]
            if starts:
                card_min_open[cid] = min(starts)
        return cls(card_min_open)

    def is_reachable(self, card_id: str, final_time: float) -> bool:
        start = self._card_min_open.get(str(card_id))
        return start is not None and start <= final_time

    def filter_target_specs(
        self, target_specs: Dict[str, int], final_time: float,
    ) -> Dict[str, int]:
        return {
            cid: qty for cid, qty in target_specs.items()
            if self.is_reachable(cid, final_time)
        }


def filter_target_specs_by_obtainable(
    target_specs: Dict[str, int],
    store: 'ConfigStore',
    final_time: float,
    index: Optional['ReachabilityIndex'] = None,
) -> Dict[str, int]:
    """返回仅包含「可达」目标卡的 target_specs 子集。

    可达定义：目标卡所属的至少一个启用池子的 available_from ≤ final_time。
    判定依据是池子时间窗口，而非策略是否实际抽取（pool_draw_counts > 0）。

    Args:
        target_specs: {card_id: quantity} 全量目标卡
        store: ConfigStore 实例（需含 card_defs.pools + pools 元数据）
        final_time: 模拟实际结束时间（CompactResult.final_time）
        index: 预构建的 ReachabilityIndex；为 None 时现场构建

    Returns:
        仅含可达目标卡的 Dict。若提供了 index，优先用 index；否则 store 为 None
        时返回原始 target_specs（保守回退）。若无一可达，返回空 dict。
    """
    if index is None:
        index = ReachabilityIndex.from_store(store)
    if index is None:
        return dict(target_specs)
    return index.filter_target_specs(target_specs, final_time)


def _gdr_target_achievement_obtainable(compact, target_specs, store=None, **kwargs):
    """简单目标达成率（可达）——分母仅含模拟期间池子已开放的目标卡。"""
    final_time = compact.get('final_time', 0) if isinstance(compact, dict) else getattr(compact, 'final_time', 0)
    obtainable = filter_target_specs_by_obtainable(target_specs, store, final_time, index=kwargs.get('reachability_index'))
    if not obtainable:
        # 旧 float 入口：零可达是未定义，不是 0。
        return float('nan')
    return _gdr_target_achievement(compact, obtainable, **kwargs)


def _gdr_target_collection_obtainable(compact, target_specs, store=None, **kwargs):
    """目标卡收集率（可达）——分母仅含可达目标卡种类数。"""
    final_time = compact.get('final_time', 0) if isinstance(compact, dict) else getattr(compact, 'final_time', 0)
    obtainable = filter_target_specs_by_obtainable(target_specs, store, final_time, index=kwargs.get('reachability_index'))
    if not obtainable:
        return float('nan')
    return _gdr_target_collection(compact, obtainable, **kwargs)


def _gdr_all_targets_obtainable(compact, target_specs, store=None, **kwargs):
    """抽出全部目标卡（可达）——判定域仅含可达目标卡。"""
    final_time = compact.get('final_time', 0) if isinstance(compact, dict) else getattr(compact, 'final_time', 0)
    obtainable = filter_target_specs_by_obtainable(target_specs, store, final_time, index=kwargs.get('reachability_index'))
    if not obtainable:
        return float('nan')
    return _gdr_all_targets(compact, obtainable, **kwargs)


def _gdr_weighted_satisfaction_obtainable(compact, target_specs, store=None,
                                           desire_weights=None, miss_cost_weights=None, **kwargs):
    """加权满意度（可达）——仅含可达目标卡，排除不可达卡的 miss_cost 永久惩罚。"""
    final_time = compact.get('final_time', 0) if isinstance(compact, dict) else getattr(compact, 'final_time', 0)
    obtainable = filter_target_specs_by_obtainable(target_specs, store, final_time, index=kwargs.get('reachability_index'))
    return _gdr_weighted_satisfaction(compact, obtainable,
                                       desire_weights=desire_weights,
                                       miss_cost_weights=miss_cost_weights,
                                       **kwargs)


def _has_positive_targets(target_specs) -> bool:
    return any(qty > 0 for qty in target_specs.values())


def _gdr_target_achievement_result(compact, target_specs, **kwargs):
    if not _has_positive_targets(target_specs):
        return GDRResult.undefined('empty target_specs')
    return GDRResult.ok(_gdr_target_achievement(compact, target_specs, **kwargs))


def _gdr_target_collection_result(compact, target_specs, **kwargs):
    if not _has_positive_targets(target_specs):
        return GDRResult.undefined('empty target_specs')
    return GDRResult.ok(_gdr_target_collection(compact, target_specs, **kwargs))


def _gdr_all_targets_result(compact, target_specs, **kwargs):
    if not _has_positive_targets(target_specs):
        return GDRResult.undefined('empty target_specs')
    return GDRResult.ok(_gdr_all_targets(compact, target_specs, **kwargs))


def _gdr_weighted_satisfaction_result(compact, target_specs, **kwargs):
    # 求和型：空目标集的空和是 0，不是未定义。
    return GDRResult.ok(_gdr_weighted_satisfaction(compact, target_specs, **kwargs))


def _gdr_target_achievement_obtainable_result(compact, target_specs, store=None, **kwargs):
    if not _has_positive_targets(target_specs):
        return GDRResult.undefined('empty target_specs')
    final_time = (compact.get('final_time', 0)
                  if isinstance(compact, dict)
                  else getattr(compact, 'final_time', 0))
    obtainable = _positive_targets(
        filter_target_specs_by_obtainable(target_specs, store, final_time, index=kwargs.get('reachability_index'))
    )
    if not obtainable:
        return GDRResult.undefined('zero obtainable targets')
    return GDRResult.ok(_gdr_target_achievement(compact, obtainable, **kwargs))


def _gdr_target_collection_obtainable_result(compact, target_specs, store=None, **kwargs):
    if not _has_positive_targets(target_specs):
        return GDRResult.undefined('empty target_specs')
    final_time = (compact.get('final_time', 0)
                  if isinstance(compact, dict)
                  else getattr(compact, 'final_time', 0))
    obtainable = _positive_targets(
        filter_target_specs_by_obtainable(target_specs, store, final_time, index=kwargs.get('reachability_index'))
    )
    if not obtainable:
        return GDRResult.undefined('zero obtainable targets')
    return GDRResult.ok(_gdr_target_collection(compact, obtainable, **kwargs))


def _gdr_all_targets_obtainable_result(compact, target_specs, store=None, **kwargs):
    if not _has_positive_targets(target_specs):
        return GDRResult.undefined('empty target_specs')
    final_time = (compact.get('final_time', 0)
                  if isinstance(compact, dict)
                  else getattr(compact, 'final_time', 0))
    obtainable = _positive_targets(
        filter_target_specs_by_obtainable(target_specs, store, final_time, index=kwargs.get('reachability_index'))
    )
    if not obtainable:
        return GDRResult.undefined('zero obtainable targets')
    return GDRResult.ok(_gdr_all_targets(compact, obtainable, **kwargs))


def _gdr_weighted_satisfaction_obtainable_result(compact, target_specs, store=None, **kwargs):
    # 求和型：空目标集或空可达集的空和都是 0。
    final_time = (compact.get('final_time', 0)
                  if isinstance(compact, dict)
                  else getattr(compact, 'final_time', 0))
    obtainable = filter_target_specs_by_obtainable(target_specs, store, final_time, index=kwargs.get('reachability_index'))
    if not obtainable:
        return GDRResult.ok(0.0, reason='empty target set')
    return GDRResult.ok(_gdr_weighted_satisfaction(compact, obtainable, **kwargs))


def _gdr_resource_remaining_result(compact, **kwargs):
    resource_id = kwargs.get('resource_id', 'draw_resource')
    if not _resource_id_known(compact, resource_id):
        return GDRResult.undefined(f'unknown resource_id: {resource_id}')
    return GDRResult.ok(_gdr_resource_remaining(compact, **kwargs))


def _gdr_resource_consumed_result(compact, target_specs, **kwargs):
    resource_id = kwargs.get('resource_id', 'draw_resource')
    if not _resource_id_known(compact, resource_id):
        return GDRResult.undefined(f'unknown resource_id: {resource_id}')
    return GDRResult.ok(_gdr_resource_consumed(compact, target_specs, **kwargs))


def _gdr_ssr_collection_result(compact, target_specs, ssr_ids=None, **kwargs):
    if not ssr_ids:
        return GDRResult.undefined('empty ssr_ids')
    return GDRResult.ok(_gdr_ssr_collection(compact, target_specs, ssr_ids=ssr_ids, **kwargs))


def _gdr_resource_efficiency_result(compact, target_specs, **kwargs):
    resource_id = kwargs.get('resource_id', 'draw_resource')
    if not _resource_id_known(compact, resource_id):
        return GDRResult.undefined(f'unknown resource_id: {resource_id}')
    consumed = compact.get('total_consumed', {}).get(resource_id, 0)
    if consumed <= 0:
        return GDRResult.undefined(f'zero consumed resource: {resource_id}')
    return GDRResult.ok(_gdr_resource_efficiency(compact, target_specs, **kwargs))


def _gdr_resource_per_card_result(compact, target_specs, **kwargs):
    if not _has_positive_targets(target_specs):
        return GDRResult.undefined('empty target_specs')
    resource_id = kwargs.get('resource_id', 'draw_resource')
    if not _resource_id_known(compact, resource_id):
        return GDRResult.undefined(f'unknown resource_id: {resource_id}')
    consumed = compact.get('total_consumed', {}).get(resource_id, 0)
    obtained = _obtained_target_count(compact, target_specs)
    if obtained <= 0:
        return GDRResult.undefined('no target card obtained')
    return GDRResult.ok(consumed / obtained)


def _gdr_per_pool_draw_rate_result(compact, target_specs, **kwargs):
    pool_draw_counts = compact.get('pool_draw_counts', {})
    pools_with_draws = sum(1 for c in pool_draw_counts.values() if c > 0)
    if pools_with_draws == 0:
        return GDRResult.undefined('no pool with draws')
    return GDRResult.ok(_gdr_per_pool_draw_rate(compact, target_specs, **kwargs))


def _gdr_weapon_character_ratio_result(compact, target_specs, weapon_character_map=None, **kwargs):
    if not weapon_character_map:
        return GDRResult.undefined('empty weapon_character_map')
    card_counts = compact.get('card_counts', {})
    char_ids = set(weapon_character_map.values())
    char_count = sum(card_counts.get(cid, 0) for cid in char_ids)
    if char_count == 0:
        return GDRResult.undefined('no character card obtained')
    return GDRResult.ok(
        _gdr_weapon_character_ratio(
            compact, target_specs, weapon_character_map=weapon_character_map, **kwargs,
        )
    )


def _gdr_draw_conversion_efficiency_result(compact, target_specs,
                                           cost_per_draw=160, **kwargs):
    resource_consumed = compact.get('total_consumed', {}).get('draw_resource', 0)
    if resource_consumed <= 0:
        return GDRResult.undefined('zero draw resource consumed')
    if cost_per_draw <= 0:
        return GDRResult.undefined('invalid cost_per_draw')
    if compact.get('total_draws', 0) > 0 and not compact.get('pool_draw_counts'):
        return GDRResult.undefined('missing pool draw metadata')
    return GDRResult.ok(
        _gdr_draw_conversion_efficiency(
            compact, target_specs, cost_per_draw=cost_per_draw, **kwargs,
        )
    )


class GDRDefinition(NamedTuple):
    key: str
    display_name: str
    default_threshold: float
    compute_from_compact: Callable[..., float]
    needs_ssr_ids: bool = False
    needs_weapon_map: bool = False
    needs_weights: str = ''
    category: str = 'basic'
    lower_is_better: bool = False
    compatible_with_min_resource: bool = True
    needs_store: bool = False
    compute_result_from_compact: Optional[Callable[..., GDRResult]] = None


UNIFIED_GDR_REGISTRY: Dict[str, GDRDefinition] = {
    'target_achievement': GDRDefinition(
        key='target_achievement',
        display_name='简单目标达成率',
        default_threshold=1.0,
        compute_from_compact=_gdr_target_achievement,
        compute_result_from_compact=_gdr_target_achievement_result,
    ),
    # P62 可达变体 —— 分母仅含模拟期间池子已开放的目标卡
    'target_achievement_obtainable': GDRDefinition(
        key='target_achievement_obtainable',
        display_name='简单目标达成率（可达）',
        default_threshold=1.0,
        compute_from_compact=_gdr_target_achievement_obtainable,
        compute_result_from_compact=_gdr_target_achievement_obtainable_result,
        needs_store=True,
    ),
    'target_collection': GDRDefinition(
        key='target_collection',
        display_name='目标卡收集率',
        default_threshold=1.0,
        compute_from_compact=_gdr_target_collection,
        compute_result_from_compact=_gdr_target_collection_result,
    ),
    'target_collection_obtainable': GDRDefinition(
        key='target_collection_obtainable',
        display_name='目标卡收集率（可达）',
        default_threshold=1.0,
        compute_from_compact=_gdr_target_collection_obtainable,
        compute_result_from_compact=_gdr_target_collection_obtainable_result,
        needs_store=True,
    ),
    'all_targets': GDRDefinition(
        key='all_targets',
        display_name='抽出全部目标卡',
        default_threshold=1.0,
        compute_from_compact=_gdr_all_targets,
        compute_result_from_compact=_gdr_all_targets_result,
    ),
    'all_targets_obtainable': GDRDefinition(
        key='all_targets_obtainable',
        display_name='抽出全部目标卡（可达）',
        default_threshold=1.0,
        compute_from_compact=_gdr_all_targets_obtainable,
        compute_result_from_compact=_gdr_all_targets_obtainable_result,
        needs_store=True,
    ),
    'ssr_collection': GDRDefinition(
        key='ssr_collection',
        display_name='SSR收集率',
        default_threshold=0.05,
        compute_from_compact=_gdr_ssr_collection,
        compute_result_from_compact=_gdr_ssr_collection_result,
        needs_ssr_ids=True,
    ),
    'resource_remaining': GDRDefinition(
        key='resource_remaining',
        display_name='资源剩余',
        default_threshold=0.0,
        compute_from_compact=_gdr_resource_remaining,
        compute_result_from_compact=_gdr_resource_remaining_result,
    ),
    'resource_consumed': GDRDefinition(
        key='resource_consumed',
        display_name='资源消耗',
        default_threshold=0.0,
        compute_from_compact=_gdr_resource_consumed,
        compute_result_from_compact=_gdr_resource_consumed_result,
        lower_is_better=True,
        compatible_with_min_resource=False,
        category='resource',
    ),
    'extra_target': GDRDefinition(
        key='extra_target',
        display_name='额外目标卡',
        default_threshold=0.0,
        compute_from_compact=_gdr_extra_target,
    ),
    'non_pity_draws': GDRDefinition(
        key='non_pity_draws',
        display_name='非保底触发抽数',
        default_threshold=0.0,
        compute_from_compact=_gdr_non_pity_draws,
    ),
    'pity_draws': GDRDefinition(
        key='pity_draws',
        display_name='保底触发抽数',
        default_threshold=0.0,
        compute_from_compact=_gdr_pity_draws,
    ),
    'resource_efficiency': GDRDefinition(
        key='resource_efficiency',
        display_name='目标卡出卡效率',
        default_threshold=0.01,
        compute_from_compact=_gdr_resource_efficiency,
        compute_result_from_compact=_gdr_resource_efficiency_result,
        compatible_with_min_resource=False,
    ),
    'resource_per_card': GDRDefinition(
        key='resource_per_card',
        display_name='每目标卡资源消耗',
        default_threshold=0.0,
        compute_from_compact=_gdr_resource_per_card,
        compute_result_from_compact=_gdr_resource_per_card_result,
        lower_is_better=True,
        compatible_with_min_resource=False,
        category='resource',
    ),
    'per_pool_draw_rate': GDRDefinition(
        key='per_pool_draw_rate',
        display_name='每池下池出卡率',
        default_threshold=0.0,
        compute_from_compact=_gdr_per_pool_draw_rate,
        compute_result_from_compact=_gdr_per_pool_draw_rate_result,
    ),
    'weapon_character_ratio': GDRDefinition(
        key='weapon_character_ratio',
        display_name='专武角色比',
        default_threshold=0.0,
        compute_from_compact=_gdr_weapon_character_ratio,
        compute_result_from_compact=_gdr_weapon_character_ratio_result,
        needs_weapon_map=True,
    ),
    'target_card_draws': GDRDefinition(
        key='target_card_draws',
        display_name='目标卡出数',
        default_threshold=1.0,
        compute_from_compact=_gdr_target_card_draws,
    ),
    'weighted_satisfaction': GDRDefinition(
        key='weighted_satisfaction',
        display_name='加权满意度',
        default_threshold=0.0,
        compute_from_compact=_gdr_weighted_satisfaction,
        compute_result_from_compact=_gdr_weighted_satisfaction_result,
        needs_weights='desire+miss_cost',
        category='weighted',
    ),
    'weighted_satisfaction_obtainable': GDRDefinition(
        key='weighted_satisfaction_obtainable',
        display_name='加权满意度（可达）',
        default_threshold=0.0,
        compute_from_compact=_gdr_weighted_satisfaction_obtainable,
        compute_result_from_compact=_gdr_weighted_satisfaction_obtainable_result,
        needs_weights='desire+miss_cost',
        category='weighted',
        needs_store=True,
    ),
    'total_card_value': GDRDefinition(
        key='total_card_value',
        display_name='总出卡价值',
        default_threshold=0.0,
        compute_from_compact=_gdr_total_card_value,
        needs_weights='card_value',
        category='weighted',
    ),
    'draw_conversion_efficiency': GDRDefinition(
        key='draw_conversion_efficiency',
        display_name='抽数转化效率',
        default_threshold=0.0,
        compute_from_compact=_gdr_draw_conversion_efficiency,
        compute_result_from_compact=_gdr_draw_conversion_efficiency_result,
        compatible_with_min_resource=False,
        category='resource',
    ),
}


# ============================================================
# 多资源类型支持 —— 公共辅助函数
# ============================================================

# 需要按资源类型展开的 GDR key 集合（模块内部常量）
_RESOURCE_GDR_KEYS: set = {'resource_remaining', 'resource_consumed',
                            'resource_per_card', 'resource_efficiency'}


def parse_gdr_key(gdr_key: str) -> tuple:
    """解析 GDR key，返回 (base_key, resource_id)。

    :qualified key 以 ``:`` 分隔 base_key 和 resource_id。
    不含 ``:`` 时默认 resource_id='draw_resource'。

    >>> parse_gdr_key('resource_remaining')
    ('resource_remaining', 'draw_resource')
    >>> parse_gdr_key('resource_remaining:exchange_currency')
    ('resource_remaining', 'exchange_currency')
    >>> parse_gdr_key('target_achievement')
    ('target_achievement', 'draw_resource')
    """
    if gdr_key is None:
        return '', 'draw_resource'
    if ':' in gdr_key:
        base_key, resource_id = gdr_key.split(':', 1)
        return base_key, resource_id
    return gdr_key, 'draw_resource'


def is_resource_gdr(gdr_key: str) -> bool:
    """判断 gdr_key（含 :qualified 格式）是否属于资源类 GDR。

    >>> is_resource_gdr('resource_remaining')
    True
    >>> is_resource_gdr('resource_remaining:exchange_currency')
    True
    >>> is_resource_gdr('target_achievement')
    False
    """
    base_key, _ = parse_gdr_key(gdr_key)
    return base_key in _RESOURCE_GDR_KEYS


def resolve_gdr_definition(gdr_key: str) -> Optional[GDRDefinition]:
    """两步查找 GDR 定义：先试完整 key，回退解析 base_key。

    用于所有需要从 gdr_key 获取 GDRDefinition 元数据的消费方。
    与 compute_gdr_from_compact() 的区别：此函数仅返回定义，不执行计算。
    """
    defn = UNIFIED_GDR_REGISTRY.get(gdr_key)
    if defn is not None:
        return defn
    base_key, _ = parse_gdr_key(gdr_key)
    return UNIFIED_GDR_REGISTRY.get(base_key)


def get_expanded_gdr_entries(resource_defs=None):
    """返回展开后的 GDR 条目列表 [(key, display_name, lower_is_better, default_threshold)]。

    纯函数，不修改全局状态。
    - resource_defs 为 None → 21 条，等价遍历原始注册表（含 P62 4 个可达变体）
    - resource_defs 不为 None → 资源类 GDR 按资源类型展开为 :qualified 条目

    >>> entries = get_expanded_gdr_entries()
    >>> len(entries)
    21
    >>> entries = get_expanded_gdr_entries({'draw_resource': '抽卡资源', 'exchange_currency': '兑换货币'})
    >>> len(entries)
    25
    """
    entries = []
    for key, defn in UNIFIED_GDR_REGISTRY.items():
        if key in _RESOURCE_GDR_KEYS and resource_defs:
            for rid, rname in resource_defs.items():
                entries.append((
                    f'{key}:{rid}',
                    f'{defn.display_name} ({rname})',
                    defn.lower_is_better,
                    defn.default_threshold,
                ))
        else:
            entries.append((
                key, defn.display_name,
                defn.lower_is_better, defn.default_threshold,
            ))
    return entries


def register_gdr(definition: GDRDefinition, *, overwrite: bool = False) -> None:
    existing = UNIFIED_GDR_REGISTRY.get(definition.key)
    if existing is not None and not overwrite:
        if existing.display_name != definition.display_name:
            raise ValueError(
                f"GDR key '{definition.key}' already registered as "
                f"'{existing.display_name}', cannot re-register as "
                f"'{definition.display_name}'. Use overwrite=True to force."
            )
        return
    for k, v in UNIFIED_GDR_REGISTRY.items():
        if k != definition.key and v.display_name == definition.display_name:
            raise ValueError(
                f"GDR display_name '{definition.display_name}' already used "
                f"by key '{k}'. Choose a different display_name."
            )
    UNIFIED_GDR_REGISTRY[definition.key] = definition


def compute_gdr_result_from_compact(
    compact: Union[Dict[str, Any], CompactResult],
    target_specs: Dict[str, int],
    gdr_key: str = 'target_achievement',
    desire_weights: Dict[str, float] = None,
    miss_cost_weights: Dict[str, float] = None,
    card_value_weights: Dict[str, float] = None,
    ssr_ids: Set[str] = None,
    weapon_character_map: Dict[str, str] = None,
    store: 'ConfigStore' = None,
    reachability_index: Optional['ReachabilityIndex'] = None,
    **gdr_kwargs,
) -> GDRResult:
    """带定义域的 GDR 求值入口。旧 float 入口是它的 ``as_float()``。"""
    _, resource_id = parse_gdr_key(gdr_key)
    defn = resolve_gdr_definition(gdr_key)
    if defn is None:
        return GDRResult.undefined(f'unknown gdr key: {gdr_key}')
    gdr_kwargs.pop('resource_id', None)  # 防冲突：解析值优先
    gdr_kwargs.pop('reachability_index', None)

    # P62: needs_store 校验缺失时的可观测性提示
    if getattr(defn, 'needs_store', False) and store is None:
        logger.debug('GDR %s 需要 store 参数但未传入，回退至全量 target_specs（非可达过滤）', gdr_key)

    # P62: 过滤由 wrapper 函数自行执行，此处仅透传 store
    kwargs = dict(
        target_specs=target_specs,
        desire_weights=desire_weights,
        miss_cost_weights=miss_cost_weights,
        card_value_weights=card_value_weights,
        ssr_ids=ssr_ids,
        weapon_character_map=weapon_character_map,
        resource_id=resource_id,
        store=store,
        reachability_index=reachability_index,
        **gdr_kwargs,
    )
    result_fn = getattr(defn, 'compute_result_from_compact', None)
    if result_fn is not None:
        try:
            return result_fn(compact, **kwargs)
        except ValueError as exc:
            return GDRResult.undefined(f'non-finite GDR result: {exc}')
    try:
        return GDRResult.ok(defn.compute_from_compact(compact, **kwargs))
    except ValueError as exc:
        # 插件 GDR 返回 inf/nan：这是未定义，不是可传播的实值。
        return GDRResult.undefined(f'non-finite GDR result: {exc}')


def compute_gdr_from_compact(
    compact: Union[Dict[str, Any], CompactResult],
    target_specs: Dict[str, int],
    gdr_key: str = 'target_achievement',
    desire_weights: Dict[str, float] = None,
    miss_cost_weights: Dict[str, float] = None,
    card_value_weights: Dict[str, float] = None,
    ssr_ids: Set[str] = None,
    weapon_character_map: Dict[str, str] = None,
    store: 'ConfigStore' = None,
    reachability_index: Optional['ReachabilityIndex'] = None,
    **gdr_kwargs,
) -> float:
    """旧 float 入口：未定义返回 NaN；需要区分定义域时改用 result 入口。"""
    return compute_gdr_result_from_compact(
        compact,
        target_specs,
        gdr_key,
        desire_weights,
        miss_cost_weights,
        card_value_weights,
        ssr_ids,
        weapon_character_map,
        store=store,
        reachability_index=reachability_index,
        **gdr_kwargs,
    ).as_float()


def compute_gdr_batch(
    compacts,
    target_specs: Dict[str, int],
    gdr_key: str = 'target_achievement',
    desire_weights: Dict[str, float] = None,
    miss_cost_weights: Dict[str, float] = None,
    card_value_weights: Dict[str, float] = None,
    ssr_ids: Set[str] = None,
    weapon_character_map: Dict[str, str] = None,
    store: 'ConfigStore' = None,
    reachability_index: Optional['ReachabilityIndex'] = None,
    **gdr_kwargs,
) -> GDRBatchResult:
    """批次门：任一样本未定义，整批标量 GDR 就未定义。"""
    items = list(compacts)
    if not items:
        return GDRBatchResult.undefined(0, 0, 0, reason='empty batch')
    if reachability_index is None:
        reachability_index = ReachabilityIndex.from_store(store)

    results = []
    missing = 0
    for compact in items:
        if compact is None:
            missing += 1
            results.append(None)
            continue
        results.append(compute_gdr_result_from_compact(
            compact, target_specs, gdr_key,
            desire_weights, miss_cost_weights, card_value_weights,
            ssr_ids, weapon_character_map,
            store=store,
            reachability_index=reachability_index,
            **gdr_kwargs,
        ))
    undefined = [r for r in results if r is not None and not r.defined]
    n_undefined = missing + len(undefined)
    if n_undefined:
        reasons = list(dict.fromkeys(r.reason for r in undefined))
        if missing:
            reasons.append('missing sample (None)')
        return GDRBatchResult.undefined(
            n_total=len(items),
            n_defined=len(items) - n_undefined,
            n_undefined=n_undefined,
            reasons=tuple(reasons),
            reason=f'{n_undefined}/{len(items)} samples undefined',
        )
    return GDRBatchResult.ok(tuple(r.value for r in results))


class GDRCalculator:
    """绑定了 gdr_key + 权重的 GDR 计算器。

    构造后零参调用 compute_gdr() / is_success() / check_batch_result()。
    推荐通过 make_gdr_calculator() 工厂函数构造——自动从 ConfigStore 提取权重。
    """
    def __init__(self, target_specs, gdr_key='target_achievement',
                 gdr_threshold=None,
                 desire_weights=None, miss_cost_weights=None,
                 card_value_weights=None, ssr_ids=None,
                 weapon_character_map=None,
                 store=None,
                 reachability_index=None):
        self.target_specs = target_specs
        self.gdr_key = gdr_key
        self.desire_weights = desire_weights
        self.miss_cost_weights = miss_cost_weights
        self.card_value_weights = card_value_weights
        self.ssr_ids = ssr_ids
        self.weapon_character_map = weapon_character_map
        self.store = store
        self._reachability_index = (
            reachability_index if reachability_index is not None
            else ReachabilityIndex.from_store(store)
        )

        defn = resolve_gdr_definition(gdr_key)
        if gdr_threshold is None:
            self.gdr_threshold = defn.default_threshold if defn else 1.0
        else:
            self.gdr_threshold = gdr_threshold
        self.lower_is_better = defn.lower_is_better if defn else False

    def compute_gdr_result(self, compact_or_aggregate) -> GDRResult:
        return compute_gdr_result_from_compact(
            compact_or_aggregate,
            target_specs=self.target_specs,
            gdr_key=self.gdr_key,
            desire_weights=self.desire_weights,
            miss_cost_weights=self.miss_cost_weights,
            card_value_weights=self.card_value_weights,
            ssr_ids=self.ssr_ids,
            weapon_character_map=self.weapon_character_map,
            store=self.store,
            reachability_index=self._reachability_index,
        )

    def compute_gdr(self, compact_or_aggregate):
        return self.compute_gdr_result(compact_or_aggregate).as_float()

    def compute_batch_result(self, compacts) -> GDRBatchResult:
        return compute_gdr_batch(
            compacts,
            target_specs=self.target_specs,
            gdr_key=self.gdr_key,
            desire_weights=self.desire_weights,
            miss_cost_weights=self.miss_cost_weights,
            card_value_weights=self.card_value_weights,
            ssr_ids=self.ssr_ids,
            weapon_character_map=self.weapon_character_map,
            store=self.store,
            reachability_index=self._reachability_index,
        )

    def is_success(self, compact_or_aggregate) -> Optional[bool]:
        """未定义返回 None；不要把它当成失败。"""
        result = self.compute_gdr_result(compact_or_aggregate)
        if not result.defined:
            return None
        val = result.value
        if self.lower_is_better:
            return val <= self.gdr_threshold
        return val >= self.gdr_threshold

    def check_batch_result(self, results) -> GDRSuccessResult:
        total = 0
        defined = 0
        undefined = 0
        success = 0
        reasons = []
        for r in results:
            total += 1
            if r is None:
                undefined += 1
                reasons.append('missing sample (None)')
                continue
            result = self.compute_gdr_result(r)
            if not result.defined:
                undefined += 1
                reasons.append(result.reason)
                continue
            verdict = (
                result.value <= self.gdr_threshold
                if self.lower_is_better
                else result.value >= self.gdr_threshold
            )
            defined += 1
            if verdict:
                success += 1
        reasons = tuple(dict.fromkeys(reasons))
        if undefined > 0:
            return GDRSuccessResult.undefined(
                n_total=total,
                n_defined=defined,
                n_undefined=undefined,
                reasons=reasons,
                reason=f'{undefined}/{total} samples undefined',
                n_success=success,
            )
        return GDRSuccessResult.ok(total, success, reasons=reasons)

    def check_batch(self, results) -> GDRSuccessResult:
        """返回批次成功率结果；未定义样本存在时 success_rate 为 None。"""
        return self.check_batch_result(results)


def make_gdr_calculator(store, target_specs, gdr_key, *,
                         gdr_threshold=None, ssr_ids=None,
                         weapon_character_map=None,
                         reachability_index=None) -> GDRCalculator:
    """从 ConfigStore 提取权重，构造 GDRCalculator。

    调用方只需传 store + target_specs + gdr_key。
    权重从 ConfigStore.xxx_weights 自动提取，不可能遗漏。
    """
    return GDRCalculator(
        target_specs=target_specs,
        gdr_key=gdr_key,
        gdr_threshold=gdr_threshold,
        desire_weights=store.desire_weights,
        miss_cost_weights=store.miss_cost_weights,
        card_value_weights=store.card_value_weights,
        ssr_ids=ssr_ids,
        weapon_character_map=weapon_character_map,
        store=store,
        reachability_index=reachability_index,
    )


def compute_success_probability(
    histories,
    target_specs: Dict[str, int],
    gdr_key: str = 'target_achievement',
    gdr_threshold: float = 1.0,
    desire_weights: Dict[str, float] = None,
    miss_cost_weights: Dict[str, float] = None,
    card_value_weights: Dict[str, float] = None,
    ssr_ids: Set[str] = None,
    weapon_character_map: Dict[str, str] = None,
    store: 'ConfigStore' = None,
) -> float:
    calc = GDRCalculator(
        target_specs=target_specs,
        gdr_key=gdr_key,
        gdr_threshold=gdr_threshold,
        desire_weights=desire_weights,
        miss_cost_weights=miss_cost_weights,
        card_value_weights=card_value_weights,
        ssr_ids=ssr_ids,
        weapon_character_map=weapon_character_map,
        store=store,
    )
    batch = calc.check_batch_result(histories)
    if not batch.defined:
        return float('nan')
    return batch.success_rate


def populate_gdr_combo(combo, resource_defs=None):
    combo.clear()
    entries = get_expanded_gdr_entries(resource_defs)
    for key, display_name, lower_is_better, _default_threshold in entries:
        display = ('(-)' + display_name) if lower_is_better else display_name
        combo.addItem(display, key)


def get_default_threshold(gdr_key: str) -> float:
    if gdr_key is None:
        return 1.0
    defn = resolve_gdr_definition(gdr_key)
    return defn.default_threshold if defn else 1.0


def _build_cumulative_pseudo_compact(cum_snapshot, resource_id, initial_resources=None):
    cum_consumed = cum_snapshot.get('cumulative_consumed', {})
    cum_gained = cum_snapshot.get('cumulative_gained', {})
    # P61（Ph7 / ISSUE-322）：累积快照字段已改 banner_end_*（streaming.py 生产端同步），
    # 键为 banner_id——per-pool 累计 GDR 与 P62 可达过滤伪最终资源读真实数据
    #（旧 pool_end_* 读点 .get 静默拿空、回退 initial_resources/derive 推算分支）。
    banner_end_resources = cum_snapshot.get('banner_end_resources')
    if banner_end_resources:
        pseudo_final_resources = dict(banner_end_resources)
    else:
        banner_end_resource = cum_snapshot.get('banner_end_resource')
        if banner_end_resource is not None:
            pseudo_final_resources = {resource_id: banner_end_resource}
        else:
            pseudo_final_resources = {}
            if initial_resources:
                for k, v in initial_resources.items():
                    pseudo_final_resources[k] = v
            for k in set(list(cum_consumed.keys()) + list(cum_gained.keys())):
                pseudo_final_resources[k] = (
                    pseudo_final_resources.get(k, 0)
                    + cum_gained.get(k, 0)
                    - cum_consumed.get(k, 0)
                )

    return {
        'card_counts': cum_snapshot.get('cumulative_card_counts', {}),
        # 2026-10-28（审查 F4）：初始持有随累积快照透传，否则 _holding 静默退化为 0
        'initial_counts': cum_snapshot.get('cumulative_initial_counts', {}),
        'total_draws': cum_snapshot.get('cumulative_draws', 0),
        'pity_triggers': cum_snapshot.get('cumulative_pity_draws', 0),
        'total_consumed': cum_consumed,
        'total_gained': cum_gained,
        'final_resources': pseudo_final_resources,
        'final_time': cum_snapshot.get('pool_end_time', 0),
        'pool_draw_counts': {},
        'pool_card_counts': {},
        'pool_pity_counts': {},
    }


def compute_gdr_result_from_cumulative(cum_snapshot, target_specs, gdr_key,
                                       desire_weights=None, miss_cost_weights=None,
                                       card_value_weights=None, ssr_ids=None,
                                       weapon_character_map=None,
                                       initial_resources=None,
                                       store=None,
                                       reachability_index=None,
                                       **gdr_kwargs) -> GDRResult:
    """累计快照的 result 入口：未定义不会被压成 NaN。"""
    if not cum_snapshot:
        return GDRResult.undefined('empty cumulative snapshot')
    _, resource_id = parse_gdr_key(gdr_key)
    pseudo_compact = _build_cumulative_pseudo_compact(
        cum_snapshot, resource_id, initial_resources,
    )
    return compute_gdr_result_from_compact(
        pseudo_compact, target_specs, gdr_key,
        desire_weights, miss_cost_weights, card_value_weights,
        ssr_ids, weapon_character_map,
        store=store,
        reachability_index=reachability_index,
        **gdr_kwargs,
    )


def compute_gdr_from_cumulative(cum_snapshot, target_specs, gdr_key,
                                 desire_weights=None, miss_cost_weights=None,
                                 card_value_weights=None, ssr_ids=None,
                                 weapon_character_map=None,
                                 initial_resources=None,
                                 store=None,
                                 reachability_index=None,
                                 **gdr_kwargs):
    """旧 float 入口：未定义返回 NaN。"""
    return compute_gdr_result_from_cumulative(
        cum_snapshot, target_specs, gdr_key,
        desire_weights, miss_cost_weights, card_value_weights,
        ssr_ids, weapon_character_map,
        initial_resources=initial_resources,
        store=store,
        reachability_index=reachability_index,
        **gdr_kwargs,
    ).as_float()
