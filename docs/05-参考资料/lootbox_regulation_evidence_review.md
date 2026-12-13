# 抽卡/战利品箱概率披露、监管与玩家行为：实证研究调研

**截止日期**：2026-11-01（Asia/Shanghai）
**性质**：理论工作的背景调研，不是法律意见。监管条文以官方文本或监管机构公告为准；未能取得全文的条目在 §7 标注为“摘要”或“片段”。
**核心问题**：概率公示是否足以支持机制核验；玩家行为是否影响机制；监管要求如何映射到抽卡随机过程的状态、概率与保底结构。

---

## 0. 给理论工作的三句话

1. 多数辖区的“概率公示”只要求**基础边际概率**（每个道具或每个稀有度的单抽概率），不要求**状态依赖的条件概率**（保底计数为 k 时的下一抽分布）和**保底风险函数**。因此公示信息集通常不足以识别保底机制。
2. 实证文献最稳的结论是“开箱支出与问题赌博症状相关”，但因果方向未定；青少年纵向证据在增加，仍以自报数据为主，样本代表性和测量误差是主要限制。
3. 监管执法正在从“有没有披露”转向“披露是否真实、是否可核验”，但处罚力度和执法能力差异极大。比利时、荷兰的经验说明：**规则存在不等于合规**；韩国、中国的案例说明：**概率造假难以仅靠公示发现**。

---

## 1. 监管框架

### 1.1 主要辖区对照

| 辖区 | 工具与性质 | 要求披露什么 | 粒度与位置 | 执法/案例 | 备注 |
|---|---|---|---|---|---|
| 中国 | 文化部《关于规范网络游戏运营加强事中事后监管工作的通知》（文市发〔2016〕32号），2016-12-01 发布，2017-05-01 施行；部门规范性文件 | 公示可能抽取或合成的全部虚拟道具/服务名称、性能、内容、数量及概率；提供其他获取途径；公布抽取结果并保存记录不少于 90 日；投入方式不得为法定货币或网络游戏虚拟货币 | 道具级；游戏官网或随机抽取页面；抽取结果记录 | 2026 年“元气玩家”盲盒概率造假案：罚款 70 万元，法院维持；鉴定仅覆盖部分代码，不能证明实际开箱概率 | 上位法《网络游戏管理暂行办法》已于 2019-07-10 废止；2016 年通知本身是否仍现行有效存在争议。2026 年地方监管部门答复称“现无现行有效的游戏运营法律法规”。引用时宜写“曾生效的部门规范性文件”，不宜直接写“现行法” |
| 中国 | 市场监管总局《盲盒经营行为规范指引（试行）》，2023-06 | 盲盒内物品的商品价值、抽取规则、抽取概率等关键信息以显著方式公示；不得虚假宣传、操纵抽取概率；鼓励保底制度；不得向未满 8 周岁未成年人销售 | 盲盒商品级；购买前 | 主要适用于盲盒经营，是否覆盖网络游戏内虚拟抽卡存在解释空间 | 与 2016 年网游通知是两套工具，不能混为一谈 |
| 中国 | 《网络游戏管理办法（草案征求意见稿）》，2023-12 | 第 27 条要求对抽取次数、概率作出合理设置，不得诱导过度消费 | 草案 | 2024-01 从国家新闻出版署网站删除，未出台、未生效 | 不能作为现行法引用 |
| 韩国 | 《游戏产业振兴法》第 33 条第 2 项，2024-03-22 施行 | 在游戏本身、官方网站、广告和宣传资料中清晰标示概率型道具的种类及各类道具的获取概率 | 道具类型与获取概率；游戏内、官网、广告 | 2024-03 至 2025-12 共 2,720 件行政措施（2024 年 1,022 件，2025 年 1,698 件）；仅 9 件走到流通限制（0.3%）；Crafton、Com2uS 各罚 250 万韩元；Nexon 因《冒险岛》概率造假被公平交易委员会罚 116 亿韩元（2024-01，早于新法） | 违反整改令可处 2 年以下有期徒刑或 2,000 万韩元以下罚金；2025 年已有全面禁止“完整扭蛋”的修法提案，截至调研时未见通过 |
| 日本 | 无统一法定概率披露；CESA《网络游戏随机型道具提供方式运营指南》，2016-04-27 制定；《景品表示法》第 5 条、第 7 条第 2 项 | CESA 指引原则上要求显示付费扭蛋可获得的全部道具及其提供比例；允许在特定条件下以其他方式披露 | 道具级；游戏内或用户易于识别的位置 | 2012 年消费者厅完整扭蛋指引；JFTC 1977 年第 3 号告示禁止“卡片收集型”提供赠品；概率造假可按“有利误认”处理 | 行业自律为主，不是法定统一披露；《景品表示法》只管虚假/误导表示，不等于“必须公示概率” |
| 台湾 | 《消费者保护法》第 17 条；《网络连线游戏服务定型化契约应记载及不得记载事项》第 6 点，2023-01-01 施行 | 概率定义、揭露范围、揭露方式；应以百分比记载；企业经营者应保存机会中奖商品或活动的电磁记录至活动结束后至少 180 日，供消费争议查验 | 百分比；官网首页、游戏登录页、购买页、包装 | 2022 年消费者保护会审议通过修正草案；主管机关为数位发展部 | 记录保存 180 日是全球范围内较少见的“可核验性”条款 |
| 比利时 | 比利时博彩委员会 2018 年认定；刑法/博彩法 | 无“披露”路径；付费开箱被认定为赌博，未持牌即违法 | 不适用 | 2018 年要求 FIFA 18、Overwatch、CS:GO 等移除开箱，否则刑事追诉；2023 年研究发现 2022 年中前 100 名 iPhone 游戏中 82% 仍含开箱，禁令未有效执行 | “禁令型”监管，不是披露型 |
| 荷兰 | 博彩管理局（KSA）2018 年研究；2022 年国务委员会裁决；消费者保护指引 | 指引要求：所有内购显示欧元价格；披露每个具体结果的概率；在应用商店列表中披露内购/开箱存在；不得直接劝诱儿童消费 | 每个结果的条件概率；购买前 | 2025 年研究：除“披露一般内购存在”外，合规率约 10% 或几乎为零；Apple 把某项要求做进平台设计后，该项合规率接近完美 | 说明平台设计可能比逐家公司执法更有效 |
| 英国 | 2022 年政府回应；2023 年行业指引；ASA 2026 年执法通知 | 无法定概率披露；行业指引要求提升透明度；ASA 2026-02 通知要求广告和应用商店列表披露开箱，2026-05-26 起监测 | 行业自律；广告端执法 | 2022 年政府明确不将开箱纳入《赌博法》；2023 年指引设 12 个月实施期；2026 年 ASA 开始主动监测 | 截至 2026-11 仍以行业自律和广告监管为主 |
| 美国 | 无联邦立法；FTC 2019 年“Inside the Game”研讨会；ESA/主机平台承诺；ESRB 标签；Apple App Store 审核指南 3.1.1；Google Play 2019 政策 | Apple：提供随机虚拟物品的 App 必须在购买前披露每种物品的概率；Google Play 2019 起要求披露；ESRB 2020 年增加“In-Game Purchases (Includes Random Items)”标签 | 平台规则；每种物品概率；购买前 | FTC 2019 研讨会后，Sony、Microsoft、Nintendo 表示将要求主机游戏披露开箱概率；无联邦执法案例 | 平台私规则强于公法 |
| 澳大利亚 | 2024 年分类制度 | 不要求概率披露；从 2024-09-22 起，含随机内购（如开箱）的游戏最低分为 M（不建议 15 岁以下） | 分类标签 | 澳大利亚分类委员会 | 分类型监管，不是披露型 |
| 欧盟 | 无开箱专门立法；《不公平商业行为指令》（UCPD）一般消费者保护；ICPEN 2025 年联合抽查；Digital Fairness Act 制定中 | 取决于成员国消费者法；ICPEN 抽查关注暗黑模式、虚拟货币、开箱 | 不统一 | 2024-09 BEUC 等向欧盟委员会和 CPC 网络投诉；2025 年 ICPEN 抽查 439 款游戏：38% 使用稀缺性提示，30% 应用商店标注开箱，62% 含开箱游戏被宣传为适合儿童，7% 提供总支出概览，2% 可兑回真钱 | 欧盟层面仍在形成规则 |

### 1.2 披露粒度的四个维度

把“概率披露”拆成四个维度，才能比较各辖区：

1. **对象粒度**：单个道具、道具类别、稀有度，还是只给“综合概率”。
2. **条件性**：只给基础单抽概率，还是给“保底计数为 k 时的下一抽条件概率”，以及“第 N 抽必出”的触发规则。
3. **位置与时点**：购买前自动展示、购买页点击后展示、官网单独页面、广告/应用商店列表。
4. **可核验性**：是否要求保存抽取记录、是否要求可审计、是否要求披露概率变更历史。

按这四个维度，中国 2016 年通知在“对象粒度”和“记录保存”上较强，但“条件性”未要求；韩国在“位置”上覆盖游戏内、官网、广告，但“条件性”同样未明确；台湾在“可核验性”上最强（180 日记录、百分比格式）；日本 CESA 指引在“对象粒度”上要求全部道具及比例，但属行业自律；比利时、荷兰走的是“禁止/消费者法”路径，不是披露路径。

### 1.3 执法案例的具体含义

**韩国：处罚数量大，实质处罚轻。** 2,720 件行政措施中只有 9 件走到流通限制，多数公司在“矫正请求”阶段修改信息即可避免处罚；罚款上限 1,000 万韩元，Crafton、Com2uS 各 250 万韩元。Nexon 的 116 亿韩元罚款是公平交易委员会依据《公平交易法》对“概率造假/欺骗性表示”作出，发生在新法生效前，说明**旧法也可处理概率造假，但需要独立调查权**。

**中国“元气玩家”案：鉴定范围不等于实际概率。** 2022 年消费者投诉实际出奖概率与 App 公示概率差距大；商家用《司法鉴定意见书》和“商品概率经司法鉴定真实有效”作背书。法院和陪审员指出，鉴定只覆盖部分程序代码，未覆盖 App 和小程序完整代码，“商品概率计算方法的鉴定不等于商品的开箱概率”。罚款 70 万元，一审、二审均维持。这个案子直接说明：**概率公示的核验对象是服务端实际抽取逻辑，而不是一段可展示的代码或一张概率表**。

**比利时：禁令未被执行。** 2018 年博彩委员会认定付费开箱构成赌博，威胁刑事追诉；2023 年研究却发现 2022 年中前 100 名 iPhone 游戏中 82% 仍在用开箱变现。原因包括境外发行商、技术规避、执法资源有限。这提醒我们：**“法律上禁止”与“事实上消失”是两件事**。

**荷兰：合规率极低，平台设计有效。** 2025 年研究发现，荷兰消费者保护指引的四项要求中，除“披露一般内购存在”外，合规率约 10% 或几乎为零；而 Apple 把某项要求直接做进 App Store 平台设计后，该项合规率接近完美。这说明**披露成本与披露位置的设计，会显著影响合规率**。

---

## 2. 实证研究

### 2.1 消费、鲸鱼与市场结构

| 研究 | 样本与方法 | 主要结论 | 局限 |
|---|---|---|---|
| Close 等（2022），*Addiction* | 16,196 名英国成年玩家，Prolific 横断面问卷 | 17.16% 在过去 12 个月购买过开箱；自报月均支出 £29.12（中位数 £10）；开箱购买者赌博比例 45.97%，高于其他内购者 28.13% 和不购买者 24.38%；低学历、失业、低收入的关联更强；低收入者把更高比例的月收入花在开箱上 | 自报支出；横断面；Prolific 样本非概率抽样 |
| Amano 与 Simonov（2023），SSRN 工作论文 | 某移动益智游戏玩家级数据；结构模型分离开箱的“功能价值”与“直接刺激价值” | “鲸鱼”玩家占 1.5%，贡献约 90% 营收；非鲸鱼主要从开箱的功能价值获得效用，鲸鱼 97% 的价值来自直接机制；禁售开箱的福利效应在两类玩家间差异很大 | 未经同行评审；单一游戏、单一市场；结构模型依赖假设 |
| Zendle 等（2020），*Addiction* | 2020 年 2 月，Google Play 前 100、App Store 前 100、Steam 前 50 | 58.0% 的 Google Play 头部游戏、59.0% 的 iPhone 头部游戏、36.0% 的 Steam 头部游戏含开箱；含开箱的移动游戏中 93.1%（Android）和 94.9%（iPhone）被评为适合 12+；桌面游戏只有 38.8% 适合 12+ | 时点横断面；只覆盖头部游戏；未区分付费/免费开箱 |
| Xiao 等（2023），*Journal of Gambling Studies* | 预注册问卷，N=879 中国玩家 | 开箱支出与问题赌博的相关性未复制西方结果，仅与过去一年赌博参与和冲动性呈弱正相关；84.6% 的开箱购买者见过概率公示，其中仅 19.3% 表示因此少花钱；86.9% 认为保底机制应当实施 | 自报；中国赌博可得性低， gambling participation 仅 87 人；不能证明中国玩家不受害 |
| Xiao 等（2023），*PLoS ONE* | 2021 年中英国 iPhone 前 100 游戏内容分析 | 77% 含开箱；英国行业自律合规率 64.0%，显著低于中国法定要求的 95.6%；仅 21.3% 的英国游戏在官网披露概率（中国 72.5%）；75 款英国游戏中只有 1 款（1.3%）在购买页自动展示概率 | 内容分析时点；以“是否可找到披露”为判据，不评估披露是否真实 |

### 2.2 开箱与赌博的关联

| 研究 | 样本与方法 | 主要结论 | 局限 |
|---|---|---|---|
| Zendle 与 Cairns（2018），*PLoS ONE* | n=7,422，Reddit 招募，18+，英文问卷 | 开箱支出与问题赌博严重度相关，η²=0.054；其他内购支出与问题赌博的相关仅 η²=0.004；作者认为开箱的“赌博式特征”是特定原因 | 横断面；自选择；自报支出；无法定因果方向 |
| Zendle 与 Cairns（2019），*PLoS ONE* | n=1,172，美国 MTurk，招募时不提开箱，排除猜中研究目的者 | 复制出 η²=0.051；说明关联不是“对开箱研究感兴趣的人”造成的 | 样本中 207 人 PGSI≥8（17.7%），远高于一般人群；MTurk 样本；自报 |
| Wardle 与 Zendle（2021），*Cyberpsychology, Behavior, and Social Networking* | 3,549 名英国 16–24 岁，Emerging Adults Gambling Survey 加权 | 购买开箱者问题赌博的未调整 OR=11.4（95% CI 7.6–16.9），调整赌博参与、冲动性、社会人口后 OR=4.5（95% CI 2.6–7.9）；关联强度与在线赌场/老虎机相近 | 横断面；自报；16–24 岁特定人群 |
| Spicer 等（2022），*New Media & Society* | 系统综述与元综合，13 项开箱/问题赌博研究、6 项开箱/问题游戏研究 | 开箱与问题赌博：13 项中 12 项正相关，平均 r=.27；开箱与问题游戏：平均 r=.40（仅 6 项）；问题赌博与问题游戏：r=.21，20 项中仅 11 项显著 | 纳入研究多为横断面；效应量异质；因果方向无法确定 |
| Drummond 等（2020），*PLoS ONE* | 新西兰、澳大利亚、美国跨国民调 | 开箱支出与问题赌博、心理痛苦相关；跨文化差异存在 | 横断面；自报；样本非概率 |
| Close 与 Lloyd（2021），*Addictive Behaviors* | 二次分析，开箱支出与问题赌博 | 开箱支出与问题赌博总分 ρ=.33；高支出“鲸鱼”更可能是问题赌博者，而不是富裕玩家 | 二次分析；自报；横断面 |

**如何读这组证据**：相关性稳健，效应量小到中等；但“开箱导致赌博”与“问题赌博者更爱开箱”都能解释数据。纵向研究开始补因果方向，但仍不能排除共同第三变量（冲动性、感觉寻求、家庭环境）。

### 2.3 青少年与纵向研究

| 研究 | 样本与方法 | 主要结论 | 局限 |
|---|---|---|---|
| Kristiansen 与 Severin（2020），*Addictive Behaviors* | 丹麦全国青少年调查 | 开箱参与与问题赌博相关；具体效应量未在摘要中核实 | 横断面；自报；摘要级核验 |
| González-Cabrera 等（2023），*Computers in Human Behavior* | 2,213 名西班牙 11–17 岁青少年，两波、间隔 6 个月 | 购买开箱与 6 个月后的在线赌博障碍呈正相关；开箱购买是后续在线赌博的正向预测因素 | 自报；学校样本；6 个月较短；未完全控制共同风险因素 |
| Grosemans 等（2025），*International Gambling Studies* | 500+ 名 10–17 岁青少年，两波、间隔 1 年 | 第一波 75% 接触过至少一种赌博式游戏元素；接触 predicts 一年后赌博行为增加；赌博态度起中介作用；男孩接触率 83–89%，女孩 54–64% | 自报；赌博总体频率低；便利样本；不能强因果 |
| Brooks 与 Clark（2023），*Computers in Human Behavior* | 636 名 18–25 岁年轻人（415 名非赌博者、221 名赌博者），6 个月纵向 | 基线开箱支出和 Risky Loot Box Index 预测非赌博者 6 个月后开始赌博及赌博支出；直接购买型微交易不预测；反向路径有初步证据 | 自报；样本量中等；6 个月；非概率样本 |
| Shibuya 等（2019），*Simulation & Gaming* | 948 名日本青少年与年轻人，2013-11 与 2014-05 两波；对最多 3 款游戏做内容分析 | 接触“限时扭蛋”越多，6 个月后月支出越高；接触“普通扭蛋”越少，且在偏好赌博的玩家中，后续支出越高；未发现金钱机制对病理性游戏本身的直接影响 | 自报支出；2013–2014 数据；单一国家；内容分析编码 |
| Kamamura 等（2023），*Applied Economics* | 日本青少年与年轻人问卷，经济偏好 | 考察开箱行为与经济偏好（风险、时间偏好等）的关系；具体结果未在摘要中核实 | 摘要级核验；自报；横断面 |

### 2.4 概率误解与披露效果

| 研究 | 样本与方法 | 主要结论 | 局限 |
|---|---|---|---|
| Cordes、Dertwinkel-Kalt 与 Werner（2024），*JEBO* | N=617，英国 Prolific，实验室抽奖实验；AEA RCT 注册 AEARCT-0009501 | “审查掉的概率”（censored odds）与“选择性反馈”（只展示中奖）分别使平均支付意愿提高约 45%，两者组合使 WTP 约翻倍；机制是玩家高估中奖概率 | 实验室抽奖，不是真实游戏；样本为英国成人；外部效度有限 |
| Wen 等（2024），*PACM HCI*（CHI PLAY） | 80 条玩家社区帖子 + 24 名玩家半结构访谈；以《原神》《崩坏：星穹铁道》为主 | 玩家对开箱机制的“民间模型”普遍不准确；玩家希望游戏公司在三个方向增强透明度：粒度（granularity）、纵向（longitude，即概率随时间/保底变化）、范围（scope） | 质性研究；两款中国二次元游戏为主；不能推广到所有品类 |
| Garrett 等（2023），*Computers in Human Behavior* | 三项研究，检验现行开箱警示标签的理解效果 | 现行警示标签未能有效让参与者理解其 intended meaning；参与者对标签所提示的危害理解较差 | 实验材料是标签，不是完整概率表；样本以西方玩家为主 |
| Xiao 等（2023），*Journal of Gambling Studies* | N=879 中国玩家 | 84.6% 见过概率公示，但只有 19.3% 表示因此少花钱；86.9% 支持保底机制 | 自报；不能证明“公示无效”，只能说明自报的有限作用 |
| Xiao 等（2024），*Behavioural Public Policy* | 中国 iPhone 前 100 游戏内容分析 | 91/100 含开箱；12+ 游戏中 90.5% 含开箱；4.4% 的含开箱游戏找不到概率披露；只有 5.5% 在购买页自动展示概率 | 内容分析；以“可找到”为判据；不验证数字真实性 |
| Xiao 等（2023），*PLoS ONE* | 英国 iPhone 前 100 游戏 | 合规率 64.0%；仅 1.3% 在购买页自动展示 | 同上 |
| Xiao（2025），*International Journal of Law and Information Technology* | 荷兰消费者保护指引合规研究 | 四项要求中三项合规率约 10% 或几乎为零；一项因 Apple 平台设计而接近完美 | 时点研究；荷兰市场；指引不是严格法律 |
| Ma、Shao 与 Li（2025），*Entertainment Computing* | 扭蛋游戏玩家问卷（方法细节待核） | 保底机制同时是“风险信号”和“消费激励”；单抽价格、保底系统通过感知风险影响支付意愿 | 摘要级核验；自报；横断面 |

### 2.5 沉没成本与保底

这一块需要明确说：**直接因果证据很薄**。我检索到的多为理论框架、质性研究、本科论文或相关性研究，不能把“沉没成本”当作已经证实的机制。

- 理论层面：2026 年 *Journal of Behavioral Addictions* 的“Entrapment in games”把 gacha 的持续投入解释为 escalation of commitment、身份维护、沉没成本推理与社会义务的共同作用，属于理论重构，不是因果识别。
- 玩家态度：Xiao 等（2023）发现 86.9% 的中国开箱购买者认为保底机制应当实施，说明保底被视为“可接受的风险缓释”，但这不是沉没成本的证据。
- 设计层面：游戏专利中存在“根据过去消费行为调整神秘盒子”的申请（WO2015179450A1），说明行业有动机把机制做成行为依赖的；但专利不等于实际部署，不能据此断言某款游戏在调概率。
- 结论：沉没成本、保底、近失效应在理论上都重要，但**目前缺少公开数据下的因果识别**。这正好是随机过程与统计推断可以补的地方。

### 2.6 证据分级

| 级别 | 例子 | 能支持什么 | 不能支持什么 |
|---|---|---|---|
| 同行评审 | Zendle & Cairns 2018/2019；Wardle & Zendle 2021；Spicer 等 2022；Close 等 2022；González-Cabrera 等 2023；Grosemans 等 2025；Cordes 等 2024；Wen 等 2024；Garrett 等 2023；Xiao 等 2023/2024 | 相关性、机制假设、披露理解、合规率 | 单一研究不能确立因果；自报数据不能替代行政数据 |
| 监管文件 | 中国 2016 通知、2023 盲盒指引；韩国《游戏产业振兴法》；台湾消保法/定型化契约；日本 CESA 指引；比利时 BGC；荷兰 KSA/ACM；英国 DCMS/ASA；美国 FTC/ESRB；澳大利亚分类委员会 | 规则文本、执法依据、官方统计 | 规则文本不等于执行效果；官方统计口径可能不完整 |
| 行业自律 | CESA 2016；ESA 2019；ESRB 2020；Apple 2017；Google Play 2019；英国 2023 行业指引 | 平台/行业承诺、披露格式 | 自律不等于合规；商业利益冲突 |
| 行业报告 | Juniper Research 2020/2021（全球开箱支出约 150 亿美元，2025 年预计超过 200 亿美元）；Newzoo 市场数据 | 市场规模量级 | 方法与口径不透明；不宜作为精确数字 |
| 媒体报道 | 韩国 Donga 2026-02（2,720 件、9 件流通限制）；GameLook 2025-01（首份整改令）；中国消费者报/最高法典型案例报道 | 执法动态、个案细节 | 需与官方文本交叉核对；可能有转述误差 |
| 工作论文 | Amano & Simonov 2023；部分预印本 | 新的经济机制、结构性估计 | 未经同行评审；不能与同行评审文献等同 |

---

## 3. 概率披露的充分性

### 3.1 披露了什么

典型披露包括：

- 道具清单或卡池清单；
- 每个道具的基础单抽概率，或每个稀有度的概率；
- 保底次数（如“90 抽必出”）；
- 保底是否跨池继承；
- UP/非 UP 的比例（如“50% 概率为 UP 角色”）；
- 卡池开放时间、轮换规则；
- 有时附带“概率可能调整”的免责声明。

### 3.2 没披露什么

- **条件概率**：保底计数为 k 时，下一抽的条件分布。玩家只知道“90 抽必出”，不知道第 1 至 89 抽的 hazard 形状。
- **联合分布**：多次抽取的联合分布、至少出一只的概率、抽到特定组合的概率。
- **保底触发后的重置规则**：出了非 UP 后是否进入“大保底”、跨池是否继承、池子关闭时计数器如何处理。
- **动态调整**：是否根据玩家消费、留存、新用户身份调整概率；是否有“新手运气”；是否有隐藏的软保底斜率。
- **实际服务端逻辑**：公示表是否就是服务端抽取表；随机数生成器、种子、审计日志。
- **概率变更历史**：何时改过概率、改了多少、是否影响已抽玩家。
- **玩家级支出与结果数据**：玩家无法获得自己的完整抽取记录，第三方也无法获得无偏样本。

### 3.3 为什么仅靠公示难以核验保底与真实分布

**第一，边际分布不等于条件分布。** 公示“SSR 概率 1.6%”只给出一个边缘概率。保底机制可以设计成前 89 抽概率极低、第 90 抽必出，也可以设计成前 89 抽概率逐步上升、第 90 抽必出；两者的单抽边际概率可以相同，但多次抽取的分布和玩家体验完全不同。要核验保底，必须知道条件 hazard，而多数披露不要求这个。

**第二，保底是状态依赖的转移核。** 把抽卡写成状态转移：状态 s 包含保底计数、是否大保底、定轨目标、卡池轮换、玩家资源；动作 a 是“在池 p 抽一次”；转移核 K(s'|s,a) 决定结果。公示通常只给 K 在初始状态 s0 的边际，或给一个与状态无关的“基础概率表”。从这些边际中识别 K 是欠定的：存在无穷多个 K' 与 K 在 s0 处边际相同，但在其他状态不同。除非额外假设“概率不随状态变化”，否则公示不足以识别保底。

**第三，玩家数据是截断、选择性的。** 玩家自报的开箱结果、社区晒卡、主播抽卡，都是非随机样本：愿意晒的人更可能晒欧；抽到保底的人更可能发帖；弃坑玩家的数据缺失。用这些数据估计概率，会有选择偏差。即使用“大样本”，也不能保证无偏。

**第四，稀有事件的统计功效不足。** 单抽 SSR 概率 1% 至 2%，要区分“1.6%”与“1.5%”需要很大样本；如果要检验“第 90 抽必出”，还需要知道每个玩家的保底计数状态。玩家通常不知道自己的计数器，第三方更不知道。多重比较、可选停止、把“至少出一只”的概率误当成“单抽概率”，都会让检验失效。

**第五，动态/行为依赖机制无法从静态表中发现。** 如果概率根据玩家消费、留存、新用户身份调整，那么同一个公示表在不同玩家、不同时间对应不同的实际分布。公示表可能是“基准表”，实际服务端逻辑是“个性化表”。这种情况下，即使公示表是真的，也不能核验个体体验。现有实证研究几乎没有直接证据证明某款游戏在实际调概率，但专利、行业设计和玩家怀疑都指向这个风险；需要审计数据才能回答。

**第六，法律合规不等于实质真实。** 公示表可以由运营人员手工填写，与服务端代码不一致；代码审计可能只覆盖部分模块；“司法鉴定”可能只鉴定概率计算方法，不鉴定实际抽取逻辑。中国“元气玩家”案就是典型：商家用鉴定意见书背书，但鉴定未覆盖完整代码，法院认定构成虚假宣传。韩国 Nexon 案则是另一种：概率被改过，但如果没有内部举报或监管调查，外部玩家很难发现。

**第七，验证技术各有代价。** 源代码审计最直接，但企业不愿公开；可信执行环境（TEE）依赖硬件信任；密码学承诺（functional commitment + public randomness beacon）可以让玩家验证“抽卡函数”和“随机源”，但需要企业预先承诺并改造服务端；统计审计只需要结果数据，但需要大样本、已知状态和预注册假设。IEEE 2025 的 “Verifying Loot-box Probability Without Source-code Disclosure” 提出了后一种思路的密码学版本，说明“可验证”是工程上可行的，但尚未成为监管标准。

### 3.4 披露对象与核验需求的对照

| 监管要求 | 数学对象 | 能核验什么 | 不能核验什么 |
|---|---|---|---|
| 公示全部道具 | 分布的支撑集 | 有没有隐藏道具 | 概率是否真实 |
| 公示单抽概率 | 初始状态的边际 p_i(s0) | 单抽的长期频率 | 保底条件分布、多次抽取联合分布 |
| 公示“N 抽必出” | 击中时间 T 的支撑上界 | 最坏情况 | T 的完整分布、hazard 形状、重置规则 |
| 公示“50% UP” | 给定出 SSR 时 UP 的条件概率 | 长期 UP 比例 | 大保底后的条件概率、跨池继承 |
| 公示“概率提升” | 时间或状态依赖的 p_i(t) | 提升期的平均概率 | 提升曲线、触发条件、个体差异 |
| 记录保存 90/180 日 | 审计轨迹/历史数据 | 事后争议取证 | 实时合规、算法正确性 |
| 不得操纵概率 | 核 K 的时间不变性/玩家不变性 | 是否存在系统性偏差 | 个体化/行为依赖调整（除非有审计数据） |

---

## 4. 与机制建模的关联

### 4.1 一个可用的形式化

把抽卡机制写成：

- 状态空间 S：保底计数、大小保底标志、定轨目标、命定值、卡池轮换、玩家资源、已拥有角色；
- 动作空间 A：在池 p 抽一次、切换定轨目标、取消定轨、停止；
- 转移核 K(s'|s,a)：给定当前状态和动作，下一状态与掉落结果的分布；
- 公示映射 D：K → 可观测统计量（通常是初始状态的边际概率表、保底阈值、UP 比例）；
- 监管要求 R：要求某些事件在公示信息集 F_D 下可测，或要求 D 足以识别 K 的某些不变量。

在这个框架下：

- “单抽概率”是 K 在 s0 处对掉落结果的边际化；
- “保底”是击中时间 T = inf{t: 掉落 ∈ 目标集} 的支撑或分布约束；
- “大保底”是给定 T 已发生后的条件转移；
- “跨池继承”是状态在产品之间的映射；
- “概率提升”是 K 随时间变化的非齐次项；
- “行为依赖调概率”是 K 依赖玩家历史或特征，即 K(s'|s,a,h)。

**披露充分性**可以定义成：给定 D(K)，K 是否可识别；或者，给定监管要求的事件集合 E，E 是否属于 F_D。若 D 只给 s0 的边际，则对任何满足“状态不变”假设之外的 K，D 不是充分统计量。这个命题需要形式化证明，但直觉是清楚的：一个标量边际无法识别一个状态依赖的转移核。

### 4.2 监管要求到模型对象的映射

| 监管文本 | 模型对象 | 建模含义 |
|---|---|---|
| “公示抽取概率” | p_i(s) 或 p_i | 若只给 p_i，模型应假设状态不变；若给 p_i(s)，才是条件概率 |
| “公示保底次数” | T 的上界 N | 保底是 hitting time 约束，不是单抽概率 |
| “公示抽取规则” | K 的结构 | 包括重置、继承、定轨、轮换 |
| “公示全部道具” | supp(p) | 支撑集约束 |
| “不得操纵概率” | K 的时间/玩家不变性 | 需要审计或承诺机制 |
| “记录保存 90/180 日” | 历史轨迹/审计样本 | 为事后统计检验提供数据 |
| “概率提升” | 非齐次 K_t | 需要披露提升函数或至少提升期平均 |

### 4.3 三个可检验的命题（待形式化，属推测）

- **P1（不可识别性）**：若公示只包含初始状态的边际分布，且允许状态依赖的保底机制，则 K 不可识别；存在与公示一致的多个 K，产生不同的 N 抽分布。
- **P2（保底阈值的可检验性）**：若玩家的保底计数不可观测，仅从结果序列检验“N 抽必出”需要额外假设（如状态初始化、跨池继承规则）；否则阈值不可识别。
- **P3（可验证披露）**：若监管要求“可核验”，则披露必须包含条件 hazard 或等效的承诺信息；仅公示边际概率不满足可验证性。

这三条是理论工作的自然切入点，不是实证结论。

---

## 5. 研究空白

1. **状态依赖转移核的识别**：在保底计数不可观测、玩家数据截断的条件下，如何识别 K？需要哪些最小假设（状态初始化、跨池继承、无行为依赖）？
2. **统计审计的设计**：给定单抽概率 1% 至 2%、保底 90 抽，需要多大样本才能以给定功效检测 0.1 个百分点的偏差？序贯检验、多重比较、可选停止如何控制错误率？
3. **披露格式的实验**：条件概率表、hazard 曲线、联合分布、可视化，哪种格式能真正改善玩家理解？现有实验多检验“警示标签”，很少检验“保底条件概率表”。
4. **保底设计与福利**：保底是提高消费者剩余，还是提高支出？不同保底斜率（软保底 vs 硬保底）对鲸鱼/非鲸鱼、青少年/成人的异质性影响。
5. **行为依赖机制的检测**：如何从 observational data 检测“消费越高概率越低/越高”“新用户运气更好”这类个性化机制？需要什么实验或审计数据？
6. **监管因果效应**：韩国 2024 年新法、中国 2016 年通知、台湾 2023 年记录保存要求，分别对合规率、开箱支出、玩家福利产生了什么因果效应？现有研究多为描述性。
7. **青少年行政数据**：现有青少年证据几乎全是自报；需要与游戏公司或平台合作的行政数据，才能区分“开箱导致”与“高风险青少年选择开箱”。
8. **法律标准的技术化**：“概率”是单抽边际、N 抽累计、还是条件概率？“保底”披露到什么程度才算充分？需要法学与统计学的共同标准。

---

## 6. 对理论工作的直接建议

1. **把“公示”建模成信息集，而不是参数表。** 公示不是把真实概率告诉玩家，而是选择一个 sigma-代数 F_D；监管要求是要求某些事件属于 F_D。这样可以把“披露充分性”转化为可识别的数学问题。
2. **把保底建模成状态依赖的 hazard，而不是一个阈值。** 阈值只约束 T 的支撑；hazard 才决定玩家在每一抽的即时风险。两者对玩家行为和福利的含义不同。
3. **区分“单抽边际”“N 抽累计”“条件 hazard”三种概率。** 监管文本、玩家理解、实证测量经常把三者混为一谈；理论工作应明确区分。
4. **把行为依赖机制纳入模型。** 如果 K 依赖玩家历史 h，那么公示表最多是基准表；需要定义“个体化披露”与“基准披露”的差别，以及可检验性条件。
5. **为统计审计设计可证明的保证。** 例如：在保底计数可观测的子样本上，用序贯检验控制 family-wise error；在计数不可观测时，给出部分识别界。

---

## 7. 核验说明

### 7.1 已读全文或完整官方文本

- Zendle & Cairns（2018），PLOS ONE 全文（含方法、结果、限制）。
- Zendle & Cairns（2019），PLOS ONE 全文（含样本、η²、限制）。
- 中国青年网 2016-12-06 文化部通知解读全文。
- 中国政府网 2023-06-16 盲盒指引报道全文。
- 韩国 Donga 2026-02-04 报道全文（2,720 件、9 件、罚款数字）。
- GameLook 2025-01-06 报道全文（首份整改令、法律生效日、处罚）。
- 荷兰 ACM 2025 年 ICPEN 抽查公告全文（439 款、38%、30%、62%、7%、2%）。
- 比利时博彩委员会 2018-04-25 新闻页全文（三类游戏认定）。
- Frontiers in Psychiatry 2025 香港 gacha 研究全文（N=281、PGSI、支出关联）。
- 中国“元气玩家”案消费者报道全文（70 万元、部分代码鉴定）。

### 7.2 仅读摘要（Crossref/出版社摘要）

- Xiao 等（2023），*Journal of Gambling Studies*：N=879、84.6%、19.3%、86.9%。
- Xiao 等（2024），*Behavioural Public Policy*：91/100、4.4%、5.5%。
- Xiao 等（2023），*PLoS ONE*：77%、64.0%、95.6%、21.3%、1.3%。
- Xiao（2025），*IJLIT*：荷兰合规率约 10%。
- Spicer 等（2022），*New Media & Society*：r=.27、r=.40、r=.21。
- Wardle & Zendle（2021）：N=3,549、OR=11.4/4.5。
- Close 等（2022）：16,196、17.16%、£29.12。
- Shibuya 等（2019）：N=948、两波、限时扭蛋。
- Cordes 等（2024）：N=617、WTP +45%/翻倍。
- Wen 等（2024）：80 帖、24 访谈、granularity/longitude/scope。
- Garrett 等（2023）：三项研究、警示标签无效。
- Ma 等（2025）：保底与感知风险、支付意愿。
- Brooks & Clark（2023）：636 人、415+221、6 个月；样本量取自预印本摘要。

### 7.3 仅读片段或二手转述

- 台湾 2022 年消保会修正草案与 2023-01-01 施行：MOJ 新闻页与立法院 PDF 片段；180 日记录、百分比格式。
- 日本 CESA 2016 指引：CESA 官方页面片段与 Square Enix 新闻稿片段；“全部道具及提供比例”为原则。
- 日本 2012 年消费者厅完整扭蛋指引：legalagent 文章转述；未直接读取消费者厅原文。
- 英国 2022 年政府回应“不将开箱纳入赌博法”：议会 deposited paper 片段；2023 年行业指引与 2026 年 ASA 通知：gov.uk 与 Lexology 片段。
- 美国 Apple 2017  guideline 3.1.1、Google Play 2019 政策、ESA 2019 主机承诺：Apple 开发者论坛、参议员新闻稿、Destructoid 片段。
- 澳大利亚 2024-09-22 分类新规：分类委员会 factsheet 片段。
- 韩国 2,720 件、9 件、Crafton/Com2uS 罚款：Donga 报道；GRAC 官方统计未直接读取。
- 韩国 2025 年“完整扭蛋”修法提案：韩联社/17173 片段；截至调研未见通过。
- 中国 2016 年通知现行效力：地方监管部门 2026 年答复片段；未找到正式废止/清理文件，故写“存在争议”。

### 7.4 未核实或不应作为事实使用

- Amano & Simonov 的“鲸鱼 1.5% 贡献 90% 营收”来自工作论文与作者演示稿片段；未经同行评审，不能当作已发表结论。
- “全球开箱支出 150 亿美元”来自 Juniper Research 行业报告，方法与口径不透明；只能当量级参考。
- Ma 等（2025）的样本量与方法细节未核实；只能写“问卷研究（方法待核）”。
- 沉没成本的因果效应：未找到高质量同行评审的因果识别研究；不要把理论假设写成实证结论。
- 具体游戏是否在实际调概率：除 Nexon 案（监管认定）外，没有公开证据；专利只证明设计动机，不证明部署。

---

## 8. 参考文献（APA 7th，含 DOI/URL）

Amano, T., & Simonov, A. (2023). *A welfare analysis of gambling in video games* (SSRN Working Paper No. 4355019). https://doi.org/10.2139/ssrn.4355019

Brooks, G. A., & Clark, L. (2023). The gamblers of the future? Migration from loot boxes to gambling in a longitudinal study of young adults. *Computers in Human Behavior, 141*, 107605. https://doi.org/10.1016/j.chb.2022.107605

Close, J., Spicer, S. G., Nicklin, L. L., Lloyd, J., & Lloyd, H. (2022). Loot box engagement: Relationships with educational attainment, employment status and earnings in a cohort of 16 000 United Kingdom gamers. *Addiction, 117*(8), 2338–2345. https://doi.org/10.1111/add.15837

Cordes, S., Dertwinkel-Kalt, M., & Werner, T. (2024). What drives demand for loot boxes? An experimental study. *Journal of Economic Behavior & Organization, 228*, 106755. https://doi.org/10.1016/j.jebo.2024.106755

Drummond, A., & Sauer, J. D. (2018). Video game loot boxes are psychologically akin to gambling. *Nature Human Behaviour, 2*(8), 530–532. https://doi.org/10.1038/s41562-018-0360-1

Drummond, A., Sauer, J. D., Ferguson, C. J., & Hall, L. C. (2020). The relationship between problem gambling, excessive gaming, psychological distress and spending on loot boxes in Aotearoa New Zealand, Australia, and the United States: A cross-national survey. *PLoS ONE, 15*(3), e0230378. https://doi.org/10.1371/journal.pone.0230378

Garrett, E. P., Drummond, A., Lowe-Calverley, E., & Sauer, J. D. (2023). Current loot box warnings are ineffective for informing consumers. *Computers in Human Behavior, 139*, 107534. https://doi.org/10.1016/j.chb.2022.107534

González-Cabrera, J., Basterra-González, A., Ortega-Barón, J., Caba-Machado, V., Díaz-López, A., Pontes, H. M., & Machimbarrena, J. M. (2023). Loot box purchases and their relationship with internet gaming disorder and online gambling disorder in adolescents: A prospective study. *Computers in Human Behavior, 143*, 107685. https://doi.org/10.1016/j.chb.2023.107685

Grosemans, E., De Cock, R., Bradt, L., & Soenens, B. (2025). From gambling-like elements in and around video games to monetary gambling: Testing a pathway model among adolescents. *International Gambling Studies, 25*(3), 472–494. https://doi.org/10.1080/14459795.2025.2567896

Kamamura, T., Koyama, Y., Mori, T., Motonishi, T., & Ogawa, K. (2023). Loot box gambling and economic preferences: A survey analysis of Japanese adolescents and young adults. *Applied Economics, 55*(44), 5213–5229. https://doi.org/10.1080/00036846.2022.2138817

Kristiansen, S., & Severin, M. C. (2020). Loot box engagement and problem gambling among adolescent gamers: Findings from a national survey. *Addictive Behaviors, 103*, 106254. https://doi.org/10.1016/j.addbeh.2019.106254

Ma, C., Shao, J., & Li, P. (2025). Monetization mechanisms in gacha games: The behavioral triad of pricing strategies, pity systems, and belief of luck. *Entertainment Computing, 55*, 101044. https://doi.org/10.1016/j.entcom.2025.101044

Shibuya, A., Teramoto, M., Shoun, A., & Akiyama, K. (2019). Long-term effects of in-game purchases and event game mechanics on young mobile social game players in Japan. *Simulation & Gaming, 50*(1), 76–92. https://doi.org/10.1177/1046878118819677

Spicer, S. G., Nicklin, L. L., Uther, M., Lloyd, J., Lloyd, H., & Close, J. (2022). Loot boxes, problem gambling and problem video gaming: A systematic review and meta-synthesis. *New Media & Society, 24*(4), 1001–1022. https://doi.org/10.1177/14614448211027175

Wardle, H., & Zendle, D. (2021). Loot boxes, gambling, and problem gambling among young people: Results from a cross-sectional online survey. *Cyberpsychology, Behavior, and Social Networking, 24*(4), 267–274. https://doi.org/10.1089/cyber.2020.0299

Wen, J., Zhang, Z., Tran, T. M., Mu, L., Rahman, T., & Jin, H. (2024). Folk models of loot boxes in video games. *Proceedings of the ACM on Human-Computer Interaction, 8*(CHI PLAY), 1–23. https://doi.org/10.1145/3677072

Xiao, L. Y. (2025). Failing to protect the online consumer: Poor compliance with Dutch loot box and video game consumer protection guidelines. *International Journal of Law and Information Technology, 33*, eaaf011. https://doi.org/10.1093/ijlit/eaaf011

Xiao, L. Y., Fraser, T. C., & Newall, P. W. S. (2023). Opening Pandora’s loot box: Weak links between gambling and loot box expenditure in China, and player opinions on probability disclosures and pity-timers. *Journal of Gambling Studies, 39*(2), 645–668. https://doi.org/10.1007/s10899-022-10148-0

Xiao, L. Y., Henderson, L. L., & Newall, P. W. S. (2023). What are the odds? Poor compliance with UK loot box probability disclosure industry self-regulation. *PLoS ONE, 18*(9), e0286681. https://doi.org/10.1371/journal.pone.0286681

Xiao, L. Y., Henderson, L. L., Yang, Y., & Newall, P. W. S. (2024). Gaming the system: Suboptimal compliance with loot box probability disclosure regulations in China. *Behavioural Public Policy, 8*(3), 590–616. https://doi.org/10.1017/bpp.2021.23

Zendle, D., & Cairns, P. (2018). Video game loot boxes are linked to problem gambling: Results of a large-scale survey. *PLoS ONE, 13*(11), e0206767. https://doi.org/10.1371/journal.pone.0206767

Zendle, D., & Cairns, P. (2019). Loot boxes are again linked to problem gambling: Results of a replication study. *PLoS ONE, 14*(3), e0213194. https://doi.org/10.1371/journal.pone.0213194

Zendle, D., Meyer, R., Cairns, P., Waters, S., & Ballou, N. (2020). The prevalence of loot boxes in mobile and desktop games. *Addiction, 115*(9), 1768–1772. https://doi.org/10.1111/add.14973

### 监管与行业文件

Apple Inc. (2017). *App Store review guidelines* (Section 3.1.1, loot boxes). https://developer.apple.com/app-store/review/guidelines/

Belgian Gaming Commission. (2018, April 25). *Les lootboxes de trois jeux vidéo contraires à la législation relative aux jeux de hasard*. https://www.koengeens.be/fr/news/2018/04/25/les-lootboxes-de-trois-jeux-video-contraires-a-la-legislation-relative-aux-jeux-de-hasard

Computer Entertainment Supplier’s Association. (2016, April 27). *ネットワークゲームにおけるランダム型アイテム提供方式運営ガイドライン*. https://www.cesa.or.jp/information/info6/000993/release20160427.html

Consumer Protection Committee, Executive Yuan (Taiwan). (2022). *Disclosing loot box odds to protect gamers’ interests*. https://cpc.ey.gov.tw/

Department for Digital, Culture, Media & Sport (UK). (2022). *Government response to the call for evidence on loot boxes in video games*. https://www.gov.uk/government/consultations/loot-boxes-in-video-games-call-for-evidence

Department for Digital, Culture, Media & Sport (UK). (2023). *Loot boxes in video games: Update on improvements to industry-led protections*. https://www.gov.uk/guidance/loot-boxes-in-video-games-update-on-improvements-to-industry-led-protections

Federal Trade Commission. (2019). *Inside the game: Unlocking the consumer issues surrounding loot boxes*. https://www.ftc.gov/news-events/events/2019/08/inside-game-unlocking-consumer-issues-surrounding-loot-boxes

Game Rating and Administration Committee (Korea). (2024). *확률형 아이템 정보공개 관련 해설서* (English guidelines). https://www.grac.or.kr/

Ministry of Culture (China). (2016). *文化部关于规范网络游戏运营加强事中事后监管工作的通知*（文市发〔2016〕32号）. https://www.mcprc.gov.cn/

Ministry of Culture and Tourism (China). (2019). *文化和旅游部关于废止《网络游戏管理暂行办法》和《旅游发展规划管理办法》的决定*. https://www.gov.cn/zhengce/zhengceku/2019-12/02/content_5457656.htm

Ministry of Culture, Sports and Tourism (Korea). (2024). *3월 22일부터 확률형 아이템의 정보 공개를 의무화합니다*. https://m.korea.kr/

State Administration for Market Regulation (China). (2023). *盲盒经营行为规范指引（试行）*. https://www.gov.cn/lianbo/bumen/202306/content_6886698.htm

### 报道与工作论文

Donga. (2026, February 4). *제재에도 ‘아이템 뽑기’ 확률 속이는 게임사… 2년새 2720건 적발*. https://bizn.donga.com/news/article/all/20260204/133292863/3

GameLook. (2025, January 6). *中国游戏公司成“出头鸟”！韩监管发出首份整改令，或成概率新法首案*. http://www.gamelook.com.cn/2025/01/561821/

Wang, J.-J., Li, A.-J., et al. (2025). Verifying loot-box probability without source-code disclosure. *2024 Annual Computer Security Applications Conference (ACSAC)*, 505–519. https://ieeexplore.ieee.org/document/10917429

---

**最后说明**：本报告把“监管要求”与“行业实践”分开写；把“同行评审结论”与“监管/媒体叙述”分开标注；把“已读全文”“仅读摘要”“仅读片段”分开列出。凡涉及具体法律条文、罚款金额、生效日期，建议在正式引用前再核对一次官方原文。
