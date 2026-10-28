# O4′：界面信息的 `CompactResult` 恢复：充分性与最小性

> 状态：工作稿，2026-10-28
> 范围：把「GUI/WebUI 各分析面板展示的信息能否由 `CompactResult` 恢复」写成一个可证明的命题，给出充分性定理、最小充分集及其极小性/最小性证明、计算量对比表，以及诚实的不可恢复清单。不改代码与既有文档。
> 依据：`gacha_simulator/core/result_types.py`（32 字段）、`core/collector.py`（写入点）、`core/streaming.py`（17 键聚合与两条提取器）、`core/gdr.py`（21 条 GDR 与累积路径）、`core/process_trace.py`、`core/vulnerability.py`、`core/worst_impact.py`、`gui/*.py`、`webui/*.py`、`tests/fixtures/` 金标。与 [O3](O3-压缩充分性.md) 共用记号并显式对齐。
> 标记：【定理】已证；【命题】已证但规模较小或依赖已声明的实现事实；【引理】证明中的构件；【反例】构造性否证并附实测输出；【事实】可在代码、金标或探针中核对；【推测】尚无充分证据。**定义与约定不加标记**（它们是记号而非结论）。O3 用的【推导】在本系列拆成前三类，不留独立类别。
> **编号冲突（须裁决）**：`docs/理论体系/05-验证与议程.md` §5.4 与 [02-表示层](../02-表示层.md) §2.7 已把 **O4 分配给「GDR 空间的最小公理集」**，且 05 §5.7 规定「新增开放问题先编号 O25 起，不插入已有编号」。本文按任务要求落在 `O4-...` 文件名下，但正文自称 **O4′**，两者语义不同，建议改名 **O25-界面信息的CompactResult恢复**（见 §8.3 待裁决 1）。

---

## 摘要

1. **【定理】界面信息族（除 T1 的随机抽样外）可由 16 个字段恢复。** 记 `CompactResult` 的 32 个字段集为 `\Phi`。本文给出

$$
\Phi_{\min}=\{\text{draw\_card\_ids},\ \text{draw\_pool\_ids},\ \text{draw\_times},\ \text{draw\_pity},\ \text{draw\_pity\_names},\ \text{draw\_pity\_counter\_max},\ \text{draw\_resources\_consumed},\ \text{draw\_resources\_gained},\ \text{initial\_counts},\ \text{total\_consumed},\ \text{final\_resources},\ \text{final\_time},\ \text{banner\_end\_resources},\ \text{banner\_end\_pity\_states},\ \text{bonus\_events},\ \text{pool\_types}\}
$$

并对界面项逐一构造恢复函数 `R_j`（定理 3.1）。若把 `store` 计入侧信息 `\psi`，`pool_types` 可省，得 15 字段。

2. **【定理】该集合既极小又基数最小。** 对每个 `f\in\Phi_{\min}` 构造一对只在 `f` 上不同的 compact，使某一界面项输出不同（定理 4.1，16 组反例全部实测）；再用 16 个「载体互不相交」的见证项给出下界 `|\Phi'|\ge 16`（定理 4.2）。

3. **【定理】等价意义必须是「逐样本数值相等」，不能放宽到「分布相等」。** 面板显示的是同一份数据集的**经验**分布与**逐样本**散点，两个同分布但实现不同的数据集给出的经验均值或散点不同（命题 1.1）。位级相等在原则上不成立（浮点加法非结合，02 §2.5.5）。

4. **【事实】当前实现的聚合投影 `\Phi_{\mathrm{agg}}` 已不是充分集。** 17 键缺 `initial_counts`（2026-10-28 新增）与 `pool_types`。实测同一份「初始已持有 1 张目标卡」的数据，compact 路径目标达成率 `1.0`，聚合路径 `0.0`。这是可恢复性缺口，不是显示问题。

5. **【事实】「最小集 + 重算」在存储上不经济。** `\Phi_{\min}` 已包含 6 个 `O(T)` 的逐抽列，删去 `O(P+C)` 的聚合量不改变渐近空间（命题 5.1）。最小集的真正价值是接口契约与下界证明；值得保留的冗余是**聚合量与数据集层缓存**，它把 `O(N\cdot T)` 的重放降为 `O(N)` 的读取（实测 217.8 µs 对 0.08 µs，累积快照 1.12 ms 对 0.08 µs）。

6. **【定理】四类界面信息不可恢复，且不是「实现没存」而是「对象不存在」**（R1、R3 为定理，R2、R4 为实现事实；另有 R5：逐抽列到计数的投影本身不可逆，见 §6.1）。早停时未到期 banner 的期末快照（反例 6.1）、跨越式等待下 banner 结束时刻的精确余额（反例 6.2）、`\Phi` 之外的配置量（初始资源、`t_0`、不抽卡基线，反例 6.3）、以及无种子随机抽取的样本子集（§6.1 R4）。

7. **【反例】实现层存在 7 处投影缺口，其中 1 处是「虚构信息」而非信息丢失。** 未到期 banner 的累积快照把 `pool_end_time` 写成未来时刻，可达变体 GDR 因此把尚未开放的池计入分母（G6）。按项目「可达性不作为免责理由」的口径，这是需要登记的缺陷。

8. **【事实】O3 的两处结论需按本文更新。** O3 §2.1 的「GDR 只读 9 个字段」现为 10 个（`_holding` 引入 `initial_counts`）；O3 的「接口自足性」判据不适合界面，界面应改用本文的「可恢复性」判据（§7.3）。

---

## 1 问题与记号

### 1.1 三个问题，三种「能」

任务提三个问题，它们考的不是同一件事。先把口径钉死，否则「能不能恢复」会在三种含义间滑动：

| 问题 | 形式化 | 反例形态 | 本文位置 |
|------|--------|----------|----------|
| Q1 界面信息完全性 | 是否存在 `R_j` 使 `I_j=R_j\circ\pi_{\Phi'}^{\,N}` | 同 `\Phi'`、异 `I_j` 的两份数据 | §3、§6 |
| Q2 最少充分集 | `\min\{\|\Phi'\|:\Phi'\subseteq\Phi,\ \Phi'\text{ 充分}\}` | 单字段区分性反例 | §4 |
| Q3 计算量最优集 | 在 `\Phi_{\min}` 上加字段以降低恢复复杂度 | 复杂度对比与拐点 | §5 |

Q1 的「等价意义」有三个候选（逐字段、统计量、分布），命题 1.1 说明只有第二个可用。Q2 有两个不同概念，本文严格区分：**极小**（任何真子集都不充分）与**最小**（基数最小）。任务原文「最小子集」按最小基数理解，故本文两个都证。

### 1.2 与 O3 的记号对齐

O3 的记号是本文的底座，逐条对齐如下，不另立体系：

| O3 记号 | 含义 | 本文用法 | 关系 |
|---------|------|----------|------|
| `\Phi_{\mathrm{full}}` | 32 字段的表示映射 | 同 | 直接继承（O3 正文误记为 31，因 `initial_counts` 未计入） |
| `\Phi_{\mathrm{agg}}` | `extract_aggregate` 的 17 键 | 同 | 直接继承 |
| `\Phi_{\mathrm{cum}}` | 累积伪 compact | 同 | 直接继承 |
| `\pi_{\mathrm{agg}},\pi_{\mathrm{cum}}` | 到两种粗表示的投影 | 推广为 `\pi_S`（`S\subseteq\Phi` 的子集投影） | 需精确化，见下 |
| 信息层面 / 接口层面 | `P_{\mathrm{inf}}` / `P_{\mathrm{iface}}` | 新增第三层「界面层面」`P_{\mathrm{rec}}` | 定义见 §7.2 修正 3 |

【事实】`\Phi_{\mathrm{agg}}` 并非纯投影：17 键中 13 键是 `\pi_S` 的像、4 键是派生（`pool_resources_consumed`、`pool_resources_gained`、`pool_counter_max`、`pool_pity_names`，均由逐抽列聚合而来）。故写

$$
\Phi_{\mathrm{agg}}=(\pi_{S_{\mathrm{agg}}},\delta),\qquad S_{\mathrm{agg}}=\{\text{card\_counts},\text{pool\_draw\_counts},\text{pool\_card\_counts},\text{pool\_pity\_counts},\text{total\_draws},\text{total\_consumed},\text{total\_gained},\text{final\_resources},\text{final\_time},\text{pity\_triggers},\text{banner\_end\_resources},\text{banner\_end\_pity\_states},\text{bonus\_events}\},
$$

`\delta` 为 4 个派生键。这个细节是 §3 证明的关键，也是 O3 未展开之处。

### 1.3 三类对象

【事实】系统里同时存在三个层次的对象，混用会得出错误结论：

| 层 | 对象 | 规模 | 代码位置 |
|----|------|------|----------|
| L1 路径 | `\omega\in\Omega`，一次模拟 | `O(T)` | `service/gacha_service.py:343` |
| L2 表示 | `y=\Phi_{\mathrm{full}}(\omega)\in\mathcal Y` | 32 字段，`O(T)` | `core/result_types.py:13` |
| L3 数据集 | `D=(y_1,\dots,y_N;\ \psi)` | `O(N\cdot T)` | `core/result_store.py:81` |

面板读 L3，但**逐样本核**作用在 L2 上。这个分解是本文的主结构（引理 2.1）。

### 1.4 侧信息 `\psi` 的四分类

O3 把侧信息分 S1/S2/S3，本文沿用并补「UI 参数」类，因为界面族依赖一批只有界面才知道的量：

| 类 | 内容 | 来源 | 随样本变 | 随路径变 |
|----|------|------|----------|----------|
| `\psi_{\mathrm{spec}}` | `target_specs`、`ssr_ids`、三种权重、`weapon_character_map`、`resource_id` | 用户分析设置 | 否 | 否 |
| `\psi_{\theta}` | `store`（池类型、开放日历、成本、资源定义）、`pool_end_times`、`initial_resources`、`t_0` | `ConfigStore` | 否 | 否 |
| `\psi_{\mathrm{ui}}` | `\alpha`、阈值、`max_keep`、`n_heatmap_bins`、是否以「抽」为单位、`cost_per_draw` | 面板控件 | 否 | 否 |
| `\psi_{\mathrm{env}}` | 随机种子、`max_iterations`、进程数 | 运行入口 | 是 | 否 |

记 `\psi=\psi_{\mathrm{spec}}\cup\psi_{\theta}\cup\psi_{\mathrm{ui}}\cup\psi_{\mathrm{env}}`。关键性质与 O3 相同：**在一次分析里，`\psi` 对全部样本恒定**。【事实】由此，凡「同 `\Phi`、异 `\psi`」的差异都不是可恢复性问题，而是换了泛函。

`\psi_{\mathrm{env}}` 里的随机种子是唯一会破坏确定性的项，§6.1 R4 专门处理。

### 1.5 四种等价意义

「恢复」必须声明在哪个等价类下成立，否则命题无意义：

| 级 | 名称 | 定义 | 是否成立 |
|----|------|------|----------|
| E0 | 位级相等 | 两浮点数的二进制相同 | 原则上不成立【事实】 |
| E1 | 逐样本数值相等 | 整数字段精确相等；浮点在同一算术语义下相等（`\le 1` ulp） | 本文采用【定理】 |
| E2 | 分布相等 | `F_{I_j}` 相等（总体层面） | 太弱，不足以复现同一数据集下的输出【命题】 |
| E3 | 决策等价 | 下游判定或排序不变 | 太弱，且与本任务无关 |

**命题 1.1【命题】E2 严格弱于 E1，界面族必须在 E1 下陈述恢复性。**

*证明*：面板输出的是同一份数据集的**经验**泛函。取 `N=2`、某界面项为样本均值 `\bar\kappa`。令数据集 `D_1` 的两个样本值为 `(0,0)`，`D_2` 为 `(0,1)`。若只要求「同分布」，则 `D_1,D_2` 都可被视为同一 `Q` 的样本（`Q` 在 `\{0,1\}` 上有质量），但 `\bar\kappa(D_1)=0\ne 0.5=\bar\kappa(D_2)`。而 E1（逐样本相等）自动给出全部经验泛函相等。故 E2 不足、E1 充分。`\square`

E0 不成立的理由是 02 §2.5.5 已写明的：`\oplus` 在代数层结合交换、在浮点层不结合，并行归约与串行同序可差 1 ULP。【事实】本文的恒等式都是整数计数或同序加法，故在 E1 下精确；跨进程合并的浮点总量在 E0 下不可证。

### 1.6 本文不做的事

不讨论 GDR 空间公理（O4 原编号所指）、不讨论未定义值约定（O6）、不讨论流式内存下界（O23）。不改代码，不给补丁，只给可执行判定式与缺口登记。

---

## 2 界面信息的形式化

### 2.1 界面项的定义

**定义 2.1（界面信息族）** 设 `J` 为面板输出的枚举集（附表 A）。第 `j` 项是

$$
I_j:\ \mathcal D_N\times\Psi\to\mathcal Z_j,\qquad \mathcal D_N=\mathcal Y^N,
$$

其中 `\mathcal Z_j` 是该输出的取值空间（标量、直方图、表格、散点集、山脊线组、占优矩阵之一）。

枚举规则：**面板上一个独立的图表/表格/文本块算一项**。同一图表的不同参数组合（如不同 GDR 的直方图）算同一项的不同实例，参数进 `\psi_{\mathrm{ui}}`。据此 `|J|=28`（附表 A），另有 2 项元信息（`|J_{\mathrm{meta}}|=2`）单列。

**引理 2.1（垂直分解）【引理】** 对每个 `j\in J`，存在逐样本核 `\kappa_j:\mathcal Y\times\Psi\to\mathcal Z_j^{\kappa}` 与聚合算子 `E_j:(\mathcal Z_j^{\kappa})^N\times\Psi\to\mathcal Z_j` 使

$$
I_j(y_1,\dots,y_N;\psi)=E_j\big(\kappa_j(y_1;\psi),\dots,\kappa_j(y_N;\psi);\psi\big).
$$

*证明*：逐面板核对代码，每个面板都是「先 for 循环逐样本算一个中间量，再对列表做统计」的两段式。`analysis_panel._run_impl` 先建 `gdr_dists[key] = EmpiricalDistribution([checker.compute_gdr(agg) for agg in aggregate_data])`（`gui/analysis_panel.py:285`），再取均值与分位数；过程分析先 `infer_events(agg,...)` 得逐样本事件（`webui/process_service.py:101`），再算 AA/BB；脆弱性先 `_success = {id(r): checker.is_success(r) for r in valid}`（`core/vulnerability.py:535`），再分池分箱。反例只有一个：`time_series` 在 `E_j` 之外还调用了无种子随机数（`gui/analysis_panel.py:775`），故它是 `\psi_{\mathrm{env}}` 的函数而非常量。该例外在 §6.1 R4 单列，不进入定理 3.1。`\square`

引理 2.1 的作用：把「数据集层面的恢复」归约为「逐样本层面的恢复」加「聚合算子确定」。这也让 Q1 与 Q2 变成同一件事（若 `\Phi'` 对每个 `\kappa_j` 充分，则对 `I_j` 充分）。

### 2.2 恢复性的定义

**定义 2.2（可恢复）** 设 `\Phi'\subseteq\Phi`。称 `\Phi'` 在 E1 意义下对 `I_j` 可恢复，若

$$
\forall N\ \forall (y_1,\dots,y_N)\in\mathcal Y^N\ \forall\psi\in\Psi:\quad I_j(y_1,\dots,y_N;\psi)=R_j\big(\pi_{\Phi'}(y_1),\dots,\pi_{\Phi'}(y_N);\psi\big)
$$

对某个可计算映射 `R_j` 成立。`\Phi'` 对整族可恢复，指对每个 `j` 都存在各自的 `R_j`（**不要求**单一 `R`，因为不同面板读不同字段）。

**定义 2.3（极小、最小）** `\Phi_{\min}` 极小，指它充分且任何真子集不充分；最小，指它充分且 `|\Phi_{\min}|=\min\{|\Phi'|:\Phi'\text{ 充分}\}`。

**定义 2.4（载体集）** 对界面项 `j`，称 `\mathrm{car}(j)\subseteq\Phi` 为其**载体集**：`f\in\mathrm{car}(j)` 当且仅当存在一对 `(y,y')` 使二者只在 `f` 上不同、`\psi` 相同，而 `\kappa_j(y)\ne\kappa_j(y')`。载体与「代码读集」的差别只在允许推理：例如 `final\_time` 与 `wait\_durations` 互为载体（引理 3.2）。

### 2.3 附表 A：界面项清单

【事实】下表逐项给出面板、逐样本核的字段依赖、侧信息依赖与聚合算子。字段名用简称：`A`=draw_card_ids，`P`=draw_pool_ids，`t`=draw_times，`C`=draw_pity，`N`=draw_pity_names，`M`=draw_pity_counter_max，`K`=draw_resources_consumed，`G`=draw_resources_gained，`I`=initial_counts，`TC`=total_consumed，`FR`=final_resources，`T_f`=final_time，`BR`=banner_end_resources，`BP`=banner_end_pity_states，`E`=bonus_events，`Y`=pool_types。

**A.1 摘要与 GDR 族（`gui/analysis_panel.py`、`gui/gacha_panel.py`、`webui/analysis_service.py`）**

| 编号 | 界面项 | 逐样本核读集 | 侧信息 | 聚合算子 | 恢复复杂度 |
|------|--------|--------------|--------|----------|------------|
| S1 | 快速统计表（平均抽数/SSR 数/达成率/保底数/模拟天数） | `A`, `I`, `T_f`, `C`（经引理 3.1 折成计数） | `\psi_{\mathrm{spec}}` | 均值/中位数 | `O(N\cdot T)` |
| S2 | GDR 指标统计表（21 条 × 资源实例） | GDR 读集（10 字段，§7.2） | `\psi_{\mathrm{spec}}\cup\psi_\theta\cup\psi_{\mathrm{ui}}` | 均值/中位数/std/VaR/bootstrap CI | `O(N\cdot\|G\|\cdot(P+C))` |
| S3 | GDR 分布（hist/cdf） | 同上 | 同上 | 经验 CDF、FD 分箱 | 同上 |
| S4 | VaR/CVaR 表 | 同上 | 同上加 `\alpha` | 经验分位数、CVaR | 同上 |
| S5 | 最差情形条件分布表与图 | 两个 GDR 值（按样本配对） | 同上 | 联合条件分布 | 同上 |
| S6 | 最好情形条件分布表与图 | 同上 | 同上 | 同上 | 同上 |
| S7 | 条件分布图 | 两个 GDR 值 | 同上 | 条件化 | 同上 |
| S8 | GDR 相关性热图 | 21 个 GDR 值 | `\psi_{\mathrm{spec}}` | Pearson 相关矩阵 | 同上 |
| S9 | 抽卡数-达成率散点 | `A`（折成 total_draws）加达成率 | `\psi_{\mathrm{spec}}` | 散点集 | `O(N\cdot T)` |
| S10 | 成功率（总体） | 一个 GDR 值加阈值 | `\psi_{\mathrm{spec}}\cup\psi_{\mathrm{ui}}` | Wilson 区间 | `O(N\cdot(P+C))` |
| S11 | 成功率（第 k banner 累积） | `A`, `t`, `I`, `E`, `BR` | `\psi_\theta` | Wilson 区间 | `O(N\cdot T\cdot B)` |
| S12 | 每池分析（平均抽数/目标卡数/保底数） | `P`, `A`, `C`, `E` | `\psi_{\mathrm{spec}}` | 均值 | `O(N\cdot T)` |
| S13 | 截止每 banner 的 GDR 分布（山脊线） | `A`, `t`, `C`, `K`, `G`, `I`, `E`, `BR` | `\psi_\theta` | 每 banner 经验分布 | `O(N\cdot T\cdot B)` |

**A.2 过程族（`gui/process_analysis_panel.py`、`webui/process_service.py`）**

| 编号 | 界面项 | 逐样本核读集 | 侧信息 | 聚合算子 | 恢复复杂度 |
|------|--------|--------------|--------|----------|------------|
| P1 | 事件类型分布（AA） | `P`, `A`, `C`, `N`, `M`, `E`, `Y` | `target_ids`, `pool_target_map` | 频率加 Wilson | `O(N\cdot T)` |
| P2 | 事件组合模式（BB） | 同上（需池序） | 同上 | 模式频率 | 同上 |
| P3 | 四种交叉统计（AA/BB/AB/BA） | 同上加池成败 | 同上 | 条件概率 | 同上 |
| P4 | 池级 GDR 对比（单池或累积） | `P`, `A`, `K`, `G`（单池）；`A`, `t`, `K`, `G`, `I`（累积） | `\psi_\theta` | 分布对比 | `O(N\cdot T)` |
| P5 | 原始轨迹表 | `P`, `A`, `C` | `target_ids` | 计数 | `O(N\cdot T)` |

**A.3 轨迹族（逐抽曲线）**

| 编号 | 界面项 | 逐样本核读集 | 侧信息 | 聚合算子 | 恢复复杂度 |
|------|--------|--------------|--------|----------|------------|
| T1 | 时间序列（20 条随机样本路径） | `A` | `target_specs` 加随机数 | 随机子样本 | `O(T)`，非确定（R4） |
| T2 | 时间热力图（达成率/资源/SSR 三行） | `A`, `K`, `G` | `initial_resources`, `n_heatmap_bins`, `ssr_ids` | 分箱直方图累加 | `O(N\cdot T\cdot\text{bins})` |
| T3 | 3D 瀑布图 | `A` | `target_specs` | 时间步分箱 | `O(N\cdot T)` |
| T4 | 2D 压缩瀑布图 | `A` | 同上 | 同上 | 同上 |

**A.4 脆弱性、最差影响与对比族**

| 编号 | 界面项 | 逐样本核读集 | 侧信息 | 聚合算子 | 恢复复杂度 |
|------|--------|--------------|--------|----------|------------|
| V1 | 脆弱性山脊线/单池曲线 | `BR`（该 banner 余额）加成功判定 | `\psi_\theta`, `\psi_{\mathrm{ui}}` | 分箱加 PAVA 加变更点 CI | `O(N_{\mathrm{reached}}\cdot J_{\text{bin}})` |
| V2 | 期末保底水位表 | `BP` | 无 | 均值/分位数 | `O(N_{\mathrm{reached}}\cdot\|\text{state}\|)` |
| V3 | 失败率总览 | 成功判定 | `\psi_{\mathrm{spec}}` | 比率 | `O(N\cdot(P+C))` |
| W1 | 最差影响：条件资源分布与分位数 | `FR` 加成功判定 | `\psi_\theta` | 条件分位数 | `O(N\log N)` |
| W2 | 最差影响：连续成功池数分布 | card_counts（合成池 id）加成功判定 | 同 W1 | 分布 | `O(N\cdot P_{\mathrm{synth}})` |
| C1 | 对比分析：分布对比与占优矩阵 | 每数据集一个 GDR 值 | `\psi_{\mathrm{spec}}` | DD bootstrap 加多重校正 | `O(N\cdot B)` |

**A.5 元信息族（不计入定理 3.1）**

| 编号 | 界面项 | 逐样本核读集 | 聚合算子 |
|------|--------|--------------|----------|
| M1 | 运行日志（warnings 去重截断） | `warnings` | 去重加上限（`service/batch_simulator.py:50`） |
| M2 | 数据集列表的策略标签 | `strategy_key`（或 `strategy_name`） | 计数 |

【事实】W1/W2 之后还有一步**重跑**（`core/worst_impact.py:172` 的 `prepare_simulation_config`、`core/retreat_search.py` 的 `PlanSearchEngine`）：面板最终显示的「最差影响模拟」「退路搜索」「方案搜索」是新模拟的输出，不是原数据集的函数。它们属于「由 `\Phi` 决定的新实验设计」，本文只把「由 `\Phi` 决定的输入部分」（W1/W2 的分位数、V1 的脆弱区间）计入界面族；重跑结果本身不可由原 `\Phi` 恢复，这是定义层面的，不是缺陷。


---

## 3 充分性定理

三个引理把「界面项可恢复」拆成三块：聚合量恒等（引理 3.1）、时间基恒等（引理 3.2）、累积快照可重放（引理 3.3）。定理 3.1 再把它们组装起来。

### 3.1 引理 3.1：六个聚合恒等式

**引理 3.1（聚合恒等式）【引理】** 记 `A`=`draw_card_ids`，`P`=`draw_pool_ids`，`C`=`draw_pity`，`\Gamma`=`bonus_events` 的赠卡多重集（每项及其 `pool_id`），`\mu` 为多重集计数。则对任一 `CompactResult` 的像 `y`：

$$
\begin{aligned}
&\text{(1)}\ \text{card\_counts} = \mu(A)+\mu(\Gamma),\\
&\text{(2)}\ \text{pool\_draw\_counts} = \mu(P),\\
&\text{(3)}\ \text{pool\_card\_counts} = \mu\big((P_i,A_i)_{i}\big)+\mu_{\text{pool}}(\Gamma),\\
&\text{(4)}\ \text{pool\_pity\_counts} = \mu\big(\{P_i: C_i=\text{真}\}\big),\\
&\text{(5)}\ \text{total\_draws} = |A|,\\
&\text{(6)}\ \text{pity\_triggers} = |\{i: C_i=\text{真}\}|.
\end{aligned}
$$

*证明*：逐条对应写入点。`collector.on_draw` 每次追加一个 `A` 元素并同时 `card_counts[card]+=1`、`pool_draw_counts[key]+=1`、`pool_card_counts[key][card]+=1`、`pity_triggered` 为真时 `pool_pity_counts[key]+=1`（`core/collector.py:76-96`）；`on_bonus` 把赠卡并入 `card_counts` 与 `pool_card_counts[pool_id]`（`core/collector.py:126-131`），且赠卡**不**进入 `A`；`total_draws` 与 `pity_triggers` 由 `SimulationStats` 逐抽累加（`service/gacha_service.py:537-538, 668-670`），与 `|A|`、`|\{i: C_i\}|` 同源。故六式成立。`\square`

【事实】在 5 个随包金标（`smart`、`fixed_count`、`target_hunting`、`pity_reserve`、`stop_on_target`，覆盖 `T=0`、86、100、395 四种形态）上逐式复算，六式全部成立（核验清单第 3 条）。

引理 3.1 有两点必须写明，否则会被误用：

1. **恒等式是单向的**：聚合量可由逐抽列重算，逐抽列不能由聚合量重算（§6.1 R5）。
2. **`total_consumed` 与 `total_gained` 不在六式内，且不可重算。** `total_consumed` 除逐抽扣费外还记账资源到期清算（`_settle_resource_expiry` 对清零记 `total_consumed`、对转换记源消耗与目标收入，`service/gacha_service.py:246-252`）；`total_gained` 还含等待期收入与里程碑资源（`service/gacha_service.py:597-604, 660-667`）。【事实】随包 9 个金标上 `total_consumed` 恰等于逐抽列之和（因无 `[resources.lifecycle]` 配置），但 `total_gained` 在 6 个金标上不等于逐抽列之和；有资源到期规则时前者也会不等（`tests/test_resource_lifecycle_integration.py:143` 断言非抽卡资源 `a` 的 `total_consumed` 为 100，而它零抽）。故二者不是聚合恒等式，而是独立字段。

### 3.2 引理 3.2：时间基

**引理 3.2（时间基恒等）【引理】** `draw_times` 单调不减；`final_time = t_0+\sum_k \text{wait\_durations}_k`，其中 `t_0` 为初始 `real_time`；且 `final_time\ge\max(\text{draw\_times})`。

*证明*：`real_time` 只在等待动作（`real_time += action.duration`，`service/gacha_service.py:594`）与收尾处被赋值，抽卡不推进时间；`draw_times` 记录当抽的 `real_time`（`core/collector.py:78`），故单调。`final_time` 在收尾处取 `real_time`（`service/gacha_service.py:672`），等于初值加全部等待时长。【事实】产品路径上 `t_0=0`（`service/batch_simulator.py:592` 的 `GachaState(resources=...)` 不传 `real_time`），9 个金标上 `final_time` 与等待时长之和逐位相等（如 `smart`：14515200.0 对 14515200.0）。`\square`

推论：**`final_time` 与 `wait_durations` 互为载体**（相差 `t_0`，而 `t_0` 在 `\psi_\theta` 里）。这就是定义 2.4 与「代码读集」的不同：代码里「模拟天数」只读 `final_time`，但信息上 `wait_durations` 同样能给出它。定理 4.2 的载体类 C11 正是这一对。

### 3.3 引理 3.3：累积快照可重放

**引理 3.3（累积快照可重放）【引理】** 给定 `(A,P,t,C,K,G,\Gamma,I,BR)` 与 `\psi_\theta` 的 `pool_end_times`，单遍算法 `W`（`core/streaming.py:271-400`）的输出唯一确定。

*证明*：`W` 是无随机性的单循环：先按 `\Gamma` 建 `draw_index\to` 赠卡索引（`:56-58`），再按序合并九个平行数组（`:60-81`），然后单遍累加并在 `t>\text{pool\_end\_time}` 时落快照（`:350-370`），最后对未越过的池补落快照（`:373-391`）。读取集恰为左列，全为 `\Phi_{\min}` 成员（`pool_end_times` 属 `\psi_\theta`）。`\square`

【事实】此处有一个必须记录的边界：**两条提取器实现不是同一个函数**。`WorkerLocalExtractor` 的快照含 `pool_end_time` 与 `pool_id`，`DrawSequenceExtractor._update_cumulative` 的同名快照**不含** `pool_end_time`，且两者对「越过结束时刻的那一抽」是否计入不同（前者先累加后判、后者先判后累加）。实测同一 compact 两条路径的快照键集差异为 `{pool_end_time}`。

后果：`compute_gdr_from_cumulative` 把 `cum_snapshot.get('pool_end_time', 0)` 当作 `final_time`（`core/gdr.py:812`）用于可达过滤，故走 `DrawSequenceExtractor` 的数据集上可达变体 GDR 的 `final_time` 退化为 0，分母只剩永久开放的池。这不影响定理 3.1（定理指定用 `W` 重放），但影响「恢复出来的对象是否等于面板当时看到的对象」，故列入 §6.2 G5。

### 3.4 引理 3.4：合并数组与赠卡行

**引理 3.4（合并数组）【引理】** `_build_merged_draw_arrays` 的输出是 `(A,P,t,C,K,G,N,M,\Gamma)` 的确定性函数：正常抽卡行原样，赠卡行插在 `draw_index+1`、继承该抽的时间与池、`is_gift=1`、资源列占位空。

*证明*：`core/streaming.py:7-85` 的循环与占位规则。【事实】该函数的建索引优化把复杂度从 `O(T\cdot|\Gamma|)` 降到 `O(T+|\Gamma|)`（`:52-58` 的注释记载 707.7 降到 325.6 µs/样本），本文实测 T=395 时 239.5 µs。`\square`

### 3.5 定理 3.1：`\Phi_{\min}` 充分

**定理 3.1（充分性）【定理】** 令

$$
\Phi_{\min}=\{A,P,t,C,N,M,K,G,I,TC,FR,T_f,BR,BP,E,Y\}
$$

（即摘要第 1 条列出的 16 字段）。则对附表 A 的全部 28 个界面项 `j` 中的 27 个，存在可计算 `R_j` 使定义 2.2 成立（`\psi` 取 §1.4 的四类）。即 `\Phi_{\min}` 在 E1 意义下对界面族充分。

*证明*：按恢复路径分四组构造 `R_j`。

**(i) 聚合组**（S1-S12、P1-P5、V3、W1、W2、C1）。这些项的核只读 `\Phi_{\mathrm{agg}}` 的键与其派生。先构造 `\rho:\mathcal Y_{\Phi_{\min}}\to\mathcal Y_{\Phi_{\mathrm{agg}}}`：

$$
\rho=\big(\text{引理 3.1 的六式}\big)\ \cup\ \big(TC,FR,T_f,BR,BP,E\ \text{直取}\big)\ \cup\ \big(\delta\ \text{由}\ P\ \text{分组重算}\big).
$$

逐键核对：`card_counts`（式 1）、`pool_draw_counts`（式 2）、`pool_card_counts`（式 3）、`pool_pity_counts`（式 4）、`total_draws`（式 5）、`pity_triggers`（式 6）、`total_consumed`、`final_resources`、`final_time`、`banner_end_resources`、`banner_end_pity_states`、`bonus_events` 直取，`pool_resources_consumed` 与 `pool_resources_gained` 由 `(P,K,G)` 按池求和，`pool_counter_max` 由 `(P,M)` 按池取最大，`pool_pity_names` 由 `(P,N)` 按池收集。**`total_gained` 是唯一不能由 `\Phi_{\min}` 推出的键**（§3.1 第 2 点），但【事实】无任何界面项读取它：全库 `.get('total_gained')` 的唯一读点是 `extract_aggregate` 自身的透传（`core/streaming.py:191`），而 `\Phi_{\mathrm{agg}}` 的 `total_gained` 在被 GDR 与面板消费时无人读取（`gdr.py` 中它只作为伪 compact 的写入键）。故 `R_j` 只需 `\rho` 的 16 个键。

于是 `R_j=E_j\circ(\kappa_j\circ\rho)^{\otimes N}`，正确性由引理 2.1 与 `\rho` 的逐键等式给出。

**(ii) 轨迹组**（T2、T3、T4）。核只依赖 `A`（加 `K`、`G` 与 `\psi_{\mathrm{ui}}` 的分箱参数）。`R_j` 就是按 `gui/analysis_panel.py:800-1025` 的公式重算：逐抽累计目标计数、按 `i` 分箱累加。引理 3.4 保证赠卡行位置可重放。

**(iii) 累积组**（S11、S13、P4 的累积模式）。`R_j` 由引理 3.3 的 `W` 重放得快照，再套 `compute_gdr_from_cumulative`。`W` 的输入全在 `\Phi_{\min}\cup\psi_\theta` 内。

**(iv) 直读组**（S4 的 `\alpha` 分位、V1 的 `BR`、V2 的 `BP`、W1 的 `FR`、S1 的 `T_f`）。`R_j` 直接取字段，再套面板原有统计量。

四组覆盖附表 A 的全部 `j`（S1-S13、P1-P5、T2-T4、V1-V3、W1-W2、C1 共 27 项）。T1 因含随机抽样不在定理内（§6.1 R4）。`\square`

**推论 3.2【命题】** `\Phi_{\mathrm{full}}` 充分（`\Phi_{\min}\subseteq\Phi`，取 `R_j\circ\pi_{\Phi_{\min}}` 即可）。

**推论 3.3【命题】** `\Phi_{\mathrm{agg}}`（17 键）不充分，且不可由自身修补。两个独立理由：

1. **缺 `initial_counts`**。17 键中没有它，也没有任何键能推出它（`card_counts` 只含本次新获得，`final_resources` 是资源不是卡）。反例 6.4 给出实测：compact 路径 1.0、聚合路径 0.0。
2. **缺逐抽列**。T2-T4、S13、S11 需要逐抽顺序或时间切分，`\Phi_{\mathrm{agg}}` 把它们压成计数后不可逆（R5）。

推论 3.3 的直接后果：**当前 GUI 的摘要与 GDR 面板走 `\Phi_{\mathrm{agg}}`，因此对「初始持有」场景显示错误值**。这不是精度问题，是可恢复性缺口。

### 3.6 恢复函数的公共结构

把四组 `R_j` 抽象出来，公共结构是三步：

$$
\underbrace{\pi_{\Phi_{\min}}(y)}_{\text{16 字段}}\ \xrightarrow{\ \rho\ }\ \underbrace{\Phi_{\mathrm{agg}}(y)}_{\text{17 键}}\ \xrightarrow{\ \kappa_j\ }\ \underbrace{z_j}_{\text{逐样本中间量}}\ \xrightarrow{\ E_j\ }\ I_j .
$$

第二步之外的轨迹组与累积组各走一条支路（`A\mapsto` 逐抽曲线；`W\mapsto` 快照）。这三步也是实现层应固定的接口契约：`\rho` 是「聚合器」、`\kappa_j` 是「逐样本核」、`E_j` 是「面板统计量」。P89 的 `ExtractorSpec.produces` 目前只声明 `\Phi_{\mathrm{agg}}` 的键，**没有声明 `\Phi_{\min}\setminus S_{\mathrm{agg}}` 的 10 个字段**（`A`、`P`、`t`、`C`、`N`、`M`、`K`、`G`、`I`、`Y`），其中 `I` 与 `Y` 恰是 G1、G2 两条缺口。这是 §8.3 待裁决 2 的由来。

---

## 4 最小充分集

### 4.1 定理 4.1：`\Phi_{\min}` 极小

**定理 4.1（极小性）【定理】** 对每个 `f\in\Phi_{\min}`，存在 `(y,y')\in\mathcal Y^2` 与 `j\in J` 使

$$
\pi_{\Phi_{\min}\setminus\{f\}}(y)=\pi_{\Phi_{\min}\setminus\{f\}}(y'),\qquad \psi\ \text{相同},\qquad I_j(y)\ne I_j(y').
$$

即 `\Phi_{\min}\setminus\{f\}` 不充分，故 `\Phi_{\min}` 极小。

*证明*：逐字段构造，见表 4.1。每一行是一对构造型 compact（**不要求来自真实轨迹**，只要求是表示空间 `\mathcal Y` 中的点；这对最小性证明充分：若两者都在 `\mathcal Y` 中而界面输出不同，则任何 `R_j` 都必须读该字段）。「见证项」列的取值全部来自探针实测（核验清单第 5 条），不是纸面推演。

**表 4.1：16 组区分性反例（每行只改一个字段，输出列为探针实测）**

| # | 字段 `f` | 见证界面项 | `c_1` 的输出 | `c_2` 的输出 | 只改了什么 |
|---|-----------|------------|----------------|----------------|------------|
| 1 | `A` | 时间序列与瀑布（累计目标曲线） | `(0,1)` | `(1,1)` | 抽卡顺序 `X,A\to A,X` |
| 2 | `P` | 每池平均抽卡数 | `\{(b_1,2)\}` | `\{(b_1,1),(b_2,1)\}` | 池归属 `b_1b_1\to b_1b_2` |
| 3 | `t` | 截止 `b_1` 的累积快照 | `\text{cum\_draws}=4`，`\{X{:}3,A{:}1\}`，达成率 1.0 | `\text{cum\_draws}=2`，`\{X{:}2\}`，达成率 0.0 | 抽时 `[0,1,2,3]\to[0,100,200,300]` |
| 4 | `C` | 累积保底抽数与事件类型 | `1`，`\text{pity\_hit}` | `0`，`\text{early\_hit}` | 保底标志 `(\text{假},\text{真})\to(\text{假},\text{假})` |
| 5 | `N` | 过程分析 `pity_name` | `['hard']` | `['soft']` | 保底名 `hard\to soft` |
| 6 | `M` | 过程分析 `counter_max` | `90` | `55` | 计数器峰值 `90\to 55` |
| 7 | `K` | 累积快照消耗与热图资源行 | `\{draw\_resource{:}320\}` | `\{draw\_resource{:}640\}` | 每抽扣费 `160\to 320` |
| 8 | `G` | 累积快照收入与热图资源行 | `\{\}` | `\{draw\_resource{:}100\}` | 第二抽加 100 收入 |
| 9 | `I` | 简单目标达成率（`qty=5`） | `0.6` | `0.2` | 初始持有 `A{:}2\to\varnothing` |
| 10 | `TC` | 资源消耗 GDR | `320` | `1320` | 到期清算多记 1000 |
| 11 | `FR` | 资源剩余 GDR | `680.0` | `0.0` | 期末资源 `680\to 0` |
| 12 | `T_f` | 摘要「平均模拟天数」 | `0.0` | `168.0` | 结束时刻 `0\to 14515200` |
| 13 | `BR` | 脆弱性池集合与累积伪终值 | `['b_1']`，`\{draw\_resource{:}680\}` | `[]`，`\{\}` | 期末快照置空 |
| 14 | `BP` | 脆弱性保底水位表 | `['b_1']` | `[]` | 期末保底快照置空 |
| 15 | `E` | 累积卡计数与累积达成率 | `\{X{:}2\}`，`0.0` | `\{X{:}2,A{:}1\}`，`1.0` | 加一条赠卡事件（不增抽） |
| 16 | `Y` | 抽数转化效率与事件类型 | `1.0`，`\text{pity\_hit}` | `0.5`，`\text{resource\_draw}` | 池类型 `\text{角色}\to\text{资源}` |

`\square`

三点说明：

1. 第 4 行只改 `draw_pity` 一个 `\Phi_{\min}` 成员（`pool_pity_counts` 与 `pity_triggers` 随之清空，二者不在 `\Phi_{\min}`，允许）；早期草稿误把 `draw_pity_names` 也改了，那会破坏「只差一个字段」的前提，已更正并复测。
2. 第 7 行故意让逐抽扣费之和不等于 `TC`。这在真实轨迹里不可能（无到期规则时二者相等），但最小性只需区分性，不需可实现性。若要求可实现性，可把第 10 行换成带 `[resources.lifecycle]` 的真实配置（`tests/test_resource_lifecycle_integration.py:143` 即该形态），第 7 行则只能靠构造。
3. 第 15 行是本表最有信息量的一行：它说明 `bonus_events` 与 `card_counts` 的**差**才是「draw-only 口径」的信息载体。这也是过程分析与转变分析都要减赠卡的原因（`core/process_trace.py:49-51`、`core/streaming.py:419-425`）。

### 4.2 定理 4.2：`\Phi_{\min}` 基数最小

**定理 4.2（最小性）【定理】** 任何充分集 `\Phi'\subseteq\Phi` 满足 `|\Phi'|\ge 16`；`\Phi_{\min}` 取到等号。

*证明*：给出 16 个界面项 `w_1,\dots,w_{16}`，使

(a) `\mathrm{car}(w_i)\cap\Phi` 两两不交；

(b) 对每个 `i` 存在 `(y,y')` 与 `\psi`，使 `w_i(y)\ne w_i(y')` 而二者只在 `\mathrm{car}(w_i)` 内不同。

若 `\Phi'` 充分，则对每个 `i` 必有 `\Phi'\cap\mathrm{car}(w_i)\ne\varnothing`：否则 `w_i` 在 `\Phi'` 上取常值（`w_i` 是 `\mathrm{car}(w_i)\cup\psi` 的函数），与 (b) 矛盾。由 (a) 两两不交得 `|\Phi'|\ge\sum_i 1=16`。`\Phi_{\min}` 恰在每个 `\mathrm{car}(w_i)` 中取一个（§4.1 表格的 16 行即选取器），且由定理 3.1 充分，故取等。`\square`

16 个载体类如下（「证据」列给出 (b) 的构造位置）：

| 类 | `\mathrm{car}(w_i)` | 见证项 `w_i` | 为何其它字段不能替代 | 证据 |
|----|----------------------|---------------|----------------------|------|
| C1 | `\{A\}` | 逐抽目标累计曲线（T3） | 只有 `A` 携带逐抽顺序，聚合量无顺序 | 表 4.1 行 1 |
| C2 | `\{t\}` | 截止 `b_1` 的累积快照（S13） | 只有 `t` 携带逐抽时刻 | 行 3 |
| C3 | `\{C\}` | 累积保底抽数（S13/P1） | 只有 `C` 携带逐抽保底标志；`pool_pity_counts` 只有池级总数 | 行 4 |
| C4 | `\{N\}` | 过程 `pity_name`（P1） | 保底名不在任何计数里 | 行 5 |
| C5 | `\{M\}` | 过程 `counter_max`（P1） | 峰值不在任何计数里 | 行 6 |
| C6 | `\{K\}` | 热图资源行（T2）与累积消耗 | 逐抽扣费的时间剖面，`TC` 只有总量 | 行 7 |
| C7 | `\{G\}` | 热图资源行（T2）与累积收入 | 逐抽收入剖面，`total_gained` 只有总量 | 行 8 |
| C8 | `\{I\}` | 目标达成率（S1/S2） | 初始与新增不可由总数拆分 | 行 9 |
| C9 | `\{TC\}` | 资源消耗 GDR（S3） | 含非抽卡记账（到期清算），不可由 `K` 重算 | 行 10 |
| C10 | `\{FR\}` | 资源剩余 GDR（S3） | 需初始资源（`\notin\Phi`），不可由收支重算 | 行 11 |
| C11 | `\{T_f,\ \text{wait\_durations}\}` | 平均模拟天数（S1） | 尾随等待的长度只在此二者中 | 行 12 与引理 3.2 |
| C12 | `\{BR\}` | 脆弱性曲线（V1） | 期末余额快照，唯一载体 | 行 13 |
| C13 | `\{BP\}` | 保底水位表（V2） | 期末保底快照，唯一载体 | 行 14 |
| C14 | `\{E\}` | 累积达成率与 draw-only 判定（S13/P1） | 赠卡与抽卡的差只在 `E` | 行 15 |
| C15 | `\{Y\}` | 抽数转化效率（S3）与事件类型（P1） | 池类型是标签，与计数正交 | 行 16 |
| C16 | `\{P,\ \text{pool\_draw\_counts}\}` | 每池平均抽卡数（S12） | 池归属只在 `P` 或 `pool_draw_counts` 中 | 行 2 |

C16 的载体只列两个：另两项池级输出的载体分别是 `\{P,\text{pool\_card\_counts}\}` 与 `\{P,\text{pool\_pity\_counts}\}`，它们与 C1、C3 相交（都含 `A` 或 `C`），故不提高下界；一旦选定 `P`，三项池级输出自动覆盖。这是 (a) 的检验点，也是下界恰为 16 而不是 18 的原因。

**推论 4.3【命题】最小集不唯一。** 把 `\{P\}` 换成 `\{\text{pool\_draw\_counts},\text{pool\_card\_counts},\text{pool\_pity\_counts}\}` 得一个 18 字段的极小集；把 `T_f` 换成 `\text{wait\_durations}` 同理。故「极小」是结构性质，「最小」是全序比较下的性质，二者只在本文的选取上重合。

**推论 4.4【命题】若 `\psi\supseteq\{\text{store}\}`，则 `|\Phi_{\min}|=15`。** `Y` 的载体 C15 可由 `\theta` 推出（`derive_pool_type_from_distribution`，`gui/main_window.py:412-415`）。GUI 与 WebUI 的分析入口都持有 `store`，故工程上应取 15 字段版本；理论文档取 16 字段版本（不假设外部配置可得）。

### 4.3 逐字段判决表（32 行）

【事实】把 `\Phi_{\mathrm{full}}` 的 32 个字段逐一判决。判据：是否属于某个 C_i；若不属于，是「可重算」还是「无消费方」。

| # | 字段 | 判决 | 依据 |
|---|------|------|------|
| 1 | `draw_card_ids` | 必要（C1） | 表 4.1 行 1 |
| 2 | `draw_pool_ids` | 必要（C16） | 行 2 |
| 3 | `draw_times` | 必要（C2） | 行 3 |
| 4 | `draw_pity` | 必要（C3） | 行 4 |
| 5 | `draw_pity_names` | 必要（C4） | 行 5 |
| 6 | `draw_pity_counter_max` | 必要（C5） | 行 6 |
| 7 | `draw_resources_consumed` | 必要（C6） | 行 7 |
| 8 | `draw_resources_gained` | 必要（C7） | 行 8 |
| 9 | `wait_durations` | 冗余（C11 的等价载体） | 引理 3.2，与 `T_f` 取一 |
| 10 | `total_consumed` | 必要（C9） | 行 10，含非抽卡记账 |
| 11 | `total_gained` | 冗余（无消费方，且不可重算） | `gdr.py` 只写不读；面板不读 |
| 12 | `card_counts` | 冗余（可重算） | 引理 3.1(1) |
| 13 | `initial_counts` | 必要（C8） | 行 9 |
| 14 | `pool_draw_counts` | 冗余（可重算） | 引理 3.1(2) |
| 15 | `pool_card_counts` | 冗余（可重算） | 引理 3.1(3) |
| 16 | `pool_pity_counts` | 冗余（可重算） | 引理 3.1(4) |
| 17 | `total_draws` | 冗余（可重算） | 引理 3.1(5) |
| 18 | `total_waits` | 冗余（无消费方） | 全库仅 `result_types` 与 `gacha_service` 赋值 |
| 19 | `pity_triggers` | 冗余（可重算） | 引理 3.1(6) |
| 20 | `iterations` | 冗余（无分析面板消费方） | 诊断信息经 `warnings` 文本外显 |
| 21 | `warnings` | 冗余（对分析族） | 仅 M1 日志；计入则加 1 字段 |
| 22 | `final_resources` | 必要（C10） | 行 11 |
| 23 | `final_time` | 必要（C11） | 行 12 |
| 24 | `final_pity_state` | 冗余（当前无消费方） | 全库仅 `gacha_service.py:681` 赋值；若面板显示终局保底则升为必要 |
| 25 | `banner_end_resources` | 必要（C12） | 行 13 |
| 26 | `banner_end_pity_states` | 必要（C13） | 行 14 |
| 27 | `bonus_events` | 必要（C14） | 行 15 |
| 28 | `pool_types` | 必要（C15），可被 `\psi` 吸收 | 行 16 |
| 29 | `strategy_name` | 冗余（与 `strategy_key` 取一） | M2 只需其一 |
| 30 | `strategy_key` | 冗余（对分析族）；M2 取一 | 同上 |
| 31 | `result_version` | 非信息（元数据） | 序列化版本号 |
| 32 | `generated_at` | 非信息（元数据） | 墙钟时间 |

合计：必要 16（对应 C1-C16）、冗余 14、非信息 2。**「冗余」有两种含义，混用会得出「可以删字段」的错误结论**：

- **可重算冗余**（12、14、15、16、17、19）：能从 `\Phi_{\min}` 推出，代价是 `O(T)` 重放。
- **无消费方冗余**（11、18、20、21、24、29、30）：推不出，但当前没有界面项读它。

后者不可删的理由与 O3 §6.2 相同：`CompactResult` 同时是**序列化格式**与**复算输入**。删「无消费方」字段会让旧数据集无法与新结果对比（`total_gained` 是累积路径伪终值的回退输入，`final_pity_state` 是早停场景唯一的终局保底证据）。故本文的 `\Phi_{\min}` 是**信息基**，不是**建议删除的字段表**。


---

## 5 计算量分析

### 5.1 复杂度口径

先把「恢复成本」的六种量级钉死，后面所有表格都按此计：

| 记号 | 含义 | 本项目对应操作 |
|------|------|----------------|
| `O(1)` | 直接读一个字段或一个字典键 | `compact['final_resources']` |
| `O(P+C)` | 遍历池集或卡集 | 由 `(P,A)` 重算 `pool_draw_counts` |
| `O(T)` | 单遍扫描逐抽列 | `extract_aggregate`、`_build_merged_draw_arrays` |
| `O(T\cdot P)` | 逐抽乘逐池 | `DrawSequenceExtractor._update_cumulative` |
| `O(N\cdot T)` | 对 `N` 个样本各扫一遍 | 面板在「最小集加重算」下的总成本 |
| `O(N\log N)` 或 `O(N\cdot B)` | 分位数、bootstrap | VaR、BCa 区间、DD 检验 |

其中 `T` 为抽数、`P` 为池数、`C` 为卡种数、`B` 为 banner 数、`N` 为样本数。本文基准样本取随包金标 `smart`：`T=395`、`P=8`（`pool_draw_counts` 非空的池）、`B=8`、`C=19`。

### 5.2 实测基准

【事实】下表为单次调用的实测中位数（`timeit`，200 次，Windows/Python 同机；绝对值为量级参考，比值才是结论）：

**表 5.2：单次调用的实测成本（金标 `smart`，T=395，P=8，C=19）**

| 操作 | 单次成本 | 复杂度 | 备注 |
|------|----------|--------|------|
| 直读 3 个标量字段 | 0.080 µs | `O(1)` | `final_resources`、`final_time`、`banner_end_resources` |
| `compute_gdr_from_compact`（compact 入参） | 1.5 µs | `O(P+C)` | 单指标单样本 |
| 同上（aggregate 入参） | 2.1 µs | `O(P+C)` | 略慢，因 `pool_types` 缺失走默认分支 |
| `infer_events`（序列路径） | 113.2 µs | `O(T)` | 读 6 个逐抽列 |
| `infer_events`（聚合路径） | 16.3 µs | `O(P+C)` | 读 5 个聚合键 |
| `extract_aggregate` | 217.8 µs | `O(T)` | 17 键 |
| `_build_merged_draw_arrays` | 239.5 µs | `O(T+B)` | 9 个平行数组 |
| `_update_cumulative` | 1.12 ms | `O(T\cdot P)` | 嵌套循环 |
| `_update_heatmap` | 3.33 ms | `O(T\cdot\text{bins})` | 每抽两次 `np.digitize` |
| `WorkerLocalExtractor.process`（单遍） | 2.83 ms | `O(T\cdot\text{bins}+T\cdot P)` | 生产路径，一次拿全 |
| 累积快照 `dict` 拷贝 | 0.08 µs | `O(P+C)` | 已存快照的读取成本 |

### 5.3 「最小集 + 重算」对「扩展集 + 直读」

【事实】下表逐界面项给出两条路径的复杂度与 `N=1000` 的估计耗时。估计值由实测单次成本线性外推（标「估」），不是实测总量。左列的语义须先说明：**「最小集 + 重算」指数据集只持久化 `\Phi_{\min}`（不存聚合量、不存缓存）**，这是一种假想的存储格式；当前实现持久化的是 `\Phi_{\mathrm{agg}}` 加三个缓存，故右列才对应现状。

**表 5.3：「最小集 + 重算」对「扩展集 + 直读」的复杂度与估计耗时（N=1000）**

| 界面项 | 最小集 + 重算 | `N=1000` 估 | 扩展集 + 直读 | `N=1000` 估 | 加速比 |
|--------|---------------|---------------|---------------|---------------|--------|
| S1 摘要快速统计 | `O(N\cdot T)` | 0.218 s | `O(N)` | 0.1 ms | `\approx 2000\times` |
| S2 GDR 统计表（21 条） | `O(N\cdot T+N\cdot\|G\|(P+C))` | 0.25 s | `O(N\cdot\|G\|(P+C))` | 0.044 s | `\approx 6\times` |
| S3 GDR 分布（hist/cdf） | 同上 | 0.25 s | 同上 | 0.044 s | `\approx 6\times` |
| S4 VaR/CVaR（含 bootstrap） | `O(N\log N+N\cdot B)` | 由 bootstrap 主导 | 同左 | 同左 | `\approx 1\times` |
| S8 相关性 | 同 S2 | 0.25 s | `O(N\cdot\|G\|(P+C))` | 0.044 s | `\approx 6\times` |
| S12 每池分析 | `O(N\cdot T)` | 0.218 s | `O(N\cdot P)` | 0.1 ms | `\approx 2000\times` |
| S13 截止每 banner | `O(N\cdot T\cdot B)` | 1.12 s | `O(N\cdot P)` | 0.08 ms | `\approx 14000\times` |
| P1 事件类型分布 | `O(N\cdot T)` | 0.113 s | `O(N\cdot(P+C))` | 0.016 s | `\approx 7\times` |
| P3 转变分析 | `O(N\cdot T\cdot B)` | 1.12 s | `O(N)` | 0.08 ms | `\approx 14000\times` |
| T2 时间热力图 | `O(N\cdot T\cdot\text{bins})` | 3.33 s | `O(1)`（读已存直方图） | `<0.1` ms | `\approx 30000\times` |
| T3 时间序列 | `O(20\cdot T)` | 0.8 ms | `O(20\cdot T)` | 0.8 ms | `1\times` |
| V1 脆弱性曲线 | `O(N\cdot(P+C))` | 0.044 s | 同左（`BR` 两侧都直读） | 0.044 s | `1\times` |
| W1 最差影响分位数 | `O(N\log N)` | `<1` ms | 同左 | 同左 | `1\times` |
| C1 对比占优矩阵 | `O(N\cdot B_{\text{boot}})` | 由 bootstrap 主导 | 同左 | 同左 | `1\times` |

三条读法：

1. **加速比集中在两类操作**：把逐抽列压成聚合量（S1、S12、P1），以及按时间切分（S13、P3、T2）。后者的重放是 `O(T\cdot P)`，代价最高（1.12 ms 对 0.08 µs）。
2. **统计推断类项的加速比接近 1**，因为它们的成本由 bootstrap 或排序主导，聚合量的重算只是零头。这解释了为什么「保留聚合量」在 GDR 面板上感觉不到，而在「截止每 banner」「转变分析」「热力图」上差别极其明显。
3. **脆弱性与最差影响不因最小集而变慢**，因为它们读的 `BR`、`FR` 本来就是直读字段（C12、C10）。这也说明这两个面板是「最省」的：它们的恢复成本与 `\Phi_{\min}` 版本无关。

### 5.4 阈值：何时值得保留冗余

**命题 5.1（存储不经济）【命题】** 设 `\Phi'` 充分且包含必须的逐抽列，则删去可重算聚合量不改变渐近空间复杂度。

*证明*：由定理 4.2，任何充分集必与 C1、C2、C6、C7 的载体相交，而这四类的载体 `A`、`t`、`K`、`G` 都是 `\Theta(T)` 的列，故任何充分集的存储量是 `\Theta(T)`。可重算聚合量是 `\Theta(P+C)`，且 `P+C\ll T`。两者同为 `\Theta(T)`，删聚合量不改变渐近量级。`\square`

这条命题的意义：**「最小充分集」在存储上没有收益**。它的价值在接口契约（哪些字段必须一起走）、下界证明（16 是硬下界）、以及迁移检查（数据集格式升级时哪些字段不能丢）。

**命题 5.2（冗余的拐点）【命题】** 记 `M` 为同一数据集上的分析次数、`S` 为聚合量的一次性存储开销（按单样本计）、`c_{\text{read}}` 为读取成本、`c_{\text{replay}}` 为重算成本。保留聚合量的净收益为

$$
\Delta(M)=\underbrace{M\cdot N\cdot c_{\text{replay}}}_{\text{省下的重算}}-\Big(\underbrace{S\cdot N}_{\text{一次性存储}}+\underbrace{M\cdot N\cdot c_{\text{read}}}_{\text{每次读取}}\Big).
$$

代入实测：`c_{\text{replay}}=217.8` µs、`c_{\text{read}}\approx 0.08` µs、`S\cdot N` 为 `N\cdot(P+C)` 个整数（`N=1000` 时约 216 kB，写入约 0.1 s）。于是

$$
\Delta(M)>0\iff M>\frac{S}{c_{\text{replay}}-c_{\text{read}}}\approx\frac{0.1\ \text{s}}{217.7\ \mu\text{s}}\approx 460 .
$$

即**只有当同一数据集被分析不足约 460 次时才需要犹豫**；超过这个次数，保留聚合量必定更省。考虑到一次面板分析里 21 个 GDR 各要扫一遍，单次分析相当于 21 次重算，实际门槛降到约 22 次。反向拐点出现在 `T` 极小时：只有 `T<1` 抽才可能重算更便宜，现实规模（`T\ge 10`）不出现。

*证明*：代入实测值。`c_{\text{replay}}/c_{\text{read}}\approx 2.7\times 10^{3}`，故时间项的差远大于读取项，门槛由一次性存储项决定。`\square`

【推测】460 这个数字对落盘格式敏感：若聚合量随数据集一起压缩（十倍量级），存储项下降一个数量级，门槛降到约 50 次。量级结论不变。

**命题 5.3（两条空间边界）【命题】** 若界面族收缩为「聚合组」（去掉 T1-T4、S11、S13），则最小充分集的空间类从 `\Theta(T)` 降到 `\Theta(P+C)`，其字段为

$$
\Phi_{\mathrm{agg}}^{+}=\{\text{card\_counts},\text{initial\_counts},\text{total\_draws},\text{pity\_triggers},\text{pool\_draw\_counts},\text{pool\_card\_counts},\text{pool\_pity\_counts},\text{pool\_counter\_max},\text{pool\_pity\_names},\text{total\_consumed},\text{final\_resources},\text{final\_time},\text{banner\_end\_resources},\text{banner\_end\_pity\_states},\text{bonus\_events},\text{pool\_types}\}
$$

（16 个键，与 `\Phi_{\min}` 同基数但不同空间类；`pool\_counter\_max` 与 `pool\_pity\_names` 在此不可省，因为逐抽列已不在集合内。）

*证明*：删去逐抽项后，引理 3.1 的六式不再可用（无 `A,P,C`），故六个聚合量必须直存；T1-T4 与 S13、S11 是唯一需要 `A,t,K,G` 的项，去掉后 `\Phi_{\mathrm{agg}}^{+}` 覆盖剩余全部项（S1-S12、P1-P5、V1-V3、W1-W2、C1）。空间由 `\Theta(N\cdot T)` 降为 `\Theta(N\cdot(P+C))`。`\square`

命题 5.3 就是「计算量最优集」的完整答案：**不存在一个既省空间又支持轨迹项的充分集**。要省空间必须放弃轨迹面板（时间序列、瀑布、热力图、截止每 banner 的山脊线），这是产品决策，不是优化问题。

### 5.5 在 `\Phi_{\min}` 之上建议保留的字段

【建议】按「收益/成本」排序，在 `\Phi_{\min}` 之上追加：

| 追加字段 | 空间 | 换来的 | 结论 |
|----------|------|--------|------|
| `card_counts`、`pool_draw_counts`、`pool_card_counts`、`pool_pity_counts`、`total_draws`、`pity_triggers` | `\Theta(P+C)` | 省 `O(N\cdot T)`（S1、S12、P1 约 2000 倍） | **必留** |
| `total_gained` | `O(1)` | 累积路径伪终值的回退输入 | **必留**（虽无面板读它） |
| `pool_counter_max`、`pool_pity_names` | `\Theta(P)` | 过程面板免去 `O(T)` 重算（113 µs 降到 16 µs） | **必留** |
| 数据集层 `cumulative_snapshots` | `\Theta(N\cdot P\cdot(P+C))` | 省 `O(N\cdot T\cdot P)`（1.12 s 降到 0.08 ms） | **必留**（若用 S13/P3） |
| 数据集层 `heatmap` 直方图 | `\Theta(N\cdot\text{bins})` | 省 `O(N\cdot T\cdot\text{bins})`（3.33 s 降到 0） | **必留**（若用 T2） |
| 数据集层 `kept_sequences` | `\Theta(\text{max\_keep}\cdot T)` | 轨迹项唯一来源 | 必留，但需在 UI 明示只覆盖前 200 条 |
| `wait_durations`、`total_waits`、`iterations`、`final_pity_state` | 小 | 当前无面板受益 | 留作诊断，不计入分析契约 |

一句话：**界面层的性能瓶颈不在 `CompactResult` 的字段选择，而在数据集层缓存哪些投影**。把 `\Phi_{\min}` 当作「必须打的包」，把聚合量与三个数据集缓存当作「必须预热的派生量」。

---

## 6 不可恢复项与边界条件

本节是全篇最需要被后续文档继承的部分：前四节说「能」，本节说「不能」。按成因分四类：对象不存在（R1、R2）、外部量缺失（R3）、确定性缺口（R4）、不可逆投影（R5 与 §6.2 的 G1-G7）。

### 6.1 结构性不可恢复

**R1（早停时未到期 banner 的期末快照不存在）【定理】** 若某 banner 的结束时刻 `\tau_b` 满足 `\tau_b>\text{final\_time}`，则 `BR(b)` 与 `BP(b)` 在 `\Phi_{\mathrm{full}}` 中为空，且不存在 `R` 能补。

*证明*：写入点只在 `real\_time\ge \tau_b` 的检查块（`service/gacha_service.py:614-620, 636-642, 651-657`）。若全程 `real\_time<\tau_b`，写入从未发生。补出该值等价于回答「若模拟继续到 `\tau_b` 会剩多少资源」，这是反事实，需要重跑（新的 `\omega`），不属于 `\sigma(\Phi)` 可测的量。`\square`

【反例 6.1】随包金标 `stop_on_target`（86 抽，`final_time=0`）：`banner_end_resources={}`、`banner_end_pity_states={}`。后果是脆弱性分析的池集合为空并直接早退（`core/vulnerability.py:546-556` 的 `if not all_pool_ids: return`），退路搜索与方案搜索的预设值同样缺失。【事实】同一配置换成 `smart`（跑满时间轴）时 8 个 banner 全部有快照。

**R2（banner 结束时刻的精确余额不可得）【事实】** `on_banner_end` 采样的时点是「首个满足 `real\_time\ge\tau_b` 的检查点」，不是 `\tau_b` 本身。

*机制*：等待动作一次性推进 `action.duration`（`service/gacha_service.py:594`），随后才检查 banner 结束（`:636-642`）。若一次 30 天等待跨越 `\tau_b`，快照记录的是 30 天后（含该段收入）的余额。

**【推测】** 该偏差在「日收入 vs 等待粒度」同阶时可达数个百分点；本项目策略的等待粒度通常对齐到下一个事件（开池、到期、目标），因此跨度有限，但并未被任何断言约束。若要精确到 `\tau_b`，需在快照时按收入函数做段内积分，属实现变更，不是字段问题。

【反例 6.2】配置：单 banner，`\tau_b=86400`（第 1 天末）；策略在 `t=0` 返回 `WaitAction(duration=2592000)`（30 天）。检查点在 `t=2592000` 触发，快照记录的是第 30 天末的余额（含第 1 至 30 天的全部收入），而 `\tau_b` 时刻的真实余额只含第 1 天收入。两者之差等于 29 天收入。【事实】采样时点如左；【推测】差值大小取决于收入函数与等待粒度，本文未做数值标定，故不给出具体百分点。

**R3（`\Phi` 之外的配置量）【定理】** 下列量不在 `\Phi` 内，且不可由 `\Phi` 推出：`initial_resources`、初始 `real_time` `t_0`、不抽卡基线（`no_draw_resources`/`no_draw_pool_resources`）、`pool_end_times`、`n_heatmap_bins`。

*证明*：`\Phi` 的 32 个字段中没有资源初值（只有 `initial_counts` 是卡不是资源），也没有池日历与分箱参数。它们存在 `\psi` 里（数据集对象另行保存 `initial_resources` 与 `pool_end_times`，`core/result_store.py:97-106`）。`\square`

【反例 6.3】两个 compact 逐字段相同，但一次分析的 `initial_resources` 为 1000、另一次为 5000：热力图的资源行分箱不同（上限取 `2\times` 初值，`core/streaming.py:515-523`），不抽卡基线不同（`gui/analysis_panel.py:311-315`）。`\Phi` 无法区分，故这两项在 E1 下**不可恢复**，只能随 `\psi` 一起传。

**R4（随机子样本）【事实】** `time_series` 用 `np.random.choice` 抽 20 条序列且未设种子（`gui/analysis_panel.py:775`），故 `I_{\text{T1}}` 不是数据集与 `\psi` 的确定函数。

严格说，这违反定义 2.2 的前提，故 T1 被排除在定理 3.1 之外。可恢复的是「输出的分布」，不是「这一次的输出」。【推测】若把种子纳入 `\psi_{\mathrm{env}}`（或在数据集里记录抽样索引），T1 立即变成可恢复项，改动量一行。

**R5（逐抽列到计数的投影不可逆）【定理】** $\Phi_{\mathrm{agg}}$ 与引理 3.1 的六式都是把 $\Theta(T)$ 的行压成 $\Theta(P+C)$ 的计数。该映射不是单射，三类信息被丢掉：顺序（$A$ 的排列）、时点（$t$ 的值）、逐抽分布（$K,G$ 的逐行值）。

*证明*：取 $A=(X,A)$ 与 $A'=(A,X)$，二者 $\mu(A)=\mu(A')$，故六式的像相同，但 $A\ne A'$。同理 $t=(0,1)$ 与 $t'=(0,100)$ 在无时间切分的聚合量上不可区分；$K$ 的逐行置换不改变逐池求和。故非单射。$\square$

R5 是定理 3.1 必须分四组证明的根因，也是「最小集」不能收缩到 $\Phi_{\mathrm{agg}}$ 的原因：一旦只保留聚合量，T2-T4、S11、S13 就永久不可恢复。

### 6.2 实现层投影缺口

以下七条都是「信息在 `\Phi` 里，但在投影或传递中丢了」，与 R1-R5 性质不同：它们可以修，且修法明确。

| 编号 | 缺口 | 影响界面项 | 性质 | 证据 |
|------|------|------------|------|------|
| G1 | `\Phi_{\mathrm{agg}}` 缺 `initial_counts` | S1、S2、S3、S8、S10、C1、V3 | 信息缺失（可修） | `core/streaming.py:184-205` |
| G2 | `\Phi_{\mathrm{agg}}` 缺 `pool_types` | S3（抽数转化效率）、P1 | 口径漂移 | 与 O3 G1 同源 |
| G3 | WebUI 数据集写 `pool_types={}` | P1（资源池被当角色池） | 前后端不一致 | `webui/api.py:442` |
| G4 | 逐池伪 compact 语义偏差 | P4 单池模式 | 语义不一致 | `core/process_trace.py:299-309` |
| G5 | 两条提取器快照键集不同 | S13、S11 | 两路径不同像 | `core/streaming.py:650-659` 对 `:354-366` |
| G6 | 未到期 banner 的快照写入未来 `pool_end_time` | S13、S11 的可达变体 | 虚构信息 | `core/streaming.py:373-391`、`core/gdr.py:812` |
| G7 | 金标缺 `initial_counts`（29 或 31 键） | 旧数据集重放 | 版本边界 | `tests/fixtures/p79_golden/*.json` |

**G1【反例 6.4】** 同一份「初始已持有 1 张 A」的数据：以 compact 调用 `target_achievement` 得 `1.0`，先过 `extract_aggregate` 再调用得 `0.0`。原因是 `_holding` 读 `initial_counts` 而 17 键中没有它（`core/gdr.py:49-52`、`core/streaming.py:184-205`）。**这一条推翻一个常被默认的假设**：「compact 与 aggregate 只差性能」。二者差的是信息。

**G2【事实】** 同一份 aggregates，`pool_types` 缺失时 `draw_conversion_efficiency` 把资源池按「角色」计入分母（`core/gdr.py:226-237` 的 `pool_types.get(pid, '角色')` 默认值），实测「两池各 1 抽、总消耗 320」时：两池都标「角色」得 1.0，一池标「资源」得 0.5。缺的不是数据而是口径，但结果同样是一个确定的错值。

**G3【事实】** GUI 的 `main_window.py:412-415` 用 `derive_pool_type_from_distribution` 填 `pool_types`，WebUI 的 `_dataset_from_bundle` 写 `pool_types={}`（`webui/api.py:442`）。同一份 aggregates 在两端跑出不同的事件类型：GUI 能识别「资源池 → `resource_draw`」，WebUI 全按「角色」处理，从而把资源池算成 `pity_hit/miss`。这是跨界面不可复现的具体例子。

**G4【反例 6.5】** `compute_pool_gdr_single_pool` 用 `pool_card_counts[pid]` 造伪 compact：`card_counts` 换成该池卡数、`total_draws` 换成该池抽数、`final_resources` 换成该池 `pool_resources_gained`（语义上不是「剩余」）、且不含 `initial_counts` 与 `pool_types`（`core/process_trace.py:299-309`）。实测同一份数据「全局资源剩余 = 500」而「逐池资源剩余 = 0」。故 P4 的单池模式与 S3 不是同一个泛函，面板把两者并列展示会在数值上自相矛盾（O3 §5.5 已指出同 key 在两表示上不是同一泛函，此处是第三例）。

**G5【事实】** 见 §3.3。`DrawSequenceExtractor` 的快照不含 `pool_end_time`，`compute_gdr_from_cumulative` 取默认 0，可达过滤退化为「只算 `start\le 0` 的池」。单线程路径与并行路径因此对同一 compact 给出不同的可达 GDR。

**G6【反例 6.6】** 单遍算法对「未越过的池」补落快照，`pool_end_time` 取该池的计划结束时刻（未来）（`core/streaming.py:373-391`）。`compute_gdr_from_cumulative` 把它当 `final_time` 传给可达过滤（`core/gdr.py:812`），于是「模拟在第 30 天早停、某池第 100 天才开放」的数据集上，该池的目标卡会被算作可达，分母虚增、达成率被压低。这是**虚构信息**：不是少了一个值，而是多了一个不存在的时刻。按项目「可达性不作为免责理由」的口径，它落在「存在语义合理的配置即可触发」的范围内。

**G7【事实】** `tests/fixtures/p79_golden` 下的金标是 29 或 31 键（`fixed_count` 缺 `initial_counts`、`iterations`、`warnings`；`smart` 只缺 `initial_counts`）。`CompactResult.from_dict` 对缺键静默取默认（`core/result_types.py:69-73`），故旧数据集重放时 `initial_counts` 变成 `\{\}`，GDR 与重跑结果不一致。这是版本边界，不是缺陷，但必须在数据集层标注「生成时的字段版本」。

### 6.3 定理成立的前提（边界条件清单）

汇总本节，定理 3.1 与 4.1 在以下条件下成立，任一不成立则结论需重述：

1. `\psi`（含 `pool_end_times`、`initial_resources`、`t_0`、分箱参数、权重、目标卡）与 `\Phi'` 一并可得。只给 `\Phi'` 不给 `\psi` 时，S1 的模拟天数、T2 的资源行、V1 的可达分母都不成立。
2. 数据集的 `cumulative_snapshots` 由单遍算法 `W`（`WorkerLocalExtractor`）产出，而非 `DrawSequenceExtractor`（G5）。
3. 分析时 §6.2 的 G1-G3 已修，否则聚合组的核读到的 `initial_counts` 为空、`pool_types` 为默认。
4. `T1`（时间序列）不在族内，或已固定随机种子（R4）。
5. 早停数据集上的脆弱性/退路/方案搜索被显式标注为「无数据」，而不是静默返回空（R1）。
6. 允许构造型反例（不要求来自真实轨迹）。若要求反例必须可实现，定理 4.1 的第 7 行需替换为带 `[resources.lifecycle]` 的真实配置，其余 15 行不变。

---

## 7 与 O3 的关系

### 7.1 继承

1. **记号**：`\Phi_{\mathrm{full}}`、`\Phi_{\mathrm{agg}}`、`\Phi_{\mathrm{cum}}`、`\pi` 全部沿用，只在 §1.2 补了 `\Phi_{\mathrm{agg}}` 的 `(\pi_S,\delta)` 分解。
2. **信息层面与接口层面的二分**：本文把它扩成三层（信息 `P_{\mathrm{inf}}`、接口自足 `P_{\mathrm{iface}}`、界面可恢复 `P_{\mathrm{rec}}`）。
3. **O3 定理 1 是本文定理 3.1 的特例**：把 `J` 限制为 21 个 GDR，则 `\Phi_{\min}` 的聚合组路径与 O3 的证明同构，且本文的 `\rho` 比 O3 的「逐字段读取集合」更强（它显式构造了 `\Phi_{\mathrm{agg}}`，从而覆盖了 O3 未处理的侧信息之外的字段依赖）。
4. **「冗余」的两义**：O3 §6.2 区分「对 GDR 族冗余」与「对分析全体不冗余」，本文 §4.3 细化为「可重算冗余」与「无消费方冗余」。

### 7.2 修正

**修正 1（读集从 9 变 10）【事实】** O3 §2.1 断言 21 个 GDR 只读 9 个字段。2026-10-28 引入 `_holding`（`core/gdr.py:49-52`）后，`target_achievement` 等 6 个计算函数（对应 10 个注册 key，含 4 个可达变体）改为读 `initial_counts`，读取集变为

$$
\{\text{card\_counts},\ \text{initial\_counts},\ \text{total\_consumed},\ \text{final\_resources},\ \text{total\_draws},\ \text{pity\_triggers},\ \text{pool\_draw\_counts},\ \text{pool\_card\_counts},\ \text{pool\_types},\ \text{final\_time}\}
$$

（10 个，用 AST 复算，核验清单第 2 条）。**但修改是部分的**：`resource_efficiency`、`resource_per_card`、`target_card_draws`、`total_card_value`、`weapon_character_ratio`、`per_pool_draw_rate` 仍只读 `card_counts`，不含初始持有（`core/gdr.py:117-152, 184-199`）。于是「初始已持有的目标」在 `target_achievement` 里算满足、在 `resource_efficiency` 里算未满足。这是【事实】层面的口径不一致，O3 未覆盖（当时尚无 `initial_counts`），建议单列一条缺口。

**修正 2（`\Phi_{\mathrm{agg}}` 不再充分）【事实】** O3 命题 2 断言「`\Phi_{\mathrm{agg}}` 信息无损（固定 `\theta` 时）」。该结论在 2026-10-28 之后不成立：17 键缺 `initial_counts`，故 `target_achievement` 在聚合路径上系统性低估（反例 6.4）。O3 的结论需加一句前提「截至引入初始持有之前」。

**修正 3（判据从 `P_{\mathrm{iface}}` 改为 `P_{\mathrm{rec}}`）【命题】** O3 用「零额外实参」判「能不能单独算出」，这对 GDR 函数合适，对界面不合适：面板天然持有 `store`、`target_specs`、`\alpha`（它们从配置面板与设置里直接取），若按 `P_{\mathrm{iface}}` 判定，则 28 个界面项里几乎全部「不能」，结论没有信息量。正确的判据是「存在 `R_j`」（定义 2.2）。

*理由*：`P_{\mathrm{iface}}` 度量的是**函数签名**，`P_{\mathrm{rec}}` 度量的是**信息**。界面的问题是「这些字段够不够」，不是「函数要不要参数」。

### 7.3 分工

| 文档 | 对象 | 判据 | 结论形态 |
|------|------|------|----------|
| O3 | 21 个 GDR（标量泛函） | `P_{\mathrm{inf}}` 与 `P_{\mathrm{iface}}` | 逐条「能/不能」表 |
| 本文 | 28 个界面项（图表与表格，含 1 项非确定的 T1） | `P_{\mathrm{rec}}` | 充分集、最小集、复杂度、不可恢复清单 |
| 交集 | GDR 作为界面项的核 | 两者一致 | 本文的聚合组包含 O3 的全部 21 条 |

两者不冲突：O3 问「压缩够不够算这个数」，本文问「压缩够不够画出这块面板」。后者更严，因为面板还要逐样本散点、时间切分与期末快照。

---

## 8 结论与开放问题

### 8.1 结论

1. **【定理】界面信息完全性成立，但仅在 E1（逐样本数值相等）与给定 `\psi` 的意义下。** 恢复函数存在（定理 3.1），且必须存在：16 个字段构成硬下界（定理 4.2）。
2. **【定理】最小充分集是 16 个字段（`\psi\supseteq\{\text{store}\}` 时 15 个），且极小、最小两者都成立。** 逐字段的区分性反例 16 组全部实测（表 4.1），载体互不相交的下界论证给出 `|\Phi'|\ge 16` 且取等。
3. **【事实】当前实现尚未达到这条下界。** `\Phi_{\mathrm{agg}}` 缺 `initial_counts` 与 `pool_types`（G1、G2），WebUI 数据集写空 `pool_types`（G3），逐池伪 compact 语义偏移（G4），两条提取器快照不同像（G5），未到期 banner 的快照虚构未来时刻（G6），旧金标缺新字段（G7）。
4. **【命题】「最小集 + 重算」不是优化方向。** 空间上与 `\Phi_{\min}` 同阶（命题 5.1），时间上慢 6 到 30000 倍（§5.3 表）。真正有效的冗余是数据集层缓存（命题 5.2、5.3）。
5. **【事实】四类信息不可恢复**：未发生时刻的快照（R1 为定理、R2 为采样时点事实）、`\Phi` 外的配置量（R3，定理）、无种子随机子集（R4，事实）。它们不是缺陷，是边界；但必须被显式标注，否则会被误读成「面板没实现」。
6. **【命题】诚实的反例清单比充分性定理更重要。** 本文 §6 的 6 个反例中，G1、G3、G4、G6 都会让界面显示一个**确定的错值**，而不是报错或留空。按项目对「静默退化」的一贯立场，这四条应优先于任何性能优化。

### 8.2 开放问题

| 编号 | 问题 | 与本文的关系 |
|------|------|--------------|
| O25（建议） | 界面信息的最小充分集与不可恢复边界 | 本文即该问题的第一稿；编号见 §8.3 待裁决 1 |
| O26 | 期末快照的「时点精确化」：如何在不等粒度下重建 `\tau_b` 时刻的余额 | R2 的正式化；需要收入函数的段内积分与误差界 |
| O27 | 数据集层的投影选择：给定界面族，缓存哪些投影最省 | 命题 5.2、5.3 的推广；是「缓存放置」问题，可用背包或子模优化表述 |
| O28 | 逐池 GDR 的语义统一：伪 compact 应取哪个泛函 | G4 的正式化；与 O5（比值估量）交叉 |
| O29 | 版本演进下的可恢复性：字段增删时旧数据集的等价类 | G7 的正式化；需要「字段版本 + 补值规则」的形式化 |

【推测】O26 与 O27 有实际价值但不宜现在做：O26 要求先确定收入函数的粒度语义（日结还是连续），O27 要求先固定界面族（面板还会增删）。

### 8.3 待裁决

1. **编号**：05 §5.4 已把 O4 分配给「GDR 空间的最小公理集」，且 05 §5.7 规定新问题从 O25 起。本文应否改名为 `O25-界面信息的CompactResult恢复-充分性与最小性.md`？（建议：改名，并在 05 的表里新增 O25 一行。本文不改 05，因为任务禁止改既有文件。）
2. **`\Phi_{\mathrm{agg}}` 是否补键**：G1（`initial_counts`）与 G2（`pool_types`）是「补进 17 键」还是「改为每次 GDR 调用显式传参」？前者一次修好、体积 `O(C+P)`；后者要求所有分析路径都持有 compact 或 `store`。建议前者，且 `\Phi_{\mathrm{agg}}` 的键数从 17 变 19。
3. **早停数据集的脆弱性/退路/方案搜索**：R1 导致面板静默为空。三种处置：显式置灰并说明原因（推荐，与 O3 §7.4 对累积 GDR 的建议同构）、改用「最终时刻」快照并改标签、在数据集层拒绝分析。需要裁决，因为它影响用户对「空结果」的解读。

---

## 9 核验清单

以下步骤均可在当前工作区复现，不需改代码。前 6 条对应本文的核心结论，第 7、8 条对应缺口。

1. **字段清单**：`python -c "import dataclasses; from gacha_simulator.core.result_types import CompactResult; print(len(dataclasses.fields(CompactResult)))"` 应输出 `32`。
2. **GDR 读集**：用 `ast` 遍历 `gdr.py` 收集 `.get('字面量')` 的键，与 `CompactResult` 的字段名取交集，应得 §7.2 的 10 个字段。
3. **聚合恒等式**：取 5 个金标，按引理 3.1 的六式复算，应全部为真（本文实测 5/5 全真）。
4. **`\Phi_{\mathrm{agg}}` 键集**：`len(extract_aggregate(CompactResult().to_dict()))` 应为 `17`，且 `'initial_counts' not in` 与 `'pool_types' not in` 均为真。
5. **16 组区分性反例**：按表 4.1 逐行构造两个 compact（只差该字段），调用对应界面核，应得到表中的两个不同输出。本文已逐行实测。
6. **基准**：对 `tests/fixtures/p79_golden/smart.json` 的 compact 跑 `timeit`，`extract_aggregate` 约 0.2 ms、`_update_cumulative` 约 1 ms、`_update_heatmap` 约 3 ms、直读约 0.1 µs（量级一致即可，绝对值随机型浮动）。
7. **G1 复现**：对同一份「初始持有 1 张 A、零抽」的数据，`compute_gdr_from_compact(compact, {'A':1}, 'target_achievement')` 与 `compute_gdr_from_compact(extract_aggregate(compact), ...)` 应分别为 `1.0` 与 `0.0`。
8. **G6 复现**：构造一个 `pool_end_times` 含未来时刻、`final_time` 远小于它的 compact，走 `WorkerLocalExtractor` 与 `compute_gdr_from_cumulative` 的可达变体（需传入 `store`），观察分母是否含该池的目标卡。代码位置：`core/streaming.py:373-391`、`core/gdr.py:812`、`core/gdr.py:245-297`。

---

## 参考文献

本文不引外部文献，理由是结论形态：全部定理都是对**有限代码路径与有限字段集**的穷举核对与构造性反例，不依赖外部理论。这一点与 O3 的立场一致（O3 §10 末段）。若后续要把「投影对泛函族充分」上升为一般命题（例如「逐抽列对某类路径泛函族是充分统计量」），则需补充统计充分性的文献依据，届时按【待核】标注。

**A. 项目内来源（逐条可核对）**

1. `gacha_simulator/core/result_types.py:8, 13-53, 66-73`（字段、版本号、序列化与静默补默认）。
2. `gacha_simulator/core/collector.py:71-103, 105-137`（逐个字段的写入点、赠卡合并、期末快照）。
3. `gacha_simulator/service/gacha_service.py:61-70, 246-252, 363-369, 537-538, 558-562, 594-604, 614-620, 636-642, 651-657, 659-731`（池类型推导、到期记账、初始持有、抽数与保底计数、时间推进、期末快照、结果组装）。
4. `gacha_simulator/core/streaming.py:7-85, 157-205, 241-400, 402-429, 500-702`（合并数组、17 键聚合、单遍提取器、draw-only 判定、旧提取器）。
5. `gacha_simulator/core/gdr.py:49-52, 55-238, 245-329, 346-495, 606-640, 643-720, 775-823`（持有口径、21 条计算、可达过滤、注册表、两个入口、累积路径）。
6. `gacha_simulator/core/process_trace.py:24-64, 98-203, 206-266, 281-319`（事件推断两路、逐池伪 compact）。
7. `gacha_simulator/core/process_analysis.py:17-31, 250-490`（Wilson 区间、四种交叉统计）。
8. `gacha_simulator/core/per_pool_analysis.py:15-33, 48-102`（每池统计、转移矩阵）。
9. `gacha_simulator/core/vulnerability.py:501-556, 563-600, 615-645, 758`（脆弱性主入口、期末快照消费、保底水位）。
10. `gacha_simulator/core/worst_impact.py:28-55, 172, 322-365`（条件资源分布、重跑配置、连续成功池数）。
11. `gacha_simulator/core/comparison_analyzer.py:93-141`（多数据集 GDR 取值，未传 `store`）。
12. `gacha_simulator/core/result_store.py:81-136`（数据集字段）。
13. `gacha_simulator/gui/analysis_panel.py:201-1447, 2311-2416`（全部图表的逐样本核与聚合）、`:775`（无种子抽样）。
14. `gacha_simulator/gui/gacha_panel.py:406-458`（摘要快速统计）、`:384`（warnings 呈现）。
15. `gacha_simulator/gui/process_analysis_panel.py:291-311, 479-482`（过程面板入口与聚合路径）。
16. `gacha_simulator/gui/main_window.py:412-427, 497-519`（GUI 数据集的 `pool_types` 与字段写入）。
17. `gacha_simulator/webui/analysis_service.py:90-116, 794-829`、`webui/process_service.py:80-101`、`webui/api.py:353-444`（WebUI 的服务层与数据集构造）。
18. `tests/fixtures/p79_golden/*.json`、`tests/fixtures/p82_baseline/*.json`（金标；用于恒等式与早停反例）。
19. `docs/理论体系/研究/O3-压缩充分性.md`（记号与判据的先例；§2.1、命题 2、§5.4、§6.2 被本文修正或细化）。
20. `docs/理论体系/02-表示层.md` §2.5.1、§2.5.5（充分性与浮点位级）、`05-验证与议程.md` §5.3、§5.4、§5.7（选择误差、问题编号、维护约定）。

**B. 外部文献**

无。本文不主张任何外部理论归属；文中出现的「Wilson 区间」「PAVA」「DD 检验」只是对项目内既有实现（`process_analysis.wilson_ci`、`vulnerability._pava`、`comparison_analyzer.dd_bootstrap_test_v2`）的称呼，不构成对原文献的引用。若需对外发表，这部分应按学术规范补齐原始出处并逐条核验【待核】。


