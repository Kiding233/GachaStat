"""P0 回归测试：把 2026-11-03 的七项复现写成 pytest。

每项先断言“应有的行为”，当前未修的四项标 xfail，修好后删 xfail。
"""

from __future__ import annotations

import math
import random
from typing import List

import pytest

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
from gacha_simulator.core.stop_condition import (
    AllPoolsEndCondition, TimeLimitCondition,
)
from gacha_simulator.core.strategy import Strategy
from gacha_simulator.core.target_card import TargetCardSet
from gacha_simulator.service.gacha_service import GachaService

DAY = 86400.0
N = 20_000


# ── 1. 同 id 多行基采样 ──────────────────────────────────────────

def test_duplicate_reward_id_preserves_declared_mass():
    """同 id 两行各 0.2，X 的总质量应是 0.4，不是最后一行的 0.2。"""
    pool = Pool(
        id='p', name='p', cost=[],
        rewards=[
            (Reward(id='X', name='X'), 0.2),
            (Reward(id='X', name='X'), 0.2),
            (Reward(id='Y', name='Y'), 0.6),
        ],
    )
    banner = Banner(
        id='b', name='b', pools={'p': pool},
        available_from=0, available_until=100 * DAY,
    )
    random.seed(0)
    counts = {'X': 0, 'Y': 0}
    for _ in range(N):
        outcome = banner.draw(None, None, None)
        counts[outcome.reward.id] += 1
    assert counts['X'] / N == pytest.approx(0.4, abs=0.02)


# ── 2. 两条比例型保底换序 ────────────────────────────────────────

@pytest.mark.xfail(
    strict=True,
    reason='helper 层顺序敏感；完整 PityEngine 语义待裁决，见 P0 报告第 2 项',
)
def test_pity_transfer_order_is_commutative():
    """两个比例型转移换序不应改变分布。"""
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

    for key in dist:
        assert p12[key] == pytest.approx(p21[key], abs=1e-12)


# ── 3. 等待结算非原子 ────────────────────────────────────────────

class _SeqWait(Strategy):
    lookahead = None

    def __init__(self, durations: List[float]):
        self._durations = list(durations)
        self._i = 0

    @classmethod
    def description(cls):
        return 'seq wait'

    def select_action(self, ctx):
        duration = self._durations[min(self._i, len(self._durations) - 1)]
        self._i += 1
        return WaitAction(duration=duration)


def _make_banner() -> Banner:
    pool = Pool(
        id='main', name='main', cost=[{'draw_resource': 160}],
        rewards=[(Reward(id='c1', name='c1'), 1.0)],
    )
    return Banner(
        id='b', name='b', pools={'main': pool},
        available_from=0, available_until=100 * DAY,
    )


def _run_wait(durations: List[float], max_iterations: int):
    service = GachaService(
        [_make_banner()],
        _SeqWait(durations),
        AllPoolsEndCondition(100 * DAY),
        TargetCardSet([]),
        resource_gain=ScheduleResourceGain({1: {'r': 100.0}, 2: {'r': 100.0}}),
        resource_lifecycle_rules=[
            ResourceLifecycle('r', expire_at=1.5 * DAY, on_expire={'clear': True})
        ],
    )
    return service.run_simulation_compact(
        GachaState(resources={'r': 0.0}),
        max_iterations=max_iterations,
    )


def test_wait_does_not_skip_banner_end_snapshot():
    """等待跨过 banner 结束时刻时，结束快照必须停在结束点，而不是等待终点。"""
    pool = Pool(
        id='main', name='main', cost=[],
        rewards=[(Reward(id='c1', name='c1'), 1.0)],
    )
    banner = Banner(
        id='b', name='b', pools={'main': pool},
        available_from=0, available_until=1 * DAY,
    )
    service = GachaService(
        [banner],
        _SeqWait([2 * DAY]),
        AllPoolsEndCondition(100 * DAY),
        TargetCardSet([]),
        resource_gain=ScheduleResourceGain({2: {'r': 100.0}}),
    )
    result = service.run_simulation_compact(
        GachaState(resources={'r': 0.0}),
        max_iterations=2,
    )
    assert result.final_resources.get('r', 0.0) == pytest.approx(100.0)
    snap = result.banner_end_resources['b']
    assert snap.get('r', 0.0) == pytest.approx(0.0)


class _WaitUntil(Strategy):
    lookahead = None

    def __init__(self, target: float):
        self._target = target

    @classmethod
    def description(cls):
        return 'wait until target'

    def select_action(self, ctx):
        return WaitAction(duration=max(0.0, self._target - ctx.state.real_time))


def test_wait_segments_reach_same_final_state():
    """等待在切点处分段后，继续等待到同一终点应得到同一终值。"""
    service = GachaService(
        [_make_banner()],
        _WaitUntil(2 * DAY),
        TimeLimitCondition(2 * DAY),
        TargetCardSet([]),
        resource_gain=ScheduleResourceGain({1: {'r': 100.0}, 2: {'r': 100.0}}),
        resource_lifecycle_rules=[
            ResourceLifecycle('r', expire_at=1.5 * DAY, on_expire={'clear': True})
        ],
    )
    result = service.run_simulation_compact(
        GachaState(resources={'r': 0.0}),
        max_iterations=10,
    )
    assert result.final_time == pytest.approx(2 * DAY)
    assert result.final_resources.get('r', 0.0) == pytest.approx(100.0)


def test_wait_stops_at_time_limit_boundary():
    """time_limit 应作为等待切点，并在到点时立即返回循环。"""
    service = GachaService(
        [_make_banner()],
        _WaitUntil(10 * DAY),
        TimeLimitCondition(5 * DAY),
        TargetCardSet([]),
    )
    result = service.run_simulation_compact(
        GachaState(resources={'r': 0.0}),
        max_iterations=3,
    )
    assert result.final_time == pytest.approx(5 * DAY)
    assert result.total_waits == 1


# ── 4. 空目标语义 ───────────────────────────────────────────────

def test_empty_target_metrics_agree_on_vacuous_success():
    """空目标集下，目标类指标应统一为“空目标视为已达成”。"""
    compact = {}
    target_achievement = compute_gdr_from_compact(
        compact, {}, 'target_achievement')
    all_targets = compute_gdr_from_compact(compact, {}, 'all_targets')
    success = compute_success_probability([compact], {}, 'target_achievement')

    assert target_achievement == 1.0
    assert all_targets == 1.0
    assert success == 1.0


# ── 5. 批量、累积、逐池 ─────────────────────────────────────────

@pytest.mark.xfail(
    strict=True,
    reason='入口键空间与累积伪 compact 未统一，见 P0 报告第 5 项',
)
def test_pool_rate_entry_points_agree():
    """同一份数据走逐池、累积、批量入口应得同一值。"""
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
    values = [
        compute_pool_gdr_single_pool(aggregate, 'b1', {'A': 1}, 'per_pool_draw_rate'),
        compute_pool_gdr_single_pool(aggregate, 'b1.p1', {'A': 1}, 'per_pool_draw_rate'),
        compute_gdr_from_cumulative(cumulative, {'A': 1}, 'per_pool_draw_rate'),
        compute_gdr_from_compact(batch, {'A': 1}, 'per_pool_draw_rate'),
    ]
    assert values == [pytest.approx(2.0)] * 4


# ── 6. inf 进入经验分布 ─────────────────────────────────────────

def test_empirical_distribution_ignores_non_finite_samples():
    """inf 不应污染均值与标准差。"""
    dist = EmpiricalDistribution([1.0, float('inf')])
    assert math.isfinite(dist.mean())
    assert dist.mean() == pytest.approx(1.0)
    assert dist.std() == pytest.approx(0.0)


# ── 7. 两条同种子随机流 ─────────────────────────────────────────

@pytest.mark.xfail(
    strict=True,
    reason='主抽卡流与里程碑 random_cards 共用种子；相关强度待测，见 P0 报告第 7 项',
)
def test_same_seed_streams_are_independent():
    """两条应独立的随机流不应共享同一前缀。"""
    random.seed(42)
    global_values = [random.random() for _ in range(3)]
    local = random.Random(42)
    local_values = [local.random() for _ in range(3)]
    assert global_values != local_values
