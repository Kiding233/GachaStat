"""S8 口径 3 的六场景回归（2026-11-03，计划 §六 2612 落地）。

原六场景数据在 `§3.14.3.1`（历史提交 d813393），随 2026-10-06「条件外置取消」改判而消失；
对照对象「旧类 + factor_override」也已随 GATE-5 删除。本文件按用户 2026-11-03 的裁定，
把六场景改成「新形态的固定期望 + 不变量断言」：

- 测试池：f1(SSR/UP, 0.004)、f2(SSR/UP, 0.002)、s1(SSR/非UP, 0.005)、sr1(SR, 0.05)、r1(R, 0.939)；
- 六场景：hard 的 scope ∈ {ssr, sr, r} × target_featured ∈ {False, True}；
- 断言：Σ=1、A 组内比例保持、更高稀有度卡原值不动、Q 组清零。
"""

import pytest

from gacha_simulator.core.config_store import PityDef
from gacha_simulator.core.pity import DrawInfo, PityContext, PityState, create_behavior
from gacha_simulator.core.state import GachaState, SimView

_SIM = SimView(GachaState())

BASE = {'f1': 0.004, 'f2': 0.002, 's1': 0.005, 'sr1': 0.05, 'r1': 0.939}
SCOPE_CARDS = {'ssr': ('f1', 'f2', 's1'), 'sr': ('sr1',), 'r': ('r1',)}
FEATURED = {'ssr': ('f1', 'f2')}


def _ctx(state, scope='ssr', tf=False, base=None):
    base = dict(base or BASE)
    draw = DrawInfo(
        pool_id='p1', pool_instance_id='p1_0',
        reward_id='f1', reward_rarity='ssr', is_featured=True,
        scope_cards=SCOPE_CARDS, featured_cards=FEATURED,
        base_probabilities=dict(base),
        rarity_rank={'ssr': 0, 'sr': 1, 'r': 2},
    )
    return PityContext(draw=draw, current=dict(base), state=state, sim=_SIM)


def _hard_triggered(scope, tf):
    """构造一个已到阈值的 hard 骨架。"""
    state = PityState()
    pity = create_behavior(
        PityDef(name='h', btype='hard', scope=scope,
                target_featured=tf, threshold=90), state)
    pity._rebind_state(state)
    state.set('h', 'counter', 90)
    return pity, state


@pytest.mark.parametrize('scope,tf', [
    ('ssr', False), ('ssr', True),
    ('sr', False), ('sr', True),
    ('r', False), ('r', True),
])
def test_hard_six_scenarios(scope, tf):
    """六场景：Σ=1、非负、A 组内比例保持、更高稀有度原值不动、Q 清零。"""
    pity, state = _hard_triggered(scope, tf)
    out = pity.before_draw(_ctx(state, scope, tf))

    assert sum(out.values()) == pytest.approx(1.0)
    assert all(v >= 0 for v in out.values())

    # 更高稀有度卡原值不动（ssr 在 sr/r 场景、sr 在 r 场景）
    if scope in ('sr', 'r'):
        for c in ('f1', 'f2', 's1'):
            assert out[c] == pytest.approx(BASE[c]), f'{c} 是更高稀有度，不应被改动'
    if scope == 'r':
        assert out['sr1'] == pytest.approx(BASE['sr1'])

    # A 组内比例保持（f1:f2 = 2:1），tf=True 时 A=featured 两张、tf=False 时 A=scope 全部
    if scope == 'ssr':
        assert out['f1'] / out['f2'] == pytest.approx(2.0)

    # Q 组清零（更低稀有度）
    if scope == 'ssr':
        assert out['sr1'] == pytest.approx(0.0)
        assert out['r1'] == pytest.approx(0.0)
    elif scope == 'sr':
        assert out['r1'] == pytest.approx(0.0)


# 六场景的逐卡固定期望（手算，见 HardModifier 的 A/Q 定义）
# 输入：f1=0.004 f2=0.002 s1=0.005 sr1=0.05 r1=0.939
EXPECTED = {
    ('ssr', False): {'f1': 0.004 / 0.011, 'f2': 0.002 / 0.011,
                     's1': 0.005 / 0.011, 'sr1': 0.0, 'r1': 0.0},
    ('ssr', True): {'f1': 2.0 / 3.0, 'f2': 1.0 / 3.0,
                    's1': 0.0, 'sr1': 0.0, 'r1': 0.0},
    ('sr', False): {'f1': 0.004, 'f2': 0.002, 's1': 0.005,
                    'sr1': 0.989, 'r1': 0.0},
    ('sr', True): {'f1': 0.004, 'f2': 0.002, 's1': 0.005,
                   'sr1': 0.989, 'r1': 0.0},
    ('r', False): dict(BASE),   # 最低稀有度：Q 空 → 恒等
    ('r', True): dict(BASE),
}


@pytest.mark.parametrize('scope,tf', list(EXPECTED))
def test_hard_six_scenarios_exact(scope, tf):
    """六场景的**逐卡固定期望**（计划 2614 的「卡级逐卡」要求）。"""
    pity, state = _hard_triggered(scope, tf)
    out = pity.before_draw(_ctx(state, scope, tf))
    for cid, want in EXPECTED[(scope, tf)].items():
        assert out[cid] == pytest.approx(want, abs=1e-12), (
            f'({scope}, tf={tf}) 的 {cid}：期望 {want}，实际 {out[cid]}')
