"""GDR 定义域、批次门与联合 GDR 的回归测试。"""

import math

import pytest

from gacha_simulator.core.gdr import (
    GDRCalculator,
    GDRResult,
    compute_gdr_batch,
    compute_gdr_result_from_cumulative,
    compute_gdr_result_from_compact,
    compute_success_probability,
)
from gacha_simulator.core.joint_gdr import (
    JointGDRSpec,
    compute_joint_gdr_batch,
    compute_joint_gdr_sample,
    estimate_joint_density,
)


def _compact(total_consumed=None, card_counts=None, pool_draw_counts=None,
             pool_card_counts=None, final_time=0.0):
    return {
        'total_consumed': total_consumed or {},
        'card_counts': card_counts or {},
        'pool_draw_counts': pool_draw_counts or {},
        'pool_card_counts': pool_card_counts or {},
        'final_time': final_time,
    }


# ── GDRResult 构造器 ──────────────────────────────────────────────

def test_gdr_result_ok_rejects_non_finite():
    with pytest.raises(ValueError):
        GDRResult.ok(float('inf'))
    with pytest.raises(ValueError):
        GDRResult.ok(float('nan'))
    assert GDRResult.ok(1.5).value == 1.5


# ── 新补的未定义语义 ──────────────────────────────────────────────

def test_ssr_collection_empty_ssr_ids_is_undefined():
    result = compute_gdr_result_from_compact(
        _compact(card_counts={'ssr': 1}), {}, 'ssr_collection', ssr_ids=set(),
    )
    assert not result.defined
    assert result.reason == 'empty ssr_ids'


def test_ssr_collection_defined_with_ssr_ids():
    result = compute_gdr_result_from_compact(
        _compact(card_counts={'ssr': 1}), {}, 'ssr_collection', ssr_ids={'ssr'},
    )
    assert result.defined
    assert result.value == 1.0


def test_resource_efficiency_zero_consumed_is_undefined():
    result = compute_gdr_result_from_compact(
        _compact(total_consumed={'draw_resource': 0.0}, card_counts={'a': 1}),
        {'a': 1}, 'resource_efficiency',
    )
    assert not result.defined
    assert 'zero consumed resource' in result.reason


def test_resource_efficiency_empty_target_with_consumption_is_zero():
    result = compute_gdr_result_from_compact(
        _compact(total_consumed={'draw_resource': 160}), {},
        'resource_efficiency',
    )
    assert result.defined
    assert result.value == 0.0


def test_resource_per_card_empty_target_is_undefined():
    result = compute_gdr_result_from_compact(
        _compact(total_consumed={'draw_resource': 160}), {},
        'resource_per_card',
    )
    assert not result.defined
    assert result.reason == 'empty target_specs'


def test_resource_per_card_zero_obtained_is_undefined():
    result = compute_gdr_result_from_compact(
        _compact(total_consumed={'draw_resource': 160}), {'a': 1},
        'resource_per_card',
    )
    assert not result.defined
    assert result.reason == 'no target card obtained'


def test_resource_per_card_defined_normal():
    result = compute_gdr_result_from_compact(
        _compact(total_consumed={'draw_resource': 320}, card_counts={'a': 1}),
        {'a': 1}, 'resource_per_card',
    )
    assert result.defined
    assert result.value == 320.0


def test_per_pool_draw_rate_no_draws_is_undefined():
    result = compute_gdr_result_from_compact(
        _compact(pool_draw_counts={}), {'a': 1}, 'per_pool_draw_rate',
    )
    assert not result.defined
    assert result.reason == 'no pool with draws'


def test_per_pool_draw_rate_empty_target_with_draws_is_zero():
    result = compute_gdr_result_from_compact(
        _compact(pool_draw_counts={'p': 1}), {}, 'per_pool_draw_rate',
    )
    assert result.defined
    assert result.value == 0.0


def test_weapon_character_ratio_empty_map_is_undefined():
    result = compute_gdr_result_from_compact(
        _compact(card_counts={'w': 1}), {}, 'weapon_character_ratio',
        weapon_character_map={},
    )
    assert not result.defined
    assert result.reason == 'empty weapon_character_map'


def test_weapon_character_ratio_no_character_is_undefined():
    result = compute_gdr_result_from_compact(
        _compact(card_counts={'w': 1}), {}, 'weapon_character_ratio',
        weapon_character_map={'w': 'c'},
    )
    assert not result.defined
    assert result.reason == 'no character card obtained'


def test_draw_conversion_efficiency_zero_consumed_is_undefined():
    result = compute_gdr_result_from_compact(
        _compact(total_consumed={}), {}, 'draw_conversion_efficiency',
        cost_per_draw=160,
    )
    assert not result.defined
    assert result.reason == 'zero draw resource consumed'


def test_draw_conversion_efficiency_invalid_cost_is_undefined():
    result = compute_gdr_result_from_compact(
        _compact(total_consumed={'draw_resource': 160}), {},
        'draw_conversion_efficiency', cost_per_draw=0,
    )
    assert not result.defined
    assert result.reason == 'invalid cost_per_draw'


def test_weighted_satisfaction_empty_target_is_empty_sum_zero():
    result = compute_gdr_result_from_compact(
        _compact(), {}, 'weighted_satisfaction',
    )
    assert result.defined
    assert result.value == 0.0


def test_weighted_satisfaction_obtainable_empty_target_is_zero():
    result = compute_gdr_result_from_compact(
        _compact(), {}, 'weighted_satisfaction_obtainable',
    )
    assert result.defined
    assert result.value == 0.0


def test_zero_quantity_target_is_undefined_for_ratio_metrics():
    compact = _compact(card_counts={'a': 1})
    for key in ('target_achievement', 'target_collection', 'all_targets'):
        result = compute_gdr_result_from_compact(compact, {'a': 0}, key)
        assert not result.defined, key


def test_cumulative_result_api_marks_zero_obtained_undefined():
    snapshot = {
        'cumulative_consumed': {'draw_resource': 160.0},
        'cumulative_gained': {},
        'cumulative_card_counts': {},
        'cumulative_initial_counts': {},
        'cumulative_draws': 1,
        'cumulative_pity_draws': 0,
        'pool_end_time': 0.0,
    }
    result = compute_gdr_result_from_cumulative(
        snapshot, {'a': 1}, 'resource_per_card',
    )
    assert not result.defined
    assert result.reason == 'no target card obtained'


# ── 批次门 ────────────────────────────────────────────────────────

def test_batch_gate_all_defined():
    batch = compute_gdr_batch(
        [_compact(card_counts={'a': 1}), _compact(card_counts={'a': 2})],
        {'a': 1}, 'target_card_draws',
    )
    assert batch.defined
    assert batch.n_total == 2
    assert batch.values == (1.0, 2.0)


def test_batch_gate_one_undefined_poisons_batch():
    batch = compute_gdr_batch(
        [
            _compact(total_consumed={'draw_resource': 160}, card_counts={'a': 1}),
            _compact(total_consumed={'draw_resource': 160}, card_counts={}),
        ],
        {'a': 1}, 'resource_per_card',
    )
    assert not batch.defined
    assert batch.n_total == 2
    assert batch.n_undefined == 1
    assert batch.values is None
    assert 'no target card obtained' in batch.reasons


def test_batch_gate_empty_batch_is_undefined():
    batch = compute_gdr_batch([], {'a': 1}, 'target_card_draws')
    assert not batch.defined
    assert batch.reason == 'empty batch'


def test_batch_gate_none_is_counted_as_undefined():
    batch = compute_gdr_batch(
        [_compact(card_counts={'a': 1}), None], {'a': 1}, 'target_card_draws',
    )
    assert not batch.defined
    assert batch.n_total == 2
    assert batch.n_undefined == 1
    assert 'missing sample (None)' in batch.reasons


def test_success_batch_undefined_not_counted_as_failure():
    calc = GDRCalculator({'a': 1}, gdr_key='resource_per_card', gdr_threshold=200)
    result = calc.check_batch_result([
        _compact(total_consumed={'draw_resource': 160}, card_counts={'a': 1}),
        _compact(total_consumed={'draw_resource': 160}, card_counts={}),
    ])
    assert not result.defined
    assert result.n_total == 2
    assert result.n_defined == 1
    assert result.n_undefined == 1
    assert result.n_success == 1
    assert result.success_rate is None


def test_is_success_undefined_returns_none():
    calc = GDRCalculator({'a': 1}, gdr_key='resource_per_card', gdr_threshold=200)
    assert calc.is_success(_compact(total_consumed={'draw_resource': 160})) is None


def test_compute_success_probability_undefined_is_nan():
    p = compute_success_probability(
        [
            _compact(total_consumed={'draw_resource': 160}, card_counts={'a': 1}),
            _compact(total_consumed={'draw_resource': 160}, card_counts={}),
        ],
        {'a': 1}, 'resource_per_card', 200,
    )
    assert math.isnan(p)


# ── 联合 GDR ──────────────────────────────────────────────────────

def _calc(key, target_specs=None):
    return GDRCalculator(target_specs or {'a': 1}, gdr_key=key)


def test_joint_gdr_spec_rejects_wrong_arity():
    with pytest.raises(ValueError):
        JointGDRSpec(('a',))
    with pytest.raises(ValueError):
        JointGDRSpec(('a', 'b', 'c', 'd'))
    with pytest.raises(ValueError):
        JointGDRSpec(('a', 'a'))


def test_joint_gdr_two_keys_all_defined():
    spec = JointGDRSpec(('resource_consumed', 'target_card_draws'))
    compacts = [
        _compact(total_consumed={'draw_resource': 160}, card_counts={'a': 1}),
        _compact(total_consumed={'draw_resource': 320}, card_counts={'a': 2}),
    ]
    batch = compute_joint_gdr_batch(
        compacts, spec, [_calc('resource_consumed'), _calc('target_card_draws')],
    )
    assert batch.defined
    assert batch.samples == ((160.0, 1.0), (320.0, 2.0))


def test_joint_gdr_three_keys_all_defined():
    spec = JointGDRSpec(('resource_consumed', 'target_card_draws', 'target_achievement'))
    compact = _compact(total_consumed={'draw_resource': 160}, card_counts={'a': 1})
    ok, values, reasons = compute_joint_gdr_sample(
        compact, spec,
        [_calc('resource_consumed'), _calc('target_card_draws'), _calc('target_achievement')],
    )
    assert ok
    assert values == (160.0, 1.0, 1.0)
    assert reasons == ()


def test_joint_gdr_one_undefined_component_poisons_batch():
    spec = JointGDRSpec(('resource_consumed', 'resource_per_card'))
    compacts = [
        _compact(total_consumed={'draw_resource': 160}, card_counts={'a': 1}),
        _compact(total_consumed={'draw_resource': 160}, card_counts={}),
    ]
    batch = compute_joint_gdr_batch(
        compacts, spec, [_calc('resource_consumed'), _calc('resource_per_card')],
    )
    assert not batch.defined
    assert batch.n_total == 2
    assert batch.n_undefined == 1
    assert batch.samples is None


def test_estimate_joint_density_marks_dense_cluster_higher():
    import numpy as np
    dense = np.zeros((40, 3))
    outlier = np.array([[10.0, 10.0, 10.0]])
    density = estimate_joint_density(np.vstack([dense, outlier]), bins=6)
    assert density.shape == (41,)
    assert density[0] > density[-1]


def test_estimate_joint_density_empty():
    import numpy as np
    assert estimate_joint_density(np.zeros((0, 3))).shape == (0,)


def test_estimate_joint_density_rejects_wrong_shape():
    import numpy as np
    import pytest
    with pytest.raises(ValueError):
        estimate_joint_density(np.zeros((4, 2)))
