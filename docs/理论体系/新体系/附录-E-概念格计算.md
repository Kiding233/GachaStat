# 附录 E 概念格计算示例

> 状态：v0.1，2026-11-09。
> 定位：把附录 C 的形式背景实际算一遍，给出概念与覆盖边。
> 脚本：[`tools/research/formal_context.py`](../../../tools/research/formal_context.py)。

---

## E.1 形式背景

模型集合：

\[
G=\{\mathrm{C},\mathrm{WR},\mathrm{NR},\mathrm{CB},\mathrm{BG}\}.
\]

句子集合：

\[
\mathcal L=\{\mathrm{S1},\dots,\mathrm{S8}\}.
\]

满足矩阵见 [`附录-C-案例.md`](附录-C-案例.md)。

---

## E.2 计算命令

```text
python tools/research/formal_context.py
```

脚本只读内置矩阵，不修改文件。

---

## E.3 输出

```text
objects=5 attributes=8 concepts=8

--- concepts ---
C01 | extent={} | intent={S1,S2,S3,S4,S5,S6,S7,S8}
C02 | extent={BG} | intent={S1,S2,S7}
C03 | extent={C} | intent={S1,S2,S3,S4,S5,S8}
C04 | extent={CB} | intent={S1,S2,S4,S6}
C05 | extent={C,CB} | intent={S1,S2,S4}
C06 | extent={C,WR} | intent={S1,S2,S5,S8}
C07 | extent={C,NR,WR} | intent={S1,S2,S8}
C08 | extent={BG,C,CB,NR,WR} | intent={S1,S2}

--- cover edges ---
C01 -> C02
C01 -> C03
C01 -> C04
C02 -> C08
C03 -> C05
C03 -> C06
C04 -> C05
C05 -> C08
C06 -> C07
C07 -> C08
```

---

## E.4 读法

### E.4.1 顶层

C08 是顶层概念：

- 外延：所有模型；
- 内涵：\(\{\mathrm{S1},\mathrm{S2}\}\)。

所以共同理论是：

\[
T_{\cap}=\{\mathrm{S1},\mathrm{S2}\}.
\]

在当前模型集合下，最根本的句子是“状态有限”和“有抽卡动作”。

### E.4.2 底层

C01 是底层概念：

- 外延：空集；
- 内涵：所有句子。

它表示没有模型满足所有句子。

### E.4.3 分支

- C02 是 bingo 分支；
- C03 是代码模型族分支；
- C04 是棋盘格分支；
- C05 是代码模型族与棋盘格的共同分支；
- C06 是代码模型族与有放回分支；
- C07 是代码模型族、有放回、无放回的共同分支。

### E.4.4 非树结构

覆盖边显示这是有向无环图，不是树：

- C03 同时连到 C05 和 C06；
- C05 和 C06 都连到 C08。

所以：

\[
\boxed{
\text{分类图是概念格，不是树。}
}
\]

---

## E.5 方法意义

1. 分类图可以由矩阵算出，不靠手画；
2. 共同理论是顶层内涵；
3. 分支句子是覆盖边对应的新增句子；
4. 换模型集合或句子集合，概念格会变。

---

## E.6 局限

- 这是 5 个模型、8 个句子的玩具例子；
- 真实代码模型族需要更多模型实例与句子；
- 概念数可能指数增长，需要限制模型集与句子集；
- 概率句子不能只用布尔满足，需要单独的分布层。

---

## E.7 下一步

1. 把代码模型族的具体配置实例加入 \(G\)；
2. 把 A 至 J 句子加入 \(\mathcal L\)；
3. 用脚本计算概念格；
4. 把结果写入理论偏序；
5. 用属性探索补句子。
