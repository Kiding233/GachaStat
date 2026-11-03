"""P0 最小复现：把六份独立探索稿中的关键判断变成可执行证据。

运行：
    python tools/research/p0_repro.py

本脚本只读生产代码，不修改任何文件。
它不是正式测试；它是研究阶段的复现探针。
"""

# ruff: noqa: E402

from __future__ import annotations

import random
import sys
from pathlib import Path
from typing import Dict, List

# 允许直接运行 `python tools/research/p0_repro.py`。
_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from gacha_simulator.core.action import WaitAction
from gacha_simulator.core.banner import Banner
from gacha_simulator.core.distribution import EmpiricalDistribution
from gacha_simulator.core.gdr import (
    compute_gdr_from_compact,
    compute_gdr_from_cumulative,
    compute_success_probability,
)
from gacha_simulator.core.pity_primitives import _apply_delta, transfer_linear
from gacha_simulator.core.pool import Pool, Reward
from gacha_simulator.core.process_trace import compute_pool_gdr_single_pool
from gacha_simulator.core.resource_gain import ScheduleResourceGain
from gacha_simulator.core.resource_lifecycle import ResourceLifecycle
from gacha_simulator.core.state import GachaState
from gacha_simulator.core.stop_condition import AllPoolsEndCondition
from gacha_simulator.core.strategy import Strategy
from gacha_simulator.core.target_card import TargetCardSet
from gacha_simulator.service.gacha_service import GachaService

DAY = 86400.0


# ─────────────────────────────────────────────────────────────
# 1. 同 id 多行基采样
# ─────────────────────────────────────────────────────────────

def repro_base_sampling(n: int = 200_000) -> Dict[str, object]:
    """同 id 多行时，Banner.draw 的 dict 覆盖会丢质量。"""
    pool = Pool(
        id='p', name='p', cost=[],
        rewards=[
            (Reward(id='X', name='X'), 0.2),
            (Reward(id='X', name='X'), 0.2),
            (Reward(id='Y', name='Y'), 0.6),
        ],
    )
    probabilities = {r.id: p for r, p in pool.rewards}
    random.seed(0)
    counts = {'X': 0, 'Y': 0}
    for _ in range(n):
        pool._apply_probabilities(probabilities)
        counts[pool.draw().id] += 1
    return {
        'probabilities_after_dict': probabilities,
        'observed_X_mass': counts['X'] / n,
        'spec_X_mass': 0.4,
        'n': n,
    }


# ─────────────────────────────────────────────────────────────
# 2. 两条比例型保底的顺序敏感
# ─────────────────────────────────────────────────────────────

def repro_pity_order() -> Dict[str, object]:
    """两条比例型转移换序，SR 总概率差等于命题 2 的 2 λ1 λ2 / p(Q1)。"""
    dist = {
        'ssr1': 0.01, 'ssr2': 0.01,
        'sr1': 0.05, 'sr2': 0.05,
        'r1': 0.44, 'r2': 0.44,
    }
    a1 = {'ssr1', 'ssr2'}
    q1 = {'sr1', 'sr2', 'r1', 'r2'}
    a2 = {'sr1', 'sr2'}
    q2 = {'r1', 'r2'}

    p1 = _apply_delta(dist, transfer_linear(dist, a1, q1, 0.10))
    p12 = _apply_delta(p1, transfer_linear(p1, a2, q2, 0.30))

    p2 = _apply_delta(dist, transfer_linear(dist, a2, q2, 0.30))
    p21 = _apply_delta(p2, transfer_linear(p2, a1, q1, 0.10))

    sr12 = p12['sr1'] + p12['sr2']
    sr21 = p21['sr1'] + p21['sr2']
    l1 = sum(abs(p12[k] - p21[k]) for k in p12)
    return {
        'sr_mass_1_then_2': sr12,
        'sr_mass_2_then_1': sr21,
        'sr_diff': sr12 - sr21,
        'l1_diff': l1,
        'proposition_2_l1': 2 * 0.10 * 0.30 / 0.98,
    }


# ─────────────────────────────────────────────────────────────
# 3. 等待结算非原子
# ─────────────────────────────────────────────────────────────

class _SeqWait(Strategy):
    lookahead = None

    def __init__(self, durations: List[float]):
        self._durations = list(durations)
        self._i = 0

    @classmethod
    def description(cls):
        return 'seq wait'

    def select_action(self, ctx):
        d = self._durations[min(self._i, len(self._durations) - 1)]
        self._i += 1
        return WaitAction(duration=d)


def _make_banner() -> Banner:
    pool = Pool(
        id='main', name='main', cost=[{'draw_resource': 160}],
        rewards=[(Reward(id='c1', name='c1'), 1.0)],
    )
    return Banner(id='b', name='b', pools={'main': pool},
                  available_from=0, available_until=100 * DAY)


def _run_wait(durations: List[float], max_iterations: int):
    svc = GachaService(
        [_make_banner()],
        _SeqWait(durations),
        AllPoolsEndCondition(100 * DAY),
        TargetCardSet([]),
        resource_gain=ScheduleResourceGain(
            {1: {'r': 100.0}, 2: {'r': 100.0}}
        ),
        resource_lifecycle_rules=[
            ResourceLifecycle('r', expire_at=1.5 * DAY, on_expire={'clear': True})
        ],
    )
    return svc.run_simulation_compact(
        GachaState(resources={'r': 0.0}),
        max_iterations=max_iterations,
    )


def repro_wait_split() -> Dict[str, object]:
    """日收入 100、到期 1.5 天：一次等 2 天与 1.5+0.5 天结果不同。"""
    one = _run_wait([2 * DAY], 1)
    split = _run_wait([1.5 * DAY, 0.5 * DAY], 2)
    equal_split = _run_wait([1 * DAY, 1 * DAY], 2)
    return {
        'final_2d': one.final_resources.get('r', 0.0),
        'final_1_5_plus_0_5': split.final_resources.get('r', 0.0),
        'final_1_plus_1': equal_split.final_resources.get('r', 0.0),
        'gained_2d': one.total_gained.get('r', 0.0),
        'consumed_2d': one.total_consumed.get('r', 0.0),
        'gained_split': split.total_gained.get('r', 0.0),
        'consumed_split': split.total_consumed.get('r', 0.0),
    }


# ─────────────────────────────────────────────────────────────
# 4. 空目标语义
# ─────────────────────────────────────────────────────────────

def repro_empty_target() -> Dict[str, object]:
    compact: Dict[str, object] = {}
    return {
        'all_targets': compute_gdr_from_compact(compact, {}, 'all_targets'),
        'all_targets_obtainable': compute_gdr_from_compact(compact, {}, 'all_targets_obtainable'),
        'target_achievement': compute_gdr_from_compact(compact, {}, 'target_achievement'),
        'target_achievement_obtainable':
            compute_gdr_from_compact(compact, {}, 'target_achievement_obtainable'),
        'weighted_satisfaction': compute_gdr_from_compact(compact, {}, 'weighted_satisfaction'),
        'success_probability_target_achievement':
            compute_success_probability([{}], {}, 'target_achievement'),
        'resource_per_card': compute_gdr_from_compact(compact, {'A': 1}, 'resource_per_card'),
    }


# ─────────────────────────────────────────────────────────────
# 5. 批量 / 累积 / 逐池
# ─────────────────────────────────────────────────────────────

def repro_three_entries() -> Dict[str, object]:
    aggregate = {
        'pool_card_counts': {'b1.p1': {'A': 2}},
        'pool_draw_counts': {'b1.p1': 10},
    }
    cumulative = {
        'cumulative_draws': 10,
        'cumulative_card_counts': {'A': 2},
    }
    batch = {
        'pool_draw_counts': {'p': 10},
        'pool_card_counts': {'p': {'A': 2}},
    }
    return {
        'single_pool_banner_id': compute_pool_gdr_single_pool(
            aggregate, 'b1', {'A': 1}, 'per_pool_draw_rate'),
        'single_pool_qualified_id': compute_pool_gdr_single_pool(
            aggregate, 'b1.p1', {'A': 1}, 'per_pool_draw_rate'),
        'cumulative': compute_gdr_from_cumulative(
            cumulative, {'A': 1}, 'per_pool_draw_rate'),
        'batch': compute_gdr_from_compact(
            batch, {'A': 1}, 'per_pool_draw_rate'),
    }


# ─────────────────────────────────────────────────────────────
# 6. inf 进入经验分布
# ─────────────────────────────────────────────────────────────

def repro_inf_distribution() -> Dict[str, object]:
    d = EmpiricalDistribution([1.0, float('inf')])
    return {'mean': d.mean(), 'std': d.std()}


# ─────────────────────────────────────────────────────────────
# 7. 两条同种子随机流
# ─────────────────────────────────────────────────────────────

def repro_rng_streams(seed: int = 42, n: int = 3) -> Dict[str, object]:
    random.seed(seed)
    global_values = [random.random() for _ in range(n)]
    local = random.Random(seed)
    local_values = [local.random() for _ in range(n)]
    return {
        'global_first': global_values,
        'local_first': local_values,
        'identical_prefix': global_values == local_values,
    }


# ─────────────────────────────────────────────────────────────
# 8. 待补：soft + hard 换序
# ─────────────────────────────────────────────────────────────

def repro_soft_hard_pending() -> Dict[str, object]:
    """架构稿的 0.997036 对 1.0 需要完整 PityEngine 构造；此处只标记待补。"""
    return {
        'status': 'pending_full_engine',
        'reason': '需要构造通过 _validate_behaviors 的 soft+hard 配置，超出 helper 级复现',
    }


# ─────────────────────────────────────────────────────────────
# main
# ─────────────────────────────────────────────────────────────

def main() -> None:
    cases = [
        ('base_sampling_duplicate_id', repro_base_sampling),
        ('pity_order', repro_pity_order),
        ('wait_split', repro_wait_split),
        ('empty_target', repro_empty_target),
        ('three_entries', repro_three_entries),
        ('inf_distribution', repro_inf_distribution),
        ('rng_streams', repro_rng_streams),
        ('soft_hard_pending', repro_soft_hard_pending),
    ]
    for name, fn in cases:
        print(f'\n=== {name} ===')
        result = fn()
        for k, v in result.items():
            print(f'{k}: {v!r}')


if __name__ == '__main__':
    main()
