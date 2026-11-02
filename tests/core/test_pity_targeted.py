"""P56 阶段十三-a：targeted 族（定轨 / 定轨 + 软保底）单元测试。

**P64 S7d 改造（旧类直构 → 新架构）**：原文件以 targeted 族两个旧行为类直构；
改造后一律经 `create_behavior(PityDef(...), state)` 取统一骨架 `Pity`。旧类内部
结构在新架构下的对应物：

| 旧形态 | 新承载点 |
|--------|----------|
| `fate_points` / `losses` | `Pity._trackers` 里的 `FateTracker`（`_ctls[...]`） |
| `guaranteed` / `lost_rotating` | 同上（`FateTracker` 的 flag 类键） |
| `counter`（`_soft` 变体） | `Pity._trackers` 里的 `CounterTracker`（`_counter`） |
| `_is_hit()` | `FateTracker` 的 `judge='selected'` 判据（内联），对外可观测面是 `Pity.did_fire` |
| `_active` | `Pity._lifecycle`（`is_active` / `_ns_active`） |

覆盖目标：
  1. 定轨命中 selected_card 后重置所有状态
  2. 歪非目标卡时 fate_points 递增 + guaranteed 翻转
  3. switch_resets_progress 的切换行为差异（策略层读 `PityDef`，本族不消费）
  4. cancel_epitomized_path 后 selected_card=None 且不累积
  5. fate_threshold=0 始终保证
  6. selected_card=None（不定轨）时不累积
"""

import pytest
from gacha_simulator.core.config_store import PityDef
from gacha_simulator.core.pity import (
    PityState, DrawInfo, PityContext, create_behavior,
)
# P64 S9-2：`PityContext.sim` 非 Optional（3.10.2）------------------------------
# 直构 ctx 与 `PityEngine` 三个调度入口（before_draw / after_draw /
# get_probabilities）的 `sim` 都是**必填**（缺参在构造 ctx 时即 TypeError）。本文件
# 只验与「玩家持有」无关的机制，故用**空 state 的视图**作最小替身。
from gacha_simulator.core.state import GachaState as _GachaState, SimView as _SimView

_SIM = _SimView(_GachaState())



# ══════════════════════════════════════════════════════════════════
# Fixtures
# ══════════════════════════════════════════════════════════════════

@pytest.fixture
def state():
    return PityState()


def _make_draw(reward_id, rarity='ssr', is_featured=False, selected=None,
              scope_cards=None, base=None):
    """构造 DrawInfo 快捷方法。

    **S8 起基础分布是卡级**（§3.9.1）：`base_probabilities` 与 `current` 的键即卡 id
    （旧稿写槽位名 `ssr_featured` / `ssr_standard`，卡级管道下 `transfer_linear` 取
    `dist[c]` 会直接 `KeyError`）。**S8-7 起不再构造槽位三字段**：它们只服务保留
    到发布前的旧保底类与等价性装置（ISSUE-901），本文件测的是卡级管道。
    `rarity_rank` 方向为「rank 小 = 稀有度更高」（对齐 `config_store._parse_rarities`；
    旧稿写成 `{'ssr': 3, ...}` 会让 `_lower_rarities` 恒返空集、软保底静默恒等）。
    """
    featured_cards = {'ssr': ('f1', 'f2')}
    all_cards = ('f1', 'f2', 's1', 's2')
    if scope_cards is None:
        scope_cards = {'ssr': all_cards}
    if base is None:
        base = {'f1': 0.25, 'f2': 0.25, 's1': 0.25, 's2': 0.25}
    return DrawInfo(
        pool_id='test_pool', pool_instance_id='test_pool_0',
        reward_id=reward_id, reward_rarity=rarity, is_featured=is_featured,
        scope_cards=scope_cards,
        featured_cards=featured_cards,
        base_probabilities=base,
        rarity_rank={'ssr': 0, 'sr': 1, 'r': 2},
    )


def _make_ctx_with(scope_cards, base):
    draw = _make_draw('', rarity='', scope_cards=scope_cards, base=base)
    return PityContext(draw=draw, current=dict(base), state=None, sim=_SIM)


def _make_ctx(state, reward_id, rarity='ssr', is_featured=False):
    """构造 PityContext 快捷方法。"""
    draw = _make_draw(reward_id, rarity, is_featured)
    return PityContext(
        draw=draw,
        current={'f1': 0.25, 'f2': 0.25, 's1': 0.25, 's2': 0.25},
        state=state,
    sim=_SIM,)


def _make(state, btype, name, **pdef_kwargs):
    """经 `create_behavior` 构造骨架并补一次重绑（骨架不在构造期绑定零件）。"""
    pity = create_behavior(
        PityDef(name=name, btype=btype, scope='ssr', **pdef_kwargs), state)
    pity._rebind_state(state)
    return pity


# ══════════════════════════════════════════════════════════════════
# targeted：定向保底（定轨）
# ══════════════════════════════════════════════════════════════════

class TestTargetedPity:
    """定轨：selected_card 锁定目标 + fate_points 累积。"""

    def test_hit_selected_card_resets_all(self, state):
        """命中 selected_card → fate_points 清零 + losses 重置（2026-10-27 起无 guaranteed）。"""
        pity = _make(state, 'targeted', 'test_tgt', fate_threshold=1)
        state.set('test_tgt', 'selected_card', 'f1')

        # 先歪一次
        pity.after_draw(_make_ctx(state, 's1', is_featured=False))
        assert state.get('test_tgt', 'fate_points', 0) == 1
        assert state.get('test_tgt', 'guaranteed', False) is False, 'targeted 不再有 guaranteed'

        # 命中目标
        pity.after_draw(_make_ctx(state, 'f1', is_featured=True))
        assert state.get('test_tgt', 'fate_points', 0) == 0
        assert state.get('test_tgt', 'guaranteed', False) is False
        assert state.get('test_tgt', 'losses', 0) == 0

    def test_miss_accumulates_fate_points(self, state):
        """歪非目标 SSR → fate_points++ + lost_rotating 置位 + losses++（不再翻 guaranteed）。"""
        pity = _make(state, 'targeted', 'test_tgt', fate_threshold=1)
        state.set('test_tgt', 'selected_card', 'f1')

        pity.after_draw(_make_ctx(state, 's1', is_featured=False))
        assert state.get('test_tgt', 'fate_points', 0) == 1
        assert state.get('test_tgt', 'guaranteed', False) is False, 'targeted 不再有 guaranteed'
        assert state.get('test_tgt', 'lost_rotating', False) is True
        assert state.get('test_tgt', 'losses', 0) == 1

    def test_no_selected_card_does_not_accumulate(self, state):
        """selected_card=None → 不累积、不翻转状态。"""
        pity = _make(state, 'targeted', 'test_tgt', fate_threshold=1)
        # selected_card 默认为 None（不定轨状态）
        assert state.get('test_tgt', 'selected_card') is None

        pity.after_draw(_make_ctx(state, 's1', is_featured=False))
        assert state.get('test_tgt', 'fate_points', 0) == 0
        assert state.get('test_tgt', 'guaranteed', False) is False

    def test_fate_threshold_zero_always_guaranteed(self, state):
        """fate_threshold=0 → 定轨后始终处于保证状态，**全部概率归入定轨卡**。

        **S8 起断言面是单卡**（§六 的「S8 单卡定向」条）：卡级管道下
        `SelectedModifier` 的 A = `(selected,)`，故定轨卡拿到整个 scope 的量，
        **另一张 featured 卡（f2）也归零**：这是 S8 相对旧实现（同槽位平摊 50/50）
        的语义提升，原断言只看槽位、看不见这一层。
        """
        pity = _make(state, 'targeted', 'test_tgt', fate_threshold=0)
        state.set('test_tgt', 'selected_card', 'f1')

        ctx = _make_ctx(state, '', rarity='')  # before_draw 不计 reward_id
        result = pity.before_draw(ctx)
        assert result['f1'] == pytest.approx(1.0), '定轨卡收下整个 scope'
        assert result['f2'] == pytest.approx(0.0), '同 scope 的另一张 featured 不在 A 内'
        assert result['s1'] == pytest.approx(0.0)
        assert result['s2'] == pytest.approx(0.0)

    def test_small_pity_uses_base_distribution(self, state):
        """小保底：不修改概率（原样返回基础分布）。"""
        pity = _make(state, 'targeted', 'test_tgt', fate_threshold=1)
        state.set('test_tgt', 'selected_card', 'f1')

        ctx = _make_ctx(state, '', rarity='')
        result = pity.before_draw(ctx)
        assert result == {'f1': 0.25, 'f2': 0.25, 's1': 0.25, 's2': 0.25}

    def test_fate_full_targets_selected_card_slot(self, state):
        """命定值达阈值：全部概率收窄到 `selected_card`（单卡定向）。"""
        pity = _make(state, 'targeted', 'test_tgt', fate_threshold=1)
        state.set('test_tgt', 'selected_card', 'f1')
        state.set('test_tgt', 'fate_points', 1)   # 2026-10-27：不再用 guaranteed 触发

        ctx = _make_ctx(state, '', rarity='')
        result = pity.before_draw(ctx)
        assert result['f1'] == pytest.approx(1.0)
        assert result['f2'] == pytest.approx(0.0)
        assert result['s1'] == pytest.approx(0.0)
        assert result['s2'] == pytest.approx(0.0)

    def test_hit_judge_follows_selected_card(self, state):
        """命中判据 = `reward_id == selected_card`。

        旧类的 `_is_hit()` 在新架构下**没有同名对应物**：判据已内联进
        `FateTracker` 的 `judge='selected'`（`_judge_hit`），对外可观测面是
        `Pity.did_fire`（= 出 scope ∧ 命中定轨）。三条 draw 都出 scope，故
        `did_fire` 与本判据同答。
        """
        pity = _make(state, 'targeted', 'test_tgt', fate_threshold=1)
        state.set('test_tgt', 'selected_card', 'f1')

        # 命中目标
        assert pity.did_fire(_make_ctx(state, 'f1', is_featured=True)) is True
        # 命中其他 featured
        assert pity.did_fire(_make_ctx(state, 'f2', is_featured=True)) is False
        # 歪了
        assert pity.did_fire(_make_ctx(state, 's1', is_featured=False)) is False

    def test_did_fire_true_on_selected_hit(self, state):
        """did_fire() 只在命中定轨卡时为真。"""
        pity = _make(state, 'targeted', 'test_tgt', fate_threshold=1)
        state.set('test_tgt', 'selected_card', 'f1')
        assert pity.did_fire(_make_ctx(state, 'f1', is_featured=True)) is True
        assert pity.did_fire(_make_ctx(state, 's1', is_featured=False)) is False

    def test_non_ssr_does_not_trigger(self, state):
        """非 scope 稀有度不触发状态转移。"""
        pity = _make(state, 'targeted', 'test_tgt', fate_threshold=1)
        state.set('test_tgt', 'selected_card', 'f1')
        ctx = _make_ctx(state, 'r1', rarity='r', is_featured=False)
        pity.after_draw(ctx)
        assert state.get('test_tgt', 'fate_points', 0) == 0

    def test_miss_featured_but_not_selected_accumulates(self, state):
        """歪了 featured 但不是 selected_card → 仍然累积命定值。"""
        pity = _make(state, 'targeted', 'test_tgt', fate_threshold=1)
        state.set('test_tgt', 'selected_card', 'f1')

        # 出了 f2（featured 但不是 selected_card）
        pity.after_draw(_make_ctx(state, 'f2', is_featured=True))
        # 仍然歪：命中判据检查 reward_id == selected_card
        assert state.get('test_tgt', 'fate_points', 0) == 1


# ══════════════════════════════════════════════════════════════════
# targeted_soft：定轨 + 软保底
# ══════════════════════════════════════════════════════════════════

class TestTargetedSoftPity:
    """`_soft` 变体提供 soft counter + deltas 引擎委托。"""

    def test_counter_increments_on_before_draw(self, state):
        """before_draw 递增 counter。"""
        pity = _make(state, 'targeted_soft', 'test_ts',
                     fate_threshold=1, soft_start=63, soft_end=80)
        state.set('test_ts', 'selected_card', 'f1')
        ctx = _make_ctx(state, '', rarity='')
        pity.before_draw(ctx)
        assert state.get('test_ts', 'counter', 0) == 1

    def test_ssr_resets_counter(self, state):
        """SSR 出货 → counter 重置。"""
        pity = _make(state, 'targeted_soft', 'test_ts',
                     fate_threshold=1, soft_start=63, soft_end=80)
        state.set('test_ts', 'selected_card', 'f1')

        # 递增几次 counter
        ctx = _make_ctx(state, '', rarity='')
        for _ in range(10):
            pity.before_draw(ctx)
        assert state.get('test_ts', 'counter', 0) == 10

        # SSR 出货
        pity.after_draw(_make_ctx(state, 'f1', is_featured=True))
        assert state.get('test_ts', 'counter', 0) == 0

    def test_readonly_no_counter_increment(self, state):
        """readonly=True 不递增 counter。"""
        pity = _make(state, 'targeted_soft', 'test_ts',
                     fate_threshold=1, soft_start=63, soft_end=80)
        state.set('test_ts', 'selected_card', 'f1')
        ctx = _make_ctx(state, '', rarity='')
        pity.before_draw(ctx, readonly=True)
        assert state.get('test_ts', 'counter', 0) == 0

    def test_soft_start_increases_ssr_probability(self, state):
        """2026-11-02（复核 5.29-4 #14）：补概率断言，验证 SoftModifier 的增量真的生效。

        判别力：若 `SoftModifier._cumulative_boost` 的分段表算错（或增量恒 0），
        counter 跨过 `soft_start` 前后 f1 的概率不会变化，本断言失败。
        """
        pity = _make(state, 'targeted_soft', 'ts2',
                     fate_threshold=1, soft_start=2, soft_end=4)
        state.set('ts2', 'selected_card', 'f1')
        # Q 组（更低稀有度）必须非空，否则 `t = min(boost, p(Q)) = 0` 恒等
        scope = {'ssr': ('f1', 'f2'), 'sr': ('s1', 's2'), 'r': ('r1',)}
        base = {'f1': 0.02, 'f2': 0.02, 's1': 0.08, 's2': 0.08, 'r1': 0.80}
        ctx_draw = lambda: _make_ctx_with(scope, base)

        # counter=0：未到 soft_start
        p_low = pity.before_draw(ctx_draw(), readonly=True)['f1']
        # counter=2：跨过 soft_start（readonly 不推进 counter，直接改状态）
        state.set('ts2', 'counter', 2)
        p_mid = pity.before_draw(ctx_draw(), readonly=True)['f1']
        # counter=4：到达 soft_end（必出概率上限）
        state.set('ts2', 'counter', 4)
        p_high = pity.before_draw(ctx_draw(), readonly=True)['f1']

        assert p_mid > p_low, f'soft_start 后概率应上升：{p_low} -> {p_mid}'
        assert p_high >= p_mid, f'soft_end 后概率不应下降：{p_mid} -> {p_high}'


    def test_no_selected_card_does_not_accumulate_or_boost(self, state):
        """2026-11-02（03-审计第 16 条）：selected_card=None 时 targeted_soft 的失败路径。

        未定轨状态下：命定值不累积、软保底也不应因定轨缺失而异常。
        """
        pity = _make(state, 'targeted_soft', 'ts_none',
                     fate_threshold=1, soft_start=2, soft_end=4)
        assert state.get('ts_none', 'selected_card') is None
        pity.after_draw(_make_ctx(state, 'f1', is_featured=True))
        assert state.get('ts_none', 'fate_points', 0) == 0
        assert state.get('ts_none', 'losses', 0) == 0

    def test_non_scope_miss_does_not_accumulate(self, state):
        """2026-11-02（03-审计第 16 条）：非 scope 稀有度的失败路径。

        出 SR（非 scope）不应累积命定值，也不应翻转定轨状态。
        """
        pity = _make(state, 'targeted_soft', 'ts_sr',
                     fate_threshold=1, soft_start=2, soft_end=4)
        state.set('ts_sr', 'selected_card', 'f1')
        pity.after_draw(_make_ctx(state, 'sr1', rarity='sr', is_featured=False))
        assert state.get('ts_sr', 'fate_points', 0) == 0
        assert state.get('ts_sr', 'lost_rotating', False) is False

    def test_fate_points_work_with_soft(self, state):
        """软保底不破坏定轨的命定值累积。"""
        pity = _make(state, 'targeted_soft', 'test_ts',
                     fate_threshold=1, soft_start=63, soft_end=80)
        state.set('test_ts', 'selected_card', 'f1')

        # 歪一次
        pity.after_draw(_make_ctx(state, 's1', is_featured=False))
        assert state.get('test_ts', 'fate_points', 0) == 1
        assert state.get('test_ts', 'guaranteed', False) is False, 'targeted_soft 不再有 guaranteed'


def test_tau2_requires_two_misses():
    """2026-10-27：tau=2 时一歪不触发、两歪才触发（原实现被 guaranteed 短路）。"""
    from gacha_simulator.core.config_store import PityDef
    from gacha_simulator.core.pity import create_behavior
    from gacha_simulator.core.pity_primitives import PityState

    st = PityState()
    pity = create_behavior(PityDef(name='t2', btype='targeted', scope='ssr',
                                   fate_threshold=2), st)
    pity._rebind_state(st)          # 骨架不在构造期绑定零件 Counter/Flag
    st.set('t2', 'selected_card', 'f1')

    # 第一歪：命定值 1 < 2，分布不变
    ctx0 = _make_ctx(st, '', rarity='')
    before = pity.before_draw(ctx0)
    assert before['f1'] == pytest.approx(0.25), 'tau=2 时一歪不触发'
    pity.after_draw(_make_ctx(st, 's1', is_featured=False))
    assert st.get('t2', 'fate_points', 0) == 1

    # 关键判别点：第一次歪之后、第二次歪之前，**仍不触发**（旧 guaranteed 短路会在此触发）
    mid = pity.before_draw(_make_ctx(st, '', rarity=''))
    assert mid['f1'] == pytest.approx(0.25), 'tau=2 时一歪不触发（guaranteed 旧语义会在此提前触发）'

    # 第二歪：命定值 2 >= 2，下一抽必出定轨卡
    pity.after_draw(_make_ctx(st, 's1', is_featured=False))
    assert st.get('t2', 'fate_points', 0) == 2
    out = pity.before_draw(_make_ctx(st, '', rarity=''))
    assert out['f1'] == pytest.approx(1.0), '命定值满后必出定轨卡'
