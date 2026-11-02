# Golden 固化标准与覆盖矩阵

> 建档：2026-11-02（用户裁定）。最近更新：2026-11-02（结构改为「一个维度一组配置」+ 真实形态组合）。

## 一、固化标准（强制）

1. **只保留最新行为。** golden 是「当前代码在固定种子、固定配置下的完整输出」。不保留历史基线，不设整组豁免。
2. **每次涉及结果面的提交都整体重固化。** `python scripts/golden_baseline.py --freeze`，然后 `--verify` 必须 PASS。
3. **配置不能过度简化。** 池结构（1 UP + 6 常驻 SSR + 6 SR + 6 R）、概率分布（SSR 2% / SR 13% / R 85%）、时间轴、资源曲线、目标卡、绑定都要接近真实。
4. **一个维度一组配置。** 组内每个选项一个配置（如停止条件维度 = 7 个配置，每个只开一种条件），保证差异可归因。
5. **不只有维度配置，还要有「真实形态」组合。** 多种机制的合理组合（角色池+武器池并行、限定+常驻、十连+里程碑等）。
6. **一个池子只配一条保底。** 多 banner 各自一池（保证每个池都能被抽到）；另单独测「一个 banner 多池」。
7. **每个选项至少出现一次。** 见下节矩阵，新增选项时先登记「未覆盖」再补配置。

## 二、覆盖矩阵（截至 2026-11-02，共 55 组）

### 2.1 维度 A：保底类型（13 个配置，每个跑 smart + fixed_count）

| 选项 | 配置 | 状态 |
|---|---|---|
| soft_interval / soft_additive / soft_step | `a_soft_*.toml` | ✅ |
| hard / hard_exclude_owned_skip / hard_exclude_owned_any | `a_hard*.toml` | ✅ |
| rotating / rotating_inverse / rotating_soft | `a_rotating*.toml` | ✅ |
| rotating_cr / rotating_cr_soft | `a_rotating_cr*.toml` | ✅ |
| targeted / targeted_soft | `a_targeted*.toml` | ✅ |

### 2.2 维度 B：停止条件（7 个配置）

| 选项 | 配置 | 状态 |
|---|---|---|
| fixed_action_count | `b_fixed_action_count.toml` | ✅ |
| resource_threshold | `b_resource_threshold.toml` | ✅ |
| target_acquired | `b_target_acquired.toml` | ✅ |
| last_draw_card | `b_last_draw_card.toml` | ✅ |
| time_limit | `b_time_limit.toml` | ✅ |
| 复合 any | `b_compound.toml` | ✅ |
| 否定 not | `b_not_node.toml` | ✅ |

### 2.3 维度 C：策略（1 个配置跑 9 种）

| 选项 | 配置 | 状态 |
|---|---|---|
| smart / pool_quota / pity_reserve / stop_on_target / fixed_count / target_hunting / no_draw / draw_target | `c_strategy`（复用 `a_hard.toml`） | ✅ |
| plugin/example_phased | 同上 | ✅ |

### 2.4 维度 D：world 机制（4 个配置）

| 选项 | 配置 | 状态 |
|---|---|---|
| batch_size=10（十连） | `d_batch_size.toml` | ✅ |
| excludes_all_pity（保底旁路） | `d_excludes_pity.toml` | ✅ |
| 里程碑奖励 | `d_milestone.toml` | ✅ |
| 资源到期转换/清零 | `d_resource_lifecycle.toml` | ✅ |

### 2.5 维度 E：保底绑定点（2 个配置）

| 选项 | 配置 | 状态 |
|---|---|---|
| 通配 `pools=["*"]` | `e_wildcard.toml` | ✅ |
| per-banner 绑定 | 维度 A 全部配置 | ✅ |
| depends_on 依赖链 | `e_depends_on.toml` | ✅ |

### 2.6 维度 F：真实形态组合（3 个配置）

| 选项 | 配置 | 状态 |
|---|---|---|
| 角色池 + 武器池同时开启/结束 | `f_char_weapon.toml` | ✅ |
| 限定 + 常驻并行 | `f_limited_std.toml` | ✅ |
| 十连 + 里程碑 + 保底 | `f_tenpull_milestone.toml` | ✅ |

### 2.7 维度 G：一 banner 多池（1 个配置）

| 选项 | 配置 | 状态 |
|---|---|---|
| 多池 + lifecycle switch_to | `g_multipool.toml` | ✅ |

### 2.8 仍未覆盖（需补）

| 选项 | 说明 |
|---|---|
| `[[select_voucher]]` 自选券 | 需要先有可兑换卡池；当前配置未覆盖 |
| `overflow_bands` 满突溢出 | 需要卡片级溢出规则；当前配置未覆盖 |
| `rotating_cr` 的 `cr_state_probs` 多态配置 | 只覆盖了 `cr_base_rate` 单参数 |
| `targeted` 的 switch_allowed/switch_resets_progress | 只覆盖默认值 |
| 里程碑交替奖励 + offset | 只覆盖了规则型奖励 |

## 三、命令

```bash
python scripts/build_golden_configs.py          # 重新生成全部配置
python scripts/golden_baseline.py --freeze      # 全量固化（基线=当前行为）
python scripts/golden_baseline.py --verify      # 全量校验（门禁）
pytest tests/test_golden_baseline.py            # CI 门禁
```

## 四、与旧 golden 的关系

- `tests/fixtures/p79_golden/` 与 `tests/fixtures/p82_baseline/` **保留但不再使用**（历史存档，见用户 2026-11-02 裁定）；
- 新 golden 是唯一使用的基线；两者重合部分（默认配置 9 组策略）由 `tests/test_p79_stop_condition_baseline.py` 保留历史对照。
