"""GDR 未定义在分析服务层的表现：标量分析不可用，联合 GDR 可用。"""

from gacha_simulator.core.config_store import ConfigStore
from gacha_simulator.webui.analysis_service import AnalysisService


def _compact(with_target):
    return {
        'total_consumed': {'draw_resource': 160.0},
        'card_counts': {'a': 1} if with_target else {},
        'total_draws': 1,
        'final_time': 0.0,
    }


def _service():
    dataset = {
        'aggregate_data': [_compact(True), _compact(False)],
        'target_specs': {'a': 1},
        'ssr_ids': [],
        'target_ids': ['a'],
    }
    return AnalysisService(dataset, ConfigStore())


def test_scalar_gdr_dist_unavailable_when_any_sample_undefined():
    svc = _service()
    sections = svc._gdr_dist({'gdr': ['resource_per_card']})
    summary = next(s for s in sections if s['key'] == 'summary')
    assert summary['items']['状态'] == '标量分布不可用'
    assert summary['items']['未定义样本'] == '1 / 2'


def test_scalar_gdr_statistics_unavailable_when_any_sample_undefined():
    svc = _service()
    sections = svc._gdr_statistics({'gdr': 'resource_per_card'})
    summary = next(s for s in sections if s['key'] == 'summary')
    assert summary['items']['状态'] == '标量分布不可用'


def test_success_rate_unavailable_when_any_sample_undefined():
    svc = _service()
    sections = svc._success_rate({
        'gdr': 'resource_per_card', 'threshold': 200, 'scope': 'overall',
    })
    table = next(s for s in sections if s['key'] == 'table')
    assert table['rows'][0][0] == '不可用'


def test_joint_gdr_works_with_always_defined_components():
    svc = _service()
    sections = svc._joint_gdr({'gdr': ['resource_consumed', 'target_card_draws']})
    assert any(s['key'] == 'chart' for s in sections)
    summary = next(s for s in sections if s['key'] == 'summary')
    assert summary['items']['样本数'] == 2


def test_joint_gdr_unavailable_when_component_undefined():
    svc = _service()
    sections = svc._joint_gdr({'gdr': ['resource_consumed', 'resource_per_card']})
    summary = next(s for s in sections if s['key'] == 'summary')
    assert summary['items']['状态'] == '不可用'
    assert summary['items']['未定义样本'] == '1 / 2'


def test_risk_table_still_available_when_some_metrics_undefined():
    """一个指标未定义不应让整张风险表失效；未定义指标单独列表。"""
    svc = _service()
    sections = svc._risk_var_cvar({})
    assert any(s['key'] == 'table' and s['title'].startswith('GDR 风险指标')
               for s in sections)
    assert any(s.get('title') == '未参与风险表的 GDR' for s in sections)


def test_correlation_matrix_still_available_when_some_metrics_undefined():
    svc = _service()
    sections = svc._correlation({})
    assert any(s['key'] == 'chart' for s in sections)
    assert any(s.get('title') == '未参与相关矩阵的 GDR' for s in sections)
