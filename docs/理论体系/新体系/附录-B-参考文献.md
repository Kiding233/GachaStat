# 附录 B 参考文献与来源

> 状态：v2.0，2026-11-10。
> 定位：本目录引用的内部文档与外部文献。
> 说明：外部条目除注明者外，书目信息取自通行引用，未逐条核对原书页码与版本。标【未核】的条目只保证“存在且被广泛引用”，不保证本目录的转述与原书完全一致。

---

## B.1 内部文档

| 文档 | 用途 |
|---|---|
| [`../00-总纲.md`](../00-总纲.md) | 旧主轴 |
| [`../01-一般模型.md`](../01-一般模型.md) | 一般模型的随机过程定义 |
| [`../研究/抽卡机制-产业与专利调研.md`](../研究/抽卡机制-产业与专利调研.md) | 现实机制参数与 T1 至 T5 分层 |
| [`../研究/抽卡概率披露与监管实证调研.md`](../研究/抽卡概率披露与监管实证调研.md) | 公示制度与可反推性 |
| [`../研究/抽卡随机过程与统计方法调研.md`](../研究/抽卡随机过程与统计方法调研.md) | 随机过程方法 |
| [`../研究/形式化方法适用性评估-2026-11-09.md`](../研究/形式化方法适用性评估-2026-11-09.md) | 形式化方法边界 |
| [`../研究/Institution理论综述-2026-11-09.md`](../研究/Institution理论综述-2026-11-09.md) | institution 理论 |
| [`../研究/O27-续跑充分性与内存级快照.md`](../研究/O27-续跑充分性与内存级快照.md) | 续跑等价 |
| [`../../../tools/research/`](../../../tools/research/) | 本目录全部脚本 |

---

## B.2 形式概念分析

- Ganter, B., & Wille, R. (1999). *Formal Concept Analysis: Mathematical Foundations*. Springer. 第 1 至 2 章给出形式背景、导出算子、概念格与缩放。【未核：页码】
- Duquenne, V., & Guigues, J.-L. (1986). Famille minimale d'implications informatives résultant d'un tableau de données binaires. *Mathématiques et Sciences Humaines*, 95, 5-18. Duquenne-Guigues 基的出处。【未核】
- Ganter, B. (1984). Two basic algorithms in concept analysis. 属性探索的算法来源。【未核】
- Velleman, P. F., & Wilkinson, L. (1993). Nominal, ordinal, interval, and ratio typologies are misleading. *The American Statistician*, 47(1), 65-72. 测量尺度四分法的批评。【未核】

v1 第 14 章另引了三篇缩放与单边概念格的论文（HAL 报告、Information Sciences 论文）。本目录不再依赖它们：v2 只用平铺缩放，不用单边概念格。

---

## B.3 概率与随机过程

- Kallenberg, O. (2002). *Foundations of Modern Probability* (2nd ed.). Springer. 概率核、乘积空间与 Ionescu-Tulcea 型延拓的标准参考。【未核：定理编号】
- Kemeny, J. G., & Snell, J. L. (1960). *Finite Markov Chains*. Van Nostrand. 有限马尔可夫链的集总。【未核】
- Larsen, K. G., & Skou, A. (1991). Bisimulation through probabilistic testing. *Information and Computation*, 94(1), 1-28. 概率互模拟。【未核】
- Stevens, S. S. (1946). On the theory of scales of measurement. *Science*, 103(2684), 677-680. 测量尺度四分法的出处。【未核】

---

## B.4 模型论与规范

- Hodges, W. (1993). *Model Theory*. Cambridge University Press. 模型、理论、模型类的标准参考。v1 用它支撑签名与句子集，v2 只在词汇层面借用，不再依赖。【未核】
- Goguen, J. A., & Burstall, R. M. (1992). Institutions: Abstract model theory for specification and programming. *Journal of the ACM*, 39(1), 95-146. institution 理论。【未核】
- Stanford Encyclopedia of Philosophy. *Model Theory*. <https://plato.stanford.edu/entries/model-theory/>

---

## B.5 形式化方法与测试

- Claessen, K., & Hughes, J. (2000). QuickCheck: A lightweight tool for random testing of Haskell programs. *ICFP 2000*. <https://dl.acm.org/doi/10.1145/351240.351266>
- Hypothesis 文档。<https://hypothesis.readthedocs.io/>
- Z3。 <https://github.com/Z3Prover/z3>
- TLA+。 <https://lamport.azurewebsites.net/tla/tla.html>
- PRISM。 <https://www.prismmodelchecker.org/>
- Lean。 <https://lean-lang.org/>

---

## B.6 现实机制来源

完整清单见 [`../研究/抽卡机制-产业与专利调研.md`](../研究/抽卡机制-产业与专利调研.md) 第 9 节，按 T1 至 T5 分层。本目录只重复最常用的四条 T1：

- miHoYo。《原神》祈愿概率公示。<https://webstatic.mihoyo.com/hk4e/event/official-gacha-probability/index.html>
- miHoYo。《崩坏：星穹铁道》跃迁概率公示。<https://sr.mihoyo.com/news/public?code=R29D6QG9QN>
- 鹰角网络（2019-04-29）。《明日方舟》手游随机抽取类玩法概率公示。<https://ak.hypergryph.com/news/201904370.html>
- Cygames（2016-02-24）。『グランブルーファンタジー』今後の方針に関するお知らせ。<https://www.cygames.co.jp/news/id-15161/>

赛马娘的 200 兑换点只有媒体转述，属 T5，不列为 T1 来源。

---

## B.7 引用状态

- 【事实】B.6 的四条链接来自调研文档的 T1 清单，该文档已核对可访问性。
- 【判断】B.2 至 B.5 的条目是通行引用，适合作为入门指引，不适合作为精确页码引用。
- 【待验证】所有标【未核】的条目，若要写进正式论文，需要逐条核对版本、页码与定理编号。
