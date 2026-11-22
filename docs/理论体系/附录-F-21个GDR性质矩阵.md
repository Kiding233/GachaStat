# 附录 F：21 个 GDR 的性质矩阵（代码核对版）

> 定位：把附录 E 的六轴加参数轴套到 21 个已注册 GDR 上，并用 `gacha_simulator/core/gdr.py` 的实际公式核对。
> 依据：`UNIFIED_GDR_REGISTRY` 与 `_gdr_*` 函数，2026-11-02 读取。
> 状态：公式已按代码核对；矩阵中的性质仍是首版判定，标“待核验”的需测试或证明。
> 用法：矩阵不是结论，是定理入口。同一列或同一行的模式才是理论。

---

## F.0 符号

| 记号 | 含义 |
|---|---|
| \(H_c\) | 最终持有数，\(H_c=I_c+C_c\)，含初始持有 |
| \(I_c\) | `initial_counts[c]`，初始持有 |
| \(C_c\) | `card_counts[c]`，本次新获得 |
| \(a_c\) | `target_specs[c]`，目标数量 |
| \(T\) | \(\sum_c a_c\) |
| \(R\) | `total_consumed[resource_id]` |
| \(D\) | `total_draws` |
| \(P\) | `pity_triggers` |
| \(Q_p\) | `pool_draw_counts[p]` |
| \(C_{p,c}\) | `pool_card_counts[p][c]` |
| \(K_{\mathrm{ssr}}\) | `ssr_ids` |
| \(O\) | 可达目标集合，由 `filter_target_specs_by_obtainable` 给出 |
| \(w^{\mathrm{des}}_c,w^{\mathrm{miss}}_c,w^{\mathrm{val}}_c\) | 三类权重 |

---

## F.1 实际公式

| # | GDR | 公式 | 含初始持有 |
|---|---|---|---|
| 1 | `target_achievement` | \(\dfrac{\sum_c\min(H_c,a_c)}{T}\)，\(T=0\) 时 0 | 是 |
| 2 | `target_achievement_obtainable` | 同 1，但 \(c\) 只取 \(O\) | 是 |
| 3 | `target_collection` | \(\dfrac{\lvert\{c:a_c>0,\ H_c>0\}\rvert}{\lvert\{c:a_c>0\}\rvert}\) | 是 |
| 4 | `target_collection_obtainable` | 同 3，但只取 \(O\) | 是 |
| 5 | `all_targets` | \(\prod_c\mathbf 1\{H_c\ge a_c\}\) | 是 |
| 6 | `all_targets_obtainable` | 同 5，但只取 \(O\) | 是 |
| 7 | `ssr_collection` | \(\dfrac{\lvert\{c\in K_{\mathrm{ssr}}:H_c>0\}\rvert}{\lvert K_{\mathrm{ssr}}\rvert}\) | 是 |
| 8 | `resource_remaining` | `final_resources[resource_id]` | 否 |
| 9 | `resource_consumed` | `total_consumed[resource_id]` | 否 |
| 10 | `extra_target` | \(\sum_c\max(H_c-a_c,0)\) | 是 |
| 11 | `non_pity_draws` | \(D-P\) | 否 |
| 12 | `pity_draws` | \(P\) | 否 |
| 13 | `resource_efficiency` | \(\dfrac{\sum_c\min(C_c,a_c)}{R}\)，\(R=0\) 时 0 | 否 |
| 14 | `resource_per_card` | \(\dfrac{R}{\sum_c\min(C_c,a_c)}\)，分母 \(\le0\) 时未定义（`GDRResult.undefined`，旧入口 `NaN`） | 否 |
| 15 | `per_pool_draw_rate` | \(\dfrac{\sum_p\sum_{c\in\mathrm{target}}C_{p,c}}{\lvert\{p:Q_p>0\}\rvert}\) | 否 |
| 16 | `weapon_character_ratio` | \(\dfrac{\sum_{w\mapsto c,\ C_c>0}C_w}{\sum_{c\in\mathrm{chars}}C_c}\) | 否 |
| 17 | `target_card_draws` | \(\sum_{c\in\mathrm{target}}C_c\) | 否 |
| 18 | `weighted_satisfaction` | \(\sum_c\big[\min(H_c,a_c)w^{\mathrm{des}}_c-\max(a_c-H_c,0)w^{\mathrm{miss}}_c\big]\) | 是 |
| 19 | `weighted_satisfaction_obtainable` | 同 18，但只取 \(O\) | 是 |
| 20 | `total_card_value` | \(\sum_c C_c w^{\mathrm{val}}_c\) | 否 |
| 21 | `draw_conversion_efficiency` | \(\dfrac{D_{\mathrm{draw}}\cdot c}{R}\)，\(D_{\mathrm{draw}}\) 为角色池抽数，零时回退 \(D\) | 否 |

零分母约定：1、3、5、7、13、15、16、21 在分母为零时返回 0；14 返回 \(\inf\)；其余按定义。

### F.1.1 代码位置（2026-11-02 读取）

| # | GDR | 函数 | 行号 |
|---|---|---|---|
| 1 | `target_achievement` | `_gdr_target_achievement` | 55–60 |
| 2 | `target_achievement_obtainable` | `_gdr_target_achievement_obtainable` | 300–304 |
| 3 | `target_collection` | `_gdr_target_collection` | 63–68 |
| 4 | `target_collection_obtainable` | `_gdr_target_collection_obtainable` | 307–311 |
| 5 | `all_targets` | `_gdr_all_targets` | 71–75 |
| 6 | `all_targets_obtainable` | `_gdr_all_targets_obtainable` | 314–318 |
| 7 | `ssr_collection` | `_gdr_ssr_collection` | 78–83 |
| 8 | `resource_remaining` | `_gdr_resource_remaining` | 86–89 |
| 9 | `resource_consumed` | `_gdr_resource_consumed` | 210–213 |
| 10 | `extra_target` | `_gdr_extra_target` | 92–100 |
| 11 | `non_pity_draws` | `_gdr_non_pity_draws` | 107–110 |
| 12 | `pity_draws` | `_gdr_pity_draws` | 113–114 |
| 13 | `resource_efficiency` | `_gdr_resource_efficiency` | 117–123 |
| 14 | `resource_per_card` | `_gdr_resource_per_card` | 192–207 |
| 15 | `per_pool_draw_rate` | `_gdr_per_pool_draw_rate` | 126–137 |
| 16 | `weapon_character_ratio` | `_gdr_weapon_character_ratio` | 140–152 |
| 17 | `target_card_draws` | `_gdr_target_card_draws` | 184–189 |
| 18 | `weighted_satisfaction` | `_gdr_weighted_satisfaction` | 155–171 |
| 19 | `weighted_satisfaction_obtainable` | `_gdr_weighted_satisfaction_obtainable` | 321–329 |
| 20 | `total_card_value` | `_gdr_total_card_value` | 174–181 |
| 21 | `draw_conversion_efficiency` | `_gdr_draw_conversion_efficiency` | 216–238 |

行号会随代码移动而漂移。补行号的目的是让文档能定位到函数，不是把行号当契约；更稳的做法是只写函数名，由 refcheck 或测试报告生成行号。

### F.1.2 单元测试样例

| 测试 | 构造 | 期望 | 锁定什么 |
|---|---|---|---|
| 目标达成含初始 | `initial_counts={A:1}`，`card_counts={A:1}`，`target_specs={A:2}` | 1.0 | 含初始持有 |
| 目标达成仅新获得 | 同上，但只取 `card_counts` | 0.5 | 两种口径的差异 |
| 收集率按支撑 | `initial_counts={A:1}`，`card_counts={B:1}`，目标 A、B | 1.0 | 只看是否出现，不看数量 |
| 全目标按数量 | `initial_counts={A:1}`，`card_counts={A:1}`，目标 A 数量 2 | 1.0 | 不是“种类出现” |
| 出卡效率仅新获得 | `initial_counts={A:1}`，`card_counts={A:1}`，目标 A 数量 2，`R=100` | 0.01 | 不含初始持有 |
| 每卡资源零获得 | `card_counts={A:0}`，`R=100` | `inf` | 未定义值 |
| 非保底抽数 | `total_draws=10`，`pity_triggers=3` | 7 | \(D-P\) |
| 每池出卡率 | 池 p1 有 10 抽、p2 有 0 抽，p1 目标出卡 5 | 5.0 | 分母是“有抽数池数” |
| 抽数转化效率 | 角色池 10 抽、其他池 5 抽，`R=1600`，成本 160 | 1.0 | 只算角色池 |
| 专武角色比 | 角色 \(C=2\)、武器 \(C=1\)，映射存在 | 0.5 | 角色有获得才计武器 |

这些测试不验证“机制是否正确”，只验证“公式是否按文档口径计算”。机制正确性属于另一层验证。

---

## F.2 矩阵

| # | GDR | D | C | S | R | O | P | \(\Psi\) | 备注 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `target_achievement` | D5 终端持有 | C0 截断比值 | S1 时间 | R0 阶梯 | O1 在线 | P1 敏感 | \(\Psi\)1 目标数量 | 含初始持有 |
| 2 | `target_achievement_obtainable` | D5 + 可达 | C0 截断比值 | S1 时间 | R0 阶梯 | O1 在线 | P1 敏感 | \(\Psi\)1 目标数量 + 池日程 | 分母只含可达 |
| 3 | `target_collection` | D5 支撑集 | C0 支撑比值 | S1 时间 | R0 阶梯 | O1 在线 | P1 敏感 | \(\Psi\)1 目标数量 | 含初始持有 |
| 4 | `target_collection_obtainable` | D5 + 可达 | C0 支撑比值 | S1 时间 | R0 阶梯 | O1 在线 | P1 敏感 | \(\Psi\)1 目标数量 + 池日程 | 分母只含可达 |
| 5 | `all_targets` | D5 终端持有 | C0 指示 | S1 时间 | R0 二元 | O1 在线 | P1 敏感 | \(\Psi\)1 目标数量 | 含初始持有 |
| 6 | `all_targets_obtainable` | D5 + 可达 | C0 指示 | S1 时间 | R0 二元 | O1 在线 | P1 敏感 | \(\Psi\)1 目标数量 + 池日程 | 分母只含可达 |
| 7 | `ssr_collection` | D5 支撑集 | C0 支撑比值 | S1 时间 | R0 阶梯 | O1 在线 | P1 敏感 | \(\Psi\)1 `ssr_ids` | 含初始持有 |
| 8 | `resource_remaining` | D5 终值 | C5 线性 | S1 时间 | R1 连续 | O2 流式 | P1 敏感 | \(\Psi\)1 资源类型 | 只看终值 |
| 9 | `resource_consumed` | D5 终值 | C5 线性 | S1 时间 | R1 连续 | O2 流式 | P1 敏感 | \(\Psi\)1 资源类型 | 越低越好 |
| 10 | `extra_target` | D4 计数 | C0 分段可加 | S1 时间 | R0 计数 | O2 流式 | P1 敏感 | \(\Psi\)1 目标数量 | 含初始持有 |
| 11 | `non_pity_draws` | D4 计数 | C5 线性 | S1 时间 | R0 计数 | O2 流式 | P1 敏感 | \(\Psi\)0 无 | \(D-P\) |
| 12 | `pity_draws` | D4 计数 | C5 线性 | S1 时间 | R0 计数 | O2 流式 | P1 敏感 | \(\Psi\)0 无 | \(P\) |
| 13 | `resource_efficiency` | D4 计数 | C0 比值 | S1 时间 | R0 可测/跳变 | O2 流式 | P1 敏感 | \(\Psi\)1 资源类型 | 仅新获得 |
| 14 | `resource_per_card` | D4 计数 | C0 比值 | S1 时间 | R0 可测/`inf` | O2 流式 | P1 敏感 | \(\Psi\)1 资源类型 | 仅新获得；越低越好 |
| 15 | `per_pool_draw_rate` | D4 池级计数 | C0 比值 | S0 池标签 | R0 可测/跳变 | O1 在线 | P1 敏感 | \(\Psi\)1 池集合 + 目标 | 需池标签 |
| 16 | `weapon_character_ratio` | D4 类型计数 | C0 比值 | S0 类型映射 | R0 可测/跳变 | O2 流式 | P1 敏感 | \(\Psi\)1 武器-角色映射 | 仅新获得 |
| 17 | `target_card_draws` | D4 计数 | C5 线性 | S1 时间 | R0 计数 | O2 流式 | P1 敏感 | \(\Psi\)1 目标数量 | 仅新获得 |
| 18 | `weighted_satisfaction` | D5 终端持有 | C5 分段线性 | S1 时间 | R1 连续 | O2 流式 | P1 敏感 | \(\Psi\)1 目标 + 权重 | 含初始持有 |
| 19 | `weighted_satisfaction_obtainable` | D5 + 可达 | C5 分段线性 | S1 时间 | R1 连续 | O2 流式 | P1 敏感 | \(\Psi\)1 目标 + 权重 + 池日程 | 含初始持有 |
| 20 | `total_card_value` | D4 计数 | C5 线性 | S1 时间 | R1 连续 | O2 流式 | P1 敏感 | \(\Psi\)1 卡值权重 | 仅新获得 |
| 21 | `draw_conversion_efficiency` | D4 计数 | C0 比值 | S1 时间 | R0 可测/跳变 | O2 流式 | P1 敏感 | \(\Psi\)1 资源类型 + 每抽成本 | 固定 `draw_resource` |

读表约定：C0 表示“没有结合或可加结构”，比值型 GDR 标 C0 不是“不可组合”，而是组合算子不是加法；C5 线性只对固定截断区间成立。R0 可测/跳变表示零分母或分段跳变，不能直接套 delta 方法。

---

## F.3 代码核对发现

1. **“含初始持有”与“仅新获得”不一致。** 1、2、3、4、5、6、7、10、18、19 使用 `_holding`，含初始持有；13、14、16、17、20 直接使用 `card_counts`，只算新获得。同名“目标卡”在不同 GDR 里口径不同，必须在文档和 UI 里写清。
2. **零分母约定不统一。** 13、15、16、21 返回 0；14 返回 `inf`；1、3、7 在目标为空时返回 0。未定义值不能混进同一张分布图。
3. **`draw_conversion_efficiency` 固定使用 `draw_resource`，不读取 `resource_id`。** 多资源场景下这是硬编码，不能按资源类型展开。
4. **`per_pool_draw_rate` 的分母是“有抽数的池数”，不是“池数”。** 没有抽数的池不进入分母。
5. **`weapon_character_ratio` 的武器计数有条件：** 只有对应角色 \(C_c>0\) 时，武器 \(C_w\) 才计入分子。
6. **`target_achievement` 与 `target_collection` 的差别是“数量满足”与“种类出现”。** 前者用 \(\min(H_c,a_c)\)，后者只看 \(H_c>0\)。
7. **`all_targets` 是逐卡数量全部满足，不是“目标种类全部出现”。**
8. **`non_pity_draws` 的 \(P\) 是“本抽使某保底回到初始状态”的重置事件数，不是“被保底改动的抽数”。**

---

## F.4 公式是否都写进文档

此前没有。附录 B 只有 key、值域、定向、权重和一句话说明，没有逐条公式。本附录 F.1 是第一次把 21 个公式完整写入理论文档。

仍需补：

1. 每个公式的代码行号或函数名；
2. 每个公式的零分母与未定义值约定；
3. “含初始持有/仅新获得”口径；
4. 公式与 02 §2.2.4 未定义值约定的一致性；
5. 公式与附录 B 目录的自动同步。

---

## F.5 待核验

1. `target_achievement` 的 \(T=0\) 分支与空目标语义。
2. `ssr_collection` 在 `ssr_ids` 为空时返回 0 是否符合语义。
3. `resource_efficiency` 使用 \(C_c\) 而非 \(H_c\) 是否有意。
4. `resource_per_card` 零获得时如何进入统计泛函（现由批次门与联合 GDR 处理）。
5. `per_pool_draw_rate` 的“有抽数池数”是否是想要的归一化。
6. `weapon_character_ratio` 的条件计数是否符合“专武率”语义。
7. `draw_conversion_efficiency` 的 `pool_types` 默认“角色”是否合理。
8. 所有 S1 时间置换不变性是否被公式实际保证。
9. 所有 O2 流式性是否被流式实现支持。
10. 是否存在可标 P2 的 GDR。

---

## F.6 下一步

1. 用代码生成 F.1 公式表，避免手写漂移。
2. 给每个公式补“代码函数 + 行号 + 单元测试”。
3. 把“含初始持有/仅新获得”做成显式字段，而不是隐含约定。
4. 统一零分母与 `inf` 的语义，接入 03 的未定义值处理。
5. 把矩阵接入 05 的 O31，做自动化性质测试。

---

## F.7 候选 GDR（未注册）

下面不是已实现 GDR，而是从性质组合得到的候选。标注“统计目标”的条目不是轨道泛函，不能混进 GDR 目录。

| 候选 | 定义 | 性质组合 | 意义 | 注意 |
|---|---|---|---|---|
| 预算内成功率 | \(\mathbf 1\{\text{目标达成且 }R\le B\}\) | 终端集合 + 资源 + 指示 | 预算约束下的成功概率 | 二元、不可加 |
| 达标时间 | \(\min\{t:\text{目标达成}\}\) | 前缀 + 停时 | 多快完成 | 需要停时约定 |
| 预算耗尽概率 | \(\mathbf 1\{R\text{ 在达标前耗尽}\}\) | 资源 + 首达 | 预算风险 | 与失败事件相关 |
| 资源到期损耗率 | \(\frac{\text{到期清零或转换中作废的量}}{\text{总获得资源}}\) | 生命周期 + 比值 | 到期造成的损失 | 需新增 `expired` 字段 |
| 资源可用率（流动性） | \(\frac{\sum_j B_{j,t}\mathbf 1\{e_j-t\ge \tau_{\text{next draw}}\}}{\sum_j B_{j,t}}\) | 生命周期 + 状态 + 比值 | 当前余额中有多少能在到期前用掉 | 需定义 \(\tau_{\text{next draw}}\) 与池可用性 |
| 标签覆盖率 | \(\sum_l w_l\mathbf 1\{l\text{ 被覆盖}\}\) | 标签 + 加权覆盖 | 配队/功能覆盖 | 次模，可贪心 |
| 角色完整度 | \(\frac{\text{已填角色槽}}{\text{总角色槽}}\) | 集合 + 覆盖 | 队伍完整度 | 需要槽位定义 |
| 类型多样性 | \(-\sum_j p_j\log p_j\) | 计数 + 熵 | 出卡多样性 | 非线性、置换不变 |
| 卡值基尼 | \(\mathrm{Gini}(\{v_c:c\in A\})\) | 集合 + 不等式 | 价值分布不均 | 需要卡值 |
| 协同增益 | \(V(A)-\sum_{c\in A}v(c)\) | 集合函数 + Möbius | 组合协同 | 需要交互项 |
| 目标 Shapley | \(\phi_c=\sum_{B\ni c}\hat V(B)/|B|\) | 集合函数 + 归因 | 单卡边际贡献 | 计算随卡集增长 |
| nk-平均队伍价值 | \(\mathbb E[V(T_1,\dots,T_n)]\) | 集合 + 平均 | 多队伍平均表现 | 需要队伍约束 |
| nk-最高队伍价值 | \(\max V(T_1,\dots,T_n)\) | 集合 + 最大 | 最优多队伍配置 | 组合优化 |
| 继承保底价值 | 反事实成本差 | 多池状态 + 反事实 | 继承的实际价值 | 需要反事实基线 |
| 等待期权价值 | 等未来池 vs 现在抽的差 | 外生过程 + 最优停止 | 等待的价值 | 需要未来日程 |
| 策略后悔 | \(g(\pi)-g(\pi^\*)\) | 策略 + 比较 | 决策质量 | 需最优策略基线 |
| 轨道回撤 | \(\max_{s\le t}G_s-G_t\) | 前缀过程 + 尾部 | 过程风险 | 需要 GDR 值过程 |
| 最坏情形满意度 | \(\min_{\text{scenario}}g\) | 模型集 + 最小 | 稳健性 | 需要模型集 |
| 披露校准误差（统计目标） | \(\lvert\hat p-p_{\text{disclosed}}\rvert\) | 推断 + 披露 | 公示核验 | 不是 GDR |
| 审计功效（统计目标） | \(P(\text{拒绝违规}\mid\text{违规})\) | 检验 + 设计 | 监管审计 | 不是 GDR |

“资源流动性”原来的公式只是占位，不精确。原因：

1. “到期前可用资源”依赖未来抽卡时点与池子可用性，不是单纯余额；
2. 当前 `_settle_resource_expiry` 把到期清零/转换记入 `total_consumed`，所以 `resource_consumed` 混入了到期结算，不能直接当“抽卡消耗”；
3. 要算“到期损耗率”，需要新增 `expired` 或 `settled_by_expiry` 字段，把到期结算与抽卡消费分开。

因此候选表拆成两个：**资源到期损耗率**是路径结果，**资源可用率（流动性）**是状态口径。

【判断】最值得优先注册的候选是：预算内成功率、达标时间、资源到期损耗率、标签覆盖率、协同增益、nk-最高队伍价值、策略后悔。它们分别补上了“预算、时间、生命周期、标签、交互、多队伍、决策质量”七个空白。

---

## F.8 资源剩余谷峰比（候选）

### F.8.1 定义

设资源类型 \(j\) 在时刻 \(t\) 的余额为 \(R_{j,t}\ge0\)，时间范围为 \(0\le t\le T\)。定义

$$
\kappa_j
=
\frac{\min_{0\le t\le T}R_{j,t}}
{\max_{0\le t\le T}R_{j,t}}.
$$

多资源可以按固定权重聚合成一个总余额：

$$
R_t=\sum_{j\in\mathcal J}w_jR_{j,t},
\qquad
\kappa=\frac{\min_tR_t}{\max_tR_t}.
$$

分位版本：

$$
\kappa_{j,\alpha}
=
\frac{Q_\alpha(\{R_{j,t}\})}
{Q_{1-\alpha}(\{R_{j,t}\})},
\qquad
0<\alpha<0.5.
$$

### F.8.2 名字与含义

- 正式名：**资源剩余谷峰比**。
- 别名：资源最低最高比、trough-to-peak ratio。
- 含义：最低剩余相对于最高剩余的保留比例。
- 补口径：**资源剩余峰谷损失率**

$$
\ell=1-\kappa.
$$

【判断】这个名字比“资源余量保持率”好，因为“谷峰比”直接说明是谷值除以峰值，计算过程和方向都能一眼看出。

### F.8.3 边界约定

1. \(\max_tR_t=0\) 时无定义；不能返回 0 或 1，必须标记为未定义。
2. \(\min_tR_t=0\) 时 \(\kappa=0\)。
3. 分位版本分母 \(Q_{1-\alpha}=0\) 时无定义。
4. 资源余额为负时，先取正部 \(R_t^+=\max(R_t,0)\)，或平移后再算。
5. 多资源聚合权重必须固定并显式记录；权重变化会改变指标含义。

### F.8.4 性质

| 轴 | 判定 | 理由 |
|---|---|---|
| D 依赖 | D1 前缀 | 需要到 \(T\) 为止的资源值 |
| C 组合 | C0 任意 | 最小值、最大值都不可加 |
| S 对称 | S1 时间 | 只依赖资源值的集合，不依赖顺序 |
| R 正则 | R0 可测 | 在 \(\max=0\) 处跳变 |
| O 计算 | O2 流式 | 只需维护 running min 与 running max |
| P 决策 | P1 敏感 | 策略变化会改变资源轨迹 |
| \(\Psi\) 参数 | \(\Psi\)1 资源类型/聚合权重 | 多资源需要权重 |

注意：它不是回撤率。回撤率依赖时间顺序；谷峰比只依赖资源值集合，时间置换不变。

### F.8.5 实现要求

当前 21 个 GDR 注册表里没有这个指标。要算它，需要以下之一：

1. 逐抽资源余额序列；
2. 流式 running min/max；
3. 从 `initial_resources`、逐抽 `draw_resources_consumed/gained`、等待收益与到期结算重放余额。

当前 `CompactResult` 只有最终资源、逐抽资源增减和总量字段；到期结算还会改变余额。因此它只能作为候选，不能直接注册。

### F.8.6 与“资源可用率”的区别

- 资源剩余谷峰比：资源余额的**范围**，回答“最低点相对最高点保留了多少”。
- 资源可用率：资源能否在到期前用掉，回答“当前余额有多少是真正可用的”。

两者不是同一个指标，不能互相替代。
