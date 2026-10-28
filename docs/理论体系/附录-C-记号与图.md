# 附录 C：记号与图

> 定位：记号索引、类型表、核心图的 TikZ 源码。
> 图的可编译文件：[theory-map.tex](../assets/theory-map.tex)；等价 SVG：[theory-map.svg](../assets/theory-map.svg)。

---

## C.1 记号索引

| 记号 | 类型 | 含义 |
|------|------|------|
| $\mathcal T$ | 索引集 | 时间，离散或连续 |
| $\Omega$ | 路径空间 | 所有可能轨道 |
| $\mathcal F_t$ | 滤波 | 到 $t$ 为止的信息 |
| $X=(X_t)$ | 过程 | 抽卡过程 |
| $X_t$ | 状态 | $(R_t,H_t,Z_t,C_t)$ |
| $A_t$ | 动作 | 抽卡、等待、非抽卡 |
| $Y_t$ | 结果 | 出卡、稀有度、资源收支 |
| $E=(E_t)$ | 外生过程 | 卡池日程、收入、版本、信息 |
| $\mu_0$ | 初始分布 | 初始资源与持有 |
| $\theta$ | 机制参数 | 概率、保底、成本 |
| $\pi$ | 策略 | $I_t\to\mathcal A$ |
| $\tau$ | 停时 | 评价视界 |
| $P_{\theta,\pi,\tau}$ | 路径分布 | $\mathrm{Law}(X)$ |
| $K_\theta$ | 转移核 | 一步条件分布 |
| $\Psi_\delta$ | 归一化算子 | $(p+\delta)/\sum(p+\delta)$ |
| $\mathcal Y$ | 表示空间 | 实数、向量、序列、测度、矩阵 |
| $\Phi$ | 表示映射 | $\Omega\to\mathcal Y$ |
| $\Phi_*$ | 推前 | $\mathcal P(\Omega)\to\mathcal P(\mathcal Y)$ |
| $Q$ | 表示分布 | $\Phi_*P$ |
| $\hat P_N$ | 经验路径分布 | $N$ 条路径 |
| $\hat Q_N$ | 经验表示分布 | $\Phi_*\hat P_N$ |
| $T$ | 统计泛函 | $\mathcal P(\mathcal Y)\to\mathcal Z$ |
| $T(Q)$ | 估量 | 总体层面 |
| $T(\hat Q_N)$ | 统计量 | 样本层面 |
| $g$ | GDR 泛函 | $\Omega\to\mathbb R$ |
| $G$ | GDR 随机变量 | $g(X)$ |
| $F_G$ | GDR 分布 | $G$ 的分布 |
| $D_G$ | 有定义指示 | $\mathbf 1\{G\text{ 有定义}\}$ |
| $\mathrm{Gen}$ | 生成映射 | $(\theta,\pi,\tau)\mapsto P$ |
| $\mathrm{Emp}$ | 经验化映射 | $P\mapsto\hat P_N$，$Q\mapsto\hat Q_N$ |
| $W$ | 高斯过程 | delta 方法极限 |
| $\mathrm{CVaR}_\alpha(G)$ | 风险度量 | 条件尾部均值 |

---

## C.2 类型表

| 对象 | 类型 |
|------|------|
| 路径 | $\omega\in\Omega$ |
| 路径分布 | $P\in\mathcal P(\Omega)$ |
| 表示 | $\Phi(\omega)\in\mathcal Y$ |
| 表示分布 | $Q=\Phi_*P\in\mathcal P(\mathcal Y)$ |
| 经验路径分布 | $\hat P_N\in\mathcal P(\Omega)$ |
| 经验表示分布 | $\hat Q_N=\Phi_*\hat P_N\in\mathcal P(\mathcal Y)$ |
| 统计泛函 | $T:\mathcal P(\mathcal Y)\to\mathcal Z$ |
| 统计量 | $T(\hat Q_N)\in\mathcal Z$ |

### C.2.1 合法复合

- $\Phi_2\circ\Phi_1:\Omega\to\mathcal Y_1\to\mathcal Y_2$
- $h\circ\Phi:\Omega\to\mathcal Y\to\mathbb R$ 或 $\mathcal Z$
- $T\circ\Phi_*:\mathcal P(\Omega)\to\mathcal P(\mathcal Y)\to\mathcal Z$
- $T\circ\Phi_*\circ\hat P_N$：样本到目标

### C.2.2 非法复合

$T\circ\Phi$ 无定义。$\Phi$ 的值域是 $\mathcal Y$，$T$ 的定义域是 $\mathcal P(\mathcal Y)$。

### C.2.3 交换方块

$$
\hat Q_N=\Phi_*\hat P_N
=\frac1N\sum_{i=1}^N\delta_{\Phi(X_i)}.
$$

先表示再经验化，等于先经验化再推前。

---

## C.3 TikZ 源码

```latex
\documentclass[tikz,border=12pt]{standalone}
\usepackage{ctex}
\usepackage{amsmath,amssymb}
\usetikzlibrary{positioning,arrows.meta,calc}

\begin{document}
\begin{tikzpicture}[
  obj/.style={draw, rounded corners=2pt, align=center,
              minimum height=9mm, inner sep=5pt, fill=blue!4},
  arr/.style={->, thick, >=Stealth},
  lab/.style={font=\footnotesize, align=center},
  note/.style={font=\footnotesize, align=left},
]

\node[obj] (A) at (0,0)      {$(\theta,\pi,\tau)$};
\node[obj] (B) at (3.6,0)    {$P\in\mathcal P(\Omega)$};
\node[obj] (C) at (7.4,0)    {$Q\in\mathcal P(\mathcal Y)$};
\node[obj] (D) at (11.4,0)   {$\hat Q_N\in\mathcal P(\mathcal Y)$};
\node[obj] (E) at (14.4,0)   {$Z$};
\node[obj] (Bp) at (3.6,-2.8) {$\hat P_N\in\mathcal P(\Omega)$};

\draw[arr] (A) -- node[above,lab]{Gen}
                   node[below,lab]{$K_\theta,\ \pi,\ \tau$} (B);
\draw[arr] (B) -- node[above,lab]{$\Phi_*$}
                   node[below,lab]{$Q=P\circ\Phi^{-1}$} (C);
\draw[arr] (C) -- node[above,lab]{Emp}
                   node[below,lab]{$\hat Q_N$} (D);
\draw[arr] (D) -- node[above,lab]{$T$}
                   node[below,lab]{$T(\hat Q_N)$} (E);
\draw[arr] (B)  -- node[right,lab]{Emp} (Bp);
\draw[arr] (Bp) -- node[below,lab,sloped]{$\Phi_*$} (D);

\node[note, above=8pt of B]  {$\Phi:\Omega\to\mathcal Y$};
\node[note, below=8pt of C]  {$\Phi_*:\mathcal P(\Omega)\to\mathcal P(\mathcal Y)$};
\node[note, above=8pt of D]  {$T:\mathcal P(\mathcal Y)\to\mathcal Z$};

\node[draw, rounded corners, fill=green!4, align=left,
      anchor=north west, font=\footnotesize] at (-0.3,-4.4) {
  \textbf{合法复合}\\[2pt]
  $\Phi_2\circ\Phi_1:\ \Omega\to\mathcal Y_1\to\mathcal Y_2$\\
  $h\circ\Phi:\ \Omega\to\mathcal Y\to\mathbb R$\\
  $T\circ\Phi_*:\ \mathcal P(\Omega)\to\mathcal P(\mathcal Y)\to\mathcal Z$\\
  $T\circ\Phi_*\circ\hat P_N:\ \text{样本}\to Z$
};

\node[draw, rounded corners, fill=orange!4, align=left,
      anchor=north west, font=\footnotesize] at (7.6,-4.4) {
  \textbf{方块交换}\\[2pt]
  $\hat Q_N=\Phi_*\hat P_N
   =\dfrac1N\sum_{i=1}^{N}\delta_{\Phi(X_i)}$\\[2pt]
  $T(Q)$：估量\\
  $T(\hat Q_N)$：统计量
};

\end{tikzpicture}
\end{document}
```

编译：XeLaTeX，需要 `ctex`。无 `ctex` 时把中文标签改为英文。

---

## C.4 图例

| 符号 | 含义 |
|------|------|
| Gen | 生成：$(\theta,\pi,\tau)\mapsto P$ |
| $\Phi_*$ | 推前：$\mathcal P(\Omega)\to\mathcal P(\mathcal Y)$ |
| Emp | 经验化：$P\mapsto\hat P_N$，$Q\mapsto\hat Q_N$ |
| $T$ | 统计泛函：$\mathcal P(\mathcal Y)\to\mathcal Z$ |
| $\hat Q_N$ | 经验表示分布 |

---

## C.5 维护

1. 改图先改 `.tex`，再同步 SVG 与本文源码。
2. 记号新增时补 C.1 与 00-总纲 §0.3。
3. 图的类型关系是硬约束，不因展示方便而改。
4. 图的中文标签只在图例与正文解释，链上统一用拉丁符号 Gen、Emp、$\Phi_*$、$T$。
