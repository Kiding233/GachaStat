"""P64 S4-1 / S4-2 / S4-3：registry schema 改造（preset 判据 + `create_behavior` 的 preset 分支，§3.2）。

覆盖：
- `_validate_registry()` 的**收口判据**（GATE-3 定稿）：**条目一律判 `preset` 可调用**
  （导入期**不调用 preset、不校验返回键集**，ISSUE-405）；
- 非法条目**必抛**（非 callable 的 `preset`、缺 `preset` 键），**不得只测「不抛」**；
- `create_behavior` 的 preset 分支：按名取键构造 `Pity`、两道**互补**校验各抛
  `ConfigError`（查多未知键 / 查漏 `lifecycle`）、无 preset 且 `class` 为 `None` 时报未实现；
- `Pity.__init__` 签名不含旧类分支的两个注入点（`target_featured` / `reset`）。

**P64 S4-2 追加（`TestCounterPresetsS42`）**：counter 驱动四类
（`soft_interval` / `soft_additive` / `soft_step` / `hard`）的 preset 工厂本体，
条目原子形态、五键全集、`flags` / `counters` 的**消费者断言**、`priority` 走构造形参、
`_target_of` 的 `target=` 选择子、裁决 7B 的消费面（2026-10-26 由硬拒改为 hard + soft_* 支持）、以及「工厂不是模块级常量实例」。

**P64 S4-3 追加（`TestEventPresetsS43` / `TestRotatingCrTrackerOrder`）**：事件驱动六类
（`rotating` / `rotating_soft` / `rotating_cr` / `rotating_cr_soft` / `targeted` /
`targeted_soft`）的 preset 工厂本体，条目原子形态、五键全集、`flags` / `counters`
消费者断言、「工厂不是模块级常量实例」、三个 `_soft` 类型的 `NamespaceTracker` 载体与
`X_soft._active` 落点、事件驱动族一律不写 `target=`、以及 `rotating_cr` 的
**`[StreakTracker, FlagTracker]` 顺序契约**（语义级用例，顺序对调即 `cr_counter`
恒为 0）。**GATE-3 收口断言**（全条目一律 `class: None` + 可调用 `preset`）亦在本段。

**S4-3 收口已完成的删除面**：`TestValidateRegistryTransition`（过渡判据的三条用例：
现有条目经旧判据通过 / 未迁移条目 `class` 置 `None` 必抛 / 未迁移条目 `class`
非子类必抛）已随 `_validate_registry()` 的「无 `preset` 键」分支一并删除。收口后
「无 `preset` 键的条目必抛」这一格由 `TestValidateRegistryPresetForm` 与
`TestEventPresetsS43` 承接（消息与收口判据同源）。
`TestValidateRegistryPresetForm` 与 `TestCreateBehaviorPresetBranch` 不受收口影响：
后者里的 `test_no_preset_and_class_none_raises_value_error` 仍守「无 `preset` 且无 `class` 必抛」；
`test_legacy_branch_still_works` 已随 GATE-5 末条删除旧类兼容分支一并移除（2026-10-26）。
"""
import hashlib
import inspect
import json
import struct
from pathlib import Path

import pytest

def _soft_inc(btype):
    """soft_additive 需要正的 increment（2026-11-03 直构硬拒）。"""
    return {'soft_increment': 0.01} if btype == 'soft_additive' else {}



from gacha_simulator.core.config_store import ConfigError, PityDef
from gacha_simulator.core.pity import (
    BEHAVIOR_REGISTRY, Pity, PityEngine, _preset_hard,
    _preset_soft_step, _preset_targeted, _preset_targeted_soft, _target_of,
    _validate_registry, create_behavior,
)
from gacha_simulator.core.pity_modifier import (
    HardModifier, NonFeaturedModifier, SelectedModifier, SoftModifier,
)
from gacha_simulator.core.pity_primitives import (
    DrawInfo, PityContext, PityState,
)
from gacha_simulator.core.pity_tracker import (
    AlwaysActive, CounterTracker, FateTracker, FlagTracker, NamespaceTracker,
    StreakTracker,
)
# P64 S9-2：`PityContext.sim` 非 Optional（3.10.2）------------------------------
# 直构 ctx 与 `PityEngine` 三个调度入口（before_draw / after_draw /
# get_probabilities）的 `sim` 都是**必填**（缺参在构造 ctx 时即 TypeError）。本文件
# 只验与「玩家持有」无关的机制，故用**空 state 的视图**作最小替身。
from gacha_simulator.core.state import GachaState as _GachaState, SimView as _SimView

_SIM = _SimView(_GachaState())



# ══════════════════════════════════════════════════════════════════
# S7e：等价性装置 golden（旧类下线后仍可断言的对照结果）
# ══════════════════════════════════════════════════════════════════
# 本文件的**唯一**等价性对照点是 `test_order_contract_pinned_semantically`
# （新骨架装配的 `Pity` 与旧 `RotatingCRBehavior` 的 `cr_counter` 轨迹逐位相同），
# 其对照结果固化在 `tests/fixtures/p64_s7e_golden.json`（字段含义见该文件
# `_format` 段）。断言一律用**严格 `==`**、不用 `approx`：golden 存的是 JSON
# 原生数，CPython 的 json 写侧用 `float.__repr__`、读侧用正确舍入的 `float()`。
#
# 本文件其余旧类引用（`_LegacyKwargsProbe` 子类、legacy 分支注入条目）曾是旧类兼容
# 分支的守卫，已随 GATE-5 末条（2026-10-26）连同该分支一并删除，不属等价性装置。
_GOLDEN_PATH = Path(__file__).resolve().parents[1] / 'fixtures' / 'p64_s7e_golden.json'
_GOLDEN = json.loads(_GOLDEN_PATH.read_text(encoding='utf-8'))['cases']


def _bits(node):
    """golden 数值载荷的规范位串（float 取 IEEE-754 双精度位模式）。"""
    if isinstance(node, dict):
        return '{' + ','.join(f'{k}={_bits(node[k])}' for k in sorted(node)) + '}'
    if isinstance(node, list):
        return '[' + ','.join(_bits(v) for v in node) + ']'
    if isinstance(node, float):
        return struct.pack('<d', node).hex()
    return repr(node)


def _golden(case_id):
    """取一条 golden 用例；先校验数值载荷与位摘要一致（防手改小数未同步）。"""
    case = _GOLDEN[case_id]
    got = hashlib.sha256(_bits(case['expected']).encode('utf-8')).hexdigest()
    assert got == case['bits_sha256'], (
        f'{case_id}：golden 数值载荷与位摘要不符（小数被改写或精度丢失）')
    return case


def test_golden_cr_counter_trajectory_is_not_a_constant():
    """反空转自检：golden 的轨迹覆盖 1..4 四档，不是「全 0」这类退化常量。

    顺序契约失效（`FlagTracker` 排到 `StreakTracker` 前面）时该轨迹退化为全 0，
    故「四档齐全」正是本 golden 的判别力所在。
    """
    exp = _golden('registry.order_contract.cr_counter_trajectory')['expected']
    assert len(exp) == 8
    assert sorted(set(exp)) == [1, 2, 3, 4], '轨迹未覆盖 1..4 四档（疑似退化为常量）'
    assert exp == [1, 1, 2, 2, 3, 3, 4, 4]


# ══════════════════════════════════════════════════════════════════
# 临时 registry 条目注入装置
# ══════════════════════════════════════════════════════════════════

_FAKE_VALID = '_s4_1_fake_valid_preset'
_FAKE_FLAGS = '_s4_1_fake_flags_counters'
_FAKE_UNKNOWN_KEY = '_s4_1_fake_unknown_key'
_FAKE_NO_LIFECYCLE = '_s4_1_fake_no_lifecycle'
_FAKE_BAD_PRESET = '_s4_1_fake_bad_preset'
_FAKE_LEGACY_NONE = '_s4_1_fake_legacy_none'


@pytest.fixture
def registry_entries():
    """向 `BEHAVIOR_REGISTRY` 注入临时条目，用后精确还原（只弹自己加的那些）。

    模块导入期的 `_validate_registry()` 已跑完，故注入条目不参与导入期校验：
    用例须**显式调用** `_validate_registry()` 才能验到判据本体。
    """
    added = []

    def _add(key, entry):
        assert key not in BEHAVIOR_REGISTRY, f'临时键 {key} 与真实条目重名'
        BEHAVIOR_REGISTRY[key] = entry
        added.append(key)

    yield _add
    for key in added:
        BEHAVIOR_REGISTRY.pop(key, None)


def _entry(**over):
    base = {'display_name': 'S4-1 临时条目', 'default_scope': 'ssr', 'params': {}}
    base.update(over)
    return base


def _preset_valid(pdef):
    return {
        'trackers': [CounterTracker(scope=pdef.scope or 'ssr')],
        'modifiers': [],
        'lifecycle': AlwaysActive(),
    }


def _preset_with_flags(pdef):
    return {
        'trackers': [],
        'modifiers': [],
        'lifecycle': AlwaysActive(),
        'flags': {'guaranteed': True},
        'counters': {'counter': 7},
    }


def _preset_unknown_key(pdef):
    built = _preset_valid(pdef)
    built['bogus'] = 1
    return built


def _preset_no_lifecycle(pdef):
    return {'trackers': [], 'modifiers': []}


# ══════════════════════════════════════════════════════════════════
# `_validate_registry()` 收口判据（GATE-3：条目一律判 `preset` 可调用）
#
# 过渡判据（「无 `preset` 键」形态沿用旧 `PityBehavior` 子类判据）的三条用例已随
# §七 S4-3 的收口删除（见模块 docstring 的「删除面」段）。
# ══════════════════════════════════════════════════════════════════

class TestValidateRegistryPresetForm:
    """收口判据：「含 `preset` 键」形态判其可调用（收口后为唯一形态）。"""

    def test_callable_preset_passes(self, registry_entries):
        """preset 形态条目通过判据。"""
        registry_entries(_FAKE_VALID, _entry(preset=_preset_valid))
        _validate_registry()

    def test_non_callable_preset_raises(self, registry_entries):
        """`preset` 非 callable 则判据必抛（导入期唯一的 preset 侧判据）。"""
        registry_entries(_FAKE_BAD_PRESET, _entry(preset='not-callable'))
        with pytest.raises(TypeError, match='必须为可调用的 preset 工厂函数'):
            _validate_registry()

    def test_missing_preset_key_raises(self, registry_entries):
        """**缺 `preset` 键**的条目必抛（S4-3 收口后 `.get()` 与显式 `None` 同判据）。

        本条承接被删的过渡判据用例的「必抛」覆盖：收口前该形态走旧 `PityBehavior`
        子类判据（`class` 为子类即通过），收口后 `class` 已不再是判据输入，
        缺 `preset` 键与 `preset: None` 报同一条消息。
        """
        registry_entries(_FAKE_LEGACY_NONE, _entry(**{'class': Pity}))
        with pytest.raises(TypeError, match='必须为可调用的 preset 工厂函数'):
            _validate_registry()

    def test_validate_registry_does_not_call_preset(self, registry_entries):
        """导入期判据**只判可调用、不调用 preset**（ISSUE-405）。

        preset 体内抛错时判据仍须通过；否则任一 preset 的运行期错误会把
        「`PityEngine` 构造期可见」升级为**整包导入失败**。
        """
        def _boom(pdef):
            raise RuntimeError('preset 体内运行期错误：判据不得触发它')

        registry_entries(_FAKE_VALID, _entry(preset=_boom))
        _validate_registry()  # 不抛即证明 preset 未被调用


# ══════════════════════════════════════════════════════════════════
# `create_behavior` 的 preset 分支
# ══════════════════════════════════════════════════════════════════

class TestCreateBehaviorPresetBranch:

    def test_valid_preset_returns_pity(self, registry_entries):
        """preset 分支按名取键构造统一骨架 `Pity`（非旧类、非 dict）。"""
        registry_entries(_FAKE_VALID, _entry(preset=_preset_valid))
        state = PityState()
        bh = create_behavior(PityDef(name='s41', btype=_FAKE_VALID), state)
        assert isinstance(bh, Pity)
        assert bh._name == 's41'
        assert bh._btype == _FAKE_VALID
        assert bh._scope == 'ssr'
        assert len(bh._trackers) == 1

    def test_flags_and_counters_are_consumed(self, registry_entries):
        """可选两键 `flags` / `counters` 被 `Pity.__init__` 消费（仅 truthy 才写 state）。"""
        registry_entries(_FAKE_FLAGS, _entry(preset=_preset_with_flags))
        state = PityState()
        create_behavior(PityDef(name='s41f', btype=_FAKE_FLAGS), state)
        assert state.get('s41f', 'guaranteed') is True
        assert state.get('s41f', 'counter') == 7

    def test_unknown_key_raises_config_error(self, registry_entries):
        """查多：preset 返回未声明键则抛 `ConfigError`（不得静默成死代码）。

        断言消息含「未声明键」，与查漏那条消息**必须可区分**，故两道校验
        合并成一道时本用例与下一条至少一条必红。
        """
        registry_entries(_FAKE_UNKNOWN_KEY, _entry(preset=_preset_unknown_key))
        with pytest.raises(ConfigError, match='未声明键'):
            create_behavior(PityDef(name='s41u', btype=_FAKE_UNKNOWN_KEY), PityState())

    def test_missing_lifecycle_raises_config_error(self, registry_entries):
        """查漏：preset 返回 dict 缺必需键 `lifecycle` 则抛 `ConfigError`（ISSUE-301）。

        不得静默取骨架默认值（`AlwaysActive()`）：那会让 `retire_on_scope_draw`
        / `depends_on` 两类配置静默失效。
        """
        registry_entries(_FAKE_NO_LIFECYCLE, _entry(preset=_preset_no_lifecycle))
        with pytest.raises(ConfigError, match="缺少必需键 'lifecycle'"):
            create_behavior(PityDef(name='s41m', btype=_FAKE_NO_LIFECYCLE), PityState())

    def test_no_preset_and_class_none_raises_value_error(self, registry_entries):
        """既无 `preset` 又无 `class` 则报未实现（旧分支的既有语义不变）。"""
        registry_entries(_FAKE_LEGACY_NONE, _entry(**{'class': None}))
        with pytest.raises(ValueError, match='尚未实现'):
            create_behavior(PityDef(name='s41n', btype=_FAKE_LEGACY_NONE), PityState())

    def test_preset_branch_passes_priority_and_pools(self, registry_entries):
        """preset 分支透传 `priority` / `pools`（S4-1 审查 low：原无断言覆盖）。

        `PityDef.pools` 已存在；`priority` 字段属 S4b，此处以 `setattr` 注入验透传
        本身，`getattr(pdef, 'priority', 0)` 的回退面由下行缺省情形覆盖。
        """
        registry_entries(_FAKE_VALID, _entry(preset=_preset_valid))

        pd = PityDef(name='s41p', btype=_FAKE_VALID)
        pd.pools = ('pool_a', 'pool_b')
        bh = create_behavior(pd, PityState())
        assert bh._pools == ('pool_a', 'pool_b')

        default = create_behavior(PityDef(name='s41q', btype=_FAKE_VALID), PityState())
        assert default._pools == ('*',)
        assert default._priority == 0


# ══════════════════════════════════════════════════════════════════
# 骨架形参面：旧类分支的两个注入点不得接回 preset 分支
# ══════════════════════════════════════════════════════════════════

def test_pity_init_signature_excludes_legacy_injection_params():
    """`Pity.__init__` 不含 `target_featured` / `reset`（AUDIT-BREAK-2）。

    旧类分支的 `params` dict 里这两键在骨架无对应形参，若被接回 preset 分支即
    `TypeError: unexpected keyword argument`：本断言是防回归的静态闸门。
    """
    params = set(inspect.signature(Pity.__init__).parameters)
    assert 'target_featured' not in params
    assert 'reset' not in params


# ══════════════════════════════════════════════════════════════════
# P64 S4-2：counter 驱动 preset（4 类）
# ══════════════════════════════════════════════════════════════════

_C42_TYPES = ('soft_interval', 'soft_additive', 'soft_step', 'hard')
_KEY_UNIVERSE = {'trackers', 'modifiers', 'lifecycle', 'flags', 'counters'}
_REQUIRED_KEYS = {'trackers', 'modifiers', 'lifecycle'}


class TestCounterPresetsS42:
    """四类 preset 工厂本体（§3.2 / §七 S4-2 的验收面）。"""

    def test_registry_entries_atomic_preset_form(self):
        """① 四条 registry 条目已原子地 `class: None` + 可调用 `preset`。

        「原子」的含义：`class` 置空与 `preset` 赋值必须在同一条目上同时成立，
        条目既无 `preset` 又无 `class` 时，导入期的 `_validate_registry()` 即
        `TypeError`。故 `python -c "import gacha_simulator.core.pity"` 通过本身就是
        本断言的另一半（导入期已跑过判据）。
        """
        for t in _C42_TYPES:
            entry = BEHAVIOR_REGISTRY[t]
            assert entry['class'] is None, f'{t}: class 未置 None'
            assert callable(entry['preset']), f'{t}: preset 不可调用'

    def test_preset_key_sets_within_five_key_universe(self):
        """② 四类 preset 均可构造，返回 dict ⊆ 五键全集且含三必需键。

        上界取五键全集而非子集判断的补集，子集式（`<= set(x)`）不拒绝多余键，
        「`flags` / `counters` 成了死键」在其下不可见（AUDIT-BREAK-3）。
        """
        for t in _C42_TYPES:
            built = BEHAVIOR_REGISTRY[t]['preset'](PityDef(name=t, btype=t, **_soft_inc(t)))
            assert isinstance(built, dict), t
            assert _REQUIRED_KEYS <= set(built) <= _KEY_UNIVERSE, (t, sorted(built))

    def test_preset_is_factory_not_module_level_instance(self):
        """③ 工厂不是模块级常量实例（ISSUE-005）：两次调用返回互不相同的零件。

        模块级赋值会让同一 preset 的所有保底共享同一批 Counter/Flag 遥控器，
        `_rebind_state` 把它们重绑到最后调度的保底，串扰既跨保底又跨模拟。
        """
        for factory, t in ((_preset_soft_step, 'soft_step'), (_preset_hard, 'hard')):
            pd = PityDef(name=t, btype=t, **_soft_inc(t))
            a, b = factory(pd), factory(pd)
            assert a['trackers'][0] is not b['trackers'][0], t
            assert a['modifiers'][0] is not b['modifiers'][0], t
            assert a['lifecycle'] is not b['lifecycle'], t

    def test_counter_preset_is_named_hard(self):
        """`_preset_hard` 的 Tracker 是 `CounterTracker`，`counters` 取 `pdef.counter_init`。"""
        built = _preset_hard(PityDef(name='h', btype='hard', counter_init=5))
        assert isinstance(built['trackers'][0], CounterTracker)
        assert built['counters'] == {'counter': 5}

    def test_consumer_counters_written_into_state(self):
        """消费者断言（AUDIT-BREAK-3 强制）：`counters` 被 `Pity.__init__` 真写进 state。

        判据取「声明了初值但没人读」这一失效模式的反面：`counter_init=5` 经
        preset → `create_behavior` 后必须是 `state.get(name, 'counter') == 5`。
        本批四类均不含 flag（无 `flags` 键），flag 侧的消费者由
        `TestCreateBehaviorPresetBranch::test_flags_and_counters_are_consumed` 覆盖。
        """
        state = PityState()
        bh = create_behavior(
            PityDef(name='h', btype='hard', counter_init=5, guaranteed_init=True), state)
        assert isinstance(bh, Pity)
        assert state.get('h', 'counter') == 5
        # 本批四类不声明 flag：`guaranteed_init=True` 不该写出 `guaranteed` 键
        assert state.get('h', 'guaranteed') is None, 'counter 驱动型不得声明 flag'

    def test_consumer_counters_truthy_rule(self):
        """`counters` 走 L4 truthy 规则：`counter_init=0` 不预建键（对齐 `_build_pity_state_init`）。"""
        state = PityState()
        create_behavior(PityDef(name='h', btype='hard', counter_init=0), state)
        assert state.get('h', 'counter') is None

    def test_priority_passed_as_constructor_param(self):
        """④ `priority` 经**构造形参**传入（§3.6 M3 / ISSUE-203），非构造后设属性。"""
        bh = create_behavior(PityDef(name='p', btype='hard', priority=7), PityState())
        assert bh._priority == 7
        assert create_behavior(PityDef(name='p0', btype='hard'), PityState())._priority == 0

    def test_hard_reset_never_no_typeerror(self):
        """⑤ `hard` + `reset='never'` 返回 `Pity` 且不抛 `TypeError`（AUDIT-BREAK-2）。

        `reset` 在旧类分支是注入的 `params` 键，骨架无该形参；preset 分支走
        `CounterTracker.reset_on`，故不得有注入路径。
        """
        bh = create_behavior(PityDef(name='x', btype='hard', reset='never'), PityState())
        assert isinstance(bh, Pity)
        assert bh._trackers[0]._reset_on == 'never'

    def test_real_entry_rejects_unknown_key_and_missing_lifecycle(self, monkeypatch):
        """⑥ 两道互补校验对**真实条目**同样生效（不只对注入的合成 preset）。

        改造真实 `hard` 条目的 preset 返回体：多一键 → 查多；缺 `lifecycle` → 查漏。
        两者消息可区分，合并成一道时至少一条必红。
        """
        real = BEHAVIOR_REGISTRY['hard']['preset']

        monkeypatch.setitem(BEHAVIOR_REGISTRY['hard'], 'preset',
                            lambda pdef: {**real(pdef), 'foo': 1})
        with pytest.raises(ConfigError, match='未声明键'):
            create_behavior(PityDef(name='h', btype='hard'), PityState())

        monkeypatch.setitem(
            BEHAVIOR_REGISTRY['hard'], 'preset',
            lambda pdef: {k: v for k, v in real(pdef).items() if k != 'lifecycle'})
        with pytest.raises(ConfigError, match="缺少必需键 'lifecycle'"):
            create_behavior(PityDef(name='h', btype='hard'), PityState())


class TestTargetFeaturedS42:
    """`_target_of(pdef)` + `hard`/`soft_*` 的 `target=` 键（ISSUE-403；2026-10-26 前 soft 侧被硬拒）。"""

    def test_target_of_selector(self):
        """`target_featured=True → 'featured'`，否则 `'scope'`；缺省同 False。"""
        assert _target_of(PityDef(name='h', btype='hard', target_featured=True)) == 'featured'
        assert _target_of(PityDef(name='h', btype='hard', target_featured=False)) == 'scope'
        assert _target_of(PityDef(name='h', btype='hard')) == 'scope'

    def test_preset_hard_writes_target_key(self):
        """`_preset_hard` 的 `HardModifier` 带 `target=_target_of(pdef)`。

        漏写不报错（`HardModifier` 的 `target` 默认 `'scope'`）：`target_featured=True`
        的配置会把目标集由 featured 卡集静默放宽为 scope 全集，故本断言是唯一捕获面。
        """
        mod = _preset_hard(PityDef(name='h', btype='hard', target_featured=True))['modifiers'][0]
        assert isinstance(mod, HardModifier)
        assert mod._target == 'featured'
        assert _preset_hard(PityDef(name='h', btype='hard'))['modifiers'][0]._target == 'scope'

    def test_preset_soft_writes_target_key(self):
        """`_preset_soft_step` 写 `target=_target_of(pdef)`（2026-10-26「7B 恢复支」）。

        `SoftModifier` 的构造形参含 `target`（默认 `'scope'`）；`target_featured=True`
        时目标集为 featured 卡集，空 featured 集回退 scope 全集。
        """
        for t in ('soft_interval', 'soft_additive', 'soft_step'):
            mod = _preset_soft_step(PityDef(name='s', btype=t))['modifiers'][0]
            assert isinstance(mod, SoftModifier)
            assert set(inspect.signature(SoftModifier.__init__).parameters) == {
                'self', 'scope', 'deltas', 'target'}
            assert mod._target == 'scope'
            tf = _preset_soft_step(
                PityDef(name='s', btype=t, target_featured=True))['modifiers'][0]
            assert tf._target == 'featured'

    @pytest.mark.parametrize('btype', ['soft_interval', 'soft_additive', 'soft_step'])
    def test_ruling_7b_soft_target_featured_supported(self, btype):
        """2026-10-26「7B 恢复支」：`soft_*` + `target_featured=true` 正常构造。

        硬拒（2026-10-05 裁决）已删除；构造出的 `SoftModifier.target` 为 `'featured'`，
        即软保底的概率提升只作用在 UP 卡上。
        """
        bh = create_behavior(
            PityDef(name='s', btype=btype, target_featured=True, **_soft_inc(btype)), PityState())
        assert isinstance(bh, Pity)
        assert bh._modifiers[0]._target == 'featured'

    def test_ruling_7b_hard_still_accepts_target_featured(self):
        """`hard` 族同样消费 `target_featured`（手册 10 处该键大多落在 `type = "hard"`）。"""
        bh = create_behavior(PityDef(name='h', btype='hard', target_featured=True), PityState())
        assert isinstance(bh, Pity)
        assert bh._modifiers[0]._target == 'featured'

    def test_norm_scope_normalizes_preset_scope(self):
        """`_norm_scope` 是 scope 的唯一归一化点（ISSUE-503）：preset 与骨架同源。

        不归一化会让 `Pity._scope`（小写）与零件 `_scope`（原值）分叉，
        `scope_cards.get('SSR', ())` 取空 → 该保底静默恒等、不报错。
        """
        from gacha_simulator.core.pity import _norm_scope

        assert _norm_scope(PityDef(name='h', btype='hard', scope='SSR')) == 'ssr'
        assert _norm_scope(PityDef(name='h', btype='hard', scope='')) == 'ssr'
        bh = create_behavior(PityDef(name='h', btype='hard', scope='SSR'), PityState())
        assert bh._scope == 'ssr'
        assert bh._trackers[0]._scope == 'ssr'
        assert bh._modifiers[0]._scope == 'ssr'


# ══════════════════════════════════════════════════════════════════
# P64 S4-3：事件驱动 preset（6 类）+ GATE-3 收口
# ══════════════════════════════════════════════════════════════════

_C43_TYPES = ('rotating', 'rotating_soft', 'rotating_cr', 'rotating_cr_soft',
              'targeted', 'targeted_soft')
# P64 S6a：G1 反向轮换（新增机制，无旧类，故不进等价性装置的比对面）
_C44_TYPES = ('rotating_inverse',)
# P64 S9-3：G3 排除已获得的两条 preset 形态（`NotOwnedModifier` 的两个产出方）
_C94_TYPES = ('hard_exclude_owned_skip', 'hard_exclude_owned_any')
_ALL_TYPES = _C42_TYPES + _C43_TYPES + _C44_TYPES + _C94_TYPES   # 条目全集（新增 type 须并入本元组）
_SOFT_FAMILY = ('rotating_soft', 'rotating_cr_soft', 'targeted_soft')

# ── 夹具：ssr（含 featured）/ sr / r 三稀有度池（与 S1b 起的 tracker 单测同形）──
_FX_SCOPE_CARDS = {'ssr': ('up', 'std'), 'sr': ('sr1',), 'r': ('r1',)}
_FX_FEATURED_CARDS = {'ssr': ('up',)}
#: 基础分布是**卡级**（S8 起管道为卡级，D20 / §3.9.1）：键即卡 id，取值与池内声明
#: 概率同值。P64 GATE-5（2026-10-26）：槽位三字段随旧保底类族删除，`DrawInfo` 现只带
#: 卡集合。
_FX_BASE = {'up': 0.006, 'std': 0.004, 'sr1': 0.05, 'r1': 0.94}


def _fx_draw(rarity='ssr', featured=False):
    """卡级 draw 夹具（单一用途：喂新骨架）。

    P64 GATE-5（2026-10-26）：旧 `RotatingCRBehavior` 已删除，原双用途夹具不再需要
    槽位三字段。
    """
    return DrawInfo(
        pool_id='p', pool_instance_id='p_0', reward_id='std',
        reward_rarity=rarity, is_featured=featured,
        scope_cards=_FX_SCOPE_CARDS, featured_cards=_FX_FEATURED_CARDS,
        base_probabilities=_FX_BASE,
        rarity_rank={'ssr': 0, 'sr': 1, 'r': 2},
    )


def _fx_build(btype, **kw):
    """经 `create_behavior` 构造 preset 形态的 `Pity` 并完成首次 rebind。

    `_rebind_state` 是**必需**的一步：S4-2 删除了 `PityEngine._rebind_state` 的
    `state is self._state` 早退后，零件的 Counter / Flag 只在本方法里绑定；
    未经它直接驱动即在 `Tracker.advance` 处 `AttributeError`。
    """
    pdef = PityDef(name='fx', btype=btype, scope='ssr', **kw)
    state = PityState()
    bh = create_behavior(pdef, state)
    bh._rebind_state(state)
    return bh, state


class TestEventPresetsS43:
    """六类 preset 工厂本体（§3.2 / §3.10.3 / §七 S4-3 的验收面）。"""

    def test_gate3_all_entries_preset_form(self):
        """**GATE-3 收口**：`_ALL_TYPES` 列出的全条目一律 `class: None` + 可调用 `preset`（ISSUE-015 终局）。

        收口后 `_validate_registry()` 的「无 `preset` 键」过渡分支已删除，
        故本断言与导入期判据是同一条纪律的两面：条目既无 `preset` 又无 `class`
        时导入即失败。
        """
        assert set(BEHAVIOR_REGISTRY) >= set(_ALL_TYPES)
        for t in _ALL_TYPES:
            entry = BEHAVIOR_REGISTRY[t]
            assert entry['class'] is None, f'{t}: class 未置 None'
            assert callable(entry['preset']), f'{t}: preset 不可调用'
        _validate_registry()          # 显式重跑收口判据（不只靠导入期那一次）

    def test_all_presets_construct_in_engine(self):
        """`_ALL_TYPES` 列出的全部类型经 `PityEngine` 构造后 `len(engine.behaviors) == 1`（§六 ISSUE-204）。

        S4-5 之前 `PityEngine.__init__` 对 preset 构造失败只 `logger.warning` 后
        **跳过**（不抛），跳过会让 `_resolve_order` / `_validate_behaviors` 在截断后的
        列表上执行、形成「配置里写了保底、运行时该保底不存在且无可见报错」；S4-5 起
        构造失败直接抛 `ConfigError`，本断言与「不抛异常」自此互为两面（抛出侧见
        `tests/core/test_pity_validate_behaviors.py::TestEngineConstructFailure`）。
        逐类单独建 engine 是**唯一**能同时容纳全部类型的形态：规则 3 禁同 scope
        两个事件驱动型，故「一个 engine 装齐全部同 scope 保底」在任何合法配置下都不
        存在。（表述随 `_ALL_TYPES` 增长而泛化，不再写死数量：写死即下次扩表时陈旧。）
        """
        for t in _ALL_TYPES:
            engine = PityEngine(pool_specs={}, pity_defs=[
                PityDef(name=f'n_{t}', btype=t, scope='ssr', **_soft_inc(t))],
                state=PityState(), rarity_rank={'ssr': 0, 'sr': 1, 'r': 2})
            assert len(engine.behaviors) == 1, f'{t}: preset 构造失败被静默跳过'
            assert isinstance(engine.behaviors[f'n_{t}'], Pity)

    def test_mixed_engine_behavior_count_equals_defs(self):
        """合法混合配置（5 条、scope 不冲突）下 `len(engine.behaviors) == len(pity_defs)`。"""
        defs = [
            PityDef(name='m_hard', btype='hard', scope='ssr', threshold=90),
            PityDef(name='m_soft', btype='soft_step', scope='ssr',
                    deltas=((73, 0.0), (17, 5.88))),
            PityDef(name='m_rot', btype='rotating', scope='ssr'),
            PityDef(name='m_tgt', btype='targeted', scope='sr'),
            PityDef(name='m_rot_soft', btype='rotating_soft', scope='r',
                    deltas=((74, 0.0), (16, 6.0))),
        ]
        engine = PityEngine(pool_specs={}, pity_defs=defs, state=PityState(),
                            rarity_rank={'ssr': 0, 'sr': 1, 'r': 2})
        assert len(engine.behaviors) == len(defs)

    def test_preset_key_sets_within_five_key_universe(self):
        """六类 preset 返回 dict ⊆ 五键全集且含三必需键（AUDIT-BREAK-3 的上界口径）。"""
        for t in _C43_TYPES:
            built = BEHAVIOR_REGISTRY[t]['preset'](PityDef(name=t, btype=t, **_soft_inc(t)))
            assert isinstance(built, dict), t
            assert _REQUIRED_KEYS <= set(built) <= _KEY_UNIVERSE, (t, sorted(built))

    def test_preset_is_factory_not_module_level_instance(self):
        """工厂不是模块级常量实例（ISSUE-005）：两次调用返回互不相同的零件。

        模块级赋值会让同一 preset 的所有保底共享同一批 Counter/Flag 遥控器，
        `_rebind_state` 把它们重绑到最后调度的保底，串扰既跨保底又跨模拟。
        """
        pd = PityDef(name='x', btype='rotating_soft')
        factory = BEHAVIOR_REGISTRY['rotating_soft']['preset']
        a, b = factory(pd), factory(pd)
        for i in range(len(a['trackers'])):
            assert a['trackers'][i] is not b['trackers'][i]
        for i in range(len(a['modifiers'])):
            assert a['modifiers'][i] is not b['modifiers'][i]
        assert a['lifecycle'] is not b['lifecycle']
        # 六类逐一确认 trackers / modifiers 非空（空列表下的身份断言恒真、无信息量）
        for t in _C43_TYPES:
            built = BEHAVIOR_REGISTRY[t]['preset'](PityDef(name=t, btype=t, **_soft_inc(t)))
            assert built['trackers'] and built['modifiers'], t

    @pytest.mark.parametrize('btype', _C43_TYPES)
    def test_event_presets_write_no_target_key(self, btype):
        """六类一律不写 `target=`（ISSUE-403）：`target_featured=True` 不改变零件构成。

        旧实现忽略事件驱动族的 `target_featured`（`RotatingBehavior.__init__` 收进
        `**kwargs` 后丢弃，三个 `_soft` 变体内层也未传该值），故把 `_target_of(pdef)`
        照抄到本族即为语义漂移。消费 `target` 的是 `HardModifier` 与 `SoftModifier`
        （后者只由 `soft_*` 三式的 preset 传 `target=`；事件驱动族的 SoftModifier 恒为 `'scope'`）。
        两条共同钉住该契约（漏写不报错，`target` 默认 `'scope'`）。
        """
        built = BEHAVIOR_REGISTRY[btype]['preset'](
            PityDef(name='tf', btype=btype, target_featured=True))
        for mod in built['modifiers']:
            # 实质守卫一条（S4-3 审查 low 订正：原先还断言 `not hasattr(mod,
            # '_target')`，而本族三个 Modifier 类都不定义该属性，任何现状变异都不会
            # 让它变红，属无判别力的冗余）：本族的 Modifier 都不消费 `target`，出现
            # `HardModifier`、或 `SoftModifier` 带 `target='featured'`，都是语义漂移；
            # 「preset 在 `target_featured=True` 下能构造成功」本身即排除漏传（漏传会
            # `TypeError`，上面的构造即用例本体）。
            assert not isinstance(mod, HardModifier), btype
            assert not isinstance(mod, SoftModifier) or mod._target == 'scope', btype
        # 本族仍不消费 target_featured（旧实现忽略该字段），构造不得抛
        bh = create_behavior(
            PityDef(name='tf', btype=btype, target_featured=True), PityState())
        assert isinstance(bh, Pity)

    @pytest.mark.parametrize('btype', _SOFT_FAMILY)
    def test_soft_family_has_namespace_carrier(self, btype):
        """三个 `_soft` 类型的 preset 必须含 `NamespaceTracker(namespace=f'{name}_soft')`
        （ISSUE-407，强制）。

        缺它则 `X_soft` 命名空间不存在、`Lifecycle.initialize` 的推广写入无处落，
        `PityState.to_dict()` 的快照口径随之与旧实现不一致（ISSUE-023 的
        `X_soft: {_active: True}` 是 S1–S5 逐场一致的前提）。
        """
        built = BEHAVIOR_REGISTRY[btype]['preset'](PityDef(name='ns', btype=btype))
        carriers = [tr for tr in built['trackers'] if isinstance(tr, NamespaceTracker)]
        assert len(carriers) == 1, f'{btype}: 命名空间载体缺失或重复'
        assert carriers[0].namespace == 'ns_soft'
        assert carriers[0].state_keys() == (), '载体语义为空，不声明任何状态键'

    @pytest.mark.parametrize('btype', _SOFT_FAMILY)
    def test_soft_namespace_active_written_by_lifecycle(self, btype):
        """`X_soft: {_active: True}` 由 `Lifecycle.initialize` 的推广作用域写入（ISSUE-407）。"""
        bh, state = _fx_build(btype)
        assert state.get('fx', '_active') is True
        assert state.get('fx_soft', '_active') is True, 'X_soft 的 _active 未写入'
        # `X_soft` 只含 `_active`（旧实现在该空间也只有这一个键）
        assert state.to_dict()['data']['fx_soft'] == {'_active': True}

    def test_soft_counter_lands_in_default_namespace(self):
        """软计数落在默认 view（`X` 命名空间），对齐旧 mixin 的 `X.counter`（§3.10.3）。

        软计数若落进 `X_soft`，`SoftModifier`（读默认 view）恒读到 0、
        软保底静默失效；本断言是该失效模式的唯一捕获面。
        """
        bh, state = _fx_build('rotating_soft', deltas=((74, 0.0), (16, 6.0)))
        bh.before_draw(PityContext(draw=_fx_draw(), current=dict(_FX_BASE), state=state, sim=_SIM))
        assert state.get('fx', 'counter') == 1
        assert 'counter' not in state.to_dict()['data']['fx_soft']

    def test_flags_counters_consumers(self):
        """`flags` / `counters` 被 `Pity.__init__` 真写进 state（AUDIT-BREAK-3 消费者断言）。

        逐条对齐旧类的构造期写入：`rotating` 族 `guaranteed_init`、`targeted` 族
        `guaranteed_init` + `fate_points_init`、三个 `_soft` 类型的软计数
        `counter_init`。判据取「声明了初值但没人读」这一失效模式的反面。
        """
        _, st = _fx_build('rotating', guaranteed_init=True)
        assert st.get('fx', 'guaranteed') is True

        # 2026-10-27：targeted 族不再消费 guaranteed（官方定轨只有命定值），
        # 配置 `guaranteed_init` 会被 create_behavior 硬拒；此处只验证 fate_points 初值。
        _, st = _fx_build('targeted', fate_points_init=3)
        assert st.get('fx', 'fate_points') == 3
        _, st = _fx_build('targeted_soft', counter_init=7, fate_points_init=2)
        assert st.get('fx', 'counter') == 7
        assert st.get('fx', 'fate_points') == 2

    def test_consumers_truthy_rule(self):
        """truthy 规则：初值为 0 / False 时不预建键（对齐 `_build_pity_state_init`）。"""
        _, st = _fx_build('rotating_soft', counter_init=0, guaranteed_init=False)
        assert st.get('fx', 'counter') is None
        assert st.get('fx', 'guaranteed') is None

    def test_targeted_selected_modifier_tau_from_pdef(self):
        """`SelectedModifier` 的 `tau` 取 `pdef.fate_threshold`，`None` 回退 1（§3.2 补登行）。

        漏写 `tau=` 即该字段静默失效、阈值恒取缺省 1：`targeted(fate_threshold=0)`
        （G19 尘白禁区不歪池）会从「定轨即必出」退化为「定轨后须等 1 抽」。
        """
        built = _preset_targeted(PityDef(name='t', btype='targeted', fate_threshold=2))
        mod = built['modifiers'][0]
        assert isinstance(mod, SelectedModifier)
        assert mod._tau == 2
        assert _preset_targeted(PityDef(name='t', btype='targeted'))['modifiers'][0]._tau == 1
        assert _preset_targeted(
            PityDef(name='t', btype='targeted', fate_threshold=0))['modifiers'][0]._tau == 0
        assert _preset_targeted_soft(
            PityDef(name='t', btype='targeted_soft', fate_threshold=3)
        )['modifiers'][1]._tau == 3

    def test_targeted_fate_tracker_keys_and_judge(self):
        """`FateTracker` 的 `judge='selected'` 与四键写面由机制语义固定（§3.2 该行）。"""
        for factory, t in ((_preset_targeted, 'targeted'),
                           (_preset_targeted_soft, 'targeted_soft')):
            tr = factory(PityDef(name='t', btype=t))['trackers'][0]
            assert isinstance(tr, FateTracker)
            assert tr._judge == 'selected'
            assert tr.state_keys() == ('fate_points', 'losses', 'lost_rotating')

    def test_cr_params_reach_streak_tracker(self):
        """`cr_counter_threshold` / `cr_base_rate` / `cr_state_probs` 逐条取自 `pdef`。

        这三项不写即 `StreakTracker` 落默认值（阈值 3 / 基础率 0 / `[0.0]*3+[1.0]`），
        配置被静默忽略。
        """
        built = BEHAVIOR_REGISTRY['rotating_cr_soft']['preset'](
            PityDef(name='cr', btype='rotating_cr_soft',
                    cr_counter_threshold=5, cr_base_rate=0.0125,
                    cr_state_probs=[0.0, 0.1, 1.0]))
        streak = built['trackers'][0]
        assert isinstance(streak, StreakTracker)
        assert streak._max == 5
        assert streak._base_rate == 0.0125
        assert streak._state_probs == [0.0, 0.1, 1.0]
        # 缺省路径：三项全 None 时落 tracker 自带的缺省，与旧类同源
        d = BEHAVIOR_REGISTRY['rotating_cr']['preset'](
            PityDef(name='cr', btype='rotating_cr'))['trackers'][0]
        assert (d._max, d._base_rate, d._state_probs) == (3, 0.0, [0.0, 0.0, 0.0, 1.0])


class TestRotatingCrTrackerOrder:
    """`rotating_cr` / `rotating_cr_soft` 的 `[StreakTracker, FlagTracker]` 顺序契约。

    顺序是**语义的一部分**（RULING-6B′ / §3.1.1「Tracker 顺序是契约」条）：
    `StreakTracker.commit` 的归零条件含「抽前 `guaranteed` 未置位」一项，而
    `Pity.after_draw` 按 `trackers` 列表顺序调 `commit`。`FlagTracker` 排在前面时，
    两处读点取到同一个（抽后的）值，`cr_counter` 恒为 0。
    """

    _CR_SEQ = [('ssr', False), ('ssr', True)] * 4

    def test_tracker_order_is_streak_then_flag(self):
        """两个类型的 `trackers[0]` / `trackers[1]` 必须是 `StreakTracker` / `FlagTracker`。"""
        for t in ('rotating_cr', 'rotating_cr_soft'):
            built = BEHAVIOR_REGISTRY[t]['preset'](PityDef(name='cr', btype=t))
            assert isinstance(built['trackers'][0], StreakTracker), t
            assert isinstance(built['trackers'][1], FlagTracker), t

    def test_order_contract_pinned_semantically(self):
        """语义级：错位抽卡序列下 `cr_counter` 轨迹 == 旧类；顺序对调即恒 0。

        序列为「出 ssr 未命中 / 出 ssr 命中」交替四轮，故 `guaranteed` 每轮置位后
        又被命中清掉。轨迹 `[1, 1, 2, 2, 3, 3, 4, 4]` 的**奇数位**即「未命中累计
        +1」、偶数位即「命中当轮由抽前 `guaranteed` 短路、计数不动」——两者都要求
        `StreakTracker.commit` 读到的是**抽前**的 `guaranteed`（块报告的牙齿实测：
        顺序对调后该轨迹退化为全 0）。

        S7e：对照结果同时固化在 golden（生产侧与旧类侧都必须等于它），旧类下线后
        只删「构造旧类并对照」的那一段，golden 断言保留。
        """

        golden = _golden('registry.order_contract.cr_counter_trajectory')
        assert [list(s) for s in self._CR_SEQ] == golden['input']['seq'], \
            '输入漂移：抽卡序列与 golden 不同'

        bh, state = _fx_build('rotating_cr', cr_counter_threshold=3,
                              cr_state_probs=[0.0, 0.0, 0.0, 1.0])

        traj_new = []
        for rarity, featured in self._CR_SEQ:
            draw = _fx_draw(rarity, featured)
            bh.before_draw(PityContext(draw=draw, current=dict(_FX_BASE), state=state, sim=_SIM))
            bh.after_draw(PityContext(draw=draw, current=dict(_FX_BASE), state=state, sim=_SIM))
            traj_new.append(state.get('fx', 'cr_counter', 0))

        # 行内字面量（S7e 前本文件唯一的期望值载体）与 golden 同值，保留不动
        assert traj_new == [1, 1, 2, 2, 3, 3, 4, 4]
        assert traj_new == golden['expected'], '生产侧轨迹与 golden 不等'


# ══════════════════════════════════════════════════════════════════
# P64 S6a：G1 `rotating_inverse`（§3.3 的三处类型注册 + 语义）
# ══════════════════════════════════════════════════════════════════
# G1 是**新增机制**（旧实现无对应类），故无等价性对拍面（§3.3 首段）。本组钉的是
# ISSUE-105 的「三处注册缺一即静默失效」：`_BTYPE_ORDER`（排序档位）、
# `_EVENT_DRIVEN_TYPES`（互斥校验的成员判据）、以及 preset 的零件构成与语义。
# §六 的语义断言「出 UP → 下一次 SSR 必非 UP；出非 UP → 恢复基础比例」在
# `TestRotatingInverseSemantics`。

_S6A_TYPE = 'rotating_inverse'


class TestRotatingInverseS6a:
    """G1 的类型注册（ISSUE-105）与 preset 零件构成（§3.3）。"""

    def test_registry_entry_shape(self):
        entry = BEHAVIOR_REGISTRY[_S6A_TYPE]
        assert entry['class'] is None
        assert callable(entry['preset'])
        assert entry['default_scope'] == 'ssr'
        assert entry['params'] == {}, '本类型无类型专用 PityDef 字段'

    def test_btype_order_tier_is_three(self):
        """① `_BTYPE_ORDER['rotating_inverse'] == 3`，与 `rotating` / `targeted` 同档。

        缺该键时 `_resolve_order` 的 `.get(btype, 99)` 落到 99（排全部已知类型之后）；
        P82 接线后排序键是概率管道顺序的唯一来源，故缺键会改变它与同 scope 其它
        保底的先后。断言**取值**而非「键存在」：档位写错（如 0）同样静默改序。
        """
        from gacha_simulator.core.pity import _BTYPE_ORDER

        assert _BTYPE_ORDER[_S6A_TYPE] == 3
        assert _BTYPE_ORDER[_S6A_TYPE] == _BTYPE_ORDER['rotating']

    def test_event_driven_membership(self):
        """② `_EVENT_DRIVEN_TYPES` 含本类型，故 `is_event_driven` 为真。

        这是「缺 `rotating_inverse`」的**唯一捕获面**（§六 ISSUE-506 明写：③ 的
        `is_active` 早退由骨架对全部类型无条件承担、不由本集合决定，故不构成捕获面）。
        缺它则 `_validate_behaviors` 规则 3 失效、`rotating` 与本类型可同 scope 共存。
        """
        from gacha_simulator.core.pity_primitives import _EVENT_DRIVEN_TYPES

        assert _S6A_TYPE in _EVENT_DRIVEN_TYPES
        bh, _ = _fx_build(_S6A_TYPE)
        assert bh.is_event_driven is True
        assert bh.is_soft is False
        assert bh.is_hard is False

    def test_same_scope_with_rotating_rejected(self):
        """② 的显形面：同 scope 配 `rotating` + `rotating_inverse` 抛 `ConfigError`。

        只断言集合成员不足：规则 3 的分派依赖 `is_event_driven` 标志，标志由集合推出，
        故「集合对了但 `_validate_behaviors` 没读它」这一失效模式只有本用例可见。
        """
        with pytest.raises(ConfigError):
            PityEngine(pool_specs={}, pity_defs=[
                PityDef(name='s6a_rot', btype='rotating', scope='ssr'),
                PityDef(name='s6a_inv', btype=_S6A_TYPE, scope='ssr'),
            ], state=PityState(), rarity_rank={'ssr': 0, 'sr': 1, 'r': 2})

    def test_preset_part_composition(self):
        """零件构成：`FlagTracker(forced_loss)` + `NonFeaturedModifier`，且不写 `target=`。"""
        built = BEHAVIOR_REGISTRY[_S6A_TYPE]['preset'](
            PityDef(name='s6a_c', btype=_S6A_TYPE, target_featured=True))
        assert _REQUIRED_KEYS <= set(built) <= _KEY_UNIVERSE
        tr = built['trackers']
        assert len(tr) == 1 and isinstance(tr[0], FlagTracker)
        assert tr[0].state_keys() == ('forced_loss',)
        mods = built['modifiers']
        assert len(mods) == 1 and isinstance(mods[0], NonFeaturedModifier)
        assert mods[0].state_keys() == ('forced_loss',)
        # ISSUE-403：本族不消费 target_featured，故无 HardModifier
        assert not any(isinstance(m, HardModifier) for m in mods)
        # 非 `_soft` 后缀型，不声明 X_soft 命名空间载体
        assert not any(isinstance(t, NamespaceTracker) for t in tr)

    def test_depends_on_early_return_applies(self):
        """③ 配 `depends_on` 时 `is_active` 早退对本类型生效（§3.1.3）。

        **判据用探针，不用「输出等于基础分布」**（S6a 审查 minor：原写法无判别力）。
        `NonFeaturedModifier.apply` 在 `forced_loss` 未置位时本就 `return None`（恒等），
        故「输出恒等」在早退被删掉时**同样成立**：审查实测删掉早退后原写法仍通过。
        探针记录零件是否被调度，才是早退的显形面。
        （本断言对任何类型同形，早退由骨架无条件承担，ISSUE-506，故它不是
        「缺 `rotating_inverse`」的捕获面；在此记录该行为已覆盖到新类型。）
        """
        bh, state = _fx_build(_S6A_TYPE, depends_on='src')
        base = dict(_FX_BASE)
        calls = []
        _mod = bh._modifiers[0]
        # S8-1 起骨架调 `compute_delta`（`apply` 收敛为基类默认实现），故探针必须包在
        # `compute_delta` 上：仍包 `apply` 会让探针永不触发、本用例退化为恒真
        # （「未激活不得调度任何零件」在激活分支上也无判别力）。
        _orig_delta = _mod.compute_delta

        def _probe(view, dist, ctx):
            calls.append(1)
            return _orig_delta(view, dist, ctx)

        _mod.compute_delta = _probe
        ctx = PityContext(draw=_fx_draw('ssr', True), current=base, state=state, sim=_SIM)
        assert bh.before_draw(ctx) == base
        assert calls == [], '未激活不得调度任何零件'


class TestRotatingInverseSemantics:
    """§六 的 G1 语义断言：出 UP → 下一次 SSR 必非 UP；出非 UP → 恢复基础比例。"""

    def test_up_forces_next_ssr_to_non_featured(self):
        """出 UP（scope 内 featured）后，下一次 `before_draw` 的 featured 槽归零。

        机制：`FlagTracker(judge='featured', hit='set', miss='clear')` 在 `after_draw`
        置 `forced_loss`，`NonFeaturedModifier.apply` 随后把 scope 内的概率整组搬给
        **非 featured** 一侧（A / Q 与 `RotatingModifier` 互换）。
        """
        bh, state = _fx_build(_S6A_TYPE)
        base = dict(_FX_BASE)

        # 初始态：无 forced_loss，before_draw 恒等
        ctx = PityContext(draw=_fx_draw('ssr', True), current=dict(base), state=state, sim=_SIM)
        assert bh.before_draw(ctx) == base

        # 出 UP
        ctx_up = PityContext(draw=_fx_draw('ssr', True), current=dict(base),
                             state=state, sim=_SIM)
        bh.after_draw(ctx_up)
        assert state.get('fx', 'forced_loss') is True

        # 下一次 SSR 必非 UP：featured 卡归零，scope 总量原样搬给非 featured（卡级）
        out = bh.before_draw(PityContext(draw=_fx_draw('ssr', True),
                                         current=dict(base), state=state, sim=_SIM))
        scope_total = base['up'] + base['std']
        assert out['up'] == 0.0
        assert out['std'] == pytest.approx(scope_total)
        # scope 外不动
        assert out['sr1'] == base['sr1'] and out['r1'] == base['r1']

    def test_non_featured_restores_base_ratio(self):
        """出非 UP 后 `forced_loss` 清位，下一次 `before_draw` 恢复基础比例。"""
        bh, state = _fx_build(_S6A_TYPE)
        base = dict(_FX_BASE)

        bh.after_draw(PityContext(draw=_fx_draw('ssr', True), current=dict(base),
                                  state=state, sim=_SIM))
        assert state.get('fx', 'forced_loss') is True

        # 出非 UP（scope 内、非 featured）
        bh.after_draw(PityContext(draw=_fx_draw('ssr', False), current=dict(base),
                                  state=state, sim=_SIM))
        assert state.get('fx', 'forced_loss') is False

        out = bh.before_draw(PityContext(draw=_fx_draw('ssr', False),
                                         current=dict(base), state=state, sim=_SIM))
        assert out == base, '恢复基础比例'

    def test_out_of_scope_draw_does_not_touch_flag(self):
        """出非 scope 稀有度（sr）时 `forced_loss` 整段不动（scope 门控）。

        缺该门控则「出 sr 的 UP」会置位 `forced_loss`，与幻塔机制（只论 SSR）不符。
        """
        bh, state = _fx_build(_S6A_TYPE)
        base = dict(_FX_BASE)
        bh.after_draw(PityContext(draw=_fx_draw('sr', True), current=dict(base),
                                  state=state, sim=_SIM))
        assert state.get('fx', 'forced_loss') is None, '不得写该键'
        out = bh.before_draw(PityContext(draw=_fx_draw('sr', True),
                                         current=dict(base), state=state, sim=_SIM))
        assert out == base

    def test_forced_loss_flag_is_internal_not_configurable(self):
        """`forced_loss` 的初值不由任何 `PityDef` 字段供给，恒为 `False`。

        `PityDef` 无该字段，故 `flags={"forced_loss": False}` 在 truthy 规则下是
        no-op（`Pity.__init__` 只写 truthy 值，AUDIT-BREAK-3）；缺键与 `False` 在
        读取侧同值。本用例钉住「构造后 state 里没有该键」这一事实，防止有人给它
        接上一个初值字段而无人察觉。
        """
        bh, state = _fx_build(_S6A_TYPE)
        assert state.get('fx', 'forced_loss') is None

class TestS8DeletionFaceRetiredFromPackageFace:
    """S8-4 的删除面从 `gacha_simulator.core` 的公共面退役（AUDIT-BREAK-8 C 项）。

    原类名 `TestRedistributeScopeExportStillPresent`，断言的是「导出**仍在**」——
    那是 S4-3 时点的口径（该符号当时不属 S4-3 的删除面，误删会让
    `tests/core/test_pity_rotating.py` 导入即失败）。**S8-4 反转该断言**：三个符号
    的消费者链均已断（`banner.draw` 改走卡级管道，§3.9.1），故它们既不在 `__all__`、
    也不作为本包属性存在（与下方 S4-3 对 10 个旧行为类的退役断言同形）。

    **三个符号的形态不同、必须分别钉**：
    - `aggregate_probs_by_rarity` / `infer_rarity_from_spec`：**函数本体已删**
      （S8-4 / S8-2，ISSUE-504），故 `gacha_simulator.core.pool` 里也不得再有它们；
    - `_redistribute_scope`：**本体已删**（GATE-5 末条，2026-10-26；S8-4 当时只删导出），
      故 `gacha_simulator.core.pity` 里也不得再有它（见下方 GATE-5 断言）。
    """

    def test_s8_deleted_symbols_retired_from_package_face(self):
        import gacha_simulator.core as core_pkg
        import gacha_simulator.core.pool as pool_mod
        for name in ('aggregate_probs_by_rarity', 'infer_rarity_from_spec',
                     '_redistribute_scope'):
            assert name not in core_pkg.__all__, \
                f'{name} 仍在 core.__all__（S8-4 的删除面未清）'
            assert not hasattr(core_pkg, name), \
                f'{name} 仍是 core 的属性（只删 import 的残留）'
        # 两个被删函数的本体也已消失（否则「导出已删、本体仍在」是死代码形态）
        assert not hasattr(pool_mod, 'aggregate_probs_by_rarity')
        assert not hasattr(pool_mod, 'infer_rarity_from_spec')

    def test_redistribute_scope_body_removed_at_gate5(self):
        """GATE-5 末条（2026-10-26）：`_redistribute_scope` 本体已随旧保底类族删除。

        S8-4 删的是**导出面**（此时本体仍在，服务 4 处旧类调用点）；GATE-5 末条
        删的是**本体**，本条即「本体已消失」的机器判据。
        """
        import gacha_simulator.core.pity as pity_mod
        assert not hasattr(pity_mod, '_redistribute_scope')



# ══════════════════════════════════════════════════════════════════
# P64 S4-3：AUDIT-BREAK-8——10 个旧行为类 + `SoftPityMixin` 的 re-export 退役
# ══════════════════════════════════════════════════════════════════

# 随 S4-3 从 `gacha_simulator.core` 的公共面退役的 11 个符号。
# **不含** `_redistribute_scope`：它的导出随 **S8-4** 删（AUDIT-BREAK-8 的 C 项，
# 见上方 `TestS8DeletionFaceRetiredFromPackageFace`），两个时点不得混为一事。
_RETIRED_EXPORTS = (
    'SoftStepBehavior', 'CounterBasedBehavior', 'HardPityBehavior',
    'RotatingBehavior', 'RotatingSoftBehavior', 'RotatingCRBehavior',
    'RotatingCRSoftBehavior', 'TargetedBehavior', 'TargetedSoftBehavior',
    'SoftPityMixin',
)


class TestAuditBreak8ExportRetirement:
    """`core/__init__.py` 的双删面（AUDIT-BREAK-8）：import 与 `__all__` 必须同批。

    两个方向各有一条断言，因为它们**症状不同**：只删 `__all__` 留下仍可访问的
    re-export（旧类继续被新代码用，正是本步要消除的诱惑）；只删 import 留下指向
    未定义名字的 `__all__` 条目（`from gacha_simulator.core import *` 即
    `AttributeError`，而 `import gacha_simulator.core` 本身不报错）。
    """

    def test_old_classes_retired_from_package_face(self):
        """11 个符号既不在 `__all__`、也不作为本包属性存在（双删面同批）。"""
        import gacha_simulator.core as core_pkg
        for name in _RETIRED_EXPORTS:
            assert name not in core_pkg.__all__, \
                f'{name} 仍在 core.__all__（只删 import 的残留）'
            assert not hasattr(core_pkg, name), \
                f'{name} 仍是 core 的属性（只删 __all__ 的残留）'

    def test_old_class_bodies_removed_at_gate5(self):
        """GATE-5 末条（2026-10-26）：旧类**本体**已随该 commit 一次性删除。

        S4-3 删的是公共导出面（此时本体仍在，服务等价性装置）；本步删的是本体，
        两者时点不同、判据方向相反。
        """
        from gacha_simulator.core import pity as pity_mod
        for name in _RETIRED_EXPORTS:
            assert not hasattr(pity_mod, name), f'{name} 的本体仍在（GATE-5 未收口）'

    def test_all_exports_resolvable(self):
        """`__all__` 的每个名字都必须是本包可解析属性（re-export 不得悬空）。

        `__all__` 是纯字符串列表，删除 import 而留下条目**不会**让
        `import gacha_simulator.core` 报错，只会让 `import *` 与 `getattr` 在
        使用期炸；本断言把该形态提前到测试期暴露。
        """
        import gacha_simulator.core as core_pkg
        missing = [n for n in core_pkg.__all__ if not hasattr(core_pkg, n)]
        assert missing == [], f'__all__ 含无法解析的名字（re-export 悬空）：{missing}'


# ══════════════════════════════════════════════════════════════════
# P64 S4-4：10 个 preset 的 `lifecycle` 键接线（§六 ISSUE-301 / ISSUE-032）
# ══════════════════════════════════════════════════════════════════
# `lifecycle` 键的取值为 **Lifecycle 对象**（不是 `LifecycleConfig` 参数袋），由
# `build_lifecycle(pdef)` 按 §3.1.3 的两个正交维度产出。本组按**四组合取值表**
# 逐 btype 断言类型与两维字段的保真：只断言「键存在」（S4-2 / S4-3 已有）时，
# 键里的对象接错类、或两维之一被吞（`depends_on` 非空即忽略 `max_triggers` 的
# 旧写法）都测不出来。

_LIFECYCLE_FOUR_COMBINATIONS = [
    (None, 0, 'AlwaysActive'),
    (None, 2, 'FiniteActive'),
    ('src', 0, 'DependentActive'),
    ('src', 3, 'DependentFiniteActive'),
]


@pytest.mark.parametrize('btype', sorted(BEHAVIOR_REGISTRY))
@pytest.mark.parametrize('depends_on, max_triggers, want', _LIFECYCLE_FOUR_COMBINATIONS)
def test_preset_lifecycle_matches_four_combination_table(
        btype, depends_on, max_triggers, want):
    """`Pity._lifecycle` 按 §3.1.3 的四组合表产出（逐 btype × 逐组合）。"""
    pdef = PityDef(name='s44_lc', btype=btype, depends_on=depends_on,
                   max_triggers=max_triggers, **_soft_inc(btype))
    bh = create_behavior(pdef, PityState())

    assert isinstance(bh, Pity), f'{btype} 未走 preset 分支'
    assert type(bh._lifecycle).__name__ == want, (
        f'{btype}（depends_on={depends_on!r}, max_triggers={max_triggers}）'
        f'→ {type(bh._lifecycle).__name__}，期望 {want}（§3.1.3 四组合表）')
    # 两维**独立**取值：`depends_on` 非空不吞 `max_triggers`（2026-09-28 修正）
    assert bh._lifecycle.depends_on == depends_on
    expect_keys = ('triggers',) if max_triggers > 0 else ()
    assert bh._lifecycle.state_keys() == expect_keys


@pytest.mark.parametrize('btype', sorted(BEHAVIOR_REGISTRY))
def test_preset_lifecycle_carries_retire_on_scope_draw(btype):
    """§六 ISSUE-301 ②：`retire_on_scope_draw` 一路带入，**不得恒 False**。

    `create_behavior` 是配置面唯一的装配入口，故逐 btype 走真实构造；只在
    `build_lifecycle` 层断言时，「preset 返回的 dict 里该对象被换成别的实例」
    这一失效模式不可见。
    """
    off = create_behavior(PityDef(name='s44_off', btype=btype, **_soft_inc(btype)), PityState())
    on = create_behavior(
        PityDef(name='s44_on', btype=btype, retire_on_scope_draw=True, **_soft_inc(btype)),
        PityState())
    assert off._lifecycle.retire_on_scope_draw is False
    assert on._lifecycle.retire_on_scope_draw is True


def test_targeted_accepts_guaranteed_init_without_effect():
    """2026-11-02（用户裁定）：撤销 `targeted + guaranteed_init` 的硬拒，只做文档说明。

    该组合不应配置，但程序不硬拒、不静默改写用户配置；`guaranteed` 对本族无消费者
    （preset 的 `flags` 不含 guaranteed 键），配置了也不生效。
    """
    from gacha_simulator.core.config_store import PityDef
    from gacha_simulator.core.pity import _preset_targeted, _preset_targeted_soft
    from gacha_simulator.core.pity import create_behavior

    for btype, preset in (('targeted', _preset_targeted),
                          ('targeted_soft', _preset_targeted_soft)):
        pdef = PityDef(name='p', btype=btype, guaranteed_init=True)
        behavior = create_behavior(pdef, PityState())      # 不再抛 ConfigError
        assert behavior is not None
        built = preset(PityDef(name='p', btype=btype))
        # guaranteed 键不是本族 preset 声明的 flags 之一
        assert 'guaranteed_init' not in (built.get('flags') or {})
        assert 'guaranteed' not in (built.get('flags') or {})


def test_rotating_family_all_four_inject_initial_guaranteed():
    """rotating 族 4 个成员都要在直构路径注入 guaranteed_init（2026-10-27 A1 回归）。

    该用例的缺失正是 A1（rotating_soft / rotating_cr_soft 的 flags 被误删）漏网的原因。
    """
    from gacha_simulator.core.config_store import PityDef
    from gacha_simulator.core.pity import create_behavior
    from gacha_simulator.core.pity_primitives import PityState

    for btype in ('rotating', 'rotating_soft', 'rotating_cr', 'rotating_cr_soft'):
        st = PityState()
        create_behavior(PityDef(name='p', btype=btype, guaranteed_init=True), st)
        assert st.get('p', 'guaranteed') is True, f'{btype} 未注入 guaranteed_init'


def test_build_pity_state_init_normalizes_falsy_selected_card():
    """空串 selected_card_init 必须归一为 None（否则被当成已定轨、命定值空转）。"""
    from gacha_simulator.core.config_store import PityDef
    from gacha_simulator.core.pity import _build_pity_state_init

    st = _build_pity_state_init([PityDef(name='p', btype='targeted',
                                       selected_card_init='')])
    assert st.get('p', 'selected_card') is None, repr(st.get('p', 'selected_card'))


def test_engine_rejects_selected_card_not_featured():
    """直构 PityDef 路径：定轨目标不在绑定池 featured 内 → 引擎构造期 ConfigError。"""
    from gacha_simulator.core.config_store import ConfigError, PityDef
    from gacha_simulator.core.pity import PityEngine, PoolPitySpec

    # 2026-10-27（D 面复核）：必须同时给 scope_cards——只给 featured_cards 时空集让
    # 「任何目标都被拒」，用例退化为「抛了 ConfigError 就算过」的假阳性。
    spec = PoolPitySpec(pity_names=['p'], featured_cards={'ssr': ('up1',)},
                        scope_cards={'ssr': ('up1', 'std1')})
    pdef = PityDef(name='p', btype='targeted', scope='ssr', selected_card_init='ghost')
    with pytest.raises(ConfigError):
        PityEngine({'k.main': spec}, [pdef])


def test_engine_accepts_scope_card_not_featured():
    """正例：scope 内非 featured 卡可以作定轨目标（自选类机制，D 面发现 1）。"""
    from gacha_simulator.core.config_store import PityDef
    from gacha_simulator.core.pity import PityEngine, PoolPitySpec

    spec = PoolPitySpec(pity_names=['p'], featured_cards={'ssr': ('up1',)},
                        scope_cards={'ssr': ('up1', 'std1')})
    pdef = PityDef(name='p', btype='targeted', scope='ssr', selected_card_init='std1')
    PityEngine({'k.main': spec}, [pdef], state=PityState())   # 不抛即通过


def test_soft_suffix_presets_honor_reset_config():
    """2026-10-27（A 面）：三个 _soft 后缀 preset 的 reset 不得被 scope 写死覆盖。"""
    from gacha_simulator.core.config_store import PityDef
    from gacha_simulator.core.pity import create_behavior
    from gacha_simulator.core.pity_primitives import PityState

    for btype in ('rotating_soft', 'rotating_cr_soft', 'targeted_soft'):
        st = PityState()
        create_behavior(PityDef(name='p', btype=btype, scope='ssr', reset='never'), st)
        # 直接断言 CounterTracker 的 reset_on 已按配置取 'never'
        pity = create_behavior(PityDef(name='p', btype=btype, scope='ssr', reset='never'), st)
        trackers = [tr for tr in pity._trackers if tr.__class__.__name__ == 'CounterTracker']
        assert trackers, f'{btype} 无 CounterTracker'
        assert trackers[0]._reset_on == 'never', (btype, trackers[0]._reset_on)


def test_init_skips_counter_for_types_that_do_not_declare_it():
    """2026-10-27（A 面 A5）：targeted + counter_init 不得写出未声明的 counter 键。"""
    from gacha_simulator.core.config_store import PityDef
    from gacha_simulator.core.pity import _build_pity_state_init

    st = _build_pity_state_init([PityDef(name='t', btype='targeted', scope='ssr',
                                         counter_init=5)])
    assert st.get('t', 'counter') is None, 'targeted 不消费 counter，不应注入'
    st2 = _build_pity_state_init([PityDef(name='h', btype='hard', scope='ssr',
                                          counter_init=5)])
    assert st2.get('h', 'counter') == 5, 'hard 消费 counter，应注入'


def test_engine_accepts_target_when_spec_lacks_scope_cards():
    """2026-10-27（debug 第四批）：直构 spec 缺 scope_cards 时回退 featured_cards，不得恒拒。"""
    from gacha_simulator.core.config_store import PityDef
    from gacha_simulator.core.pity import PityEngine, PoolPitySpec
    from gacha_simulator.core.pity_primitives import PityState

    spec = PoolPitySpec(pity_names=['p'], featured_cards={'ssr': ('up1',)})
    pdef = PityDef(name='p', btype='targeted', scope='ssr', selected_card_init='up1')
    PityEngine({'k.main': spec}, [pdef], state=PityState())   # 不抛即通过


def test_engine_direct_construction_initializes_selected_card():
    """2026-10-28（B3）：直构 PityEngine(state=PityState()) 也要注入 selected_card_init。"""
    from gacha_simulator.core.config_store import PityDef
    from gacha_simulator.core.pity import PityEngine, PoolPitySpec, compute_scope_mappings
    from gacha_simulator.core.pity_primitives import PityState
    from gacha_simulator.core.pool import Pool, Reward
    from gacha_simulator.core.state import GachaState

    pool = Pool(id='p', name='池', cost={'gem': 1}, rewards=[
        (Reward(id='up', name='UP', extra_info={'rarity': 'ssr', 'featured': True}), 0.5),
        (Reward(id='std', name='STD', extra_info={'rarity': 'ssr', 'featured': False}), 0.5),
    ])
    scope_cards, featured_cards = compute_scope_mappings(pool)
    spec = PoolPitySpec(scope_cards=scope_cards, featured_cards=featured_cards,
                        pity_names=('p',), ssr_ids={'up', 'std'}, featured_ids={'up'})
    st = PityState()
    eng = PityEngine({'k.main': spec},
                     [PityDef(name='p', btype='targeted', scope='ssr',
                              fate_threshold=0, selected_card_init='up')],
                     state=st, rarity_rank={'ssr': 3, 'sr': 2, 'r': 1})
    assert st.get('p', 'selected_card') == 'up', '直构路径未注入 selected_card'
    base = {'up': 0.5, 'std': 0.5}
    probs = eng.before_draw('k.main', st, base, sim=GachaState().sim_view())
    assert probs['up'] == pytest.approx(1.0), probs


def test_engine_rejects_target_missing_in_some_bound_pool():
    """2026-10-28（B4）：目标必须属于每个绑定池（与 TOML 层 every 口径一致）。"""
    from gacha_simulator.core.config_store import PityDef
    from gacha_simulator.core.pity import PityEngine, PoolPitySpec
    from gacha_simulator.core.pity_primitives import PityState

    spec_a = PoolPitySpec(pity_names=['p'], scope_cards={'ssr': ('up_a',)},
                          featured_cards={'ssr': ('up_a',)})
    spec_b = PoolPitySpec(pity_names=['p'], scope_cards={'ssr': ('up_b',)},
                          featured_cards={'ssr': ('up_b',)})
    pdef = PityDef(name='p', btype='targeted', scope='ssr', selected_card_init='up_a')
    with pytest.raises(ConfigError):
        PityEngine({'a.main': spec_a, 'b.main': spec_b}, [pdef], state=PityState())


def test_engine_rejects_namespace_collision_with_pity_name():
    """2026-10-28（A 面行为3）：生成命名空间不得与另一保底名碰撞。"""
    from gacha_simulator.core.config_store import PityDef
    from gacha_simulator.core.pity import PityEngine, PoolPitySpec
    from gacha_simulator.core.pity_primitives import PityState

    spec = PoolPitySpec(pity_names=['x', 'x_soft'], scope_cards={'ssr': ('up',)})
    pdefs = [PityDef(name='x', btype='rotating_soft', scope='ssr'),
             PityDef(name='x_soft', btype='hard', scope='ssr', threshold=90,
                     depends_on='x')]
    with pytest.raises(ValueError):
        PityEngine({'k.main': spec}, pdefs, state=PityState())


def _ineffective_pool(cards):
    from gacha_simulator.core.pity import compute_scope_mappings
    from gacha_simulator.core.pool import Pool, Reward
    pool = Pool(id='p', name='池', cost={'gem': 1}, rewards=[
        (Reward(id=cid, name=cid, extra_info={'rarity': rar, 'featured': feat}), p)
        for cid, rar, feat, p in cards])
    sc, fc = compute_scope_mappings(pool)
    return pool, sc, fc


def test_ineffective_scope_raises_when_all_bound_pools_are_noop():
    """F2①：多稀有度池 + scope 最低 + target=scope 且 scope 仅 1 张 → ConfigError。"""
    from gacha_simulator.core.config_store import ConfigError, PityDef
    from gacha_simulator.core.pity import PityEngine, PoolPitySpec
    from gacha_simulator.core.pity_primitives import PityState

    pool, sc, fc = _ineffective_pool([
        ('up', 'ssr', True, 0.5), ('low', 'r', False, 0.5)])
    # scope='r' 是池内最低，且 r 只有 1 张卡、target=scope -> Q 恒空
    spec = PoolPitySpec(scope_cards=sc, featured_cards=fc, pity_names=('h',),
                        ssr_ids={'up'}, featured_ids={'up'})
    with pytest.raises(ConfigError):
        PityEngine({'p': spec}, [PityDef(name='h', btype='hard', scope='r', threshold=1)],
                   state=PityState(), rarity_rank={'ssr': 0, 'sr': 1, 'r': 2})


def test_ineffective_scope_warns_when_some_bound_pools_are_valid(caplog):
    """F2②：同一定义绑两个池（一个有效一个无效）→ 只 warning，不抛错。"""
    import logging
    from gacha_simulator.core.config_store import PityDef
    from gacha_simulator.core.pity import PityEngine, PoolPitySpec
    from gacha_simulator.core.pity_primitives import PityState

    # 池 1：ssr + sr + r（scope='sr' 有更低稀有度 r -> 有效）
    _p1, sc1, fc1 = _ineffective_pool([
        ('up1', 'ssr', True, 0.4), ('mid1', 'sr', False, 0.3), ('low1', 'r', False, 0.3)])
    # 池 2：只有 ssr + sr（scope='sr' 已是池内最低 -> 无效）
    _p2, sc2, fc2 = _ineffective_pool([
        ('up2', 'ssr', True, 0.6), ('mid2', 'sr', False, 0.4)])
    spec1 = PoolPitySpec(scope_cards=sc1, featured_cards=fc1, pity_names=('h',),
                         ssr_ids={'up'}, featured_ids={'up'})
    spec2 = PoolPitySpec(scope_cards=sc2, featured_cards=fc2, pity_names=('h',),
                         ssr_ids={'up2'}, featured_ids={'up2'})
    with caplog.at_level(logging.WARNING):
        PityEngine({'p1': spec1, 'p2': spec2},
                   [PityDef(name='h', btype='hard', scope='sr', threshold=1)],
                   state=PityState(), rarity_rank={'ssr': 0, 'sr': 1, 'r': 2})
    assert any('no-op' in r.getMessage() for r in caplog.records), caplog.text


def test_target_featured_lowest_scope_is_valid():
    """F2③：target_featured=true 在最低稀有度仍有 Q（scope 内 >=2 张）→ 不报错。"""
    from gacha_simulator.core.config_store import PityDef
    from gacha_simulator.core.pity import PityEngine, PoolPitySpec
    from gacha_simulator.core.pity_primitives import PityState

    pool, sc, fc = _ineffective_pool([
        ('up', 'ssr', True, 0.3), ('std', 'ssr', False, 0.2),
        ('low_a', 'r', False, 0.3), ('low_b', 'r', False, 0.2)])
    spec = PoolPitySpec(scope_cards=sc, featured_cards=fc, pity_names=('h',),
                        ssr_ids={'up', 'std'}, featured_ids={'up'})
    # scope='r'（池内最低）但 r 有 2 张卡 + target_featured -> Q = scope - A 非空
    eng = PityEngine({'p': spec},
                     [PityDef(name='h', btype='hard', scope='r', threshold=1,
                              target_featured=True)],
                     state=PityState(), rarity_rank={'ssr': 0, 'sr': 1, 'r': 2})
    assert eng.behaviors['h'] is not None
