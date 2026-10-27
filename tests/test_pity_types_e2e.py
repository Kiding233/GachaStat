"""5.27 系统性 debug 补的端到端测试：13 个保底类型各自经 run_batch_parallel 跑真实模拟。

已有端到端 golden（p79/p82）只覆盖默认配置里的 soft_interval 一个类型；本文件补
「每个 btype 都能被 batch_simulator 端到端执行」的守卫：加载 TOML → 构造 env → 跑模拟
→ 产出 CompactResult 且无告警。不校验逐抽数值（由单元/等价装置负责），只校验可运行性与状态落点。
"""
import pytest

from gacha_simulator.core.config_toml import load_toml
from gacha_simulator.service.batch_simulator import SimulationEnvBuilder, run_batch_parallel

_TYPE_PARAMS = {
    # (TOML 参数, 生效前状态注入)：init 让保底在查询时处于「已满足触发条件」的状态，
    # 否则 soft/hard 在 counter=0 时是恒等算子，测试对 no-op 引擎也会绿（语义审查 C1）。
    'soft_interval': ('start = 74\nend = 90', 'counter_init = 74'),
    'soft_additive': ('start = 74\nincrement = 6.25', 'counter_init = 74'),
    'soft_step': ('deltas = [[74, 0.0625], [90, 0.0]]', 'counter_init = 73'),
    'hard': ('threshold = 90', 'counter_init = 90'),
    'hard_exclude_owned_skip': ('threshold = 90', 'counter_init = 89'),
    'hard_exclude_owned_any': ('threshold = 90', 'counter_init = 89'),
    'rotating': ('', 'guaranteed_init = true'),
    'rotating_soft': ('start = 50\nend = 90\nincrement = 5.0', 'counter_init = 50'),
    'rotating_cr': ('cr_counter_threshold = 3\ncr_base_rate = 0.018', ''),
    'rotating_cr_soft': ('cr_counter_threshold = 3\ncr_base_rate = 0.018\nstart = 50\nend = 90\nincrement = 5.0', 'counter_init = 49'),
    'rotating_inverse': ('', 'guaranteed_init = true'),
    'targeted': ('fate_threshold = 1\nselected_card_init = \'up\'', 'fate_points_init = 1'),
    'targeted_soft': ('fate_threshold = 1\nselected_card_init = \'up\'\nstart = 50\nend = 90\nincrement = 5.0', 'fate_points_init = 1'),
}


def _toml_for(btype):
    params, init = _TYPE_PARAMS[btype]
    head = (
        '[meta]\nversion = "2.3.0"\n\n[resources]\ninitial = { draw_resource = 200000 }\n\n'
        '[rarities]\nranks = [\n    ["SSR"],\n    ["SR"],\n    ["R"],\n]\n\n'
        '[[banner]]\nid = "b"\nname = "b"\nstart_day = 0\nend_day = 400\n\n'
        '[[banner.pool]]\nid = "main"\ncost = "draw_resource:160"\n\n'
        '[[banner.pool.reward]]\ncard_id = "up"\nprobability = 0.5\nrarity = "SSR"\nfeatured = true\n\n'
        '[[banner.pool.reward]]\ncard_id = "std"\nprobability = 0.5\nrarity = "SSR"\nfeatured = false\n\n'
        '[[targets]]\ncard_id = "up"\nquantity = 1\npool_ids = ["b.main"]\n\n'
    )
    extra = ('\n' + init) if init else ''
    return head + '[[pity]]\nname = "p"\ntype = "' + btype + '"\nscope = "ssr"\n' + params + extra + '\n'


@pytest.mark.parametrize('btype', sorted(_TYPE_PARAMS))
def test_every_pity_type_runs_end_to_end(btype, tmp_path):
    """每个 btype 经 TOML 加载 → SimulationEnvBuilder → run_batch_parallel 真实抽卡循环。

    覆盖链路：TOML 解析（含 [resources] initial）→ store → env → BatchResult。
    断言有抽数、无告警，并检查保底命名空间出现在 draw_pity_names 中。

    **判别力边界（2026-10-28 语义审查 C1）**：本文件只验证「13 个 type 都能被真实
    抽卡循环端到端执行」，不验证「生效态概率正确」——初始状态下 soft/hard 的
    Modifier 条件不成立，该层由 tests/core/test_pity_*.py 的单元/集成用例覆盖
    （逐抽轨迹、状态键、概率搬运）。不要把本文件当作 13 类型的语义收口依据。
    """
    path = tmp_path / (btype + '.toml')
    path.write_text(_toml_for(btype), encoding='utf-8')
    store = load_toml(str(path))
    env = SimulationEnvBuilder.from_config_store(store)
    specs = {tc.card_id: tc.quantity for tc in store.target_cards}
    batch = run_batch_parallel(
        env=env, target_specs=specs, initial_resources=dict(store.initial_resources),
        num_simulations=1, max_workers=1, seed=42,
        strategy_key='fixed_count', strategy_params={'count': 120})
    assert batch.results, btype + ': 模拟未产出结果'
    r = batch.results[0]
    assert r.warnings == [], btype + ': 告警 ' + repr(r.warnings)
    assert r.total_draws > 0, btype + ': 零抽数'
    assert 'p' in (r.draw_pity_names or []), btype + ': 保底命名空间未出现在抽卡记录'
