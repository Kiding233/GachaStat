# 附录 C：记号与图

> 定位：记号索引、类型表、核心图的 TikZ 源码。
> 图的可编译文件：[theory-map.tex](../assets/theory-map.tex)；等价 SVG：[theory-map.svg](../assets/theory-map.svg)。
> 状态：2026-10-31 记号表与类型表已按 00 至 03 的新记号更新；`theory-map.tex` 与 `theory-map.svg` 已同步到新链。SVG 由 `tools/theory_map_svg.py` 生成，`.tex` 为 LaTeX 源。

---

## C.1 记号索引

| 记号 | 类型 | 含义 |
|------|------|------|
| \(\mathbb{T}=\mathbb{N}_0\) | 索引集 | 抽卡或行动序号 |
| \(\mathcal S\) | 状态空间 | 所有可能状态 |
| \(s=(c,q,z,w,r)\) | 状态 | 时钟、库存、保底、池子、机制特定状态 |
| \(\mathcal J\) | 物品类型集 | 资源、卡、凭证等 |
| \(q\in\mathbb{N}^{\mathcal J}\) | 库存向量 | 各物品数量 |
| \(\mathcal G\) | 保底状态空间 | 保底计数、大保底、定轨 |
| \(\rho\) | 角色标记 | 物品的资源、卡、凭证角色 |
| \(\mathcal A\) | 动作空间 | 抽卡、等待、切换、使用、停止 |
| \(\mathcal A(s)\) | 可行动作集 | 状态 \(s\) 下可行的动作 |
| \(\mu_0\) | 初始状态分布 | 路径起点 \(S_0\) 的分布 |
| \(\theta\in\Theta\) | 机制参数 | 概率、保底、成本 |
| \(K_\theta(s,a,B)\) | 转移核 | 一步条件分布 |
| \(\pi\) | 策略 | 信息状态到动作 |
| \(\mathcal H\) | 历史空间 | 状态与动作的有限序列 |
| \(\mathcal I_t\) | 信息集 | 时刻 \(t\) 决策者能分辨的事件 |
| \(E=(E_t)\) | 外生过程 | 卡池日程、收入、版本、公告 |
| \(\mathcal X=\mathcal S^{\mathbb{N}_0}\) | 路径空间 | 所有可能路径 |
| \(x=(s_0,s_1,\dots)\) | 路径 | 一条完整轨迹 |
| \(P_{\theta,\pi}\) | 路径分布 | 机制与策略诱导的分布 |
| \(S_n(x)=x_n\) | 坐标过程 | 从路径读第 \(n\) 步状态 |
| \(N\) | 样本量 | 模拟路径条数 |
| \(\hat P_N\) | 经验路径分布 | \(N\) 条路径的经验分布 |
| \(\mathcal Y\) | 特征空间 | 实数、向量、序列、矩阵 |
| \(\Phi:\mathcal X\to\mathcal Y\) | 路径映射 | 一条路径到一个特征 |
| \(\Phi_*P\) | 诱导特征分布 | 特征在 \(P\) 下的分布 |
| \(T:\mathcal M(\mathcal Y)\to\mathcal Z\) | 统计泛函 | 一个分布到一个数或向量 |
| \(\tau(P)=T(\Phi_*P)\) | 目标 | 总体层面的估量 |
| \(U_N:\mathcal X^N\to\mathcal Z\) | 统计量 | 样本的函数 |
| \(T(\Phi_*\hat P_N)\) | 估计量 | 样本层面的估计 |
| \(D_N\) | 流式累加器 | \(\mathrm{init}\oplus\Phi(x_1)\oplus\cdots\) |
| \(g:\mathcal X\to\mathbb R\) | 路径泛函 | 一条路径到一个实数 |
| \(G=g(X)\) | 路径泛函随机变量 | 路径泛函在路径分布下的取值 |
| \(F_G\) | \(G\) 的分布 | 路径泛函的分布 |
| \(D_G\) | 有定义指示 | \(\mathbf 1\{G\text{ 有定义}\}\) |
| \(\mathcal M(\mathcal X)\) | 概率分布族 | \(\mathcal X\) 上全体概率分布 |
| \(W\) | 高斯过程 | delta 方法极限 |
| \(\mathrm{CVaR}_\alpha(G)\) | 风险度量 | 条件尾部均值 |

---

## C.2 类型表

| 对象 | 类型 |
|------|------|
| 状态 | \(s\in\mathcal S\) |
| 路径 | \(x\in\mathcal X=\mathcal S^{\mathbb{N}_0}\) |
| 路径分布 | \(P_{\theta,\pi}\in\mathcal M(\mathcal X)\) |
| 路径映射 | \(\Phi:\mathcal X\to\mathcal Y\) |
| 诱导特征分布 | \(\Phi_*P\in\mathcal M(\mathcal Y)\) |
| 统计泛函 | \(T:\mathcal M(\mathcal Y)\to\mathcal Z\) |
| 目标 | \(\tau(P)=T(\Phi_*P)\in\mathcal Z\) |
| 统计量 | \(U_N:\mathcal X^N\to\mathcal Z\) |
| 经验路径分布 | \(\hat P_N\in\mathcal M(\mathcal X)\) |
| 估计量 | \(T(\Phi_*\hat P_N)\in\mathcal Z\) |

### C.2.1 合法复合

- 路径映射链：\(\Phi_2\circ\Phi_1:\mathcal X\to\mathcal Y_1\to\mathcal Y_2\)
- 路径映射后接函数：\(h\circ\Phi:\mathcal X\to\mathcal Y\to\mathbb R\) 或 \(\mathcal Z\)
- 推前后接泛函：\(T\circ\Phi_*:\mathcal M(\mathcal X)\to\mathcal M(\mathcal Y)\to\mathcal Z\)
- 样本到目标：\(T\circ\Phi_*\circ\hat P_N\)

### C.2.2 非法复合

\(T\circ\Phi\) 无定义。\(\Phi\) 的值域是 \(\mathcal Y\)，\(T\) 的定义域是 \(\mathcal M(\mathcal Y)\)。

### C.2.3 交换方块

$$
\Phi_*\hat P_N
=
\frac1N\sum_{i=1}^N\delta_{\Phi(x_i)}.
$$

先路径映射再经验化，等于先经验化再推前。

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

\node[obj] (A) at (0,0)      {$(\mathcal S,\mathcal A,\mu_0,K_\theta)$};
\node[obj] (B) at (4.6,0)    {$P_{\theta,\pi}\in\mathcal M(\mathcal X)$};
\node[obj] (C) at (9.4,0)    {$\Phi_*P_{\theta,\pi}\in\mathcal M(\mathcal Y)$};
\node[obj] (D) at (14.2,0)   {$\tau(P)=T(\Phi_*P)\in\mathcal Z$};
\node[obj] (Bp) at (4.6,-3.0) {$\hat P_N\in\mathcal M(\mathcal X)$};
\node[obj] (Cp) at (9.4,-3.0) {$\Phi_*\hat P_N\in\mathcal M(\mathcal Y)$};

\draw[arr] (A) -- node[above,lab]{机制}
                   node[below,lab]{$\mu_0,\ K_\theta,\ \pi$} (B);
\draw[arr] (B) -- node[above,lab]{$\Phi_*$}
                   node[below,lab]{$\Phi_*P$} (C);
\draw[arr] (C) -- node[above,lab]{$T$}
                   node[below,lab]{$T(\Phi_*P)$} (D);
\draw[arr] (B)  -- node[right,lab]{经验化} (Bp);
\draw[arr] (Bp) -- node[below,lab,sloped]{$\Phi_*$} (Cp);
\draw[arr] (Cp) -- node[below,lab,sloped]{$T$} (D);

\node[note, above=8pt of B]  {$\mathcal X=\mathcal S^{\mathbb{N}_0}$};
\node[note, below=8pt of C]  {$\Phi:\mathcal X\to\mathcal Y$};
\node[note, above=8pt of D]  {$T:\mathcal M(\mathcal Y)\to\mathcal Z$};

\node[draw, rounded corners, fill=green!4, align=left,
      anchor=north west, font=\footnotesize] at (-0.3,-5.0) {
  \textbf{合法复合}\\[2pt]
  $\Phi_2\circ\Phi_1:\ \mathcal X\to\mathcal Y_1\to\mathcal Y_2$\\
  $h\circ\Phi:\ \mathcal X\to\mathcal Y\to\mathbb R$\\
  $T\circ\Phi_*:\ \mathcal M(\mathcal X)\to\mathcal M(\mathcal Y)\to\mathcal Z$\\
  $T\circ\Phi_*\circ\hat P_N:\ \text{样本}\to\mathcal Z$
};

\node[draw, rounded corners, fill=orange!4, align=left,
      anchor=north west, font=\footnotesize] at (8.2,-5.0) {
  \textbf{方块交换}\\[2pt]
  $\Phi_*\hat P_N
   =\dfrac1N\sum_{i=1}^{N}\delta_{\Phi(x_i)}$\\[2pt]
  $T(\Phi_*P)$：目标\\
  $T(\Phi_*\hat P_N)$：估计量
};

\end{tikzpicture}
\end{document}
```

编译：XeLaTeX，需要 `ctex`。无 `ctex` 时把中文标签改为英文。

---

## C.4 图例

| 符号 | 含义 |
|------|------|
| 机制 | \((\mathcal S,\mathcal A,\mu_0,K_\theta)\)，策略 \(\pi\) 单独给出 |
| \(P_{\theta,\pi}\) | 路径分布 |
| \(\Phi_*\) | 推前：\(\mathcal M(\mathcal X)\to\mathcal M(\mathcal Y)\) |
| 经验化 | \(P_{\theta,\pi}\mapsto\hat P_N\)，\(\Phi_*P\mapsto\Phi_*\hat P_N\) |
| \(T\) | 统计泛函：\(\mathcal M(\mathcal Y)\to\mathcal Z\) |
| \(\tau(P)\) | 目标：\(T(\Phi_*P)\) |
| \(T(\Phi_*\hat P_N)\) | 估计量 |

---

## C.5 维护

1. 改图先改 `.tex` 与 `tools/theory_map_svg.py`，再同步 SVG 与本文源码。
2. 记号新增时补 C.1 与 [00-总纲 §0.5](00-总纲.md#05-记号)。
3. 图的类型关系是硬约束，不因展示方便而改。
4. 图的中文标签只在图例与正文解释，链上统一用拉丁符号。
5. SVG 由 `tools/theory_map_svg.py` 生成；`.tex` 为 LaTeX 源。两者均已按 C.3 更新。
