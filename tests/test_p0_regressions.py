"""P0 回归测试：把已确认的 P0 行为写成 pytest。

只保留能随产品修复而翻转的断言；不可翻转的探针已移到问题文档。
"""

from __future__ import annotations

import math
import random
from typing import List

import pytest

from gacha_simulator.core.action import WaitAction
from gacha_simulator.core.banner import Banner, TransitionRule
from gacha_simulator.core.gdr import (
    compute_gdr_from_compact,
    compute_gdr_result_from_compact,
    compute_success_probability,
)
from gacha_simulator.core.pool import Pool, Reward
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


# ── 2. 等待结算非原子 ────────────────────────────────────────────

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


def test_banner_open_cut_point_evaluates_time_window():
    """Banner 在 available_from 开放时，同一时刻的 time_window 应已生效。"""
    main = Pool(id='main', name='main', cost=[],
                rewards=[(Reward(id='a', name='a'), 1.0)])
    second = Pool(id='second', name='second', cost=[],
                  rewards=[(Reward(id='b', name='b'), 1.0)])
    banner = Banner(
        id='b', name='b', pools={'main': main, 'second': second},
        available_from=1 * DAY, available_until=10 * DAY,
        lifecycle=[TransitionRule(
            condition='time_window', at_value=1 * DAY,
            action='switch_to', target='second',
        )],
    )
    service = GachaService(
        [banner], _WaitUntil(2 * DAY), TimeLimitCondition(10 * DAY),
        TargetCardSet([]),
    )
    result = service.run_simulation_compact(
        GachaState(resources={}), max_iterations=1,
    )
    assert result.final_time == pytest.approx(1 * DAY)
    assert banner.active_pool_id == 'second'


def test_exhausted_banner_snapshot_at_exhaust_time():
    """生命周期提前 exhaust 时，快照应停在该时刻，而不是名义结束时刻。"""
    banner = Banner(
        id='b', name='b', pools={'main': Pool(
            id='main', name='main', cost=[],
            rewards=[(Reward(id='a', name='a'), 1.0)],
        )},
        available_from=0, available_until=10 * DAY,
        lifecycle=[TransitionRule(
            condition='time_window', at_value=2 * DAY,
            action='exhaust_banner',
        )],
    )
    service = GachaService(
        [banner], _WaitUntil(3 * DAY), TimeLimitCondition(3 * DAY),
        TargetCardSet([]),
        resource_gain=ScheduleResourceGain({3: {'r': 100.0}}),
    )
    result = service.run_simulation_compact(
        GachaState(resources={'r': 0.0}), max_iterations=3,
    )
    snap = result.banner_end_resources['b']
    assert snap.get('r', 0.0) == pytest.approx(0.0)
    assert result.final_resources.get('r', 0.0) == pytest.approx(100.0)


@pytest.mark.parametrize('durations', [
    [2 * DAY],
    [1.5 * DAY, 0.5 * DAY],
    [1 * DAY, 1 * DAY],
])
def test_wait_decompositions_reach_same_state(durations):
    """同一终点、不同策略分解，终态与资源账目应一致。"""
    service = GachaService(
        [_make_banner()],
        _SeqWait(durations),
        TimeLimitCondition(2 * DAY),
        TargetCardSet([]),
        resource_gain=ScheduleResourceGain({1: {'r': 100.0}, 2: {'r': 100.0}}),
        resource_lifecycle_rules=[
            ResourceLifecycle('r', expire_at=1.5 * DAY, on_expire={'clear': True})
        ],
    )
    result = service.run_simulation_compact(
        GachaState(resources={'r': 0.0}), max_iterations=10,
    )
    assert result.final_time == pytest.approx(2 * DAY)
    assert result.final_resources.get('r', 0.0) == pytest.approx(100.0)
    assert result.total_gained.get('r', 0.0) == pytest.approx(200.0)
    assert result.total_consumed.get('r', 0.0) == pytest.approx(100.0)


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

def test_empty_target_is_undefined():
    """空目标集是未定义，不是 0，也不是 100%。"""
    compact = {}
    for key in ('target_achievement', 'target_collection', 'all_targets'):
        result = compute_gdr_result_from_compact(compact, {}, key)
        assert not result.defined, key
        assert math.isnan(result.as_float()), key

    assert math.isnan(compute_gdr_from_compact(
        compact, {}, 'target_achievement'))
    assert math.isnan(compute_success_probability(
        [compact], {}, 'target_achievement'))



