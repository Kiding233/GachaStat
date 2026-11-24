# GGanalysis v0.6 源码分析与理论映射（2026-11-05 重访）

> 状态：工作稿，2026-11-05
> 范围：依据仓库源码重建 GGanalysis v0.6.0 的数学结构，与 v0.5.0 逐项对比，并更新其与本项目理论体系的映射。不改 GGanalysis 代码，源码只放在系统临时目录。
> 依据：新版 commit `e9fc56de42feffe4b228da7cdfeeac7d49a5fb90`（2026-11-05 10:11:17 +0800，Merge PR #85），`setup.py:9` 声明 `VERSION = '0.6.0'`；旧版 commit `2c88eab33ddeea3352da13ba4d84da6f88d92306`（2026-01-30），`VERSION = '0.5.0'`。引用格式为 `仓库相对路径:行号`，新版仓库根为 `%TEMP%\GGanalysis-new`，旧版为 `%TEMP%\GGanalysis-old`。
> 标记：【事实】可在源码或本项目文档中核对；【推导】本文推导；【待验证】尚无证据或需进一步核对。
> 与 2026-10-28 旧稿 [GGanalysis-源码分析与理论映射](GGanalysis-源码分析与理论映射.md) 的关系：旧稿以 v0.5.0 为基座，本稿替代之；旧稿第 5.3 节缺陷清单与本稿第 4 章逐条对照。

---

## 0. 结论摘要

1. **【事实】v0.6 不是层代码的版本升级，而是新增了一整套状态空间计算层。** 旧版核心是 `FiniteDist` 加五个层类（其中 `DynamicProgrammingLayer` 作者自述未测试、不可用；v0.5 的层代码在 v0.6 中结构未变，`gacha_layers.py:18-438`），新版在此之上新增 `StateDist`/`StateKernel`（`state_distribution.py`，591 行）、命中过程 `HitProcess`（`markov/hit_process.py`，534 行）、优先级保底 `PriorityPityChain`（`markov/priority_pity.py`，167 行），并重写 `markov/analysis.py`（135→697 行）。差异规模为 100 个文件、+8407/−1165 行（`git diff --stat 2c88eab..HEAD`）。

2. **【推导】新版的理论定位从“等待时间层代数”升级为“有限状态再生过程计算框架”。** 它可以表达“获得目标后仍保留状态”的非 IID 周期，而这正是 v0.5 的 `CommonGachaModel` 的 `c * f**(n-1)` 公式无法表达的。旧稿命题 L1 的 A3（规范复位）不再是硬性前提：`StateKernel` 的周期核按边界状态索引，`HitProcess` 的命中后状态由嵌入矩阵 E 给出。

3. **【事实】旧稿指出的六项缺陷中，三项已修复、三项仍存在。** 已修复：未知属性返回 `None` 改为 `AttributeError`（实测）；`FiniteDist ** FiniteDist` 丢弃 $P(K=0)$ 已修复（实测 `p_sum=1.000000`）；原神模型截断的名字改写缺陷随重构消失。仍存在：`cut_dist` 边界未校验（现在抛 `IndexError`，旧版在部分边界返回含 `nan` 的数组）、`CouponCollectorLayer` 首层 `target_types=1` 仍抛 `TypeError`、`EpitomizedPathModel._get_multi_dist` 返回长度多 1（均实测）。旧稿未记录的改善见 4.2 与 4.2.1。

4. **【事实】旧版还有八处旧稿未记录的实现缺陷（其中四处为静默计算错误），新版均已修复或改写。** `PriorityPitySystem.get_transfer_matrix` 用赋值覆盖同后继分支、列和校验被注释（`extra_state=0` 时列和 0.5）；`get_stationary_p` 的“首个零计数”启发式在 `dim=1` 类别时失效；`get_type_distribution` 不是间隔分布且零命中返回 nan；`multi_item_rarity` 在软保底表上可证伪地错误（`[0,0.4,0.6]` 最大差 0.7606、`[0,0.5]` 差 0.9971）。这些修正改变了旧稿对 v0.5“精确算法清单”的判定（4.2.1 节）。

5. **【事实】新版新增了四类风险。** 稳态三法不分解闭合类（可约链上给出误导性结果）；`stateful_item_num_dist` 输入截断时缺失质量静默进入 $N=0$；FFT 后端不裁剪负概率；`StateDist` 无 `validate()` 且负索引静默回绕（4.3 节）。

6. **【事实】游戏模型层同步更新，但来源不确定性被作者显式标注。** 原神捕获明光改为“双计数器猜想”，B 计数器触发概率为拟合值（`games/genshin_impact/gacha_model.py:7, 76-79`）；常驻五星类别平稳机制新增 `StandardGenshin5starModel`，权重参数来自 B 站文章而非官方（`games/genshin_impact/standard_pity.py:1-5`）；新增《异环》（Neverness to Everness）模型，用 `HitProcess` 处理跨次状态依赖。旧稿“捕获明光没有完全解析”与“平稳机制未纳入”两条结论需按此修订。

7. **【推导】与本项目的关系需要重新表述，但“受限 oracle”的定位不变。** 新版可表达的配置集合明显扩大：跨次状态依赖、多稀有度挤占、长期命中率、奖励矩、固定预算内事件计数。它仍缺策略、资源与价格、池窗口与日历、非平稳、抽样统计推断与 UQ、压缩表示（但含基于公示量的确定性反演工具，见 5.3）。因此它仍只能作精确参照（oracle）与理论对照，不能作“已支持”判定依据，也不能替代本项目的机制模拟。

8. **【推导】对三个开放问题的作用增强。** 对 O3，`StateDist` 提供了比 v0.5 的 `FiniteDist` 更充分的表示（抽数 × 状态联合），是“最充分但不紧凑”的更强例子；对 O21，`StateKernel` 的算子时序与 P64 的共享对象语义形成了更清楚的二分，`PriorityPityChain` 给出“多稀有度挤占”的状态化实例；对周期 CLT，`HitProcessAnalysis` 的 `post_hit_stationary` 与 `steady_full_state` 正好是再生点采样与随机时刻采样的分离，可作 $L=1$ 的数值基准。

---

## 1. 获取与范围

### 1.1 版本与提交【事实】

| 项 | v0.5.0（旧） | v0.6.0（新） |
|---|---|---|
| commit | `2c88eab33ddeea3352da13ba4d84da6f88d92306` | `e9fc56de42feffe4b228da7cdfeeac7d49a5fb90` |
| 提交时间 | 2026-01-30 13:19:44 +0800 | 2026-11-05 10:11:17 +0800 |
| 提交信息 | Merge pull request #84 from OneBST/develop | Merge pull request #85 from OneBST/develop |
| Git 跟踪文件数 | 118 | 147 |
| `setup.py:9` 版本 | `0.5.0` | `0.6.0` |

获取方式：`git clone --filter=blob:none https://github.com/OneBST/GGanalysis.git`（直连，全局代理 `127.0.0.1:7897` 下 SSL 握手失败）。仓库无 tag（`git tag` 为空），版本号只能取 `setup.py`。

关键提交序列【事实】：

| commit | 日期 | 提交信息 |
|---|---|---|
| `90eec46` | 2026-02-04 | add .zeros() for StateSpace |
| `b8f0e05` | 2026-09-29 | a lot of changes |
| `1d3ce8f` | 2026-09-30 | change markov analysis |
| `73a1f25` | 2026-10-03 | a lot of changes and add new GI cr model |
| `1692b4f` | 2026-10-18 | llm driven code change |
| `a6aa206` | 2026-10-18 | llm note update |
| `bd485f2` | 2026-10-25 | nte update |
| `8cfd152` | 2026-11-05 | nte box update |
| `e9fc56d` | 2026-11-05 | Merge pull request #85 from OneBST/develop |

结论【推导】：v0.6 的实质变化发生在 2026-09-29 之后，旧稿写作日（2026-10-28）虽晚于这些提交，但旧稿的分析基座是 1 月 30 日的浅克隆，因此未覆盖这批变化。

### 1.2 差异规模【事实】

`git diff --stat 2c88eab..HEAD`：100 个文件变更，8407 行插入，1165 行删除。

新增核心文件：

| 文件 | 行数 | 作用 |
|---|---|---|
| `GGanalysis/state_distribution.py` | 591 | `StateDist`、`StateKernel`、`stateful_item_num_dist` |
| `GGanalysis/markov/hit_process.py` | 534 | `HitTransitionBuilder`、`HitProcess`、`HitProcessAnalysis` |
| `GGanalysis/markov/priority_pity.py` | 167 | `PriorityPityChain`、`stationary_item_count_distribution` |

大改文件：

| 文件 | v0.5 行数 | v0.6 行数 | 变化 |
|---|---|---|---|
| `GGanalysis/markov/analysis.py` | 135 | 697 | 首次命中、稳态三法、`ChainAnalysis`、奖励矩、事件计数 |
| `GGanalysis/markov/builder.py` | 127 | 272 | `ProbabilityMatrixBuilder`（矩形）与 `TransitionBuilder` 分离 |
| `GGanalysis/markov/state_space.py` | 389 | 518 | 选择器系统、`zeros()`、块访问器 |
| `GGanalysis/markov/transition.py` | 209 | 164 | `MarkovTransition` 重写、校验与事件矩阵工具 |
| `GGanalysis/markov/coupon_collection.py` | 147 | 210 | `GeneralCouponCollection` 不等概率集齐 |
| `GGanalysis/distribution_1d.py` | 534 | 926 | `FiniteDist` 重构、`tail_mass`、`validate`、FFT 收敛检查 |
| `GGanalysis/gacha_layers.py` | 392 | 438 | FFT 实现更新、`MarkovLayer` 改用 `first_hitting_time` |
| `GGanalysis/basic_models.py` | 263 | 292 | 文档化 IID 假设、集齐模型增量 CDF |

删除与重命名【事实】：

- 删除 `GGanalysis/markov/markov_method_old.py`（233 行，旧版 `PriorityPitySystem` 与未证明的 `multi_item_rarity`）。
- `ScoredItem/` → `scored_item/`、`ReverseEngineering/` → `reverse_engineering/`、`SimulationTools/` → `simulation/`（小写化，旧目录名不再提供，`docs/source/development.rst:72-75`）。
- 新增 `AGENTS.md`（仓库级开发约定）、`docs/source/development.rst`（开发指南）、`docs/source/reference_manual/` 七个参考手册页面。

### 1.3 覆盖性说明【事实】

- 仓库仍无测试目录（顶层文件清单无 `test/`）。但 `AGENTS.md` 与 `development.rst:147-152` 明确约定测试与验证脚本放在被 Git 忽略的 `test/`，因此“仓库无测试”仍成立，只是有了约定。
- 新增 `AGENTS.md` 与文档中出现“代码 agent”“llm driven code change”等表述，说明 v0.6 的部分改动由 LLM 参与生成。这是版本来源的【事实】，不构成对代码正确性的判定。

---

## 2. 新版差异总览

### 2.1 公开接口与包结构【事实】

`GGanalysis/__init__.py` 改为按需导出（`docs/source/development.rst:57-70`）：`FiniteDist`、`StateDist`、`StateKernel`、`HitProcess`、`StateRewards` 等可从根包导入。各模块用 `__all__` 声明公开名。`distribution_1d.py` 用模块级 `__getattr__` 懒加载 SciPy（`distribution_1d.py:23-33`），只导入分布类时不加载 SciPy。

### 2.2 新增能力清单【事实】

| 能力 | 入口 | 解决的问题 |
|---|---|---|
| 抽数 × 状态联合分布 | `StateDist` | 一次目标的结束状态影响下一阶段 |
| 状态转移核（含花费轴） | `StateKernel` | 跨阶段组合、非 IID 周期 |
| 固定预算内命中数量（状态相关） | `stateful_item_num_dist` | 非 IID 周期的收集数量 |
| 命中/未命中分解与周期核 | `HitProcess`、`HitProcessAnalysis` | 跨次状态依赖的精确计算 |
| 多稀有度挤占与保底重置 | `PriorityPityChain` | 六星挤占五星等耦合 |
| 首次命中时间 | `first_hitting_time` | 吸收时间分布 |
| 稳态三法 | `stationary_power`、`stationary_eigs`、`stationary_solve` | 长期占用 |
| 链结构分析 | `ChainAnalysis`（`closed_classes`、`reachable_from`、`absorption`、`long_run_state`） | 可约链、吸收概率、长期占用 |
| 奖励矩 | `StateRewards`、`TransitionRewards` | 出率、资源等加性/转移型奖励 |
| 固定步数事件计数 | `event_count_state_dist` | 一步可多件、保留完整状态 |
| 不等概率集齐 | `GeneralCouponCollection` | 集齐问题的非等概率版本 |

### 2.3 旧对象的变化【事实】

- `FiniteDist`：参数化构造（`exp`/`var`/`cdf`/`tail_mass`/`metadata`）、类方法 `delta`/`from_cdf`/`from_pity_p`/`mixture`、`validate()`、`set_dist()`、`_touch()` 缓存管理；`exp`/`var`/`cdf`/`tail_mass`/`metadata`/`entropy_rate` 改为 property（`distribution_1d.py:591-681`）。
- `FiniteDist.__pow__` 的分布指数分支改为 `np.flatnonzero` 加 `_compute_pow(0)`，保留 $P(K=0)$ 质量（`distribution_1d.py:894-909`）。
- 层内 FFT 从 `fft/ifft` 改为 `rfft/irfft`，并用 `_fft_probability_converged` 同时检查期望、质量与相邻长度公共前缀（`distribution_1d.py:92-107`、`gacha_layers.py:99-117`）。
- `MarkovLayer` 改用 `first_hitting_time` 并写入 `tail_mass`（`gacha_layers.py:196-204`）。
- `CommonGachaModel` 的 docstring 明确“首次条件分布乘以后续 IID 周期”，并写明 `item_num=0` 返回零花费分布（`basic_models.py:21-47`）。
- 游戏模型：原神捕获明光重写为 `HitProcess` 状态链（`games/genshin_impact/gacha_model.py:225-320`）；新增常驻平稳机制 `StandardGenshin5starModel`（`games/genshin_impact/standard_pity.py`）；新增《异环》模型目录（`games/neverness_to_everness/`，含盲盒与外观模型）；《明日方舟》只改导入与 `PriorityPityChain`；新增《蓝色星原：旅谣》目录（`games/azur_promilia/`，含基于公示概率反推保底表的 `pity_inference.py`）。

---

## 3. 新版理论重解

### 3.1 第一层：`FiniteDist` 与等待时间层代数（v0.5 遗产）

层代码结构未变（`PityLayer`、`BernoulliLayer`、`MarkovLayer`、`DynamicProgrammingLayer`、`CouponCollectorLayer`，`gacha_layers.py:18-438`）。旧稿命题 L1（层分解精确的三条件：有限吸收、条件独立、规范复位）与 L2（层组合是随机和卷积 $\circledast$ 构成的非交换幺半群、$\Phi_O(f)=\sum_k O(k)f^{*k}$）仍然成立【推导】。

v0.6 对第一层的改动是精度与可检查性，不是语义：

1. FFT 收敛判据从“期望相对误差”扩展为“期望、总质量、相邻长度公共前缀”三者同时收敛（`distribution_1d.py:92-107`）。
2. `_irfft_probability` 检查 DC/Nyquist 边界虚部、有限值、负概率，明显负值直接报错而不是取绝对值（`distribution_1d.py:40-89`）。旧版用 `abs(ifft(...))` 会静默把负概率翻正。
3. `FiniteDist.tail_mass` 与 `validate()` 让“已知未存入数组的质量”成为一等字段（`distribution_1d.py:646-740`）。层内只有部分截断分支写入 `tail_mass`：首层直接截断分支（`gacha_layers.py:110-115`、`346-351`）与 `MarkovLayer`（`196-204`）会写，但两条 FFT 截断分支（`148-156`、`425-433`）仍直接返回，不写 `tail_mass`。实测 `PityBernoulliModel(PITY_5STAR,1/3)(1)` 的 `tail_mass` 为 `None`。旧稿 5.3 节“尾部质量不传播”的缺口只部分闭合。
4. `MarkovLayer` 改用 `first_hitting_time`，停止判据仍由 `p_error`（作为 `tail_tol`）控制，改动是把剩余质量写入 `tail_mass` 并新增 `max_steps` 上限（`gacha_layers.py:196-204`）。

【推导】第一层的理论地位不变：它仍是“一维等待时间测度上的算子代数”，只是在数值实现上可检查性提高。旧稿的数值对照结论（二十余组，误差 $10^{-17}$ 到 $10^{-11}$）在语义不变的前提下仍然有效，但 FFT 实现变化意味着具体误差分布需重测。

### 3.2 第二层：`StateDist` 与 `StateKernel`（代价增广核代数）

#### 3.2.1 定义【事实】

`StateDist` 是 $\mathbb N_0\times\mathcal S$ 上的有限支撑次概率测度，`coeff[t, s]` 表示“给定初始条件，花费恰为 $t$ 且结束状态为 $s$ 的联合概率”（`state_distribution.py:64-217`、`docs/source/reference_manual/state_distribution.rst:11-31`）。

`StateKernel` 是 $\mathbb N_0\times\mathcal S_{\text{end}}\times\mathcal S_{\text{start}}$ 上的系数容器，`coeff[t, end, start]` 表示“从 start 出发，花费 $t$ 后结束于 end 的联合条件概率”，采用列向量约定（`state_distribution.py:218-332`、`development.rst:104-108`）。

#### 3.2.2 compose 的精确含义【推导】

`B.compose(A)`（`B @ A`）的系数为

$$
C_t[p,k]=\sum_{\tau,j}B_\tau[p,j]\,A_{t-\tau}[j,k].
$$

这就是“沿花费轴卷积、对中间状态求和”，即矩阵值形式幂级数的乘法。`identity` 为 $\delta_0 I$，`__pow__` 用二进制快速幂（`state_distribution.py:481-496`）。因此 $(\{\text{StateKernel}\},\circ,\mathrm{id})$ 构成半群，它是第一层**卷积** $(\mathcal M,*,\delta_0)$ 的矩阵值推广，而不是随机和算子 $\Phi_O$（单子 $(\mathcal M,\circledast,\delta_1)$）的同构：两者单位元不同（$\delta_0 I$ 与 $\delta_1$），运算也不同（核复合对应独立花费相加）。状态数为 1 时它退化为可交换的标量卷积；状态数不少于 2 时，矩阵乘法不交换才产生非交换性。

`apply` 与 `apply_power` 是核作用：`K.apply(joint)` 计算 `joint` 与核的卷积，`apply_power(n, joint)` 等价于 `(K**n) @ joint` 但避免构造完整核（`state_distribution.py:405-471`）。

#### 3.2.3 精确性与裁剪语义【事实加推导】

- `_compose_direct` 与 `_apply_direct` 是**无截断的精确算法**（浮点误差量级），`_compose_fft` 与 `_apply_fft` 用线性卷积长度 `next_fast_len(cost_a + cost_b - 1)`，不会循环混叠（`state_distribution.py:368-403`、`430-448`）。
- `apply(max_cost=pull)` 只保留花费 0 到 `pull` 的系数，**不归一化**。理由在文档中写明：花费非负，因此预算外系数不会重新贡献到预算内（`state_distribution.py:405-428`、`state_distribution.rst:63-69`）。direct 只计算预算内；fft 用足够长度再裁剪。
- `StateDist`/`StateKernel` **没有独立尾质量字段**，截断信息需调用者记录（`state_distribution.rst:97-107`）。文档明确“不要自动归一化每列来通过验证”，因为那会把原过程改为条件过程。

#### 3.2.4 `stateful_item_num_dist`【事实】

输入首件 `StateDist` 与周期 `StateKernel`，输出固定预算 `pull` 内的命中数量分布（`state_distribution.py:535-588`）。算法是：逐件应用周期核并裁剪预算，累计 $P(\text{数量}\ge k)$，再相邻差分。要求首件与周期花费均为正整数，周期核为方核（输入输出同一边界空间）。

【推导】它与旧版 `independent_item_num_dist` 的关系：后者是前者的“单状态、周期核与边界状态无关”特例。区别在语义上：旧版要求周期 IID，新版允许周期依赖边界状态。这正是旧稿 3.4 节“复位到非零计数的机制不能直接表达”的解决方案。

#### 3.2.5 与第一层的关系【推导】

`FiniteDist` 是 `StateDist` 在单状态、对状态求和后的投影；`CommonGachaModel` 的 $c*f^{*(n-1)}$ 是 `StateKernel` 在“周期核为单状态标量核且每轮复位”时的特例。因此第二层严格包含第一层，第一层保留为性能优化与接口兼容（`docs/source/start_using/stateful_models.rst` 与 `development.rst:84-93` 明确选型：IID 周期优先用 `basic_models`，状态相关才用 `StateDist`）。

### 3.3 第三层：`HitProcess` 的再生过程结构

#### 3.3.1 矩阵结构【事实】

`HitProcess(full_space, boundary_space, miss, hit, embed)`（`markov/hit_process.py:102-364`）：

- 完整状态空间 $\mathcal F$：每次抽取前需要的全部信息；
- 边界状态空间 $\mathcal B$：刚获得目标后、影响下一轮的全部信息；
- 未命中矩阵 $M$（$\mathcal F\times\mathcal F$）、命中矩阵 $H$（$\mathcal B\times\mathcal F$）、嵌入矩阵 $E$（$\mathcal F\times\mathcal B$）。

每抽普通转移 $P=M+EH$；周期核第 $t\ge1$ 层为

$$
K_t=H M^{t-1} E .
$$

文档给出同一公式（`docs/source/reference_manual/hit_process.rst:23-27`）。构造器检查形状、有限性、非负性；`validate()` 检查每个完整起点的未命中与命中概率之和为 1，以及 $E$ 每列和为 1。

#### 3.3.2 首次命中与周期核【事实】

`first_hit(initial, max_steps, return_remaining=True)` 返回首次命中的 `StateDist` 与末端未命中质量；`cycle_kernel(max_steps, return_remaining=True)` 返回周期核与各输入边界状态的剩余质量（`hit_process.py:290-364`）。两者都是**逐层递推**（`coeff[cost] = H @ alive; alive = M @ alive`），不是矩阵幂，因此计算量是 $O(\text{max\_steps})$ 次稀疏矩阵向量乘；`layered=True` 时按“连续未命中次数 × 边界状态”排列，未命中只能前进一层，可以显著减少状态数（`hit_process.rst:73-92`）。

【推导】逐层递推与矩阵幂在数学上等价，区别在数值：递推每步只做非负加法与乘法，没有矩阵幂的相消误差；但递推的代价随 `max_steps` 线性增长，且 `max_steps` 必须覆盖所有起点的完整周期（有限保底时天然有限，无限尾部需人工检查）。

#### 3.3.3 稳态统计【事实加推导】

`HitProcessAnalysis`（`hit_process.py:365-534`）提供：

- `post_hit_stationary`：**命中时刻**观察到的边界状态分布；
- `steady_full_state`：**随机时刻**观察到的完整状态分布；
- `steady_dist`：稳态命中周期的花费分布；
- `long_run_hit_rate`：长期命中率，等于 $1/\mathbb E[\text{周期花费}]$。

【推导】这两个状态分布不可互换，原因是采样偏差：命中时刻的采样按周期长度加权，随机时刻的采样按时间加权。用本项目周期保底链研究稿的语言，前者对应再生点处的嵌入链分布，后者对应时间平稳分布。文档明确写出了这一点（`hit_process.rst:152-165`），这是 v0.6 在理论表述上比 v0.5 更清楚的地方。

**数值验证（实测）**：构造最小模型（首抽以 0.5 命中，未命中则第二抽必中，命中后复位到状态 0，脚本 `%TEMP%\gg_analysis_2026\hit_probe.py`）：

| 量 | 实测值 | 理论值 |
|---|---|---|
| `first_hit` 花费分布 | `[0, 0.5, 0.5]` | `[0, 0.5, 0.5]` |
| 周期核 `K[·,0,0]` | `[0, 0.5, 0.5]` | `[0, 0.5, 0.5]` |
| `long_run_hit_rate` | 0.6666666666666666 | $2/3$ |
| `post_hit_stationary`（单边界状态） | `[1.0]` | `[1.0]` |
| `steady_full_state` | `[0.66666667, 0.33333333]` | $[2/3, 1/3]$ |
| `nth_state_dist(2)` 花费分布 | `[0, 0, 0.25, 0.5, 0.25]` | 两重卷积 |
| `K @ K` 的 `[·,0,0]` | `[0, 0, 0.25, 0.5, 0.25]` | 同上 |

`steady_full_state` 的 $[2/3,1/3]$ 与 length-biased 推理一致：每个周期必经过状态 0 一次，只有周期长 2 时才经过状态 1 一次，时间占比分别为 $1/1.5$ 与 $0.5/1.5$。`K @ K` 与两重卷积一致，验证了半群运算。

#### 3.3.4 事件计数与周期数量的分工【事实】

- `item_num_dist(pull, initial, ...)`：固定预算内的命中数量，复用首件与周期核，要求周期核在预算内系数完整；
- `event_count_state_dist(initial, steps)`：固定步数内的事件数量与最终完整状态，用单步事件矩阵（miss 与 embed@hit），保留完整状态，支持一步多件（`hit_process.rst:173-177`）。

【推导】前者回答“获得了几件”，后者回答“第 n 步时处于什么状态且获得了几件”。后者不经过周期核，因此不受单周期 `max_steps` 限制，但没有“命中后状态”的语义。

### 3.4 第四层：markov 工具链

#### 3.4.1 状态编码与转移构造【事实】

`StateSpace` 支持多维整数状态编码（`from_shape`、`state_to_id`、`ids_to_states`、`normalize_state`），并提供选择器语法（`hit`、`clear`、`hit_and_clear`、`mask`、`select_ids`、`compile_hit_and_clear`）与块选择器访问器（`state_space.py:29-518`）。`zeros()` 在 2 月提交中加入。

`MarkovTransition` 封装列随机矩阵，`step`/`__matmul__` 做单步推进，`validate()` 检查列和与有限性（`transition.py:8-164`）。构造有两个入口：`TransitionBuilder`（方阵、列随机）与 `ProbabilityMatrixBuilder`（矩形，允许非列归一化，例如只记录命中分支）（`builder.py:8-272`）。`prepare_event_matrices` 把事件矩阵序列逐层转稀疏并检查联合归一化（`transition.py:146-164`）。

#### 3.4.2 首次命中与稳态【事实】

`first_hitting_time(tm, init_dist, hit_selector, steps, include_t0=False, return_pos=False, tail_tol=None)` 返回首次命中分布与实际计算末端剩余质量（`analysis.py:143-246`）。实现是逐次 `p = P @ p` 并清除吸收态质量，是精确递推；`tail_tol` 只用于提前停止，不保证尾部矩误差。`include_t0` 控制是否计入零步命中：为 False 时初始落在吸收态的部分仍先走一步，适合“刚从命中边界开始计算下一次命中”。

稳态有三个入口（`analysis.py:248-373`）：

- `stationary_power`：幂迭代，带 `lazy` 修正与 `max_iter`，返回 `StationaryInfo`（含是否收敛）；
- `stationary_eigs`：特征值分解，稠密用 `eig`，稀疏用 `eigs(which="LR")`，代码注释明确提醒周期链上 `LM` 可能选到其他单位根；
- `stationary_solve`：解 $(I-P)\pi=0$ 加归一化约束，`method` 取 `auto`/`direct`/`iterative`，`direct_size_limit` 控制 LU 规模。

#### 3.4.3 链结构分析【事实】

`ChainAnalysis`（`analysis.py:449-637`）提供：

- `closed_classes()`：闭合类分解；
- `reachable_from(states)`：可达集；
- `absorption(initial, targets)`：目标组互斥时的吸收概率与期望时间，允许“永不命中”概率；
- `long_run_state(initial)`：初态相关的长期占用（可约链下按闭类权重）；
- `expected_reward_until(initial, targets, rewards)`：吸收前累计奖励；要求从初态几乎必然终止，否则需把失败也列为终止目标；
- `long_run_rewards(rewards, initial)`：长期平均奖励。

`StateRewards` 保存状态条件的一步期望（`expectation(distribution, name)`）；`TransitionRewards` 保存与下一状态联合的一、二阶矩（`from_events`、`cumulative_moments(initial, steps)`）（`analysis.py:54-105`、`638-697`）。文档明确二者“不是同一种输入”，随机奖励的二阶矩一般不是均值平方。

#### 3.4.4 事件计数【事实】

`event_count_state_dist(event_matrices, initial, steps)` 用单步事件矩阵序列（$K_r$ 表示一步获得 $r$ 件）逐步传播，返回“数量 × 完整状态”的联合分布（`analysis.py:374-431`）。$K_r$ 之和必须列归一化，各 $K_r$ 单独不要求。它支持一步多件，且保留完整状态，因此与 `item_num_dist`（复用周期核、只给数量）分工不同。

#### 3.4.5 优先级保底【事实加实测】

`PriorityPityChain(item_p_list, extra_state=1, remove_pity=False)`（`priority_pity.py:16-150`）：类别编号越小优先级越高，实际命中概率取 `min(尚未分配的剩余概率, 原始表概率)`；`remove_pity=True` 时命中高优先级类别也重置所有低优先级计数。状态数为各类状态数的乘积，文档明确写出膨胀风险。

`stationary_distribution`（随机一抽开始前的完整保底状态平稳分布）、`stationary_rates()`（长期每抽各类综合概率）、`item_num_dist(item_type, pull)`（固定预算内该类别数量，默认用平稳初态）、`interarrival_dist(item_type, max_steps)`（刚命中后的相邻间隔，返回 `tail_mass`）分别对应旧版 `get_stationary_p`、`get_type_distribution` 的角色。

`stationary_item_count_distribution(pity_p, pulls)` 是单类别便捷入口，等价于构造单类别链并调用 `item_num_dist`（`priority_pity.py:153-164`）。

**数值等价比对（实测）**：我用新旧两版源码分别运行同一组配置（脚本 `%TEMP%\gg_analysis_2026\old_probe.py` 与 `new_probe.py`）。以下四组配置都使用末项为 1 的硬保底表，因此属于等价性成立的范围：

| 配置 | 旧版 | 新版 | 最大差 |
|---|---|---|---|
| 原神五星单类别平稳出率 | 0.016052051785521715 | 0.016052051785521767 | $5\times10^{-17}$ |
| 原神五星 10 抽内件数分布 | `multi_item_rarity(PITY_5STAR,10)` | `stationary_item_count_distribution(PITY_5STAR,10)` | $1\times10^{-16}$ |
| 原神五星 30 抽内件数分布 | 同上 | 同上 | $1\times10^{-16}$ |
| 方舟六星五星耦合平稳出率（`remove_pity=True`） | 0.0289062831382808 / 0.0894824617431109 | 0.0289062831382812 / 0.0894824617431110 | $4\times10^{-16}$ |

【推导】结论：**只在“保底表末项为 1 且表长恰为硬保底抽数加一”的硬保底表、单类别、平稳初值上**，`PriorityPityChain.stationary_item_count_distribution` 与旧版 `multi_item_rarity` 数值一致（上面四组配置都满足该条件，差异在浮点量级）。在一般保底表上两者不等价：`[0,0.4,0.6]` 10 抽最大差 0.7606，`[0,0.5]` 差 0.9971（4.2.1 节）。因此旧稿对 `multi_item_rarity` 的保留意见应改写为：算法只在末项为 1 的硬保底表上正确，在软保底表上可证伪地错误；新版替代算法对任意表精确，并把“平稳初值”前提写进了文档（`priority_pity.py:153-159`）。

#### 3.4.6 不等概率集齐【事实】

`GeneralCouponCollection(p_list, item_names)` 用位掩码集合表示已拥有种类，提供 `get_expectation`（递归缓存）、`collection_dp`、`iter_collection_p`、`get_collection_p`、`sim_collection`（`coupon_collection.py:8-210`）。相对旧版（147 行）的主要变化是增量 CDF 迭代与不等概率支持；位掩码的状态数仍随种类数指数增长。

### 3.5 理论定位【推导】

v0.6 的理论可以概括为四层：

1. **一维分布层**：`FiniteDist` 与卷积、混合、幂、条件化，作用在等待时间测度上；
2. **层代数层**：五个层类（其中 `DynamicProgrammingLayer` 作者自述未测试）与 `GachaLayer` 二元组接口，组合方式为嵌套随机和；
3. **代价增广核层**：`StateDist`/`StateKernel`，把“状态”加回花费轴，组合方式为矩阵值形式幂级数乘法；
4. **再生过程层**：`HitProcess` 的 $M/H/E$ 分解、周期核、稳态与奖励统计，以及 `markov` 的首次命中、稳态三法与链结构分析。

四层的共同不变式仍是：有限状态、时齐（参数不随抽数或日历变化）、马尔可夫、精确递推或矩阵运算、截断显式记录。v0.6 没有引入任何近似算法的新类别（FFT 与截断在 v0.5 已存在），它引入的是**表达能力的扩展**：从“IID 周期”到“状态相关周期”，从“单池单链”到“多稀有度有限状态链”。

---

## 4. 旧稿结论逐条核验

### 4.1 仍成立的结论【推导】

| 旧稿条目 | 核验结果 | 说明 |
|---|---|---|
| 0.2 层组合的精确含义是嵌套随机和，$\Phi_O(f)=\sum_kO(k)f^{*k}$，层栈非交换 | 成立 | 层代码未变（`gacha_layers.py:18-438`）；`FiniteDist.__pow__` 的分布指数语义未变 |
| 0.3 核心层机制在自身假设下精确，不是启发式 | 成立，需重测 | 语义未变，但 FFT 实现与截断记录方式变化（3.1 节） |
| 4.3 层分解精确的三条件 A1/A2/A3 | 成立，且 A3 可放宽 | `StateKernel`/`HitProcess` 允许非规范复位，见 5.1 |
| 4.4 层代数与本项目 P64 保底代数是两个不同代数 | 成立 | v0.6 增加第三个数：状态核代数，三者都不同 |
| 6.3 GGanalysis 属于“确定性精确计算分支” | 成立 | 新增工具仍全部是精确递推/矩阵运算 |
| 6.4 缺口清单六项 | 部分成立 | 第 1 至 5 项仍成立；第 6 项旧稿表述不准确（见 4.4），v0.6 未扩展规则空间，只补了校验 |
| 7.1 建议按“理论定义 + 受限 oracle”纳入，不进主管道 | 定位不变 | 覆盖范围扩大，拒绝规则需更新（5.7） |

### 4.2 已修复或改善的缺陷【事实】

以下均在新版源码上实测（探针脚本 `%TEMP%\gg_analysis_2026\probe1.py` 等）：

| 旧稿缺陷 | v0.5 行为 | v0.6 行为 | 证据 |
|---|---|---|---|
| 未知属性返回 `None` 且 `hasattr` 恒真 | `FiniteDist.__getattr__` 无兜底 | 类内 `__getattr__` 已删除，改用显式 property；未知属性抛 `AttributeError` | 实测 `d.no_such_attr` 抛 `AttributeError`；`distribution_1d.py:591-681` |
| 分布指数幂丢弃 $P(K=0)$ 质量 | `if pow_times[i] == 0: continue` | 改为 `np.flatnonzero` 加 `_compute_pow(0)`，保留零次质量 | 实测 `FiniteDist([0,1]) ** FiniteDist([0.5,0.5])` 的 `p_sum=1.000000`；`distribution_1d.py:894-909` |
| 层内 FFT 尾部质量不传播、`exp`/`var` 是断言值且无记录 | 只写 `exp`/`var` | 新增 `tail_mass` 字段；首层直接截断分支与 `MarkovLayer` 写入，两条 FFT 分支仍不写；`validate()` 用 `p_sum + tail_mass` 检查归一化 | `gacha_layers.py:110-115`、`346-351`、`196-204`；`distribution_1d.py:701-740` |
| `MarkovLayer` 用 `p_error` 静默截断 | 只返回数组 | 改用 `first_hitting_time`，返回 `remaining` 并写入 `tail_mass` | `gacha_layers.py:196-204` |
| 原神模型 `output_dist.__dist` 名字改写导致截断静默失效 | `__dist` 被改写为 `_Classic...__dist`，`__getattr__` 返回 `None` | 重构后直接 `output_dist[:max_length]`，不再访问私有属性 | `games/genshin_impact/gacha_model.py:189-192`（旧版 `:177-178`） |
| 负概率被 `abs(ifft(...))` 静默翻正 | `abs(ifft(...))` | `_irfft_probability` 检查负值，明显负值抛 `FloatingPointError` | `distribution_1d.py:40-89` |
| `calc_variance` 大均值下相消误差 | $E[X^2]-E[X]^2$ | 中心化公式 $\sum (x-\bar x)^2p$ | `distribution_1d.py:134-144` |

#### 4.2.1 旧版实现中旧稿未记录、新版已修复的缺陷【事实】

这批缺陷由新旧源码逐项对照与实测独立发现，不属于旧稿 5.3 的六项。前四条为静默计算错误（会给出错误数值），后四条为 API 语义与默认值问题（会导致迁移行为变化）：

| 缺陷 | v0.5 证据 | v0.6 修复 |
|---|---|---|
| `PriorityPitySystem.get_transfer_matrix` 用赋值而非累加，不同类别命中到同一后继状态时后者覆盖前者；列和校验整段被注释 | 旧 `markov_method_old.py:39-44, 164, 168`；实测 `extra_state=0` 时列和 0.5（旧矩阵 `[[0.25,0.5],[0.25,0]]`） | `TransitionBuilder.add_many` 累加，`build(check=True)` 校验列和；同参数实测 `[[0.25,0.5],[0.75,0.5]]`，列和为 1 |
| `get_stationary_p` 用“首个计数为 0 的类别 = 本次命中类别”的启发式，存在 `dim=1` 类别时失效 | 旧 `markov_method_old.py:171-184`；实测旧 `[1.0,0.0]` vs 新 `[0.5,0.4]` | `PriorityPityChain.stationary_rates()` 用命中概率加权，无条件精确 |
| `get_type_distribution` 只累加命中分支、不含未命中路径、末尾归一化掩盖缺失、零命中返回 nan | 旧 `markov_method_old.py:186-201`；实测返回 `[nan,nan,nan]` | `interarrival_dist` 是真正的相邻命中间隔，带 `tail_mass` |
| `multi_item_rarity` 的 `P_m` 在表末项不为 1 时直接置 0，软保底表上可证伪错误 | 旧 `markov_method_old.py:211-217`；实测 `[0,0.4,0.6]`、`pull=10` 相对 `extra_state=0` 两状态独立 DP 最大差 0.7606，`[0,0.5]` 差 0.9971，`[0,0.5,1,1]` 返回 nan | `stationary_item_count_distribution` 用事件矩阵逐步传播，与独立 DP 最大差 0 |
| `stationary_eigs` 用 `which="LM"`，周期链可能选到非 1 的单位根 | 旧 `analysis.py:109` | 改为 `"LR"` 并加残差检查（`analysis.py:310-312, 135-140`） |
| `TransitionBuilder.matrix` 返回缓存的 `MarkovTransition` 对象，外部修改污染缓存 | 旧 `builder.py:119-127` | `matrix`/`build` 返回独立快照（`builder.py:178-197, 266-269`） |
| `check_and_fix` 自动“修复”矩阵，掩盖构造错误 | 旧 `transition.py` | 删除，改为 `validate()`/`build(check=True)` 显式检查（`markov.rst:22-23`） |
| `include_t0` 默认 True、`StateSpace.oob` 默认 `clip` | 旧 `analysis.py:19`、`state_space.py:49` | 默认改为 `False`/`"error"`（`analysis.py:148`、`state_space.py:58`） |

【推导】这批修复说明 v0.6 不只是“加新能力”，也清理了旧版的多处静默错误。其中最关键的是 `multi_item_rarity`：旧稿把它判为“未证明的迭代法”，实际它在软保底表上**可证伪地错误**（`[0,0.4,0.6]` 最大差 0.7606、`[0,0.5]` 差 0.9971），只有在“表长恰为硬保底抽数加一且末项为 1”的硬保底表上才精确（`[0,0.5,1,1]` 虽末项为 1 但仍返回 nan）。因此旧稿 5.2 的“精确算法清单”中涉及 `PriorityPitySystem` 与 `multi_item_rarity` 的条目需要按此修订。

### 4.3 仍存在或新增的问题【事实加推导】

| 问题 | 复现 | 性质 |
|---|---|---|
| `cut_dist` 边界未校验 | `cut_dist(d, len(d))` 实测抛 `IndexError`（v0.5 在部分边界返回含 `nan` 的数组，在 `cut_pos=len` 时也抛 `IndexError`） | 错误形态变化，校验仍缺；`distribution_1d.py:235-239` |
| `CouponCollectorLayer` 首层且 `target_types=1` 抛 `TypeError` | 实测 `TypeError: 'NoneType' object is not subscriptable` | 未修复；`gacha_layers.py:270-360` |
| `EpitomizedPathModel._get_multi_dist` 返回长度多 1 | 实测 `item_num=2, multi_dist=True` 返回 4 个分布（应为 3） | 未修复；`games/genshin_impact/gacha_model.py:348-357` |
| `StateDist` 无 `validate()`，负系数可静默参与运算 | 构造负系数 `StateDist` 不报错 | 新类型缺自检；`state_distribution.py:84-91` |
| 负索引静默回绕 | `condition_state(-1)`、`condition_cost(-1)`、`cost_dist(-1)` 返回最后一个元素 | numpy 语义泄漏到公共 API；`state_distribution.py:130-144,330-332` |
| bool 被当作整数参数接受 | `stateful_item_num_dist(..., True)`、`apply(max_cost=True)` 被接受 | 与 `validate_steps` 的 bool 拒绝不一致；`state_distribution.py:560-565` |
| `from_finite_dist` 忽略 `tail_mass` | 带尾质量的分布嵌入后列和小于 1，`validate()` 报错 | 截断信息丢失；`state_distribution.py:294-300` |
| `stateful_item_num_dist` 截断时缺失质量静默进入 $N=0$ | 周期核只给前 5 层、`pull=20` 时 $P(N=0)$ 由 0.000798 变成 0.16807，总质量仍为 1 | 严重：静默错误；`state_distribution.py:566-588` |
| FFT 后端不裁剪负概率 | 某组随机 `StateKernel` 组合核实测出现 9 至 23 个负系数（最小 $-7.9\times10^{-18}$，另一组 10 至 30 个、最小 $-1.4\times10^{-14}$）；NTE 100 抽数量分布出现 6 个负概率（最小 $-2.5\times10^{-169}$） | `_irfft_probability` 只用于 `FiniteDist` 路径，`StateKernel` 的 `irfft` 未走该检查 |
| `layered=True` 的 embed 只能复位到第 0 层 | `embed` 复位到第 1 层抛 `ValueError` | 设计约束，文档已声明；`hit_process.py:258-259` |
| `StateDist.marginal_cost()` 在截断时 `exp` 为 `nan` | 总质量偏离 1 超过 `p_error` 时 `FiniteDist.exp` 为 `nan` | 需要调用者补 `tail_mass` 才能得到矩 |
| `StateDist`/`StateKernel` 无独立尾质量字段 | 文档明示截断信息由调用者记录 | 设计选择，但组合时可能丢失；`state_distribution.rst:97-107` |
| `PriorityPityChain` 状态数为各类状态数乘积 | 文档明示“类别增加可能使状态数爆炸” | 指数复杂度；`priority_pity.py:37-41` |
| `HitProcess` 稳态要求周期核覆盖完整周期 | 截断核被 `kernel.validate()` 拒绝（实测 `ValueError`） | 响亮失败，好于静默；`hit_process.rst:160-165` |
| FFT 收敛判据仍是经验性的 | 期望、质量、相邻前缀三者同时小于容差 | 不构成 $L^1$ 误差界，旧稿命题 L4（截断误差不传播）仍成立 |
| 稳态三法不分解闭合类 | 可约链 dense direct 抛 `LinAlgError`；稀疏 direct 发 `MatrixRankWarning` 后 `RuntimeError`；`iterative` 返回最小范数解（`I_2` 链为 `[0.5,0.5]`，两个双状态闭合类链为均匀 `[0.25,0.25,0.25,0.25]`）；`eigs` 返回任一闭合类的稳态向量且 `converged=True` | 需先用 `ChainAnalysis.closed_classes()` 诊断；`analysis.py:248-373` |
| 周期链幂迭代从非平稳初态不收敛 | `P=[[0,1],[1,0]]`、`x0=[1,0]` 时 `stationary_power` 返回 `[1,0]`、`residual=2.0`、`converged=False`；`lazy=0.1` 可收敛。若用默认均匀初值则恰好收敛，不触发该问题 | 文档已说明需 `lazy`；`analysis.py:248-293` |
| `StationaryInfo.converged` 语义弱 | 只表示残差为 0，不表示结果与初态一致的长期分布 | 可约链上具误导性；`analysis.py:106-142` |
| `first_hitting_time` 接受非归一初态 | 初态 `[2,0]` 被接受并返回质量（具体分布随链与 `include_t0` 而定；`include_t0=True` 时某次实测 `f=[2,0,0]`） | 结果质量可大于 1，接口故意设计但易误用；`analysis.py:190` |
| `event_count_state_dist` 数量轴可能裁尾 | `StateDist` 构造裁掉末尾全零层，`cost_size` 可能小于 `steps*max_r+1` | 调用者按固定层数索引时需注意 |
| `readme.md:73` 残留过期文案 | “迭代方法……尚未经过严格数学证明”所指函数已删除 | 文档未同步；`readme.md:73` |

### 4.4 需修订的旧结论【推导】

| 旧稿结论 | 修订 |
|---|---|
| “GGanalysis 的数学核心不是抽卡层，而是一个次概率测度代数加一族等待时间算子” | 改为四层结构（3.5 节）。核心表述应改为“有限状态再生过程的精确计算框架”，层代数只是其第一、二层 |
| “`multi_item_rarity` 是未证明的迭代法（README 保留意见）” | 该对象已随 `markov_method_old.py` 删除。更重要的修正是：它**不只是未证明**，而是在软保底表上可证伪地错误（`[0,0.4,0.6]` 最大差 0.7606、`[0,0.5]` 差 0.9971，`[0,0.5,1,1]` 返回 nan；4.2.1 节）。替代品 `stationary_item_count_distribution` 对任意保底表精确（与独立 DP 差 0） |
| “原神平稳机制（类型保底）未纳入” | 已纳入：`StandardGenshin5starModel`（`games/genshin_impact/standard_pity.py:71-142`），但权重来自 B 站文章而非官方（同文件 1-5 行） |
| “捕获明光没有完全解析” | 改为“双计数器猜想”：A 计数器 4 态、B 计数器 13 态，B 的触发概率为拟合值（`games/genshin_impact/gacha_model.py:7, 76-79, 225-236`） |
| “`PriorityPitySystem` 只实现一种优先级清空规则” | 不准确：旧版已有 `remove_pity` 参数，实现“高优先级命中时低优先级清零、高优先级自增”与“只清本类”两种规则（旧 `markov_method_old.py:84-89, 130-149`）；新版保留同一对规则并补校验，规则空间没有新增第三种 |
| “`PriorityPitySystem` 的平稳分布可直接用于多类别耦合” | 需加结构条件：旧 `get_stationary_p` 的“首个零计数 = 上次命中类别”启发式只在每类计数维度不少于 2（或末类表为 `[0,1]`）时成立；存在 `dim=1` 类别时实测旧 `[1.0,0.0]` vs 新 `[0.5,0.4]`。新版 `stationary_rates` 用命中概率加权，无条件正确 |
| “仓库没有任何测试文件” | 措辞修正：仍无 git 跟踪的测试文件，但 `AGENTS.md:31` 明确测试与验证脚本放被忽略的 `test/`、暂不进入 Git；准确说法是“无可审计的版本库内测试资产” |
| 旧稿 5.2 “精确算法清单”中的 `PriorityPitySystem` 相关条目 | 需下调：旧版 `get_transfer_matrix` 用赋值覆盖、列和校验被注释（`extra_state=0` 时列和 0.5），`get_type_distribution` 不是间隔分布且零命中返回 nan；这些在 v0.5 上不精确，只是在部分参数下凑巧正确（4.2.1 节） |
| 旧稿 5.3 缺陷表 | 需增补 4.3 节的新条目；旧稿未覆盖旧版 `PriorityPitySystem` 的四处 bug 与新版稳态三法的可约链风险 |

---

## 5. 与本项目理论体系的对比映射

### 5.1 机制层（Gen）：GGanalysis 是 $K_\theta$ 的一个截面

本项目机制是四元组 $(\mathcal S,\mathcal A,\mu_0,K_\theta)$，状态含时钟 $c$、库存 $q$、保底 $z$、池子 $w$、机制特定 $r$（四元组见 `01-生成层.md:322-336`，状态分量见同文件 53-57 行）。GGanalysis 的 `HitProcess` 结构 $(M,H,E)$ 与 `StateKernel` 可以写成同一转移核在参数子集上的截面：

- 动作空间退化为单动作“抽一次”（$A_t\equiv\text{抽一次}$），因此没有策略；
- 状态只保留保底与机制记忆 $z$（`StateKernel` 的 state 轴），没有资源 $q$、池子 $w$、时钟 $c$；
- 外生过程 $E_t$ 为常数，时间就是抽数，没有日历、没有池窗口；
- 代价轴（cost）是“抽数累计”，即本项目时钟 $c$ 的增量，但由于没有收入和价格，资源与时钟不能换算。

【推导】在这个截面上，`StateKernel` 就是本项目转移核的“代价增广”版本：$K^{\text{cost}}(t,\text{end}\mid\text{start})$ 是 $K_\theta$ 在“动作固定为抽一次、状态取保底子集、步数计为花费”时的联合分布。`HitProcess` 进一步把 $K_\theta$ 分解为“未命中（$M$）”“命中（$H$）”“命中后嵌入（$E$）”，即把状态空间划分为“命中边界”与“未命中内部”。这正对应本项目在保底机制中反复使用的“命中集语义”（[02-轨道映射](../02-轨道映射.md) §2.4 的点过程视角）。

### 5.2 轨道映射层：$F_T$、$F_G$ 与计数对偶

GGanalysis 的输出是首达时间 $T^{(k)}$ 或固定抽数计数 $N_n$ 的完整分布（旧稿 6.2 节）。v0.6 把这一点推广到状态相关：

- `first_hit` 给 $F_{T^{(1)}}$ 的联合版本（抽数 × 结束状态）；
- `nth_state_dist` 给 $F_{T^{(k)}}$ 的联合版本；
- `item_num_dist` 给 $P(N_n\ge k)$；
- `event_count_state_dist` 给 $P(N_n=k, Z_n=z)$。

【推导】对本项目而言，这些量对应轨道映射 $\Phi$ 的几个特例：首达时间 $g(x)=\inf\{t:\text{目标达成}\}$、$k$ 次到达时间、固定视界计数。GGanalysis 在可表达配置上给出的是**精确 $Q$**（不是 $\hat Q_N$），因此它能单独量出误差分解中的表示误差项，而不能替代抽样误差项。

### 5.3 推断层：精确计算分支的边界扩大

本项目 [03-推断层](../03-推断层.md) §3.5 把“精确计算”列为一个方法族，选择原则是“状态空间小、结构强时优先精确计算，蒙特卡洛只做验证”。v0.6 的 `StateKernel`/`HitProcess` 把这一方法族在 GGanalysis 内部的适用边界从“单池 IID 周期”扩大到“有限状态、状态相关周期、多稀有度挤占”。但它仍不进入本项目的主链路，因为：

1. 它没有 $\hat P_N$、没有抽样、没有置信区间、没有 UQ，因此不能回答 D2 至 D5。它有基于公示量的确定性反演与模型选择工具（`games/azur_promilia/pity_inference.py`、`reverse_engineering/`），但那不是统计推断，也不能作为机制真值的证据；
2. 它的“精确性”依赖机制参数表正确，而游戏机制本身常来自非官方来源（4.4 节）；
3. 它的状态空间规模受稠密/稀疏矩阵约束，多池、资源、日历会把状态维度推高到不可行。

### 5.4 O3（压缩充分性）

【推导】`StateDist` 是比 `FiniteDist` 更充分的表示：`FiniteDist` 只保留“抽数边缘”，`StateDist` 保留“抽数 × 状态”联合。对本项目 21 个 GDR：

- 对“$k$ 次到达时间族”，`StateDist` 的抽数边缘已充分；`FiniteDist` 也已充分；
- 对“资源效率、事件序列、池子成败、溢出、里程碑”族，`StateDist` 仍不充分，因为它没有资源、没有事件、没有池；
- 因此 `StateDist` 在 O3 的谱系上处于“比 `FiniteDist` 更充分、但仍然不紧凑”的位置。它可以作为 O3 判定式的一个新反例类型：**增加一个状态轴并不自动使表示对项目 GDR 族充分**。

### 5.5 O21（保底顺序与可交换性）

旧稿 4.4 节的结论仍成立：层代数的顺序只决定嵌套结构，不产生“共享可变对象”问题；本项目 P64 的 Tracker/Modifier/Lifecycle 作用在同一个单抽概率向量上，因此一般不可交换。

【推导】v0.6 增加了两个可对照的类型：

1. `StateKernel` 的组合是矩阵值形式幂级数乘法，顺序即核的作用顺序，不可交换但可精确计算；
2. `PriorityPityChain` 把“多稀有度互相挤占”显式编码为联合状态转移（`priority_pity.py:62-90`）：`remove_pity=True` 时命中高优先级类别会清空所有低优先级计数，`False` 时只清本类。顺序语义由状态转移本身承担，而不是由算子顺序承担。需要修正旧稿的一点是：这对规则在 v0.5 的 `PriorityPitySystem` 中已经存在（旧 `markov_method_old.py:84-89, 130-149`），新旧差在实现质量（旧版转移矩阵用赋值覆盖、列和校验被注释、平稳概率用启发式）而非规则空间。

这给 O21 的区分矩阵补上了第三种类型：**状态化时序**（顺序写进转移规则，状态空间显式乘积）与**算子时序**（同一对象上依次作用）、**共享对象语义**（本项目）三者不同。

### 5.6 周期 CLT 与非平稳更新偏差

本项目周期保底链研究稿（[周期保底链-遍历与CLT](周期保底链-遍历与CLT.md)）的对象是 $L$ 个相位的周期核 $K_0,\dots,K_{L-1}$。GGanalysis 全部是时齐链（$L=1$），因此：

- `HitProcessAnalysis` 的 `post_hit_stationary` 与 `steady_full_state` 正好对应研究稿中的两个不同量：前者是再生点（命中时刻）嵌入链的平稳分布，后者是时间平稳分布的“随机时刻占用”。这两者的差异来自长度偏倚（按周期长度加权与按时间加权），与研究稿 §8.2 的“相位滞后”不是同一现象：后者需要 $L\ge2$，$L=1$ 时不存在第二个相位，该现象本身消失。3.3.3 节的最小模型实测给出 `post_hit_stationary=[1.0]`、`steady_full_state=[2/3,1/3]`，可作为该区分的数值例子。
- `long_run_hit_rate = 1/E[周期]` 给出长期出率的精确值，可作为研究稿 CLT 方差公式的 $L=1$ 数值基准。研究稿 §8.1 的 $\sigma^2$ 公式在 $L=1$ 时应退化为该再生过程的方差率，二者的一致性可作为交叉检验（本文未展开）。
- 研究稿 §8.3 的“平均核近似”问题在 GGanalysis 中没有对象，因为 GGanalysis 没有日历经期。
- 非平稳更新偏差研究稿（[非平稳更新偏差](非平稳更新偏差.md)）的对象是“池化间隔估计”的偏差，GGanalysis 既不产生间隔样本也不分相位，因此不能作为该问题的对照。

### 5.7 新能力对本项目的可操作启示

1. **P68 独立参考实现（oracle）的形态升级。** 旧稿建议的 `ExactOracleSpec` 只有层栈（`Pity(table)`、`Bernoulli(p)` 等）。v0.6 允许把 oracle 扩展到“状态核 + 命中过程”：`LayerSpec` 增加 `StateKernel` 与 `HitProcess` 两种规格，查询增加“长期命中率”“稳态占用”“固定预算计数”三类。拒绝规则相应扩展（见下）。
2. **三方差值对齐的配置集合扩大。** 旧稿的方案 (a)(b)(c) 可增加：(d) 原神捕获明光双计数器（`CapturingRadianceModel`）；(e) 常驻池类别平稳机制（`StandardGenshin5starModel`）；(f) 异环的跨次状态模型。注意 (d)(e) 的机制参数来源非官方，只能验证“实现与作者参数表一致”，不能验证“机制假设为真”。
3. **长期 GDR 的精确基准。** `long_run_hit_rate`、`post_hit_stationary`、`steady_full_state` 可用于检验本项目长期出率与稳态占用的模拟估计，并对照研究稿 §8.1 的 $\sigma^2$ 公式。
4. **拒绝规则更新。** 以下配置仍必须硬失败，不得静默近似：含资源、价格、收入、池窗口、日历、非平稳、策略、停止条件、多池继承；`StateDist`/`StateKernel` 的零花费命中；`HitProcess` 的 `max_steps` 未覆盖完整周期；`PriorityPityChain` 状态数超预算；游戏模型层的所有近似参数（4 星、5 星挤占、井、类型保底、捕获明光拟合值、常驻权重）。

### 5.8 结论【推导】

**v0.6 仍然只能作为“受限精确参照实现（oracle）”纳入本项目，但“受限”的范围需要重新界定。** 旧版的限制是“只能算单池、时齐、IID 周期、无状态继承”；v0.6 解除了“IID 周期”与“无状态继承”两条，保留“无资源与价格、无池窗口与日历、无策略、无抽样推断与 UQ、无压缩表示”五条。因此：

- 在**理论侧**，它从“层代数的一个外部实例”升级为“层代数 + 状态核代数 + 再生过程分析”的三级对照，值得在 [01-生成层](../01-生成层.md) §1.4 与 [03-推断层](../03-推断层.md) §3.5 各增加一段映射说明。
- 在**实现侧**，它仍不应进入 `gacha_simulator/core` 的概率管道，仍应放在开发侧 `tools/` 或测试侧，默认拒绝不可表达配置。
- 在**验证侧**，它的价值上升：新增的 `StateKernel`/`HitProcess` 让“状态相关周期”这一本项目核心机制（大小保底、捕获明光、类型保底、异环位置机制）第一次有了外部精确参照。

---

## 6. 结论

1. **【事实】v0.6 是一次实质性升级，规模为 100 文件 +8407/−1165 行，核心是新增状态空间计算层，而不是修改层代码。**
2. **【推导】新版理论可概括为四层：一维分布、层代数、代价增广核、再生过程分析。旧稿的层代数结论仍成立，但不再是全貌。**
3. **【事实】旧稿六项缺陷中三项已修复、三项仍存在；另发现旧版八处旧稿未记录的实现缺陷（含 `PriorityPitySystem` 转移矩阵赋值覆盖、`get_stationary_p` 启发式失效、`get_type_distribution` 非间隔且 nan、`multi_item_rarity` 软保底可证伪错误），新版均已修复或改写。**
4. **【事实】新版新增四类风险：稳态三法不分解闭合类、`stateful_item_num_dist` 输入截断时缺失质量静默进入 $N=0$、FFT 后端不裁剪负概率、`StateDist` 无自检且负索引回绕。**
5. **【推导】与本项目的关系仍是“受限 oracle + 理论对照”，但适用范围扩大，且第一次能覆盖“状态相关周期”这一类本项目核心机制。**
6. **【推导】旧稿对 v0.5 “精确算法清单”的判定需要下调：`PriorityPitySystem` 与 `multi_item_rarity` 在 v0.5 上并不精确，只是在部分参数下凑巧正确；新版替代品对任意保底表精确。**
7. **【待验证】稳态三法在可约链上的行为、`StateKernel` FFT 路径的误差界、`long_run_rewards` 的多闭合类情形，均需单独验证（见第 7 章与附录 A）。**

---

## 7. 待验证清单

1. 【已限定验证】`PriorityPityChain.stationary_item_count_distribution` 与旧版 `multi_item_rarity` 的等价性只在“末项为 1 的硬保底表、单类别、平稳初值”上实测一致（差异 $10^{-16}$ 量级，见 3.4.5）；软保底表上不等价（4.2.1）。一般多类别表上“旧 `get_stationary_p()` 按首个零计数状态分配质量”与“新 `stationary_rates()` 逐抽期望命中概率”是否恒等，只在小模型上验证。
2. 【待验证】`stationary_power` / `stationary_eigs` / `stationary_solve` 在可约链、周期链、近奇异矩阵上的行为与误差；代码注释已提示周期链上 `eigs(which="LR")` 可能选到其他单位根。
3. 【已部分验证】`StateKernel` FFT 路径的误差：实测组合核最大偏差 $1.7\times10^{-17}$，但出现 9 至 23 个负系数（最小 $-7.9\times10^{-18}$），且不裁剪；`stateful_item_num_dist` 的 FFT 输出也可含负概率。
4. 【已验证】`HitProcess` 的 `layered=True` 与普通路径在文档模型上的等价性：实测 transition、周期核、首件偏差均为 0；但随机重置与跨边界未命中转移的更复杂模型未测。
5. 【待验证】新版 FFT 收敛判据是否可能把未收敛结果判为收敛（重尾分布下）。
6. 【待验证】原神捕获明光与常驻平稳机制的参数来源（B 站文章、拟合值）能否从公开资料进一步核实。
7. 【已验证】`stateful_item_num_dist` 的截断风险：周期核只给 5 层、`pull=20` 时 $P(N=0)$ 偏差 0.167，缺失质量静默进入 $N=0$（见 4.3）。

---

## 附录 A 核验清单

以下步骤可让读者独立核对本文的关键断言。

1. **版本**：`git -C %TEMP%\GGanalysis-new log -1 --format="%H %ad"` 应得 `e9fc56d...`（2026-11-05）；`setup.py:9` 读 `VERSION = '0.6.0'`。旧版目录 `%TEMP%\GGanalysis-old` 由 `git archive 2c88eab` 导出。
2. **差异规模**：`git -C %TEMP%\GGanalysis-new diff --stat 2c88eab..HEAD` 应得 100 文件、8407 插入、1165 删除。
3. **层代码未变**：对比 `GGanalysis-old/GGanalysis/gacha_layers.py` 与新版同名文件，五个层的类结构与 `__call__` 接口一致。
4. **四层结构**：`state_distribution.py:348-403`（compose）、`markov/hit_process.py:290-364`（first_hit/cycle_kernel）、`markov/analysis.py`（稳态三法）、`distribution_1d.py:894-909`（分布指数幂）。
5. **缺陷复现**：运行 `%TEMP%\gg_analysis_2026\probe1.py` 可复现 4.2 表与 4.3 表的部分条目（`cut_dist`、`CouponCollectorLayer`、`EpitomizedPathModel`、`__pow__`、未知属性、`tail_mass` 的 `validate`）；4.3 其余条目见附录 C 的 A/B 材料与复核脚本 `review_probe*.py`。
6. **游戏模型**：`games/genshin_impact/gacha_model.py:225-320`（捕获明光状态链）、`games/genshin_impact/standard_pity.py:71-142`（常驻平稳）、`games/neverness_to_everness/`（跨次状态示例）。
7. **本项目对照**：`docs/理论体系/01-生成层.md` §1.4、`02-轨道映射.md` §2.1-2.2、`03-推断层.md` §3.5、`研究/O3-压缩充分性.md`、`研究/周期保底链-遍历与CLT.md`。
8. **旧版 bug 复现**：用旧版源码运行 `PriorityPitySystem([[0,0.5],[0,0.25,1]], extra_state=0).get_transfer_matrix()`，应得列和 0.5；`multi_item_rarity([0,0.4,0.6], 10)` 相对 `extra_state=0` 两状态独立 DP 的最大差约 0.7606；`multi_item_rarity([0,0.5], 10)` 差约 0.9971；`multi_item_rarity([0,0.5,1,1], 10)` 返回 nan。
9. **新旧数值等价比对**：运行 `%TEMP%\gg_analysis_2026\old_probe.py` 与 `new_probe.py`，四个配置的平稳率与件数分布应一致到 $10^{-16}$。
10. **HitProcess 稳态两视角**：运行 `%TEMP%\gg_analysis_2026\hit_probe.py`，`steady_full_state` 应为 `[2/3,1/3]`，`long_run_hit_rate` 应为 `2/3`，`K @ K` 应等于两重卷积。

## 附录 B 关键引用索引

| 论点 | 源码位置 |
|---|---|
| 一维分布与卷积 | `distribution_1d.py:369-926` |
| 分布指数幂与 $P(K=0)$ | `distribution_1d.py:894-909` |
| 层基类与二元组接口 | `gacha_layers.py:18-32` |
| 保底层 | `gacha_layers.py:34-79` |
| 伯努利层与频域有理式 | `gacha_layers.py:80-164` |
| 马尔可夫层（改用 first_hitting_time） | `gacha_layers.py:165-231` |
| 集齐层 | `gacha_layers.py:270-430` |
| 模型层组合与 IID 假设 | `basic_models.py:25-87` |
| 状态分布 | `state_distribution.py:64-217` |
| 状态核与组合 | `state_distribution.py:218-532` |
| 状态相关数量分布 | `state_distribution.py:535-588` |
| 命中过程与周期核 | `markov/hit_process.py:38-364` |
| 命中过程分析 | `markov/hit_process.py:365-534` |
| 首次命中、稳态、链分析、奖励 | `markov/analysis.py` |
| 优先级保底 | `markov/priority_pity.py:16-167` |
| 不等概率集齐 | `markov/coupon_collection.py:8-210` |
| 原神捕获明光 | `games/genshin_impact/gacha_model.py:225-320` |
| 原神常驻平稳 | `games/genshin_impact/standard_pity.py:1-142` |
| 异环模型 | `games/neverness_to_everness/` |
| 作者自述假设 | `AGENTS.md`、`docs/source/development.rst`、`docs/source/reference_manual/*.rst` |

## 附录 C 过程材料

本文的详细推导与实测记录分散在三份材料中，均写在系统临时目录，不进入项目仓库：

- 本稿：`docs/理论体系/研究/` 下的最终文档。
- 并行分析 A（StateDist/StateKernel/HitProcess）：`%TEMP%\gg_analysis_2026\A-state-kernel-hit-process.md`，304 行，含 5 组实验与全部边界用例。
- 并行分析 B（markov 工具链/PriorityPityChain/集齐）：`%TEMP%\gg_analysis_2026\B-markov-priority.md`，400 行，含 15 条文档断言与 8 组新旧矩阵对照。
- 探针脚本：`%TEMP%\gg_analysis_2026\probe1.py`、`old_probe.py`、`new_probe.py`、`hit_probe.py`。

临时目录可能被系统清理，关键结论已在本稿中复述；若需重跑实验，按附录 A 的步骤可从 GitHub 重新克隆后复现。




