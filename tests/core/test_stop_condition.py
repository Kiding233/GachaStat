import pytest

from gacha_simulator.core.param_descriptor import ParamDescriptor
from gacha_simulator.core.stop_condition import (
    FixedActionCountCondition, ResourceThresholdCondition,
    TargetAcquiredCondition, CompositeStopCondition, AllPoolsEndCondition,
    ConsecutivePoolTargetCondition, NotCondition, TimeLimitCondition,
    create_stop_condition,
    STOP_CONDITION_REGISTRY, MAX_SIM_TIME,
)
from gacha_simulator.core.state import GachaState
from gacha_simulator.service.gacha_service import SimulationStats


def test_fixed_action_count():
    cond = FixedActionCountCondition(max_draws=10)
    state, stats = GachaState(), SimulationStats()
    assert cond.check(state, stats) is False
    stats.total_draws = 10
    assert cond.check(state, stats) is True


def test_resource_threshold():
    cond = ResourceThresholdCondition('draw_resource', 100, '<=')
    state = GachaState(resources={'draw_resource': 50})
    assert cond.check(state, SimulationStats()) is True
    state.resources['draw_resource'] = 200
    assert cond.check(state, SimulationStats()) is False


def test_target_acquired():
    """P81 §4.1-4：判据只读 state.acquired（history 兜底已删）。"""
    cond = TargetAcquiredCondition('character_a', quantity=2)
    state, stats = GachaState(), SimulationStats()
    assert cond.check(state, stats) is False
    state.add_card('character_a')
    assert cond.check(state, stats) is False
    state.add_card('character_a')
    assert cond.check(state, stats) is True


def test_next_boundary_time_conditions():
    state = GachaState()
    state.real_time = 10.0
    assert TimeLimitCondition(50.0).next_boundary(state) == 50.0
    assert AllPoolsEndCondition(80.0).next_boundary(state) == 80.0
    assert CompositeStopCondition(
        [TimeLimitCondition(50.0), AllPoolsEndCondition(80.0)], mode='any'
    ).next_boundary(state) == 50.0
    assert CompositeStopCondition(
        [TimeLimitCondition(50.0), AllPoolsEndCondition(80.0)], mode='all'
    ).next_boundary(state) == 80.0
    assert NotCondition(TimeLimitCondition(50.0)).next_boundary(state) == 50.0


def test_next_boundary_consecutive_pool_target():
    state = GachaState()
    state.real_time = 10.0
    cond = ConsecutivePoolTargetCondition(
        [('p1', 0.0, 100.0), ('p2', 100.0, 200.0)],
        {'p1': 'A', 'p2': 'B'},
        end_time=300.0,
    )
    assert cond.next_boundary(state) == 100.0


def test_composite_any():
    cond1 = FixedActionCountCondition(5)
    cond2 = ResourceThresholdCondition('draw_resource', 0, '<=')
    composite = CompositeStopCondition([cond1, cond2], mode='any')
    state = GachaState(resources={'draw_resource': 0})
    assert composite.check(state, SimulationStats()) is True


# ── P79 4b2b2：递归条件树求值（8.2「递归条件树求值」整行）────────────

def test_not_condition_negates_child():
    state = GachaState(resources={'draw_resource': 0})
    inner = ResourceThresholdCondition('draw_resource', 0, '<=')
    assert inner.check(state, SimulationStats()) is True
    assert NotCondition(inner).check(state, SimulationStats()) is False
    # description 必须实现——CompositeStopCondition.description 会逐个调用子节点
    assert '非(' in NotCondition(inner).description()


def test_create_stop_condition_empty_tree_returns_none():
    """空树规范化：None / 空字典 → None（= 仅引擎硬边界收口）。"""
    assert create_stop_condition(None) is None
    assert create_stop_condition({}) is None


def test_create_stop_condition_leaf_filters_type_key():
    """叶子表带 type 键时构造不抛 TypeError（4b2b2 的键白名单过滤）。"""
    cond = create_stop_condition({'type': 'fixed_action_count', 'max_draws': 3})
    assert isinstance(cond, FixedActionCountCondition)
    assert cond.max_draws == 3

    # TOML 往返可能残留 mode——一并剔除
    cond2 = create_stop_condition(
        {'type': 'all_pools_end', 'end_time': 123.0, 'mode': 'any'})
    assert isinstance(cond2, AllPoolsEndCondition)
    assert cond2.end_time == 123.0


def test_create_stop_condition_leaf_defaults_from_descriptors():
    """叶子缺省参数由 List[ParamDescriptor] 的 default 补齐。"""
    cond = create_stop_condition({'type': 'fixed_action_count'})
    assert cond.max_draws == 100
    cond2 = create_stop_condition({'type': 'consecutive_pool_target'})
    assert cond2.pool_schedules == [] and cond2.pool_targets == {}


def test_create_stop_condition_recursive_tree_and_evaluation():
    """任意深度嵌套：树构造 + check 结果正确。"""
    state = GachaState(resources={'draw_resource': 10})
    tree = {
        'mode': 'any',
        'conditions': [
            {'type': 'target_acquired', 'target_id': 'x', 'quantity': 1},
            {'mode': 'all', 'conditions': [
                {'type': 'resource_threshold', 'resource': 'draw_resource',
                 'operator': '<=', 'threshold': 100},
                {'mode': 'not', 'conditions': [
                    {'type': 'target_acquired', 'target_id': 'y', 'quantity': 1}]},
            ]},
        ],
    }
    cond = create_stop_condition(tree)
    assert isinstance(cond, CompositeStopCondition) and cond.mode == 'any'
    inner = cond.conditions[1]
    assert isinstance(inner, CompositeStopCondition) and inner.mode == 'all'
    assert isinstance(inner.conditions[1], NotCondition)
    # A 未达成；Y 成立（10 <= 100）；not B 成立（y 未持有）→ any 为真
    assert cond.check(state, SimulationStats()) is True


def test_create_stop_condition_conditions_present_skips_registry():
    """判别键：conditions 在场即不查 registry——该节点自带的 type 被忽略。"""
    cond = create_stop_condition({
        'mode': 'any',
        'type': 'no_such_condition_type',
        'conditions': [{'type': 'fixed_action_count', 'max_draws': 1}],
    })
    assert isinstance(cond, CompositeStopCondition)


def test_create_stop_condition_unknown_type_raises():
    """叶子形态下未知 type 仍抛 ValueError。"""
    with pytest.raises(ValueError):
        create_stop_condition({'type': 'no_such_condition_type'})


def test_create_stop_condition_not_requires_exactly_one_child():
    """否定节点恰带一个子节点——多子节点不得静默取首个。"""
    with pytest.raises(ValueError):
        create_stop_condition({'mode': 'not', 'conditions': [
            {'type': 'fixed_action_count'}, {'type': 'time_limit'}]})
    ok = create_stop_condition({'mode': 'not', 'conditions': [
        {'type': 'fixed_action_count', 'max_draws': 1}]})
    assert isinstance(ok, NotCondition)


def test_create_stop_condition_rejects_malformed_nodes():
    with pytest.raises(ValueError):
        create_stop_condition({'mode': 'xor', 'conditions': []})
    with pytest.raises(ValueError):
        create_stop_condition({'foo': 1})            # 非空但既无 conditions 也无 type
    with pytest.raises(ValueError):
        create_stop_condition({'mode': 'any', 'conditions': {'a': 1}})


# ── P79 4b2a：复合条件的求值与元数据形状（8.2「复合条件」行）────────

def test_composite_empty_conditions_not_vacuously_true():
    """空条件数组不得恒真——mode='all' 下 all([]) == True 会让内层恒真，
    外层 any(用户条件, 硬边界) 短路，模拟在 iteration 0 结束。"""
    state = GachaState(resources={'draw_resource': 100})
    assert CompositeStopCondition([], mode='all').check(state, SimulationStats()) is False
    assert CompositeStopCondition([], mode='any').check(state, SimulationStats()) is False


def test_composite_all_mode_evaluation():
    state = GachaState(resources={'draw_resource': 0})
    a = FixedActionCountCondition(2)
    b = ResourceThresholdCondition('draw_resource', 0, '<=')
    composite = CompositeStopCondition([a, b], mode='all')
    stats = SimulationStats()
    # a 未满足（total_draws 不足）
    assert composite.check(state, stats) is False
    # 两者均满足
    stats.total_draws = 2
    assert composite.check(state, stats) is True


def test_registry_param_metadata_is_descriptor_list():
    """7 个条目的 params 均为 List[ParamDescriptor]（与 StrategyMeta.params 同形）。"""
    assert len(STOP_CONDITION_REGISTRY) == 7
    for key, entry in STOP_CONDITION_REGISTRY.items():
        params = entry['params']
        assert isinstance(params, list), key
        for pdesc in params:
            assert isinstance(pdesc, ParamDescriptor), f'{key}: {pdesc!r}'


def test_coaxial_condition_range_covers_default_end_time():
    """与硬边界同轴条件（all_pools_end / time_limit）的阈值上界须覆盖 end_time 量级。

    沿用 FloatParam 类默认 max_val=99999.0（约 1.16 天）会让 5.7 的「以
    env.end_time 秒预填」被控件静默钳位，恰好构造出要防的失效形态。
    """
    DEFAULT_END_TIME = 168 * 86400          # 默认配置 168 天
    for key, pname in (('all_pools_end', 'end_time'), ('time_limit', 'max_time')):
        pdesc = next(p for p in STOP_CONDITION_REGISTRY[key]['params'] if p.key == pname)
        assert pdesc.max_val == MAX_SIM_TIME
        assert pdesc.max_val > DEFAULT_END_TIME


# ══════════════════════════════════════════════════════════════════
# P79 R20：条件树形态问题检查（未声明叶子键 / mode 缺 conditions）
# ══════════════════════════════════════════════════════════════════

def _shape(tree):
    from gacha_simulator.core.stop_condition import stop_condition_shape_issues
    return stop_condition_shape_issues(tree)


def test_shape_issues_reports_unknown_leaf_keys():
    """叶子含未声明参数键：构造时被忽略、该参数落回默认值，须报出。

    键名笔误（把 max_draws 写成 count）此前是零信号故障：配置写着 500、
    实际跑的是 100，加载期无告警、保存闸门也放行。
    """
    tree = {'mode': 'any', 'conditions': [
        {'type': 'fixed_action_count', 'count': 500}]}
    issues = _shape(tree)
    assert len(issues) == 1, issues
    assert 'count' in issues[0]
    assert 'max_draws' in issues[0], '讯息须给出合法键名，否则用户无从改正'
    assert 'conditions[0]' in issues[0], '须带路径定位到具体节点'


def test_shape_issues_reports_mode_without_conditions():
    """mode 在场但缺 conditions：5.6 三形态之外的第四种。"""
    issues = _shape({'mode': 'any'})
    assert len(issues) == 1, issues
    assert 'conditions' in issues[0]
    assert "'any'" in issues[0]


def test_shape_issues_silent_on_valid_nested_tree():
    """合法树不得误报：复合 / 否定 / 叶子三形态齐备。"""
    tree = {'mode': 'any', 'conditions': [
        {'type': 'time_limit', 'max_time': 1.0},
        {'mode': 'not', 'conditions': [
            {'type': 'target_acquired', 'target_id': 'x', 'quantity': 1}]},
        {'mode': 'all', 'conditions': [
            {'type': 'last_draw_card', 'card_id': 'c1'}]},
    ]}
    assert _shape(tree) == []
    assert _shape(None) == []
    assert _shape({}) == []


def test_shape_issues_tolerates_lingering_mode_on_leaf():
    """叶子表里残留的 mode 不算未声明参数键（5.6 明示容忍，白名单会过滤它）。

    该形态能正常构造（mode 被丢弃），故不属「配置没按你写的生效」。
    """
    assert _shape({'type': 'time_limit', 'max_time': 1.0, 'mode': 'any'}) == []


def test_shape_issues_is_total():
    """全函数：输入非法时交给构造期报错，本函数只负责产出讯息，不得抛异常。"""
    assert _shape('不是字典') == []
    assert _shape([{'type': 'time_limit'}]) == []
    assert _shape({'type': 'no_such_type', 'foo': 1}) == []
