# GGanalysis 源码分析与理论映射

> 状态：工作稿，2026-10-28
> 范围：只依据仓库源码重建 GGanalysis 的数学结构，判定其精确性，并给出能否纳入本项目理论体系的结论。不改代码、不改既有文档，源码只放在系统临时目录。
> 依据：GGanalysis 仓库 commit `2c88eab33ddeea3352da13ba4d84da6f88d92306`（2026-01-30），`setup.py:9` 声明版本 `0.5.0`。引用格式为 `仓库相对路径:行号`，仓库根为 `%TEMP%\GGanalysis-src`。
> 标记：【事实】可在源码或本项目文档中核对；【推导】本文推导；【待验证】尚无证据或需进一步核对。

---

## 0. 结论摘要

1. **【事实】GGanalysis 的数学核心不是“抽卡层”，而是一个次概率测度代数加一族等待时间算子。** 全部计算建立在 `FiniteDist`（`GGanalysis/distribution_1d.py:267-531`）上，抽卡层只是“某个有限再生链的回归时间分布”的载体（`GGanalysis/gacha_layers.py:10-25`）。

2. **【推导】层组合的精确含义是嵌套随机和。** 若层 $L$ 的等待时间分布为 $O$，则它对下游分布 $f$ 的作用是 $\Phi_O(f)=\sum_k O(k)f^{*k}$，条件分支另需一个“首项条件”槽位 $c$。层栈 $[O_1,\dots,O_m]$ 的完整分布等于 $O_m\circledast O_{m-1}\circledast\cdots\circledast O_1$，其中 $\circledast$ 是随机和卷积。该运算是结合的、非交换的（第 4 节给出反例）。这与本项目 P64 在“单抽概率向量”上的保底算子代数不是同一个代数。

3. **【推导】核心层机制在它自己的假设下是精确的，不是启发式。** 我用独立写的联合链动态规划、精确卷积与子集链 DP 做了二十余组对照，正向对照的最大绝对误差在 $10^{-17}$ 到 $10^{-11}$ 之间（第 5.1 节）。误差来源只有浮点与显式截断，没有结构性近似。

4. **【事实】仓库自己注明“尚未经过严格数学证明”的是 `multi_item_rarity`（README.md:73，docs/source/start_using/stationary_distribution.rst:18-27）。** 我把它重构为“相位平稳初值下的有限时域计数分布”，它在**该条件下恰好精确**（$2.8\times10^{-17}$）；离开该条件（从已知垫抽数开始）就会偏离，10 连抽时最大偏差 0.098。所以 README 的保留意见应读作“适用条件没有写进接口”，而不是“算法本身是错的”。

5. **【事实】游戏模型层混入了近似与未验证机制**，这些不是层机制的误差：原神 4 星与 5 星解耦（`GGanalysis/games/genshin_impact/gacha_model.py:2-5`）、原神平稳机制未纳入（同文件 9 行）、捕获明光“没有完全解析”（同文件 7、223 行）、明日方舟 5 星用综合概率伯努利近似（`GGanalysis/games/arknights/gacha_model.py:36-43, 204-205`）、明日方舟类型保底来自统计推断且“尚未完全验证”（同文件 223 行）、只有第一个保底处理了定向选调（同文件 216 行）。

6. **【推导】可以纳入，但只能作为“受限精确参照实现（oracle）”纳入，不能作为主概率管道或“已支持”判定依据。** 可覆盖的片段是：单池、时齐、无资源、无策略、目标为“获得 $k$ 个”或“固定抽数获得 $k$ 个”。它无法表达策略、资源、日历、非平稳、多池继承、UQ、逆问题与决策，因此对 D2 至 D5 不提供任何东西。

7. **【推导】对三个开放问题的作用是“提供反例基准”而不是“回答问题”。** 对 O3，它给出一个对“$k$ 次到达时间族”充分但对项目 21 个 GDR 不充分的表示，可用于区分表示误差与抽样误差；对 O21，它证明顺序敏感来自“多个算子作用在同一对象上”，当机制作用在条件独立坐标上时顺序不影响结果；对周期 CLT，它是 $L=1$ 的退化特例，可作为时齐极限的数值基准。

---

## 1. 获取与考察范围

### 1.1 实际获取方式【事实】

```powershell
git clone --depth 1 https://github.com/OneBST/GGanalysis.git "$env:TEMP\GGanalysis-src"
```

- 结果：成功。命令因 git 把进度写入 stderr 而被 PowerShell 记为非零退出码，仓库本身完整（`git` 报告 118 个文件）。
- commit：`2c88eab33ddeea3352da13ba4d84da6f88d92306`，提交时间 2026-01-30 13:19:44 +0800，标题 `Merge pull request #84 from OneBST/develop`。
- 浅克隆，`git describe --tags` 报 `No names found`，因此**没有 tag 信息**；版本号只能取 `setup.py:9` 的 `VERSION = '0.5.0'`。
- 未克隆历史，因此无法追溯算法演进；未读 GitHub issue 与 PR 讨论。

### 1.2 实际读过的文件【事实】

| 类别 | 文件 | 行数 |
|------|------|------|
| 核心 | `GGanalysis/gacha_layers.py` | 392 |
| 核心 | `GGanalysis/basic_models.py` | 263 |
| 核心 | `GGanalysis/distribution_1d.py` | 534 |
| 马尔可夫 | `GGanalysis/markov/state_space.py` | 389 |
| 马尔可夫 | `GGanalysis/markov/transition.py` | 209 |
| 马尔可夫 | `GGanalysis/markov/builder.py` | 127 |
| 马尔可夫 | `GGanalysis/markov/analysis.py` | 135 |
| 马尔可夫 | `GGanalysis/markov/coupon_collection.py` | 147 |
| 马尔可夫 | `GGanalysis/markov/markov_method_old.py` | 233 |
| 游戏 | `GGanalysis/games/genshin_impact/gacha_model.py` | 333 |
| 游戏 | `GGanalysis/games/genshin_impact/get_both_EP_weapon.py` | 108 |
| 游戏 | `GGanalysis/games/arknights/gacha_model.py` | 239 |
| 游戏 | `GGanalysis/games/arknights_endfield/pity_padding_loss.py` | 40 |
| 游戏 | `GGanalysis/games/arknights_endfield/reward_calculation.py` | 128 |
| 游戏 | `GGanalysis/games/zenless_zone_zero/{gacha_model,case_pull_expectation,multi_item_in10_pulls}.py` | 175 / 127 / 8 |
| 文档 | `readme.md`、`docs/source/introduction_to_gacha/{foundations,statistical_modeling_methods,feedback_item_problem}.rst`、`docs/source/start_using/{basic_concepts,custom_gacha_model,stationary_distribution}.rst`、`docs/source/games/{genshin_impact,arknights}/*.rst` | 见引用 |
| 其它 | `setup.py`、`GGanalysis/__init__.py`、`GGanalysis/SimulationTools/statistical_tools.py` | 26 / 13 / 122 |

未读：`gacha_plot.py`、`plot_tools.py`、`ScoredItem/`、`artifact_model.py`、`relic_model.py`、其余游戏目录。这些要么是绘图，要么是圣遗物/遗器词条模型，与“抽卡层”主线无关；`ScoredItem` 的近似计算（`readme.md:5`）不在本稿判定范围内。

### 1.3 覆盖性说明【事实】

- 仓库内**没有任何测试文件**（全量文件清单可核对：顶层只有 `GGanalysis/`、`docs/`、`setup.py`、`readme.md`、`LICENSE`、`.gitignore`）。这与代码内多处“还没有测试”的自述一致（`gacha_layers.py:201, 240-241`；`docs/source/start_using/basic_concepts.rst:101-103`）。
- 因此“精确性”只能靠源码推导加独立数值对照判定，不能靠作者测试背书。

---

## 2. 路径映射层：`FiniteDist` 与两个二元运算

### 2.1 对象【事实】

`FiniteDist`（`distribution_1d.py:267-531`）是浮点数组的封装，表示自然数位置上的**次概率测度**：非负、总和不超过 1、有限长度。关键实现细节：

- 构造时默认 `np.trim_zeros(..., 'b')` 去掉末尾零（`distribution_1d.py:326-329`）；`trim_tail_zeros=False` 可保留长度（`basic_models.py:207, 215, 222`）。
- `.dist` 返回只读视图（`distribution_1d.py:335-340`）；`__setitem__` 可写并清空幂缓存（`distribution_1d.py:367-370`）。
- `exp`、`var`、`p_sum`、`cdf`、`entropy_rate` 是惰性属性，未计算时由 `__getattr__` 触发（`distribution_1d.py:342-362`）；`calc_dist_attribution` 在 $|p_{\text{sum}}-1|>10^{-6}$ 时把 `exp`、`var` 置为 `nan`（`distribution_1d.py:384-397`）。
- 幂运算带记忆化与快速幂（`distribution_1d.py:461-503`），缓存上限 `_cache_size=128`（`distribution_1d.py:310`）。

### 2.2 两个二元运算的概率含义【事实】

| 代码运算 | 定义位置 | 测度层含义 | 概率含义 |
|---|---|---|---|
| `a * b`（两个 `FiniteDist`） | `distribution_1d.py:440-452` | 卷积 $a*b$ | 两个独立等待时间之和，即“先抽 A 再抽 B”的总抽数 |
| `a * c`（`c` 为标量） | 同上 | 数乘 | 未归一化的加权，仅为内部构造服务 |
| `a + b` | `distribution_1d.py:432-438` | 按 0 位对齐逐点相加 | 次概率测度的凸组合（权重不归一），即“以概率 $w_i$ 落在第 $i$ 种情况” |
| `a ** n`（`n` 为整数） | `distribution_1d.py:505-515` | $a^{*n}$ | $n$ 个独立同分布等待时间之和，即“抽到 $n$ 个” |
| `a ** O`（`O` 为 `FiniteDist`） | `distribution_1d.py:516-523` | $\sum_k O(k)a^{*k}$ | 随机和的分布，即“抽到随机个，个数分布为 $O$” |

`__pow__` 的分布指数分支有一处需要注意：`if pow_times[i] == 0: continue`（`distribution_1d.py:520-521`）会**丢掉 $P(K=0)$ 的质量**。因此 `a ** O` 只有在 $\mathrm{supp}(O)\subseteq\{1,2,\dots\}$ 时才是概率测度；否则结果是一个质量小于 1 的次概率测度。抽卡层的 overlay 分布恰好都以 1 为最小支撑（每层至少消耗一个下游单位），所以层内使用是安全的，但这是一个必须写进不变式的隐含前提【推导】。

### 2.3 路径映射层的问题【事实加推导】

1. **`exp`/`var` 可以是断言值而非导出值。** `BernoulliLayer._forward` 末尾直接写 `output_dist.exp = output_E; output_dist.var = output_D`（`gacha_layers.py:135-136`），`PityLayer`、`MarkovLayer`、`CouponCollectorLayer` 同样如此（`gacha_layers.py:70-71, 195-196, 386-388`）。因此对象状态是三元组（数组，期望，方差），三者可以不互相一致；`calc_dist_attribution` 的 `p_sum` 检查在层内被绕过。
2. **`__getattr__` 对未知属性返回 `None` 而不是抛 `AttributeError`**（`distribution_1d.py:342-362` 无兜底分支）。我实测 `hasattr(fd, "no_such_attr") == True` 且取值为 `None`。任何拼写错误都会静默变成 `None`，这是一个真实的路径映射层风险，也是第 5.3 节那个截断 bug 的直接成因。
3. **分布本身是截断的。** 对无限支撑层（伯努利、集齐），数组只保留到某个截断长度，尾部质量被丢弃且不归一化。我实测 `PityBernoulliModel(PITY_5STAR, 1/3)(1)` 的数组总和为 `0.99999999999857`（尾部质量 $1.4\times10^{-12}$），而 `exp` 属性仍是解析值 `186.891996`。

---

## 3. 抽卡层的数学定义

### 3.1 统一接口【事实】

基类 `GachaLayer`（`gacha_layers.py:10-25`）：

```python
def __call__(self, input=None, *args, **kwds):
    return self._forward(input, 1), self._forward(input, 0, *args, **kwds)
```

即计算成对输出 `(完整分布 f, 条件分布 c)`：

- `full` 分支（`full_mode=1`）：下游首项也用完整分布，代表“从一个规范复位状态出发”的稳态等待时间；
- `conditional` 分支（`full_mode=0`）：下游首项用 `input[1]`，代表“当前已知垫抽数”的条件等待时间。

**这个接口本身就是一个数学断言**：任意层栈对“获得一个最粗层目标”的等待时间，需要且只需要二元组 $(f,c)$。$c$ 不能从 $f$ 推出，因为条件化只作用于第一个目标【推导】。

### 3.2 层的一般定义【推导】

记 $\mathcal M$ 为 $\mathbb N_0$ 上的有限支撑次概率测度集合，$\delta_0$ 为卷积单位元，$*$ 为卷积。

一个抽卡层等价于三元组 $L=(\mathcal S,P,r)$ 加一个可选的自定义等待时间分布：

- $\mathcal S$ 有限状态空间；
- $P$ 列随机的转移矩阵，$P[\,\text{to},\text{from}\,]$（`markov/transition.py:12-13`、`markov/builder.py:15-19`）；
- $r\in\mathcal S$ 为再生状态；
- 层的输出分布 $O_L\in\mathcal M$ 是“从 $r$ 出发首次回到 $r$ 的回归时间分布”。

从代码看，四个可用层都符合这个结构，差别只在 $O_L$ 的算法：

| 层 | $\mathcal S$ | 转移 | $O_L$ | 时齐 | Markov | 支撑 | 输出 |
|---|---|---|---|---|---|---|---|
| `PityLayer`（`gacha_layers.py:27-72`） | $\{0,\dots,n-1\}$ 计数 | $j\mapsto 0$ 概率 $p_{j+1}$，$j\mapsto j+1$ 概率 $1-p_{j+1}$ | `p2dist(pity_p)`（`distribution_1d.py:98-108`） | 是 | 是 | $\{1,\dots,n\}$ 有限 | 一个稀有度的抽数分布 |
| `BernoulliLayer`（`gacha_layers.py:74-143`） | $\{0,1\}$（成功/未成功） | 每步独立成功概率 $p$ | 几何分布 $\{1,2,\dots\}$ | 是 | 是 | 无限 | 一串同类尝试中“抽到特定一个”的抽数分布 |
| `MarkovLayer`（`gacha_layers.py:145-197`） | 给定状态数 | 给定列随机矩阵 $M$，0 号为吸收态 | 吸收时间分布（`gacha_layers.py:159-170`） | 是 | 是 | 有限或无界 | 一般有限链的到达时间分布 |
| `CouponCollectorLayer`（`gacha_layers.py:238-389`） | 子集族 $2^{[m]}$ 或计数链 $\{0,\dots,k\}$ | 每次均匀命中一个种类 | 集齐 $k$ 种（任取）所需抽数分布（闭式，`gacha_layers.py:266-273`） | 是 | 是 | 无限 | 集齐问题的抽数分布 |
| `DynamicProgrammingLayer`（`gacha_layers.py:199-236`） | 由用户 DP 定义 | 由用户 DP 定义 | 用户返回的数组 | 假定是 | 假定是 | 任意 | **作者标注不可用**（`gacha_layers.py:201`） |

四点说明【推导】：

- “状态空间有限”与“等待时间支撑有限”不是一回事。伯努利层与集齐层的状态空间有限，但回归时间无界，因此 $O_L$ 是无限支撑的、必须截断。作者自己的“简单保底抽卡模型 = 抽数分布有限支撑”定义（`docs/source/introduction_to_gacha/foundations.rst:16-20`）只覆盖 `PityLayer` 一类；一旦接上 `BernoulliLayer`，模型类就不再是有限支撑的。**这类闭包性没有被写进文档。**
- `MarkovLayer` 用“吸收态概率质量小于 `p_error` 就停”的方式截断（`gacha_layers.py:159-170`），因此它的 $O_L$ 是真实吸收时间的近似，误差由 `p_error` 控制。
- `CouponCollectorLayer` 的状态空间在“集齐任意 $k$ 种”语义下可以压成计数链 $\{0,\dots,k\}$；`_calc_exp_var` 算的正是这个语义（`gacha_layers.py:255-262`）。它与“集齐指定的 $k$ 种”不同，后者需要子集链。
- `DynamicProgrammingLayer` 是空壳：`_forward` 的 `input is None` 分支直接返回 `dp_function(*args)`（`gacha_layers.py:212-213`），没有定义参数协议，作者自己写 TODO 说“没有经过测试的不可用阶段”。实际项目里用到的 DP 都写在游戏模块中，不经过这个类（见 3.5）。

### 3.3 层内递推的精确含义【事实加推导】

以 `PityLayer` 为例，`_forward` 的核心是（`gacha_layers.py:56-72`）：

```python
overlay_dist = FiniteDist(cut_dist(self.dist, item_pity))
output_dist += float(overlay_dist[0]) * temp_dist
for i in range(1, len(overlay_dist)):
    output_dist += c_i * (c_dist * temp_dist)
    temp_dist = temp_dist * f_dist
```

写成测度形式：

$$
\Psi_O(c,f)=\sum_{k\ge 1}O(k)\,\bigl(c*f^{*(k-1)}\bigr),\qquad
O=\text{cut\_dist}(d,\,\text{item\_pity}).
$$

`full` 分支把 $c$ 换成 $f$，于是 $\Phi_O(f)=\Psi_O(f,f)=\sum_k O(k)f^{*k}$。这正是 `a ** O` 的语义。

`cut_dist` 的条件化含义明确（`distribution_1d.py:148-158`）：切掉前 `cut_pos` 项、把首位置零、再按剩余质量归一，即

$$
\text{cut\_dist}(d,j)(k)=\frac{d_{j+k}}{\sum_{i>j}d_i}\quad(k\ge1),
$$

也就是“已知已垫 $j$ 抽仍未出”之后剩余抽数的条件分布。

### 3.4 模型层：`item_num` 的组合【事实】

`CommonGachaModel._get_dist`（`basic_models.py:52-57`）：

```python
ans = ans_dist[1] * ans_dist[0] ** (item_num - 1)
```

即

$$
\mathrm{Out}(n)=c_m * f_m^{*(n-1)}.
$$

`_forward`（`basic_models.py:60-70`）从细到粗逐层推进，`layers[0]` 是最细层（每抽的稀有度等待时间），`layers[-1]` 是最粗层。`multi_dist=True` 时返回 $n=1,\dots,\text{item\_num}$ 的列表（`basic_models.py:41-49`）。

三个语义要点【推导】：

1. 只对第一个目标用条件分布 $c_m$，其余用稳态分布 $f_m$。这**隐含了“每获得一个目标后状态复位到规范态”**，并且该规范态与 $f_m$ 的起点一致。代码把这件事硬编码了：`__call__` 调用 `_forward(input, 1)` 时不传任何层参数（`gacha_layers.py:19`），因此规范态只能取该层参数的默认值（例如 `item_pity=0`）；复位到非零计数的机制不能直接表达。
2. $n$ 个目标被当作 $n$ 次独立同分布的等待时间之和。这只在“目标之间互不影响”时成立。
3. 模型不返回“固定抽数下的目标个数”，那由 `independent_item_num_dist` 与 `multi_item_rarity` 承担（第 5.3、6.2 节）。

### 3.5 游戏模型：层外 DP 与近似【事实】

原神与明日方舟的模型大多不是纯层组合，而是“层 + 模块内 DP”：

- `ClassicGenshin5starEPWeaponModel`（`genshin_impact/gacha_model.py:70-107`）用 `table2matrix` 手写 5 状态转移表，交给 `MarkovLayer`。这是纯层组合，精确性取决于那张表的语义是否正确。
- `ClassicGenshinCommon5starInUPpoolLayer`（`genshin_impact/gacha_model.py:109-179`）在层内用 DP 算“抽到第 $i$ 个五星时恰好得到目标常驻角色的概率”，再套用 `PityLayer` 的累加公式。DP 截断长度 `dp_lenth=300/800`，并在末位补概率强行归一（`genshin_impact/gacha_model.py:131-133`）。
- `CapturingRadianceModel`（`genshin_impact/gacha_model.py:197-251`）先用三维 DP（五星个数、UP 个数、计数器值）算“抽到 $n$ 个 UP 五星需要的五星个数分布”，再把这个分布当作 `PityLayer` 的分布列（`genshin_impact/gacha_model.py:235-236`）。作者注明“估计值，是上限”（第 198 行）与“模型不完全完善”（第 223 行）。
- `EpitomizedPathModel`（`genshin_impact/gacha_model.py:253-295`）用两个 `DualPityModel` 分段拼接，第一件用“命定值模型”，其余用“基准模型”。
- 明日方舟 `HardTypePityDP`（`arknights/gacha_model.py:71-125`）是纯 DP：状态为（距上次出道具抽数，是否已出目标类型），转移里用整除判断是否跨过类型保底整倍数（第 115-118 行），概率取“跨过的倍数 / 类型数”。
- `AKDirectionalModel`（`arknights/gacha_model.py:149-201`）把 DP 结果按“第一个是否保底”切成三段再卷积（第 168-191 行），并对超过保底间隔的部分做截断。作者注明“接下来的没有处理，是有缺陷的”（第 216 行）。

这些 DP 的精确性取决于**状态压缩是否无损**。以 `HardTypePityDP` 为例，状态只记“是否已出目标类型”，而真实机制需要记“已出了几个、还差几个”；`item_types=2` 时够用，`item_types=3` 时作者也只用一个 0/1 维（第 100-101 行），这是近似【推导】。

---

## 4. 层组合算子与层代数

### 4.1 四种组合运算的对照【推导】

| 需求 | 代码写法 | 测度运算 | 概率含义 | 在仓库中的例子 |
|---|---|---|---|---|
| 两个目标依次获得（串联） | `a * b` | 卷积 | 两段独立等待时间相加 | `readme.md:56` 角色加武器 |
| 同一目标重复 $n$ 次 | `f ** n` | $n$ 重卷积 | $n$ 个独立同分布等待时间之和 | `basic_models.py:54` |
| 粗层目标需要随机个细层目标 | `f ** O` / `_forward` 的累加 | 随机和 | 嵌套随机和 | 所有 `GachaLayer` |
| 层栈（多层粗化） | `self.layers.append(...)` | 算子复合 | 嵌套随机和的复合 | `basic_models.py:60-70` |
| 按情况加权平均 | `a + b`、`c_i * dist` | 测度凸组合 | 先按 $O$ 抽样，再取对应条件分布 | `gacha_layers.py:62-68` |
| 条件化（已知垫抽） | `cut_dist` | 条件测度 | 条件分布 | `distribution_1d.py:148-158` |
| 两个独立池并联求解 | `dist_c * dist_w` | 卷积 | 两个池都达成所需总抽数 | `docs/source/games/genshin_impact/gacha_models.rst:129-134` |

注意两处易混：`*` 在 `FiniteDist` 之间是卷积，在标量之间是数乘（`distribution_1d.py:440-452`）；`+` 是**未归一化的测度加法**，不是概率混合，只有权重和为 1 时才是概率混合（`distribution_1d.py:432-438`）。

### 4.2 命题 L2：层代数是一个非交换单子【推导】

定义随机和卷积

$$
(O'\circledast O)(n)=\sum_{j\ge1}O'(j)\;P\!\left(K_1+\cdots+K_j=n\right),\qquad K_i\overset{iid}{\sim}O ,
$$

以及算子 $\Phi_O(g)=\sum_k O(k)g^{*k}$。则

$$
\Phi_{O'}\circ\Phi_O=\Phi_{O'\circledast O},\qquad \Phi_{\delta_1}=\mathrm{id}.
$$

**证明**：把内层 $\sum_k O(k)g^{*k}$ 代入外层，得 $\sum_j O'(j)\bigl(\sum_k O(k)g^{*k}\bigr)^{*j}$；内层是随机变量和的分布，做 $j$ 次独立复制后总抽数是“取 $j$ 个 $O$ 型随机数再求和”，正是 $O'\circledast O$。结合律由函数复合的结合律给出，单位元是 $\delta_1$。证毕。

**非交换反例**：取 $O=\delta_2$（每层固定消耗 2 个下游单位），$O'=\tfrac12\delta_1+\tfrac12\delta_2$。则

$$
O'\circledast O=\tfrac12\delta_2+\tfrac12\delta_4,\qquad
O\circledast O'=\tfrac14\delta_2+\tfrac12\delta_3+\tfrac14\delta_4,
$$

两者不等。抽卡语义：“两个长度为 1 或 2 的段”与“一个或两个长度为 2 的段”给出的总抽数分布不同。因此层栈的顺序是语义的一部分，不能重排。

同时，$\circledast$ 与卷积 $*$ 是两个不同的二元运算：$*$ 对应“串联相加”，$\circledast$ 对应“层级嵌套”。仓库把它们都压在 `FiniteDist` 的 `*`/`**` 语法上，靠调用位置区分，没有类型层面的区分【事实】。

### 4.3 命题 L1：层分解何时精确【推导】

设各层为有限再生链 $(\mathcal S_i,P_i,r_i)$，联合状态为乘积 $\mathcal S_1\times\cdots\times\mathcal S_m$。层分解（即用 $c_m*f_m^{*(n-1)}$ 代替乘积链的 $n$ 次到达时间分布）在以下三条同时成立时精确：

- **A1 有限吸收**：每层从 $r_i$ 出发以概率 1 在有限期望时间内回到 $r_i$。
- **A2 条件独立**：粗层每次成功时“抽到哪种类型”的抽样，与细层当前的计数状态条件独立。
- **A3 规范复位**：粗层每次成功后，细层计数确定性地回到 $f_i$ 所用的起点。

**证明要点**：A1 给出强马尔可夫性；A2 允许把“类型序列”与“等待时间序列”解耦，把乘积链的转移因子化成“粗层类型核 $\times$ 细层等待时间核”；A3 保证每段等待时间同分布。三者合起来，乘积链的 $n$ 次到达时间等于 $n$ 个独立同分布的嵌套随机和之和，即 $c_m*f_m^{*(n-1)}$。证毕。

**这个命题的价值在于把精确性条件从“代码看起来对”变成三个可检查的断言。** 第 5.1 节的数值对照验证的正是 A1 到 A3 在我选取的配置下都成立。

### 4.4 与本项目 P64 保底代数的关系【推导】

两者作用在不同对象上：

- P64 的 Tracker/Modifier/Lifecycle 作用在**单抽概率向量**上，$p_t=\Psi_\delta(p_{\text{base}})$（见本项目 [01-生成层](../01-生成层.md) §1.4.2）。多个 Modifier 顺序执行，共享同一个分布向量，因此**一般不可交换**（本项目 O21）。
- GGanalysis 的层作用在**等待时间测度**上，每层只读取下游的 $f$，不共享可变对象；因此它的“顺序”只决定嵌套结构，不产生“同一对象被多次改写”的问题。

一句话：**O21 的顺序敏感性来自共享对象语义，不来自“机制有先后”这件事本身。** GGanalysis 提供了一个干净的对照：当机制之间没有共享可变对象时，顺序只决定层栈结构，只要结构对，结果就精确。这条对比建议写进 O21 的结题材料【推导】。

### 4.5 显式假设与隐式假设清单

| 假设 | 显式或隐式 | 依据 | 违反后果 |
|---|---|---|---|
| 抽卡过程满足马尔可夫性 | 显式 | `readme.md:69` | 层与层之间不能复用同一套状态 |
| 只能用四种抽卡层组合 | 显式 | `readme.md:71` | 奖池堆积、碎片兑换等不能表达 |
| 一抽最多获得一个道具 | 显式 | `arknights/gacha_model.py:5-11` | 一抽出两个道具时计数与等待时间不再一一对应 |
| 各游戏近似（4 星、5 星、井、类型保底） | 显式 | `genshin_impact/gacha_model.py:2-11`；`arknights/gacha_model.py:5-11, 204-216` | 只影响游戏模型层，不影响层机制 |
| 集齐层与 DP 层未充分测试 | 显式 | `gacha_layers.py:201, 240-241`；`basic_concepts.rst:101-103` | 只能当实验性功能 |
| 层间条件独立（命题 L1 的 A2） | 隐式 | 由 `_forward` 只读取下游 $f$、$c$ 的结构决定 | 类型与稀有度耦合时结果错误 |
| 每层成功后复位到规范态，且是参数默认值（A3） | 隐式 | `gacha_layers.py:19` 不向 `full` 分支传参 | 复位到非零计数或随机计数时结果错误 |
| 时间齐次，参数不随抽数、日历变化 | 隐式 | 所有层只有一张固定的 $O$ 或一张固定矩阵 | 周期核、版本切换、非平稳均不能表达 |
| 单池单链，无资源与池切换 | 隐式 | 模型类没有资源字段与池对象 | 跨池继承、预算、收入均不能表达 |
| overlay 分布支撑不含 0 | 隐式 | `distribution_1d.py:520-521` 跳过 $P(K=0)$ | 结果变成次概率测度 |
| 分布截断的尾部质量不传播、`exp`/`var` 是断言值 | 隐式 | `gacha_layers.py:106-107, 135-136`；`distribution_1d.py:384-397` | 无法从数组反推真实矩，误差无传播界 |
| 初始状态只能按单层合法计数传入 | 隐式 | `cut_dist`、`begin_pos` 的参数域 | 越界输入可能返回 `nan`（见 5.3） |

---

## 5. 精确性判定

### 5.1 数值核验【事实】

我在临时目录写了独立脚本，用**自己实现的联合链 DP、精确卷积、闭式子集链 DP** 作为参照，与仓库函数对照。参照实现不复用 GGanalysis 的层代码，只复用它的参数表。全部计算在 `%TEMP%\gg_verify\` 下完成，未写入项目工作区。

| 编号 | 被检验对象 | 精确参照 | 最大绝对差 | 备注 |
|---|---|---|---|---|
| A1 | `DualPityModel(PITY_5STAR,[0,.5,1])`，$k=1$，`item_pity=0`，`up_pity=0` | 状态 $(pity,guaranteed,count)$ 联合链 DP | $1.4\times10^{-17}$ | 两边概率和都是 1 |
| A2 | 同上，`item_pity=20` | 同上 | $1.4\times10^{-17}$ | 条件分支正确 |
| A3 | 同上，`up_pity=1` | 同上 | $0$（完全一致） | 大保底分支 |
| A4 | 同上，$k=2$ | 同上 | $5.3\times10^{-17}$ | |
| A5 | 同上，$k=3$ | 同上 | $5.3\times10^{-17}$ | |
| A6 | 同上，$k=3$，`item_pity=20`，`up_pity=1` | 同上 | $3.2\times10^{-17}$ | |
| B1 | `PityBernoulliModel(PITY_5STAR, 1/3)(1)` | 复合几何 $\sum_{n\ge1}p(1-p)^{n-1}y^{*n}$ | $4.3\times10^{-11}$ | 差异全在截断尾部 |
| B2 | 同上，`item_pity=10`，$p=0.5$ | 同上 | $2.5\times10^{-12}$ | |
| C1 | `BernoulliLayer(0.5)` 首层 | 解析期望方差 | `exp`/`var` 与数组一致 | 数组和 $1-10^{-12}$ |
| D1 | `multi_item_rarity(PITY_5STAR,1)` | 相位平稳初值精确计数分布 | $0$ | |
| D2 | `multi_item_rarity(PITY_5STAR,10)` | 同上 | $2.8\times10^{-17}$ | |
| D3 | 同上，改为冷启动 `pity=0` | 精确计数分布 | 最大偏差 $9.78\times10^{-2}$ | **接口未写此前提** |
| E1 | `CouponCollectorLayer(3)` | 子集链 DP | $1.2\times10^{-11}$ | |
| E2 | `CouponCollectorLayer(5)` | 子集链 DP | $1.5\times10^{-12}$ | |
| E3 | `CouponCollectorLayer(4)` 取 $k=2$ | 计数链 DP | $0$ | “任取 $k$ 种”语义 |
| F1 | `independent_item_num_dist`，$pull=1,9,30,100$ | 精确 $P(S_k\le pull)$ 差分 | $0$，$6.9\times10^{-18}$，$3.5\times10^{-18}$，$2.2\times10^{-16}$ | |
| G1 | `DualPityBernoulliModel(...,1/3)`，$k=1$ | 联合链 DP | $9.3\times10^{-13}$ | |
| G2 | 同上，$k=2$ | 联合链 DP | $7.1\times10^{-13}$ | |
| G3 | 同上，自洽性：`model(2)` 对 `model(1)*model(1)` | 卷积 | $8.7\times10^{-19}$ | |
| P1 | `PityCouponCollectorModel(PITY_5STAR,2)` | 集齐分布与抽数分布的随机和 | $5.2\times10^{-13}$ | 含频域除法分支 |
| P2 | 同上，`item_types=3` | 同上 | $1.1\times10^{-13}$ | |
| M1 | `PriorityPitySystem([PITY_5STAR], extra_state=0)` 平稳分布 | 90 状态链精确不变测度 | $0$ | |
| N1 | `p2dist`/`dist2p` 往返 | 解析 | $6.9\times10^{-18}$ | |

结论【推导】：**在 A1 到 A3 成立且截断充分的条件下，核心层的输出是精确的（浮点误差量级），不存在结构性近似。** 唯一例外是 `MarkovLayer` 的 `p_error` 截断与各 FFT 层的截断，它们是显式的、可由参数控制的近似。

### 5.2 精确算法清单【推导】

| 算法 | 精确性 | 条件 |
|---|---|---|
| `PityLayer` 的有限卷积递推 | 精确 | 输入分布与 `p2dist` 正确；`item_pity` 在定义域内 |
| `MarkovLayer` 的迭代吸收 | 精确到 `p_error`（默认 $10^{-8}$） | 吸收态 0 号、列随机、真实吸收时间有界或尾部可忽略 |
| `CouponCollectorLayer` 的闭式系数加 FFT | 精确到截断 | 等概率、目标为“任取 $k$ 种” |
| `BernoulliLayer` 的频域有理式 | 精确到截断 | 生成函数 $\sum p(1-p)^{k-1}F_f^k=pF_c/(1-(1-p)F_f)$ 在形式幂级数意义下恒等 |
| `CommonGachaModel` 的 $c*f^{*(n-1)}$ | 精确 | 命题 L1 的 A1 到 A3 |
| `multi_item_rarity` 的两阶段法 | 在相位平稳初值下精确 | 平稳初值分布取自 `PriorityPitySystem`，已验证与精确不变测度一致 |
| `independent_item_num_dist` 的迭代卷积 | 精确 | 等待时间独立同分布；截断在 `pull+1` 处对目标量无损 |
| `p2dist`/`dist2p`/`cdf2dist` 换算 | 精确 | 无零分母 |

### 5.3 近似、启发式与未验证清单【事实加推导】

**仓库自己标注的近似**（这些是模型层近似，不是层机制误差）：

1. 原神 4 星：只考虑不存在 5 星的情况，不考虑 4 星被 5 星挤到下一抽，也不考虑 UP 4 星可从常驻获得（`genshin_impact/gacha_model.py:2-5`），作者承认综合概率会略偏高。
2. 原神平稳机制（类型保底）未纳入（同文件 9 行；`docs/source/games/genshin_impact/gacha_models.rst:20`）。
3. 原神捕获明光：机制“还没有完全解析”，算出的抽数偏高（同文件 7 行），模型“不完全完善”（223 行），DP 里“估计值，是上限”（198 行）。
4. 明日方舟 5 星：用综合概率 0.08948 的伯努利模型近似，未考虑被 6 星挤掉（`arknights/gacha_model.py:36-43, 204-205`；`docs/source/games/arknights/index.rst:126-130`）。
5. 明日方舟 300 井未纳入：模型只支持一抽最多一个道具，第 300 抽同时出两个无法处理，作者建议“进行一次后处理”（`arknights/gacha_model.py:5-11`；`docs/source/games/arknights/index.rst:92`）。
6. 明日方舟类型硬保底来自玩家统计（`arknights/gacha_model.py:225` 引视频），“此抽卡机制尚未完全验证”（223 行）。
7. 定向选调只处理第一个目标（`arknights/gacha_model.py:216`）。
8. 绝区零模型“仅为根据游戏测试阶段推测”（`zenless_zone_zero/gacha_model.py:1-3`）。

**未证明的迭代法**（README.md:73 所指，`docs/source/start_using/stationary_distribution.rst:18-27` 明确叫“迭代方法”）：`multi_item_rarity`（`markov/markov_method_old.py:203-233`）。它的结构是：

$$
\hat p(k)=\sum_{j=0}^{n-1}\pi_j\sum_{t=k}^{n}P_j(T_k=t)\,P_0(\text{前 }n-t\text{ 抽无命中}),
$$

其中 $\pi$ 是垫抽计数的平稳分布（由 `PriorityPitySystem` 线性方程组给出，`markov_method_old.py:79-103`），$P_j(T_k=t)$ 是已知垫抽 $j$ 时第 $k$ 个道具在 $t$ 抽出现的概率，$P_0(\cdot)$ 是冷启动生存函数（`markov_method_old.py:210-217`）。**我的判定是：该式在“窗口起点服从平稳分布”的前提下精确**（D1、D2 验证），因为它是“第 $k$ 次到达时刻与之后 $n-t$ 抽无命中”的精确分解，用到了马尔可夫性和复位确定性。它**不**对“窗口起点为已知垫抽数”成立（D3）；偏差在 10 连抽时可到 0.098，远大于任何数值误差。

所以 README 的保留意见应被重构为两条可以形式化的断言【推导】：

- L3a：`multi_item_rarity` 的输出等于相位平稳初值下的有限时域计数分布。
- L3b：它不等于任意已知初始垫抽数下的计数分布；接口缺少 `item_pity` 参数，误用不会被拒绝。

**边界与实现缺陷**（我逐个实测，均为【事实】）：

| 位置 | 现象 | 触发条件 | 性质 |
|---|---|---|---|
| `distribution_1d.py:148-158` | `cut_dist(d, len(d)-1)` 产生 $0/0$，返回含 `nan` 的数组 | `item_pity` 等于硬保底抽数（如 90） | 边界未校验 |
| `gacha_layers.py:286-293` | `CouponCollectorLayer` 取 $k=1$ 且作为首层时抛 `TypeError: 'NoneType' object is not subscriptable` | 首层 + `target_types=1` | 分支把 `input[0]` 当已存在 |
| `genshin_impact/gacha_model.py:177-178` | `output_dist.__dist = output_dist.__dist[:max_dist_len]` 因名字改写实际访问的是 `_ClassicGenshinCommon5starInUPpoolLayer__dist`，该属性不存在，`__getattr__` 返回 `None`，于是截断触发时抛 `TypeError`；不触发时截断从未发生 | 分布长度超过 `max_dist_len` | 静默无效加潜在崩溃 |
| `genshin_impact/gacha_model.py:279-288` | `EpitomizedPathModel._get_multi_dist` 的循环上界写成 `range(1, item_num+1)`，返回长度为 `item_num+2`（我实测 `item_num=2` 返回 4 个分布） | `up_pity=1` 且 `multi_dist=True` | off by one |
| `distribution_1d.py:342-362` | 未知属性返回 `None`，`hasattr` 恒真 | 任意拼写错误 | 静默失败 |
| `distribution_1d.py:516-523` | 分布指数的幂运算丢弃 $P(K=0)$ 质量 | 指数分布支撑含 0 | 语义限制未声明 |

### 5.4 “有限支撑”闭包性反例【推导】

取 `PITY_5STAR`（硬保底 90，有限支撑）接一个 `BernoulliLayer(1/3)`。按作者自己的定义，前者是“简单保底抽卡模型”（`foundations.rst:16-20`），后者合成结果却有无界支撑：我实测 `PityBernoulliModel(PITY_5STAR, 1/3)(1)` 的数组长度为 3538，数组总和为 `0.99999999999857`，即约 $1.4\times10^{-12}$ 的尾部质量被丢弃；抽 2 个时长度 7075、尾部质量 $2.9\times10^{-12}$。**因此“简单保底抽卡模型”这一类在层组合下不封闭**，所有涉及伯努利层或集齐层的模型都必须带截断参数，其期望与方差是解析断言值，而不是数组的矩。这一点在文档中没有显式声明。

---

## 6. 映射到本项目理论体系

### 6.1 Gen 层：层可以写成核变换，也可以写成状态提升【推导】

**核变换读法**：一个层就是一个算子 $\Phi_O:\mathcal M\to\mathcal M$，它把“下游一个单位的等待时间分布”映成“上游一个单位的等待时间分布”。这是核（Markov kernel）在测度空间上的推前，只是状态空间被换成了“剩余等待时间”。因此

$$
\Phi_O = \text{吸收时间泛函}\circ\text{状态提升}.
$$

**状态提升读法**：层栈的真实对象是乘积状态 $\mathcal S_1\times\cdots\times\mathcal S_m$ 上的联合链，命题 L1 说明在 A1 到 A3 下，这个乘积链的边际可以用层分解精确计算，而不必显式构造乘积空间。**层框架的本质是“用条件独立性换取状态空间的可分解性”**，这与本项目 [01-生成层](../01-生成层.md) §1.3.2 的“低维充分状态”是同一件事的两种表述。

**与本项目核的对应**：GGanalysis 的链只保留本项目状态向量 $X_t=(R_t,H_t,Z_t,C_t)$ 中的 $Z_t$，且 $A_t$ 恒为“抽一次”，$E_t$ 为常数，$\tau$ 为 $k$ 次到达时刻。因此它是本项目 Gen 映射在参数子集上的一个截面：

$$
(\theta,\pi_{\text{draw}},k)\longmapsto P_{\theta,\pi_{\text{draw}},\tau=T^{(k)}} .
$$

**层代数能否写成组合律**：能，且有两个层次。等待时间层是单子 $(\mathcal M,\circledast,\delta_1)$ 的作用（命题 L2）；层栈是它的自由积 $\Phi_{O_m}\circ\cdots\circ\Phi_{O_1}$。这与本项目 P64 的保底算子复合（作用在单抽概率向量上）是**不同的两个代数**，不能混写在一个“层代数”标题下【推导】。

### 6.2 路径映射层：$F_T$、$F_G$ 与计数对偶【推导】

GGanalysis 的输出就是首达时间或 $k$ 次到达时间的**完整分布**，不是矩：

$$
T^{(k)}=\inf\{t:N_t\ge k\},\qquad N_t=\#\{\text{目标在 }1..t\text{ 出现}\},
$$

$k=1$ 时 $T^{(1)}=\inf\{t:\text{目标达成}\}$，正是本项目路径映射层的首达时间。取 $G=T^{(k)}$（或 $G=-T^{(k)}$ 统一方向），则 $F_G=F_{T^{(k)}}$，GGanalysis 直接给出 $F_G$，**绕过 Emp 层**。这在项目的主链路上是一个“跳过 $\hat Q_N$”的精确分支：它给的是 $Q$，不是 $\hat Q_N$。

第二个输出族是固定抽数的计数分布 $P(N_n=k)$。两者由点过程对偶连接：

$$
P(N_n\ge k)=P(T^{(k)}\le n)=F_{T^{(k)}}(n).
$$

因此 `model(...)` 的分布与 `multi_item_rarity` / `independent_item_num_dist` 的计数分布是同一对象的两个投影。本项目里“固定抽数成功率”类 GDR 用前者，“固定抽数收集数量”类 GDR 用后者，GGanalysis 两个都有【事实】。

映射的边界很明确【推导】：

- 对“目标达成时间”族（含分位数、$P(T\le n)$、期望抽数），GGanalysis 给出的是**精确 $Q$**，可作 oracle。
- 对需要路径细节的 GDR（资源效率、事件序列、池子成败、溢出、里程碑），它**没有对象可给**，因为它的表示里没有资源、没有事件、没有池。

用 O3 的语言说：GGanalysis 的表示 $(f,c)$（或数组本身）对“$k$ 次到达时间族”是充分的，对项目 21 个 GDR 族不充分。这是一个现成的“充分但不通用”的例子，可用于校准 O3 的判定式 $T(Q)=T'(\Phi_*P)$。

### 6.3 Emp/Approx 层：精确计算分支的适用边界【推导】

本项目 [03-推断层](../03-推断层.md) §3.2 已经把“精确计算：有限状态矩阵幂、线性方程、动态规划、生成函数”列为一个方法族，并给出选择原则“状态空间小、结构强时优先精确计算，蒙特卡洛只做验证”。GGanalysis 正是这一行的实例，因此它天然属于 **Approx 的确定性精确分支**，不属于“近似再现”。

适用边界可以写成一张判据表：

| 条件 | 本项目可表达 | GGanalysis 可计算 | 结论 |
|---|---|---|---|
| 单池、单稀有度链、时齐保底 | 是 | 是 | 精确对照可行 |
| 大小保底、定轨、类型保底 | 是 | 部分（类型保底为统计推断） | 仅原神/方舟已建模部分 |
| 多池、跨池继承 | 是 | 否（只能给初始计数） | 超出 |
| 资源、收入、价格 | 是 | 否 | 超出 |
| 日历、池窗口、版本 | 是 | 否 | 超出 |
| 策略、停止条件、预算 | 是 | 否 | 超出 |
| 里程碑、满赠、兑换 | 是 | 仅 CDF 后处理 | 超出 |
| 非平稳/周期核 | 是 | 否（只有 $L=1$） | 超出 |

**关键结论**：GGanalysis 覆盖的配置集合是项目配置集合的一个真子集，且这个子集里“机制是否被精确建模”仍取决于参数表是否正确。所以它能做的是**交叉验证与理论参照**，不能做“支持判定”。

### 6.4 缺口清单【推导】

本项目需要但 GGanalysis 完全不能表达的东西，至少六项：

1. **策略 $\pi$**：没有动作空间、没有预算、没有自适应停止、没有机会成本。唯一的“决策”是 `get_both_EP_weapon.py:9-11, 38-50` 里写死的定轨启发式，作者称“采用最优策略”但没有给最优性证明。
2. **资源 $R$ 与时钟 $C$**：抽数就是时间，没有价格、没有收入、没有资源到期。因此它无法回答“需要多少资源”，只能回答“需要多少抽”。
3. **外生过程 $E$ 与日历**：没有卡池窗口、没有版本切换、没有每日收入，因此没有非平稳、没有周期核。它的全部对象都是时齐链，正对应本项目周期 CLT 的 $L=1$ 退化情形。
4. **推断与 UQ**：没有抽样、没有置信区间、没有估计量、没有模型不确定性、没有真实数据接口。因此逆问题（D3）、决策（D5）与真实数据机制核验（D4 的一半）都没有对象可用，D2 到 D5 全部不可达。
5. **表示与压缩**：输出是整条 pmf 数组（内存 $O(\text{支撑})$），没有 `CompactResult` 式压缩，没有流式，没有 GDR 族。它在 O3 的谱系上处于“最充分但不紧凑”的一端。
6. **多保底组合语义**：`PriorityPitySystem` 只实现一种“高优先级清空低优先级”的规则（`markov_method_old.py:130-149` 的 `remove_pity`），与本项目 13 种保底行为、scope 关系、`depends_on` 生命周期完全不对应；它靠把联合状态显式乘积化来回避顺序问题，而不是给出顺序判据。

另外两项需要单独登记【待验证】：

- **满赠与里程碑的 CDF 手术**（`arknights_endfield/reward_calculation.py:30-58`）在确定性奖励位置下看起来是精确的（区间内用 $i-j$ 个道具的原始 CDF 替换），但 `apply_item_reward_with_distribution`（同文件 75-90 行）用“末尾值填充”外推，语义没有文档化，我没有构造出完整反例，也没有证明它对随机奖励成立。
- **垫抽损失定义**（`arknights_endfield/pity_padding_loss.py:33-40`）给出 $L=u_i+i-u$，这是本项目决策层可以直接借用的一个定义，但它只在时齐、单池、单目标下成立，且 $u_i$ 是按当前垫抽的条件期望。

### 6.5 与 O3、O21、周期 CLT 的关系【推导】

**O3（压缩充分性）**：GGanalysis 提供的是“精确但未压缩”的表示。用途有两个。第一，在可表达配置上给出 $F_{T^{(k)}}$ 的精确值，从而把项目 [03-推断层](../03-推断层.md) §3.1.3 的误差分解

$$
T(\hat Q_N)-T(Q)=\bigl(T(\hat Q_N)-T(\hat S_N)\bigr)+\bigl(T(\hat S_N)-T(Q)\bigr)
$$

中的第一项（表示误差）单独量出来：如果同一份 `CompactResult` 下，从压缩数据算出的 GDR 与精确 oracle 在置信带内，则无表示误差；否则可定位到具体字段缺失。第二，它本身是一个“对某族充分、对另一族不充分”的现成例子，可以检验 O3 的判定式是否过宽。

**O21（保底顺序与可交换性）**：见 4.4。GGanalysis 说明“机制有先后”本身不产生不可交换性，不可交换性来自多个算子作用在同一个可变对象上。这给 O21 提供了一个必要的区分维度：**共享对象语义 vs 算子时序语义**。建议把它作为一个反例类型写进 O21 的 13×13 矩阵说明里。

**周期 CLT**：GGanalysis 的链是时齐的（$K_t\equiv K$），它的平稳分布就是本项目 [周期保底链研究稿](周期保底链-遍历与CLT.md) §2 中 $L=1$ 时的周期不变族。它的 `multi_item_rarity` 与 `PriorityPitySystem` 正好是 $L=1$ 下的精确有限时域计数分布与相位平均命中率。因此它可以在两处服务周期 CLT：

1. 作为 $L=1$ 的**数值真值**，检验 CLT 的 $\sigma^2$ 公式与有限 $n$ 误差（研究稿 §8.4 指出有限视界下要用精确矩阵幂或块 bootstrap，GGanalysis 的有限时域分布正是精确矩阵幂的另一种算法）。
2. 作为 $L>1$ 的**对照基线**：对同一机制分别用周期核与时齐核计算，量化“平均核近似”的偏差，这正是研究稿 §8.3 的主张（平均核近似要按估计量逐项判断，相位内量必须用周期模型）。

---

## 7. 纳入建议

### 7.1 纳入形态【推导】

建议按“理论定义 + 受限 oracle”两条腿纳入，**不进入主概率管道**。

- **理论侧**：在 [01-生成层](../01-生成层.md) §1.4 增加一个小节“等待时间层与随机和算子”，内容只写命题 L1、L2 与 4.4 的对比。它为 P64 的“单抽分布代数”提供一个对偶对象，也为 O21 提供反例类型。不引入外部术语。
- **实现侧**：在开发侧（测试工具或 `tools/`）提供一个 `ExactOracle`，只在可表达配置上工作，默认拒绝其余配置。**不得**接入 `gacha_simulator/core` 的概率管道，不得作为“已支持”判定依据（本项目精确建模原则要求等价实现，oracle 不是实现）。
- **依赖侧**：GGanalysis 需要 `numpy` 与 `scipy`（`setup.py:10-12`），许可证为 MIT（`LICENSE`）。建议不把它加进主包依赖；若要用 FFT 层，用 `numpy.fft` 重写；需要 `scipy.signal.convolve` 与稀疏矩阵的部分，作为开发可选依赖（`.[dev]` 的 extra）处理。

### 7.2 接口设计【推导】

```
ExactOracleSpec:
  layers: [LayerSpec]        # 从细到粗，顺序即语义（命题 L2 非交换）
  init:   InitCounters       # 每层起点，对应 item_pity/up_pity/fate_point/begin_pos
  query:  PassageCount(k) | HorizonCount(n) | CdfAt(t)
  numeric:{e_error, max_len}
LayerSpec = Pity(table) | Bernoulli(p) | Markov(matrix, absorbing_state)
          | CouponCollector(m, k) | GivenPmf(pmf, min_support)
ExactOracleResult:
  pmf                # 只在前 support_len 项上有效
  support_len
  tail_mass          # 必须显式返回，且参与比较前要 < 1e-10
  p_sum
  assumptions: [A1, A2, A3 的实际取值标签]
  provenance: {repo, commit, layer_order}
```

拒绝规则（必须硬失败，不得静默近似）：

1. 任一配置含资源、价格、收入、池窗口、日历、策略、停止条件、多池继承。
2. 任一层的 $O$ 支撑含 0（违反 `**` 的语义，见 2.2）。
3. `item_pity` 超出定义域（含 `item_pity == 硬保底抽数` 的 NaN 边界，见 5.3）。
4. 使用 `DynamicProgrammingLayer` 或仓库中标注近似/未验证的游戏模型。
5. 请求 `multi_dist` 且层栈含 `EpitomizedPathModel` 路径（off by one）。

### 7.3 可以覆盖的片段【推导】

- 目标：$k$ 次到达时间分布（$k\ge1$）、固定抽数计数分布、分位数、$P(T\le t)$。
- 机制：单池、单稀有度链或“稀有度链 + 类型链”两层、时齐、规范复位。
- 参数：任意有限支撑保底表；伯努利/几何类型核；有限状态吸收链；等概率集齐。
- 初值：任意合法初始计数（含大保底、命定值、垫抽）。

### 7.4 不能直接纳入的部分与原因【推导】

| 内容 | 原因 |
|---|---|
| 游戏参数表与游戏模型 | 混入未公开机制、统计推断与作者自认的近似（5.3 节 1 至 8 条），不能作为机制依据 |
| `multi_item_rarity` 的接口 | 缺少“初值”参数，默认平稳相位，误用即静默给错值（D3） |
| `DynamicProgrammingLayer` | 作者标注不可用，无参数协议 |
| `GeneralCouponCollection` | 硬编码“种类数小于 16”（`markov/coupon_collection.py:14-16`），且 `get_expectation` 是递归缓存，状态数指数增长 |
| 满赠/里程碑 CDF 手术 | 语义未文档化，只对确定性奖励位置可解释 |
| `ScoredItem` 近似工具 | 另一条产品线（词条模型近似），与抽卡层无关，且作者声明接口可能大改（`readme.md:5`） |
| 任何“策略”结论 | 代码中没有策略对象，只有写死的启发式 |

### 7.5 需要形式化的命题【推导】

- **L1（精确性）**：A1 到 A3 成立时，层分解等于乘积链的 $n$ 次到达时间分布。证明路线：强马尔可夫性加条件独立分解。本文只给了证明草图，需补完整。
- **L2（层代数）**：$(\mathcal M,\circledast,\delta_1)$ 是单子，$\Phi$ 是单子同态，$\circledast$ 非交换。反例已给出。
- **L3（相位平稳边界）**：`multi_item_rarity` 的精确性与失效边界。已用数值确认，需补证明（平稳初值下的分解是显然的，关键是证明 $P_j(T_k=t)$ 与 $P_0$ 的组合确实是精确的）。
- **L4（截断误差不传播）**：FFT 层的误差检验只约束均值相对误差（`gacha_layers.py:101-104, 131-137`），不约束总变差距离，层组合后也没有误差传播界。**这是一个可以直接写进项目近似登记表的结论**：不能声称“e_error=1e-8 就保证 1e-8 的分布误差”。
- **L5（表示一致性）**：`FiniteDist` 的（数组，exp，var）三元组需要一条不变式，至少要求“若 `exp` 被断言，则必须同时断言截断位置与尾质量”。
- **L6（计数对偶）**：$P(N_n\ge k)=F_{T^{(k)}}(n)$。平凡但值得写成桥接引理，因为项目两种 GDR 分别用两边。

### 7.6 与项目模拟器的交叉验证方案【推导】

1. **选三个可表达配置**：(a) 单池单条 hard 保底（阈值 90，硬保底 90）；(b) 单池大小保底（稀有度链 + `[0,0.5,1]` 类型链）；(c) 保底加伯努利类型（`PityBernoulliModel` 同构配置）。配置要求：无资源收入、无外生事件、无多池、停条件为“获得 $k$ 个目标”。
2. **三方差值对齐**：GGanalysis oracle 的 $F_{T^{(k)}}$、项目 `PityEngine` 在小状态下的精确矩阵幂、项目模拟器 $N$ 条路径的经验 CDF。前两者比最大绝对差与总变差；第三者用 KS 统计量与同时带。这一步同时充当 P68 独立参考实现的第一个用例。
3. **误差分解**：用 oracle 精确值计算项目 GDR（成功率、分位数、期望抽数），与 `CompactResult` 估量比较，量化 $T(\hat Q_N)-T(Q)$ 中的抽样误差与表示误差，直接服务 O3。
4. **反例回归**：把 5.3 节的六个边界（NaN、`k=1` 崩溃、截断失效、`multi_dist` 长度、`__getattr__` 返回 `None`、`**` 丢质量）写成 oracle 接口的拒绝用例测试，确保 oracle 不把这些缺陷带进项目。
5. **容差规范**：比较 pmf 用最大绝对差与总变差，不用位级一致；每次比较必须记录 `support_len` 与 `tail_mass`；`tail_mass` 大于阈值时拒绝比较而不是四舍五入。

---

## 8. 结论

**能纳入，但定位必须收窄。** GGanalysis 的价值不在“它算了很多游戏”，而在它把“抽卡层”这件事写成了一套可以离散化的等待时间代数，并且这套代数在有限状态、时齐、条件独立的假设下是精确的，我做了二十余组独立数值对照，误差在浮点量级。它可以直接回答本项目的一个问题：“在机制被精确建模的简单配置上，正确的分布长什么样”，因此可以作为 P68 独立参考实现与 O3 误差分解的参照工具。

它的边界同样清楚：没有策略、没有资源、没有日历、没有非平稳、没有推断、没有压缩。它对本项目的 D2 至 D5 不提供任何方法，对 O21 只提供一个对照结论，对周期 CLT 只提供 $L=1$ 的退化基准。

**因此建议的落点是：理论侧增加一节“等待时间层代数”（引用命题 L1、L2、L3），实现侧增加一个默认拒绝不可表达配置的受限 oracle，游戏模型与近似参数一律不纳入。** 这与本项目精确建模原则一致：oracle 用于验证，不用于冒充已支持。

---

## 附录 A 核验清单

以下步骤可让读者独立核对本文的关键断言。

1. **版本与范围**：`git -C %TEMP%\GGanalysis-src log -1 --format="%H %ad"` 应得 `2c88eab...`（2026-01-30）；`setup.py:9` 读 `VERSION = '0.5.0'`；`Get-ChildItem -Recurse` 应确认无测试目录。
2. **层接口**：打开 `GGanalysis/gacha_layers.py:17-23`，确认 `__call__` 返回二元组且 `full_mode` 与 `conditional` 分支的差别只在首项用哪个分布。
3. **组合语义**：`basic_models.py:52-57` 的 `c * f**(n-1)`；`distribution_1d.py:440-452` 的卷积；`distribution_1d.py:516-523` 的分布指数幂。
4. **精确性数值**：复现第 5.1 节 A1 与 D2 两行即可（前者用 90 状态 $(pity,guaranteed,count)$ 链，后者用 `PriorityPitySystem` 平稳分布）。脚本在 `%TEMP%\gg_verify\`，是对照用的独立实现，不复用层代码。
5. **未证明的迭代法**：`readme.md:73`、`docs/source/start_using/stationary_distribution.rst:18-27`、`markov/markov_method_old.py:203-233` 三处互相印证。D3 行的冷启动反例是本文的判定依据。
6. **近似清单**：逐条对照 5.3 节给出的文件行号，确认它们是作者自述的近似，不是本文推断。
7. **边界缺陷**：`distribution_1d.py:148-158`、`gacha_layers.py:286-293`、`genshin_impact/gacha_model.py:177-178` 与 `:279-288` 四处可直接按本文给出的触发条件复现。

## 附录 B 关键引用索引

| 论点 | 源码位置 |
|---|---|
| 次概率测度表示 | `distribution_1d.py:267-531` |
| 卷积、加法、幂 | `distribution_1d.py:432-524` |
| 惰性属性与 NaN 策略 | `distribution_1d.py:342-362, 384-397` |
| 条件化 | `distribution_1d.py:148-158` |
| 层基类与二元组接口 | `gacha_layers.py:10-25` |
| 保底层 | `gacha_layers.py:27-72` |
| 伯努利层与频域有理式 | `gacha_layers.py:74-143` |
| 马尔可夫层 | `gacha_layers.py:145-197` |
| 集齐层 | `gacha_layers.py:238-389` |
| DP 层不可用 | `gacha_layers.py:199-236` |
| 模型层组合 | `basic_models.py:41-70` |
| 马尔可夫工具 | `markov/{state_space,transition,builder,analysis}.py` |
| 平稳分布与优先级保底 | `markov/markov_method_old.py:47-201` |
| 未证明的计数方法 | `markov/markov_method_old.py:203-233` |
| 原神模型与近似 | `games/genshin_impact/gacha_model.py:1-11, 197-251, 253-295` |
| 明日方舟模型与近似 | `games/arknights/gacha_model.py:5-11, 31-43, 71-125, 149-201, 216, 223-231` |
| 满赠与垫抽损失 | `games/arknights_endfield/{reward_calculation,pity_padding_loss}.py` |
| 作者自述的适用范围 | `readme.md:69-73`；`docs/source/start_using/{basic_concepts,custom_gacha_model,stationary_distribution}.rst` |
| 简单保底模型定义 | `docs/source/introduction_to_gacha/foundations.rst:4-48` |
