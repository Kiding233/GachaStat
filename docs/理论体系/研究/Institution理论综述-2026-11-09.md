> 状态：研究综述 v0.1；作者：子代理；日期：2026-11-09。

# Institution 理论综述：Goguen-Burstall 抽象模型论及其对抽卡模拟元层的适用性

> 定位：为抽卡模拟与分析项目的元理论层提供外部框架评估。本文只做文献综述与适用性判断，不修改项目代码，不替代项目自身的概率与统计理论。
> 标记：【事实】可在所引来源中核对；【判断】本文评估；【待验证】本次检索尚无充分证据。

## 导读

【判断】一句话结论：institution 理论值得作为“薄词汇层”借用，不值得作为“大一统元理论”整套引入。

最值得借的五个概念是签名、句子、模型、满足、签名态射与模型归约。最该警惕的三个风险是过度抽象、概率语义错位、术语混淆。译名建议是保留英文 institution，不用“机构理论”。

---

## 1. 中文译名问题

### 1.1 中文计算机文献怎么处理 Institution

【事实】应明生（1996）在《软件学报》的论文标题是“Institution 中合并理论的初始与终结语义”，正文直接把 institution 作为英文术语使用，关键词为“程序系统、程序语言、模型论、范畴论”（应明生, 1996）。

【事实】刘富春（1998）在《广东工业大学学报》的论文标题是“Institution 中理论与模型的闭包定理”，关键词为“程序规范说明、抽象模型论、范畴论”；正文第一句写“Goguen 和 Burstall 建立了一种适应于程序规范说明的抽象模型论-Institution”（刘富春, 1998）。

【判断】在本次检索到的中文计算机文献中，常见处理是保留英文 “Institution”，并用“抽象模型论”作解释性同位语；没有看到把 institution 固定译作“机构”的计算机文献。

### 1.2 “机构理论”是不是标准术语

【判断】不是。“机构理论”在中文里首先指向社会科学中的 institutional theory。台湾文献常译“機構理論”，大陆文献通常译“制度理论”。

【事实】台湾中央大学 2015 年一篇硕士论文以“建構學派與機構理論的觀點探討資訊科技介入的組織改變”为题，讨论的是组织管理意义上的 institutional theory（張耿郡, 2015）。

【事实】大陆出版的 Peters 著作中译本名为《政治科学中的制度理论：新制度主义》，对应 Institutional theory in political science（书目信息见 Peters, n.d.）。

【判断】因此，“机构理论”在中文读者那里很容易被理解为组织理论或制度理论，而不是 Goguen-Burstall 的数学框架。

### 1.3 为什么“机构”不合适

【事实】Diaconescu（2012, p. 2）转述 Goguen 的解释：institution 这个名字是半开玩笑的。当时计算机科学家围绕自己的逻辑系统建立社会性的“机构”，办会议、建工具、形成共同体，于是用了 institution 这个词。

【判断】这个命名故事说明 institution 在这里没有日常语义上的严格对应。用“机构”翻译，会把一个数学结构误读为组织实体；用“制度”翻译，会把满足条件误读为规则体系。两者都不如保留英文。

【判断】术语翻译的首要考虑是读者的误解成本，不是词源趣味。

### 1.4 “抽象模型论”也不理想

【事实】中文逻辑学中的“抽象模型论”通常指 Barwise 传统的 abstract model theory，研究一阶逻辑的扩张、广义量词、Lindström 型定理（Väänänen, 2004）。

【事实】Goguen 与 Burstall（1992）的标题用了 “Abstract Model Theory”，但他们的 institution 理论把 signature、sentence、model、satisfaction 全部范畴化。Diaconescu（2012, p. 3）说，Barwise 传统只关心经典逻辑的扩张，是“半抽象”，institution 理论才是“完全抽象”。

【判断】因此，把 institution 直接叫“抽象模型论”，会与 Barwise 传统混淆；如果非要用，必须写“Goguen-Burstall 意义的抽象模型论”，不能单独简写。

### 1.5 建议写法

【判断】建议如下：

1. 首见写：`institution（Goguen-Burstall 意义，中文文献多保留英文；可释作“面向规范与程序的抽象模型论框架”）`。
2. 后文写：`institution` 或 `institution 理论`，不要写“机构理论”。
3. 如果必须用中文，写“institution 理论（抽象模型论框架）”，不要单独写“抽象模型论”。
4. 项目文档统一使用小写 `institution`；标题中可写“Institution 理论”作为专名。
5. 不要造“机构态射”“机构函子”等中文派生词；用“institution 态射”“institution 函子”，首次出现加英文。

### 1.6 术语对照

| 英文 | 建议中文 | 说明 |
|---|---|---|
| signature | 签名 | 也可译“基调”，本文统一“签名” |
| signature morphism | 签名态射 | 不写“签名映射”，以保持范畴语义 |
| sentence | 句子 | 不写“公式”，因为句子不一定是公式 |
| model | 模型 | 与统计模型区分；必要时写“institution 模型” |
| satisfaction | 满足 | 关系读作“满足” |
| satisfaction condition | 满足条件 | 统一写全称 |
| model reduct | 模型归约 | 沿签名态射忘记结构 |
| theory | 理论 | 理论表示是（签名，句子集） |
| institution morphism | institution 态射 | 首次出现加英文 |
| comorphism | 余态射（comorphism） | 首次出现加英文 |
| parameterized specification | 参数化规范 | 不写“泛型规范” |
| pushout / pullback | 推出 / 拉回 | 范畴论标准译名 |
| colimit / limit | 余极限 / 极限 | 范畴论标准译名 |
| free model | 自由模型 | 伴随函子的单位给出的模型 |

---

## 2. 历史与动机

### 2.1 代数规范的背景

【事实】20 世纪 70 年代末到 80 年代初，代数规范领域出现了一批用方程和代数结构描述软件模块的语言与方法，包括 Clear、OBJ、ASL、ACT ONE 等。Clear 提供了理论组合操作，例如并、翻译、导出、丰富和参数化规范（Burstall & Goguen, 1980; Sannella & Tarlecki, 1988）。

【事实】Burstall 与 Goguen（1977）在 IJCAI 的论文“Putting theories together to make specifications”中提出用结构化方式描述理论；1980 年的 Clear 语义论文把这一想法系统化。

【判断】institution 理论不是从纯逻辑内部长出来的，而是从“如何把多个理论组合成一个大规范”这个软件工程问题中长出来的。这一点对项目很重要：它天生关心组合、参数化、切片，而不是概率分布的解析性质。

### 2.2 时间线

| 年份 | 事件 | 来源 |
|---|---|---|
| 1977 | Burstall 与 Goguen 发表“Putting theories together to make specifications”，IJCAI，第 1045-1058 页 | Burstall & Goguen, 1977 |
| 1980 | Burstall 与 Goguen 发表“The semantics of Clear, a specification language”，LNCS 86，第 292-332 页 | Burstall & Goguen, 1980 |
| 1983/1984 | Goguen 与 Burstall 在 CMU 的 Logics of Programs 工作坊提出“Introducing institutions”，LNCS 164，第 221-256 页 | Goguen & Burstall, 1984 |
| 1986 | Goguen 与 Burstall 发表“A study in the foundations of programming methodology: Specifications, institutions, charters and parchments”，LNCS 240，第 313-333 页 | Goguen & Burstall, 1986 |
| 1988 | Sannella 与 Tarlecki 发表“Specifications in an arbitrary institution”，Information and Computation 76(2-3)，第 165-210 页 | Sannella & Tarlecki, 1988 |
| 1992 | Goguen 与 Burstall 在 Journal of the ACM 39(1) 发表“Institutions: Abstract model theory for specification and programming”，第 95-146 页 | Goguen & Burstall, 1992 |
| 2002 | Goguen 与 Roşu 发表“Institution morphisms”；Diaconescu 发表“Grothendieck institutions” | Goguen & Roşu, 2002; Diaconescu, 2002 |
| 2005 | Mossakowski、Goguen、Diaconescu、Tarlecki 发表“What is a logic?” | Mossakowski et al., 2005 |
| 2012 | Sannella 与 Tarlecki 出版专著；Diaconescu 发表三十年综述 | Sannella & Tarlecki, 2012; Diaconescu, 2012 |

### 2.3 动机

【事实】Goguen 与 Burstall（1992）在论文提要中写：计算科学中使用的逻辑系统出现了“population explosion”，institution 概念用来形式化“逻辑系统”这个非形式概念；主要要求是模型与句子之间的满足关系在记号变化下保持一致；institution 使人在处理“大粒度”语言结构时可以抽象掉具体语法与语义细节。

【事实】Diaconescu（2012, p. 3）说，institution 概念的诞生是对当时规范理论与实践中的逻辑系统爆炸的回应；人们感到许多理论发展甚至实现细节其实独立于具体逻辑系统，因此可以在完全一般的层面上发展结构化规范。

【判断】核心动机不是“为所有逻辑建立统一本体”，而是“让结构化规范的语言特征可以跨逻辑复用”。这决定了 institution 理论的强项在组合与翻译，而不在概率与统计。

### 2.4 关于“1986/1992”的更正

【事实】通常被认为是首次系统提出 institution 概念的公开文献，是 1984 年 LNCS 164 的“Introducing institutions”，对应 1983 年 6 月在 CMU 举行的工作坊；1986 年 LNCS 240 的“A study in the foundations of programming methodology”是后续发展，不是首次提出（Goguen & Burstall, 1984, 1986）。

【事实】Diaconescu（2012, p. 1）说，1984 年那篇论文最初把这一概念称为“language”，institution 这个名字是后来才固定下来的。这也解释了为什么早期文献里 “language” 与 “institution” 会交替出现。

【事实】Diaconescu（2012, p. 3）说，Journal of the ACM 花了 9 年才发表这篇论文；学术界常把 1992 年的 JACM 论文当作 seminal paper，但首次发表是 1984 年。

【判断】任务背景中的“1986/1992”应改为“1984/1992”。1986 年那篇重要，但不是起点。

### 2.5 名称的故事

【事实】Diaconescu（2012, p. 2）记载，Goguen 在牛津的咖啡馆里解释过这个名字：当时计算机科学家对自己的逻辑系统投入很深，围绕它建工具、办会议、形成共同体，所以叫 institution，半开玩笑，半是实情。

【判断】这个故事对翻译有直接含义：institution 的日常义与数学义之间没有严格对应，强行意译会制造错误的联想。保留英文，加一句解释，是成本最低的做法。

---

## 3. 核心定义

本节按“先定义符号，再使用符号”的顺序展开。定义采用集合与范畴混合的写法，与 CASL 语义文档和 Mossakowski 等人的表述一致（CoFI, 2002; Mossakowski et al., 2005）。

### 3.1 签名范畴

一个 institution 首先有一个范畴 $\mathbf{Sign}$，称为签名范畴。

- $\mathbf{Sign}$ 的对象称为签名，记作 $\Sigma, \Sigma', \Sigma_i$。
- $\mathbf{Sign}$ 的态射称为签名态射，记作 $\sigma: \Sigma \to \Sigma'$。

【判断】把签名放进范畴，而不是放进集合，是为了让“改名、扩充、包含、翻译”这些操作可以复合，并且让句子与模型的翻译沿这些操作保持一致。签名态射可以理解为“词汇表之间的翻译”。

### 3.2 句子函子

句子由函子
$$
\mathrm{Sen}: \mathbf{Sign} \to \mathbf{Set}
$$
给出。

- 对每个签名 $\Sigma$，$\mathrm{Sen}(\Sigma)$ 是一个集合，其元素称为 $\Sigma$-句子。
- 对每个签名态射 $\sigma: \Sigma \to \Sigma'$，$\mathrm{Sen}(\sigma): \mathrm{Sen}(\Sigma) \to \mathrm{Sen}(\Sigma')$ 是一个函数，称为句子翻译。
- 对 $\varphi \in \mathrm{Sen}(\Sigma)$，通常把 $\mathrm{Sen}(\sigma)(\varphi)$ 简写为 $\sigma(\varphi)$。

### 3.3 模型函子

模型由反变函子
$$
\mathrm{Mod}: \mathbf{Sign}^{\mathrm{op}} \to \mathbf{Cat}
$$
给出。

- 对每个签名 $\Sigma$，$\mathrm{Mod}(\Sigma)$ 是一个范畴，其对象称为 $\Sigma$-模型，其态射称为 $\Sigma$-模型态射。
- 对每个签名态射 $\sigma: \Sigma \to \Sigma'$，$\mathrm{Mod}(\sigma): \mathrm{Mod}(\Sigma') \to \mathrm{Mod}(\Sigma)$ 是一个函子，称为模型归约。
- 对 $M' \in |\mathrm{Mod}(\Sigma')|$，通常把 $\mathrm{Mod}(\sigma)(M')$ 简写为 $M'|_\sigma$，称为 $M'$ 沿 $\sigma$ 的归约；反过来，$M'$ 称为 $M'|_\sigma$ 沿 $\sigma$ 的扩张。

【判断】反变是关键。签名态射向前翻译句子，模型归约向后忘记结构。例如，给签名增加一个新的保底规则，句子可以继续用新符号书写；而一个带新规则的模型，沿扩充态射归约后，得到的是去掉新规则的旧签名模型。

### 3.4 满足关系

对每个签名 $\Sigma$，有一个满足关系
$$
\models_\Sigma \subseteq |\mathrm{Mod}(\Sigma)| \times \mathrm{Sen}(\Sigma).
$$
对 $M \in |\mathrm{Mod}(\Sigma)|$ 与 $\varphi \in \mathrm{Sen}(\Sigma)$，写 $M \models_\Sigma \varphi$ 表示 $M$ 满足 $\varphi$。对句子集 $E \subseteq \mathrm{Sen}(\Sigma)$，写 $M \models_\Sigma E$ 表示 $M$ 满足 $E$ 中每个句子。

### 3.5 满足条件

institution 的定义中，最核心的要求是下面的满足条件。对每个签名态射 $\sigma: \Sigma \to \Sigma'$，每个 $\Sigma$-句子 $\varphi$，每个 $\Sigma'$-模型 $M'$，都有
$$
M' \models_{\Sigma'} \sigma(\varphi)
\quad \Longleftrightarrow \quad
M'|_\sigma \models_{\Sigma} \varphi.
$$

【事实】这个条件就是 CASL 语义文档中的 satisfaction condition，也被称为“真理在记号变化下的不变性”（CoFI, 2002, p. 9; Goguen & Burstall, 1992）。

【判断】满足条件可以读成一句工程规则：先翻译句子再验证，和先归约模型再验证，结果必须相同。它是整个框架里最值得项目借用的一条设计约束，因为它直接约束改名、投影、切片这些操作不能改变语义。

### 3.6 理论表示

给定签名 $\Sigma$，一个 $\Sigma$-理论表示是一个二元组
$$
T = (\Sigma, E),
$$
其中 $E \subseteq \mathrm{Sen}(\Sigma)$ 是一个句子集，称为公理集。

理论表示 $T$ 的模型类定义为
$$
\mathrm{Mod}(T)
=
\{ M \in |\mathrm{Mod}(\Sigma)| : M \models_\Sigma E \}.
$$

理论表示不要求公理集对语义后承封闭。把 $E$ 的语义闭包记为
$$
E^\bullet
=
\{ \varphi \in \mathrm{Sen}(\Sigma) : E \models_\Sigma \varphi \},
$$
其中 $E \models_\Sigma \varphi$ 表示每个满足 $E$ 的 $\Sigma$-模型都满足 $\varphi$。称 $E^\bullet$ 为 $E$ 的闭包。若 $E = E^\bullet$，称 $E$ 是闭理论。

### 3.7 理论范畴与理论态射

理论表示作为对象，理论态射作为态射，构成理论范畴 $\mathbf{Th}$。

给定 $T = (\Sigma, E)$ 与 $T' = (\Sigma', E')$，一个理论态射
$$
\sigma: T \to T'
$$
是一个签名态射 $\sigma: \Sigma \to \Sigma'$，使得
$$
\sigma(E) \subseteq (E')^\bullet,
$$
其中 $\sigma(E) = \{ \sigma(\varphi) : \varphi \in E \}$。

此时模型归约 $\mathrm{Mod}(\sigma)$ 限制为函子
$$
\mathrm{Mod}(\sigma): \mathrm{Mod}(T') \to \mathrm{Mod}(T).
$$
也就是说，$T'$ 的模型归约到 $\Sigma$ 后，仍然是 $T$ 的模型。

### 3.8 模型类与伽罗瓦连接

给定签名 $\Sigma$，一个 $\Sigma$-模型类是任意子类
$$
V \subseteq |\mathrm{Mod}(\Sigma)|.
$$
对模型类 $V$，定义
$$
V^\bullet
=
\{ \varphi \in \mathrm{Sen}(\Sigma) : \forall M \in V,\ M \models_\Sigma \varphi \}.
$$
也就是说，$V^\bullet$ 是所有在 $V$ 中每个模型上都成立的句子。

理论集与模型类之间存在伽罗瓦连接：
$$
E \subseteq V^\bullet
\quad \Longleftrightarrow \quad
V \subseteq \mathrm{Mod}(\Sigma, E).
$$
因此，$E^{\bullet\bullet}$ 与 $V^{\bullet\bullet}$ 分别给出理论侧与模型侧的闭包。一个模型类 $V$ 是可公理化的，当且仅当存在 $E$ 使得 $V = \mathrm{Mod}(\Sigma, E)$。

【判断】这套“理论侧闭包、模型侧闭包”的语言，对项目最直接的用处是把“约束集”和“满足约束的配置类”放在同一个对偶框架里。它不要求约束是概率陈述，只要求有一个布尔满足关系。

### 3.9 符号表

| 符号 | 含义 |
|---|---|
| $\mathbf{Sign}$ | 签名范畴 |
| $\Sigma, \Sigma'$ | 签名 |
| $\sigma: \Sigma \to \Sigma'$ | 签名态射 |
| $\mathrm{Sen}$ | 句子函子 |
| $\mathrm{Sen}(\Sigma)$ | $\Sigma$-句子集 |
| $\sigma(\varphi)$ | 句子翻译 |
| $\mathrm{Mod}$ | 模型函子 |
| $\mathrm{Mod}(\Sigma)$ | $\Sigma$-模型范畴 |
| $M'\vert_\sigma$ | 模型归约 |
| $\models_\Sigma$ | 满足关系 |
| $(\Sigma, E)$ | 理论表示 |
| $\mathrm{Mod}(T)$ | 理论 $T$ 的模型类 |
| $E^\bullet$ | 理论闭包 |
| $V^\bullet$ | 模型类的句子闭包 |
| $\mathbf{Th}$ | 理论范畴 |

---

## 4. 关键构造

### 4.1 institution 态射

给定两个 institution $\mathcal{I}$ 与 $\mathcal{J}$，一个 institution 态射
$$
(\Phi, \alpha, \beta): \mathcal{I} \to \mathcal{J}
$$
由以下三部分组成：

1. 一个函子 $\Phi: \mathbf{Sign}_{\mathcal{I}} \to \mathbf{Sign}_{\mathcal{J}}$；
2. 一个自然变换 $\alpha: \mathrm{Sen}_{\mathcal{J}} \circ \Phi \Rightarrow \mathrm{Sen}_{\mathcal{I}}$；
3. 一个自然变换 $\beta: \mathrm{Mod}_{\mathcal{I}} \Rightarrow \mathrm{Mod}_{\mathcal{J}} \circ \Phi^{\mathrm{op}}$。

对每个 $\mathcal{I}$-签名 $\Sigma$，每个 $\Sigma$-模型 $M$，每个 $\Phi(\Sigma)$-句子 $\psi$，要求
$$
M \models^{\mathcal{I}}_\Sigma \alpha_\Sigma(\psi)
\quad \Longleftrightarrow \quad
\beta_\Sigma(M) \models^{\mathcal{J}}_{\Phi(\Sigma)} \psi.
$$

【判断】institution 态射适合表达“遗忘”关系：从结构更丰富的 institution 到结构更简单的 institution。Goguen 的专题页给出的典型例子是从 Horn 子句逻辑到一阶逻辑的包含态射（Goguen, n.d.）。

### 4.2 comorphism

给定两个 institution $\mathcal{I}$ 与 $\mathcal{J}$，一个 institution 余态射
$$
(\Phi, \alpha, \beta): \mathcal{I} \to \mathcal{J}
$$
由以下三部分组成：

1. 一个函子 $\Phi: \mathbf{Sign}_{\mathcal{I}} \to \mathbf{Sign}_{\mathcal{J}}$；
2. 一个自然变换 $\alpha: \mathrm{Sen}_{\mathcal{I}} \Rightarrow \mathrm{Sen}_{\mathcal{J}} \circ \Phi$；
3. 一个自然变换 $\beta: \mathrm{Mod}_{\mathcal{J}} \circ \Phi^{\mathrm{op}} \Rightarrow \mathrm{Mod}_{\mathcal{I}}$。

对每个 $\mathcal{I}$-签名 $\Sigma$，每个 $\mathcal{J}$-模型 $M' \in |\mathrm{Mod}_{\mathcal{J}}(\Phi(\Sigma))|$，每个 $\mathcal{I}$-句子 $\varphi$，要求
$$
M' \models^{\mathcal{J}}_{\Phi(\Sigma)} \alpha_\Sigma(\varphi)
\quad \Longleftrightarrow \quad
\beta_\Sigma(M') \models^{\mathcal{I}}_\Sigma \varphi.
$$

【判断】comorphism 适合表达“翻译”：把较简单的逻辑嵌入较丰富的逻辑，或者把较复杂的逻辑编码进较简单的逻辑。Diaconescu（2012, pp. 4-5）把两者的分工概括为：态射通常表达从复杂到简单的遗忘关系，余态射通常表达从简单到复杂的嵌入，或借助简单逻辑的理论编码复杂逻辑。

【待验证】institution 态射与余态射在什么条件下互相唯一确定，取决于签名范畴之间的伴随关系。Diaconescu（2012, p. 5）提到这一点并引用了相关文献，但本文没有逐条核对那个一般性定理的证明。

### 4.3 Grothendieck institution

【事实】Grothendieck institution 是把一个由 institution 组成的图“压平”成单个 institution 的构造，用于多逻辑、异构规范的语义（Diaconescu, 2002; Diaconescu, 2012, p. 6）。

【判断】直观地说，索引范畴的每个对象 $i$ 对应一个局部 institution $\mathcal{I}^i$，每个索引态射 $i \to j$ 对应一个 institution 余态射；Grothendieck 构造把所有局部签名配成对 $(i, \Sigma)$，把所有局部句子与模型按纤维放进去，从而得到一个统一的签名范畴与满足关系。

【待验证】具体的签名态射配对方式、修饰（modification）与一致性条件，本文只核对了论文提要和综述性说明，没有逐页核对 Diaconescu（2002）的完整定义。项目如果只处理单一逻辑，不需要用到这个构造。

### 4.4 结构化规范

Sannella 与 Tarlecki（1988）在任意 institution 上定义了一组规范构造操作。核心操作如下。

**基本规范。** 给定签名 $\Sigma$ 与句子集 $E$，基本规范 $(\Sigma, E)$ 的语义是
$$
\mathrm{Mod}[(\Sigma, E)]
=
\{ M \in |\mathrm{Mod}(\Sigma)| : M \models_\Sigma E \}.
$$

**并。** 对同一签名 $\Sigma$ 上的一族规范 $\{SP_i\}_{i \in I}$，
$$
\mathrm{Mod}\left[\bigcup_{i \in I} SP_i\right]
=
\bigcap_{i \in I} \mathrm{Mod}[SP_i].
$$

**翻译。** 对签名态射 $\sigma: \Sigma \to \Sigma'$，
$$
\mathrm{Mod}[\mathrm{translate}\ SP\ \mathrm{by}\ \sigma]
=
\{ M' \in |\mathrm{Mod}(\Sigma')| : M'|_\sigma \in \mathrm{Mod}[SP] \}.
$$

**导出。** 对签名态射 $\sigma: \Sigma' \to \Sigma$，
$$
\mathrm{Mod}[\mathrm{derive}\ SP\ \mathrm{by}\ \sigma]
=
\{ M|_\sigma : M \in \mathrm{Mod}[SP] \}.
$$
导出把较丰富签名上的模型投影到较简单签名，常用于隐藏实现细节。

**最小化。** 在给定 $\sigma: \Sigma' \to \Sigma$ 下，把模型限制为那些是其 $\sigma$-归约的最小扩张的模型。它用于排除“比必要更大”的模型。

**同构闭包。** 把模型类对同构封闭。

**抽象。** 按给定的一组性质，把与规范模型等价的模型也纳入模型类。这个操作会故意不保持句子真值，是结构化规范中最需要小心的一步。

【判断】这组操作的价值在于：它们只依赖 institution 的公理，不依赖具体逻辑。项目可以借用“基本规范、并、翻译、导出、最小化”这几个名字与语义，作为配置组合与切片操作的词汇。

### 4.5 参数化

参数化规范是结构化规范的核心机制。按 Sannella 与 Tarlecki（1988, §7）的表述，一个参数化规范是一个规范态射
$$
P: SP_{\mathrm{par}} \to SP_{\mathrm{res}},
$$
其中 $SP_{\mathrm{par}}$ 是形式参数规范，$SP_{\mathrm{res}}$ 是结果规范。

要把 $P$ 应用到一个实际参数 $SP_{\mathrm{act}}$，需要给出一个“适配”态射
$$
\sigma: SP_{\mathrm{par}} \to SP_{\mathrm{act}}.
$$
应用的结果是下面的推出：
$$
\begin{array}{ccc}
SP_{\mathrm{par}} & \xrightarrow{\ P\ } & SP_{\mathrm{res}} \\
\downarrow{\sigma} & & \downarrow \\
SP_{\mathrm{act}} & \xrightarrow{\ } & P(SP_{\mathrm{act}}[\sigma])
\end{array}
$$
也就是说，$P(SP_{\mathrm{act}}[\sigma])$ 是 $P$ 与 $\sigma$ 在规范范畴中的推出。

在模型侧，如果 $\mathrm{Mod}$ 把推出映成拉回，那么
$$
\mathrm{Mod}[P(SP_{\mathrm{act}}[\sigma])]
\cong
\mathrm{Mod}[SP_{\mathrm{res}}]
\times_{\mathrm{Mod}[SP_{\mathrm{par}}]}
\mathrm{Mod}[SP_{\mathrm{act}}].
$$
直观地说，结果模型是“结果规范模型”与“实际参数模型”在形式参数模型上的兼容配对。

【判断】这就是“参数化模型族”的精确原型：参数化规范是族，适配态射是索引，推出是应用，拉回是结果模型类。项目如果要把保底引擎、策略、GDR 计算器做成参数化族，可以直接借用这个形状。

### 4.6 余极限

【事实】Goguen 与 Burstall（1992）的主要结果之一：如果签名可以粘合，那么理论也可以粘合。技术表述是，遗忘函子
$$
\mathrm{Sig}: \mathbf{Th} \to \mathbf{Sign}
$$
反射余极限。

【事实】Sannella 与 Tarlecki（1988）把这一结果推广到规范范畴：函子
$$
\mathrm{Sig}: \mathbf{Spec} \to \mathbf{Sign}
$$
反射余极限；如果 $\mathbf{Sign}$ 有限余完备，那么 $\mathbf{Spec}$ 也有限余完备；并且 $\mathrm{Mod}$ 把推出映成拉回。

【判断】这条结果的意义是：组合规范时，先组合签名，再把公理翻译过去取并，得到的就是组合规范的余极限；模型侧则对应兼容元组的拉回。它把“组合”从手工约定变成了有普遍性质的构造。

### 4.7 自由构造

【事实】Sannella 与 Tarlecki（1988）把满足下面条件的 institution 称为 liberal：对每个理论态射 $\sigma: T_1 \to T_2$，归约函子
$$
\mathrm{Mod}(\sigma): \mathrm{Mod}(T_2) \to \mathrm{Mod}(T_1)
$$
有左伴随
$$
F_\sigma: \mathrm{Mod}(T_1) \to \mathrm{Mod}(T_2).
$$
单位记作 $\eta_M: M \to F_\sigma(M)|_\sigma$。

称 $M_2 \in \mathrm{Mod}(T_2)$ 是 $\sigma$-自由的，如果
$$
M_2 \cong F_\sigma(M_2|_\sigma).
$$
也就是说，$M_2$ 是它自己的归约上的自由扩张。

【事实】Tarlecki（1985）系统研究了抽象代数 institution 中自由模型的存在性。

【判断】自由构造对应“初始语义”与“最小模型”：它给出一个规范的唯一最小实现。项目如果只需要宽松语义（所有满足约束的配置都算模型），不需要自由构造；如果要做“最小实现”或“可达模型”，才需要。

### 4.8 其他构造

institution 理论还有一些更专门的构造，本文只列名字与用途，不展开：

- 模型融合（amalgamation）：沿签名态射把多个模型粘成一个模型，是组合语义的关键性质。
- 精确与半精确 institution：保证 $\mathrm{Mod}$ 把某些余极限映成极限。
- 插值、可定义性、超积：institution 无关的模型论结果，用于把经典模型论定理提升到任意逻辑。
- 内部逻辑：在 institution 内部定义连接词、量词与证明系统。

【判断】这些构造对“多逻辑翻译”和“模型论一般定理”有价值，对抽卡模拟项目大概率是过度配置。

---

## 5. 典型实例

本节对每个实例说明四件事：签名是什么、句子是什么、模型是什么、满足关系是什么。表 5.1 在最后汇总。

### 5.1 命题逻辑

【事实】取一个可数无限的命题变元集合 $X$。签名范畴的对象是 $X$ 的有限子集，态射是包含（也可以取所有集合映射，差别不大）。对签名 $\Sigma$：

- 句子：由 $\Sigma$ 中的命题变元与连接词生成的命题公式。
- 模型：赋值 $v: \Sigma \to \{0,1\}$。
- 满足：$v \models_\Sigma \varphi$ 当且仅当 $\varphi$ 在赋值 $v$ 下取值为 1。
- 签名态射：包含 $\Sigma \subseteq \Sigma'$；句子翻译是加入新变元；模型归约是限制赋值。

【事实】这是 Mossakowski 等人（2005, Example 2.2）给出的命题逻辑 institution，记作 CPL。

### 5.2 一阶逻辑

【事实】以一阶关系逻辑 FOLR 为例：

- 签名：按元数分层的关系符号族 $\Sigma = \{\Sigma_n\}_{n \in \mathbb{N}}$。
- 签名态射：保持元数的关系符号映射。
- 句子：使用 $\Sigma$ 中关系符号的闭一阶公式。
- 模型：一个集合 $M$，加上每个 $n$ 元关系符号 $R \in \Sigma_n$ 的解释 $R^M \subseteq M^n$。
- 满足：通常的 Tarski 语义。
- 签名态射：关系符号替换；模型归约是沿符号映射忘记关系。

【事实】加入函数符号得到 FOL；加入多个载体得到多排序一阶逻辑 MSFOL（Mossakowski et al., 2005, Examples 2.3-2.4）。

### 5.3 等式逻辑

【事实】多排序等式逻辑 EQ 的实例：

- 签名：一组排序，加上一组函数符号，每个函数符号带参数排序串与结果排序。
- 签名态射：兼容地映射排序与函数符号。
- 句子：同排序项之间的全称量化等式。
- 模型：多排序代数，每个排序解释为承载集，每个函数符号解释为相应载体之间的函数。
- 满足：等式在所有变量赋值下成立。
- 签名态射：符号替换；模型归约是沿符号映射忘记操作。

【事实】这是 Mossakowski 等人（2005, Example 2.4）给出的等式逻辑 institution。

### 5.4 模态逻辑

【事实】以命题模态逻辑 K 为例：

- 签名：命题变元集合；模态算子 $\Box$ 与 $\Diamond$ 固定。
- 句子：由命题变元、布尔连接词、$\Box$、$\Diamond$ 生成的模态公式。
- 模型：Kripke 结构 $(W, R, v)$，其中 $W$ 是世界集，$R \subseteq W \times W$ 是可达关系，$v: W \times \Sigma \to \{0,1\}$ 是赋值。
- 满足：可能世界语义，$(W,R,v), w \models_\Sigma \varphi$ 按通常规则递归定义。
- 签名态射：命题变元改名；模型归约是限制赋值。

【事实】Mossakowski 等人（2005, Example 2.5）把 K、直觉主义命题逻辑 IPL 以及带常域/变域的一阶模态逻辑都列为 institution 的实例。

### 5.5 概率 institution

【判断】就本次检索所见，不存在一个像一阶逻辑那样公认的“概率 institution”标准实例。较接近的研究路线是把概率测度放进模型，把概率项放进句子，构造一个概率扩充。

【事实】Baltazar、Ramos 与 Sernadas（n.d.）给出如下概率扩充。设基础 satisfaction system 为 $\mathcal{S} = (L, \mathcal{M}, \models)$，其中 $\mathcal{M}$ 是基础模型类。

- 语言 $L^p$：包含基础语言 $L$，包含概率项 $\int \varphi$（对 $\varphi \in L$），包含算术项与比较 $t_1 \le t_2$，并对布尔连接词封闭。
- 模型：三元组 $(G, P, \rho)$，其中 $G = (W, v)$ 是一个“全局模型”，$W$ 是非空点集，$v: W \to \mathcal{M}$ 给每个点分配一个基础模型；$P = (B, \mu)$ 是 $W$ 上的概率空间，且对每个 $\varphi \in L$，集合 $\{w \in W : v(w) \models \varphi\}$ 属于 $B$；$\rho$ 是变量赋值。
- 满足：基础公式按全局满足定义；概率项的解释为
$$
\left[\!\left[\int \varphi\right]\!\right]_{(G,P,\rho)}
=
\mu(\{ w \in W : v(w) \models \varphi \}).
$$
比较 $t_1 \le t_2$ 按实数序解释；布尔连接词按通常语义解释。

【事实】Caleiro 与 Sernadas（2006）把这种“外生扩充”的概率与量子推理带进 institution 的框架，用 institution 态射比较扩充后的逻辑与基础逻辑。

【待验证】Baltazar 等人的论文以 satisfaction system 为主要表述，institution 层面的完整构造是文末的扩展说明；该文的出版出处与年份本文未能核实。项目如果只是需要“概率约束”，不应把希望寄托在这个研究方向上，直接用测度论与概率核更稳妥。

### 5.6 CASL

【事实】CASL 是多排序部分一阶逻辑，带子排序、全函数与部分函数、谓词符号。CASL 语义文档明确说，基本规范的语义定义一个 institution，准确地说是一个“带符号的 institution”（institution with symbols）；结构化规范与架构规范的语义则建立在任意 institution 之上（CoFI, 2002, pp. 7-9）。

- 签名：排序、子排序、全函数与部分函数符号、谓词符号。
- 句子：闭的多排序一阶公式，以及排序生成约束等。
- 模型：多排序部分代数，包含载体、部分函数与谓词的解释。
- 满足：部分一阶逻辑的通常满足关系，需要处理定义性（definedness）。
- 额外结构：一个函子 $|.|: \mathbf{Sign} \to \mathbf{Set}$，给出每个签名的符号集，这是“带符号”的含义。

【判断】CASL 是“institution 理论直接支撑一个工业级规范语言”的最好例子。它的结构化规范与架构规范部分与具体逻辑无关，这一点对项目有借鉴价值。

### 5.7 CafeOBJ

【事实】CafeOBJ 是 OBJ 的后继语言，支持序排序等式逻辑、隐藏代数（hidden algebra）与重写逻辑。它的语义建立在一个由多个 institution 组成的系统上，这些 institution 通过 comorphism 相互连接，再用 Grothendieck 构造压平成单一的 CafeOBJ institution（Diaconescu & Futatsugi, 2002; Diaconescu, 2012, p. 6）。

- 签名：多排序或序排序的模块签名，包含排序、子排序、算子与方程；隐藏排序用于行为规范。
- 句子：方程、条件方程、迁移规则、行为断言等，具体取决于所在的局部 institution。
- 模型：序排序代数、隐藏代数或重写模型，具体取决于局部 institution。
- 满足：等式满足、行为满足或重写推导，具体取决于局部 institution。

【判断】CafeOBJ 是“多逻辑异构规范”的代表，不是“单一 institution”的简单例子。项目如果只处理一种逻辑，不需要模仿它的 Grothendieck 结构。

### 5.8 Maude

【事实】Maude 是 OBJ 的后继语言，支持两类模块：

- 函数模块：底层逻辑是成员等式逻辑（membership equational logic）。签名包含种类、排序、子排序与算子；句子是方程与成员公理；模型是成员代数；满足是等式与成员关系的满足（Meseguer, 1998; Clavel et al., 2007）。
- 系统模块：底层逻辑是重写逻辑。签名是一个重写理论，包含排序、算子、方程与规则；句子是重写规则或重写推导式；模型是系统模型，即计算范畴；满足是重写推导（Meseguer, 1992; Clavel et al., 2007）。

【事实】Diaconescu（2012, p. 4）明确写道：由于重写逻辑设计中的一些错误，Maude “failed shortly from having an underlying institution”。

【判断】这句话不等于 Maude 没有逻辑基础，而是说 Maude 没有形成一个干净的、以单一 institution 为底层语义的语言。因此，Maude 不适合作为“institution 的标准实例”来引用；CASL 与 CafeOBJ 更合适。项目如果只想借“参数化模块”的思想，可以看 Maude 的模块代数，但不要把 Maude 当作 institution 理论的直接实现。

### 5.9 汇总表

| 实例 | 签名 | 句子 | 模型 | 满足关系 | 备注 |
|---|---|---|---|---|---|
| 命题逻辑 CPL | 命题变元集合 | 命题公式 | 赋值 | 求值为真 | 最简单的非平凡实例 |
| 一阶逻辑 FOL | 关系/函数符号族 | 闭一阶公式 | 集合加关系/函数解释 | Tarski 语义 | 经典实例 |
| 等式逻辑 EQ | 排序与函数符号 | 全称等式 | 多排序代数 | 等式在所有赋值下成立 | 代数规范的基础 |
| 模态逻辑 K | 命题变元集合 | 模态公式 | Kripke 结构 | 可能世界语义 | 模态逻辑的代表 |
| 概率扩充 | 基础逻辑的签名 | 基础公式加概率项与比较 | 全局模型加概率空间 | 概率项解释为测度 | 研究级构造，非标准实例 |
| CASL | 排序、子排序、函数、谓词 | 多排序部分一阶公式 | 多排序部分代数 | 部分一阶满足 | 带符号的 institution |
| CafeOBJ | 序排序/隐藏排序模块 | 方程、迁移、行为断言 | 序排序/隐藏代数/重写模型 | 视局部 institution 而定 | Grothendieck institution |
| Maude | 成员等式/重写理论 | 方程、成员公理、重写规则 | 成员代数/系统模型 | 等式/重写推导 | 没有干净的单一 institution |

---

## 6. 与模型论、泛代数、代数规范、范畴论的关系

### 6.1 模型论

【事实】模型论研究形式语言与其解释之间的关系，核心概念包括满足、紧致性、Löwenheim-Skolem 定理、插值、可定义性、超积等（Hodges, 1993; SEP, n.d.-a）。

【事实】institution 理论的满足条件受 Barwise 等人的抽象模型论启发，但 Barwise 传统只关心经典逻辑的扩张；institution 理论通过把签名、句子、模型、满足全部范畴化，实现了更强的“逻辑无关性”（Diaconescu, 2012, p. 3）。

【判断】模型论给的是具体逻辑的深刻定理与证明技术；institution 理论给的是把这些定理提升到任意逻辑的框架。前者不能替代后者，后者也不能替代前者。对项目而言，模型论的直接用处有限，因为项目的“模型”是随机过程，不是经典一阶结构。

### 6.2 泛代数

【事实】泛代数研究代数结构、同态、子代数、直积、自由代数、簇与等式逻辑。多排序等式逻辑是 institution 的标准实例（Mossakowski et al., 2005; Burris & Sankappanavar, 1981）。

【判断】泛代数给的是“签名到代数”的具体构造，institution 理论给的是“签名到模型范畴”的一般框架。等式逻辑的满足条件可以看成“替换引理”的范畴版本。泛代数不提供一般句子的满足关系，也不提供概率。

### 6.3 代数规范

【事实】代数规范提供了一整套语言与方法：Clear、OBJ、ASL、CASL、CafeOBJ、Maude；核心机制包括结构化规范、参数化、精化、实现与行为规范（Sannella & Tarlecki, 1988, 2012）。

【事实】Diaconescu（2012, p. 4）说，institution 理论在1990年代成为形式规范尤其是代数规范的“最基础数学结构”，CafeOBJ 与 CASL 的定义都强烈基于 institution 理论。

【判断】代数规范给的是“怎么写出可组合的规范”；institution 理论给的是“这些组合操作为什么语义正确”。前者是语言与工具，后者是语义框架。项目可以借后者的词汇，不必采用前者的语言。

### 6.4 范畴论

【事实】范畴论提供对象、态射、函子、自然变换、极限与余极限、伴随、Grothendieck 构造等语言（Leinster, 2016）。

【判断】institution 理论是范畴论的一个应用。基本定义只需要对象、态射、函子、自然变换；结构化规范与参数化需要推出与拉回；Grothendieck institution 需要索引范畴与纤维范畴。项目如果只借基本定义，所需的范畴论背景很浅；如果整套引入，背景要求会迅速上升。

### 6.5 汇总表

| 框架 | 给什么 | 不给什么 | 与 institution 的关系 |
|---|---|---|---|
| 模型论 | 满足、紧致性、插值、可定义性、超积 | 跨逻辑的结构化规范 | 提供满足条件的直觉；institution 把它范畴化 |
| 泛代数 | 签名、代数、同态、自由代数、簇 | 一般句子的满足关系 | 等式逻辑是 institution 的实例 |
| 代数规范 | 规范语言、结构化、参数化、精化 | 逻辑无关的语义框架 | institution 是其语义基础 |
| 范畴论 | 对象、态射、函子、极限、伴随 | 具体的概率与统计 | institution 是其应用 |

---

## 7. 对项目的适用性评估

### 7.1 元层能借什么

下表把项目的元层概念映射到 institution 语言。映射是本文建议，不是文献中的标准对应。

| 项目概念 | institution 语言 | 建议用法 | 注意 |
|---|---|---|---|
| 签名 | $\Sigma \in \vert\mathbf{Sign}\vert$ | 把机制接口声明为带类型的签名：状态分量、动作类型、卡池/卡牌符号、保底参数、策略接口 | 不要把运行时数据放进签名 |
| 句子 | $\varphi \in \mathrm{Sen}(\Sigma)$ | 把约束写成句子：概率归一、支撑集、保底不变量、生命周期规则、GDR 定义 | 句子不必是一阶公式，可以是可执行断言 |
| 模型 | $M \in \vert\mathrm{Mod}(\Sigma)\vert$ | 一个具体机制实例：状态空间、动作空间、初始分布、核、策略、配置 | 模型携带概率结构，但 institution 不解释它 |
| 模型类 | $V \subseteq \vert\mathrm{Mod}(\Sigma)\vert$ | 所有满足约束的实例；参数化族的像 | 模型类不是分布族 |
| 满足 | $\models_\Sigma$ | 一个校验器：给定配置与约束，返回布尔值 | 必须与改名/投影交换 |
| 签名态射 | $\sigma: \Sigma \to \Sigma'$ | 参数改名、扩充、投影、子机制嵌入 | 句子翻译与模型归约要成对实现 |
| 模型归约 | $M'\vert_\sigma$ | 忘记额外参数，得到切片或子族 | 归约不是近似，必须精确 |
| 理论表示 | $(\Sigma, E)$ | 可复用的约束包：保底模块、资源模块、生命周期模块 | 理论态射要保证约束被保留 |
| 参数化 | $P: SP_{\mathrm{par}} \to SP_{\mathrm{res}}$ | 参数化保底引擎、参数化策略、参数化 GDR 计算器 | 应用通过推出，语义通过拉回 |
| 覆盖率 | 像的并 | 一族签名态射的模型像覆盖目标模型类 | institution 没有标准覆盖率概念，需自定义 |

### 7.2 不能借什么

【判断】以下内容不在 institution 理论的能力范围内，或者只有研究级的部分覆盖：

1. **概率核与轨道分布。** institution 的满足关系是布尔的；它不定义概率核、不定义轨道分布、不证明 Ionescu Tulcea 构造的适用条件。这些属于测度论与随机过程。
2. **停时、截断、耦合。** 这些是随机过程的分析工具，institution 语言没有对应物。
3. **测试生成。** institution 可以定义“测试覆盖是什么意思”，但不能生成测试用例；测试生成属于测试层。
4. **数值误差。** institution 的满足是精确的布尔判断；浮点误差、蒙特卡洛误差、置信区间都不在它的语言里。
5. **统计推断。** 估计、检验、bootstrap、置信区间属于统计层；institution 不提供任何推断理论。

【判断】一个常见的误用是把“概率约束”写成 institution 的句子，然后以为 institution 理论会自动处理概率。实际上，句子只能检查某个配置是否满足约束；概率分布的解析性质仍然要在模型层用测度论证明。概率 institution 是一条真实的研究路线，但它是另一套逻辑，不是基础 institution 的免费扩展。

### 7.3 参数化模型族、子族、切片、覆盖率

【判断】institution 理论没有一套现成的“参数化模型族、子族、切片、覆盖率”术语。下面是借它的语言给出的定义，属于本文建议，不是标准术语。

**参数化模型族。** 设 $\mathbf{C}$ 是一个索引范畴，$\Sigma$ 是一个签名。一个参数化模型族是一个函子
$$
F: \mathbf{C} \to \mathrm{Mod}(\Sigma).
$$
对每个参数对象 $c \in |\mathbf{C}|$，$F(c)$ 是一个 $\Sigma$-模型；对每个参数态射 $u: c \to c'$，$F(u): F(c) \to F(c')$ 是一个模型态射。若用规范语言表述，参数化族就是一个规范态射 $P: SP_{\mathrm{par}} \to SP_{\mathrm{res}}$，应用通过推出完成。

**子族。** 给定参数化族 $F: \mathbf{C} \to \mathrm{Mod}(\Sigma)$ 与索引范畴的子范畴 $\mathbf{C}' \subseteq \mathbf{C}$，$F$ 在 $\mathbf{C}'$ 上的限制称为一个子族。若用签名态射表述，给定 $\sigma: \Sigma_0 \to \Sigma$，$\mathrm{Mod}(\sigma)$ 的像
$$
\mathrm{Im}(\mathrm{Mod}(\sigma))
=
\{ M|_\sigma : M \in |\mathrm{Mod}(\Sigma)| \}
$$
是一个子族，表示“沿 $\sigma$ 可归约到 $\Sigma_0$ 的 $\Sigma$-模型”。

**切片。** 给定 $\sigma: \Sigma_0 \to \Sigma$ 与一个基模型 $M_0 \in |\mathrm{Mod}(\Sigma_0)|$，$M_0$ 上的纤维定义为
$$
\mathrm{Mod}(\sigma)^{-1}(M_0)
=
\{ M \in |\mathrm{Mod}(\Sigma)| : M|_\sigma = M_0 \}.
$$
这是“固定基模型后，所有扩张”的集合。范畴论意义上的切片是逗号范畴 $\mathrm{Mod}(\Sigma) \downarrow M_0$，纤维是其中态射为恒等的子范畴。项目说“切片”时，通常指固定一组参数或固定一个基配置，取它的所有扩张；用纤维来表述最清楚。

**覆盖率。** 给定目标签名 $\Sigma$ 与模型类 $C \subseteq |\mathrm{Mod}(\Sigma)|$，一族签名态射 $\{\sigma_i: \Sigma_i \to \Sigma\}_{i \in I}$ 覆盖 $C$，如果
$$
C \subseteq \bigcup_{i \in I} \mathrm{Im}(\mathrm{Mod}(\sigma_i)).
$$
也就是说，每个目标模型都是某个族成员的归约。若用参数化族表述，$F: \mathbf{C} \to \mathrm{Mod}(\Sigma)$ 覆盖 $C$，如果每个 $M \in C$ 都同构于某个 $F(c)$。

【判断】还有另一种“覆盖率”：用一个句子集 $\Gamma$ 覆盖 $C$，意思是
$$
C \subseteq \mathrm{Mod}(\Sigma, \Gamma).
$$
这是“公理覆盖”，比“模型族覆盖”弱：它只要求 $C$ 中每个模型满足 $\Gamma$，不要求 $C$ 中每个模型都由族生成。项目讨论覆盖率时，必须区分这两种意思，否则会把“约束覆盖”误当成“族覆盖”。

【判断】测试覆盖可以定义为“区分”：一族测试 $T$ 区分 $C$，如果对任意两个不同构的 $M, N \in C$，存在一个测试 $\tau \in T$ 使得 $\tau$ 在 $M|_\tau$ 与 $N|_\tau$ 上的结果不同。这个定义是本文建议，不是 institution 理论的标准定义。

【判断】一个项目例子：设 $\Sigma_0$ 是不带新保底规则的 banner 签名，$\Sigma_1 = \Sigma_0 + \text{新保底规则}$，$\sigma: \Sigma_0 \to \Sigma_1$ 是扩充态射。$\mathrm{Mod}(\sigma)$ 忘记新规则。固定一个基模型 $M_0$，纤维 $\mathrm{Mod}(\sigma)^{-1}(M_0)$ 就是“所有在新规则下与 $M_0$ 行为一致的扩展”。如果一族保底规则对应的态射像覆盖了目标模型类，就说这族规则覆盖了该类。这个说法是精确的，但它只谈模型类，不谈概率。

### 7.4 与概率层、测试层的接口建议

**与概率层的接口。** 建议把 institution 层严格限制在“结构”上，把概率语义放在一个独立的函子中。对每个签名 $\Sigma$，假设有一个赋值
$$
\mathrm{Prob}_\Sigma: |\mathrm{Mod}(\Sigma)| \to \mathbf{Meas},
$$
其中 $\mathbf{Meas}$ 是可测空间范畴；$\mathrm{Prob}_\Sigma$ 把每个模型 $M$ 映到它的轨道可测空间 $X_M$，并携带初始分布 $\mu_{0,M}$、转移核 $K_M$、策略 $\pi_M$。轨道分布 $P_{M,\pi}$ 由 Ionescu Tulcea 构造给出。institution 层只检查结构约束 $\mathrm{Sen}(\Sigma)$；概率层证明存在性、可测性、可积性、收敛性。两层通过“每个模型都带一个概率结构”这个接口连接，而不是把概率塞进满足关系。

【判断】如果确实需要“概率句子”，例如“目标卡获取概率不低于 0.5”，有两条路线：一是用概率 institution 的概率项与比较，二是把这句话实现为模型层的一个可执行断言，再在统计层给出置信区间。前者是研究级构造，后者是工程上更稳妥的做法。项目应优先后者。

**与测试层的接口。** 建议把测试定义为一个二元组
$$
(\tau, p),
$$
其中 $\Sigma_{\mathrm{test}}$ 是测试签名，$\tau: \Sigma_{\mathrm{test}} \to \Sigma$ 是一个签名态射，$p$ 是 $\mathrm{Mod}(\Sigma_{\mathrm{test}})$ 上的一个断言。测试作用于模型 $M \in |\mathrm{Mod}(\Sigma)|$ 时，先取归约 $M|_\tau$，再判断 $p(M|_\tau)$。

这个定义有一个直接好处：满足条件给出测试的“改名/投影判据”。如果 $\tau = \sigma \circ \tau'$，那么
$$
(M|_\sigma)|_{\tau'} = M|_{\sigma \circ \tau'},
$$
测试结果必须一致。这个性质可以用属性测试检查，是 institution 语言对测试层最实际的贡献。

【判断】测试生成仍然属于测试层：随机采样、覆盖准则、变异测试、边界分析都不在 institution 理论里。institution 理论只能帮助定义“覆盖是什么意思”，不能帮助“生成什么测试”。

**与代码实现的接口。** 建议的最小实现是：

- 用带类型的数据类表示签名与句子；
- 用纯函数表示句子翻译与模型归约；
- 用校验器表示满足关系；
- 用注册表登记签名态射，保证翻译与归约成对；
- 用推出构造参数化配置，用拉回构造结果模型类；
- 用属性测试检查满足条件在改名、投影、组合下成立。

### 7.5 学习成本、抽象程度、过度设计风险

【判断】学习成本大致如下：

| 内容 | 估计时间 | 前置知识 |
|---|---|---|
| 基本定义（签名、句子、模型、满足、满足条件） | 1-2 天 | 集合、函数、范畴的基本概念 |
| 理论表示、理论态射、模型类 | 3-5 天 | 上面的内容加一点泛代数 |
| 结构化规范、参数化、推出/拉回 | 1-2 周 | 余极限、极限、伴随 |
| institution 态射、余态射 | 1-2 周 | 自然变换、2-范畴 |
| Grothendieck institution | 2-4 周 | 索引范畴、纤维范畴 |
| institution 无关模型论 | 数月 | 模型论、范畴论、超积 |

【判断】抽象程度是主要风险。institution 理论是元理论，项目的对象层是随机过程；两者的抽象层级不同。把元理论当成对象理论，会出现“用范畴语言说概率，但什么也没有证明”的空转。

【判断】过度设计的六个风险：

1. **范畴化膨胀。** 用一个简单的带类型 schema 就能解决的问题，非要引入范畴、函子、自然变换。
2. **虚假严谨。** 把一个校验器叫作 institution，却没有证明满足条件；标签没有带来任何语义保证。
3. **概率语义错位。** 把概率约束写成布尔句子，丢失数值信息；或者以为 institution 会自动处理测度。
4. **术语混淆。** institution、model、theory、signature 在社会科学、统计学、编程语言里都有别的意思；文档不统一，读者会误解。
5. **维护成本。** 抽象层越多，代码、测试、文档、新人上手成本越高；项目的主要目标是指标与决策，不是范畴论演示。
6. **分析瘫痪。** 把时间花在“元理论是否优雅”上，而不是“抽卡机制是否精确、指标是否可用”上。

【判断】缓解办法是“薄采用”：只借五个核心概念与一条满足条件，其余构造按需引入；每引入一个概念，都要能回答“它解决了哪个具体问题”和“怎么测试它”。

---

## 8. 最小采用清单

### 8.1 建议采用

| 概念 | 为什么采用 | 最小实现 | 怎么测试 |
|---|---|---|---|
| 签名 | 给机制接口一个统一的类型声明 | 带类型的数据类或 schema | schema 校验 |
| 句子 | 把约束与公理写成可检查的对象 | 断言函数或约束对象 | 单元测试 |
| 模型 | 把具体配置与机制实例统一为模型 | 配置数据类加运行时对象 | 构造与序列化测试 |
| 满足 | 把“配置是否合规”变成一个布尔判断 | 校验器 | 正例/反例测试 |
| 签名态射 | 支持改名、扩充、投影 | 翻译函数与归约函数成对注册 | 交换性测试 |
| 模型归约 | 支持切片、子族、忘记参数 | 投影函数 | 与签名态射的交换性测试 |
| 理论表示 | 把约束打包成可复用模块 | $(\Sigma, E)$ 数据类 | 组合测试 |
| 参数化族（可选） | 支持保底/策略/GDR 的参数化 | 推出构造或函子 | 拉回语义测试 |
| 覆盖率（可选） | 给“这族配置覆盖了哪些模型”一个定义 | 像的并或分离测试 | 覆盖报告 |

### 8.2 建议放弃

| 概念 | 为什么放弃 | 什么时候重新考虑 |
|---|---|---|
| institution 态射 | 项目只处理一种逻辑，不需要跨逻辑翻译 | 需要把两种规范语言互译时 |
| 余态射 | 同上 | 需要把一种逻辑嵌入另一种时 |
| Grothendieck institution | 多逻辑异构规范的重型机械 | 需要多范式规范时 |
| 自由构造 / liberal | 项目主要用宽松语义，不需要最小实现 | 需要初始语义或可达模型时 |
| 证明论 / 内部逻辑 | 项目不做定理证明 | 需要形式验证时 |
| institution 无关模型论 | 紧致性、插值、超积与抽卡无关 | 需要一般模型论定理时 |
| 2-范畴 / 纤维范畴 | 学习与维护成本高 | 需要系统研究翻译结构时 |

### 8.3 分阶段采用

**阶段 1：词汇与校验器。** 定义签名、句子、模型、满足四个概念；实现一个校验器；用属性测试检查改名与投影下的满足条件。这一阶段不需要范畴论。

**阶段 2：签名态射与切片。** 实现签名态射、句子翻译、模型归约；实现固定基模型的纤维；测试翻译与归约的交换性。这一阶段需要推出/拉回的直觉，但不需要完整的范畴论。

**阶段 3：参数化族与覆盖率。** 把保底引擎、策略、GDR 计算器做成参数化族；用推出应用参数；用像的并定义覆盖率；把覆盖率接到测试报告。这一阶段需要余极限的初步知识。

**阶段 4：多逻辑（仅在需要时）。** 如果项目确实需要多种规范语言或多范式语义，再考虑 comorphism 与 Grothendieck institution。否则停在阶段 3。

### 8.4 决策清单

在引入任何一个 institution 概念之前，问六个问题：

1. 它解决了项目当前哪个具体问题？
2. 它能不能用一个更简单的数据结构或函数替代？
3. 它的语义条件能不能被测试？
4. 它会不会把概率/统计信息压成布尔值？
5. 它的术语会不会与项目现有词汇冲突？
6. 如果半年后删掉它，代价有多大？

【判断】如果六个问题里有三个答不上来，就不要引入。

### 8.5 一句话建议

【判断】把 institution 当作“薄词汇层”：用签名、句子、模型、满足、签名态射与模型归约来统一说法，用满足条件来约束改名与投影；不要把它当作“大一统元理论”，不要为了范畴论而范畴论。

---

## 9. 参考文献

### 9.1 核心文献

1. Goguen, J. A., & Burstall, R. M. (1992). Institutions: Abstract model theory for specification and programming. *Journal of the ACM, 39*(1), 95-146. https://doi.org/10.1145/147508.147524 【提要与参考文献表核对；未逐页读全文】
2. Goguen, J. A., & Burstall, R. M. (1984). Introducing institutions. In E. Clarke & D. Kozen (Eds.), *Logics of programs* (Lecture Notes in Computer Science 164, pp. 221-256). Springer. https://doi.org/10.1007/3-540-12896-4_366 【元数据与目录核对；未读全文】
3. Goguen, J. A., & Burstall, R. M. (1986). A study in the foundations of programming methodology: Specifications, institutions, charters and parchments. In D. Pitt, S. Abramsky, A. Poigné, & D. Rydeheard (Eds.), *Category theory and computer programming* (Lecture Notes in Computer Science 240, pp. 313-333). Springer. https://doi.org/10.1007/3-540-17162-2_131 【元数据核对；未读全文】
4. Burstall, R. M., & Goguen, J. A. (1980). The semantics of Clear, a specification language. In D. Bjørner (Ed.), *Abstract software specifications* (Lecture Notes in Computer Science 86, pp. 292-332). Springer. https://doi.org/10.1007/3-540-10007-5_41 【元数据核对；未读全文】
5. Burstall, R. M., & Goguen, J. A. (1977). Putting theories together to make specifications. In *Proceedings of the 5th International Joint Conference on Artificial Intelligence* (pp. 1045-1058). https://mlanthology.org/ijcai/1977/burstall1977ijcai-putting/ 【题名与页码核对；未读全文】
6. Sannella, D., & Tarlecki, A. (1988). Specifications in an arbitrary institution. *Information and Computation, 76*(2-3), 165-210. https://doi.org/10.1016/0890-5401(88)90008-9 【全文核对】
7. Sannella, D., & Tarlecki, A. (2012). *Foundations of algebraic specification and formal software development*. Springer. https://doi.org/10.1007/978-3-642-17336-3 【元数据核对；未读全文】
8. Mossakowski, T., Goguen, J., Diaconescu, R., & Tarlecki, A. (2005). What is a logic? In J.-Y. Béziau (Ed.), *Logica Universalis* (pp. 113-133). Birkhäuser. https://cseweb.ucsd.edu/~goguen/pps/nel05.pdf 【全文核对】
9. Goguen, J. A., & Roşu, G. (2002). Institution morphisms. *Formal Aspects of Computing, 13*(3-5), 274-307. https://doi.org/10.1007/s001650200013 【提要与元数据核对；未读全文】
10. Diaconescu, R. (2002). Grothendieck institutions. *Applied Categorical Structures, 10*(4), 383-402. https://doi.org/10.1023/A:1016330812768 【提要与元数据核对；未读全文】
11. Diaconescu, R. (2025). *Institution-independent model theory* (2nd ed.). Birkhäuser. https://doi.org/10.1007/978-3-031-68854-6 【元数据核对；未读全文】
12. Diaconescu, R. (2012). Three decades of institution theory. In J.-Y. Béziau (Ed.), *Universal logic: An anthology* (pp. 309-321). Birkhäuser. https://www.imar.ro/~diacon/PDF/3decades.pdf 【全文核对】
13. Tarlecki, A. (1985). On the existence of free models in abstract algebraic institutions. *Theoretical Computer Science, 37*, 269-304. https://doi.org/10.1016/0304-3975(85)90094-5 【元数据核对；未读全文】

### 9.2 实例与语言

14. CoFI. (2002). *CASL semantics* (Version 1.1). https://homepages.inf.ed.ac.uk/dts/cofi/semantics.pdf 【全文核对】
15. Mosses, P. D. (Ed.). (2004). *CASL reference manual: The complete documentation of the Common Algebraic Specification Language* (Lecture Notes in Computer Science 2960). Springer. https://doi.org/10.1007/b96103 【元数据核对；未读全文】
16. Diaconescu, R., & Futatsugi, K. (2002). Logical foundations of CafeOBJ. *Theoretical Computer Science, 285*(2), 289-318. https://doi.org/10.1016/S0304-3975(01)00361-9 【提要与元数据核对；未读全文】
17. Diaconescu, R., & Futatsugi, K. (1998). *CafeOBJ report: The language, proof techniques, and methodologies for object-oriented algebraic specification*. World Scientific. https://doi.org/10.1142/3831 【元数据核对；未读全文】
18. Clavel, M., Durán, F., Eker, S., Lincoln, P., Martí-Oliet, N., Meseguer, J., & Talcott, C. (2007). *All about Maude: A high-performance logical framework: How to specify, program and verify systems in rewriting logic* (Lecture Notes in Computer Science 4350). Springer. https://doi.org/10.1007/978-3-540-71999-1 【元数据核对；未读全文】
19. Meseguer, J. (1992). Conditional rewriting logic as a unified model of concurrency. *Theoretical Computer Science, 96*(1), 73-155. https://doi.org/10.1016/0304-3975(92)90182-F 【元数据核对；未读全文】
20. Meseguer, J. (1998). Membership algebra as a logical framework for equational specification. In F. Parisi-Presicce (Ed.), *Recent trends in algebraic development techniques* (Lecture Notes in Computer Science 1376, pp. 18-61). Springer. https://doi.org/10.1007/3-540-64299-4_26 【元数据核对；未读全文】
21. Caleiro, C., & Sernadas, C. (2006). Quantum institutions. In K. Futatsugi, J.-P. Jouannaud, & J. Meseguer (Eds.), *Algebra, meaning, and computation* (Lecture Notes in Computer Science 4060, pp. 50-64). Springer. https://doi.org/10.1007/11780274_4 【提要与元数据核对；未读全文】
22. Baltazar, P., Ramos, J., & Sernadas, C. (n.d.). *Probabilistic and quantum institutions revisited*. https://sqigmath.tecnico.ulisboa.pt/pub/RamosJ/06-BRS-quantlog12.pdf 【全文核对；出版出处与年份待验证】

### 9.3 中文文献与译名证据

23. 应明生. (1996). Institution 中合并理论的初始与终结语义. *软件学报, 7*(6), 360-363. https://www.jos.org.cn/jos/article/abstract/19960606 【题名、作者、卷期页码核对】
24. 刘富春. (1998). Institution 中理论与模型的闭包定理. *广东工业大学学报, 15*(1). https://xbzrb.gdut.edu.cn/cn/article/pdf/preview/gdgydxxb_893.pdf 【全文核对；页码待验证】
25. 張耿郡. (2015). *建構學派與機構理論的觀點探討資訊科技介入的組織改變* [Master's thesis, National Central University]. https://etd.lib.ncu.edu.tw/thesis/detail/7d0f9672c0ffe216b92257a7cb317aaa/ 【题名与提要核对】
26. Peters, B. G. (n.d.). *政治科学中的制度理论：新制度主义*（王向民、段红伟译）[书目信息]. https://opac.dlou.edu.cn:8443/opac/show_format_marc.php?marc_no=066709385e3f5364513603355037016d546c036a 【书目信息核对；原书版次与年份待验证】

### 9.4 教材与背景

27. Hodges, W. (1993). *Model theory*. Cambridge University Press. https://doi.org/10.1017/CBO9780511551574 【元数据核对；未读全文】
28. Stanford Encyclopedia of Philosophy. (n.d.-a). *Model theory*. https://plato.stanford.edu/entries/model-theory/ 【条目核对】
29. Stanford Encyclopedia of Philosophy. (n.d.-b). *Propositional consequence relations and algebraic logic*. https://plato.stanford.edu/entries/consequence-algebraic/ 【条目核对】
30. Burris, S., & Sankappanavar, H. P. (1981). *A course in universal algebra*. Springer. https://www.math.uwaterloo.ca/~snburris/htdocs/UALG/univ-algebra.pdf 【PDF 可访问；未逐章读】
31. Leinster, T. (2016). *Basic category theory*. arXiv:1612.09375. https://arxiv.org/abs/1612.09375 【提要与 PDF 可访问；未逐章读】
32. Väänänen, J. (2004). Barwise: Abstract model theory and generalized quantifiers. *Bulletin of Symbolic Logic, 10*(1), 37-53. https://doi.org/10.2178/bsl/1080330273 【元数据核对；未读全文】
33. Goguen, J. A. (n.d.). *Institutions* [Research project page]. https://cseweb.ucsd.edu/~goguen/projs/inst.html 【专题页核对】

### 9.5 核验清单

以下是本文关键主张的核验步骤，读者可以在原始来源中逐条定位。

1. **JACM 论文的卷期页码与提要。** 打开 https://doi.org/10.1145/147508.147524，核对 Journal of the ACM 39(1)、95-146、1992 年，以及提要中“population explosion”“satisfaction relation ... consistent under change of notation”的原文。
2. **首次发表年份。** 打开 https://doi.org/10.1007/3-540-12896-4_366，核对 LNCS 164、221-256、1984 年；再打开 Diaconescu（2012）第 3 页，核对“JACM 花了 9 年才发表”的说明。
3. **满足条件的原文。** 打开 CASL 语义文档 https://homepages.inf.ed.ac.uk/dts/cofi/semantics.pdf 第 9 页，核对 $M'|_\sigma \models \psi \iff M' \models \sigma(\psi)$；或打开 Mossakowski 等人（2005）第 4 页的定义 2.1。
4. **institution 态射与余态射的定义。** 打开 Mossakowski 等人（2005）第 6-7 页的定义 3.1 与 3.2，核对两组自然变换的方向与满足条件。
5. **结构化规范与参数化。** 打开 Sannella 与 Tarlecki（1988）第 4 节与第 7 节，核对基本规范、并、翻译、导出、最小化、同构闭包、抽象，以及参数化的推出构造。
6. **自由构造。** 打开 Sannella 与 Tarlecki（1988）中“liberal”定义附近，核对左伴随与 $\sigma$-自由模型的定义；再打开 Tarlecki（1985）核对自由模型存在性。
7. **Grothendieck institution。** 打开 Diaconescu（2002）的提要，核对“extend indexed categories, fibred categories, and Grothendieck constructions to institutions”的表述；再打开 Diaconescu（2012）第 6 页，核对 CafeOBJ 与 CASL 扩展的使用。
8. **Maude 的 institution 状况。** 打开 Diaconescu（2012）第 4 页，核对“Due to some errors in the design of rewriting logic, Maude failed shortly from having an underlying institution”的原文。
9. **中文译名证据。** 打开应明生（1996）的题名页与刘富春（1998）的 PDF，核对两者都把 Institution 保留为英文；再打开台湾中央大学论文页与 Peters 中译本的书目信息，核对“機構理論/制度理论”的社会科学用法。
10. **概率扩充。** 打开 Baltazar 等人（n.d.）的 PDF，核对概率项 $\int \varphi$ 的解释与模型三元组 $(G,P,\rho)$ 的定义；注意该文的出版出处待验证。

### 9.6 引用状态说明

【判断】本文的引用分为三类：

- **全文核对**：Sannella 与 Tarlecki（1988）、Mossakowski 等人（2005）、CoFI（2002）、Diaconescu（2012）、Baltazar 等人（n.d.）、刘富春（1998）。这些来源的正文或 PDF 已下载并阅读相关章节。
- **提要与元数据核对**：Goguen 与 Burstall（1992）、Goguen 与 Roşu（2002）、Diaconescu（2002）、Diaconescu 与 Futatsugi（2002）、Caleiro 与 Sernadas（2006）等。这些来源的提要、卷期页码或 DOI 已核对，但未逐页读全文。
- **题名或书目核对**：Burstall 与 Goguen（1977）、Goguen 与 Burstall（1984, 1986）、Burstall 与 Goguen（1980）、Peters（n.d.）、張耿郡（2015）等。这些来源的题名、作者、出版信息已核对，正文未逐页读。

【判断】凡本文标注【待验证】的地方，不应作为项目决策的唯一依据；需要时请按 9.5 的步骤回到原始来源核对。
