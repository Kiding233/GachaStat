# Golden 固化标准与覆盖矩阵

> 建档：2026-11-02（用户裁定）。适用范围：`tests/fixtures/p79_golden/`、`tests/fixtures/p82_baseline/`，以及今后新增的 golden。

## 一、固化标准（强制）

1. **只保留最新行为。** golden 的语义是「当前代码在固定种子、固定配置下的完整输出」。不保留「某次改动前」的历史基线（历史对照由 git 承担），不设「整组豁免」开关。
2. **每次涉及结果面的提交都整体重固化。** 改动 `CompactResult` 字段、模拟循环、策略/停止条件、保底/里程碑/资源生命周期/溢出的行为后，跑 `scripts/p79_baseline.py` 与 `scripts/p82_baseline.py` 重固化全部组，并确认 `--verify` PASS。
3. **重固化后必须重跑 verify。** 基线 = 当前行为，verify 必须 PASS；不 PASS 说明重固化没覆盖到差异源，不是「豁免」的时候。
4. **配置必须覆盖所有应测选项。** 见下节矩阵：每一行至少有一个 golden 配置组合包含该选项。新增选项（新 btype、新停止条件、新策略、新资源类型等）时同步扩展配置，否则该选项没有端到端回归。
5. **差异归因写进提交说明。** 重固化时若行为确实变了（修 bug 或有意变更），提交说明里写清「变了什么、为什么」。

## 二、覆盖矩阵（每个选项至少出现一次）

### 2.1 策略（9 内置 + 2 插件示例）

| 选项 | 当前覆盖 | 备注 |
|---|---|---|
| `fixed_count` | ✅ p79/p82 | |
| `smart` | ✅ | |
| `pool_quota` | ✅ | |
| `pity_reserve` | ✅ | |
| `stop_on_target` | ✅ | |
| `no_draw` | ✅ | |
| `draw_target` | ✅ | |
| `target_hunting` | ✅ | |
| `plugin/example_phased` | ✅ | 插件加载路径 |
| `plugin/example_basic` | ✅ | 插件加载路径 |

### 2.2 停止条件（6 种）

| 选项 | 当前覆盖 | 备注 |
|---|---|---|
| `fixed_action_count` | ✅ p79 fixed_count 组 | 2026-10-28 改判 `total_draws` |
| `target_achieved` | ✅ stop_on_target 组 | |
| `time_window` | ✅ 全部组（时间轴终点） | |
| `consecutive_pool_target` | ✅ 最差影响虚拟池 | 不在 p79/p82 配置内 |
| `last_draw_card` | ❌ 未覆盖 | 需补一个「上一抽出指定卡即停」的配置组 |
| 复合 / 否定（`mode` 节点） | ❌ 未覆盖 | 需补一个 `conditions` 复合配置组 |

### 2.3 保底类型（13 种）

| 选项 | 当前覆盖 | 备注 |
|---|---|---|
| `soft_interval` | ✅ p79/p82（唯一一条） | |
| `soft_additive` | ❌ | 语法糖展开路径 |
| `soft_step` | ❌ | |
| `hard` | ❌ | 阈值触发 + 重置 |
| `rotating` | ❌ | 大小保底轮换 |
| `rotating_inverse` | ❌ | 连中必歪 |
| `rotating_soft` | ❌ | |
| `rotating_cr` | ❌ | 随机拦截（含 `pity_rolls` 语义） |
| `rotating_cr_soft` | ❌ | |
| `targeted` | ❌ | 定轨 + 命定值 |
| `targeted_soft` | ❌ | 定轨 + 软保底 |
| `hard_exclude_owned_skip` | ❌ | G3 已获得型 |
| `hard_exclude_owned_any` | ❌ | G3 已获得型 |

**缺口结论**：13 种保底里只有 1 种有端到端 golden，其余 12 种只有单元测试。这是当前最大的覆盖债。

### 2.4 池与资源维度

| 选项 | 当前覆盖 | 备注 |
|---|---|---|
| 角色池 / 武器池 / 常驻池 | ✅ 配置含多池 | |
| `excludes_all_pity` 旁路池 | ❌ | 需一个保底不生效的池 |
| `batch_size > 1`（十连） | ❌ | 需一个批量池配置 |
| 资源到期转换 / 清零 | ❌ | `[resources.lifecycle]` |
| 里程碑（固定奖励） | ❌ | `[[milestone]]` |
| 里程碑（交替奖励 + offset） | ❌ | P78 |
| 自选券 | ❌ | `[[select_voucher]]` |
| 溢出规则 | ❌ | `overflow_bands` |
| banner 生命周期（switch/exhaust） | ❌ | `[[banner.lifecycle]]` |
| 按天资源收益 | ✅ 默认配置有 | 等待期收益修复的回归面 |

### 2.5 保底绑定点

| 选项 | 当前覆盖 | 备注 |
|---|---|---|
| 通配 `('*',)` | ✅ | |
| per-banner 绑定 | ❌ | `pools=['b1.main']` |
| `depends_on` 依赖链 | ❌ | |

## 三、补法

1. **多类型 golden（优先）**：新建 `tests/fixtures/p93_multitype/`，配置同时包含 6 到 8 类保底（`hard`、`rotating`、`rotating_cr`、`targeted`、`targeted_soft`、`hard_exclude_owned_any`、`soft_interval`），跑固定种子，固化 `final_pity_state` 与关键 GDR。覆盖 2.3 的主要分支。
2. **停止条件补两组**：`last_draw_card` 与复合 `mode` 各一组，并入 p79 或 p82 的配置变体。
3. **池/资源维度补一个配置**：含 `excludes_all_pity`、`batch_size=10`、`[[banner.lifecycle]]`、`[[milestone]]`、`[[resources.lifecycle]]`、`[[select_voucher]]` 各一处。
4. **覆盖矩阵随配置更新**：每次新增选项，先在本表登记一行「未覆盖」，再补配置把它勾掉。

## 四、当前状态

- `p79_golden`：2026-11-02 整体重固化，10 组全部当前格式（`result_version=3`），基线 = 当前行为。
- `p82_baseline`：当前行为基线，同样每次重固化。
- 覆盖债：2.3 的 12 种保底、2.4 的 8 项、2.2 的 2 项、2.5 的 2 项。
