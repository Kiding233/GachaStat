# 附录 B：GDR 目录

> 定位：21 个已注册 GDR 的目录，供轨道映射层与方法族引用。
> 依据：`gacha_simulator/core/gdr.py` 的 `UNIFIED_GDR_REGISTRY`；分类参考 [GDR 系统理论](../01-活跃/subsystems/GDR系统/01-理论.md)。
> 注意：GDR 理论文档写 17 条、术语表写 13 条，代码是 21 条；以代码为准，文档待同步。

---

## B.1 目录

| key | 家族 | 值域 | 定向 | 权重 | 说明 |
|-----|------|------|------|------|------|
| `target_achievement` | 目标达成 | $[0,1]$ 有限格点 | 越高越好 | 无 | 截断计数，目标需求为分母 |
| `target_achievement_obtainable` | 目标达成 | $[0,1]$ | 越高越好 | 无 | 分母只含可达目标 |
| `target_collection` | 目标达成 | $[0,1]$ | 越高越好 | 无 | 种类收集率 |
| `target_collection_obtainable` | 目标达成 | $[0,1]$ | 越高越好 | 无 | 可达版本 |
| `all_targets` | 目标达成 | $\{0,1\}$ | 越高越好 | 无 | 全部目标达成 |
| `all_targets_obtainable` | 目标达成 | $\{0,1\}$ | 越高越好 | 无 | 可达版本 |
| `ssr_collection` | 目标达成 | $[0,1]$ | 越高越好 | 无 | 需 `ssr_ids` |
| `resource_remaining` | 资源 | 格点或连续 | 越高越好 | 无 | 单一 `draw_resource` |
| `resource_consumed` | 资源 | 格点或连续 | 越低越好 | 无 | 单一 `draw_resource` |
| `extra_target` | 目标达成 | 计数 | 越高越好 | 无 | 额外目标卡数 |
| `non_pity_draws` | 抽数 | 计数 | 越高越好 | 无 | 非保底出卡数 |
| `pity_draws` | 抽数 | 计数 | 越高越好 | 无 | 保底出卡数 |
| `resource_efficiency` | 效率 | $\mathbb R_+$ | 越高越好 | 无 | 比值，注意估量 |
| `resource_per_card` | 效率 | $\mathbb R_+\cup\{\inf\}$ | 越低越好 | 无 | 分母为零返回 `inf` |
| `per_pool_draw_rate` | 效率 | $\mathbb R_+$ | 越高越好 | 无 | 目标出卡数除以有抽数池数 |
| `weapon_character_ratio` | 效率 | $\mathbb R_+$ | 越高越好 | 无 | 需 `weapon_character_map` |
| `target_card_draws` | 抽数 | 计数 | 越高越好 | 无 | 不去重计数 |
| `weighted_satisfaction` | 加权 | $\mathbb R$ | 越高越好 | `desire+miss_cost` | 可加拟线性效用 |
| `weighted_satisfaction_obtainable` | 加权 | $\mathbb R$ | 越高越好 | `desire+miss_cost` | 可达版本 |
| `total_card_value` | 加权 | $\mathbb R$ | 越高越好 | `card_value` | 非目标卡默认权重问题 |
| `draw_conversion_efficiency` | 效率 | $\mathbb R_+$ | 越高越好 | 无 | 抽数乘成本除以资源消耗 |

---

## B.2 分类

### B.2.1 按值域

| 类 | 值域 | 指标 | 呈现 |
|----|------|------|------|
| 有限格点 | $\{k/T\}$ | `target_achievement`、`target_collection`、`ssr_collection` | 条形图 |
| 二元 | $\{0,1\}$ | `all_targets` | 成功率卡片、饼图 |
| 格点步长 | $R_0+k\Delta$ | `resource_remaining`、`resource_consumed` | 对齐分箱 |
| 近连续 | $\mathbb R_+$ | `resource_efficiency`、`per_pool_draw_rate`、`weapon_character_ratio`、`draw_conversion_efficiency` | FD 加 KDE |
| 加权 | $\mathbb R$ | `weighted_satisfaction`、`total_card_value` | FD 分箱 |
| 特殊 | $\mathbb R_+\cup\{\inf\}$ | `resource_per_card` | 先分离 `inf` |

### B.2.2 按定向

- 越低越好：`resource_consumed`、`resource_per_card`。
- 其余越高越好。
- 定向不是效用公理；它只是把指标统一成「越大越好」的约定。

### B.2.3 按权重

- 需要 `desire+miss_cost`：`weighted_satisfaction`、`weighted_satisfaction_obtainable`。
- 需要 `card_value`：`total_card_value`。
- 其余不需要用户权重。

---

## B.3 口径漂移

| 来源 | 条数 | 说明 |
|------|------|------|
| 代码 `UNIFIED_GDR_REGISTRY` | 21 | 当前事实 |
| GDR 系统理论 | 17 | 旧稿，未含 4 个可达变体 |
| 术语表 | 13 | 更旧，未含新增指标 |

引用条数时必须写来源与日期；不要在不同文档间混用。

---

## B.4 与轨道映射层的关系

- 每个 key 对应一个 $g$，$G=g(X)$，$F_G$ 是分布。
- 值域与定向决定 $T$ 的可用形式：有限格点用条形图，连续用分位数与 KDE，二元用成功率。
- 加权指标需要 $\psi$；$\psi$ 的变化会改变 $G$ 的含义，不只是数值。
- 比值型指标需要明确估量：$E[G]$ 还是 $E[Y]/E[X]$。
- `inf` 与零分母是未定义值问题，见 [02-轨道映射 §2.2.4](02-轨道映射.md#224-未定义值)。
- 每个 key 的实际计算公式、口径与性质判定见 [附录 F](附录-F-21个GDR性质矩阵.md)。

---

## B.5 待办

1. 用代码生成目录，避免手写漂移。
2. 给每个 key 补“定义公式、假设、失效条件、落点”四列（公式已进附录 F，待补假设与失效条件）。
3. 把 4 个可达变体与基础指标的差异写清楚。
4. 统一 `inf` 与零分母的约定。
