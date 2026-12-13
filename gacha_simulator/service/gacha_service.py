from typing import Dict, List, Optional, Union
import math
import time
import warnings
from ..core import (
    Banner, GachaState, Pool, DrawAction, WaitAction, NonDrawAction,
    Strategy, StopCondition, TargetCardSet, ResourceGainFunction, CompactResult,
    build_strategy_context,
    SimulationCollector, CompactCollector,
    MilestoneEngine,   # P58（M4a）：里程碑引擎类型注解
    ResourceLifecycle, resolve_expire_time,   # P77：资源生命周期
)
from ..core.action import NON_DRAW_ACTION_REGISTRY, InvalidActionError
from ..core.pity_primitives import TARGETED_TYPES
from ..core.pity import PityEngine, PityState
from ..core.pool import NO_CARD_ID as _NO_CARD_ID
from ..core.notifier import Notifier


class SimulationStats:
    __slots__ = ('total_actions', 'total_draws', 'total_waits',
                 'total_resources_consumed', 'total_resources_gained',
                 'card_counts', 'pool_draw_counts', 'pity_triggers',             # ← P60：移除 acquired_counts
                 'last_draw_card_id', 'last_action_time',
                 'last_draw_pity_triggered', 'last_draw_featured')

    def __init__(self):
        self.total_actions = 0
        self.total_draws = 0
        self.total_waits = 0
        self.total_resources_consumed = {}
        self.total_resources_gained = {}
        self.card_counts = {}
        self.pool_draw_counts = {}
        self.pity_triggers = 0
        self.last_draw_card_id = None
        self.last_action_time = 0.0
        self.last_draw_pity_triggered = False
        # 2026-10-28（F 面 B1）：本抽是否出 featured（独立事实，供 stop_on_featured）。
        self.last_draw_featured = False

    def on_draw(self, card_id: str, pool_id: str, pity_triggered: bool = False,
                featured_hit: bool = False):
        self.total_actions += 1
        self.total_draws += 1
        self.last_draw_card_id = card_id
        self.last_action_time += 1
        self.last_draw_pity_triggered = pity_triggered
        self.last_draw_featured = featured_hit
        cc = self.card_counts
        cc[card_id] = cc.get(card_id, 0) + 1
        pc = self.pool_draw_counts
        pc[pool_id] = pc.get(pool_id, 0) + 1

    def on_wait(self, duration: float):
        """记录一次**引擎切段**的等待。

        `total_waits` 是切段数，不是策略请求的等待次数；一个
        WaitAction 在状态边界处会被截断并计一段。
        """
        self.total_actions += 1
        self.total_waits += 1
        self.last_action_time += duration


def _derive_pool_type(pool) -> str:
    """由 output/random 推导属性映射回旧 pool_type 三值（§3.13.1，ISSUE-002）。

    output='resource' → '资源'；output='card' and not random → '兑换'；其余 → '角色'。
    """
    if pool.output == 'resource':
        return '资源'
    if pool.output == 'card' and not pool.random:
        return '兑换'
    return '角色'


# ── P79（阶段 3）：零进度兜底 ──────────────────────────────────────
_ZERO_PROGRESS_ROUNDS = 3   # 连续 N 轮上下文全签名完全相同 → 判定不可能再有变化


def _progress_signature(state, stats, banners, real_time, pity_state) -> tuple:
    """策略可见上下文的完整签名（P79 5.4）。

    覆盖 build_strategy_context 的全部状态输入：时间、抽数、池抽数、上次抽卡是否
    触发保底、资源、持卡、每个 banner 的（活跃池 / 是否耗尽 / 是否可用）、保底状态。

    不含的两项及理由：里程碑计数器只随抽卡推进，抽卡本身已计为进度；资源到期预览
    由 real_time 与静态规则推出，已被 real_time 覆盖。

    取值时点必须是循环体顶部，与快检一致——此处读到的 state / stats 即「上一轮动作
    结束后的状态」；一处取顶部、一处取尾部会使差分恒为零或恒非零。
    """
    return (
        real_time,
        stats.total_draws,
        tuple(sorted(stats.pool_draw_counts.items())),
        stats.last_draw_pity_triggered,
        tuple(sorted((k, float(v)) for k, v in state.resources.items())),
        tuple(sorted(state.acquired.items())),
        tuple(sorted(
            (b.id, b.active_pool_id, b.is_exhausted, b.is_available(real_time))
            for b in banners.values()
        )),
        repr(pity_state.to_dict()) if pity_state is not None else '',
    )


class GachaService:
    def __init__(
        self,
        pools: List[Union[Pool, Banner]],
        strategy: Strategy,
        stop_condition: StopCondition,
        target_cards: TargetCardSet,
        schedule_manager: Optional['PoolScheduleManager'] = None,  # noqa: F821
        resource_gain: Optional[ResourceGainFunction] = None,
        pity_engine: Optional[PityEngine] = None,
        pity_state: Optional[PityState] = None,
        ssr_ids: Optional[set] = None,
        card_defs: Optional[List] = None,
        card_overflow_map: Optional[Dict[str, list]] = None,
        notifier: Optional[Notifier] = None,  # P61 Ph0：装配层注入共享实例，None 时服务内 fallback 自建
        milestone_engine: Optional['MilestoneEngine'] = None,  # P58：里程碑引擎（策略层查询 + M4 inline 消费），None 时无里程碑行为
        resource_lifecycle_rules: Optional[List[ResourceLifecycle]] = None,  # P77：资源生命周期规则，None 时无到期行为
    ):
        # ── P61（§3.5 要点 10）：构造桥——双型收纳为运行时 Banner 字典 ──
        # 元素为 Pool → 就地单池包装 Banner(id=p.id, pools={'main': p})（原子提交→Ph6 间
        #   时间窗口 None 兜底，§3.13.4 / ISSUE-102）；
        # 元素为 Banner → 直接收纳 {b.id: b}（Ph6 后 from_config_store 构建 List[Banner]）。
        self._banners: Dict[str, Banner] = {}
        # 裸 pool_id → Banner 反查表（仅唯一映射时建立——多 Banner 同名池不登记，
        # banner_id=None 时反查歧义已由 Ph1a 强制双字段规避，ISSUE-316）
        self._pool_id_to_banner: Dict[str, Banner] = {}
        for p in pools:
            if isinstance(p, Banner):
                self._banners[p.id] = p
            else:
                banner = Banner(id=p.id, name=p.name, pools={'main': p})
                self._banners[p.id] = banner
                self._pool_id_to_banner[p.id] = banner

        self.strategy = strategy
        self.stop_condition = stop_condition
        self.target_cards = target_cards
        self.schedule_manager = schedule_manager
        self.resource_gain = resource_gain
        self.pity_engine = pity_engine
        self.pity_state = pity_state or PityState()
        self.ssr_ids = ssr_ids or set()
        self.card_defs = card_defs or []
        self.card_overflow_map = card_overflow_map or {}
        self.milestone_engine = milestone_engine or None   # P58：None 时无里程碑行为
        self._notifier = notifier or Notifier()

        # ── P77：资源生命周期索引：到期规则表 + 到期时刻排序表 ──
        # 两结构同源派生（先 _expire_rules_by_res 再排序表），避免双结构漂移。
        # expire_with_banner 在构造期展开为具体到期时刻；无法映射（如 worst_impact
        # 合成 banner id）的规则发 warning 跳过，不阻断模拟（P77 §3.1.5 豁免路径）。
        self._resource_lifecycle_rules: List[ResourceLifecycle] = list(resource_lifecycle_rules or [])
        self._expire_rules_by_res: Dict[str, ResourceLifecycle] = {}
        _banner_until = {b.id: b.available_until for b in self._banners.values()}
        for _rule in self._resource_lifecycle_rules:
            if resolve_expire_time(_rule, _banner_until) is None:
                warnings.warn(
                    f"资源生命周期规则 '{_rule.resource_id}' 的 expire_with_banner="
                    f"'{_rule.expire_with_banner}' 无法映射到期时刻（banner 不存在或无结束时间）"
                    f"，该规则已跳过（P77：限时货币在此路径不会过期）"
                )
                continue
            self._expire_rules_by_res[_rule.resource_id] = _rule
        self.resource_expiry_times_sorted: List[tuple] = sorted(
            [(rid, resolve_expire_time(r, _banner_until))
             for rid, r in self._expire_rules_by_res.items()],
            key=lambda x: x[1],
        )
        # 策略预览数据源（不可变 tuple，避免每次迭代重复构造列表）
        self._lifecycle_rules_for_ctx = tuple(self._expire_rules_by_res.values())

        # ── P61（Ph2）：单抽粒度 after_draw 订阅——生命周期转换唯一触发点之一 ──
        # priority=1：P58 以 priority=0 订阅（里程碑资源注入先执行），P61 转换后执行。
        # handler 透传 card_id / state.real_time（card_obtained / time_window 求值输入，ISSUE-001）。
        self._notifier.subscribe("after_draw", self._on_banner_after_draw, priority=1)

    # ── P61：Banner 生命周期转换订阅 handler（§3.5「Notifier 装配位置」/ ISSUE-001）──

    def _on_banner_after_draw(self, banner_id, card_id, state, **kw):
        """after_draw 事件订阅——评估该 Banner 的全部 lifecycle 转换（边缘触发）。"""
        banner = self._banners.get(banner_id)
        if banner is None:
            return
        banner._check_transitions(card_id=card_id, real_time=state.real_time)

    # ── P77：资源到期结算 ─────────────────────────────────────────

    def _check_resource_expiries(self, real_time, state, total_consumed, total_gained, recorded):
        """P77：资源到期检查，到期即结算（幂等，结算后移出待结算集合）。

        调用点：run_simulation 循环前一次（首迭代前置，保证策略首次取上下文时
        已结算）+ 等待期 / 每抽后 / 循环收尾三处时间检查块。

        同到期时刻多资源按「到期瞬间余额快照」两阶段结算（P77 ISSUE-303）：
        阶段一快照各源资源余额，阶段二依次执行，避免 A→B 后膨胀的 B 在同一次
        检查内被 B→C 规则重复转换，导致零头作废语义分叉。

        recorded: 已结算 resource_id 集合（幂等守卫，real_time 继续推进不重复转换）。
        """
        if not self.resource_expiry_times_sorted:
            return
        due: List[str] = []
        for rid, ret in self.resource_expiry_times_sorted:
            if real_time < ret:
                break                       # 已按到期时刻升序，后续均未到期
            if rid not in recorded:
                due.append(rid)
        if not due:
            return
        snapshot = {rid: state.resources.get(rid, 0) for rid in due}
        for rid in due:
            # 先登记再结算：到期瞬间余额为 0 的资源同样标记为已结算（_settle 内早退），
            # 即「余额为 0 不触发任何操作」包含「后续再获得余额也不再过期」的语义
            # （到期时点已过，规则一次性作废）。
            recorded.add(rid)
            self._settle_resource_expiry(
                self._expire_rules_by_res[rid], snapshot[rid],
                state, total_consumed, total_gained,
            )

    def _settle_resource_expiry(self, rule, balance, state, total_consumed, total_gained):
        """P77：单条规则结算，balance 为到期瞬间快照余额。

        转换 = 源全额扣减（含零头）+ 目标按完整兑换对入账：
        可换数量 = (floor(balance) // from) * to，零头随源作废（到期即作废，无找回）。
        清零 = 源全额扣减，无目标入账。

        记账（记账语义见 P77 §3.5）：转换记源 total_consumed + 目标 total_gained；
        清零记源 total_consumed。P81（2026-09-17）删除逐抽明细路径后，本函数
        只服务紧凑路径，total_* 恒为字典，原「非 None」保护已移除。
        """
        if balance <= 0:
            return
        on_expire = rule.on_expire or {}
        if 'convert_to' in on_expire:
            f = on_expire['from']
            t = on_expire['to']
            q, _r = divmod(math.floor(balance), f)   # 完整兑换对；零头随源作废
            amount = q * t
            state.spend({rule.resource_id: balance})
            if amount > 0:
                state.gain({on_expire['convert_to']: amount})
            total_consumed[rule.resource_id] = total_consumed.get(rule.resource_id, 0) + balance
            if amount > 0:
                total_gained[on_expire['convert_to']] = (
                    total_gained.get(on_expire['convert_to'], 0) + amount)
        elif on_expire.get('clear'):
            state.spend({rule.resource_id: balance})
            total_consumed[rule.resource_id] = total_consumed.get(rule.resource_id, 0) + balance

    # ── P56：非抽卡动作（定轨切换/取消） ──

    def _apply_non_draw(self, action, banners, pity_engine, pity_state):
        """P56：执行 NonDrawAction——定轨切换/取消。"""
        if action.action_id not in NON_DRAW_ACTION_REGISTRY:
            raise InvalidActionError(f"未注册的 NonDrawAction action_id: '{action.action_id}'")
        pool_id = action.params.get('pool_id')
        if not pool_id:
            raise InvalidActionError("NonDrawAction 缺少 'pool_id'")
        # P61（§3.5 要点 5 / ISSUE-006）：定位 Banner——banner_id 优先，否则全限定/裸 pool_id 反查
        banner_id = action.params.get('banner_id')
        banner = None
        if banner_id:
            banner = banners.get(banner_id)
        elif '.' in pool_id:
            bid, _key = pool_id.split('.', 1)
            banner = banners.get(bid)
        else:
            banner = self._pool_id_to_banner.get(pool_id)
        if banner is None:
            raise InvalidActionError(f"NonDrawAction 引用了不存在的池子 '{pool_id}'")
        # 2026-10-27（B 面 F2）：pool_id 的池段必须落在本 banner 内；指定池则作用于**指定池**，
        # 不再静默落到 active_pool（多池 banner 下会把保底状态写进错误的命名空间）。
        pool_key = None
        if banner_id:
            _pid = action.params.get('pool_id') or ''
            pool_key = _pid.split('.', 1)[1] if '.' in _pid else _pid
        elif '.' in pool_id:
            pool_key = pool_id.split('.', 1)[1]
        if pool_key:
            if pool_key not in banner.pools:
                raise InvalidActionError(
                    f"NonDrawAction 的 pool_id='{pool_id}' 中池段 '{pool_key}' 不属于 banner '{banner.id}'")
            pool = banner.pools[pool_key]
            qualified_key = f"{banner.id}.{pool_key}"
        else:
            pool = banner.active_pool
            qualified_key = f"{banner.id}.{banner.active_pool_id}"
        targeted_name = None
        for pname, _bh in pity_engine.get_behaviors_for_pool(qualified_key):
            # P64 S4-3：判据由旧类 `isinstance(bh, TargetedBehavior)` 改为按 `btype`
            # 判定。`targeted` / `targeted_soft` 已 preset 化为统一骨架 `Pity`，不再是
            # 旧类实例，按旧类判型会**恒不命中**并抛 `InvalidActionError`（池子明明配了
            # 定轨保底却报「未配置 targeted 保底」）。
            # 取 `PityDef.btype` 而非零件自身的 `_btype`：后者对**旧类**可能被硬编码成
            # 与 btype 不同的值（如 `RotatingSoftBehavior._btype` 是 `'rotating'`），
            # 而 `PityDef.btype` 与本函数下游 `switch_allowed` 的取法同源
            # (`get_pity_def`)，不受零件侧实现细节影响（S4-3 审查 low）。
            # 注：`Pity` 骨架实际持 `self._btype`；此处不用它只是为免踩旧类口径。
            _pdef = pity_engine.get_pity_def(pname)
            if getattr(_pdef, 'btype', None) in TARGETED_TYPES:
                targeted_name = pname
                break
        if targeted_name is None:
            raise InvalidActionError(f"池子 '{qualified_key}' 未配置 targeted 保底")
        if action.action_id == 'switch_epitomized_target':
            card_id = action.params.get('card_id')
            if not card_id:
                raise InvalidActionError("switch_epitomized_target 缺少 'card_id'")
            pity_def = pity_engine.get_pity_def(targeted_name)
            epi_cards = getattr(pool, 'epitomizable_cards', []) or []
            # 2026-10-27：定轨目标必须 ∈ 该池 scope 的 featured（官方只能定轨 UP 卡）；
            # 非空 `epitomizable_cards` 再作收窄（候选集通常 ⊆ featured）。
            _spec = pity_engine.get_spec(qualified_key)
            _scope = getattr(pity_def, 'scope', 'ssr') if pity_def else 'ssr'
            _scope_cards = set()
            if _spec is not None:
                _scope_cards = set((_spec.scope_cards or {}).get(_scope, ()) or ())
            if card_id not in _scope_cards:
                raise InvalidActionError(
                    f"卡牌 '{card_id}' 不是池 '{qualified_key}' 的 scope='{_scope}' 卡；"
                    f"定轨目标必须选该池该稀有度的卡")
            if epi_cards and card_id not in epi_cards:
                raise InvalidActionError(f"卡牌 '{card_id}' 不在 epitomizable_cards 中")
            if pity_def and not getattr(pity_def, 'switch_allowed', True):
                raise InvalidActionError(f"保底 '{targeted_name}' 不允许切换目标")
            if pity_def and getattr(pity_def, 'switch_resets_progress', True):
                pity_state.set(targeted_name, "fate_points", 0)
            pity_state.set(targeted_name, "selected_card", card_id)
        elif action.action_id == 'cancel_epitomized_path':
            pity_state.set(targeted_name, "selected_card", None)
            # 2026-10-27（C 面 F3）：原神口径「取消即清零」只适用于 switch_resets_progress=true；
            # 绝区零音擎回响等「切换不清进度」的机制，cancel + 重新定轨等价于一次切换，不得清进度。
            _pdef_c = pity_engine.get_pity_def(targeted_name)
            if _pdef_c is None or getattr(_pdef_c, 'switch_resets_progress', True):
                pity_state.set(targeted_name, "fate_points", 0)
                pity_state.set(targeted_name, "lost_rotating", False)
                pity_state.set(targeted_name, "losses", 0)

    def run_simulation(
        self,
        initial_state: GachaState,
        max_iterations: int = 100000,
        collector: Optional[SimulationCollector] = None,
    ) -> CompactResult:
        if collector is None:
            collector = CompactCollector()

        state = initial_state.clone()
        pity_state = self.pity_state.clone()
        stats = SimulationStats()
        # P64 S9-2（§四 本文件行，ISSUE-916）：初始持有的**唯一推导源**（数据源
        # `self.card_defs`）与**唯一赋值点**（本函数 `clone()` 之后）都在这里。
        # 赋值落在 clone 之后（而非构造点补传）才覆盖**全部**入口：构造点赋值只覆盖
        # `batch_simulator` 那一处 `GachaState(...)`，覆盖不到任何「直接构造
        # GachaState 后进入 run_simulation」的调用方（测试 / 脚本 / `worst_impact` /
        # `retreat_search`），而那些路径的首行都是 `initial_state.clone()`。
        # 赋值是**无条件覆盖**：state 字段是单一真相源，`self.card_defs` 是唯一推导源，
        # 不保留「调用方预置的 initial_counts」（两个来源即两套口径，§四 明令禁止）。
        _initial_counts = {}
        for cd in self.card_defs:
            ic = cd.get('initial_count', 0) if isinstance(cd, dict) else getattr(cd, 'initial_count', 0)
            if ic > 0:
                cid = cd['card_id'] if isinstance(cd, dict) else cd.card_id
                _initial_counts[cid] = ic
        state.initial_counts = _initial_counts
        banners = self._banners
        notifier = self._notifier
        real_time = state.real_time
        resources = state.resources
        _check = self.stop_condition.check
        _strategy = self.strategy
        _target_cards = self.target_cards
        _stop = self.stop_condition
        _schedule_mgr = self.schedule_manager
        _lookahead = self.strategy.lookahead
        _resource_gain = self.resource_gain
        _pity_engine = self.pity_engine
        _isinstance = isinstance
        _DrawAction = DrawAction
        _WaitAction = WaitAction

        # ── P79（阶段 3）：零进度兜底的状态量，一律在 `for` 之前初始化 ──
        # 检测点位于循环体顶部，第 1 轮进入时 `ctx` 尚未构建、`action` 尚未产出，
        # 故「上一轮快照」必须是显式的 None 哨兵：首轮只记录、不比对，否则要么
        # 引用未绑定变量，要么把首次迭代凭空计为一次停顿（阈值被白耗一轮）。
        _prev_quick = None          # 上一轮顶部的 (total_draws, real_time)
        _prev_sig = None            # 上一轮顶部的上下文全签名
        _stall_rounds = 0
        _iterations = 0             # 零迭代保护：max_iterations <= 0 时循环体不执行
        _stop_reason = 'exhausted'  # 'condition' | 'zero_progress' | 'exhausted'
        _zero_progress_msg = None
        _last_action = None
        _strategy_key = (getattr(type(self.strategy), '_strategy_key', None)
                         or type(self.strategy).__name__)
        # 硬边界时刻（banner 的 available_until 最大值，与 env.end_time 同源）——
        # 仅用于「迭代预算耗尽」告警的缺口换算
        _hard_end_time = max(
            (b.available_until for b in banners.values()
             if b.available_until is not None), default=0.0)

        # P61（§3.5 要点 6 / ISSUE-003）：banner 结束快照——banner 级 available_until（秒）
        banner_end_times_sorted = sorted(
            [(b.id, b.available_until) for b in banners.values()
             if b.available_until is not None],
            key=lambda x: x[1]
        )
        recorded_banner_ends = set()
        _pending_wait_gains = {}
        total_consumed = {}
        total_gained = {}

        # ── P77：资源到期结算状态。P81（2026-09-17）删除逐抽明细路径后，记账侧
        # total_* 恒为字典（原「明细路径为 None」的分支与 _settle 内的
        # `is not None` 保护均已不存在）──
        recorded_resource_expiries: set = set()

        # P77（ISSUE-035）：首迭代前置结算，保证策略首次 build_strategy_context 前已完成
        # 到期结算（初始 real_time 已越过到期点时，ctx.resource_expiry 的 remaining==0
        # 与「资源已清算」状态一致，避免策略基于已到期状态却读到未结算余额）
        self._check_resource_expiries(
            real_time, state, total_consumed, total_gained, recorded_resource_expiries)

        for iteration in range(max_iterations):
            if _check(state, stats):
                _stop_reason = 'condition'
                break

            # ── P79（阶段 3）零进度两级检测：位于循环体顶部（_check 之后、ctx 构建
            # 之前）。不得置于循环体尾部——下方 `can_afford_batch` 不满足时的
            # `continue` 会跳过整段尾部，类型 3 的空转轮一次不减、兜底完全失效。
            _iterations = iteration + 1
            _quick = (stats.total_draws, real_time)
            if _prev_quick is not None and _quick == _prev_quick:
                # 快检未通过（本轮既无抽卡、时间也未推进）→ 惰性构建全签名比对。
                # 判据不得取动作类型：空转轮返回的正是 DrawAction（动作已产出后才被
                # affordability 拦下），以动作类型判定会把空转误判为健康。
                _sig = _progress_signature(state, stats, banners, real_time, pity_state)
                if _sig == _prev_sig:
                    _stall_rounds += 1
                    if _stall_rounds >= _ZERO_PROGRESS_ROUNDS:
                        _stop_reason = 'zero_progress'
                        _zero_progress_msg = (
                            f"零进度兜底：连续 {_ZERO_PROGRESS_ROUNDS} 轮策略上下文无任何变化"
                            f"（迭代 {_iterations}，策略 {_strategy_key}，最后动作 "
                            f"{type(_last_action).__name__ if _last_action is not None else '无'}）"
                            f"——判定为不可能再有变化，提前结束"
                        )
                        break
                else:
                    _stall_rounds = 0
                _prev_sig = _sig
            else:
                # 快检通过（有抽卡或时间推进）→ 清零；_prev_sig 置 None 使下一轮的
                # 首次比对必然不等，等价于「以一整轮的间隔重新起算」
                _stall_rounds = 0
                _prev_sig = None
            _prev_quick = _quick

            # P61（§3.5）：可用性过滤——Banner 级 is_available(real_time)，
            # 时间窗口未开/已关/已 exhausted 的 Banner 在此被排除（旧 current_pools 逐池过滤语义）
            active_banners = [b for b in banners.values() if b.is_available(state.real_time)]

            ctx = build_strategy_context(
                state=state,
                banners=active_banners,
                all_banners=list(banners.values()),
                current_pools=[b.active_pool for b in active_banners],
                all_pools=[b.active_pool for b in banners.values()],
                real_time=real_time,
                target_cards=_target_cards,
                stop_condition=_stop,
                pity_engine=_pity_engine,
                pity_state=pity_state,
                pool_draw_counts=dict(stats.pool_draw_counts),
                total_draws=stats.total_draws,
                last_draw_pity_triggered=stats.last_draw_pity_triggered,
            last_draw_featured=stats.last_draw_featured,
                ssr_ids=self.ssr_ids,
                schedule_mgr=_schedule_mgr,
                lookahead=_lookahead,
                resource_gain=_resource_gain,
                _milestone_engine=self.milestone_engine,   # P58（M4a）：里程碑查询
                resource_lifecycle_rules=self._lifecycle_rules_for_ctx,   # P77：资源到期预览
            )

            action = _strategy.select_action(ctx)
            _last_action = action

            if _isinstance(action, _DrawAction):
                # P61（§3.5 要点 5 / ISSUE-006）：banner_id 优先；None 时按 pool_id 反查唯一 Banner
                banner = banners.get(action.banner_id)
                if banner is None and action.banner_id is None and action.pool_id:
                    banner = (self._pool_id_to_banner.get(action.pool_id)
                              or ('.' in action.pool_id
                                  and banners.get(action.pool_id.split('.', 1)[0])))
                if banner is None:
                    raise ValueError(f"Pool not found: {action.banner_id or action.pool_id}")

                pool = banner.active_pool
                batch_size = max(getattr(pool, 'batch_size', 1), 1)

                # ── 原子预检查：batch_size 发可负担性（优化项——mid-batch 成本剧变
                # 由 per-draw 扣费检查兜底，ISSUE-002）──
                if not state.can_afford_batch(pool.cost, batch_size):
                    continue

                # ── 批次逐发执行（batch 循环保留在 gacha_service，ISSUE-003）──
                # 2026-10-28（第三道 debug）：批次中途切换池后，新池的 batch_size 应重新评估——
                # 终止本批次让外层重新决策（此前用旧池的 range 继续抽新池，1 抽池被连抽多次）。
                _batch_pool_id = banner.active_pool_id
                for _ in range(batch_size):
                    pool = banner.active_pool          # 每次重读活跃池（上一抽可能已 switch_to）
                    if banner.active_pool_id != _batch_pool_id:
                        break
                    # ── 批次中途耗尽守卫（ISSUE-302）──
                    if banner.is_exhausted:
                        break
                    spent = state.spend(pool.cost)
                    if spent is None:
                        break

                    # Banner.draw：路由到活跃池 + P55 聚合/调整/还原 + 保底旁路 + after_draw，
                    # 【不】评估 _check_transitions（单一触发点，ISSUE-001）
                    out = banner.draw(state, _pity_engine, pity_state, pool)
                    reward = out.reward
                    draw_pool_key = f"{banner.id}.{out.pool_id}"   # 全限定统计键（ISSUE-021）
                    pity_triggered = out.pity_triggered
                    triggered_pity_name = out.triggered_pity_name

                    # ── 逐抽结算（stats/collector 键统一为全限定，ISSUE-002）──
                    stats.on_draw(reward.id, draw_pool_key, pity_triggered,
                                  featured_hit=out.featured_hit)
                    if pity_triggered:
                        stats.pity_triggers += 1

                    rg = dict(reward.resources_gained or {})
                    # P63：卡片获得 + 溢出统一走 state.add_card() 管道
                    if reward.id != _NO_CARD_ID:
                        overflow = state.add_card(
                            reward.id, path="draw",
                            overflow_bands=self.card_overflow_map.get(reward.id),
                        )
                        for k, v in overflow.items():
                            rg[k] = rg.get(k, 0) + v
                    if rg:
                        for k, v in rg.items():
                            resources[k] = resources.get(k, 0) + v

                    # 池级保底计数器最大值（供 collector 记录）——ISSUE-108：从 DrawOutcome
                    # 抽前峰值取（banner.draw 在 after_draw 前采集），替代原读 get_counter
                    # （触发抽的 counter 在 after_draw 内已被 reset，原读恒低估 hard-90 峰值）
                    pool_counter_max = out.pity_counter_max

                    for k, v in spent.items():
                        total_consumed[k] = total_consumed.get(k, 0) + v
                    if rg:
                        for k, v in rg.items():
                            total_gained[k] = total_gained.get(k, 0) + v
                    combined_gained = dict(rg)
                    for k, v in _pending_wait_gains.items():
                        combined_gained[k] = combined_gained.get(k, 0) + v
                    _pending_wait_gains.clear()
                    collector.on_draw(
                        card_id=reward.id, pool=pool, spent=spent,
                        resources_gained=rg, pity_triggered=pity_triggered,
                        triggered_pity_name=triggered_pity_name,
                        pity_counter_max=pool_counter_max,
                        real_time=real_time, pity_state=pity_state,
                        combined_gained=combined_gained,
                        pool_key=draw_pool_key,
                    )

                    # ── 单抽粒度 emit——batch 内每抽一次（ISSUE-004）──
                    # 事件契约（§3.5 唯一真相）：banner_id / pool_id=全限定键 / card_id /
                    # pity_triggered / draw_index=stats.total_draws / state / collector
                    notifier.emit("after_draw",
                                  banner_id=banner.id,
                                  pool_id=draw_pool_key,
                                  card_id=reward.id,
                                  pity_triggered=pity_triggered,
                                  draw_index=stats.total_draws,
                                  state=state,
                                  collector=collector)

            elif _isinstance(action, NonDrawAction):
                self._apply_non_draw(action, banners, _pity_engine, pity_state)
                # 2026-11-02（用户裁决 2A）：非抽卡动作也是「动作」，计入总动作数。
                # 此前只由 on_draw / on_wait 累加，纯切换定轨流可以绕开动作型停止条件
                # （时间不推进、动作数不涨，只能等 max_iterations 兜底）。
                stats.total_actions += 1

            elif _isinstance(action, _WaitAction):
                rt_before = real_time
                # 2026-10-28（O5 §8.6 附带发现）：收益区间必须按**推进前**的时刻算。
                # `ScheduleResourceGain.compute` 用 `state.real_time` 作区间起点、再加
                # `elapsed_time` 作终点；此前先推进 `state.real_time` 再 compute，区间整体
                # 后移一个 duration（实测：0 点等 9.5 天、每日 100，得 0 而非 900）。
                #
                # 2026-11-22（P0-3）：等待最多推进到最近的状态等价段边界，
                # 到边界即结束本次等待并返回策略。边界包括收入日、资源到期、
                # Banner 开放/结束、time_window、停止条件时间与硬边界。
                rg = {}
                actual_duration = 0.0
                self._check_resource_expiries(
                    real_time, state, total_consumed, total_gained,
                    recorded_resource_expiries)
                if action.duration > 0:
                    # 等待动作最多推进到最近的“状态等价段”边界；到边界即
                    # 结束本次等待，回到循环重新问策略。切点包括：收入日、
                    # 资源到期、Banner 开放/结束、time_window、停止条件时间、硬边界。
                    boundaries = [real_time + action.duration]
                    boundaries.extend(
                        ret for rid, ret in self.resource_expiry_times_sorted
                        if rid not in recorded_resource_expiries and ret > real_time
                    )
                    for _b in banners.values():
                        for _t in (_b.available_from, _b.available_until):
                            if _t is not None and _t > real_time:
                                boundaries.append(_t)
                        for _rule in _b.lifecycle:
                            if (_rule.condition == 'time_window'
                                    and _rule.at_value > real_time):
                                boundaries.append(_rule.at_value)
                    if _resource_gain:
                        _next_gain = _resource_gain.next_boundary(real_time)
                        if _next_gain is not None and _next_gain > real_time:
                            boundaries.append(_next_gain)
                    if _hard_end_time > real_time:
                        boundaries.append(_hard_end_time)
                    _stop_boundary = _stop.next_boundary(state)
                    if _stop_boundary is not None and _stop_boundary > real_time:
                        boundaries.append(_stop_boundary)

                    step = min(boundaries) - real_time
                    if step > 0:
                        actual_duration = step
                        if _resource_gain:
                            rg_step = _resource_gain.compute(step, state)
                            for k, v in rg_step.items():
                                resources[k] = resources.get(k, 0) + v
                                total_gained[k] = total_gained.get(k, 0) + v
                                _pending_wait_gains[k] = (
                                    _pending_wait_gains.get(k, 0) + v)
                                rg[k] = rg.get(k, 0) + v
                        real_time += step
                        state.real_time = real_time
                        self._check_resource_expiries(
                            real_time, state, total_consumed, total_gained,
                            recorded_resource_expiries)

                        # 时间窗口/生命周期按边界结算；用当前时刻重算可用 Banner，
                        # 否则刚刚 available_from 的 Banner 不在旧 active_banners 里，
                        # 它的 time_window 会晚一个切点才生效。
                        for _b in banners.values():
                            if _b.is_available(state.real_time):
                                _b._check_transitions(real_time=state.real_time)
                        for _bid, _bet in banner_end_times_sorted:
                            if (_bid not in recorded_banner_ends
                                    and real_time >= _bet):
                                _banner_obj = banners.get(_bid)
                                if _banner_obj is not None:
                                    _banner_obj._exhaust()
                                collector.on_banner_end(
                                    _bid, dict(resources), pity_state.to_dict())
                                recorded_banner_ends.add(_bid)

                # ── 等待期纯时间条件评估（ISSUE-003）：仅 time_window 可能在此满足 ──
                for b in banners.values():
                    if b.is_available(state.real_time):
                        b._check_transitions(real_time=state.real_time)

                # P77：资源到期结算先于 banner 快照（ISSUE-306：快照须含转换收尾结果）
                self._check_resource_expiries(
                    real_time, state, total_consumed, total_gained, recorded_resource_expiries)

                for bid, bet in banner_end_times_sorted:
                    if bid not in recorded_banner_ends and real_time >= bet:
                        banner_obj = banners.get(bid)
                        if banner_obj is not None:
                            banner_obj._exhaust()      # 时间窗口过期即永久关闭（ISSUE-001）
                        collector.on_banner_end(bid, dict(resources), pity_state.to_dict())
                        recorded_banner_ends.add(bid)

                stats.on_wait(actual_duration)

                collector.on_wait(
                    duration=actual_duration, resources_gained=rg,
                    real_time_before=rt_before, real_time_after=real_time,
                )

            else:
                raise ValueError(f"Unknown action type: {action}")

            # P77：资源到期结算先于 banner 快照（ISSUE-306）
            self._check_resource_expiries(
                real_time, state, total_consumed, total_gained, recorded_resource_expiries)

            for bid, bet in banner_end_times_sorted:
                if bid not in recorded_banner_ends and real_time >= bet:
                    banner_obj = banners.get(bid)
                    if banner_obj is not None:
                        banner_obj._exhaust()
                    collector.on_banner_end(bid, dict(resources), pity_state.to_dict())
                    recorded_banner_ends.add(bid)

            # 生命周期 exhaust_banner / max_draws 提前终结：在动作结束的同一时刻
            # 补快照，不能等到名义 available_until。
            for bid, banner_obj in banners.items():
                if bid in recorded_banner_ends:
                    continue
                if banner_obj.is_exhausted:
                    collector.on_banner_end(
                        bid, dict(resources), pity_state.to_dict())
                    recorded_banner_ends.add(bid)

        state.real_time = real_time
        state.resources = resources

        # P77：循环收尾的资源到期结算（ISSUE-306 同序：先资源后 banner 快照）
        self._check_resource_expiries(
            real_time, state, total_consumed, total_gained, recorded_resource_expiries)

        for bid, bet in banner_end_times_sorted:
            if bid not in recorded_banner_ends and real_time >= bet:
                banner_obj = banners.get(bid)
                if banner_obj is not None:
                    banner_obj._exhaust()
                collector.on_banner_end(bid, dict(resources), pity_state.to_dict())
                recorded_banner_ends.add(bid)

        result = collector.get_result()
        result.total_consumed = total_consumed
        # P58（M5-serial，方案 C）：on_bonus 已把 milestone 资源并入 result.total_gained
        # （对象字段），此处须【合并】而非覆盖——局部 total_gained（仅正常产出 + 等待收益）
        # 直接赋值会整体覆盖、丢失 milestone 资源。
        merged = dict(total_gained)
        for k, v in result.total_gained.items():
            merged[k] = merged.get(k, 0) + v
        result.total_gained = merged
        result.total_draws = stats.total_draws
        result.total_waits = stats.total_waits
        result.pity_triggers = stats.pity_triggers
        result.final_resources = dict(resources)
        result.final_time = real_time
        # ── P79（阶段 3）：迭代数与告警。原 AUDIT-BREAK-2 约束「写入点必须在
        # 紧凑分支内」，因当时另一条路径返回逐抽记录列表，向 list 赋属性即
        # AttributeError。P81（2026-09-17）删除该路径后此处已无条件，
        # 注释保留作沿革记录。──
        # 2026-10-28（D 面 S4）：终局 PityState 落盘——此前该字段恒空，
        # 早停时连 banner_end_pity_states 也没有，整场终局状态无处可取。
        result.initial_counts = dict(_initial_counts)
        try:
            result.final_pity_state = pity_state.to_dict()
        except Exception:  # pragma: no cover - 快照失败不影响结果
            result.final_pity_state = {}
        result.iterations = _iterations
        if _zero_progress_msg is not None:
            result.warnings.append(_zero_progress_msg)
        # 2026-10-28（全系统排查 B1）：零抽数的终局诊断。此前「零资源 + smart」静默返回
        # 空结果（draws=0、warnings=[]），用户无法区分「资源不足 / 目标已达成 / 策略不匹配」。
        # 只对「有未达成目标」的零抽告警，避免误杀「初始持有已达标所以不抽」的合法结果。
        if stats.total_draws == 0:
            try:
                _unmet = self.target_cards.get_unfinished_targets(initial_state)
            except Exception:  # pragma: no cover - 诊断失败不影响模拟结果
                _unmet = []
            # 只在「资源确实不足以支付任一池成本」时告警：目标未达成但策略主动不抽
            # （如 target_hunting 的合法枯竭态）不应误报。
            _res0 = dict(getattr(initial_state, 'resources', {}) or {})
            _affordable = any(
                all(_res0.get(rid, 0) >= amt for rid, amt in opt.items())
                for _b in banners.values() for _p in _b.pools.values()
                for opt in (getattr(_p, 'cost', None) or [])
            )
            if _unmet and not _affordable:
                result.warnings.append(
                    f"零抽数：目标未达成，但整场模拟一次都没有抽卡（初始资源 "
                    f"{_res0}，策略 {_strategy_key}）"
                    f"——初始资源不足以支付任一池成本，请检查 [resources].initial 与池成本")
        if _stop_reason == 'exhausted':
            # 第三类失效信号：迭代预算耗尽（含 max_iterations <= 0 的零迭代情形）。
            # 此时循环既不触发零进度判据（签名每轮都在变）、也不报错，final_time
            # 会静默停在被截断处、_obtainable 系列 GDR 的分母随之失真。
            # 文案引用 _iterations 而非 iteration——后者在零迭代时未绑定。
            _gap_days = max(0.0, _hard_end_time - real_time) / 86400.0
            result.warnings.append(
                f"迭代预算耗尽：{max_iterations} 轮内停止条件未满足，final_time 停在"
                f"被截断处（迭代 {_iterations}，策略 {_strategy_key}，"
                f"距硬边界尚有 {_gap_days:.1f} 天）"
            )
        # P61（§3.13.1 / ISSUE-002）：pool_types 由推导属性填充，键为全限定 {banner_id}.{pool_id}
        result.pool_types = {
            f"{b.id}.{pk}": _derive_pool_type(p)
            for b in banners.values()
            for pk, p in b.pools.items()
        }
        result.strategy_name = type(self.strategy).__name__
        result.strategy_key = getattr(
            type(self.strategy), '_strategy_key',
            type(self.strategy).__name__
        )  # P69 ISSUE-007：策略注册 key，复合策略类回退为类名
        result.generated_at = time.time()
        return result


    def run_simulation_compact(
        self, initial_state: GachaState, max_iterations: int = 100000,
    ) -> CompactResult:
        return self.run_simulation(
            initial_state, max_iterations=max_iterations,
            collector=CompactCollector(),
        )
