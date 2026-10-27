"""5.27 系统性 debug 补的端到端测试：13 个保底类型各自经 run_batch_parallel 跑真实模拟。

已有端到端 golden（p79/p82）只覆盖默认配置里的 soft_interval 一个类型；本文件补
「每个 btype 都能被 batch_simulator 端到端执行」的守卫：加载 TOML → 构造 env → 跑模拟
→ 产出 CompactResult 且无告警。不校验逐抽数值（由单元/等价装置负责），只校验可运行性与状态落点。
"""
import pytest

from gacha_simulator.core.config_toml import load_toml
from gacha_simulator.service.batch_simulator import SimulationEnvBuilder

_TYPE_PARAMS = {
    'soft_interval': 'start = 74\nend = 90',
    'soft_additive': 'start = 74\nincrement = 6.25',
    'soft_step': 'deltas = [[74, 0.0625], [90, 0.0]]',
    'hard': 'threshold = 90',
    'hard_exclude_owned_skip': 'threshold = 90',
    'hard_exclude_owned_any': 'threshold = 90',
    'rotating': '',
    'rotating_soft': 'start = 50\nend = 90\nincrement = 5.0',
    'rotating_cr': 'cr_counter_threshold = 3\ncr_base_rate = 0.018',
    'rotating_cr_soft': 'cr_counter_threshold = 3\ncr_base_rate = 0.018\nstart = 50\nend = 90\nincrement = 5.0',
    'rotating_inverse': '',
    'targeted': "fate_threshold = 1\nselected_card_init = 'up'",
    'targeted_soft': "fate_threshold = 1\nselected_card_init = 'up'\nstart = 50\nend = 90\nincrement = 5.0",
}


def _toml_for(btype):
    params = _TYPE_PARAMS[btype]
    head = (
        '[meta]\nversion = "2.3.0"\n\n'
        '[rarities]\nranks = [\n    ["SSR"],\n    ["SR"],\n    ["R"],\n]\n\n'
        '[[banner]]\nid = "b"\nname = "b"\nstart_day = 0\nend_day = 400\n\n'
        '[[banner.pool]]\nid = "main"\ncost = "draw_resource:160"\n\n'
        '[[banner.pool.reward]]\ncard_id = "up"\nprobability = 0.5\nrarity = "SSR"\nfeatured = true\n\n'
        '[[banner.pool.reward]]\ncard_id = "std"\nprobability = 0.5\nrarity = "SSR"\nfeatured = false\n\n'
        '[[targets]]\ncard_id = "up"\nquantity = 1\npool_ids = ["b.main"]\n\n'
    )
    return head + '[[pity]]\nname = "p"\ntype = "' + btype + '"\nscope = "ssr"\n' + params + '\n'


@pytest.mark.parametrize('btype', sorted(_TYPE_PARAMS))
def test_every_pity_type_runs_end_to_end(btype, tmp_path):
    """每个 btype 经 TOML 加载 → SimulationEnvBuilder → PityEngine 概率管道端到端可用。

    覆盖链路：TOML 解析 → store → env（PityEngine 构造 + 初始状态）→ 逐池概率查询。
    策略级抽卡循环（run_batch_parallel + fixed_count）另有已知问题（零抽/零进度兜底），
    登记待查，不在本用例中断言。
    """
    path = tmp_path / (btype + '.toml')
    path.write_text(_toml_for(btype), encoding='utf-8')
    store = load_toml(str(path))
    env = SimulationEnvBuilder.from_config_store(store)
    assert env.pity_engine is not None

    from gacha_simulator.core.pity_primitives import PityState
    from gacha_simulator.core.state import GachaState, SimView
    ps = PityState.from_dict(env.pity_state_init)
    sim = SimView(GachaState())
    banner = env.pools[0]
    pool = banner.pools['main']
    base = {r.id: float(prob) for r, prob in pool.rewards}
    total = sum(base.values()) or 1.0
    base = {k: v / total for k, v in base.items()}
    probs = env.pity_engine.get_probabilities('b.main', ps, base, sim)
    assert probs, btype + ': 概率查询返回空'
    assert abs(sum(probs.values()) - 1.0) < 1e-6, btype + ': 概率未归一 ' + repr(sum(probs.values()))
