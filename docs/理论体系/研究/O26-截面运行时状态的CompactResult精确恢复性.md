# O26：截面运行时状态的 CompactResult 精确恢复性

> 状态：工作稿，2026-10-28
> 范围：只回答一个问题：给定 `CompactResult` $C$ 与截面标识 $k$，能否逐字段精确还原该截面的运行时状态对 $S_k=(G_k,P_k)$。不涉及 GDR（那是 O3 的题目）、不涉及统计等价性证明、不改代码与既有文档。
> 依据：`gacha_simulator/core/result_types.py`（32 字段）、`core/collector.py`（四个回调的写入面）、`core/state.py`（`GachaState` 六字段）、`core/pity_primitives.py`（`PityState` 三层结构）、`core/pity_tracker.py`（各零件的 `state_keys()`）、`core/pity.py`（骨架相位、preset、`_build_pity_state_init`）、`core/banner.py`（banner 运行时状态）、`core/milestone.py`（里程碑计数器）、`service/gacha_service.py`（`run_simulation` 的初始化与快照时机）、`core/streaming.py`（聚合路径的字段裁剪）、[O3](O3-压缩充分性.md)。
> 标记：【定理】【命题】【引理】【反例】【事实】【推测】。本文不引用外部文献，理由见 §11；凡标【事实】者均可在本工作区逐行核对，凡标【推测】者均已说明推断依据。

---

## 0. 结论摘要

1. **【定理 1】终端截面可恢复。** 第 $T$ 抽之后（含等待期结束）的 $S_T$ 可以由 $C$ 逐字段还原，唯一例外是 `total_actions`：它的值根本不进 $C$。`final_resources`、`final_pity_state`、`final_time`、`initial_counts` 四个字段合起来已经是终端截面的一份完整快照。
2. **【定理 2】banner 检查点截面在给定配置时可恢复，但时间戳不可。** 资源与保底状态由 `banner_end_resources` / `banner_end_pity_states` 逐字记录；`real_time` 不在快照里，只能由「配置给出的关闭时刻 + 事件时间线」反推。仅凭 $C$ 时连「第 $k$ 个结束的 banner 是哪一个」都无法判定。
3. **【反例 3】banner 边界时间戳有真反例。** 两条运行的 31 个轨迹字段完全相同（含 `banner_end_*` 与 `final_time`），检查点却分别落在第 6 天与第 9 天。原因是快照不含时间，而两个不同的 `end_day` 可以落在同一个「事件间隙」的两侧。
4. **【定理 3】pool 边界与任意第 $k$ 抽的 $P_k$ 可由重放恢复，但带两个前提。** 在配置不含 `rotating_cr*`（唯一在抽前消耗随机数的类型）、且轨迹不含 `NonDrawAction` 时，以 $C$ 的逐抽列驱动保底引擎重放，$O(T\cdot\lvert P\rvert)$ 时间、$O(\lvert P\rvert)$ 空间即可得到精确的 $P_k$。两个前提各对应一个真实缺口。
5. **【定理 4】无条件下 $R_k$ 不存在，连 $R_k^{\theta}$ 也不存在。** 【反例 2】给出同一配置、同一抽卡序列、31 个轨迹字段全同、但第 1 抽后 `cr_intercepted` 一真一假的两条轨迹。差别来自抽前那次 `random.random()`，它没有任何记录面。
6. **【命题 5】截面状态的键集本身不可判定。** `_effective` / `_retired` / `triggers` 按需创建，$P_k$ 的键集随 $k$ 变化，且不能由 `final_pity_state` 的键集外推。
7. **【命题 6】`total_actions` 与 `extra_state` 是「值不在 $C$ 内」的字段。** 前者在引擎中从不被写（探针实测整场恒为初值），后者从不被读写。二者可证为沿轨迹恒定，因此「不可恢复」只损失一个常数，不损失轨迹信息。
8. **最小扩展很小。** 5 个标量/小字典字段（`initial_resources`、`initial_real_time`、`initial_total_actions`、`banner_end_times`、`pool_end_events`）加 2 个事件日志（`pity_rolls`、`non_draw_actions`），空间 $O(R+B+P+\#\text{CR 抽}+\#\text{切换})$。不需要 $O(T\cdot\lvert P\rvert)$ 的逐抽快照；快照只是「用空间换 $O(1)$ 查询」的可选项。
9. **对 P91 的结论是坏消息。** $S_k$ 不是「可喂回 `run_simulation` 继续跑」的充分状态：banner 运行时状态、`SimulationStats`、里程碑计数器、资源到期已结算集、全局 RNG 状态五类信息既不在 $S_k$ 也不在 $C$，而 `run_simulation` 还会无条件覆盖 `initial_counts`。见【命题 7】。

---

## 1. 问题、记号与 O3 的强度对比

### 1.1 三个表示与一个新对象

O3 已经把项目的压缩层级拆成三个记号，本文沿用：

| 记号 | 对象 | 定义位置 |
|------|------|----------|
| $\Phi_{\mathrm{full}}$ | `CompactResult` 的 32 个字段 | `core/result_types.py:13-53` |
| $\Phi_{\mathrm{agg}}$ | `extract_aggregate` 的 17 键字典 | `core/streaming.py:184-205` |
| $\Phi_{\mathrm{cum}}$ | 累积快照伪 compact | `core/gdr.py` |

本文多一个记号：

$$\Psi_k(x)=S_k=(G_k,P_k)$$

$\Psi_k$ 不是统计量，是**对象**：$G_k$ 是 `GachaState` 的字段元组，$P_k$ 是 `PityState` 的嵌套字典。它之所以值得单列，是因为它有一个 O3 三个表示都没有的性质：它是**可被引擎再次消费的输入**（`run_simulation` 接受的正是 `GachaState`，`PityEngine` 接受的正是 `PityState`）。O3 关心「读数算不算得出」，本文关心「对象交不交得回去」。

### 1.2 两种读法：表示自足与配置已知

题干写的是 $R_k:C\mapsto S_k$，字面上不允许读配置。这个限制很强，强到会把「保底阈值是多少」也划进未知。为了不让结论退化成一堆「因为不知道配置所以不知道」，本文把命题拆成两档：

- **$P_{\mathrm{id}}$（可辨识性，identifiability）**：是否存在 $R_k:\mathcal C\to\mathcal S_k$，使任意两条轨迹 $C$ 相同则 $S_k$ 相同。反例形式是「同 $C$、异 $S_k$」。
- **$P_{\mathrm{rec}}^{\theta}$（配置已知下的可重构性）**：是否存在 $R_k^{\theta}:\mathcal C\times\Theta\to\mathcal S_k$。反例形式是「同 $C$、同 $\theta$、异 $S_k$」。

两档的实践意义不同。$P_{\mathrm{rec}}^{\theta}$ 对应「给我这份结果和这份配置，能不能把样本状态算回来」，这是 P91 真正会用的形态；$P_{\mathrm{id}}$ 对应「结果文件能不能脱离配置单独解释」，这决定了 `StoredDataset` 之类的离线产物有没有自解释力。第 3 节的两张表分别按这两档给判定。

顺带说明：$P_{\mathrm{rec}}^{\theta}$ 的反例比 $P_{\mathrm{id}}$ 的反例难构造得多，也正因如此，本文把最强的那个反例（§5.3）放在同一配置下：它同时否掉两档。

### 1.3 与 O3 的强度对比（必读）

O3 的结论是「21 个 GDR 全部可由 $\Phi_{\mathrm{full}}$ 算出」，其定理 1 的证明方式是「每个计算函数只读 9 个字段，同输入同输出」。那个论证在本文的命题下**完全不成立**，原因不是证明写错了，而是两者的强度差三个量级：

| 维度 | O3 的命题 | 本文的命题 |
|------|-----------|------------|
| 输出类型 | 实数（标量泛函值） | 结构化对象（含部分映射与键存在性） |
| 精度 | 两个实现算出同一个数，允许 $O(T)$ 重算 | 逐字段相等，含类型与浮点位级 |
| 时间分辨率 | 只问路径末端的值 | 问任意截面 $k$，且要区分 banner 检查点、pool 边界、抽末三种 |
| 对侧信息的态度 | 侧信息 $\psi$ 固定即可，缺了就「不能单独算出」 | 侧信息里多了**整份配置**，仍可能不够 |
| 反例强度 | 只需「同 $\Phi$、异 $\psi$」 | 需要「同 $\Phi$、同 $\theta$」才有说服力 |

一句话概括差别：O3 问的是 $\Phi$ 是不是某个泛函族的充分统计量；本文问的是 $\Phi$ 是不是**状态对象本身**的编码。前者允许「算得出来」，后者只允许「一模一样」。用 O3 的语言说，本文把 $P_{\mathrm{inf}}$ 从「泛函层面」抬到「对象层面」，抬升过程中会掉出新的反例（§5.3、§5.7），这些反例在 O3 的框架里根本不可见，因为统计泛函对它们不敏感。

还有一处记号上的继承与背离需要声明。O3 的 $\Phi_{\mathrm{full}}$ 是含 32 字段的整体；本文沿用该记号，但**把 `generated_at` 排除在等价判据之外**：它是 `time.time()`，两条运行的该字段必然不同，且与轨迹无关（`service/gacha_service.py:730`）。因此下文所有「逐字段相同」均指「31 个轨迹字段相同」，这一点在 §5 的每个反例里都会重述。

### 1.4 判定口径：什么叫「逐字段精确相等」

本文采用四条判据，缺一不可：

1. **值相等**，含类型：`True` 与 `1` 不等，`0` 与 `0.0` 不等（`PityState` 的值域含 `bool` / `int` / `str` / `None`）。
2. **键集相等**：$P_k$ 是部分映射，缺键与值为 `0` 不同。`PityState.to_dict()` 只输出当前存在的键（`core/pity_primitives.py:183-184`），因此键集是状态的一部分。
3. **浮点位级相等**：`resources` 的值是 `float`，$0.1+0.2\neq 0.3$ 在 IEEE-754 下成立，故「公式反推」与「逐位相同」不是一回事（§4.2）。
4. **命名空间集合相等**：`X_soft` 这类由零件声明的命名空间必须一并还原，否则 `Lifecycle.is_active` 会读到默认 `False`。

第 4 条不是吹毛求疵：`_active` 的默认值是 `False`（`core/pity_tracker.py:636-637`），漏一个命名空间就等于让该保底静默失效。

### 1.5 三类截面的准确定义

题干给的三类截面在实现里对应三种不同的事件，且**只有第一类有快照**：

| 类 | 名称 | 时刻定义 | $C$ 中的记录 |
|----|------|----------|--------------|
| 1 | banner 检查点 | 第一个满足 `real_time >= available_until` 的动作结束时刻 $t^{*}$ | `banner_end_resources[b]`、`banner_end_pity_states[b]` |
| 2 | pool 边界 | banner 内活跃池切换或池 `max_draws` 耗尽的那一抽之后 | 无专门记录，只能从 `draw_pool_ids` 的取值变化间接看出 |
| 3 | 第 $k$ 抽之后 | 第 $k$ 次 `on_draw` 返回时 | 逐抽列的第 $k$ 项 |

两类精度问题必须在这里说清，否则后面的结论会被误读：

**【事实】类 1 的时刻是「越界检查点」，不是名义结束时刻。** 快照在三个位置写入（`service/gacha_service.py:614-620`、`:636-642`、`:651-657`），三处都写作 `if real_time >= bet`。内置策略的 `next_event_wait` 会把等待截到 `available_until - real_time`（`core/strategy.py:241-249`），所以常规路径下 $t^{*}$ 恰好等于关闭时刻；但插件或自定义策略返回任意时长时，$t^{*}$ 会落在越界之后。探针 7 给出实测：步长 3 天、名义关闭 9.5 天时，检查点落在 12 天，快照里已经包含第 10 天到期的资源转换（$\{X:0,\ Y:1600\}$），而 9.5 天之前的最后一个事件（第 9 天）处状态是 $\{X:1600,\ Y:0\}$。这两个状态不是「同一个截面的两种写法」，而是不同时刻的两个状态。

**【事实】类 1 也可能根本不存在。** 早停（目标达成、迭代预算耗尽、零进度兜底）时 banner 未关闭，三处写入都不触发。探针 5A 实测：`banner_end_resources` 与 `banner_end_pity_states` 均为空字典，`final_pity_state` 有值。所以「第 $k$ 个 banner 正常结束」这个截面，在早停轨迹上不存在，不是「存在但不可恢复」。

---

## 2. 截面与状态的形式化

### 2.1 $G_k$：GachaState 的字段

`core/state.py:31-42` 定义六个字段。题干列了前五个，本文把 `extra_state` 一并纳入，因为它是 `GachaState` 的字段、会进 `clone()`，漏掉它会让「逐字段相等」这句话不成立。

| 字段 | 类型 | 谁写 | 沿轨迹是否变化 |
|------|------|------|----------------|
| `resources` | `Dict[str, float]` | 抽卡扣费、抽卡收益、溢出、等待收益、里程碑赠资源、资源到期结算 | 是 |
| `acquired` | `Dict[str, int]` | 仅 `add_card`（两处调用点） | 是，单调不减 |
| `acquired_by_path` | `Dict[str, Dict[str, int]]` | 仅 `add_card` | 是，单调不减 |
| `real_time` | `float` | 仅等待分支 | 是，单调不减 |
| `total_actions` | `int` | **无人写** | 否 |
| `initial_counts` | `Dict[str, int]` | 仅 `run_simulation` 首部，无条件覆盖 | 否（本场内恒定） |
| `extra_state` | `Dict[str, Any]` | **无人写** | 否 |

**【事实】`total_actions` 在引擎中零写入。** 全库对 `total_actions` 的引用只有三处：`core/state.py:37` 的字段定义、`:122` 的 `clone()`、以及 `service/gacha_service.py:21,28,44,56` 里 `SimulationStats.total_actions`（另一个对象）。探针 3 以 `GachaState(total_actions=7)` 入场，431 次 `check` 观测到的值集合恒为 $\{7\}$。这个字段既不进 `CompactResult`，也不随轨迹变化，所以它是一个**值不可恢复但可证恒定**的分量，见【命题 6】。

**【事实】`extra_state` 同样零写入。** 全库只有字段定义与 `clone()` 的深拷贝两处。它对状态恢复不构成信息缺口，只是让「六字段全等」这句话需要一个额外字段来描述。

**【事实】`initial_counts` 由 `run_simulation` 覆盖。** `service/gacha_service.py:363-369` 从 `self.card_defs` 重新推导并**无条件赋值**，注释明确写了「不保留调用方预置的 `initial_counts`」。这条对第 8 节的续跑讨论是致命的，见【命题 7】。

### 2.2 $P_k$：PityState 的完整键表

`PityState` 是三层结构 `{命名空间: {键: 值}}`（`core/pity_primitives.py:158-194`）。命名空间有两类来源：保底名（每个 `PityDef.name`），以及零件声明的派生命名空间（三个 `_soft` 类型各产生一个 `X_soft`，由 `NamespaceTracker` 声明，见 `core/pity_tracker.py:558-573`）。

键的完整清单不能靠读构造产物得到：探针 2 显示，13 个类型构造完成时 `PityState` 里只有 `_active` 一个键，其余全部延迟创建。正确的枚举口径是「三族 `state_keys()` 的并集 + 生命周期键 + 外部写入键」：

| 键 | 类型 | 写入方 | 声明方 | 初值来源 |
|----|------|--------|--------|----------|
| `counter` | `int` | `CounterTracker.advance` / `commit` | trackers | `PityDef.counter_init`（`_build_pity_state_init`） |
| `guaranteed` | `bool` | `FlagTracker.commit` | trackers | `PityDef.guaranteed_init`（仅 rotating 族） |
| `cr_counter` | `int` | `StreakTracker.commit` | trackers | 0（延迟创建） |
| `cr_intercepted` | `bool` | `StreakTracker.prepare` | trackers | 无初值，按需创建 |
| `forced_loss` | `bool` | `FlagTracker.commit` | trackers | `False`（truthy 规则下不预建） |
| `fate_points` | `int` | `FateTracker.commit`、`NonDrawAction` | trackers | `PityDef.fate_points_init` |
| `losses` | `int` | `FateTracker.commit`、`NonDrawAction` | trackers | 0 |
| `lost_rotating` | `bool` | `FateTracker.commit`、`NonDrawAction` | trackers | 0 |
| `selected_card` | `str \| None` | `NonDrawAction`、`_build_pity_state_init` | **无零件声明**（`_EXTERNAL_STATE_KEYS` 白名单） | `PityDef.selected_card_init` |
| `triggers` | `int` | `FiniteActive._count_triggers` | lifecycle | 0 |
| `_active` | `bool` | `Lifecycle.initialize` / `deactivate` / 引擎激活传播 | lifecycle（`invariants._LIFECYCLE_KEYS`） | `True`（`Always` 维） |
| `_retired` | `bool` | `Lifecycle.deactivate` | 同上（白名单） | 无，退役时写入 |
| `_effective` | `bool` | `Pity.before_draw` | trackers（仅 `reset="on_effective"`） | 无，抽前清除、生效时置位 |

三处容易记错的地方，逐条钉住：

- `selected_card` 不在任何零件的 `state_keys()` 里（`core/pity_primitives.py:226-243` 专门为它开了外部白名单）。它的写入者是策略层的 `NonDrawAction`（`service/gacha_service.py:332-341`），与抽卡无关。
- `_retired` 不在任何 `Lifecycle.state_keys()` 返回值里（基类返回 `()`，`FiniteActive` 只返回 `('triggers',)`），但 `Lifecycle.deactivate` 会写它（`core/pity_tracker.py:653-659`），invariants 层靠 `_LIFECYCLE_KEYS` 兜住（`core/invariants.py:93-97`）。恢复时必须一并还原，否则「已退役」的保底会被激活传播复活。
- `X_soft` 命名空间只有一个键 `_active`（`NamespaceTracker.state_keys()` 返回 `()`，`_active` 由 `Lifecycle.initialize` 的推广作用域写入）。

### 2.3 $S_k$ 的形式化定义

给定轨迹 $x=(\theta,\sigma,\omega)$（配置、随机源、动作序列），第 $k$ 类截面定义为

$$S_k(x)=\bigl(G_k(x),P_k(x)\bigr),\qquad G_k\in\mathcal G,\ P_k\in\mathcal P$$

其中 $\mathcal G=\mathrm{Res}\times\mathrm{Acq}\times\mathrm{Path}\times\mathbb R_{\ge0}\times\mathbb N\times\mathrm{Counts}\times\mathrm{Any}$，$\mathcal P$ 是「命名空间到部分键映射」的全体。可恢复性定义为：

**【定义 1】** 若存在映射 $R_k$ 使 $\forall x\in\mathcal X: R_k(\Phi(x))=S_k(x)$（按 §1.4 的四条判据），称 $S_k$ 在 $\Phi$ 下**可辨识**，记 $P_{\mathrm{id}}(k)$ 成立。把 $\Phi$ 换成 $(\Phi,\theta)$ 且 $\theta$ 固定时成立，记 $P_{\mathrm{rec}}^{\theta}(k)$ 成立。

注意 $P_{\mathrm{rec}}^{\theta}(k)$ 与 $P_{\mathrm{id}}(k)$ 互不蕴含：配置已知是更强的输入，但反例可以只依赖配置相同这一档（§5.3 就是这种反例，它同时否掉两档）。

### 2.4 $C$ 的字段分组

32 个字段按「对状态恢复的作用」分七组（括号内为字段数）：

| 组 | 字段 | 对 $S_k$ 恢复的作用 |
|----|------|---------------------|
| A 逐抽列（9） | `draw_card_ids`、`draw_pool_ids`、`draw_times`、`draw_pity`、`draw_pity_names`、`draw_pity_counter_max`、`draw_resources_consumed`、`draw_resources_gained`、`wait_durations` | 提供抽卡序列、时刻、资源增量、保底触发名单 |
| B 聚合（7） | `total_consumed`、`total_gained`、`card_counts`、`initial_counts`、`pool_draw_counts`、`pool_card_counts`、`pool_pity_counts` | 提供守恒式的两端、持卡总量 |
| C 计数（5） | `total_draws`、`total_waits`、`pity_triggers`、`iterations`、`warnings` | 只用于一致性校验 |
| D 终局（3） | `final_resources`、`final_time`、`final_pity_state` | 终端截面的直接快照 |
| E 边界（2） | `banner_end_resources`、`banner_end_pity_states` | banner 检查点的直接快照 |
| F 归因（1） | `bonus_events` | 赠卡/赠资源的逐事件归因（含 `draw_index`） |
| G 元数据（5） | `pool_types`、`strategy_name`、`strategy_key`、`result_version`、`generated_at` | 与状态无关 |

$9+7+5+3+2+1+5=32$。分组的意义在于：D、E 两组是「对象快照」，A、B、F 三组是「过程账本」，C、G 是「容器元数据」。恢复算法的全部工作，就是把过程账本重放成对象快照，或者判断重放不可行。

### 2.5 信息流：$S_k$ 的每个分量依赖哪些轨迹事件

这张表是第 3 节判定的依据，也是全文的核心分析：

| $S_k$ 分量 | 依赖的轨迹事件 | $C$ 中的代理 | 缺口 |
|------------|----------------|--------------|------|
| `resources` | 扣费、抽卡收益、溢出、等待收益、赠资源、到期结算 | `draw_resources_consumed/gained`、`total_*`、`bonus_events`、`banner_end_resources` | 初值 $R_0$；到期结算的时刻 |
| `acquired` | 每次 `add_card` | `draw_card_ids`、`bonus_events`、`card_counts` | 无（单调可前缀） |
| `acquired_by_path` | 同上 + 路径标记 | 同上（路径由生产者唯一决定） | 无 |
| `real_time` | 每次等待 | `draw_times`、`wait_durations`、`final_time` | banner 检查点的 $t^{*}$ |
| `total_actions` | 无（恒不写） | 无 | 值不在 $C$ |
| `initial_counts` | 无（本场恒定） | `initial_counts` | 无 |
| `pity_state` | 每抽的 `before_draw`/`after_draw`、`NonDrawAction`、抽前 RNG | `draw_pity`、`draw_pity_names`、`draw_pity_counter_max`、E/D 快照 | 中间抽的键值；抽前 RNG；`NonDrawAction` |

这张表已经预示了全部结论：`acquired*` 与 `initial_counts` 是「可前缀」的，`resources` 与 `real_time` 是「可重放但有边界」的，`pity_state` 是「半个可重放」的，`total_actions` 是「值不在 $C$」的。

---

## 3. 逐分量可恢复性判定

### 3.1 主表（$P_{\mathrm{rec}}^{\theta}$，配置已知）

记号：**可** = 存在显式算法；**条件可** = 在列出的前提下可；**不可** = 有反例。三类截面分别为 $k_{\mathrm{B}}$（banner 检查点）、$k_{\mathrm{P}}$（pool 边界）、$k_{\mathrm{D}}$（第 $k$ 抽后）。

| 分量 | $k_{\mathrm{B}}$ | $k_{\mathrm{P}}$ | $k_{\mathrm{D}}$ | 依据 |
|------|------------------|------------------|------------------|------|
| `resources` | 可（快照逐字） | 可（守恒 + 重放，位级条件） | 可（同左） | 引理 2、§4.4 |
| `acquired` | 可（前缀，需 $t^{*}$） | 可（前缀） | 可（前缀） | 引理 1 |
| `acquired_by_path` | 可（同左） | 可 | 可 | 引理 1 |
| `real_time` | **条件可**（需 `banner_end_times` 或 $\theta$ 推 $t^{*}$） | 可（`draw_times`） | 可（`draw_times[k-1]`） | 反例 3、引理 3 |
| `total_actions` | **不可** | **不可** | **不可** | 命题 6 |
| `initial_counts` | 可 | 可 | 可 | `C.initial_counts` |
| `pity.counter` | 可（快照） | 可（重放） | 可（重放） | 定理 2、定理 3 |
| `pity.guaranteed` | 可（快照） | 可（重放） | 可（重放） | 同上 |
| `pity.cr_counter` | 可（快照） | 可（重放） | 可（重放） | 由抽卡序列与 `guaranteed` 决定 |
| `pity.cr_intercepted` | 可（快照） | **不可** | **不可** | 反例 2 |
| `pity.forced_loss` | 可（快照） | 可（重放） | 可（重放） | 事件驱动、无随机 |
| `pity.fate_points` | 可（快照） | **条件可**（需 `non_draw_actions`） | **条件可** | 反例 6 |
| `pity.losses` | 同上 | 同上 | 同上 | 同上 |
| `pity.lost_rotating` | 同上 | 同上 | 同上 | 同上 |
| `pity.selected_card` | 同上 | 同上 | 同上 | 同上 |
| `pity.triggers` | 可（快照） | 可（重放） | 可（重放） | 确定性 |
| `pity._active` | 可（快照） | 可（重放） | 可（重放） | 确定性 + `depends_on` 传播 |
| `pity._retired` | 可（快照） | 可（重放） | 可（重放） | 确定性 |
| `pity._effective` | 可（快照） | 可（重放） | 可（重放） | 确定性 |
| `pity` 键集 | 可（快照） | 可（重放） | 可（重放） | 命题 5 说明其随 $k$ 变化 |

### 3.2 次表（$P_{\mathrm{id}}$，仅凭 $C$）

| 分量 | $k_{\mathrm{B}}$ | $k_{\mathrm{P}}$ / $k_{\mathrm{D}}$ | 依据 |
|------|------------------|--------------------------------------|------|
| `resources` | 可（快照） | 可（守恒式，位级条件） | 引理 2 |
| `acquired` / `acquired_by_path` | **不可**（$t^{*}$ 未知，前缀无法定界） | 可（前缀） | 反例 3 的推论 |
| `real_time` | **不可** | 可（`draw_times`） | 反例 3 |
| `total_actions` | 不可 | 不可 | 命题 6 |
| `initial_counts` | 可 | 可 | 字段直读 |
| `pity_state` | 可（快照） | **不可** | 反例 2（同 $\theta$ 也不可，故 $P_{\mathrm{id}}$ 必不成立） |
| banner 的「第 $k$ 个」身份 | **不可**（无时间戳无法排序） | 不适用 | §4.5 备注 |

### 3.3 逐项说明

**`resources`。** 三条信息源：`banner_end_resources` 在类 1 上逐字给出；类 2/3 用守恒式 $R_0=F-\sum G+\sum S$ 反推初值再重放；类 1 的时间戳缺失不影响该分量（快照自带值）。唯一的技术风险是浮点：守恒式在实数域精确、在 IEEE-754 下不精确（§4.2）。整数资源（本项目的常态：成本 160、收益 60）在该式下逐位精确，探针 3 与探针 5A 实测 $95200+4800=100000$、$96800+3200=100000$ 均为精确值；但只要有任何一步产生非二进制可表示的小数，反推就会差最后几位。

**`acquired`。** 单调不减，每次增量都可归因到唯一事件：`add_card` 只有两个调用点（`service/gacha_service.py:543` 的 `path="draw"`、`core/milestone.py:213` 的 `path="milestone_gift"`）。因此 $k$ 处的 `acquired` 等于「前 $k$ 个 `draw_card_ids` 的计数」加「`draw_index < k` 的 `bonus_events` 卡计数」。探针确认 `bonus_events` 的 `draw_index` 是 0 基（`core/milestone.py:187-188` 传 `draw_index - 1`）。

一个必须处理的哨兵：`card_counts` 会把空抽也计进去。`CompactCollector.on_draw` 无条件执行 `cc[card_id] = cc.get(card_id, 0) + 1`（`core/collector.py:85-86`），而 `state.add_card` 只在 `reward.id != _NO_CARD_ID` 时调用（`service/gacha_service.py:542-548`）。资源池的空抽因此会在 `card_counts` 留下 `_no_card` 键而不进 `acquired`。终端的 `acquired` 等于 `card_counts` 去掉该哨兵；若某张配置卡的 id 恰为 `_no_card`（`core/pool.py:8`），该还原不可判定，属配置层禁忌。

**`acquired_by_path`。** 唯一的坏消息是路径词表有四个值（`draw` / `milestone_gift` / `exchange` / `event_gift`，见 `core/state.py:139`），但生产者只有两个。所以「路径不可恢复」这个担心不成立：路径是生产者的函数，不是随机的。这一类分量在 O3 的框架里根本不会被问，因为 GDR 不读它。

**`real_time`。** 类 3 上它直接等于 `draw_times[k-1]`，精确且 $O(1)$。类 2 上池切换发生在某抽的 `after_draw` 之后（`core/banner.py:288-316` 经 `after_draw` 订阅触发），故边界时刻就是那次抽的 `draw_times`；若切换由 `time_window` 在等待期触发，则时刻是某个等待的结束点，由引理 3 的时间线给出。类 1 上它不在快照里，只能由 $t^{*}$ 反推，而 $t^{*}$ 的判定依赖 `available_until`（配置）。【反例 3】证明仅凭 $C$ 时该值可相差数天。

**`total_actions`。** 见【命题 6】。三类截面一致不可恢复，且一致地「只差一个常数」。

**`initial_counts`。** `C.initial_counts` 就是 `run_simulation` 写进去的那份（`service/gacha_service.py:679`），本场恒定，故任意 $k$ 均可直读。这里有一个坑：它是「本场模拟的初始持有」，不是「抽到第 $k$ 抽时的持有」。后者要的是 `acquired`，不是它。

**`pity_state`。** 分三档：类 1 逐字快照；类 2/3 在 CR 与 `NonDrawAction` 两条缺口之外可由重放精确恢复；缺口内的键（`cr_intercepted` 与 targeted 族四键）不可恢复，且不可恢复性是本质的（【反例 2】给出同配置反例）。

### 3.4 快照缺失的四种形态

这一节把「快照在哪儿没有」讲穷，因为它是第 6 节字段设计的直接依据。

1. **早停导致类 1 整体缺失**（探针 5A）。目标达成、`max_iterations` 耗尽、零进度兜底三种收尾都不写 `banner_end_*`。
2. **无 `available_until` 的 banner 永不产生快照**。`banner_end_times_sorted` 只收 `available_until is not None` 的 banner（`service/gacha_service.py:405-410`），永久池不进该表。
3. **时间戳从不记录**。`on_banner_end` 只收 `resources` 与 `pity_state_dict` 两个参数（`core/collector.py:41-43`），`real_time` 不在签名里。这是【反例 3】的根因。
4. **pool 边界没有任何快照**。P61 把 `on_pool_end` 改成了 `on_banner_end`（`core/collector.py:42` 的注释），池级结束不再落盘。类 2 的全部信息只能从 `draw_pool_ids` 的取值变化间接看出。

还有一层「迟滞」需要说明：等待期收益不落在 `wait_durations` 里。`CompactCollector.on_wait` 只写 `duration`（`core/collector.py:98-99`），形参 `resources_gained` 被丢弃；那笔收益被 `_pending_wait_gains` 带到下一抽，并进 `draw_resources_gained` 的 `combined_gained`（`service/gacha_service.py:564-566`）。若轨迹以等待收尾，末段收益只出现在 `total_gained` 与 `final_resources`，逐抽列里没有。这不影响类 1/3 的恢复（类 1 有快照、类 3 的末抽之后没有截面），但会让「逐抽列求和 = `total_gained`」这个恒等式在尾部失效，恢复实现不能依赖它。

---

## 4. 充分性定理与恢复算法

### 4.1 引理 1：持卡分量的前缀可加性

**【引理 1】** 对任意截面 $k$，$G_k$ 的 `acquired` 与 `acquired_by_path` 是逐抽列与赠礼事件的前缀函数，且该函数可显式写出。

**证明。** `acquired` 的唯一写入点是 `GachaState.add_card`（`core/state.py:129-163`），全库只有两个调用点：`service/gacha_service.py:543`（`path="draw"`，条件是 `reward.id != _NO_CARD_ID`）与 `core/milestone.py:213`（`path="milestone_gift"`）。两者都发生在一次可定位的事件上：前者在 `collector.on_draw` 之前，后者在 `collector.on_bonus` 之前（`core/milestone.py:221-228`），并且 `bonus_events` 的每一条都带 0 基 `draw_index`。`add_card` 只做自增（`acquired[c] += 1`、`acquired_by_path[c][path] += 1`），没有减法、没有删除，故

$$G_k.\mathrm{acquired} = \mathrm{Counter}\bigl(\mathrm{draw\_card\_ids}[0..k-1]\setminus\{\text{哨兵}\}\bigr) + \mathrm{Counter}\bigl(\{\text{bonus 卡} \mid \mathrm{draw\_index} < k\}\bigr)$$

`acquired_by_path` 同式，把两个求和项分别打上 `draw` 与 `milestone_gift` 标签即可。路径词表里的 `exchange` / `event_gift` 没有生产者，故不构成不确定性。$\square$

引理 1 的实用价值在于它把「持卡恢复」降成 $O(k)$ 的前缀和，且**不需要重放模拟**。它的两个边界条件必须写进实现：哨兵 `_no_card` 要过滤（否则资源池的空抽会被算成一张卡）；`bonus_events` 的 `draw_index` 是 0 基（传参处已减 1）。

### 4.2 引理 2：资源守恒恒等式，及其在浮点下的失效

**【引理 2】** 设 $F$ 为 `final_resources`，$G=\sum_r$ `total_gained`$[r]$，$S=\sum_r$ `total_consumed`$[r]$，$R_0$ 为初值，则在实数域有

$$F = R_0 + G - S,\qquad\text{即}\qquad R_0 = F - G + S$$

**证明。** 穷举资源字典的全部写入点，共五处，每一处都同时记账到 $G$ 或 $S$：

1. 抽卡扣费 `state.spend(pool.cost)`（`service/gacha_service.py:522`）→ `total_consumed`（`:558-559`）。
2. 抽卡收益与溢出（`:540-551`）→ `total_gained`（`:560-562`）。
3. 等待期收益（`:598-604`）→ `total_gained`。
4. 里程碑赠资源（`core/milestone.py:206-210, 218-220`）→ `on_bonus` 并入 `total_gained`（`core/collector.py:133-137`）。
5. 资源到期结算（`service/gacha_service.py:224-252`）→ 源记 `total_consumed`、目标记 `total_gained`。

`spend` 的负数钳零（`core/state.py:73-78`）不改变恒等式：钳零只在扣费成功时不可能触发（`choose_cost_option` 已保证余额足够），唯一会走到钳零的是到期结算的「全额扣减」，其扣减额恰为余额。因此对整场模拟做望远镜求和即得 $F=R_0+G-S$。$\square$

**【命题 2】（浮点反例）** 引理 2 的逆式在 IEEE-754 下不是原位级精确的，且 $R_0$ 不可由 $(F,G,S)$ 唯一反推。

**证明（两个见证）。** 其一，非精确：取 $R_0=0.1$、$G=0.2$、$S=0$，则 $F=\mathrm{fl}(0.1+0.2)=0.30000000000000004$，而 $F-G+S=0.10000000000000003\neq 0.1$。其二，非单射：$\mathrm{fl}(0.1+0.2)=\mathrm{fl}(0.10000000000000002+0.2)=0.30000000000000004$，故两个不同的初值给出同一组 $(F,G)$，反推式返回的 $0.10000000000000005$ 两者都不是。$\square$

命题 2 的意义不在于「差几个 ulp」，而在于它决定了最小扩展里必须有一个 `initial_resources` 字段：只要初值直接给出，后续每一步都按原顺序累加，位级精确性就自动成立（重放顺序与原实现一致即可）。若坚持用闭式反推，则在整数资源域内（本项目的常态）恰好精确，在有小数收益的配置里不精确。

### 4.3 引理 3：事件时间线的可重建性

**【引理 3】** 给定 `draw_times`（非降）与 `wait_durations`（有序），存在算法在 $O(T+W)$ 时间内确定「每个等待落在哪两抽之间」，且除以下两种退化外该划分唯一：时长为 0 的等待；相邻且时长相同的等待之间的互换。

**证明。** 时间只在等待分支推进（`service/gacha_service.py:592-595`），抽卡不推进时间；`NonDrawAction` 也不推进。故第 $i$ 抽的时刻必等于「它之前所有等待时长之和」，即前缀和序列 $\{P_j=\sum_{l\le j}d_l\}$ 中的某一项。于是把 $P$ 与 `draw_times` 逐项对齐即可确定划分：对每个 $j$，若 $P_j$ 恰等于某个尚未分配的抽时刻 $t$，则该等待属于该抽之前。时长为 0 的等待不改变任何前缀和，故无法定位（其位置对状态无影响，只影响 `total_waits`）；相邻等长等待互换位置同样不改变任何前缀和，也不改变任何状态。$\square$

引理 3 是类 1 时间戳判定的工具：$t^{*}$ 落在事件时刻集合 $E=\{$`draw_times`$\}\cup\{P_j\}\cup\{t_0\}$ 内，只要知道 $t_0$ 与 `available_until` 就能定位。

### 4.4 定理 1：终端截面的精确恢复

**【定理 1】** 设 $T$ 为 `total_draws`，则 $S_T$ 的 `resources`、`acquired`、`acquired_by_path`、`real_time`、`initial_counts`、`pity_state` 六个分量均可由 $C$ 逐字段精确恢复；`total_actions` 不可恢复（其值不在 $C$ 内）。若调用方的初始状态取 `GachaState` 默认值（`total_actions=0`，生产入口全部如此），则 $S_T$ 六字段全等。

**证明。** 逐分量给出算法，再说明为何它是「精确」而非「近似」：

| 分量 | 算法 $A_T$ | 精确性依据 |
|------|-----------|------------|
| `pity_state` | `PityState.from_dict(C.final_pity_state)` | `run_simulation` 末尾对活对象取 `to_dict()`（`:680-683`），是终局状态的逐键副本 |
| `resources` | `dict(C.final_resources)` | 同一位置对活字典取副本（`:671`），且在全部到期结算之后（`:648-650`） |
| `real_time` | `C.final_time` | `:672`，与 `state.real_time` 同源 |
| `initial_counts` | `dict(C.initial_counts)` | `:679` 写入的正是本场推导值，且本场恒定 |
| `acquired` | 引理 1 在 $k=T$ 处 | 单调 + 归因唯一 |
| `acquired_by_path` | 引理 1 的路径版 | 同上 |
| `total_actions` | 无 | 【命题 6】：引擎零写入，$S_T$ 的该分量等于 $S_0$ 的该分量，而 $S_0$ 不在 $C$ 内 |

关键是时点对齐：`result.final_resources`、`final_pity_state`、`final_time` 三个赋值都在循环结束之后、并且在收尾到期结算之后（`:644-657` 在 `:659-672` 之前），而收尾结算只可能改 `resources`（`_settle_resource_expiry` 只调用 `state.spend` / `state.gain`）。故三者取到的是同一时刻的状态，不存在「资源是后一刻、保底是前一刻」的错位。$\square$

定理 1 有一个推论值得单列，因为它把 P91 的难度定位得很清楚：**终端截面的恢复几乎不需要新增字段**。需要补的只有 `total_actions`（一个整数）与 `extra_state`（通常是空字典）。第 6 节的最小扩展里，这两项占 $O(1)$。

### 4.5 定理 2：banner 检查点截面（给定配置）

**【定理 2】** 设 banner $b$ 产生了快照（即 `banner_end_pity_states` 含键 $b$），则给定 $\theta$ 时，检查点处的 `pity_state`、`resources`、`acquired`、`acquired_by_path`、`real_time`、`initial_counts` 可精确恢复；`total_actions` 不可。检查点时刻

$$t^{*}_b=\min\{e\in E: e\ge \mathrm{available\_until}(b)\}$$

在 $E$ 非空时唯一；对应的抽数

$$n^{*}_b=\bigl|\{i: \mathrm{draw\_times}[i]<t^{*}_b\}\bigr|+\mathbb 1\bigl[t^{*}_b\notin\{P_j\}\bigr]\cdot\bigl|\{i: \mathrm{draw\_times}[i]=t^{*}_b\}\bigr|$$

**证明。** 前两个分量的精确性是定义级的：`CompactCollector.on_banner_end` 写入的是 `dict(resources)` 与 `pity_state.to_dict()`（`core/collector.py:101-103`），即快照时刻的逐键副本。`real_time` 由引理 3 的 $E$ 定位：三处写入都是「动作结束后检查」，故 $t^{*}$ 必是某个动作的结束时刻（含初始时刻，当 `max_iterations <= 0` 时收尾块会在 $t_0$ 处直接写快照）。$n^{*}$ 的指示函数处理一个边界：若 $t^{*}$ 同时是某个等待的结束点与某抽的时刻，快照发生在该等待之后、该抽之前（等待分支内的检查在 `collector.on_wait` 与下一轮抽卡之前），故该抽不计入；唯一例外是 $t_0\ge \mathrm{available\_until}$ 且首个动作就是抽卡，此时快照在该抽之后。`acquired` 与路径分量由引理 1 在 $n^{*}$ 处取值。`total_actions` 同【命题 6】。$\square$

**【命题 3】（$t^{*}$ 与 $n^{*}$ 仅凭 $C$ 不可判定）** 存在两条轨迹使 31 个轨迹字段全同，而 $t^{*}$ 相差 3 天（【反例 3】）。故 $P_{\mathrm{id}}(k_{\mathrm{B}})$ 不成立；相应地，检查点处的 `acquired` 前缀也无法定界。

**备注（「第 $k$ 个」身份）** 类 1 的截面标识 $k$ 是「第 $k$ 个结束的 banner」。$C$ 只按 `banner_id` 存快照，不含时间戳，故 $k\mapsto b$ 的映射需要 $\theta$ 的 `available_until` 排序。这是一处容易被忽略的 $P_{\mathrm{id}}$ 缺口：即便每个快照本身是精确的，「哪一个是第 $k$ 个」仍不可知。

### 4.6 定理 3：任意截面的重放恢复（条件性）

**【定理 3】** 设配置 $\theta$ 已知，且满足

- **(H1)** 轨迹中每个抽前掷骰的结果已知。等价地：配置不含 `rotating_cr` / `rotating_cr_soft`，或这些类型的 `cr_intercepted` 已逐抽记录；
- **(H2)** 轨迹中的 `NonDrawAction` 序列已知（含其发生位置）。等价地：轨迹中不存在 `NonDrawAction`，或它已被记录；
- **(H3)** $P_0$ 已知。标准装配路径下 $P_0=f(\theta)$（`_build_pity_state_init` 与 `Pity.__init__` 的 `Lifecycle.initialize` 两处写入），故该项零成本。

则对类 2 与类 3 的任意截面 $k$，$P_k$、`resources`、`acquired`、`acquired_by_path`、`real_time`、`initial_counts` 均可精确恢复，时间 $O(T\cdot\lvert P\rvert)$、空间 $O(\lvert P\rvert)$。

**证明（归纳）。** 对 $i=1..k$ 归纳假设 $G_{i-1}$ 与 $P_{i-1}$ 已精确重建。第 $i$ 抽的转移是函数

$$(P_{i-1},G_{i-1})\mapsto(P_i,G_i)$$

其输入除状态外只有「抽卡事实」与三类外部写入：

1. **抽卡事实**：池键（`draw_pool_ids[i]`）、卡 id（`draw_card_ids[i]`）、稀有度与是否 featured（由 $\theta$ 的卡表推得，`PityEngine._infer_rarity` 与 `spec.featured_ids`）。全部可读。
2. **抽前随机**：全库唯一的抽前随机消费者是 `StreakTracker.prepare` 的 `random.random()`（`core/pity_tracker.py:439-450`）；其余 12 个类型的 Tracker 不消耗随机数（`CounterTracker` / `FlagTracker` / `FateTracker` 的相位里没有 `random`）。由 (H1) 该结果已知。
3. **外部写入**：只有 `NonDrawAction` 会从引擎之外改 `PityState`（`selected_card`、`fate_points`、`lost_rotating`、`losses`，见 `service/gacha_service.py:332-341`），由 (H2) 已知。`_active` 的依赖传播（`core/pity.py:2066-2076`）与 `_retired` 的写入（`:653-659`）都由引擎自身确定，不需外部输入。

`G_i` 的更新只依赖引理 1、引理 2 的账本与当抽的 `spent` / `combined_gained`（`draw_resources_consumed[i]` / `draw_resources_gained[i]`），故同步精确。保底的概率管道在重放中会读 `ctx.sim.owns()`（`NotOwnedModifier`），而它只依赖 `initial_counts` 与 `acquired`，二者已精确。于是每一步都是确定性函数，(H1)-(H3) 保证前提成立，归纳完成。$\square$

**推论 3.1** 对不含 `rotating_cr*` 且无 `NonDrawAction` 的配置（这是当前随包配置与绝大多数生产配置的形态），类 2 与类 3 的 $S_k$ 在给定 $\theta$ 时可精确恢复，**不需要任何逐抽快照**。

**推论 3.2** 对含 `rotating_cr*` 的配置，唯一不可恢复的键是 `cr_intercepted`；`cr_counter` 仍可恢复，因为它的转移只依赖「是否出 scope」「抽前 `guaranteed` 是否置位」「是否命中 featured」三个可观测量（`core/pity_tracker.py:420-429`）。这条区分很重要：它把「CR 类型整体不可用」缩小到「一个布尔键」。

### 4.7 三个算法的伪代码

**$A_T$（终端，$O(T)$ 时间，$O(\lvert P\rvert)$ 空间，不需要 $\theta$）**

    P_T      := from_dict(C.final_pity_state)
    G_T.res  := C.final_resources
    G_T.time := C.final_time
    G_T.init := C.initial_counts
    G_T.acq  := count(C.draw_card_ids) - {_no_card}  +  gift_counts(C.bonus_events)
    G_T.path := {"draw": count(C.draw_card_ids), "milestone_gift": gift_counts(...)}
    G_T.acts := S_0.total_actions        # 不在 C 内；生产入口恒 0

**$A_B$（banner 检查点，$O(T+W+B)$ 时间，需 $\theta$）**

    b        := 第 k 个结束的 banner（按 θ 的 available_until 排序）
    E        := sorted(draw_times ∪ prefix_sums(wait_durations) ∪ {t0})
    t_star   := min{e ∈ E : e ≥ available_until[b]}
    n_star   := |{i : draw_times[i] < t_star}| + (t_star ∉ wait_ends) * |{i : draw_times[i] = t_star}|
    P        := from_dict(C.banner_end_pity_states[b])
    G.res    := C.banner_end_resources[b]
    G.acq    := 引理1(n_star)
    G.time   := t_star
    G.init   := C.initial_counts
    G.acts   := 不可恢复

**$A_{\mathrm{replay}}$（类 2/3，$O(T·\lvert P\rvert)$ 时间，需 $\theta$ 且满足 H1-H3）**

    P := P_0(θ);  G := (R_0, {}, {}, t_0, 0, initial_counts, {})
    for i in 1..k:
        apply_non_draw_actions_at(i)          # H2
        P.before_draw(pool_key=draw_pool_ids[i], dist=θ 的卡表, sim=G)
        inject_roll(i, P)                      # H1：写入 cr_intercepted，替代掷骰
        P.after_draw(card=draw_card_ids[i])
        G.res  += combined_gained[i] - spent[i]
        G.acq  += 1 (若 draw_card_ids[i] ≠ _no_card)
        G.time := draw_times[i]
    返回 (G, P)

注意最后一行：重放必须用 `inject_roll` 覆盖 `StreakTracker.prepare` 的掷骰，否则重放本身会消费全局随机数并产生与原始轨迹不同的 `cr_intercepted`。这是实现上最容易写错的一处。

### 4.8 复杂度总表

| 机制 | 时间 | 空间 | 覆盖的分量 | 需要 $\theta$ |
|------|------|------|------------|---------------|
| 直读快照 $A_T$ | $O(T)$（构造前缀） | $O(\lvert P\rvert+R)$ | 终端六字段 | 否 |
| 直读快照 $A_B$ | $O(T+W+B)$ | $O(\lvert P\rvert+R)$ | banner 检查点五字段 | 是（$t^{*}$） |
| 前缀和 | $O(k)$ | $O(1)$ | `acquired`、路径 | 否 |
| 守恒反推 | $O(R)$ | $O(R)$ | `resources` 初值 | 否 |
| 重放 $A_{\mathrm{replay}}$ | $O(T\cdot\lvert P\rvert)$ | $O(\lvert P\rvert)$ | 全部（H1-H3 下） | 是 |
| 逐抽快照 | $O(1)$ 查询 | $O(T\cdot\lvert P\rvert)$ | 任意 $k$ | 否（但只限已记录的 $k$） |

---

## 5. 不可恢复性定理与反例

本节的每个反例都标明它打破了哪一档命题（$P_{\mathrm{id}}$ 还是 $P_{\mathrm{rec}}^{\theta}$），以及它依赖的轨迹差异是否落在 $C$ 之外。全部反例都在本工作区用探针脚本复现过；脚本不随文档提交，复现配方见 §9。

### 5.1 定理 4：中间截面的状态不可由 $C$ 与 $\theta$ 共同确定

**【定理 4】** 存在配置 $\theta$、两条轨迹 $x_1,x_2$ 与截面 $k=1$，使 $\Phi(x_1)=\Phi(x_2)$（31 个轨迹字段逐一相等）且 $S_1(x_1)\neq S_1(x_2)$。因此 $P_{\mathrm{id}}(1)$ 与 $P_{\mathrm{rec}}^{\theta}(1)$ 同时不成立。

**证明。** 由【反例 2】：同一份 TOML，唯一差别是随机种子，抽卡序列逐抽相同（20 抽全为 `up`），31 个轨迹字段全同，而 $P_1$ 的 `cr_intercepted` 一真一假。构造见 §5.3。$\square$

定理 4 的证明不依赖「配置不同」这一托词，这是它比【反例 1】强的地方。它的机制值得单独记下：**保底层有一个不落账的随机源**。`StreakTracker.prepare` 在 `before_draw` 掷一次骰（`core/pity_tracker.py:408-418`），结果写进 `cr_intercepted`；该键既不进 `draw_pity`（那是 `did_fire` 的聚合），也不进 `draw_pity_counter_max`（那是 `counter` 的最大值），更不进任何快照（除非恰好落在 banner 检查点或终局）。当被拦截与「自然出 UP」给出同一张卡时，两种世界在 $C$ 上完全同像。

### 5.2 反例 1：`counter`（同 $C$、异 $\theta$）

**构造。** 单 banner 单池，奖励 `up`(SSR,featured,0.05)、`std`(SSR,0.05)、`sr_a`(SR,0.15)、`r_a`(R,0.75)；两条 `hard` 保底：`p_ssr`(scope=ssr, threshold=300, counter_init=100) 与 `p_sr`(scope=sr, threshold=300, counter_init=0 或 40)；策略 `fixed_count(30)`，种子 7。

**观察。** 两条运行的 31 个轨迹字段逐一相等（差异列表为空，只余 `generated_at`）；而 $S_1$ 的 `p_sr.counter` 分别为 1 与 41。第 2 抽出 SR，两条运行的 `p_sr` 同时归零，此后轨迹完全重合，故终局与 `banner_end_*` 也相同。`draw_pity_counter_max` 没有泄漏这个差异，因为它是「该池全部保底 `counter` 的最大值」（`core/banner.py:251-255`），而 `p_ssr` 的 101、102、103、104 始终压过 `p_sr` 的 41 到 43。

**结论。** 打破 $P_{\mathrm{id}}$。不打破 $P_{\mathrm{rec}}^{\theta}$：配置里写着 `counter_init=40`，$R^{\theta}$ 用得到它。这个反例的用途是说明「多保底共存时 `draw_pity` 加 `draw_pity_counter_max` 不足以确定每个保底的 `counter`」，这正是题干点名的那条候选反例，此处给出实测版本。

### 5.3 反例 2：`cr_intercepted`（同 $C$、同 $\theta$、同抽卡序列）

**构造。** 单 banner 单池，唯一奖励 `up` 概率 1.0（`Pool.random` 为 `False`，`Pool.draw` 不消耗随机数，见 `core/pool.py:164-177`）；保底 `rotating_cr`，`cr_counter_threshold=3`、`cr_base_rate=0.5`；策略 `fixed_count(20)`；只改种子。

**观察。** 种子 1 到 60 分成两个等价类：31 个种子给出逐字段相同的 $C$，29 个给出另一个逐字段相同的 $C$（两类之间的差异只在终局的 `cr_intercepted`）。在同一类内部任取两个种子（例如 1 与 2），$C$ 的 31 个字段全同，抽卡序列全同（20 张 `up`），而

$$S_1^{(1)}:\ \texttt{cr\_intercepted}=\mathrm{True},\qquad S_1^{(2)}:\ \texttt{cr\_intercepted}=\mathrm{False}$$

两条轨迹在第 2 抽之后重新重合（下一次 `prepare` 覆盖该键），终局相同，故差异既不出现在 `final_pity_state`，也不出现在 `banner_end_pity_states`。

**结论。** 同时打破 $P_{\mathrm{id}}$ 与 $P_{\mathrm{rec}}^{\theta}$。这是全文最强的一个反例：配置已知、抽卡序列已知、终局已知，中间截面的一个布尔键仍然不可判定。它的机制是纯粹的「未记录随机源」，与阈值、与配置细节无关，因此无法靠「多存一点配置」补救，只能靠记录掷骰结果或记录该键。

### 5.4 反例 3：banner 检查点的时间戳（同 $C$、异 $t^{*}$）

**构造。** 单 banner、单池（唯一卡 `up`，概率 1.0）、初始 $X=1000$、无收益规则；自定义策略每步返回 `WaitAction(3 天)`；停止条件恒为假，`max_iterations=4`；只改 `end_day`：4.0 与 6.5。

**观察。** 两条运行的 31 个轨迹字段逐一相等：`wait_durations` 都是四个 259200，`final_time` 都是 1036800，`banner_end_resources` 都是 $\{X:1000\}$，`banner_end_pity_states` 与 `final_pity_state` 都是 $\{p:\{\_active:\mathrm{True}\}\}$，抽卡列全空。差异只在被丢弃的那一维：检查点时刻。前者的事件时刻是 0、3、6、9、12 天，第一个 $\ge 4$ 天的是第 6 天；后者第一个 $\ge 6.5$ 天的是第 9 天。于是 $S_{k_{\mathrm{B}}}$ 的 `real_time` 分别是 518400 与 777600，相差 3 天。

**结论。** 打破 $P_{\mathrm{id}}$；不打破 $P_{\mathrm{rec}}^{\theta}$（配置给了 `end_day`，$A_B$ 可算）。这个反例同时说明：即使快照本身逐字精确，「第 $k$ 个结束的 banner 是哪一只、它何时结束」仍是 $C$ 之外的信息。它还顺带否掉了类 1 上 `acquired` 的 $P_{\mathrm{id}}$ 可行性：$n^{*}$ 取决于 $t^{*}$，$t^{*}$ 不可判定，前缀就无法定界。

### 5.5 反例 4：早停时类 1 整体缺失

**构造。** 单 banner（`end_day=30`）、单池 100% `up`、目标 `quantity=1`、策略 `fixed_count(20)`、`max_iterations=25`。

**观察。** 20 抽 5 次等待后迭代预算耗尽，`real_time=432000`（第 5 天）小于第 30 天的关闭时刻，故 `banner_end_resources` 与 `banner_end_pity_states` 都是空字典，而 `final_pity_state` 有值。

**结论。** 这是「截面不存在」而非「截面不可恢复」，二者在工程上的处置完全不同：前者要求恢复器承认「没有这个 $k$」，后者要求补充字段。一个把 `banner_end_pity_states[b]` 当作必然存在的实现，会在早停样本上抛 `KeyError`，或更糟，静默回退到空状态。

### 5.6 反例 5：pool 边界没有任何快照

**构造。** 单 banner 双池（`main` 与 `sub`），生命周期规则 `pool_draws(main, 5) → switch_to(sub)`；策略 `fixed_count(10)`。

**观察。** $C$ 里能看到 `draw_pool_ids` 由 $$[\texttt{b.main}\times 5,\ \texttt{b.sub}\times 5]$$ 组成，故「边界发生在第 5 抽之后」是可判定的；但第 5 抽之后的 $P_5$ 没有任何记录面，只能按定理 3 重放。若配置含 `rotating_cr*` 或轨迹含 `NonDrawAction`，重放不可行，$P_5$ 不可恢复。更极端的一种形态：切换后没有任何抽卡（例如切换后立即早停），此时连「发生过切换」都不出现在 `draw_pool_ids` 里，只有 `pool_draw_counts` 少一个键这一间接迹象。

**结论。** 类 2 的「边界位置」通常可辨识，「边界状态」不可直接读，必须重放或新增 `pool_end_events`。这是最小扩展里唯一无法用「多存一个标量」解决的一类，也是本文建议把 `pool_end_events` 列入字段集的理由。

### 5.7 反例 6：`NonDrawAction` 完全不可见

**构造。** targeted 保底，`selected_card_init="A"`，`switch_resets_progress=true`，`fate_threshold=99`（永不触发）；策略在第 1 抽后发 `switch_epitomized_target(B)`，第 2 抽后发 `switch_epitomized_target(A)`（切回）。两抽之间不出 SSR（`fate_points` 不漂移）。

**观察。** `NonDrawAction` 不写 collector、不推进时间、不消耗资源（`service/gacha_service.py:589-590` 只调用 `_apply_non_draw`）。故 $C$ 与「从未切换」的那条轨迹逐字段相同；而 $S_1$ 的 `selected_card` 分别是 `B` 与 `A`，$S_2$ 及之后重新重合。

**结论。** 打破 $P_{\mathrm{id}}$ 与 $P_{\mathrm{rec}}^{\theta}$（若未记录该动作）。构造要点是「瞬时差异」：任何持续到终局的差异都会经 `final_pity_state` 泄漏进 $C$，因此这类反例必须自带「切回」动作。这也解释了为什么 `selected_card` 在类 1 上可恢复（快照）而在类 3 上不可（除非记录动作）。

### 5.8 命题 5：截面状态的键集不可判定

**【命题 5】** $P_k$ 的键集不是常数，且不能由 `final_pity_state`（或任一快照）的键集外推。

**证明（实测）。** 探针 5B：`hard`(threshold=5, `reset="on_effective"`, `max_triggers=2`)、40 抽。逐抽键集为

| 起始抽 | 键集 |
|--------|------|
| 1 | $\{\_active,\ counter\}$ |
| 5 | $\{\_active,\ \_effective,\ counter,\ triggers\}$ |
| 6 | $\{\_active,\ counter,\ triggers\}$ |
| 10 | $\{\_active,\ \_effective,\ \_retired,\ counter,\ triggers\}$ |

第 1 抽的键集是终局键集的真子集，故「照抄 final 的键集再填值」会在 $k=1$ 处多出三个键，违反 §1.4 判据 2。反方向也不成立：`_effective` 只在该保底生效的抽上存在，若某截面上它恰好存在而终局不存在，照抄会漏键。$\square$

命题 5 有一个副作用值得登记：第 10 抽之后 `_effective` 一直留在 `PityState` 里，因为退役后 `before_draw` 在 `is_active` 处早退（`core/pity.py:960-966` 的清除段在早退之后），清除语句再也执行不到。这个「残留」是确定性的，重放能复现，但它让 `_effective` 的语义从「本抽是否生效」退化为「退役前最后一抽是否生效」。不影响可恢复性，影响可解释性。

### 5.9 命题 6：`total_actions` 与 `extra_state` 的值不在 $C$ 内

**【命题 6】** 对三类截面的任意 $k$，`total_actions` 与 `extra_state` 的值都不可由 $C$ 恢复；二者沿轨迹恒定，故不可恢复性只损失一个常数（生产入口下分别是 0 与空字典）。

**证明。** 值不可恢复：`CompactResult` 的 32 个字段里没有任何字段由这两个值派生，也没有任何字段在写入时读取它们（引用点见 §2.1）。恒定：`total_actions` 在引擎中零写入（探针 3：入场置 7，431 次观测恒为 7），`extra_state` 零读写。$\square$

这条命题解释了为什么第 6 节的最小扩展里 `initial_total_actions` 是 $O(1)$ 的一个整数：它不是「为了恢复轨迹」，而是「为了恢复这个字段本身」。若接受「`total_actions` 恒等于调用方传入值、生产入口恒 0」这一约定，该字段可以省掉，代价是 $S_k$ 的严格六字段全等在自定义调用方下不成立。

### 5.10 反例强度汇总

| 反例 | 打破 $P_{\mathrm{id}}$ | 打破 $P_{\mathrm{rec}}^{\theta}$ | 差异落在 $C$ 之外的哪一维 | 补救 |
|------|------------------------|----------------------------------|---------------------------|------|
| 1 `counter` | 是 | 否 | 配置的 `counter_init` | 记录配置即可 |
| 2 `cr_intercepted` | 是 | **是** | 抽前掷骰结果 | 记录掷骰结果 |
| 3 检查点时刻 | 是 | 否 | `available_until` 与事件间隙 | 记录 `banner_end_times` |
| 4 早停缺快照 | 不适用 | 不适用 | 截面本身不存在 | 承认缺失 |
| 5 pool 边界 | 是（状态） | 是（含 CR 时） | 池级快照 | 记录 `pool_end_events` 或重放 |
| 6 `NonDrawAction` | 是 | **是** | 动作序列 | 记录动作 |
| 7 浮点反例 | 是（$R_0$） | 是（$R_0$） | 运算顺序 | 记录 `initial_resources` |

### 5.11 反例 7：浮点下的 `resources`

**【反例 7】** 在 IEEE-754 语义下，存在两个初值 $R_0^{(1)}\neq R_0^{(2)}$ 与一条资源轨迹，使 31 个字段全同而 $S_1$ 的 `resources` 不同。

**证明。** 取 $R_0^{(1)}=0.1$、$R_0^{(2)}=0.10000000000000002$。第一次扣费 0.05：$\mathrm{fl}(0.1-0.05)=0.05$，$\mathrm{fl}(0.10000000000000002-0.05)=0.05000000000000002$，二者不同（这就是 $S_1$ 的差异）。随后两笔收益 0.2 与 0.75 使两条轨迹塌缩到同一值 $1.0$：$\mathrm{fl}(0.05+0.2)=\mathrm{fl}(0.05000000000000002+0.2)=0.25$，再 $+0.75$ 同为 $1.0$。于是 $F=1.0$、$G=0.95$、$S=0.05$ 逐一相同，守恒式反推给出 $0.10000000000000005$，两个初值都不是。$\square$

**边界声明。** 这个反例在算术层面成立，在配置层面要求出现非二进制可表示的小数金额（0.05 与 0.2）。本项目的资源金额以整数为主（成本 160、日收益 60），此时反例退化。它的作用是证明「闭式反推」这条路在语义上不封闭，从而支持最小扩展里加 `initial_resources` 而不是依赖 $F-G+S$。

---

## 6. 最小充分扩展

### 6.1 缺口分解

第 3 节的两张表可以改写成「按缺口列字段」的形式。缺口只有六类，每一类对应 $C$ 之外的一维信息：

| 缺口 | 影响的截面 | 影响的分量 | 反例 |
|------|------------|------------|------|
| G1 资源初值不在 $C$ 内 | 类 2/3（类 1 有快照） | `resources`（位级） | 反例 7 |
| G2 banner 检查点时间戳 | 类 1 | `real_time`、`acquired` 前缀 | 反例 3 |
| G3 池级边界事件 | 类 2 | 边界位置与 $P_k$ 的可定位性 | 反例 5 |
| G4 抽前掷骰结果 | 类 2/3 | `cr_intercepted` | 反例 2 |
| G5 非抽卡动作序列 | 类 2/3 | targeted 族四键 | 反例 6 |
| G6 恒定但不在 $C$ 的字段 | 三类 | `total_actions`、`extra_state` | 命题 6 |

注意 G1 与 G6 的性质不同：G1 是「值在轨迹里、只是没记」，G6 是「值恒定、且根本没记」。前者必须补字段，后者补一个标量就够，甚至可以靠约定省掉。

### 6.2 最小字段集

**【定理 5】（最小性，构造性）** 在 G1 到 G6 六个缺口上各补一个字段，可使 $S_k$ 对三类截面在 §1.4 的四条判据下逐字段精确恢复；去掉其中任何一个，对应反例重新成立。

| 字段 | 类型 | 覆盖缺口 | 空间 | 必要性 |
|------|------|----------|------|--------|
| `initial_resources` | `Dict[str, float]` | G1 | $O(R)$ | 必要（反例 7） |
| `initial_real_time` | `float` | G2 的一半（$t_0$） | $O(1)$ | 必要（$E$ 的锚点） |
| `banner_end_times` | `Dict[str, float]` | G2 | $O(B)$ | 必要（反例 3） |
| `pool_end_events` | `List[[str, str, int, float]]` | G3 | $O(\#\text{池结束})$ | 必要（反例 5） |
| `pity_rolls` | `List[[int, str, bool]]` | G4 | $O(\#\text{CR 抽})$ | 必要（反例 2） |
| `non_draw_actions` | `List[[int, str, Dict]]` | G5 | $O(\#\text{切换})$ | 必要（反例 6） |
| `initial_total_actions` | `int` | G6 | $O(1)$ | 必要（命题 6）；可按约定省 |
| `initial_extra_state` | `Dict[str, Any]` | G6 | $O(1)$ | 同上 |
| `initial_pity_state` | `Dict[str, Any]` | H3 | $O(\lvert P\rvert)$ | 标准装配下可省（$P_0=f(\theta)$） |

**证明（构造）。** 恢复流程分三步，每步只依赖上一步的输出：

1. 用 `initial_resources` / `initial_real_time` / `initial_total_actions` 复原 $S_0$ 的三个非零初值；$P_0$ 取 `initial_pity_state`，缺省时按 $\theta$ 走 `_build_pity_state_init` 加 `Pity.__init__` 重建。
2. 用 `banner_end_times` 直接读出 $t^{*}$（不再需要引理 3 的事件推断），用 `pool_end_events` 直接读出类 2 的边界抽号。二者把「截面标识 $k$」解析成「抽号 $n$」与「时刻」。
3. 用定理 3 的重放推进到 $n$，其中 `pity_rolls` 供 `inject_roll` 使用、`non_draw_actions` 在对应的抽号前注入。重放对 `cr_intercepted` 与 targeted 族不再有未知量，故 (H1)(H2) 恒满足。

反过来，去掉任一字段即回到对应反例：无 `initial_resources` 时反例 7 复现（$R_0$ 不可反推）；无 `banner_end_times` 时反例 3 复现（$t^{*}$ 差 3 天）；无 `pool_end_events` 且配置含 CR 时反例 5 与反例 2 叠加；无 `pity_rolls` 时反例 2 复现；无 `non_draw_actions` 时反例 6 复现；无 `initial_total_actions` 时命题 6 的字段级不等复现。$\square$

### 6.3 三档方案与代价

字段补齐有梯度，按用途选档：

| 档 | 补什么 | 额外空间（每样本） | 能回答什么 |
|----|--------|--------------------|------------|
| L0 不改 | 无 | 0 | 终端截面（除 `total_actions`） |
| L1 边界可读 | `initial_resources`、`initial_real_time`、`banner_end_times`、`pool_end_events`、`initial_total_actions` | $O(R+B+\#\text{池})$，实测量级 $10^2$ 字节 | 类 1 全量；类 2 的边界位置；类 3 的资源与时间 |
| L2 状态可读 | L1 加 `pity_rolls`、`non_draw_actions` | 再加 $O(\#\text{CR 抽}+\#\text{切换})$，量级 $10^2$ 字节 | 三类截面的全部字段 |

另有一条**可选**的 L2' 档：直接存逐抽 `pity_snapshots`，换 $O(1)$ 查询但空间 $O(T\cdot\lvert P\rvert)$。它不是「更充分」，只是「更快」：L2 已经把信息补全，快照只是把重放的 $O(T\cdot\lvert P\rvert)$ 时间换成 $O(T\cdot\lvert P\rvert)$ 空间。

### 6.4 空间实测与估算

直接测量（探针 3，JSON/UTF-8 字节数）：

| 对象 | 实测 | 说明 |
|------|------|------|
| 单个 `banner_end_pity_states` 条目 | 93 B | 2 个命名空间、3 个键 |
| `final_pity_state` | 93 B | 同上 |
| 9 列逐抽数组（30 抽） | 2075 B | 约 69 B/抽 |
| `banner_end_resources`（1 banner） | 约 25 B | 单资源 |

按 5 个保底、约 13 个键的现实配置外推：

| 方案 | 每抽 | $T=1000$ | $N=10^4$ 样本 |
|------|------|----------|----------------|
| 现有逐抽列 | 69 B | 69 KB | 690 MB |
| 逐抽 pity 快照 | +250 B | +250 KB | +2.5 GB |
| 逐抽 delta 日志 | +40 B | +40 KB | +400 MB |
| `pity_rolls`（1 bit/抽，仅 CR 配置） | +0.125 B | +125 B | +1.25 MB |
| `non_draw_actions` | 0（无切换时） | 0 | 0 |

这张表是第 6.3 节「不要存逐抽快照」的量化依据：L1 加 L2 的增量在 $10^4$ 样本下约 1 到 2 MB，逐抽快照方案在 2.5 GB 量级，两者相差三个数量级。

---

## 7. 计算量与空间权衡

### 7.1 三种操作的边界：恢复、重放、重跑

三个词常被混用，本文严格区分，因为它们的可行性条件完全不同：

| 操作 | 定义 | 输入 | 消耗随机数 | 需要动作序列 | 需要 RNG 状态 |
|------|------|------|------------|--------------|----------------|
| **恢复**（$A_T$ / $A_B$） | 从 $C$ 的现成快照与前缀账本直接算出 $S_k$ | $C$（+$\theta$） | 否 | 否 | 否 |
| **重放**（$A_{\mathrm{replay}}$） | 用 $C$ 的抽卡结果驱动保底引擎，重建中间状态 | $C$、$\theta$、$P_0$ | 否（须 `inject_roll`） | 否（抽卡结果就是动作结果） | 否 |
| **重跑** | 从头再跑一遍模拟 | 种子、$\theta$、策略、起始状态 | **是** | **是** | **是** |

关键区别在第三、四、五列。重放之所以可行，是因为保底的转移只需要「抽卡结果」而不需要「策略为什么这样抽」：策略的输出（抽哪一池、结果是什么卡）已经在 `draw_pool_ids` / `draw_card_ids` 里。重跑之所以不可行，是因为 $C$ 不含策略的动作序列（只含其结果），也不含 RNG 状态；而策略可能依赖 $C$ 之外的上下文（例如它自己的内部计数），重跑会分叉。

**这条边界正是 O3 与本文的分水岭。** O3 的"可算"只需要重算一个泛函，连重放都不需要；本文的"可恢复"必须走重放或快照；而 P91 的"可续跑"比重恢复更严，见 §8.2。

### 7.2 时间与空间的前沿

| 方案 | 恢复时间 | 存储 | 适用 |
|------|----------|------|------|
| 只存 $C$ | $O(T\cdot\lvert P\rvert)$ 重放 | 现有 | 事后分析、单样本追查 |
| $C$ + L1 字段 | $O(T\cdot\lvert P\rvert)$ | $+10^2$ B | 需要精确边界与时间 |
| $C$ + L2 字段 | $O(T\cdot\lvert P\rvert)$ | $+10^2$ B | 三类截面全字段 |
| $C$ + 逐抽快照 | $O(1)$ 查询 | $+T\cdot\lvert P\rvert$ | 交互式回放、频繁随机访问 |
| $C$ + 抽号索引的快照 | $O(1)$ | $+T\cdot\lvert P\rvert$（同上，但只对热点 $k$） | 折中 |

选择判据很简单：**访问次数**。单样本追查一次，重放的 $O(T\cdot\lvert P\rvert)$ 可以忽略（$T=1000$、$\lvert P\rvert=13$ 时约 $10^4$ 次字典操作，毫秒级）；要在 GUI 里拖动时间轴逐帧查看，才值得付快照的空间。

### 7.3 与样本数相乘

批量模拟的成本结构是 $N\times$（每样本成本）。这解释了为什么第 6.4 节的表要按 $N=10^4$ 外推：任何"每样本加几百 KB"的方案在批量场景下都不可用。反过来，L2 的增量与 $T$ 基本无关（只与 CR 抽数和切换次数有关），故它在 $N$ 增大时保持常数级，这是它相对快照方案的根本优势。

一个容易忽略的成本：**重放本身要重算概率分布**。`before_draw` 会对每个 Modifier 跑一次 `compute_delta`（`core/pity.py:971-985`），代价远高于纯字典操作。实测口径未在本工作区测量（属【推测】），但按代码结构估计，$T=1000$ 的重放约在几十毫秒量级，比读快照贵两个数量级。这不影响结论（L2 仍然可用），但会影响"逐帧回放"类交互的设计。

---

## 8. 结论与对 P91 最差样本续跑的实现含义

### 8.1 三类截面的结论

**类 1（banner 检查点）。** `pity_state` 与 `resources` 由 `banner_end_pity_states` / `banner_end_resources` 逐字记录，是三类截面里唯一「快照齐备」的一类；`acquired` 与路径分量由引理 1 的前缀给出，但前缀的界 $n^{*}$ 依赖检查点时刻。该时刻不在快照里，只能由 `available_until` 与事件时间线反推，故仅凭 $C$ 时连「第 $k$ 个结束的 banner 是谁」都不可判定（【反例 3】）。补 `banner_end_times` 与 `initial_real_time` 后，除 `total_actions` 外全部可恢复。早停样本上该类截面**不存在**（【反例 4】），恢复器必须能表达「无此截面」。

**类 2（pool 边界）。** 没有任何快照：P61 把 `on_pool_end` 并入了 `on_banner_end`，池级结束不再落盘。边界位置通常能从 `draw_pool_ids` 的取值变化读出，边界状态只能按定理 3 重放；重放的两个前提（无抽前随机、无非抽卡动作）任一不满足，$P_k$ 即不可恢复（【反例 2】【反例 6】）。实践中这一类是三块里最脆的：它既没有快照兜底，又恰好落在「一批抽刚结束」这个策略最容易做决策的位置。

**类 3（任意第 $k$ 抽之后）。** `real_time` 直接等于 `draw_times[k-1]`，`acquired` 与路径由前缀给出，`resources` 由守恒式加逐抽增量给出，这四项可恢复性最好；`pity_state` 则是三类里最差的：它只能靠重放，且在 CR 配置下有一个键（`cr_intercepted`）在任何输入下都不可判定。【定理 1】说明 $k=T$ 是例外：终端截面有直接快照，故「最后一抽」与「中间任意一抽」的可恢复性有本质差别。

### 8.2 命题 7：$S_k$ 不是续跑的充分状态

**【命题 7】** 即使 $S_k=(G_k,P_k)$ 被逐字段精确恢复，把它交给 `run_simulation` 也不能复现原轨迹的后续。因此「精确恢复 $S_k$」与「可续跑」是两个不同强度的目标，后者严格更强。

**证明（遗漏式）。** 续跑所需的运行时状态至少还有六类，它们既不在 $S_k$ 也不在 $C$：

| # | 状态 | 位置 | 为什么影响后续 |
|---|------|------|----------------|
| 1 | banner 运行时状态：`_active_pool_id`、`_pool_draws`、`_total_draws`、`_exhausted_pools`、`_exhausted`、每条规则的 `_prev_satisfied` | `core/banner.py:86-90`、`:34` | 池路由、`max_draws` 耗尽、`pool_draws` 型转换、边缘触发的「已触发过」判定 |
| 2 | `SimulationStats`：`total_draws`、`pool_draw_counts`、`pity_triggers`、`last_draw_pity_triggered`、`last_draw_featured` | `service/gacha_service.py:20-58` | 停止条件（`check(state, stats)`）、策略上下文、`fixed_count` 类策略的剩余额度 |
| 3 | 里程碑引擎：`_counters`、`_active`、`_triggered`、`_alt_index`、独立 RNG | `core/milestone.py:33-42` | 下一抽是否触发赠礼、交替奖励取哪一条 |
| 4 | 资源到期「已结算」集合 `recorded_resource_expiries` | `service/gacha_service.py:419` | 重跑会把已结算的到期规则**再结算一次**（余额已变，转换额不同） |
| 5 | 全局 RNG 状态（`random` 模块） | `service/batch_simulator.py:525` | 后续抽卡结果 |
| 6 | 策略对象的内部状态 | 各策略实现 | 策略可能持有跨抽计数 |

证明只需给出「同 $S_k$、异后续」的构造，两个 witness 各自够用。其一：取两个 banner A、B，池内容、奖励表、保底绑定（`pools=("*",)` 的形态）完全相同，轨迹 1 把 10 抽全放 A、轨迹 2 全放 B。两条轨迹的 $S_{10}$ 逐字段相同（同样的出卡序列、同样的保底命名空间与键值、同样的资源与时间），但 `banner_state[A]._total_draws` 是 10 与 0，若存在 `banner_draws(A, 8) → exhaust_banner` 规则，一条已触发、一条未触发，`_prev_satisfied` 的差异同理。其二：同一 banner 内两个同内容池 A、B，轨迹 1 把 10 抽全放 A、轨迹 2 在 A、B 各放 5 抽，则 $S_{10}$ 相同而 `_pool_draws["A"]` 是 10 与 5，`pool_draws(A, 8)` 型规则的触发时机不同。故续跑函数不是 $S_k$ 的函数。$\square$

### 8.3 run_simulation 的三处结构性障碍

除了「状态没带全」，还有三处代码结构让「喂回 $S_k$ 继续跑」在 API 层就不成立：

1. **保底状态不是 `run_simulation` 的形参。** 函数首行取 `pity_state = self.pity_state.clone()`（`service/gacha_service.py:353`），入参只有 `initial_state` 与 `max_iterations`。恢复出来的 $P_k$ 没有入口可交，只能改 `service.pity_state` 属性或新建 service。
2. **`initial_counts` 被无条件覆盖。** `:363-369` 从 `self.card_defs` 重新推导并赋值，注释明确「不保留调用方预置值」。于是把 $G_k$ 交回去时，`G_k.initial_counts` 被丢弃，`total_holding` 随之改变，溢出分段（`add_card` 的 `overflow_bands` 用总持有量匹配区间）与 `NotOwnedModifier` 的判据全部偏移。
3. **banner 运行时状态既不复位也不可注入。** `_run_single` 每次 `copy.deepcopy(env.banner_defs)`（`service/batch_simulator.py:572-577`），于是「同一个 service 再跑一次」是从上一场结束时的 banner 状态续跑（不是从 $k$），而「新建 service」是从 banner 初始状态跑（也不是从 $k$）。两条路都不对。

这三条叠加起来，实践含义是：**P91 需要的不是「把 $S_k$ 算出来」，而是「把续跑所需的完整运行时状态存下来并支持注入」**。前者本文已经给出可行解（L2 档），后者需要新接口。

### 8.4 建议的续跑状态对象

按 §8.2 的六类遗漏，续跑状态至少是下面这个形状（字段名示意，非最终接口）：

    @dataclass
    class ResumeState:
        state: GachaState                  # 含 initial_counts，且 run_simulation 不得覆盖
        pity_state: Dict[str, Any]         # P_k（to_dict 产物）
        banner_state: Dict[str, Dict]      # id -> {active_pool_id, pool_draws, total_draws,
                                           #        exhausted, exhausted_pools, prev_satisfied[]}
        stats: Dict[str, Any]              # total_draws/waits/actions, pool_draw_counts,
                                           #   pity_triggers, last_draw_pity_triggered, last_draw_featured
        milestone: Dict[str, Any]          # counters / active / triggered / alt_index / rng_state
        settled_expiries: List[str]        # recorded_resource_expiries
        rng_state: Any                     # random.getstate()
        schema_version: int

两个实现细节必须写进设计：`prev_satisfied` 是 `TransitionRule` 的私有字段（`core/banner.py:34`），序列化时要单独取出、反序列化时要写回，否则所有边缘触发规则会在续跑的第一轮重新触发一次；`rng_state` 是 625 个 32 位整数（Mersenne Twister），约 2.5 KB，是这份对象里最大的一块，但它不能用种子替代（种子只能重放，不能跳到第 $k$ 步）。

按 §6.4 的量级，一份 `ResumeState` 约 2 到 4 KB（RNG 占 2.5 KB，其余 $10^2$ 字节量级）。对 $N=10^4$ 样本全存是 20 到 40 MB，可以接受；只对候选样本存则更省。

### 8.5 对 P91 的三条落地建议

1. **不要把「样本续跑」建在「从 $C$ 恢复」上。** 终端状态可由 $A_T$ 精确恢复（定理 1），但续跑还差 banner、stats、milestone、到期记录、RNG 五类状态。可行路线是「模拟时就地落一份 `ResumeState`」，而不是「事后从结果文件反推」。
2. **注意流式路径的字段裁剪。** `extract_aggregate` 的 17 个键里有 `banner_end_pity_states`，但**没有** `final_pity_state`、`initial_counts`、`draw_card_ids`（`core/streaming.py:184-205`）。GUI / WebUI 主模拟置 `env.return_compact = False`（`service/batch_simulator.py:600-608` 的注释），此时样本的终端 $P$ 只在 banner 恰好结束时才存在。若 P91 要在该模式下续跑，必须扩 `aggregates.produces`，否则「最差样本的保底状态」根本取不到。
3. **保底不跨池继承的裁定放大了 banner 状态的权重。** 用户已裁定每池独立保底（P91 的「2026-10-27 用户裁定」第 2 条），意味着 `_pool_draws` 的精确恢复直接决定 `pool_draws` 型生命周期规则的触发时机。这一项在 $C$ 里只能由 `pool_draw_counts` 间接反映（且是统计键 `{banner}.{pool}` 的全限定形式），不足以驱动续跑。

### 8.6 三处附带发现

这三条不是本文主题，但在探针里被撞到，按「发现即登记」的纪律记下，供单独立项核查。

**【事实】等待期收益少算了一段。** `service/gacha_service.py:592-604` 先把 `real_time` 推进、把 `state.real_time` 写成新值，再调用 `resource_gain.compute(action.duration, state)`；而 `ScheduleResourceGain.compute` 用 `state.real_time` 作为区间起点（`core/resource_gain.py:44-55`），于是每次等待实际统计的是「新时刻之后的 duration 天」而不是「刚过去的 duration 天」。探针 6 的实测：9.5 天、每日 100 的配置下 `total_gained` 为 800 而不是 900，缺的正是第 1 天。【推测】这是顺序问题而非设计意图，依据是同一函数里 `rt_before` 已经保存了旧值却未被 `compute` 使用。它对本文主题的影响是：任何重放实现都必须复刻这个顺序，否则资源账本对不上。

**【事实】`_effective` 在退役后残留。** 见 §5.8 末段。它不影响可恢复性（确定性），但会让快照里出现一个语义已过时的键。

**【事实】`card_counts` 含 `_no_card` 哨兵。** 见 §3.3。恢复 `acquired` 时必须过滤，否则资源池样本的持卡数会多出一张不存在的卡。

---

## 9. 核验清单与复现配方

下列步骤均可在当前工作区执行，不需要改动任何既有文件。探针脚本写在 `%TEMP%`，不随文档提交；每条都给了最小复现要素。

1. **字段数**：`python -c "import dataclasses; from gacha_simulator.core.result_types import CompactResult as C; print(len(dataclasses.fields(C)))"` 应输出 `32`。
2. **`total_actions` 零写入**：全库搜索 `total_actions`，只应命中 `core/state.py` 的字段与 `clone()`、以及 `SimulationStats` 的同名槽位；再用自定义 `StopCondition` 在 `check` 里打印 `state.total_actions`，整场恒为初值。
3. **反例 1（counter）**：单 banner 单池，SSR 0.1（0.05 featured）、SR 0.15、R 0.75；`p_ssr` hard(300, counter_init=100)、`p_sr` hard(300, counter_init=0 或 40)；`fixed_count(30)`，种子 7。逐字段比对 31 个轨迹字段（应全同），并记录第 1 抽后的 `p_sr.counter`（应为 1 与 41）。
4. **反例 2（`cr_intercepted`）**：单池唯一卡 1.0（featured）、`rotating_cr`(`cr_counter_threshold=3`, `cr_base_rate=0.5`)、`fixed_count(20)`；对种子 1..60 各跑一次，按 31 字段分组（应得 31/29 两个类），类内任取两种子比较 $S_1$ 的 `cr_intercepted`。
5. **反例 3（检查点时刻）**：单 banner、单池唯一卡 1.0、无收益；自定义策略每步 `WaitAction(3*86400)`、停止条件恒假、`max_iterations=4`；`end_day` 取 4.0 与 6.5。比对 31 字段（应全同）与检查点时刻（6 天与 9 天）。
6. **反例 4（早停缺快照）**：`end_day=30`、100% 单卡、`fixed_count(20)`、`max_iterations=25`。`banner_end_resources == {}` 且 `final_pity_state != {}`。
7. **命题 5（键集）**：`hard`(`threshold=5`, `reset="on_effective"`, `max_triggers=2`)、40 抽，逐抽记录 `pity_state.to_dict()` 的键集，应观察到第 5 抽出现 `_effective` 与 `triggers`、第 10 抽出现 `_retired`。
8. **反例 7（浮点）**：计算 `(0.1-0.05)+0.2+0.75` 与 `(0.10000000000000002-0.05)+0.2+0.75`，两者相等而中间态不等；守恒式反推得 0.10000000000000005。
9. **体积**：对任一场结果取 `len(json.dumps(res.banner_end_pity_states))` 与 `len(json.dumps(res.final_pity_state))`，应在 $10^2$ 字节量级；逐抽九列合计约 69 B/抽。

---

## 10. 待裁决问题

1. **L2 字段是否进 `CompactResult`。** 加字段要升 `result_version`（现为 3，`core/result_types.py:8`），会动到 golden 快照与 `StoredDataset` 的兼容面。备选是把 L2 字段放进独立的 `ResumeState` 旁路产物，不进结果对象。本文倾向前者用于「可解释性」、后者用于「续跑」，但两者的边界需要一次裁定。
2. **`total_actions` 的处置。** 三选一：补 `initial_total_actions` 字段；约定该字段恒等于调用方传入值（生产恒 0）并在文档中声明；或直接删掉这个已无写入者的字段（它现在是一个会误导读者的死字段）。第三条最干净，但属代码变更。
3. **续跑接口的形态。** 改 `run_simulation` 签名（`resume=ResumeState`）会波及 4 个调用点与并行 worker 的入参协议；新增 `GachaService.resume_from()` 则要在 service 里再抄一遍循环。两条路的维护成本不同，需要定。
4. **`pity_rolls` 的粒度。** 只记 `cr_intercepted`（最小），还是记「所有抽前随机消耗」（面向未来新增的随机型保底）。后者更耐用，但要在 `Pity.before_draw` 里加一个记账钩子，属框架级改动。

---

## 11. 参考文献与边界

**本文不引用外部文献。** 理由有三：其一，全部结论都是对本工作区代码的有限枚举与构造，属可直接复核的事实，不需要文献支撑；其二，「可辨识性」「充分统计量」在本文只作工作定义使用（§1.2、【定义 1】），不承担任何文献主张；其三，凡涉及外部知识的表述（例如 IEEE-754 的舍入行为）都是可独立验算的算术事实，已给出可执行见证（【反例 7】）。若后续要把本文的结论上升为一般命题（例如「逐抽列投影对状态类泛函族的充分性边界」），需要补充统计学文献，届时按【待验证】处理。

**项目内依据（均可逐行核对）**：

- `gacha_simulator/core/result_types.py:13-53`（32 字段）、`:66-73`（序列化）。
- `gacha_simulator/core/collector.py:71-96`（`on_draw`）、`:98-99`（`on_wait`）、`:101-103`（`on_banner_end`）、`:105-137`（`on_bonus`）。
- `gacha_simulator/core/state.py:31-42`（字段）、`:116-125`（`clone`）、`:129-163`（`add_card`）、`:169-172`（`total_holding`）。
- `gacha_simulator/core/pity_primitives.py:158-194`（`PityState`）、`:226-243`（外部键白名单）、`:264`（`_EFFECTIVE_KEY`）。
- `gacha_simulator/core/pity_tracker.py:132-228`（`CounterTracker`）、`:230-330`（`FlagTracker`）、`:333-450`（`StreakTracker`）、`:465-555`（`FateTracker`）、`:653-666`（`deactivate`）、`:692-719`（`FiniteActive`）。
- `gacha_simulator/core/pity.py:743-853`（骨架构造）、`:895-985`（`before_draw`）、`:989-1017`（`after_draw`）、`:1401-1443`（初值注入）、`:2019-2082`（引擎 `after_draw` 与激活传播）。
- `gacha_simulator/core/banner.py:86-90`（运行时字段）、`:198-286`（`draw`）、`:288-316`（`_check_transitions`）、`:376-379`（`_exhaust`）。
- `gacha_simulator/core/milestone.py:33-105`（计数器）、`:194-228`（`_consume_bonus`）。
- `gacha_simulator/service/gacha_service.py:343-369`（初始化）、`:405-425`（快照时刻表与首检）、`:508-575`（抽卡分支）、`:592-657`（等待分支与收尾）、`:659-684`（结果落盘）。
- `gacha_simulator/service/batch_simulator.py:519-593`（`_run_single`）、`:572-577`（banner 深拷贝）、`:600-608`（`return_compact` 的口径说明）。
- `gacha_simulator/core/streaming.py:184-205`（`extract_aggregate` 的 17 键）。
- `gacha_simulator/core/resource_gain.py:44-55`（按日收益的区间计算）。
- [O3：CompactResult 对 21 个 GDR 的充分性](O3-压缩充分性.md) §1.1 至 §1.3、§5.1。

**边界与不做的事**：

- 不讨论 GDR 与统计泛函（O3 的题目），只在 §1.3 说明强度差异。
- 不给出「如何让模拟可复现」的完整方案（RNG 管理属工程问题），只在 §8.2 指出它是续跑的必需项。
- 不评估 worst_impact 的后续池构造合理性（属 P91 的默认方法设计），只回答「样本状态能不能取回」。
- 不修改任何既有文件、不提交、不引入新依赖；探针只在本机 `%TEMP%` 运行。





