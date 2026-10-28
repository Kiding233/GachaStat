# 参数声明 wire schema（草案）

> 日期：2026-10-27 ｜ 性质：设计草案，不改任何代码 ｜ 下游：P74 阶段 2 前端、P86 分析页接线
> 目的：把后端两套参数声明（ParamDescriptor 类族、BEHAVIOR_REGISTRY dict）收敛成一份 JSON 契约，前端只认这一种形状。

---

## 一、这份东西解决什么

后端现在有两种参数声明：

- ParamDescriptor 类族：策略、停止条件、以及 P86 计划中的分析项参数。字段名是 min_val / max_val / display_name。
- BEHAVIOR_REGISTRY 的 params dict：保底机制。字段名是 min / max / display_name，另有 options、deltas、ui_params。

WebUI 如果分别对接，就要写两套解析、两套字段名映射、两套控件映射。这份 wire schema 定义两者转换后的共同形状，让前端只写一套。

注意：这是前后端之间的传输格式，不是内存对象，也不是要替换后端的两套声明。后端保持不变，加一层 adapter。

## 二、设计原则

1. 取并集，不取最小。保底的枚举、deltas、可见性都要有位置，否则前端还得特判。
2. 前端只认一种形状，不在前端做「这个字段可能叫 min_val 也可能叫 min」的兼容。
3. 只表达「参数是什么」，不表达「放在哪、怎么排、什么载体」。布局属于骨架，不属于 schema。
4. 版本化。顶层带 schemaVersion，前端遇到不认识的版本直接报错，不做猜测。
5. 未知类型降级，不静默。前端遇到不认识的 type，渲染为只读文本并标记「不支持」，参数值原样透传，不能丢。
6. 校验规则随参数走。前端即时校验与后端最终校验读同一份约束，不各写一套。
7. 布局不归 schema。分析页保持「左栏对象参数内联平铺、右栏结果平铺」，配置页的实体编辑保持「列表 + 详情」；同一份 schema 服务两种布局，schema 只描述参数本身。

## 三、类型枚举

type 取值只有下面这些，不再区分「卡列表」「池列表」，那属于 picker，不属于类型。

| type | 语义 | 值形状 | 后端来源 |
|---|---|---|---|
| int | 整数 | number | IntParam，BEHAVIOR_REGISTRY 的 int |
| float | 浮点 | number | FloatParam，dict 的 float |
| bool | 布尔 | boolean | BoolParam，dict 的 bool |
| str | 自由文本 | string | StrParam，无 options 的 str |
| enum | 枚举 | string（值域见 options） | 带 options 的 str |
| str_list | 字符串多值 | string[] | StringListParam |
| int_map | 键值映射 | {string: number} | PoolIntMapParam |
| struct_list | 结构体列表 | object[]（元素形状由 columns 或 element 描述） | ListParam |
| dict | 自由字典 | object | DictParam |
| range | 起止区间 | {from: number, to: number} | 无，表单里是两个 SpinBox |
| deltas | 分段表（RLE） | [[count, value], ...] | BEHAVIOR_REGISTRY 的 deltas |
| expression | 表达式 | string（语法校验由消费方） | 停止条件表达式 |
| collection | 实体集合 | object[]（行 schema 由 columns 驱动） | 无，配置页手写表格 |

第 4 条到第 7 条（str_list 到 dict）在后端是四种类型，在 wire 里是四种形状，前端各有对应控件。

## 四、ParamSchema 字段清单

单个参数的 JSON 形状。

| 字段 | 类型 | 必填 | 说明 | 来源 |
|---|---|---|---|---|
| key | string | 是 | 参数键，提交时用它回传 | 两套都有 |
| label | string | 是 | 界面标签 | display_name |
| type | string | 是 | 见类型枚举 | 由类名或 type 字段推导 |
| default | any | 否 | 默认值，缺失按类型零值 | 两套都有 |
| min | number | 否 | 数值下界，缺失表示不限 | min_val / min |
| max | number | 否 | 数值上界，缺失表示不限 | max_val / max |
| step | number | 否 | 步长 | 无，可选 |
| decimals | int | 否 | 小数位，仅 float | 无，可选 |
| options | array | 否 | [{value, label}]，type=enum 时必填 | options |
| multi | bool | 否 | 是否多值，仅 enum | 无 |
| picker | string | 否 | 选择器：card / pool / resource，type=str_list 时可选 | 无，新增 |
| pickerSource | object | 否 | 选择器的候选来源，如数据集、配置 | 无，新增 |
| unit | string | 否 | 单位，如 秒、抽、% | 无，新增 |
| required | bool | 否 | 必填，默认 false | 无，新增 |
| visible | bool | 否 | 是否显示，默认 true | ui_params 推导 |
| disabled | bool | 否 | 禁用但显示 | 无 |
| readonly | bool | 否 | 只读，用于派生值 | 无 |
| editor | string | 否 | 专用编辑器：deltas / expression | dict 的 deltas 类型 |
| source | object | 否 | 默认值来源：{kind: static/dataset/runtime, field} | reads_from_dataset |
| help | string | 否 | 悬浮说明 | 无，新增 |
| validWhen | object | 否 | 适用条件：{field, in: [...]}，不满足时置灰不改值 | 无，新增 |
| rowSchema | array | 否 | type=struct_list 时的元素列定义 | element_type 不足 |
| columns | array | 否 | type=collection 时的列定义 | 无，新增 |

min 与 max 缺失表示不限，不要用 0 或极大值代替，否则前端无法区分「不限」与「上限就是 0」。

## 五、参数顺序与错误标记（不分组，不自动跳转）

不采用分组容器。分析页一个对象的参数最多六条左右，配置页的详情区是宽的，分组只会多出一层没有信息量的标题；而且分组解决不了「错误在哪看不见」，标记才能。

参数按声明顺序排列，需要调整时用可选的 order 字段，不引入组。

参数出错时不做任何自动展开、自动滚动、自动聚焦。用户可能正在别的对象上操作，界面不该抢走视线。

错误标记只有两层：

| 层级 | 标记 | 含义 |
|---|---|---|
| 对象行 | 红点（名称前） | 这个对象有参数不合格，悬停显示条数 |
| 参数字段 | 红框 + 红字 | 具体哪条、为什么 |

没有专题标签这一层。分析页的参数问题只能产生在对象内部（参数之间的联动），不存在跨专题的远距离联动；用户在哪个专题改的参数，就在那个专题里看到红点，标签层没有信息增量。将来如果有真正的跨专题事件（派发任务完成、任务失败），由任务抽屉的角标承担，不借用参数校验的标记。

对象行已有的状态圆点（未运行、参数已改、运行中、失败）留在名称右侧，错误红点放在名称之前，靠位置区分，不合并成同一个点。

对象行点击即展开参数区，参数平铺，看到红点后点开就能看到红框，不需要额外的跳转动作。

兜底：运行按钮因为参数不合格而禁用时，底栏的「N 项参数有问题」可点击，点它展开第一个不合格对象的参数区。否则用户会卡在「按钮是灰的，但不知道为什么」。

不做自动跳转还有一个实际原因：批量新建对象后可能同时有多个不合格，自动展开会一个接一个地打断用户。

## 六、集合参数

type=collection 的参数，值是一组实体，界面是表格。

| 字段 | 说明 |
|---|---|
| rowLabel | 行单位名，如「卡牌」「保底规则」 |
| rowKey | 行主键字段名，用于增删与引用 |
| columns | 行内字段定义，元素是 ParamSchema，可嵌套 collection |
| minRows / maxRows | 行数约束，maxRows 缺失表示不限 |
| allowAdd / allowDelete / allowDuplicate / allowReorder | 行操作开关 |
| polymorphic | 多态行：{by: 字段名, variants: {取值: {label, columns}}}，用于保底规则表 |
| emptyText | 空态文案 |

多态行的意思是：每行先选一个类型，类型决定后面显示哪些列。保底表就是这种，选「区间软保底」显示起止抽数，选「硬保底」显示阈值。这种表不能用固定 columns 表达。

嵌套行的意思是：某一列本身是 collection。里程碑的交替奖励序列就是这种。

## 七、转换规则

后端两套声明到 wire 的映射。

| 后端 | wire |
|---|---|
| FloatParam(key, display_name, default, min_val, max_val) | {key, label, type: float, default, min, max} |
| IntParam 同上 | {type: int, min, max} |
| BoolParam | {type: bool} |
| StrParam | {type: str}，无 options |
| StringListParam | {type: str_list} |
| PoolIntMapParam | {type: int_map} |
| ListParam | {type: struct_list}，element_type 表达不了，标 rowSchema 或留空 |
| DictParam | {type: dict} |
| BEHAVIOR_REGISTRY: {type: str, options: [...]} | {type: enum, options 转 [{value, label}]} |
| BEHAVIOR_REGISTRY: {type: int/float/bool} | 同名 |
| BEHAVIOR_REGISTRY: {type: deltas} | {type: deltas, editor: deltas} |
| 条目级 ui_params: ["start","end"] | 不在列表里的参数 visible: false |
| reads_from_dataset: ("target_cards","weights") | source: {kind: dataset, field: target_cards} |

字段名统一：display_name 变 label，min_val 变 min，max_val 变 max。这三条重命名由 adapter 完成，前端不感知。

## 八、前端消费约定

1. 未知 type：只读文本 + 「不支持」标记，值原样回传。
2. 缺 min / max：视为不限，不做夹值。
3. 缺 options 的 enum：非法声明，前端按 str 渲染并记一条警告。
4. visible=false 的参数：不渲染，但值仍要携带与回传，否则提交时会丢。
5. 校验：前端按 min/max/options/required/validWhen 即时校验；后端仍要最终校验，前端校验不是安全边界。
6. 集合参数：minRows 大于 0 时禁止把行删到 0；rowKey 重复时行级报错。
7. 错误定位：字段级红字；参数区收起时先自动展开，滚动并高亮该字段，规则见第五节。

## 九、重算契约

参数之间的依赖分两类，走两条路。

**声明式规则**：前端直接算，不请求后端。范围约束、选项过滤、必填、区间上下界关系都属这类，写成 schema 里的 rules：

    "rules": [
      {"kind": "range"},
      {"kind": "optionsFrom", "field": "dim", "map": {"draws": ["a", "b"]}}
    ]

**后端重算**：依赖配置、依赖数据集、需要调用 core 计算的，schema 里标 recompute：

    "recompute": {"on": ["dim"], "returns": ["range", "response"]}

含义是 dim 变了以后，range 与 response 的值或选项要重新算。前端在失焦或 300 毫秒防抖后调用：

    recompute(methodKey, changedKey, params) -> {
      "params":  {"range": {"from": 300, "to": 1200}},
      "options": {"response": [{"value": "gdr", "label": "GDR 达成率"}]},
      "errors":  {"range": "资源收入维度的上限是 1200"}
    }

约定：

- 输入过程中不请求，只在失焦或停顿后请求，避免每敲一个字符过一次桥。
- 重算失败不阻断：保留用户当前值，字段下方给一行「无法校验，请稍后重试」，不弹窗。
- 重算返回的 params 只覆盖它明确返回的键，没返回的保持用户输入。
- 重算不是唯一防线，提交时后端仍要整体校验。
- 跳转与高亮属于交互层，由参数区容器负责，不在重算契约里。

## 十、三个示例

示例 A：保底 soft_step 的三个参数。

    1  {
    2    "schemaVersion": 1,
    3    "groups": [
    4      {"key": "core", "label": "核心区间", "collapsed": false}
    5    ],
    6    "params": [
    7      {"key": "start", "label": "起始抽数", "type": "int",
    8       "default": 80, "min": 1, "unit": "抽", "group": "core", "required": true},
    9      {"key": "end", "label": "结束抽数", "type": "int",
   10       "default": 90, "min": 1, "unit": "抽", "group": "core", "required": true},
   11      {"key": "func", "label": "爬升函数", "type": "enum", "default": "linear",
   12       "options": [{"value": "linear", "label": "线性"}], "group": "core"}
   13    ]
   14  }

示例 B：卡牌定义，集合参数。

    1  {
    2    "key": "cards", "label": "卡牌定义", "type": "collection",
    3    "rowLabel": "卡牌", "rowKey": "id", "allowAdd": true, "allowDelete": true,
    4    "allowDuplicate": true, "allowReorder": false,
    5    "columns": [
    6      {"key": "id", "label": "ID", "type": "str", "required": true, "readonly": false},
    7      {"key": "name", "label": "名称", "type": "str", "required": true},
    8      {"key": "rarity", "label": "稀有度", "type": "enum",
    9       "options": [{"value": "ssr", "label": "SSR"}], "required": true},
   10      {"key": "pools", "label": "所属池", "type": "str_list",
   11       "picker": "pool", "pickerSource": {"kind": "config"}},
   12      {"key": "weight", "label": "权重", "type": "float", "min": 0, "default": 1}
   13    ]
   14  }

示例 C：敏感性扫描规格，含联动与数据来源。

    1  {
    2    "schemaVersion": 1,
    3    "groups": [
    4      {"key": "scan", "label": "扫描设置"},
    5      {"key": "range", "label": "扫描范围"},
    6      {"key": "stat", "label": "统计口径", "collapsed": true}
    7    ],
    8    "params": [
    9      {"key": "dim", "label": "扫描维度", "type": "enum", "default": "draws",
   10       "options": [{"value": "draws", "label": "模拟次数"},
   11                   {"value": "resource", "label": "资源收入"}], "group": "scan"},
   12      {"key": "range", "label": "区间", "type": "range", "group": "range",
   13       "validWhen": {"field": "dim", "in": ["draws", "resource"]}},
   14      {"key": "steps", "label": "步数", "type": "int", "min": 2, "max": 200,
   15       "default": 20, "group": "range"},
   16      {"key": "response", "label": "响应量", "type": "enum", "group": "stat",
   17       "options": [{"value": "gdr", "label": "GDR 达成率"}],
   18       "source": {"kind": "dataset", "field": "gdr_metric"}}
   19    ]
   20  }

validWhen 表达「这个参数在当前组合下适不适用」；跨字段的非法（改 A 导致 B 越界）不在 schema 里表达，由后端的 crossValidate 或前端的规则函数给，因为它的文案与计算依赖业务。

## 十一、需要裁决的两点

1. 卡、池、资源的选择要不要单列类型（card_list / pool_list / resource_list），还是统一 str_list 加 picker 字段。草案选后者，类型枚举更小，但前端要按 picker 去找候选。
2. source 的 runtime 分支（例如停止条件的 end_time 从当前配置预填）怎么取值：后端在返回 schema 时直接算好填进去，还是前端自己去配置里查。草案倾向后者，但需要确认配置在前端的可读性。

## 十二、不在本草案范围

- 布局与载体：参数放在左栏、抽屉还是弹窗，归骨架设计。
- 交互状态：参数已改、运行中锁定、失败，归对象状态与骨架。
- 校验文案的具体措辞。
- 集合参数的行操作细节与多态行的切换交互。
- 错误汇总与跨组定位，归骨架。
