# 附录 A 符号表

> 状态：v0.1，2026-11-09。
> 定位：新体系符号索引。符号先在此登记，正文首次出现时再定义。

---

## A.1 对象层

| 符号 | 含义 |
|---|---|
| \(\mathbb T\) | 事件序号轴，\(\mathbb T=\mathbb N_0\) |
| \(\mathcal S\) | 状态空间 |
| \(\mathcal A\) | 动作空间 |
| \(\Delta(\cdot)\) | 概率测度集合 |
| \(\Theta\) | 机制参数空间 |
| \(\Pi\) | 策略参数空间 |
| \(\Psi\) | 分析参数空间 |
| \(\mu_0\) | 初始分布 |
| \(K_\theta\) | 机制核 |
| \(\pi_\phi\) | 策略 |
| \(X\) | 轨道空间 |
| \(P_{\theta,\phi}\) | 轨道分布 |
| \(M_{\theta,\phi}\) | 受控模型 |

## A.2 轨道映射与统计泛函

| 符号 | 含义 |
|---|---|
| \(\mathcal Y\) | 特征空间 |
| \(\Phi\) | 轨道映射 |
| \(\mathcal D\) | 轨道表示空间 |
| \(\kappa\) | 轨道表示映射 |
| \(e\) | 读出映射 |
| \(g\) | 轨道泛函，\(g=e\circ\kappa\) |
| \(T\) | 统计泛函 |
| \(\mathcal Z\) | 目标空间 |
| \(\tau\) | 目标，\(\tau(M,\Phi,T)=T(\Phi_\#P_M)\) |

## A.3 元层

| 符号 | 含义 |
|---|---|
| \(\Sigma\) | 签名 |
| \(\operatorname{Sen}(\Sigma)\) | 句子集合 |
| \(\mathcal T\) | 理论 |
| \(\mathcal M\) | 模型类 |
| \(\operatorname{Mod}(\mathcal T)\) | 理论 \(\mathcal T\) 的模型类 |
| \(\operatorname{Th}(M)\) | 模型 \(M\) 的完全理论 |
| \(\models\) | 满足关系 |
| \(\sim\) | 等价关系 |
| \(\sim_{\mathrm{dist}}\) | 分布等价 |
| \(\sim_{\mathcal G}\) | 观测等价 |
| \(\mathcal L_{\mathrm{cat}}\) | 有限句子目录 |
| \(T_{\max}(M)\) | 有限目录下的最强理论 |

## A.4 模型族与实验

| 符号 | 含义 |
|---|---|
| \(F\) | 模型族映射 |
| \(\Theta_C\) | 代码参数空间 |
| \(F_C\) | 代码模型族 |
| \(E\) | 实验族或响应 |
| \(\widehat E_N\) | 响应估计量 |
| \(\Gamma\) | 耦合 |
| \(R_k\) | 算法状态 |

## A.5 实现

| 符号 | 含义 |
|---|---|
| \(\alpha\) | 状态抽象映射 |
| \(\alpha_{\mathcal A}\) | 动作抽象映射 |
| \(\alpha^*\) | 轨道抽象映射 |
| \(\alpha^*_{\mathrm{stop}}\) | 停止轨道抽象映射 |
| \(\varsigma_c,\varsigma\) | 代码与理论的停时 |
| \(r_c,r\) | 代码与理论的停止原因 |
| \(\rho\) | 轨道表示翻译映射 |
| \(\kappa_c,e_c\) | 代码表示映射与代码读出映射 |
| \(C\models_{(\alpha,\rho)}\mathcal T\) | 代码实现理论 |

## A.6 形式背景

| 符号 | 含义 |
|---|---|
| \(G\) | 模型集合 |
| \(\mathcal L\) | 句子集合 |
| \(I\) | 满足关系 |
| \(A'\) | 模型集合的共同句子 |
| \(B'\) | 句子集合的模型集合 |
| \((A,B)\) | 形式概念 |
| \(\mathfrak B(G,M,I)\) | 概念格 |
| \(\mathbb K_{\mathrm{mv}}=(G,M,W,J)\) | 多值背景 |
| \(\mathbb S_m=(W_m,M_m,I_m)\) | 参数 \(m\) 的尺度 |
| \(P\) | 伪内涵 |
| \(P''\) | 属性集合的闭包 |
| \(\operatorname{Imp}(\mathbb K)\) | 蕴含基 |

## A.7 层级

| 符号 | 含义 |
|---|---|
| \(\mathcal T_{\mathrm{platform}}\) | 平台层句子 |
| \(\mathcal T_{\mathrm{mech}}\) | 机制层句子 |
| \(\mathcal T_{\mathrm{prob}}\) | 分布层句子（待建） |
| `unknown` | 本地来源未给出的参数值 |
