import logging
from abc import ABC
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Set

# ── P64 S1a：叶子原语层迁出至 pity_primitives（§3.1.6）──
# 下方 re-export 使既有导入路径不变；三个类型集合常量在本模块内**裸名**可用
# （`Pity` 骨架不继承 CounterBasedBehavior，S3-1 起需要）。
from .pity_primitives import (  # noqa: F401
    Counter, Flag, DrawInfo, PityContext, LifecycleConfig, PityState,
    _SOFT_TYPES, _HARD_TYPES, _EVENT_DRIVEN_TYPES, _EXTERNAL_STATE_KEYS,
    ROTATING_FAMILY, TARGETED_TYPES, _COUNTER_CONSUMER_TYPES,
    # 2026-10-15（`reset = "on_effective"`）：本抽「是否真的改动了分布」的账本键。
    # 骨架是它唯一的写入方（Modifier 链内），`CounterTracker` 是唯一读取方，
    # 故两处从叶子层取同一对象（与 `_EXTERNAL_STATE_KEYS` 同形）。
    _EFFECTIVE_KEY,
    # P64 S8-1 / S8-3：卡级增量管道的两个本原函数。**定义**住叶子层
    # （`pity_primitives.py`），此处 re-export 使其在编排层可见：
    # `_apply_delta` 的另一个消费方是**实现层**的 `Modifier.apply` 默认实现，
    # 而实现层不得 import 本模块（§3.1.6 单向依赖），故它不能定义在本模块内
    # （§3.9.2 称之为「框架级」函数，指可见面而非存放文件）。
    transfer_linear, _apply_delta,
)
from .pity_tracker import (  # noqa: F401
    AlwaysActive, CounterTracker, DependentActive, DependentFiniteActive,
    FateTracker, FiniteActive, FlagTracker, Lifecycle, NamespaceTracker,
    StreakTracker, Tracker,
)
from .pity_modifier import (  # noqa: F401
    KNOWN_SIM_SOURCES, HardModifier, Modifier, NonFeaturedModifier, NotOwnedModifier,
    RotatingModifier, SelectedModifier, SoftModifier,
)
# P64 S11（ISSUE-003）：校验层由编排层**单向**引用——本模块 import 它，它不 import
# 本模块（checker 的 `engine` 一律经实参传入），故不成环。类的定义归 `core/invariants.py`。
from .invariants import InvariantChecker
logger = logging.getLogger(__name__)
# P64 S9-2：`sim` 形参的类型注记用字符串前向引用 `'SimView'`（`SimView` 住
# `core/state.py`，本模块不 import 它：只为类型检查而引用，运行期不需要该对象）。
if TYPE_CHECKING:  # pragma: no cover - 仅类型检查
    from .state import SimView



# ── P64 S1d：生命周期字段 → Lifecycle 对象的唯一转换点（ISSUE-301）──

def build_lifecycle(pdef) -> Lifecycle:
    """把 `PityDef` 的两个生命周期字段转成 Lifecycle 对象——全库唯一转换点。

    两个维度**独立取值**（2026-09-28 修正：非「`depends_on` 优先」）：
    激活维 = `depends_on` 非空 ? `Dependent` : `Always`；退役维 =
    `max_triggers > 0` ? `AfterN(n)` : `Never`。四组合全部合法（§3.1.3 的四行表）。

    **注意退役维取 `max_triggers`，不是 `retire_on_scope_draw`**——后者是与两维
    正交的**第三个开关**（布尔，命中即退役），四组合下均由 `should_deactivate`
    一并判定；`cfg` 里两个字段都带入。

    旧 `create_behavior` 的 `lifecycle_kwargs` 段（`LifecycleConfig(**kwargs)`）
    是这两个字段此前的转换点，已随 S4-4 删除：同一转换不得留两处。
    """
    cfg = LifecycleConfig(
        retire_on_scope_draw=bool(getattr(pdef, 'retire_on_scope_draw', False)),
        depends_on=getattr(pdef, 'depends_on', None),
    )
    _dep = cfg.depends_on
    _n = getattr(pdef, 'max_triggers', 0) or 0
    if _dep and _n > 0:
        return DependentFiniteActive(cfg, max_triggers=_n)
    if _dep:
        return DependentActive(cfg)
    if _n > 0:
        return FiniteActive(cfg, max_triggers=_n)
    return AlwaysActive(cfg)


# ── P64 S4-2：preset 工厂的三个取值 helper（§3.2 取值来源表）──
# 三者与 `build_lifecycle` 同为「PityDef 字段 → 零件实参」的唯一转换点，故同居本模块。

def _norm_scope(pdef, default: str = 'ssr') -> str:
    """scope 的**唯一归一化点**（ISSUE-503），`create_behavior` 与全部 preset 工厂共用。

    与 `create_behavior` 的 `scope = (getattr(pdef,'scope',None) or _default_scope).lower()`
    同式同源：`create_behavior` 侧把 registry 条目的 `default_scope` 传进来（10 条目
    全为 `'ssr'`），preset 侧用默认值（§3.2 取值来源表）。

    **不归一化的后果**：`Pity._scope` 是小写、而各 Tracker / Modifier 的 `_scope` 是
    `pdef` 原值，任何绕开 TOML 层 `.lower()`（`config_toml.py:645`）的直构路径
    （`PityDef(scope='SSR', …)`）会让 `ctx.draw.scope_cards.get('SSR', ())` 取空 →
    增量为 `None` → **该保底静默恒等、不报错**。
    """
    return (getattr(pdef, 'scope', None) or default).lower()


def _target_of(pdef) -> str:
    """`pdef.target_featured` 决定目标集（ISSUE-403），全库唯一的取值点。

    `True`  → 目标集 = scope 内的 featured 卡集（旧 `target_slots = featured_slots`）
    `False` → 目标集 = scope 内全部卡（旧 `target_slots = scope_slots`）
    缺省同 `False`（`PityDef.target_featured` 默认 `False`）。

    **空 featured 集必须回退 scope 全集**（对齐旧的 `.get(scope, scope_slots)`），
    该回退由消费方 `HardModifier._target_cards()`（`SoftModifier` 同形） 承担（`featured_cards.get(scope)
    or scope_cards.get(scope, ())`）。缺这条回退，无 featured 卡的池在
    `target_featured=True` 下会退化为恒等（旧实现回退全部 scope 槽）。

    **消费面**：`hard`（窄义，不含两条 G3）与 `soft_*` 三式（`soft_*` 自 2026-10-26「7B 恢复支」起经
    `_preset_soft_step` 写 `target=_target_of(pdef)`，此前该类配置被类型级硬拒）。
    `rotating` / `targeted` 族旧实现忽略该字段，六个事件驱动 preset 仍不加 `target=`
    （照抄到事件驱动族即语义漂移）。
    """
    return 'featured' if getattr(pdef, 'target_featured', False) else 'scope'


def _soft_deltas_of(pdef) -> tuple:
    """`deltas` 的**唯一展开点**（ISSUE-001 / M6），四个 soft 系类型共用。

    旧 `SoftPityMixin._init_soft_pity`（`CounterBasedBehavior` 侧的对应物是
    `create_behavior` 的 deltas 组装段）三分支归一的 preset 侧替代：

      ① `pdef.deltas` / `pdef.soft_deltas` 非空 → 直接用它（`soft_step` 形态）；
      ② 否则 `soft_increment is not None` → 归一为 `soft_additive` 后展开；
      ③ 否则归一为 `soft_interval` 后展开（`soft_start` 缺省 74、`soft_end`
         缺省 90，与 `_init_soft_pity` 的默认值同值）。

    对 counter 驱动三类型，`_build_pity` 已在 `pdef.deltas` 里放好展开结果
    （`config_toml.py:927-934`），故 ① 是常态路径；分支 ②③ 是「后缀型只写语法糖」
    的路径，旧路径由 `_init_soft_pity` 承担，preset 化后由本函数承担。

    **分支 ③ 相对旧路径改变了行为（S4-2 审查 minor，登记）**：纯 `soft_interval` /
    `soft_additive` 在 `deltas` 与语法糖都缺省时，旧路径 `SoftStepBehavior.__init__`
    抛 `ValueError`（被引擎吞成 warning、该保底整条消失），而本函数的 74/90 缺省会
    让它**真的生效**（counter=85 时 `ssr` 0.02 对 0.78）。方向是「从静默消失变为按
    缺省生效」，属修复方向；但旧路径并无此缺省（缺省值原本只服务三个 `_soft` 复合
    类型），故该形态的行为差异须由 S5b 的 counter 驱动批次或 §六 口径一并覆盖。

    **`pdef.btype` 一律不得直喂 `_expand_soft_to_deltas`**：该函数
    （`config_toml.py:1838`）只认 `soft_interval` / `soft_additive` 两个字面量，其余
    一律落到函数末尾的 `return ()`；后缀型（`rotating_soft` / `rotating_cr_soft` /
    `targeted_soft`）的 btype 恰在「其余」之内，直喂的后果是「只写 soft_start /
    soft_end（或只写 soft_increment）」的合法配置展开出空元组 → `SoftModifier` 的
    boost 恒 0、该步增量恒 `None`（恒等）→ **软保底静默消失、且不报错**。
    旧路径不踩这一条：`_init_soft_pity` 先归一 btype 再展开。
    """
    if getattr(pdef, 'deltas', None) is not None:
        return pdef.deltas
    if getattr(pdef, 'soft_deltas', None):
        return pdef.soft_deltas
    from .config_toml import _expand_soft_to_deltas
    _s = pdef.soft_start if getattr(pdef, 'soft_start', None) is not None else 74
    _e = pdef.soft_end if getattr(pdef, 'soft_end', None) is not None else 90
    if getattr(pdef, 'soft_increment', None) is not None:
        return _expand_soft_to_deltas('soft_additive', _s, _e, pdef.soft_increment)
    return _expand_soft_to_deltas('soft_interval', _s, _e, None)


# ── P64 GATE-5（2026-10-26）：旧类族删除后，本常量升为模块级 ──
# 软保底后缀型：deltas 由 PityDef.deltas / soft_deltas 直给（不经语法糖展开）。
# `config_toml._SOFT_SUFFIX_TYPES` 是同内容的另一份拷贝（写回侧用），两者由
# `tests/core/test_pity_config_toml.py::TestDuplicatedConstants` 钉住相等。
_SOFT_SUFFIX_TYPES = frozenset({'rotating_soft', 'rotating_cr_soft', 'targeted_soft'})


class PityBehavior(ABC):
    def _rebind_state(self, state: 'PityState') -> None:
        """P75：将本 behavior 的 Counter/Flag 重绑到新的 PityState 实例。

        纯重定向、不复制旧值——初始状态完全由 per-call state（阶段 3 完整快照）承载。
        子类覆写此方法重绑自身特有的 Counter/Flag（无特有字段则继承默认空实现）。
        """
        pass


def _preset_soft_step(pdef):
    """counter 驱动三软类型（`soft_step` / `soft_interval` / `soft_additive`）共用的 preset。

    三者的差异**只在 deltas 的来路**（`soft_step` 直写 `deltas`，`soft_interval` /
    `soft_additive` 写语法糖），由 `_soft_deltas_of(pdef)` 三分支归一（ISSUE-001），
    故 §3.2 的 preset 映射表把三行并作一行、共用本工厂。
    """
    deltas = _soft_deltas_of(pdef)                                     # M6（ISSUE-001）
    return dict(
        lifecycle=build_lifecycle(pdef),                               # ISSUE-301
        trackers=[CounterTracker(scope=_norm_scope(pdef),
                                 reset_on=pdef.reset or _norm_scope(pdef),
                                 init=pdef.counter_init)],   # §1.5#4：init 无读者（初值由 _build_pity_state_init 承担），与下方 counters 冗余
        modifiers=[
            # 2026-10-26（7B 恢复支）：`target` 由 `pdef.target_featured` 分派；
            # Q 写成 scope 内部时 soft 整体不生效（§3.1.5.2.4 错误 ②）。
            SoftModifier(_norm_scope(pdef), deltas=deltas, target=_target_of(pdef)),  # deltas 经 _soft_deltas_of(pdef)
        ],
        counters={"counter": pdef.counter_init},   # §1.5#4：与上方 init 冗余（真实初值由 _build_pity_state_init 承担）
    )


def _preset_hard(pdef):
    """硬保底 preset，`counter >= τ` 时目标集概率强制 100%（F 语义）。"""
    _scope = _norm_scope(pdef)
    tau = pdef.threshold if pdef.threshold is not None else 90
    return dict(
        lifecycle=build_lifecycle(pdef),                               # ISSUE-301
        trackers=[CounterTracker(scope=_scope, reset_on=pdef.reset or _scope,
                                 init=pdef.counter_init)],
        modifiers=[
            # ISSUE-403：target_featured 由本类自己的 compute_delta() 消费；它是硬保底
            # 消费者，`soft_*` 自 2026-10-26 起同样消费（见 `_preset_soft_step`）。漏写 `target=` 不报错，
            # 配置会把目标集由 featured 卡集静默放宽为 scope 全集。
            HardModifier(_scope, threshold=tau, target=_target_of(pdef)),
        ],
        counters={"counter": pdef.counter_init},
    )


# ── P64 S9-3：G3 硬保底·排除已获得 preset（2 条，§3.10.4 配套第 1 条）──
#
# 本族是**新增机制**（旧实现有 `ForceNotOwnedModifier`，但 M1 期零可达配置，
# §3.10.4 按「历史机制建模能力」交付），故不进等价性装置的比对面。
#
# 两条 type 是**一对并列的建模假设**（§3.10.4 的 2026-09-30 用户裁决）：
# 「全部已拥有」时的退化分支**零直接信源**（四个候选均未被证实也未被排除），
# 两形态并列、谁也不是已确认等价，故各由一个 type 承载、由用户按需选择。
# **债务登记**：手册 §7.3 / §21 登记为**一条**待确认项、两个候选实现（不得登记成
# 两条独立缺口）；日后若查证定稿为其中一方，删去被否的那个 type 即可（registry
# 条目 + preset 工厂 + GUI 下拉 + 关于页措辞随 `display_name` 自动同步）。
#
# **形态不是配置键**（S9-3 判定，2026-10-14）：形态写进 **type key** 本身（TOML 里
# 自解释）与 `display_name`，由本族两个工厂各自硬编码；`PityDef` 无 `on_all_owned`
# 字段。理由见 §3.10.4 末段「双实现的形态选择」（参数化方案要连带 `PityDef` 新字段
# + 解析 + round-trip + GUI 控件四处，而该字段只为这一条保底存在）。

def _preset_hard_exclude_owned(pdef, on_all_owned: str):
    """`hard_exclude_owned_*` 两条 preset 的**共同实现**（差异只有 `on_all_owned` 一处）。

    | 形参 | 取值来源（§3.10.4 配套第 1 条） |
    |------|--------------------------------|
    | `CounterTracker.reset_on` | `pdef.reset or _norm_scope(pdef)`。**不得写死 `"scope"`**：写死会让 `reset` 配置被静默忽略（§3.2 取值来源表已定该口径，`_preset_hard` 同式） |
    | `NotOwnedModifier.threshold` | `pdef.threshold if pdef.threshold is not None else 50`。`PityDef.threshold` 默认 `None`（`_build_pity` 直取 `p.get('threshold')`），不回退则 TOML 不写该键时条件成 `counter >= None`（`TypeError`） |
    | `on_all_owned` | 本形参（两条 type 的**唯一差异**；形态写进 type key 自解释） |

    **四键齐全**（trackers / modifiers / lifecycle / counters），对照 `_preset_hard`：
    `lifecycle` 缺则该类保底的 `retire_on_scope_draw` / `depends_on` /
    `max_triggers` 全部静默失效（`create_behavior` 有 `ConfigError` 防线）；
    `counters` 缺则「已垫抽数」静默归零。

    **`modifiers` 不写 `target=`**：本机制的目标集 A = 「featured 中未拥有者」，由
    `ctx.sim` 决定，与 `PityDef.target_featured` 无关（§3.10.4 的机制表第 7 行）。
    """
    _scope = _norm_scope(pdef)
    tau = pdef.threshold if pdef.threshold is not None else 50
    return dict(
        lifecycle=build_lifecycle(pdef),                               # ISSUE-301
        trackers=[CounterTracker(scope=_scope, reset_on=pdef.reset or _scope,
                                 init=pdef.counter_init)],
        modifiers=[
            NotOwnedModifier(_scope, threshold=tau, on_all_owned=on_all_owned),
        ],
        counters={"counter": pdef.counter_init},
    )


def _preset_hard_exclude_owned_skip(pdef):
    """硬保底·排除已获得（**全拥有时保底不触发**，形态 a）——§3.10.4 的候选 a。

    该次保底退化为恒等（`NotOwnedModifier` 在目标集为空时 `return None`）。
    """
    return _preset_hard_exclude_owned(pdef, 'skip')


def _preset_hard_exclude_owned_any(pdef):
    """硬保底·排除已获得（**全拥有时仍给一件 UP**，形态 b）——§3.10.4 的候选 b。

    目标集退化为**全部** featured 卡（仍给出一件，不保证是「未获得」的）。
    """
    return _preset_hard_exclude_owned(pdef, 'any')


# ── P64 S4-3：事件驱动 preset 工厂（6 类，§3.2 映射表 / §3.10.3 配套 1）──
#
# 六类共用三条纪律，缺一则语义漂移或静默失效：
#
# ① **一律不写 `target=`**（ISSUE-403 / 裁决 7B）：旧实现忽略本族的
#    `target_featured`（`RotatingBehavior.__init__` 收进 `**kwargs` 后丢弃；
#    三个 `_soft` 变体内层也未传该值），故把 `_preset_hard` 的 `_target_of(pdef)`
#    照抄到本族即为语义漂移。
# ② **三个 `_soft` 类型的命名空间载体（ISSUE-407，强制）**：`rotating_soft` /
#    `rotating_cr_soft` / `targeted_soft` 的 preset **必须**含
#    `NamespaceTracker(namespace=f'{pdef.name}_soft')`。缺它则 `X_soft` 命名空间
#    不存在、`Lifecycle.initialize` 的推广写入无处落，且 `PityState.to_dict()`
#    与旧实现的快照口径不再一致（旧内层 `SoftStepBehavior(name + '_soft', …)`
#    在该空间留下 `{_active: True}`，ISSUE-023）。
# ③ **Modifier 顺序 = 旧 mixin 的相位顺序**：`SoftPityMixin.before_draw` 先把
#    soft 结果算成 `modified` 再交给父类，故三个 `_soft` 类型的 `modifiers` 一律
#    `SoftModifier` 在前、母类型 Modifier 在后。

def _preset_rotating(pdef):
    """轮换保底（大小保底）preset——`guaranteed` 时把 scope 内非 featured 的概率整组搬给 featured。

    对齐旧 `RotatingBehavior`：出 scope 稀有度且 featured → 清 `guaranteed`（大保底
    已用掉），未命中 → 置位（下一次必出 UP）。标记初值走状态声明（H2），不加
    Tracker 形参（同 `_preset_hard` 的 `counters` 口径）。
    """
    _scope = _norm_scope(pdef)
    return dict(
        lifecycle=build_lifecycle(pdef),                               # ISSUE-301
        trackers=[FlagTracker(scope=_scope, judge="featured",
                              hit="clear", miss="set", flag="guaranteed")],
        modifiers=[RotatingModifier(_scope)],
        flags={"guaranteed": pdef.guaranteed_init},
    )


def _preset_rotating_cr(pdef):
    """轮换保底 + 捕获明光——`rotating` 之上加「连续未命中 → 抽前随机拦截」。

    **Tracker 顺序是契约（强制，RULING-6B′）**：`StreakTracker` 必须排在
    `FlagTracker` **之前**，`commit` 列表顺序即语义的一部分。`StreakTracker.commit`
    的归零条件含「抽前 `guaranteed` 未置位」一项，而该值由同抽 `FlagTracker.commit`
    尚未翻转的状态给出；顺序对调则两处读点取到同一个（抽后的）值，守卫语义反转、
    **`cr_counter` 恒为 0**（§3.1.1「Tracker 顺序是契约」条，`_preset_rotating_cr`
    的 docstring 记有实测轨迹）。
    """
    _scope = _norm_scope(pdef)
    return dict(
        lifecycle=build_lifecycle(pdef),                               # ISSUE-301
        trackers=[
            # ← 顺序是契约：必须在 FlagTracker 之前（RULING-6B′ / §3.2 该行）
            StreakTracker(scope=_scope, judge="featured",
                          threshold=pdef.cr_counter_threshold,
                          base_rate=pdef.cr_base_rate,
                          state_probs=pdef.cr_state_probs,
                          flag="cr_intercepted",
                          guard_flag="guaranteed"),
            FlagTracker(scope=_scope, judge="featured",
                        hit="clear", miss="set", flag="guaranteed"),
        ],
        # `extra_flag` 表达「条件多一个 `cr_intercepted`」（§3.2 的构造形参口径）：
        # `rotating_cr` 与 `rotating` 的效果相同，差别只在触发条件。
        modifiers=[RotatingModifier(_scope, extra_flag="cr_intercepted")],
        flags={"guaranteed": pdef.guaranteed_init},
    )


def _preset_rotating_soft(pdef):
    """轮换保底 + 软保底——`rotating` 的 Tracker 加软计数与 `X_soft` 命名空间载体。

    | 项 | 依 §3.10.3 配套 1 的定稿 |
    |----|--------------------------|
    | 软计数落点 | **默认 view（`X` 命名空间）**，对齐旧 mixin 的 `X.counter` |
    | `X_soft` 命名空间 | 只含 `_active`，产出者是 `NamespaceTracker`；`_active` 由 `Lifecycle.initialize` 的推广作用域写入 |
    | Tracker 顺序 | `FlagTracker` → `CounterTracker` → `NamespaceTracker`（三者写不同键，无顺序契约） |
    """
    _scope = _norm_scope(pdef)
    deltas = _soft_deltas_of(pdef)                                     # M6（ISSUE-001）
    return dict(
        lifecycle=build_lifecycle(pdef),                               # ISSUE-301
        trackers=[
            FlagTracker(scope=_scope, judge="featured",
                        hit="clear", miss="set", flag="guaranteed"),
            CounterTracker(scope=_scope, reset_on=(pdef.reset or _scope),
                           init=pdef.counter_init),
            # ISSUE-407：`X_soft` 命名空间的**唯一产出者**（缺它则 `Lifecycle.
            # initialize` 的推广写入无处落）
            NamespaceTracker(namespace=f'{pdef.name}_soft'),
        ],
        # 顺序同旧 mixin：soft 先算，母类型 Modifier 接收 soft 后的分布
        modifiers=[SoftModifier(_scope, deltas=deltas),                # deltas 经 _soft_deltas_of(pdef)
                   RotatingModifier(_scope)],
        flags={"guaranteed": pdef.guaranteed_init},
        counters={"counter": pdef.counter_init},
    )


def _preset_rotating_cr_soft(pdef):
    """轮换保底 + 捕获明光 + 软保底——`_preset_rotating_cr` 的 Tracker 加软计数与载体。

    `StreakTracker` 仍排在 `FlagTracker` 之前（顺序契约同 `_preset_rotating_cr`）；
    软计数与命名空间载体写的是另一批键（`counter` / `X_soft._active`），排在两者
    之后不影响该契约。`modifiers` 顺序同 `_preset_rotating_soft`。
    """
    _scope = _norm_scope(pdef)
    deltas = _soft_deltas_of(pdef)                                     # M6（ISSUE-001）
    return dict(
        lifecycle=build_lifecycle(pdef),                               # ISSUE-301
        trackers=[
            # ← 顺序是契约：必须在 FlagTracker 之前（RULING-6B′ / §3.2 该行）
            StreakTracker(scope=_scope, judge="featured",
                          threshold=pdef.cr_counter_threshold,
                          base_rate=pdef.cr_base_rate,
                          state_probs=pdef.cr_state_probs,
                          flag="cr_intercepted",
                          guard_flag="guaranteed"),
            FlagTracker(scope=_scope, judge="featured",
                        hit="clear", miss="set", flag="guaranteed"),
            CounterTracker(scope=_scope, reset_on=(pdef.reset or _scope),
                           init=pdef.counter_init),
            NamespaceTracker(namespace=f'{pdef.name}_soft'),           # ISSUE-407
        ],
        modifiers=[SoftModifier(_scope, deltas=deltas),
                   RotatingModifier(_scope, extra_flag="cr_intercepted")],
        flags={"guaranteed": pdef.guaranteed_init},
        counters={"counter": pdef.counter_init},
    )


def _preset_targeted(pdef):
    """定向保底（定轨）preset——「已定轨 ∧ 命定值达阈值」时必出定轨卡（2026-10-27 起无 guaranteed）。

    | 形参 | 取值来源（§3.2 取值来源表） |
    |------|------------------------------|
    | `FateTracker` 的 `keys` | 机制语义固定（三个键的写面：`fate_points` / `losses` / `lost_rotating`；2026-10-27 起无 `guaranteed`） |
    | `SelectedModifier` 的 `tau` | `pdef.fate_threshold`，`None` 回退 **1**（对齐旧 `TargetedBehavior.__init__` 的 `fate_threshold if fate_threshold is not None else 1`，S2a-2 补登行） |

    `switch_allowed` / `switch_resets_progress` **不进本 preset**：它们是 GachaService
    策略层（`NonDrawAction`）的判定输入，由 `pity_engine.get_pity_def()` 直读
    `PityDef`，旧类只是把它们存下后从未消费（§3.7 范围边界条）。
    """
    _scope = _norm_scope(pdef)
    tau = pdef.fate_threshold if pdef.fate_threshold is not None else 1
    return dict(
        lifecycle=build_lifecycle(pdef),                               # ISSUE-301
        trackers=[FateTracker(scope=_scope, judge="selected",
                              hit="clear", miss="accumulate",
                                keys=("fate_points", "losses", "lost_rotating"))],
        modifiers=[SelectedModifier(_scope, tau=tau)],
        # `fate_points_init` 走 counters；2026-10-27 起 targeted 族不再有 `guaranteed`
        # （官方定轨机制只有命定值；`create_behavior` 对 `targeted*` + `guaranteed_init` 抛 ConfigError）。
        # 2026-10-27：targeted 族不再有 guaranteed（官方定轨只有命定值）；create_behavior 对
        # `targeted*` + `guaranteed_init` 直接抛 ConfigError。
        counters={"fate_points": pdef.fate_points_init},
    )


def _preset_targeted_soft(pdef):
    """定向保底（定轨）+ 软保底——`_preset_targeted` 的 Tracker 加软计数与载体。

    两个计数同命名空间但不同键：软计数是 `counter`（旧 mixin 的 `X.counter`），
    命定值是 `fate_points`。`modifiers` 顺序同其余两个 `_soft` 类型。
    """
    _scope = _norm_scope(pdef)
    tau = pdef.fate_threshold if pdef.fate_threshold is not None else 1
    deltas = _soft_deltas_of(pdef)                                     # M6（ISSUE-001）
    return dict(
        lifecycle=build_lifecycle(pdef),                               # ISSUE-301
        trackers=[
            FateTracker(scope=_scope, judge="selected",
                        hit="clear", miss="accumulate",
                        keys=("fate_points", "losses", "lost_rotating")),
            CounterTracker(scope=_scope, reset_on=(pdef.reset or _scope),
                           init=pdef.counter_init),
            NamespaceTracker(namespace=f'{pdef.name}_soft'),           # ISSUE-407
        ],
        modifiers=[SoftModifier(_scope, deltas=deltas),
                   SelectedModifier(_scope, tau=tau)],
        # 2026-10-27：targeted 族不再有 guaranteed（官方定轨只有命定值）；create_behavior 对
        # `targeted*` + `guaranteed_init` 直接抛 ConfigError。
        counters={"counter": pdef.counter_init,
                  "fate_points": pdef.fate_points_init},
    )



# ── P64 S6a：G1 反向轮换 preset（1 类，§3.3）──
#
# 本类是**新增机制**（旧实现无对应类），故不进等价性装置的比对面（§3.3 首段：
# G1 为独立 type，无旧类可对拍）；其验收面是 §六 的语义断言
# 「出 UP → 下一次 SSR 必非 UP；出非 UP → 恢复基础比例」与三条类型注册断言。

def _preset_rotating_inverse(pdef):
    """反向轮换保底（**通用机制补充，不对应任何游戏**）——出 UP 后下一次 SSR 必非 UP。

    **定位（2026-10-27 用户裁定）**：本类型是合理机制的补充，**不对应任何游戏的官方实现**，
    不作为任何游戏的配置推荐。它此前被误登记为幻塔 G1「连中必歪」的实现；查证后该游戏
    该机制无官方信源，本类与其解绑（幻塔 G1 维持未覆盖缺口，见手册 §5.4 / §21）。
    本类的「连 1 次」语义同样无游戏信源，仅为机制库的通用能力。

    与 `_preset_rotating` 是**对偶**：`RotatingModifier` 把非 featured 的概率搬给
    featured，本类经 `NonFeaturedModifier` 反向搬运（A / Q 互换，见 §3.1.2 机制表
    第 5 行）。条件同样内联在 Modifier 的 `apply` 开头，标志为 `forced_loss`。

    三条与母类型一致的纪律（同 §3.2 事件驱动族）：

    ① **不写 `target=`**（ISSUE-403 / 裁决 7B）：本族一律不消费 `PityDef.target_featured`。
    ② **`flags` 的 `forced_loss` 初值恒 `False`，且该行按 truthy 规则是 no-op**
       （AUDIT-BREAK-3：`Pity.__init__` 仅写入 truthy 值）。保留它是为了记明
       「本键的初值不由任何 `PityDef` 字段供给」，与 `_preset_rotating` 的
       `guaranteed_init` 形成对照；缺键与 `False` 在读取侧同值（`view.get` 落 None）。
    ③ **无 `NamespaceTracker`**：本类不是 `_soft` 后缀型，不声明 `X_soft` 命名空间。
    """
    _scope = _norm_scope(pdef)
    return dict(
        lifecycle=build_lifecycle(pdef),                               # ISSUE-301
        trackers=[FlagTracker(scope=_scope, judge="featured",
                              hit="set", miss="clear", flag="forced_loss")],
        modifiers=[NonFeaturedModifier(_scope)],
        flags={"forced_loss": False},
    )

# ── P60 新增 → P55 更新：保底类型注册表（对齐 STRATEGY_REGISTRY） ──

BEHAVIOR_REGISTRY: Dict[str, dict] = {
    # ══ P55：counter 驱动型（4 种） ══
    # ── P64 S4-2：本组四条已 preset 化 ──
    # `class` 置 `None` 与 `preset` 赋值**按条目原子地**完成（GATE-3 定稿）：
    # 条目既无 `preset` 又无 `class` 时导入期的 `_validate_registry()` 即失败，
    # 故两者不得跨 commit 拆开（§3.2 首段 / §七 S4-1 的落地时序）。
    # `params` / `ui_params` 保留，它们是 GUI 控件声明面，与本键集契约无关
    # （`_PITY_TYPE_KEYS` 才是 TOML 键契约，S4c）。
    "soft_interval": {
        "class": None,
        "preset": _preset_soft_step,
        "display_name": "区间软保底",
        "default_scope": "ssr",
        "params": {
            "start": {"type": "int", "display_name": "起始抽数", "default": 80, "min": 1},
            "end":   {"type": "int", "display_name": "结束抽数", "default": 90, "min": 1},
            "func":  {"type": "str", "display_name": "爬升函数", "default": "linear",
                       "options": ["linear"]},
        },
        "ui_params": ["start", "end"],
    },
    "soft_additive": {
        "class": None,
        "preset": _preset_soft_step,
        "display_name": "累加软保底",
        "default_scope": "ssr",
        "params": {
            "start":     {"type": "int",   "display_name": "起始抽数",   "default": 74,  "min": 1},
            "increment": {"type": "float", "display_name": "每抽增量(%)", "default": 6.0, "min": 0.1},
        },
        "ui_params": ["start", "increment"],
    },
    "soft_step": {
        "class": None,
        "preset": _preset_soft_step,
        "display_name": "分段软保底",
        "default_scope": "ssr",
        "params": {
            "deltas": {"type": "deltas", "display_name": "RLE 分段表", "default": ((73, 0.0), (17, 5.88))},
        },
        "ui_params": ["deltas"],
    },
    "hard": {
        "class": None,
        "preset": _preset_hard,
        "display_name": "硬保底",
        "default_scope": "ssr",
        "params": {
            "threshold": {"type": "int", "display_name": "保底抽数", "default": 90, "min": 1},
        },
        "ui_params": ["threshold"],
    },
    # ── P64 S9-3：G3 硬保底·排除已获得（2 条，§3.10.4 的双实现）──
    # 两条除 `on_all_owned` 取值外**完全同构**（trackers / lifecycle / counters /
    # 条件极性 / F 语义全部共享）。**形态写进 type key 与 `display_name`**（TOML
    # 与 GUI 下拉里自解释，两条不得同名），**不是配置键**：`PityDef` 无
    # `on_all_owned` 字段，形态由 type 本身决定、preset 各自硬编码（理由见 §3.10.4
    # 末段「双实现的形态选择」）。`threshold` 默认 **50**（与机制一致，`hard` 为 90）。
    "hard_exclude_owned_skip": {
        "class": None,
        "preset": _preset_hard_exclude_owned_skip,
        "display_name": "硬保底·排除已获得（全拥有时保底不触发）",
        "default_scope": "ssr",
        "params": {
            "threshold": {"type": "int", "display_name": "保底抽数", "default": 50, "min": 1},
        },
        "ui_params": ["threshold"],
    },
    "hard_exclude_owned_any": {
        "class": None,
        "preset": _preset_hard_exclude_owned_any,
        "display_name": "硬保底·排除已获得（全拥有时仍给一件 UP）",
        "default_scope": "ssr",
        "params": {
            "threshold": {"type": "int", "display_name": "保底抽数", "default": 50, "min": 1},
        },
        "ui_params": ["threshold"],
    },
    # ══ P56：事件驱动型（6 种）+ P64 S6a 的 G1（1 种） ══
    # ── P64 S4-3：P56 六条已 preset 化（与 S4-2 的四条同形态、同原子性纪律：
    #    `class` 置 `None` 与 `preset` 赋值必须同一条目内同时成立）──
    #
    # **书写顺序 = GUI 下拉顺序（S6a，ISSUE-929）**：本字典是字面量（Python 3.7+
    # 保序），GUI 的 `_PITY_TYPES` 自 S6a 起由它生成，故顺序在此处即用户可见顺序。
    # 顺序本身**无引擎语义**（`_resolve_order` 走 `_BTYPE_ORDER`，与字典序无关），
    # 仅 `_validate_registry` 自检与 `create_behavior` 按键查表消费本字典。
    "rotating": {
        "class": None,
        "preset": _preset_rotating,
        "display_name": "轮换保底",
        "default_scope": "ssr",
        "params": {},
    },
    # ── P64 S6a：G1 反向轮换（§3.3）──
    # `params` 为空：本类型无类型专用 `PityDef` 字段（`forced_loss` 是 preset 内部
    # 标志，无对应初值字段）。故 `_PITY_TYPE_KEYS` 的键集同 `rotating`（仅通用键）。
    "rotating_inverse": {
        "class": None,
        "preset": _preset_rotating_inverse,
        "display_name": "反向轮换保底（连中必歪）",
        "default_scope": "ssr",
        "params": {},
    },
    "rotating_soft": {
        "class": None,
        "preset": _preset_rotating_soft,
        "display_name": "轮换+软保底",
        "default_scope": "ssr",
        "params": {
            "start":     {"type": "int",   "display_name": "起始抽数",   "default": 74,  "min": 1},
            "increment": {"type": "float", "display_name": "每抽增量(%)", "default": 6.0, "min": 0.1},
        },
    },
    "rotating_cr": {
        "class": None,
        "preset": _preset_rotating_cr,
        "display_name": "轮换+捕获明光",
        "default_scope": "ssr",
        "params": {
            "cr_counter_threshold": {"type": "int",   "display_name": "CR 计数器阈值", "default": 3,  "min": 1},
            "cr_base_rate":         {"type": "float", "display_name": "基础触发率(0-1 分数)", "default": 0.018, "min": 0.0, "max": 1.0, "decimals": 3},
        },
    },
    "rotating_cr_soft": {
        "class": None,
        "preset": _preset_rotating_cr_soft,
        "display_name": "轮换+捕获明光+软保底",
        "default_scope": "ssr",
        "params": {
            "cr_counter_threshold": {"type": "int",   "display_name": "CR 计数器阈值", "default": 3,  "min": 1},
            "cr_base_rate":         {"type": "float", "display_name": "基础触发率(0-1 分数)", "default": 0.018, "min": 0.0, "max": 1.0, "decimals": 3},
            "start":                {"type": "int",   "display_name": "起始抽数",      "default": 50, "min": 1},
            "increment":            {"type": "float", "display_name": "每抽增量(%)",    "default": 5.0, "min": 0.1},
        },
    },
    "targeted": {
        "class": None,
        "preset": _preset_targeted,
        "display_name": "定轨保底",
        "default_scope": "ssr",
        "params": {
            "fate_threshold":         {"type": "int",   "display_name": "命定值阈值",     "default": 1,    "min": 0},
            "switch_allowed":         {"type": "bool",  "display_name": "允许中途切换",   "default": True},
            "switch_resets_progress": {"type": "bool",  "display_name": "切换后清零进度", "default": True},
        },
    },
    "targeted_soft": {
        "class": None,
        "preset": _preset_targeted_soft,
        "display_name": "定轨+软保底",
        "default_scope": "ssr",
        "params": {
            "fate_threshold":         {"type": "int",   "display_name": "命定值阈值",     "default": 2,    "min": 0},
            "switch_allowed":         {"type": "bool",  "display_name": "允许中途切换",   "default": True},
            "switch_resets_progress": {"type": "bool",  "display_name": "切换后清零进度", "default": True},
            "start":                  {"type": "int",   "display_name": "起始抽数",      "default": 50, "min": 1},
            "increment":              {"type": "float", "display_name": "每抽增量(%)",    "default": 5.0, "min": 0.1},
        },
    },
}


def _normalize_dist(dist):
    """入口归一化（2026-10-28，第三道 debug）：Σ<=0 原样返回，否则按总和缩放。"""
    if not dist:
        return dist
    _total = sum(dist.values())
    if _total <= 0 or abs(_total - 1.0) <= 1e-12:
        return dist
    return {k: v / _total for k, v in dist.items()}


def _validate_registry():
    """BEHAVIOR_REGISTRY 自检：**每条目一律判 `preset` 可调用**（GATE-3 收口定稿）。

    **P64 S4-3 收口（GATE-3）**：S4-1 的过渡判据（「条目含 `preset` 键则判其可调用；
    无 `preset` 键则沿用旧判据 `PityBehavior` 子类」）已删除——S4-2 / S4-3 落地后
    10 条目一律为 `class: None` + 可调用 `preset`，旧判据的对象已不存在。
    `ISSUE-015` 的「`class` 一律置 `None`」在本步终局达成（其断言在
    `tests/core/test_pity_registry_schema.py` 的 S4-3 段）。

    导入期仍**只做 `callable()` 判定**，**既不调用 preset、也不校验其返回键集**
    （ISSUE-405）：① 本函数形参表为空，手上**没有 `PityDef` 实例**可传给
    `preset(pdef)`；② 导入期真调用会把 preset 体内的运行期错误（Modifier 构造签名
    不符致 `TypeError`）从「`PityEngine` 构造期可见」升级为**整包
    `import gacha_simulator.core` 失败**。preset 返回 dict 的键集校验（未知键查多 /
    `lifecycle` 必需键查漏）一律在**运行期**由 `create_behavior` 承担
    （§3.2 AUDIT-BREAK-3）。

    **缺 `preset` 键**（或值不可调用）即抛——`.get()` 而非 `[]`：手工构造的畸形条目
    （无该键）与显式置 `None` 的条目在本判据下等价，报错形态唯一。

    在模块导入时自动执行一次——类型错误在导入阶段立即暴露。
    """
    for btype, entry in BEHAVIOR_REGISTRY.items():
        preset = entry.get("preset")
        if not callable(preset):
            raise TypeError(
                f"BEHAVIOR_REGISTRY['{btype}'].preset={preset!r}: "
                f"必须为可调用的 preset 工厂函数"
            )


_validate_registry()


# ══════════════════════════════════════════════════════════════════
# P64 S3-1：StateView 薄版（§3.10.3）+ 统一 Pity 骨架（§3.1.4）
# ══════════════════════════════════════════════════════════════════

_MISSING = object()


class StateView:
    """限定在单个保底命名空间内的只读视图（§3.10.3；**S3 落薄版 / S9 收紧**）。

    **不得在构造期缓存命名空间 dict**（ISSUE-004）：`PityState.data` 是惰性创建的
    ——构造期 `data.get(name, {})` 若该命名空间尚不存在（`depends_on` 依赖方在构造
    期不写 `_active`），会拿到一个与 state 脱联的空 dict，此后引擎 `state.set` 新建
    的命名空间与该 view 无关，所有读取恒返回 default 且不报错。故 `get()` 每次现取；
    配合 `Pity._rebind_state` 重建 view（§3.1.4），worker 内同一 engine 连跑 N 场
    模拟时每场读到的都是当场的账本。

    **S9-1（2026-10-14）事实确认**：本薄版**已是 S9 定稿的可读面**——`get` 只取
    `data[self._name]`，读他人命名空间的键自始返回 `default`（跨保底读在架构上
    关闭）。故原稿「S9 才切断 `name` 之外的读取、收紧只改可读面、不改签名」与代码
    事实不符：本类本体在 S9-1 **无代码增量**，S9-1 的实质是「`view` 形参确为本类」
    的接线确认、`ctx.state` 通道的存量读取迁移（§3.10.3 的三处）与验收面。
    """

    def __init__(self, state: 'PityState', name: str, overrides=None):
        self._state = state
        self._name = name
        # 2026-10-28（查询下一抽语义，审查修订版）：覆盖值按 (namespace, key) 构造，
        # 只影响本 view 自己的命名空间——裸键会同时注入 X_soft 等零件 view，
        # 破坏「view 只暴露自身命名空间」的声明面。
        self._overrides = overrides or {}

    def get(self, key, default=None):
        _ov = self._overrides.get((self._name, key), _MISSING)
        if _ov is not _MISSING:
            return _ov
        return self._state.data.get(self._name, {}).get(key, default)


class Pity(PityBehavior):
    """统一保底骨架（§3.1.4）——Tracker + Modifier + Lifecycle 三元组。

    **不继承 `CounterBasedBehavior`**：三个分类标志由 `btype` 自行推导（ISSUE-001），
    故 `_SOFT_TYPES` / `_HARD_TYPES` / `_EVENT_DRIVEN_TYPES` 走 `pity_primitives`
    的模块级常量裸名引用（ISSUE-024）。写死 `is_event_driven` 会让
    `_validate_behaviors` 的规则 2/3/4 全部落到「事件驱动型」分支——soft 组合由
    「通过」变 `ConfigError`、`rotating` + `hard` 同 scope 被拒、规则 2 静默失效。

    构造期顺序（**不可颠倒**，ISSUE-202 / ISSUE-407）：

    1. 收集零件声明的命名空间（`trackers` / `modifiers` / `lifecycle` 的 `namespace`
       属性去 `None`）；
    2. 汇总三族声明键集 `_declared_keys`（S10-2 / S11 的唯一输入）并跑同层的两条
       构造期校验（§3.12.2 的 S10-2 组合判据 + §3.10.2 的 `uses_sim` 注解校验：非法
       组合 / 未知源名抛 `ConfigError`，均先于任何 state 写入）；
    3. `Lifecycle.initialize(state, name, namespaces)`——写初始 `_active`。**须先于
       `_view` 创建**：`initialize` 只写 state、不依赖 view；
    4. 建默认 view（`self._name`）与零件命名空间 view（`self._ns_views`）；
    5. 按 truthy 规则消费 `flags` / `counters`（AUDIT-BREAK-3）；写入点须在
       `initialize` 之后——`_active` 归 Lifecycle，不在此列。

    本块（S3-1）只要求骨架**可独立构造并验收**；接入 `PityEngine` / preset 是 S4 的事。
    """

    def __init__(self, *, name, state, scope, btype,
                 trackers: List[Tracker],
                 modifiers: List[Modifier],
                 lifecycle: Lifecycle = AlwaysActive(),
                 priority: int = 0,
                 pools: tuple = ('*',),
                 flags: Optional[dict] = None,
                 counters: Optional[dict] = None):
        self._name = name
        self._state = state
        # `scope` 必须是**已归一化的小写值**（ISSUE-503）——归一化由 `create_behavior`
        # / preset 侧完成，本骨架**不做二次归一化**（否则 `Pity._scope` 与零件
        # `_scope` 会再次分叉）。
        self._scope = scope
        self._btype = btype
        self._priority = priority
        # ISSUE-019：`_pools` 由 `PityDef.pools` 注入，`PityEngine._build_activation_graph`
        # 的池交集校验据此恢复语义（§3.12.2）——S1a 至 S2a-2 期间该警告对每条
        # `depends_on` 恒真触发，属已登记的过渡态。
        self._pools = pools
        self._trackers = trackers
        self._modifiers = modifiers
        self._lifecycle = lifecycle

        # ISSUE-001：三个分类标志由 btype 推导，与 CounterBasedBehavior.__init__ 同源。
        self.is_soft = btype in _SOFT_TYPES
        self.is_hard = btype in _HARD_TYPES
        self.is_event_driven = btype in _EVENT_DRIVEN_TYPES

        # ISSUE-407：先收集零件声明的命名空间（去 None），再调 initialize——
        # Lifecycle 需要知道「本保底声明了哪些命名空间」才能把 `_active` 写进 `X_soft`。
        self._namespaces = tuple(sorted(
            {getattr(_p, 'namespace', None)
             for _p in (*trackers, *modifiers, lifecycle)} - {None}))

        # ISSUE-501：三族声明键集的**汇总点**（S10-2 的两条构造期判据与 S11 状态层
        # checker 的唯一输入）。三族一律暴露只读成员 `state_keys()`（由构造形参决定、
        # 不依赖 state），故此处无守卫直调；缺该方法即首次构造 `AttributeError`。
        # 三者分开存，因为判据口径不同：判据 1 查 `'trackers'` 内的重复，判据 2 以
        # `trackers ∪ lifecycle` 为「存在」的并集（`'modifiers'` 只作被查方）。
        self._declared_keys = {
            'trackers': tuple(k for _p in trackers for k in _p.state_keys()),
            'modifiers': tuple(k for _p in modifiers for k in _p.state_keys()),
            'lifecycle': tuple(lifecycle.state_keys()),
        }

        # 2026-10-15（`reset = "on_effective"`）：本抽「是否真的改动了分布」的账本
        # 开关。判据取**声明面**（`_effective` 是否在 Tracker 的声明键集内）而非遍历
        # 零件的私有形参：`CounterTracker` 在 `reset_on='on_effective'` 时把它纳入
        # `state_keys()`（`pity_tracker.py`），故「声明了该键」即「本保底需要记账」。
        # 这样骨架不读零件的私有属性、不新增配置面，且**不配该取值的保底不写该键**
        # （其它保底的 `PityState` 逐键不变，快照口径不受影响）。
        self._tracks_effective = _EFFECTIVE_KEY in self._declared_keys['trackers']

        # S10-2（§3.12.2）：两条合法组合判据的**检查点**。数据是 per-Pity 的
        # （`_declared_keys` 由本保底三族给出），无需引擎上下文，故落在本构造器。
        # 位置须在 `Lifecycle.initialize` **之前**：非法组合在此抛 `ConfigError`，
        # 不留半写的 state（`initialize` 与 `flags` / `counters` 消费都会写 state）。
        _check_declared_keys(self._declared_keys, name)

        # P64 S9-2（§3.10.2）：`uses_sim` 注解的构造期校验：与上一条同层、同在
        # 任何 state 写入之前。注解不参与门控，故这里只查名字是否在已知源集合内。
        _check_uses_sim(modifiers, name)

        # ISSUE-202 / ISSUE-407：构造期写入初始 `_active` 的**唯一归属方法**。漏掉即
        # 非 `depends_on` 保底 `_active` 恒 False、`before_draw` / `after_draw` 首行
        # 双双早退，全部计数型保底静默失效。
        self._lifecycle.initialize(state, name, self._namespaces)

        # ISSUE-004：默认 view——随 state 重建，见 `_rebind_state`。
        self._view = StateView(state, name)
        # ISSUE-407：零件命名空间 view（keyed by namespace）。调用零件时经
        # `self._view_for(part)` 取值，**不得写死 `self._view`**，否则 `X_soft` 的
        # 读取全落默认命名空间。
        self._ns_views = {_ns: StateView(state, _ns) for _ns in self._namespaces}

        # AUDIT-BREAK-3：preset 返回 dict 的 `flags` / `counters` 两键的消费者。
        # 写入规则与 §3.1.1 的 L4 键集语义一致——**仅 truthy 才预建键**（对齐
        # `_build_pity_state_init` 的 `if cv:`），故与引擎侧的 `env.pity_state_init`
        # 快照幂等同值，不引入第二套初值口径。
        for _k, _v in (flags or {}).items():
            if _v:
                state.set(name, _k, _v)
        for _k, _v in (counters or {}).items():
            if _v:
                state.set(name, _k, _v)

    # ── P75：`_rebind_state`——三族统一实现 ──

    def _rebind_state(self, state: 'PityState') -> None:
        """把三族的 Counter / Flag / view 全部重绑到 per-call `state`（纯重定向）。

        `PityEngine._rebind_state` 经 `hasattr(bh, '_rebind_state')` 对其**无守卫**
        调用（P75 纪律），故本方法必须存在且覆盖三族：Tracker / Modifier 两族
        `rebind(state, name)` 两实参；Lifecycle `rebind(state, name, namespaces)`
        **三实参**（ISSUE-917：与 `initialize` 实参面对称，漏传即 `X_soft` 的
        `_active` Flag 跨场不重绑、仍指上一场 state）。
        """
        self._state = state
        for tr in self._trackers:
            tr.rebind(state, self._name)
        for mod in self._modifiers:
            mod.rebind(state, self._name)
        self._lifecycle.rebind(state, self._name, self._namespaces)
        # ISSUE-004：view 必须随 state 重建。worker 内同一 engine 被 N 次模拟复用，
        # 跨模拟隔离唯一靠 rebind；view 若只在构造期建一次，第 2..N 场读的仍是旧账本。
        self._view = StateView(state, self._name)
        # ISSUE-407：零件命名空间 view **同批重建**（否则与 ISSUE-004 同一失效模式）。
        self._ns_views = {_ns: StateView(state, _ns) for _ns in self._namespaces}

    def _view_for(self, part, overrides=None):
        """零件级 view 取值（ISSUE-407）：声明了 `namespace` 的零件拿它自己的 view，
        其余拿默认 view。**遍历 `trackers` / `modifiers` 时一律经本方法，不得写死
        `self._view`。**

        `overrides` 非空时返回**临时视图**（查询推演用；不写 state、不污染持久 view）。

        注意：Tracker 的 `advance` / `prepare` / `commit` / `did_reset` 形参是**原始
        `state`**（§3.1.1 协议表），故本方法只用于 Modifier 的 `view` 形参。
        """
        if overrides:
            _ns = getattr(part, 'namespace', None)
            return StateView(self._state, _ns or self._name, overrides)
        return self._ns_views.get(getattr(part, 'namespace', None)) or self._view

    # ── N1 相位：before_draw ──

    def before_draw(self, ctx: 'PityContext', readonly: bool = False,
                   overrides=None) -> Dict[str, float]:
        """`is_active` 早退 → `advance` 循环 → **`prepare` 循环** → Modifier 链。

        `prepare` 相位（2026-10-10，裁决 6B′）位于 `advance` 之后、本保底 Modifier
        链**之前**，**并透传 `readonly`**：`StreakTracker` 在此掷骰，`readonly=True`
        时早退不掷——策略层每次概率查询都会经 `PityEngine.before_draw` 走到本相位，
        漏透传即每次查询都掷骰、全局随机流整体错位（§3.1.1 的 N1 相位表）。

        **Modifier 链是卡级增量管道（S8，D20 + §3.9.2）**：`ctx.current` 与各
        `compute_delta()` 的 A / Q 两列同为卡级键空间；每个 Modifier 在前一个的输出上
        操作，非短路，`_apply_delta` 逐项归一化。

        **只读查询标记（§3.9.6 的「处置（两期）②」，M2 落实）**：本方法是 `readonly`
        实参的唯一入口，故在首行把它写进 `ctx.readonly`（**先于 `is_active` 早退**：
        早退路径不跑 Modifier，但把标记写全可免去「有的分支写了、有的没写」两套
        语义）。`PityEngine.get_probabilities` 以 `readonly=True` 走本方法，Modifier
        据此复刻「查询不体现 CR 拦截」的旧语义（消费方当前一处：`RotatingModifier`
        的 `extra_flag` 抑制）。

        **增量层校验的调用点（S8-6 接线，§3.13 增量行）**：`ctx.invariants` 非 `None`
        时，每个 Modifier 的增量在**作用到分布之前**经 `check_delta(pool_id, out, d)`
        判一遍（`p + δ ≥ 0`；δ 在 `p` 的支撑上不全为 0）。**三条候选的裁决（S8-6）**：
        计划 §3.13 与 S8-6 原写「调用点在 `_apply_delta()` 内部」，而该函数已随 S8-1
        迁到叶子层、签名收为 `(dist, d)`，**取不到 `pool_id` 与校验器**，故不可执行。
        候选 ②（把 checker 作为形参传入 `_apply_delta`）要让这个框架级函数多收一个
        `pool_id` 形参（判据的异常信息要它）；候选 ③（在骨架内循环里包一层）与候选 ①
        同源但需另立一个只此一处消费的包装函数。**取候选 ①**：调用点落在骨架内循环
        （`p` 与 `δ` 同时在手、`pool_id` 由 `ctx.draw.pool_id` 可得），校验器经
        `PityContext.invariants` 进骨架。

        **候选 ① 的取舍理由（S8-6 审查收口订正）**：原稿两条论证有误，订正如后。
        其一「唯一通道」不成立：另有两条替代，(i) `Pity` 自持校验器引用、由引擎装配后
        注入；(ii) 给 `Pity.before_draw` 加 keyword-only 形参、由引擎按
        `isinstance(bh, Pity)` 分派。真正的取舍理由是候选 ① **无需分派**：旧类与新骨架
        同在一个 `_behaviors_for_pool` 序列里，按类型分派会把这条分歧写进引擎的调度
        循环；它同时**让校验器随调用走**（不必在装配期回填到每个骨架实例）、**不给
        叶子层加形参**。其二「候选 ② 与 §3.1.6 相抵」是对 §3.1.6 的误引：该节约束的是
        **import 方向**（叶子层不 import 编排层），把鸭子类型对象当形参传入**不产生
        模块依赖**，叶子层的红线仍是「不 import 编排层」这一条，候选 ② 的实际代价只在
        签名多一个 `pool_id`。

        **边界登记（S8-6 审查收口）**：`ctx.invariants` 是**未登记的新耦合面**，零件
        当前零消费（`core/pity_tracker.py` / `core/pity_modifier.py` 中无任何读取），
        **约定零件不得消费它**（零件要判据只能用各自已有的相位钩子）。
        **零开销**：生产传 `invariants=None`，引擎不建实例、`ctx.invariants` 为 `None`
        （每抽一次属性读，不逐 Modifier 重复读）。

        **`_effective` 账本（2026-10-15，`reset = "on_effective"`）**：本方法是该键
        **唯一的写入方与清除方**（`self._tracks_effective` 为真时，见 `__init__`）。

        - **清除**：`is_active` 早退之后、Modifier 链**之前**，把本保底命名空间下的
          该键**删掉**（不是写 `False`：未生效的抽不留键，`PityState` 快照不被污染）。
          位置在早退之后是必须的（早退路径不跑 Modifier 链、本抽无结论可言，且早退
          时 `commit` 也早退、不消费该键）；`readonly=True` 时不清除也不置位（只读
          查询不是抽卡，改状态即污染）。
        - **置位**：Modifier 链内，某零件的 `compute_delta()` 返回**非 `None` 且非
          全零**的增量时写 `True`。判据是「真的改动了分布」，**不是**「触发条件
          成立」（`counter >= τ`）：目标集为空时 `HardModifier` 返 `None`、分布未变，
          该抽不算生效（§3.9.5 的恒等分支）。
        - **为何经 state 而不经形参**：Modifier 在本相位、`CounterTracker.commit` 在
          `after_draw` 相位，两个相位之间没有零件级通道，故账本落在**本保底命名空间**
          （与 `_active` 同族、同命名空间），由 `CounterTracker._reset_condition` 读取。
        """
        ctx.readonly = readonly
        if not self._lifecycle.is_active(self._state, self._name):
            return ctx.current.copy()
        if self._tracks_effective and not readonly:
            # 本抽生效账本的清零点（见上方 docstring 的「`_effective` 账本」段）
            _ns = self._state.data.get(self._name)
            if _ns:
                _ns.pop(_EFFECTIVE_KEY, None)
        for tr in self._trackers:            # N1 首段：计数型先在 before 侧推进
            tr.advance(ctx, self._state, self._name, readonly=readonly)
        for tr in self._trackers:            # N1 中段：抽前需读 state 并消费随机源的零件
            tr.prepare(ctx, self._state, self._name, readonly=readonly)
        out = ctx.current.copy()
        checker = ctx.invariants               # 增量层校验器（None = 未接线，生产默认）
        for mod in self._modifiers:
            # ISSUE-407 / ISSUE-505：按零件命名空间取 view，**不得写死 `self._view`**
            # （声明了 `namespace` 的零件必须读到自己的命名空间）。
            d = mod.compute_delta(self._view_for(mod, overrides), out, ctx)
            if d is not None:
                if checker is not None:
                    # 增量层：判在「p 与 δ 同时在手、尚未归一化」处（§3.13）。
                    checker.check_delta(ctx.draw.pool_id, out, d)
                if (self._tracks_effective and not readonly
                        and any(v != 0 for v in d.values())):
                    self._state.set(self._name, _EFFECTIVE_KEY, True)
                out = _apply_delta(out, d)   # (out + d) / Σ(out + d)
        return out

    # ── M4 / 退役：after_draw ──

    def after_draw(self, ctx: 'PityContext') -> None:
        """`is_active` 早退 → `did_fire` → 退役判定（**五实参**，2026-10-26：`fired` + `dropped`）→ 退役 → `commit`。

        `fired = self.did_fire(ctx)` 必须在退役判定**之前**取值（ISSUE-402）：
        `should_deactivate` 的第四实参是「本次抽卡是否让本保底回到初始状态」，由
        `any(tr.did_reset(...))` 给出——Lifecycle 自身拿不到该判据（`LifecycleConfig`
        只有 `retire_on_scope_draw` / `depends_on`，无 `scope` / `reset`，而「命中」
        的定义依赖后者）。三实参调用有两种失败形态：① 按四参协议实现 → 每次抽卡
        `TypeError`；② 迁就三参 → `triggers` 退化为「激活后的**抽数**」，
        `max_triggers=2` 在第 2 抽即退役，与「触发 N 次后退役」相反。

        **退役先于 `commit`**（ISSUE-018）：旧实现在 `_on_reset()` 返回 True 时提前
        return、跳过 `counter().reset()`。若写成「先 commit 后 deactivate」，counter
        会被无条件归零，与 N1 例外断言相悖。`did_reset` 只看本次 `ctx.draw`
        （§3.1.1 M4 统一语义），与 `commit` 的先后无关，故先取值是安全的。
        """
        if not self._lifecycle.is_active(self._state, self._name):
            return
        fired = self.did_fire(ctx)
        dropped = self.did_drop(ctx)
        retire = self._lifecycle.should_deactivate(
            ctx, self._state, self._name, fired, dropped)
        if retire:
            self._lifecycle.deactivate(self._state, self._name)
        # 2026-11-02（用户裁决 1A）：只在「本抽出了 scope 卡（`dropped`）触发退役」时
        # 跳过重置；因触发次数用尽退役时照常归零，否则 `did_reset`（事件）说重置了、
        # counter（状态）却停在原值，事件与状态不一致。
        skip_reset = (retire and dropped
                      and self._lifecycle.retire_on_scope_draw)
        for tr in self._trackers:            # N1 末段：此处只落重置/翻转/累积
            tr.commit(ctx, self._state, self._name, skip_reset=skip_reset)

    def did_fire(self, ctx: 'PityContext') -> bool:
        """M4：统一为「本次抽卡是否让本保底回到初始状态」（§3.1.1 M4 表）。"""
        return any(tr.did_reset(ctx, self._state, self._name)
                   for tr in self._trackers)

    def did_drop(self, ctx: 'PityContext') -> bool:
        """本抽是否出了 `scope` 稀有度的卡（退役判据，2026-10-26 / 2.15）。

        与 `did_fire` 分开：`did_fire` 是「重置判据」（随 `reset` 取值漂移，
        `on_effective` 下是「保底是否生效」；`never` 下恒 False），而
        `retire_on_scope_draw` 要的是「提前出货」。两者共用会把「保底生效」
        误读为「提前出货」。本判据不看 `reset`。
        """
        return ctx.draw.reward_rarity == self._scope


def create_behavior(pdef, state: 'PityState', **extra) -> 'PityBehavior':
    """工厂函数——从 PityDef（P55 扁平化字段）构造 behavior 实例。

    **P64 S4-1 单路径**：registry 条目含 `preset` 键则走 **preset 分支**（按名取键
    构造统一骨架 `Pity`，§3.2）；GATE-5 末条（2026-10-26）已删除旧类兼容分支。

    参数直接从 dataclass 字段读取；软保底语法糖（soft_start/soft_end/soft_increment）
    经 `_soft_deltas_of(pdef)` 展开为 deltas（preset 分支；旧类分支已删）。
    """
    # 2026-11-02（复核 5.29-4 #2）：直构路径的 btype 大小写归一。
    # TOML 路径在 config_toml.py 已小写化，直构路径此前 `btype='HARD'` 会抛
    # `KeyError`（而非 `ConfigError`），与 `scope` 的 `_norm_scope` 口径不一致。
    _btype = pdef.btype.lower() if isinstance(pdef.btype, str) else pdef.btype
    # 2026-11-03（终审复查）：直构路径的 soft_additive 增量校验，与 TOML 层
    # config_toml.py 的同款硬拒对齐。此前只有 TOML 层拒，直构 PityDef 仍接受
    # increment=0/-5 并静默恒等（软保底失效且无提示）。
    if _btype == 'soft_additive':
        _inc = getattr(pdef, 'soft_increment', None)
        if _inc is None or _inc <= 0:
            from .config_store import ConfigError
            raise ConfigError(
                f"保底 '{pdef.name}'：type='soft_additive' 的 increment "
                f"({_inc}) 必须为正数；零/负/缺省会软保底静默失效")


    if _btype not in BEHAVIOR_REGISTRY:
        from .config_store import ConfigError
        raise ConfigError(
            f"未知的保底类型 {pdef.btype!r}（已按小写归一为 {_btype!r}）")
    entry = BEHAVIOR_REGISTRY[_btype]

    # scope：优先取 PityDef.scope（用户配置），回退 registry 的 default_scope。
    # 2026-09-16 修正：此前只读 registry，PityDef.scope 被静默忽略，
    # 导致跨稀有度保底无法配置。P55 前的旧格式无 scope 字段，
    # getattr 返回 None 时自然回退。
    # P64 S4-2：本式与 preset 侧取同一个归一化点 `_norm_scope`（ISSUE-503），
    # 两处各写一份 `.lower()` 时，任何一处漏改都会让 `Pity._scope`（小写）与
    # 零件 `_scope`（原值）分叉，`ctx.draw.scope_cards.get('SSR', ())` 取空、
    # 该保底静默恒等且不报错。
    _default_scope = entry.get("default_scope", "ssr")
    scope = _norm_scope(pdef, _default_scope)


    # ══ 2026-10-15（用户裁定）：`reset = "on_effective"` 的类型级硬拒 ══
    # 该取值的判据是「本抽该保底真的改动了分布」（`compute_delta()` 返回非 `None`
    # 且非全零），它只在**阈值触发型**上成立：`hard` 与两条 G3 在 `counter >= τ`
    # 时一次性把目标组搬空（触发与否是二值的、可判的）。
    # `soft_*` 是渐进爬升（每抽都有非零增量，「生效」退化为恒真，与 `'never'`
    # 无异）；`rotating*` / `targeted*` 由标记翻转承载（触发不产生「分布被改动」
    # 这一事件，其增量由命定值/标记决定，与「本次是否触发」不同源；targeted 自 2026-10-27
    # 起不再有 `guaranteed`（官方定轨只有命定值），仍不满足该判据）。
    # 故仍取**类型级硬拒，不静默忽略**（静默忽略会让配置者写的字面语义与运行语义
    # 分叉且无信号）。本项与 `target_featured` 无关：后者已于 2026-10-26 改为支持。
    # 落点同样定在**本函数**（§3.2.1 落地面 ①）：等价性 harness 与直构 `PityDef`
    # 的路径绕过 TOML 层，防线须盖住构造入口。
    if getattr(pdef, 'reset', None) == 'on_effective' and pdef.btype not in _HARD_TYPES:
        from .config_store import ConfigError
        raise ConfigError(
            f"保底 '{pdef.name}'（type='{pdef.btype}'）不支持 reset='on_effective'："
            f"该取值仅对阈值触发型生效（{'/'.join(sorted(_HARD_TYPES))}），"
            f"判据是「本抽真的改动了分布」（`compute_delta()` 非 None 且非全零）；"
            f"soft 族的增量每抽非零（「生效」恒真，与 reset='never' 无异），"
            f"事件驱动族的触发由标记翻转承载（不产生该判据）。"
            f"需要「出该稀有度即重置」用 reset='' 或 reset='{scope}'。"
        )

    # ══ 2026-11-02（用户裁定）：撤销 `targeted + guaranteed_init` 的硬拒 ══
    # 本族不消费 `guaranteed`（preset 不声明该键），但硬拒会让「显式写错」直接抛错、
    # 与 TOML 加载层（接受）和 GUI（静默清 False）三处口径不一。按用户裁定改为
    # **只做文档说明**：该组合不应配置，配置了也不生效（不静默改写用户配置）。
    # 单 UP 场景请改用 `selected_card_init` 指定目标卡。

    # ══ P64 preset 分支（§3.2 AUDIT-BREAK-3；preset 本体随 S4-2 / S4-3 逐条落地）══
    preset = entry.get("preset")
    if preset is not None:
        from .config_store import ConfigError
        built = preset(pdef)
        # 两道**互补**校验，**不得合并成一道**：前者查多（未知键）、后者查漏
        # （必需键缺），合并后两类问题互相掩盖。二者都是**运行期**校验：导入期的
        # `_validate_registry()` 只判 `preset` 可调用、不碰键集（ISSUE-405）。
        _unknown = set(built) - {'trackers', 'modifiers', 'lifecycle', 'flags', 'counters'}
        if _unknown:
            raise ConfigError(
                f"preset '{pdef.btype}' 返回未声明键 {sorted(_unknown)}")
        if 'lifecycle' not in built:
            raise ConfigError(
                f"preset '{pdef.btype}' 缺少必需键 'lifecycle'")
        # **按名取键，禁止 `**built` 直展开**：直展开会让未知键在 `Pity(...)` 处抛
        # `TypeError`（键多余）或静默落成死代码（键无人读）。亦**不得传旧类分支的
        # `params` dict**（其中 `target_featured` / `reset` 在骨架无对应形参，见
        # §3.1.4 AUDIT-BREAK-2）。
        # `priority` 走**构造形参**（§3.6 M3 / ISSUE-203）：S4b 已把该字段定义在
        # `PityDef` 上，故此处直取字段，不再用 `getattr` 兜底（S4-2 审查结转项）。
        return Pity(
            name=pdef.name, state=state, scope=scope, btype=pdef.btype,
            priority=pdef.priority,
            pools=tuple(getattr(pdef, 'pools', ('*',))),
            trackers=built['trackers'], modifiers=built['modifiers'],
            lifecycle=built['lifecycle'],
            flags=built.get('flags'), counters=built.get('counters'),
        )

    # ══ preset 缺失兜底（GATE-5 末条后，旧类兼容分支已删除，2026-10-26）══
    # 13 个注册条目一律带 `preset`；`_validate_registry()` 导入期即要求每条目
    # `preset` 可调用，故本分支只可能被运行期注入的畸形条目命中（不留静默路径）。
    raise ValueError(
        f"Behavior type '{pdef.btype}' 尚未实现——注册表条目缺少 preset 工厂。"
    )


# ── P55：behavior 排序与校验 ──

# 排序优先级：counter_soft → counter_hard → event_driven_soft → event_driven_hard
_BTYPE_ORDER = {
    'soft_interval': 0, 'soft_additive': 0, 'soft_step': 0,
    'hard': 1,
    # P64 S9-3：G3 的两条 type 是 counter 驱动型，与 `hard` 同级取 1（§3.10.4 的
    # 「注册面补全」④）。缺键时 `_resolve_order` 的 `.get(btype, 99)` 落到 99，
    # P82 接线后排序键是概率管道顺序的唯一来源，故缺键会静默改序。
    'hard_exclude_owned_skip': 1, 'hard_exclude_owned_any': 1,
    'rotating_soft': 2, 'rotating_cr': 2, 'rotating_cr_soft': 2,
    'rotating': 3, 'targeted': 3, 'targeted_soft': 3,
    'rotating_inverse': 3,   # 通用机制补充（不对应游戏；ISSUE-105，随 S1a 的集合内容同批）
}


def _resolve_order(behaviors, rarity_rank=None):
    """按稀有度层级→priority→type 优先级→name 排序 behavior 列表。

    P55 §3.3：高稀有度先执行（rank 值小→优先级高），同稀有度内
    counter_soft → counter_hard → event_driven_soft → event_driven_hard。
    同优先级按 name 字母序（确定性）。

    **P64 S6b（G5，§1.5 排序键规格）**：`priority` 插在稀有度 rank 之后、
    `_BTYPE_ORDER` 之前，即排序键为 `(rank, -priority, order, name)`。
    方向取「**数值大者先执行**」（故对 priority 取负后交给 sorted 升序），
    依据两条：
      ① 字段名直译即「优先级」，手册 3.4 节把该需求写作「福利保底和常规保底的
         优先级交互」，期望 `hard` 先于 `targeted`，即优先级高者先执行；
      ② 全部 priority 为 0 时 `-0 == 0`，排序结果与接线后的默认序逐位相同，
         故取此方向不引入回归（方向本身不影响「全 0 退化为默认序」这一要求）。
    `getattr(bh, '_priority', 0)` 兜底：GATE-5 末条（2026-10-26）后 `create_behavior`
    只产出 `Pity` 骨架，全部实例都有该属性；保留兜底以兼容测试注入的合成对象。
    """
    if rarity_rank is None:
        rarity_rank = {}
    def _sort_key(bh):
        scope = getattr(bh, '_scope', '')
        rank = rarity_rank.get(scope, 99)
        priority = -getattr(bh, '_priority', 0)
        order = _BTYPE_ORDER.get(getattr(bh, '_btype', ''), 99)
        return (rank, priority, order, getattr(bh, '_name', ''))
    return sorted(behaviors, key=_sort_key)


def _validate_behaviors(behaviors, pool_specs=None):
    """PityEngine 层校验：第二道防线（TOML 解析层为第一道）。

    校验规则：
      1. name 重名 → ValueError（**全局**，与池无关）
      2. 同 scope 两个 hard → ConfigError（互斥，**组内判据**）
      3. 同 scope 两个事件驱动型 → ConfigError（互斥，组内判据）
      4. 同 scope 同 btype 两个 soft → ConfigError（重复配置，组内判据）

    **缺陷 13 修复（2026-10-15，用户裁定）**：规则 2/3/4 的适用域由「全部 behaviors」
    下沉为「**按池分组后的组内**」。缺陷本体：本函数在 `PityEngine.__init__` 里对全部
    behaviors 执行，而**概率管道是池级**的（`_pool_order` 按 `PoolPitySpec.pity_names`
    过滤，池间保底从不共同执行），故两条同 scope 保底只要 `pools` **完全不相交**就
    永不共同执行、不该被判互斥（真实游戏「角色池一个硬保底、武器池一个硬保底」是常态，
    手册 §1.4 的原神旗舰示例正是这个形状）。

    **组的定义与匹配口径**：组的成员取自 `PoolPitySpec.pity_names`（即运行时那份
    「哪个保底绑哪个池」的事实，由 `batch_simulator` / `worst_impact` 按 `PityDef.pools`
    的 `fnmatch` 口径生成），故**判据与运行时同源**、不另写一套匹配。**部分重叠仍互斥**
    （两条保底若存在任何一个共同匹配的池，它们在该池内同时执行）；推论是 `('*',)` 与
    任何具体池都相交，故「默认绑全部池的保底」与「显式绑某池的保底」仍互斥。

    **回退**：`pool_specs` 缺省（`None`）或为空 dict 时退化为**单一全局组**，即既有语义
    （该形态见于直调本函数的单元测试；生产路径恒有池）。

    **不放松**：除规则 2/3/4 的适用域外，其余校验（规则 1 重名、`scope` 白名单、
    键契约）一律不动。
    """
    # ── 规则 1：name 重名（**全局**：`name` 是 `engine.behaviors` 与 `PityState`
    #    命名空间的键，与池绑定无关）──
    seen_names = {}
    for bh in behaviors:
        name = getattr(bh, '_name', id(bh))
        if name in seen_names:
            raise ValueError(
                f"PityEngine._validate_behaviors: 重复的 behavior name '{name}'："
                f"已由 '{seen_names[name].__class__.__name__}' 注册。"
                f"每个 behavior 必须有唯一的 name。"
            )
        seen_names[name] = bh

    # 2026-10-28（A 面行为3）：生成命名空间（`X_soft` 等）不得与任何保底名或其他
    # 生成命名空间碰撞——否则 `Lifecycle.initialize` 会把依赖方的 `_active` 提前写成
    # True，depends_on 被静默绕过（x=rotating_soft + x_soft=hard(depends_on=x) 即触发）。
    _ns_owner = {}
    for bh in behaviors:
        _nm = getattr(bh, '_name', None)
        for _ns in (getattr(bh, '_namespaces', ()) or ()):
            if _ns == _nm:
                continue
            if _ns in seen_names and seen_names[_ns] is not bh:
                raise ValueError(
                    f"PityEngine._validate_behaviors: 保底 '{_nm}' 的生成命名空间 "
                    f"'{_ns}' 与保底 '{_ns}' 重名；请给其中一个保底改名")
            if _ns in _ns_owner and _ns_owner[_ns] is not bh:
                raise ValueError(
                    f"PityEngine._validate_behaviors: 生成命名空间 '{_ns}' 被多个保底占用")
            _ns_owner[_ns] = bh

    # ── 规则 2-4：按池分组的组内判据（缺陷 13）──
    for group in _pool_scoped_groups(behaviors, pool_specs):
        _check_scope_overlap(group)


def _pool_scoped_groups(behaviors, pool_specs):
    """把 behaviors 按「共同执行的池」分组（缺陷 13 的组定义）。

    返回 `List[List[behavior]]`：每个元素是一个池的成员（组内按 `behaviors` 的既有
    顺序排列，故报错消息里「先注册的那条」与排序结果一致）。`pool_specs` 缺省或为空时
    返回「单一全局组」，即既有语义。

    **顺序**：组的成员顺序取 `behaviors` 的传入顺序（`PityEngine` 传的是
    `_resolve_order` 的输出），不用 `spec.pity_names` 的 TOML 顺序，以免同一份配置在
    「报错指向哪一条」上依赖书写顺序。
    """
    if not pool_specs:
        return [list(behaviors)]

    order = {getattr(bh, '_name', None): _i for _i, bh in enumerate(behaviors)}
    groups = []
    for _pool_id, spec in pool_specs.items():
        members = {n for n in (getattr(spec, 'pity_names', None) or ()) if n in order}
        if not members:
            continue
        groups.append([bh for bh in behaviors if getattr(bh, '_name', None) in members])
    return groups


def _check_scope_overlap(group):
    """组内规则 2/3/4（原全局判据，缺陷 13 起按池分组调用）。

    判据本体逐字保留（同 scope 两个 hard / 同 scope 两个事件驱动型 / 同 scope 同 btype
    两个 soft）；`group` 是一个池的成员集（`_pool_scoped_groups` 的产物）。
    """
    from .config_store import ConfigError

    scope_hard = {}
    scope_event = {}
    scope_soft = {}

    for bh in group:
        name = getattr(bh, '_name', id(bh))
        scope = getattr(bh, '_scope', '')
        btype = getattr(bh, '_btype', '')

        if getattr(bh, 'is_hard', False):
            if scope in scope_hard:
                raise ConfigError(
                    f"同 scope '{scope}' 存在两个硬保底："
                    f"'{scope_hard[scope]}' 与 '{name}'"
                    f"（每个稀有度最多一个硬保底）"
                )
            scope_hard[scope] = name
        elif getattr(bh, 'is_event_driven', False):
            if scope in scope_event:
                raise ConfigError(
                    f"同 scope '{scope}' 存在两个事件驱动型保底"
                    f"（每个稀有度最多一个事件驱动型）："
                    f"'{scope_event[scope]}' 与 '{name}'"
                )
            scope_event[scope] = name
        elif getattr(bh, 'is_soft', False):
            key = (scope, btype)
            if key in scope_soft:
                raise ConfigError(
                    f"同 scope '{scope}' 同 type '{btype}' 存在两个软保底："
                    f"'{scope_soft[key]}' 与 '{name}'：请合并或使用不同 type"
                )
            scope_soft[key] = name


#: 判据 2 的**白名单**（§3.12.2）：由零件之外的层写入、**无任何零件声明它**的键。
#: 不留白名单则 `targeted` 族全部合法配置在构造期被判为「引用不存在的键」。
#:
#: **声明与理由都在叶子层**（`core/pity_primitives.py`，S11 审查收口 F3 的下沉）：
#: 本模块与 `core/invariants.py` 都从那里取**同一对象**，故「两处声明 + 逐元素守卫」
#: 的镜像面不复存在；本文件顶部对该常量的 import 即 re-export，既有导入路径
#: （`from gacha_simulator.core.pity import _EXTERNAL_STATE_KEYS`）不变。
#: 白名单的键来历与理由（写入方 / 读取方 / §3.1.1 的 L4 例外 2）见叶子层该常量的段。


def _check_declared_keys(declared_keys, name):
    """S10-2 的两条构造期判据（§3.12.2 第 1 / 第 2 条），与 `_validate_behaviors` 同层。

    **输入是 `Pity._declared_keys`（ISSUE-501）**，即三族 `state_keys()` 的汇总，
    由 §3.1.4 骨架写入。本函数**不自行推断声明集**（那会让 §3.12.1 / §3.12.2 /
    §3.13 三处各有一套口径），只做两条判据的检查本体。

    判据 1（同一状态键被重复声明）：比对 `declared_keys['trackers']` 内的重复。
    两种形态都落在这一条：**两个 Tracker** 声明同一个键（后写者覆盖先写者，
    计数器的归属不再唯一），或**单个 Tracker 的键集内**同一键出现两次
    （声明集与「一个键一个写入方」不再对应）。两者读取侧都只看到一个值、
    **不报错**，故一律在构造期拒收。

    判据 2（Modifier 引用不存在的键）：「存在」的口径 = 该键在 **Tracker ∪
    Lifecycle** 的 `state_keys()` 并集内，另加 `_EXTERNAL_STATE_KEYS` 白名单。
    比对集 = `declared_keys['modifiers']`（各 Modifier **自己**的声明集，§3.14 条件
    内联后读键一律落在这一处，故键名拼错在此处被构造期拦下）。

    **不含 Tracker 自身的读键**：判据 2 的文本只约束 Modifier（§3.12.2），
    而 `FateTracker` 对 `selected_card` 的读取属 §3.1.1 的 L4 例外 2
    （Tracker 允许读「不由自己声明的键」）。

    两处均抛 `ConfigError`（配置错误，与 `_validate_behaviors` 的规则 2/3/4 同类；
    不用 `ValueError`，后者在本库专用于「编程错误」面的重名判定）。
    """
    from .config_store import ConfigError

    # ── 判据 1：同一键被两个 Tracker 声明（§3.12.2 第 1 条）──
    seen: set = set()
    duplicated: List[str] = []
    for key in declared_keys['trackers']:
        if key in seen and key not in duplicated:
            duplicated.append(key)
        seen.add(key)
    if duplicated:
        raise ConfigError(
            f"保底 '{name}' 的 Tracker 声明集存在重复键 "
            f"{sorted(duplicated)}：同一状态键被重复声明"
            f"（两个 Tracker 之间，或单个 Tracker 内）（§3.12.2 判据 1）："
            f"「一个键一个写入方」不再成立，后写者覆盖先写者，且不报错"
        )

    # ── 判据 2：Modifier 引用不存在的状态键（§3.12.2 第 2 条）──
    available = (set(declared_keys['trackers'])
                 | set(declared_keys['lifecycle'])
                 | _EXTERNAL_STATE_KEYS)
    unknown = sorted({k for k in declared_keys['modifiers'] if k not in available})
    if unknown:
        raise ConfigError(
            f"保底 '{name}' 的 Modifier 引用了不存在的状态键 {unknown}"
            f"（§3.12.2 判据 2）：「存在」的口径是 Tracker ∪ Lifecycle 的声明集"
            f"（另加白名单 {sorted(_EXTERNAL_STATE_KEYS)}）；"
            f"当前可用的键为 {sorted(available)}"
        )


def _check_uses_sim(modifiers, name):
    """`uses_sim` 注解的构造期校验（P64 S9-2 第 ③ 件，§3.10.2）。

    **只校验名字是否在已知源集合内**（`KNOWN_SIM_SOURCES`，当前只有 `owns`），
    **不参与门控**：`ctx.sim` 对所有保底一律可读（非 Optional、永远填充），注解写与
    不写都不改变行为。校验的唯一对象是「注解腐烂」：名字拼错、或引用了已删除的源
    （`balance()` 于 2026-10-06 删除）时，注解会静默地指向一个不存在的源，检查器
    据此报告出的「哪些保底读了 sim 的什么」随之失真。与 §3.12.2 两条判据同层、
    同在 `Pity` 构造期（`create_behavior` 的 preset 分支失败即抛 `ConfigError`）。

    **为什么不在 `_validate_registry()` 的导入期自检里做**：那里只有 preset 工厂
    可调用性可判（`class: None`），`Modifier` 实例要到 `preset(pdef)` 被调用时才
    存在；注解住在零件类上、由 preset 实例化，故唯一能看到全部实例的时点是构造期。
    """
    from .config_store import ConfigError
    for mod in modifiers:
        for src in getattr(mod, 'uses_sim', ()) or ():
            if src not in KNOWN_SIM_SOURCES:
                raise ConfigError(
                    f"保底 '{name}' 的 Modifier {type(mod).__name__} 声明了未知的 "
                    f"`uses_sim` 源 {src!r}（§3.10.2）：已知源集合为 "
                    f"{list(KNOWN_SIM_SOURCES)}。注解不参与门控，但它会被检查器读作"
                    f"「本保底读了 sim 的什么」，指向不存在的源即注解腐烂"
                )


def _build_pity_state_init(pity_defs, counter_init_overrides=None):
    """从 PityDef 列表构造初始 PityState。

    P55 变更：counter_init 从每个 PityDef.counter_init 读取（而非全局 PityConfig）。
    同时注入初始标志：`guaranteed_init` **仅对 rotating 族**（2026-10-27 起 targeted 族
    不再消费 `guaranteed`，配置该字段会被 `create_behavior` 硬拒）、`fate_points_init`、`selected_card_init`。

    Args:
        pity_defs: List[PityDef]（扁平化后的 17 字段版本）。
        counter_init_overrides: 可选——per-name counter 覆盖值（GUI 面板传入）。
    """
    state = PityState()
    for pdef in pity_defs:
        # counter_init：优先使用覆盖值，否则用 PityDef 自身值
        cv = 0
        if counter_init_overrides and pdef.name in counter_init_overrides:
            cv = counter_init_overrides[pdef.name]
        elif hasattr(pdef, 'counter_init') and pdef.counter_init:
            cv = pdef.counter_init
        # 2026-10-27（A 面发现 5）：只有真正消费 counter 的类型才注入，否则会写出三族声明面
        # 之外的键（targeted + counter_init 时 InvariantChecker 会误报「未声明键」）。
        if cv and getattr(pdef, 'btype', '') in _COUNTER_CONSUMER_TYPES:
            state.set(pdef.name, "counter", cv)

        # guaranteed_init（**仅 rotating 族**初始大保底状态）：2026-10-27 起 targeted 族不再消费
        # `guaranteed`（官方定轨机制只有命定值），故只对本族注入，避免给 targeted 写出未声明键。
        if (getattr(pdef, 'guaranteed_init', False)
                and getattr(pdef, 'btype', '') in ROTATING_FAMILY):
            state.set(pdef.name, "guaranteed", True)
        # fate_points_init（targeted 家族初始命定值）
        fp = getattr(pdef, 'fate_points_init', 0)
        if fp and getattr(pdef, 'btype', '') in TARGETED_TYPES:
            state.set(pdef.name, "fate_points", fp)

        # P56：targeted 家族显式注入 selected_card（初始定轨卡片）
        _TARGETED_TYPES = TARGETED_TYPES
        if getattr(pdef, 'btype', '') in _TARGETED_TYPES:
            sc = getattr(pdef, 'selected_card_init', None)
            # 2026-10-27：无条件写入该键（快照的键存在性契约），但 falsy 值归一为 None——
            # 空串绕过 FateTracker 的 `is None` 早退、被当成「已定轨」持续累积命定值却永不触发。
            state.set(pdef.name, "selected_card", sc or None)

    return state


@dataclass
class PoolPitySpec:
    pity_names: List[str]
    featured_ids: Set[str] = field(default_factory=set)
    ssr_ids: Set[str] = field(default_factory=set)
    # ── P55 新增：卡集合（P64 GATE-5：槽位三字段已删，卡级管道只读卡集合） ──
    scope_cards: Dict[str, tuple] = field(default_factory=dict)
    featured_cards: Dict[str, tuple] = field(default_factory=dict)


def compute_scope_mappings(pool) -> tuple:
    """从池子的 Reward 列表预计算 scope_cards / featured_cards。

    P55 ISSUE-032：Reward.extra_info 含 'rarity'/'featured' 键，据此分组。
    P64 GATE-5（2026-10-26）：槽位三字段（scope_slots / featured_slots /
    card_to_slot）随旧保底类族一并删除，本函数只产出卡集合二元组。

    Returns:
        (scope_cards, featured_cards) 二元组，均为 {rarity: (card_id, ...)}。
    """
    cards_by_rarity: Dict[str, list] = {}
    featured_by_rarity: Dict[str, list] = {}

    for rwd, _prob in getattr(pool, 'rewards', []):
        extra = getattr(rwd, 'extra_info', {}) or {}
        rarity = extra.get('rarity', '').lower()
        if not rarity:
            continue
        cards_by_rarity.setdefault(rarity, []).append(rwd.id)
        if extra.get('featured'):
            featured_by_rarity.setdefault(rarity, []).append(rwd.id)

    scope_cards = {r: tuple(cards) for r, cards in cards_by_rarity.items()}
    featured_cards = {r: tuple(cards) for r, cards in featured_by_rarity.items()}
    return scope_cards, featured_cards


class PityEngine:
    """保底引擎——P55 重构：自行管理 behavior 生命周期。

    PityEngine(pool_specs, pity_defs: List[PityDef], state, rarity_rank)

    新引擎在构造时通过 create_behavior() 从 PityDef 构造 behavior 实例，
    经过 _resolve_order() 排序 + _validate_behaviors() 校验后存入内部 registry。
    """

    def __init__(self, pool_specs: Dict[str, PoolPitySpec],
                 pity_defs,  # List[PityDef]（P55 扁平化定义列表）
                 rarity_rank: Dict[str, int] = None,
                 state: 'PityState' = None,
                 invariants: 'Optional[InvariantChecker]' = None):
        self.pool_specs = pool_specs
        # 2026-10-28：稀有度键统一小写——`_parse_rarities` 的默认路径产小写，
        # 但 `[rarities].ranks` 允许用户写大写（如 [["UR","SSR"],...]），此前直接透传
        # 会让 `rarity_rank.get('ssr')` 取不到（返回默认 99），`_lower_rarities` 与
        # `_check_ineffective_scopes` 双双误判。
        self._rarity_rank = ({str(_k).lower(): _v for _k, _v in rarity_rank.items()}
                             if rarity_rank else {})

        # ── P64 S11（ISSUE-003 / ISSUE-945）：不变式校验器的挂载层 ──
        # 挂在引擎上（不是模块级全局、不是 `Pity`、不是 `env` 的新字段）的理由是它
        # 随 `env.pity_engine` 进每条并行路径的 pickle 图，spawn worker 自动继承该
        # 设置。`invariants=None`（默认）即**生产关闭态**：连实例都不建，两处调用点
        # 的首行守卫 `is not None` 直接短路，零开销、零行为变更。`enabled=True` 只能
        # 由测试夹具产出。
        self._invariants = invariants

        self.pity_defs = {p.name: p for p in pity_defs} if pity_defs else {}
        self._state = state

        # 从 PityDef 构造 behavior 实例
        self.behaviors: Dict[str, PityBehavior] = {}
        from .config_store import ConfigError, PityDef as _PityDef

        # 重名校验（2026-09-16 修正）：此前重名会被下面的 dict 赋值静默覆盖、
        # 只留后者，用户无从察觉，`_validate_behaviors` 的规则 1 因此永不可达。
        _seen_names: set = set()
        for pdef in (pity_defs or []):
            if not isinstance(pdef, _PityDef):
                continue
            if pdef.name in _seen_names:
                raise ValueError(
                    f"PityEngine: 重复的保底 name '{pdef.name}'——"
                    f"每条保底必须有唯一的 PityDef.name"
                )
            _seen_names.add(pdef.name)

        for pdef in (pity_defs or []):
            if not isinstance(pdef, _PityDef):
                continue
            # P56：移除 skip guard——所有 10 种 type 均由 create_behavior() 处理
            # ── P64 S4-5（ISSUE-204）：构造兜底由「logger.warning 后跳过」改为硬失败 ──
            # 原 `except Exception → logger.warning` 会把构造失败的那条保底从
            # `self.behaviors` 里悄悄删掉。后果不止「少一条保底」：紧随其后的
            # `_resolve_order` / `_validate_behaviors` 于是跑在**截断后**的列表上，
            # 同 scope 互斥校验（规则 2/3/4）失去语义，形成「配置里写了保底、运行时
            # 该保底不存在且无可见报错」。分类为配置错误（与 `_validate_behaviors` 的
            # 校验失败同层，§四 `core/pity.py` 行），故两级处理：
            #   ① `create_behavior` 自己抛的 `ConfigError` 原样上抛（消息里带保底名与
            #      成因，如 `on_effective` 的类型级硬拒），不二次包装；
            #   ② 其余异常（未知 btype 的 `KeyError`、preset 体内的 `TypeError` 等）
            #      一并归为 `ConfigError`——ISSUE-204 的措辞是「**任一** preset 构造
            #      失败抛 `ConfigError`」，只放行 `ConfigError` 会让其余失败形态以
            #      非配置错误的类型逃逸；`from exc` 保留原始调用链。
            try:
                bh = create_behavior(pdef, self._state)
            except ConfigError:
                raise
            except Exception as exc:
                raise ConfigError(
                    f"PityEngine: 保底 '{pdef.name}'（type='{pdef.btype}'）构造失败："
                    f"{type(exc).__name__}: {exc}"
                ) from exc
            self.behaviors[pdef.name] = bh

        # 排序 + 校验
        ordered = _resolve_order(list(self.behaviors.values()), self._rarity_rank)
        # 缺陷 13（2026-10-15）：把 `pool_specs` 传进校验，使规则 2/3/4 落在「按池分组
        # 后的组内」判据上（概率管道是池级的，池间保底从不共同执行）。规则 1（重名）
        # 仍在 `_validate_behaviors` 内全局执行。
        _validate_behaviors(ordered, self.pool_specs)
        self._pity_defs_list = pity_defs  # P56
        self._behavior_list: List[PityBehavior] = ordered

        # ── P82-1：独立排序视图（§1.5「接线实施方案」）──
        # 让 `_resolve_order()` 的排序结果成为池内保底的实际执行顺序：三个调度入口
        # （get_probabilities / before_draw / after_draw）共用 `get_behaviors_for_pool()`，
        # 排序生效即概率管道生效。
        # 视图与 `PoolPitySpec.pity_names` 分离：后者保留 TOML 定义顺序，
        # 兼有第二职责（`banner.draw_pity_names` 用 `','.join(pity_names)` 生成
        # 输出串，字面顺序会进 golden 快照），故不动它；本视图只承载「谁先执行」。
        # 池内序 = 全局排序（ordered）在池成员上的子序：排序键（稀有度 rank
        # → priority → _BTYPE_ORDER → name）只依赖 behavior 自身属性、与池无关，
        # 故子序即该池按同一排序键的结果。
        _order_index: Dict[str, int] = {
            getattr(bh, '_name', ''): _i for _i, bh in enumerate(ordered)
        }
        self._pool_order: Dict[str, List[str]] = {}
        for _pool_id, _spec in self.pool_specs.items():
            # S4-5 起构造失败即在构造处抛错，不存在「构造失败但仍进了
            # self.behaviors」的条目；此处的成员过滤保留为 `pity_names` 与
            # `self.behaviors` 键集的对齐守卫（与 get_behaviors_for_pool 的
            # `bh is None` 守卫等价）。
            self._pool_order[_pool_id] = sorted(
                (_n for _n in _spec.pity_names if _n in self.behaviors),
                key=lambda _n: _order_index.get(_n, len(ordered)),
            )

        # 2026-10-28（用户裁定）：Q 组为空的 hard/soft 绑定对分级报错。
        self._check_ineffective_scopes(ordered)

        # ── 2026-10-25（批 A+B 审查 §一 1.7.3）：未绑定任何池的保底守卫 ──
        # `_pool_scoped_groups` 对「不在任何 `pity_names` 里的 behavior」不产出组，
        # 规则 2/3/4 对它整条不执行（修复前是全局判据、该形态会被拒收）。它们
        # 同时也不会执行，故不是语义放松；但 `pools` 写错时配置会静默变成
        # 「一堆不生效的保底」且不再有任何互斥报错兜底。故在此显式报出。
        # `pool_specs` 为空（直构 `PityDef` 的测试路径）时跳过，保持既有语义。
        if self.pool_specs:
            _bound_names = set()
            for _spec in self.pool_specs.values():
                _bound_names.update(_spec.pity_names)
            _unbound = sorted(set(self.behaviors) - _bound_names)
            if _unbound:
                from .config_store import ConfigError
                raise ConfigError(
                    f"以下保底未匹配任何池，将永不执行：{_unbound}。"
                    f"现行 `pools` 口径是全限定键 `{{banner_id}}.{{pool_id}}`，"
                    f"请检查配置里的 `pools` 是否用了裸池名或写错。"
                )

        # 2026-10-27：直构 `PityDef` 路径的 `selected_card_init` 校验（与 config 层同源）。
        # 目标必须是**某个绑定池**的 scope featured 卡；否则运行期 `SelectedModifier` 恒不生效，
        # 保底静默失效（直构路径绕过了 TOML 层的 `_validate_selected_card_init`）。
        for _pdef in (pity_defs or []):
            if getattr(_pdef, 'btype', '') not in TARGETED_TYPES:
                continue
            _sel = getattr(_pdef, 'selected_card_init', None)
            if not _sel:
                continue
            _scope = (getattr(_pdef, 'scope', 'ssr') or 'ssr').lower()
            _bound_specs = [s for s in self.pool_specs.values()
                            if getattr(_pdef, 'name', None) in s.pity_names]
            if not _bound_specs:
                continue  # 未绑定由上方守卫负责
            # 2026-10-27（debug 第四批）：直构 spec 可能只给 featured_cards（旧风格），
            # scope_cards 缺失时回退到 featured_cards，避免「合法目标被恒拒」。
            _scope_pool_cards = [((s.scope_cards or {}).get(_scope)
                                  or (s.featured_cards or {}).get(_scope) or ())
                                 for s in _bound_specs]
            # 2026-10-28（排查 B4）：与 TOML 层同口径——目标必须在**每个**绑定池都有效；
            # 此前用 any，直构路径会放行「只在某个池有效」的目标，其余池上静默 no-op。
            if not all(_sel in _cards for _cards in _scope_pool_cards):
                from .config_store import ConfigError
                raise ConfigError(
                    f"保底 '{_pdef.name}'（type='{_pdef.btype}'）的 selected_card_init='{_sel}' "
                    f"不是所有绑定池的 scope='{_scope}' 卡；定轨目标必须在该保底绑定的每个池"
                    f"该稀有度下都存在")

        # 2026-10-28（排查 B3）：直构路径也注入 selected_card_init——TOML 路径由
        # `_build_pity_state_init` 负责，直构 `PityEngine(state=PityState())` 时此前
        # `selected_card` 恒空，SelectedModifier 静默不生效（配置写了、运行期无效果）。
        if self._state is not None:
            for _pdef in (pity_defs or []):
                if getattr(_pdef, 'btype', '') not in TARGETED_TYPES:
                    continue
                _sel0 = getattr(_pdef, 'selected_card_init', None)
                if _sel0 and self._state.get(_pdef.name, 'selected_card') is None:
                    self._state.set(_pdef.name, 'selected_card', _sel0)

        # ── P56：构建 depends_on 激活传播图 ──
        self._activation_graph: Dict[str, List[str]] = self._build_activation_graph(
            list(self.behaviors.values()))

    # ── 辅助：按池过滤 behavior ──

    def _check_ineffective_scopes(self, behaviors) -> None:
        """2026-10-28（用户裁定）：Q 组为空的 hard/soft 绑定对分级报错。

        `hard`/`soft` 的语义是「把更低稀有度的概率搬给 scope」。若 scope 已是该池
        最低稀有度，Q 组为空、无概率可搬，该绑定对恒为 no-op——不是实现缺失，而是
        配置在该池上无意义。按「保底 × 池」分级：

        - 该保底绑定的**所有**池都无效 → `ConfigError`（这条保底完全不生效）；
        - 仅部分池无效 → warning（同一定义可能同时绑了有效池，硬报错会误伤）。
        """
        from .config_store import ConfigError

        if not self.pool_specs or not self._rarity_rank:
            # 无 rarity_rank（直构且未传）时无法判定「谁是更低稀有度」，跳过。
            # 生产路径由 `_parse_rarities` 保证非空（默认三级）。
            return
        _ineffective_types = _HARD_TYPES | _SOFT_TYPES
        _pool_min_rank = {}
        _pool_rarity_count = {}
        for _pid, _spec in self.pool_specs.items():
            _sc = getattr(_spec, 'scope_cards', None) or {}
            _ranks = [self._rarity_rank.get(_r, 99) for _r in _sc]
            _pool_min_rank[_pid] = max(_ranks) if _ranks else None
            # 只有单一稀有度的池（构造型池、纯 SSR 限定池）不判配置错：Q 空是该池的
            # 属性而非 scope 选错。判据只在池内确有多个稀有度时生效。
            _pool_rarity_count[_pid] = len(_ranks)
        for bh in behaviors:
            _btype = getattr(bh, '_btype', None)
            if _btype not in _ineffective_types:
                continue
            _scope = getattr(bh, '_scope', 'ssr')
            _scope_rank = self._rarity_rank.get(_scope, 99)
            _name = getattr(bh, '_name', '')
            _bound = [pid for pid, names in self._pool_order.items()
                      if _name in names]
            if not _bound:
                continue
            # 2026-10-28（独立审查 F1）：判「Q 是否**可能**非空」，不是只看
            # 「scope 是否池内最低」——`target_featured=true` 的 hard/soft 与
            # `hard_exclude_owned_*` 的 Q = 更低稀有度 ∪（scope − A），scope 内
            # 有多张卡时 Q 仍非空，保底实际生效。只看 scope 会把这类合法配置误判。
            _mods = getattr(bh, '_modifiers', ()) or ()
            _target_featured = any(
                getattr(_m, '_target', None) == 'featured' for _m in _mods)
            _bad = []
            for pid in _bound:
                if _pool_min_rank.get(pid) is None:
                    continue
                # 单一稀有度的池（构造型池、纯 SSR 限定池）不判：Q 空是该池属性，
                # 无法区分「scope 选错」与「池里本来就只有这一档」。
                if _pool_rarity_count.get(pid, 0) <= 1:
                    continue
                if _scope_rank < _pool_min_rank[pid]:
                    continue
                _sc = getattr(self.pool_specs[pid], 'scope_cards', None) or {}
                _scope_n = len(_sc.get(_scope, ()) or ())
                # (a) 池内确有更低稀有度卡 → Q 非空
                _has_lower = any(
                    self._rarity_rank.get(_r, 99) > _scope_rank and _cards
                    for _r, _cards in _sc.items())
                if _has_lower:
                    continue
                # (b) target='featured' 且 scope 内 >= 2 张 → Q = scope − A 非空
                if _target_featured and _scope_n >= 2:
                    continue
                # (c) 排除已获得家族同样在 scope 内重分配
                if _btype in ('hard_exclude_owned_skip', 'hard_exclude_owned_any') \
                        and _scope_n >= 2:
                    continue
                _bad.append(pid)
            if not _bad:
                continue
            if len(_bad) == len(_bound):
                raise ConfigError(
                    f"保底 '{_name}'（type='{_btype}'，scope='{_scope}'）在它绑定的"
                    f"所有池（{_bad}）里 scope 都是最低稀有度：没有更低稀有度可提升，"
                    f"该保底恒为 no-op。请改 scope 或移除该绑定。")
            logger.warning(
                "保底 '%s'（type='%s'，scope='%s'）在池 %s 上 scope 是最低稀有度，"
                "恒为 no-op；其余绑定池有效。",
                _name, _btype, _scope, _bad)

    def _behaviors_for_pool(self, pool_id: str):
        return self.get_behaviors_for_pool(pool_id)

    def get_behaviors_for_pool(self, pool_id: str):
        """公开方法——返回当前池关联的 behavior 实例列表。

        P82-1：顺序取自 `self._pool_order`（`__init__` 预计算的独立排序视图）——
        池内保底的执行顺序由排序键决定而非 TOML 书写顺序；
        `PoolPitySpec.pity_names` 保持 TOML 顺序不动（`banner.draw_pity_names` 依赖它）。
        """
        order = self._pool_order.get(pool_id)
        if order is None:
            return []
        result = []
        for pname in order:
            bh = self.behaviors.get(pname)
            if bh is not None:
                result.append((pname, bh))
        return result

    def get_pity_def(self, name: str):
        """返回指定 behavior 的原始 PityDef 配置（只读视图）。"""
        return self.pity_defs.get(name)

    def _build_activation_graph(self, behaviors):
        """解析 depends_on 关系 -> {source_name: [dependent_name, ...]}。

        **S10-2（§3.12.2 第 3 条）：成环检测为新增能力。** 本函数此前只校验
        `depends_on` 指向的名字存在（`dep not in all_names` 那一支），**不做环检测**，
        故 `A depends_on B` + `B depends_on A` 会被静默接受：激活传播在
        `PityEngine.after_draw` 里沿环反复置位，`DependentActive` 的保底互相激活、
        退役计数（`triggers`）随传播次数漂移，且**不报错**。自环
        （`A depends_on A`）同属此列。故在图建好后立即查环，成环抛 `ConfigError`。

        图的方向是「被依赖方 -> 依赖它的保底」（激活传播方向），与 `depends_on`
        的指向相反；有向图成环与边的整体反向无关，故在本图上查环与在
        `depends_on` 关系上查环等价。

        环检测用**三色迭代 DFS**（`None` = 未访问 / `_GRAY` = 在栈上 / `_BLACK` =
        已出栈）：再次遇到灰节点即成环，此时栈上的那一段就是环路径（取其自该
        灰节点起的后缀，再补上灰节点本身闭合）。用迭代而非递归：依赖链长度由
        配置决定，递归版在深链上有 `RecursionError` 风险，而该异常会被
        `PityEngine.__init__` 的构造兜底归类为 `ConfigError`（S4-5），错误信息失真。
        """
        import warnings
        all_names = {bh._name for bh in behaviors if hasattr(bh, '_name')}
        _bh_by_name = {bh._name: bh for bh in behaviors if hasattr(bh, '_name')}
        graph: Dict[str, List[str]] = {}
        for bh in behaviors:
            name = getattr(bh, '_name', None)
            if name is None:
                    continue
            lc = getattr(bh, '_lifecycle', None)
            if lc and lc.depends_on:
                dep = lc.depends_on
                if dep not in all_names:
                    from .config_store import ConfigError
                    raise ConfigError(f"「{name}」的 depends_on 引用了不存在的 behavior 「{dep}」")
                graph.setdefault(dep, []).append(name)
                source_bh = _bh_by_name.get(dep)
                if source_bh is not None:
                    src_pools = set(getattr(source_bh, '_pools', ()))
                    dst_pools = set(getattr(bh, '_pools', ()))
                    if '*' not in src_pools and '*' not in dst_pools:
                        if not (src_pools & dst_pools):
                            warnings.warn(f"「{name}」的 depends_on 指向「{dep}」，但双方 pools 无交集")

        # ── S10-2：depends_on 成环检测（§3.12.2 第 3 条，新增能力）──
        _GRAY = 1
        _BLACK = 2
        color: Dict[str, int] = {}
        for start in graph:
            if start in color:
                continue
            color[start] = _GRAY
            # 栈元素 = (节点, 未展开的子节点列表)；`pop()` 即按逆序展开
            stack: List[tuple] = [(start, list(graph.get(start, ())))]
            while stack:
                node, children = stack[-1]
                if not children:
                    color[node] = _BLACK
                    stack.pop()
                    continue
                child = children.pop()
                state = color.get(child)
                if state == _GRAY:
                    from .config_store import ConfigError
                    path = [n for n, _ in stack]
                    # 栈序是「激活传播」方向，反转后即 `depends_on` 的指向
                    # （图边 u -> v 的语义是「v 依赖 u」），故报错串读作
                    # 「前者依赖后者」，与用户配置里的写法同向。
                    cycle = list(reversed(path[path.index(child):] + [child]))
                    raise ConfigError(
                        f"depends_on 成环：{' -> '.join(cycle)}"
                        f"（读作「前者依赖后者」）：互相依赖的保底无法确定"
                        f"激活顺序，激活传播会沿环反复置位（§3.12.2 判据 3）"
                    )
                if state is None:
                    color[child] = _GRAY
                    stack.append((child, list(graph.get(child, ()))))
        return graph

    # ── 策略层查询接口（保留旧方法签名兼容） ──

    def _rebind_state(self, state: 'PityState') -> None:
        """P75：将所有 behavior 的 Counter/Flag 重绑到 per-call state。

        在 before_draw()/after_draw()/get_probabilities() 入口调用——确保
        behavior 内部 Counter/Flag 遥控器指向调度层实际使用的 state 对象，
        否则计数器递增写入错误对象（P55 文档 line 1785-1789 预见的 A/B 分裂）。

        纯重定向不复制旧值；rebind 发生在每轮模拟第一次调度，此时旧绑定是
        上一轮模拟的账本，复制旧值会重新引入跨模拟残留。初始值完全由
        阶段 3 完整快照（env.pity_state_init）承载。

        **`state is self._state` 早退已删除（S4-2 处置，2026-10-10）**。原缺陷
        （S3-1 独立审查 → S4-1 登记 → S4-1 审查订正）：该早退对**旧类**成立（旧类
        在构造期即 `Counter(state, ...)` 绑定），对统一骨架 `Pity` **不成立**，
        `Pity` 照 §3.1.4 骨架**不在构造期绑定**零件 Counter/Flag，绑定只发生在
        `Pity._rebind_state`；故早退路径下零件永不绑定，`Tracker.advance` 读
        `self._counter.incr()` 即抛 `AttributeError`（`PityEngine.__init__` 把
        `self._state` 设为构造态却不 rebind，**传 `engine._state` 的派发必抛**）。
        触发条件是「派发的 state 恰为构造期那个对象」而非「早退本身」；实测
        `python -m gacha_simulator.cli -n 3 -w 1 -s 42` 在早退处插桩得
        hits=2379 / misses=3，一场模拟的 `pity_state` 对象整场复用，首调绑定后
        其余每次派发都走早退，**早退是常态路径而非死分支**。构造态 `self._state`
        是唯一未绑定的那一格，故本处置是**修复**而非「顺手清死代码」。

        **取「删早退」而非「在 `Pity.__init__` 绑定零件」**（两者都能修掉构造态
        那一格）：① 本方法全程是纯重定向（不复制旧值），重跑幂等，删掉后语义收敛
        为「把三族重定向到本调用的 `state`」，不新增分支；② 骨架的构造期职责由
        §3.1.4 写死（收集命名空间 → 汇总声明键集 → `Lifecycle.initialize` → 建 view
        → 消费 `flags` / `counters`），**不含**零件绑定，加一处构造期绑定会让「谁
        负责绑定零件」出现两个答案（构造期 + 每次派发），与 P75 纪律「初始值完全由
        per-call state 承载」的口径相抵；③ 按对象同一性短路使「构造态」成为唯一
        例外格，删掉后无例外格，新建克隆 / 快照派生 / 构造态三条路径走同一条重定向。
        **代价如实登记**：每轮模拟的每次派发都重建三族遥控器。隔离 A/B（同配置、
        各 4 次交错、与「只在 `PityEngine._rebind_state` 加回早退」的补丁树对照，
        2026-10-10 S4-2 审查实测）：median 15.92s 对 15.26s（约 +4.4%）、
        min 14.96s 对 14.80s（约 +1.1%）。用例
        `tests/core/test_pity_rebind.py::TestEngineRebind::test_rebind_same_state_still_rebinds`
        钉住本处置（原 `test_rebind_same_state_short_circuit` 守的是已删除的短路）。
        """
        self._state = state
        for bh in self._behavior_list:
            if hasattr(bh, '_rebind_state'):
                bh._rebind_state(state)

    def get_probabilities(self, pool_id: str, state: PityState,
                          base_probabilities: Dict[str, float],
                          sim: 'SimView') -> Dict[str, float]:
        """查询保底调整后的概率分布。

        P75（ISSUE-122）：首行 rebind state 至传入参数（带重绑副作用），随后以只读
        语义查询——「查询不写计数」仍成立，但不再是 P55 归档定义的无副作用纯查询。

        **P64 S9-2：`sim` 是必填参**（§3.10.2）：`PityContext.sim` 非 Optional，
        缺参在构造 `ctx` 时即 `TypeError`（构造期失败），不是运行期读到 `None` 的
        静默恒等。填充点是**通道 B**：`core/strategy.py` 的
        `StrategyContext.get_pity_probabilities`（本入口的全库唯一外部调用点）。
        """
        self._rebind_state(state)  # 必须先于 spec=None 早退（ISSUE-123）
        # 2026-10-28（语义审查 C1 / P75 纪律 4）：查询入口同样必须首行 rebind——
        # 否则 Modifier 的 StateView 读到构造期 state（counter=0 等），查询恒等，
        # 「生效前状态注入」全部失效。此前漏 rebind 使本方法与 before_draw 读两份状态。
        self._rebind_state(state)
        base_probabilities = _normalize_dist(base_probabilities)
        spec = self.pool_specs.get(pool_id)
        if spec is None:
            return base_probabilities.copy()

        draw_info = DrawInfo(
            pool_id=pool_id, pool_instance_id=pool_id,
            reward_id="", reward_rarity="", is_featured=False,
            scope_cards=spec.scope_cards,
            featured_cards=spec.featured_cards,
            base_probabilities=base_probabilities,
            rarity_rank=self._rarity_rank,
        )
        ctx = PityContext(draw=draw_info, current=base_probabilities.copy(), state=state,
                          sim=sim)

        # 只读查询——对每个池关联 behavior 调度
        for pname, bh in self._behaviors_for_pool(pool_id):
            new_probs = bh.before_draw(ctx, readonly=True)
            if new_probs is not None:
                ctx.current = new_probs

        return ctx.current

    def next_draw_probabilities(self, pool_id: str, state: PityState,
                                 base_probabilities: Dict[str, float],
                                 sim: 'SimView') -> Dict[str, float]:
        """查询「若现在对该池抽一抽」的首抽分布（下一抽语义，2026-10-28）。

        与 `get_probabilities`（当前 counter 的只读分布）的区别：本入口把 counter 型
        保底的计数器**推演 +1**，使 `hard(90)` 在 counter=89 时返回 100%。

        **纯推演**：不写真实 `PityState`、不消费随机数——通过 `StateView` 的
        `(namespace, key)` 覆盖值实现，沿用 `readonly` 链（`advance`/`prepare` 照旧早退）。
        与 `get_probabilities` 同口径：不体现 `rotating_cr` 的随机拦截（M2 只读语义）；
        不写 `ctx.invariants`（在四层覆盖边界之外）。
        """
        self._rebind_state(state)          # P75 纪律 4：带 state 的公开入口首行 rebind（只一次）
        spec = self.pool_specs.get(pool_id)
        if spec is None:
            return _normalize_dist(base_probabilities)

        draw_info = DrawInfo(
            pool_id=pool_id, pool_instance_id=pool_id,
            reward_id="", reward_rarity="", is_featured=False,
            scope_cards=spec.scope_cards,
            featured_cards=spec.featured_cards,
            base_probabilities=base_probabilities,
            rarity_rank=self._rarity_rank,
        )
        ctx = PityContext(draw=draw_info,
                          current=_normalize_dist(base_probabilities),
                          state=state, sim=sim)
        for pname, bh in self._behaviors_for_pool(pool_id):
            overrides = None
            # counter 型：把「下一抽会推进的 +1」作为覆盖值（不写 state）。
            if 'counter' in (getattr(bh, '_declared_keys', {}) or {}).get('trackers', ()):
                _next = state.get(pname, 'counter', 0) + 1
                overrides = {(pname, 'counter'): _next}
            new_probs = bh.before_draw(ctx, readonly=True, overrides=overrides)
            if new_probs is not None:
                ctx.current = new_probs
        return ctx.current

    def before_draw(self, pool_id: str, state: PityState,
                    base_probabilities: Dict[str, float],
                    sim: 'SimView') -> Dict[str, float]:
        """抽前调度：仅对当前池关联的 behavior 执行 before_draw。

        **P64 S9-2：`sim` 是必填参**（§3.10.2）：理由与
        `get_probabilities` 同（缺参在构造 `ctx` 时即 `TypeError`）。填充点是
        **通道 A**：`core/banner.py` 的 `Banner.draw`。
        """
        self._rebind_state(state)  # P75：重绑 behaviors 到 per-call state（ISSUE-123 先于早退）
        # 2026-10-28（第三道 debug）：入口统一归一化基础分布——此前只有 Modifier 生效的抽
        # 才被 `_apply_delta` 归一化，Σ≠1 且本抽无增量时传出非归一分布，分布层不变式假警报。
        base_probabilities = _normalize_dist(base_probabilities)
        spec = self.pool_specs.get(pool_id)
        if spec is None:
            return base_probabilities.copy()

        draw_info = DrawInfo(
            pool_id=pool_id, pool_instance_id=pool_id,
            reward_id="", reward_rarity="", is_featured=False,
            scope_cards=spec.scope_cards,
            featured_cards=spec.featured_cards,
            base_probabilities=base_probabilities,
            rarity_rank=self._rarity_rank,
        )
        ctx = PityContext(draw=draw_info, current=base_probabilities.copy(), state=state,
                          sim=sim)

        # ── P64 S8-6：增量层校验器的 per-call 引用。**只在本入口写**：
        #    `get_probabilities` 按 §3.13 已登记的「四层覆盖边界」不在判据面内
        #    （该入口不调任何一层），故不得同批写入。`None` = 生产默认（零开销）。 ──
        ctx.invariants = self._invariants

        # 按池过滤调度
        for pname, bh in self._behaviors_for_pool(pool_id):
            new_probs = bh.before_draw(ctx)
            if new_probs is not None:
                ctx.current = new_probs

        # ── P64 S11（ISSUE-003）：分布层的唯一调用点——「该池的全部保底跑完、
        #    返回值之前」（§3.13 的「调用点与构造源」段固定此位置）──
        if self._invariants is not None:
            self._invariants.check_after_before_draw(pool_id, ctx.current, self)

        return ctx.current

    def after_draw(self, pool_id: str, state: PityState, reward_id: str,
                   sim: 'SimView') -> List[str]:
        """抽后调度：仅对当前池关联的 behavior 执行 after_draw。

        **P64 S9-2：`sim` 也是必填参**：本入口同样构造 `PityContext`，而该字段
        非 Optional、永远填充（§3.10.2）。它不是「送达通道」（Modifier 不在本相位
        运行），但**字段的完备性要求本入口一并填充**：漏填会让 `after_draw` 相位的
        ctx 带一个 `None`，任何在 `after_draw` 读 `ctx.sim` 的零件（Tracker 亦可读）
        会拿到 `AttributeError` 而非「视图」。§六 的「PityEngine 调度层既有调用形式
        不变（before_draw / after_draw / get_probabilities …；S9 新增必填参数 sim）」
        即本口径。
        """
        self._rebind_state(state)  # P75：重绑 behaviors 到 per-call state
        spec = self.pool_specs.get(pool_id)
        if spec is None:
            return []

        is_featured = reward_id in spec.featured_ids
        reward_rarity = self._infer_rarity(reward_id, spec)

        draw_info = DrawInfo(
            pool_id=pool_id, pool_instance_id=pool_id,
            reward_id=reward_id, reward_rarity=reward_rarity,
            is_featured=is_featured,
            scope_cards=spec.scope_cards,
            featured_cards=spec.featured_cards,
            base_probabilities={},
            rarity_rank=self._rarity_rank,
        )
        ctx = PityContext(draw=draw_info, current={}, state=state, sim=sim)

        # 按池过滤调度 + P56 声明式依赖传播。
        # 2026-10-28（用户裁决 A1）：收集本次真正 fired 的保底名并返回——
        # 服务层据此判定 pity_triggered / draw_pity，不再按「出 featured」推断。
        fired_names: List[str] = []
        # 2026-10-28（B 面复核）：**循环前一次性快照激活态**（真·两阶段传播）。
        # 此前在循环内惰性读 `_was_active`：源在依赖方之前触发后立刻置 `_active=True`，
        # 轮到依赖方时读到的已是 True，仍会 commit 它没参与 before_draw 的那一抽。
        _was_active_map = {
            bh._name: bh._lifecycle.is_active(bh._state, bh._name)
            for _, bh in self._behaviors_for_pool(pool_id)
        }
        for pname, bh in self._behaviors_for_pool(pool_id):
            _was_active = _was_active_map.get(bh._name, False)
            if not _was_active:
                continue
            bh.after_draw(ctx)
            if bh.did_fire(ctx):
                fired_names.append(bh._name)
                for dep_name in self._activation_graph.get(bh._name, []):
                    # 2026-10-28（语义审查 B2）：已退役的依赖方不得被源复活——
                    # 否则 max_triggers 被无限重置，"触发 N 次后退役"永不生效。
                    _dep_bh = next((_b for _b in self._behavior_list
                                    if _b._name == dep_name), None)
                    if _dep_bh is not None and _dep_bh._lifecycle.is_retired(
                            _dep_bh._state, dep_name):
                        continue
                    state.set(dep_name, "_active", True)

        # ── P64 S11（ISSUE-003）：状态层 + 生命周期层的唯一调用点——「该池的全部
        #    保底跑完、返回值之前」（§3.13 的「调用点与构造源」段固定此位置）──
        if self._invariants is not None:
            self._invariants.check_after_after_draw(pool_id, state, self)
        return fired_names

    def _infer_rarity(self, reward_id: str, spec: PoolPitySpec) -> str:
        """从 reward_id 推断稀有度（大小写归一化）。

        **S8-2 起本方法是「卡 id → 稀有度」这条规则的唯一实现**：原先 `pool.py` 里
        还有一份（喂**概率**路径：`banner.draw` 的 `scale_factors` 还原段与
        `aggregate_probs_by_rarity`），两者的判定顺序曾不同（本方法先查 `ssr_ids`、
        那份先查 `scope_cards`），并因此漂移出缺陷 12。S8-2 把概率路径改为卡级直传
        后那份零消费者、随 ISSUE-504 删除，故「两处实现必须同答」这一守卫形态
        **在结构上不再存在**（守卫随之改写为「本方法的答案 == 池内真实稀有度」，
        见 `tests/core/test_pity_integration.py::TestRarityInferenceGuards`）。

        判定只用 `scope_cards`（唯一真相源；`spec.ssr_ids` 那一级与另一份的两级回退
        已于 2026-10-09 删除，它们都是为绕开 worst_impact 那张写错名字的表而存在的）。
        """
        rid_lower = reward_id.lower()
        for rarity, cards in spec.scope_cards.items():
            if rid_lower in {c.lower() for c in cards}:
                return rarity.lower()
        return ""

    def get_spec(self, pool_id: str) -> Optional[PoolPitySpec]:
        return self.pool_specs.get(pool_id)

    # ── P60 新增：策略层只读查询 ──

    def get_counter(self, name: str) -> int:
        return self._state.get(name, "counter", 0) if self._state else 0

    def get_trigger_count(self, name: str) -> int:
        return self._state.get(name, "triggers", 0) if self._state else 0

    def is_guaranteed(self, name: str) -> bool:
        return self._state.get(name, "guaranteed", False) if self._state else False

    def is_active(self, name: str) -> bool:
        # ISSUE-120：默认 False——depends_on 依赖方初始 inactive（构造期不 set），
        # 与 Flag.is_set() 默认 False 一致；正常 behavior 的 _active=True 由构造期 set + 阶段 3 快照承载。
        # 已无运行时调用方，保留仅供策略层未来使用。
        return self._state.get(name, "_active", False) if self._state else False

    def get_state_summary(self) -> Dict[str, Dict[str, Any]]:
        if self._state is None:
            return {}
        return {name: dict(ns) for name, ns in self._state.data.items()}


