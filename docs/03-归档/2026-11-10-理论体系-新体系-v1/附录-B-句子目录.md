# 附录 B 句子目录

> 状态：v0.1，2026-11-09。
> 定位：A 至 J 簇句子索引。A 至 D 的详细字段见 [`../_临时-句子目录-A-D-2026-11-09.md`](../../理论体系/_临时-句子目录-A-D-2026-11-09.md)。
> 说明：状态“采用”表示进入基础模型；“候选”表示待验证或待实现。

---

## B.1 A 簇：存在与可测

| id | 句子 | 状态 |
|---|---|---|
| A-01 | \((\mathcal S,\Sigma_{\mathcal S})\) 是标准 Borel 空间 | 采用 |
| A-02 | \((\mathcal A,\Sigma_{\mathcal A})\) 是标准 Borel 空间 | 采用 |
| A-03 | \(\mathbb T=\mathbb N_0\) | 采用 |
| A-04 | \(\mu_0\in\Delta(\mathcal S)\) | 采用 |
| A-05 | \(K_\theta:\mathcal S\times\mathcal A\to\Delta(\mathcal S)\) 可测 | 采用 |
| A-06 | \(\pi_\phi:\mathcal S\to\Delta(\mathcal A)\) 可测 | 采用 |
| A-07 | \(X=\mathcal S^{\mathbb T}\) 配乘积 \(\sigma\)-代数 | 采用 |
| A-08 | 轨道分布 \(P_{\theta,\phi}\) 存在且唯一 | 采用 |
| A-09 | 有限前缀相容 | 采用 |

## B.2 B 簇：概率核与轨道分布

| id | 句子 | 状态 |
|---|---|---|
| B-01 | \(K_\theta(s,a)(\mathcal S)=1\) | 采用 |
| B-02 | \(\mu_0(\mathcal S)=1\) | 采用 |
| B-03 | \(\pi_\phi(s)(\mathcal A)=1\) | 采用 |
| B-04 | 马尔可夫性 | 采用 |
| B-05 | \(P_{\theta,\phi}\) 是马尔可夫链的分布 | 采用 |
| B-06 | 策略随机化与转移随机化条件独立 | 采用 |
| B-07 | 随机流分离 | 候选 |
| B-08 | 奖励 id 不折叠概率质量 | 候选 |

## B.3 C 簇：状态结构

| id | 句子 | 状态 |
|---|---|---|
| C-01 | \(\mathcal S\cong\mathcal R\times\mathcal Q\times\mathcal W\times\mathcal H\times\mathcal E\) | 采用 |
| C-02 | \(\mathcal R\subseteq\mathbb R_{\ge0}^{m}\) | 采用 |
| C-03 | 保底状态是有限乘积 | 采用 |
| C-04 | \(\mathcal W\subseteq\mathbb R_{\ge0}\) | 采用 |
| C-05 | \(\mathcal H\subseteq\mathbb N^{\mathcal C}\) | 采用 |
| C-06 | 初始持有进入初始状态 | 采用 |
| C-07 | 状态分量可测 | 采用 |
| C-08 | 状态有限性 | 候选 |
| C-09 | 池键空间全限定 | 候选 |

## B.4 D 簇：动作结构

| id | 句子 | 状态 |
|---|---|---|
| D-01 | \(\mathcal A=\mathcal A_{\mathrm{draw}}\sqcup\mathcal A_{\mathrm{wait}}\sqcup\mathcal A_{\mathrm{other}}\) | 采用 |
| D-02 | \(\mathcal A_{\mathrm{draw}}=\mathcal P\times\mathbb N_{>0}\) | 采用 |
| D-03 | \(\mathcal A_{\mathrm{wait}}\cong\mathbb R_{>0}\) | 采用 |
| D-04 | \(\mathcal A_{\mathrm{other}}\) 包含切换与取消 | 采用 |
| D-05 | \(A(s)\subseteq\mathcal A\) 可测且非空 | 采用 |
| D-06 | 等待时长严格正 | 采用 |
| D-07 | 等待推进时间 | 采用 |
| D-08 | 抽卡不推进时间 | 采用 |
| D-09 | 动作效果由核给出 | 采用 |
| D-10 | 等待分段不变性 | 候选 |
| D-11 | 等待收益结算时点 | 候选 |
| D-12 | 到期结算按时间顺序分组 | 候选 |

## B.5 E 簇：策略结构

| id | 句子 | 状态 |
|---|---|---|
| E-01 | \(\pi_\phi:\mathcal S\to\Delta(\mathcal A)\) 可测 | 采用 |
| E-02 | \(\pi_\phi(s)(\mathcal A)=1\) | 采用 |
| E-03 | 策略随机化与转移随机化条件独立 | 采用 |
| E-04 | 策略参数化 \(\phi\mapsto\pi_\phi\) | 采用 |
| E-05 | 策略可行动作约束 | 采用 |
| E-06 | 策略上下文可测 | 候选 |

## B.6 F 簇：停时与截断

| id | 句子 | 状态 |
|---|---|---|
| F-01 | 停时 \(\tau:X\to\mathbb N_0\cup\{\infty\}\) 可测 | 采用 |
| F-02 | \(\tau<\infty\) 几乎必然 | 候选 |
| F-03 | 截断映射 \(\operatorname{tr}_\tau:X\to X_\tau\) | 采用 |
| F-04 | 选择后轨道空间 \(X_\tau\) | 采用 |
| F-05 | 截面与选择映射 | 采用 |
| F-06 | 有限视界 \(T_N\) | 候选 |

## B.7 G 簇：轨道映射与统计泛函

| id | 句子 | 状态 |
|---|---|---|
| G-01 | \(\Phi:X\to\mathcal Y\) 可测 | 采用 |
| G-02 | \(\Phi\) 在模型类 \(\mathcal M_\Phi\) 上有定义 | 采用 |
| G-03 | \(\Phi=e\circ\kappa\) 因子化 | 采用 |
| G-04 | \(\Phi_\#P_M\in\Delta(\mathcal Y)\) 存在 | 采用 |
| G-05 | \(T:\Delta(\mathcal Y)\to\mathcal Z\) 有定义 | 采用 |
| G-06 | \(\tau(M,\Phi,T)=T(\Phi_\#P_M)\) | 采用 |
| G-07 | 目标可积或尾部受控 | 候选 |

## B.8 H 簇：等价

| id | 句子 | 状态 |
|---|---|---|
| H-01 | 分布等价 \(P_M=P_N\) | 采用 |
| H-02 | 观测等价 \(\Phi_\#P_M=\Phi_\#P_N\) | 采用 |
| H-03 | 行为等价或集总 | 候选 |

## B.9 I 簇：测试与覆盖

| id | 句子 | 状态 |
|---|---|---|
| I-01 | 测试是 \((\Phi,B)\) 二元组 | 采用 |
| I-02 | 测试集是有限测试集合 | 采用 |
| I-03 | 覆盖率是目标模型类模等价后包含在代码族模等价后 | 采用 |
| I-04 | 蜕变关系 | 候选 |

## B.10 J 簇：实验、耦合与算法

| id | 句子 | 状态 |
|---|---|---|
| J-01 | 实验族 \(E:\Theta_{\mathrm{mech}}\times\Pi\times\Psi\to\mathcal Z\) | 采用 |
| J-02 | 响应 \(E(\theta,\phi,\psi)=T_\psi(\Phi_\#P_{F(\theta,\phi)})\) | 采用 |
| J-03 | 耦合 \(\Gamma\in\mathcal C(P_M,P_N)\) | 采用 |
| J-04 | 共同随机数 | 候选 |
| J-05 | 算法状态 \(R_k\) | 采用 |
| J-06 | 续跑等价 | 候选 |

---

## B.11 统计

| 簇 | 条目数 | 采用 | 候选 |
|---|---|---|---|
| A | 9 | 9 | 0 |
| B | 8 | 6 | 2 |
| C | 9 | 7 | 2 |
| D | 12 | 9 | 3 |
| E | 6 | 5 | 1 |
| F | 6 | 4 | 2 |
| G | 7 | 6 | 1 |
| H | 3 | 2 | 1 |
| I | 4 | 3 | 1 |
| J | 6 | 4 | 2 |
| 合计 | 70 | 55 | 15 |
