#!/usr/bin/env python3

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QTabWidget, QWidget, QLabel,
    QTextBrowser, QDialogButtonBox, QHBoxLayout,
)
from PyQt6.QtGui import QFont


# ══════════════════════════════════════════════════════════════════
# P64 S9-3（§3.10.4 配套第 4 条）：「关于」页两处文本改由 BEHAVIOR_REGISTRY 生成
# ══════════════════════════════════════════════════════════════════
# 改前：本页的「保底机制」条目硬编码 4 种（P56 交付的 6 种事件驱动型至今未登记），
# 配置指南的 `type = "..."` 注释硬编码 6 种。硬编码列表已漂移过一次，而「声明与
# 承接分居两处」是本计划审查中出现频率最高的缺陷形态，故改为由 registry 生成：
# 新增 type（含 G3 的两个形态）随 `display_name` / 键自动进入本页，单一真相源。
# 两处**只改文本来源，不改版式**（占位符在字面量内原地替换）。

#: 保底机制清单的占位符（填入 `display_name`，供人阅读）。
_PITY_NAMES_SLOT = '@@PITY_DISPLAY_NAMES@@'
#: 合法 `type` 取值清单的占位符（填入 registry **键**，供人抄写）。
_PITY_KEYS_SLOT = '@@PITY_TYPE_KEYS@@'


def _pity_display_names() -> str:
    """「关于」页保底机制条目：`BEHAVIOR_REGISTRY` 各条目的 `display_name`。"""
    from ..core.pity import BEHAVIOR_REGISTRY
    return ' / '.join(v['display_name'] for v in BEHAVIOR_REGISTRY.values())


def _pity_type_keys() -> str:
    """配置指南的 `type = "..."` 一行：`BEHAVIOR_REGISTRY` 的**键**。

    **用键而非 `display_name`**：该行是给用户抄写的合法 `type` 取值（显示名不是
    合法取值），换成显示名会让这条注释失去作用。两处因此同源不同形（§3.10.4 的
    「两处改为由 `display_name` 生成」按本处用途收窄为「由 registry 生成」）。
    """
    from ..core.pity import BEHAVIOR_REGISTRY
    return ' | '.join(BEHAVIOR_REGISTRY)


def _fill_registry_slots(html: str) -> str:
    """把 HTML 字面量里的两个占位符换成 registry 生成的文本（其余内容原样保留）。"""
    return (html.replace(_PITY_NAMES_SLOT, _pity_display_names())
                .replace(_PITY_KEYS_SLOT, _pity_type_keys()))


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("关于 GachaStat")
        self.setMinimumSize(700, 550)
        self.resize(750, 600)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        header = QHBoxLayout()
        title_label = QLabel("GachaStat")
        title_font = QFont()
        title_font.setPointSize(18)
        title_font.setBold(True)
        title_label.setFont(title_font)
        header.addWidget(title_label)

        from .._version import VERSION_DISPLAY
        ver_label = QLabel(VERSION_DISPLAY)
        ver_font = QFont()
        ver_font.setPointSize(14)
        ver_label.setFont(ver_font)
        ver_label.setStyleSheet("color: #666;")
        header.addWidget(ver_label)
        header.addStretch()
        layout.addLayout(header)

        subtitle = QLabel("蒙特卡洛抽卡模拟与多维分析工具")
        subtitle.setStyleSheet("color: #888; font-size: 12px; margin-bottom: 8px;")
        layout.addWidget(subtitle)

        tabs = QTabWidget()
        tabs.addTab(self._create_about_tab(), "关于")
        tabs.addTab(self._create_version_tab(), "版本历史")
        tabs.addTab(self._create_config_guide_tab(), "配置文件指南")
        tabs.addTab(self._create_algorithms_tab(), "算法说明")
        tabs.addTab(self._create_strategy_tab(), "策略行为说明")
        layout.addWidget(tabs)

        btn_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        btn_box.accepted.connect(self.accept)
        layout.addWidget(btn_box)

    def _create_about_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        browser.setHtml(_fill_registry_slots("""
        <h3>GachaStat</h3>
        <p>一个灵活的蒙特卡洛抽卡模拟与多维分析工具，支持多种保底机制、策略配置和统计分析。</p>

        <h4>核心功能</h4>
        <ul>
            <li><b>灵活的模拟引擎</b>：支持多池、多保底、多策略的抽卡模拟</li>
            <li><b>保底机制</b>：@@PITY_DISPLAY_NAMES@@；featured/standard 槽位分离；多保底管道排序</li>
            <li><b>策略系统</b>：7 种策略（按需追卡、指定池配额、保底预留、目标即停、指定池追卡、固定次数、不抽卡基线）</li>
            <li><b>停止条件系统</b>：6 种停止条件（所有池结束、固定次数、资源阈值、目标达成、抽到指定卡、时间限制）</li>
            <li><b>广义出率（GDR）</b>：17 种可配置的广义出率指标</li>
            <li><b>过程分析</b>：逐池事件推断（7种事件类型）+ AA/BB/AB/BA 四种交叉统计</li>
            <li><b>Bootstrap 稳定性分析</b>：置信区间计算（BCa/GPD/Hill），零额外模拟成本</li>
            <li><b>脆弱性分析</b>：离散分箱 + PAVA 保序估计 + Bootstrap 变更点推断，识别资源脆弱区间</li>
            <li><b>方案搜索</b>：三合一搜索面板——最少资源（二分搜索）、最多目标卡（前进法/后退法）、资源-目标权衡曲线</li>
            <li><b>比较分析</b>：L1 描述统计 → L2 随机占优 → L3 假设检验（KS/MWU/ttest + Holm/BH校正）→ L4 帕累托前沿，四层递进策略比较</li>
            <li><b>数据管理</b>：模拟结果持久化存储（JSON）、可比性指纹检查、多数据集管理</li>
            <li><b>最差影响分析</b>：条件分布下尾分位数评估</li>
            <li><b>风险分析</b>：VaR/CVaR、经验分布、条件分布</li>
            <li><b>权重配置</b>：抽取意愿/错失代价/出卡价值三维权重</li>
        </ul>

        <h4>技术栈</h4>
        <ul>
            <li>Python 3.10+</li>
            <li>PyQt6（GUI）</li>
            <li>NumPy / SciPy（数值计算）</li>
            <li>binsreg (CCFF 2024) —— 分位数分箱</li>
            <li>Plotly（交互式可视化）</li>
            <li>PyInstaller（应用打包，onedir 分发）</li>
        </ul>

        <h4>许可证</h4>
        <p>本项目拟采用 <b>GNU General Public License v3.0 (GPLv3)</b>，但最终许可方式尚未确定。</p>
        <p>GPLv3 允许自由使用、修改和分发，但要求衍生作品必须以相同许可证开源。</p>
        """))
        layout.addWidget(browser)
        return widget

    def _create_version_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)

        from .._version import VERSION_HISTORY
        rows = ""
        for ver, date, desc in VERSION_HISTORY:
            rows += f"<tr><td><b>{ver}</b></td><td>{date}</td><td>{desc}</td></tr>"

        browser.setHtml(f"""
        <h3>版本历史</h3>
        <table border='1' cellpadding='6' cellspacing='0' style='border-collapse:collapse;'>
        <tr style='background:#f0f0f0;'><th>版本</th><th>日期</th><th>说明</th></tr>
        {rows}
        </table>

        <h4>版本号规则 — Pride Versioning</h4>
        <p>版本号格式：<b>PROUD.DEFAULT.SHAME</b></p>
        <ul>
            <li><b>PROUD</b>：做出让你自豪的变更时递增（递增时重置后两位为 0）</li>
            <li><b>DEFAULT</b>：普通发布时递增</li>
            <li><b>SHAME</b>：修复令人尴尬的 bug 时递增</li>
        </ul>
        <p>每次递增高位时，低位归零。PROUD 递增时 DEFAULT 和 SHAME 归零；DEFAULT 递增时 SHAME 归零。</p>
        """)
        layout.addWidget(browser)
        return widget

    def _create_config_guide_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        browser.setHtml(_fill_registry_slots("""
        <h3>配置文件指南</h3>
        <p>所有配置集中在单一 <code>config.toml</code> 文件中，使用标准 TOML 格式。</p>

        <h4>[[card]] — 卡牌定义</h4>
        <pre>[[cards]]
id = "刻晴"
name = "刻晴"
rarity = "ssr"</pre>

        <h4>[resources.defs] + [resources.initial] — 资源定义与初始资源</h4>
        <pre>[resources.defs]
draw_resource = "抽卡资源"
exchange_currency = "兑换货币"

[resources.initial]
draw_resource = 1000
exchange_currency = 0</pre>

        <h4>[[resources.gain_rules]] + [[resources.day_overrides]] — 资源增益</h4>
        <pre>[[resources.gain_rules]]
type = "every_n_days"
param = "7"
gains = { draw_resource = 100 }

[[resources.day_overrides]]
day = 1
gains = { draw_resource = 500 }</pre>
        <p>规则类型：<code>every_n_days</code>, <code>weekly</code>, <code>monthly_day</code>, <code>monthly_week</code>。</p>

        <h4>[[banner]] — Banner 定义（P61）</h4>
        <pre>[[banner]]
id = "pool_0"
name = "常驻池"
enabled = true
start_day = 0        # 开启（天）
end_day = 21         # 关闭（天）；省略 = 永久开放，延续到最后一个有结束时间的 Banner

[[banner.pool]]
id = "main"
cost = "draw_resource:160"
batch_size = 1
max_draws = 0        # 0=无限制；一次性池 = batch_size（抽满一个批次即关闭）
excludes_all_pity = false

[[banner.pool.reward]]
card_id = "刻晴"
probability = 0.6
rarity = "SSR"
featured = true

[[banner.pool.reward]]
card_id = "班尼特"
probability = 5.1
rarity = "SR"</pre>
        <p><b>费用语法</b>：<code>资源ID:数量</code>。多资源可用 <code>&gt;</code>（大于号）或 <code>,</code>（逗号）分隔，表示按书写顺序的<b>强制优先级</b>——先尝试排在前面的资源，不够再回退到后续资源。</p>
        <p>示例：<code>exchange_currency:5 &gt; draw_resource:160</code> 表示优先消耗兑换货币，不足时再用抽卡资源。</p>
        <p><code>&amp;</code> 表示同时需要多种资源（AND），<code>()</code> 用于分组。完整示例：<code>(draw_resource:160 &gt; exchange_currency:5) &amp; stardust:10</code></p>
        <p>可选 Pool 字段：<code>exchange_card_id</code>（兑换池，100% 出指定卡）、<code>epitomizable_cards</code>（定轨候选）、<code>excludes_all_pity</code>（不计保底）。</p>

        <h4>[[banner.lifecycle]] — 生命周期转换（P61）</h4>
        <pre>[[banner.lifecycle]]
condition = "pool_draws"   # pool_draws | banner_draws | card_obtained | pool_exhausted | time_window
pool = "main"              # 关联池（card_obtained 时为匹配目标）
at = 30                    # 阈值：pool_draws/banner_draws 为抽数；time_window 为天（*DAY 转秒）
match = "card_id"          # card_obtained 匹配方式：card_id | rarity
action = "switch_to"       # switch_to | exhaust_banner
target = "free_10pull"     # switch_to 目标池</pre>
        <p>lifecycle 实现「抽满 N 次切换到下一池」等阶段转换；<code>max_draws</code> 由引擎自动执行（抽满即关闭），无需手写规则。</p>

        <h4>[[pity]] — 保底规则</h4>
        <pre>[[pity]]
name = "ssr_soft"
type = "soft_interval"   # @@PITY_TYPE_KEYS@@
scope = "ssr"
start = 80
end = 90
# target_featured = true  # hard（窄义）/ soft_* 可用（soft 自 2026-10-26 起）
reset = "featured"        # featured | ssr | (scope 值)
pools = ["pool_0.main"]   # 全限定键 {banner_id}.{pool_id}，支持 fnmatch 通配符
counter_init = 0</pre>
        <p>绑定池用全限定键 <code>{banner_id}.{pool_id}</code>（如 <code>pool_0.main</code>），GUI 中经「绑定池」勾选表格生成。</p>
<p><code>target_featured</code> 对 <code>hard</code>（窄义，不含 <code>hard_exclude_owned_*</code> 两条 G3）与 <code>soft_*</code> 三式生效（soft 侧自 2026-10-26「7B 恢复支」起支持，语义为「概率提升只作用于 UP 卡」）；<code>rotating</code> / <code>targeted</code> 族仍不消费该字段。</p>

        <h4>[[targets]] — 目标卡</h4>
        <pre>[[targets]]
card_id = "刻晴"
quantity = 2
pool_ids = ["pool_0", "pool_1"]   # Banner 级 id</pre>

        <h4>[[weights]] — 权重配置（可选）</h4>
        <pre>[[weights]]
card_id = "刻晴"
desire = 2.0
miss_cost = 1.2
card_value = 1.5</pre>
        <p>所有卡默认权重 1.0。desire_weight 影响前进法排序，miss_cost_weight 影响后退法排序，card_value 影响出卡价值计算。</p>
        """))
        layout.addWidget(browser)
        return widget

    def _create_algorithms_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        browser.setHtml("""
        <h3>算法说明</h3>

        <h4>蒙特卡洛模拟</h4>
        <p>核心模拟引擎采用蒙特卡洛方法，通过大量随机抽样估计概率分布。标准误 SE = σ/√N，其中 N 为模拟次数。</p>

        <h4>广义出率（GDR）计算</h4>
        <p>支持 17 种 GDR 指标，均从 CompactResult 中 O(1) 计算。标有 <b>↓</b> 的指标 lower_is_better（值越低越好）。</p>
        <p><b>多资源类型支持</b>（v2.0）：资源剩余、资源消耗、目标卡出卡效率、每目标卡资源消耗 4 个指标支持按资源类型展开（如「资源剩余 (抽卡资源)」「资源剩余 (兑换货币)」）。GDR 下拉框中选中不同资源类型的指标后，公式中的 <code>resource_id</code> 自动联动切换，从 CompactResult 的对应字段读取数据。</p>

        <h5>目标达成类</h5>
        <ul>
            <li><b>简单目标达成率</b> = &Sigma; min(抽到数<sub>i</sub>, 需求量<sub>i</sub>) / &Sigma; 需求量<sub>i</sub></li>
            <li><b>目标卡收集率</b> = 至少抽到1张的目标卡种类数 / 目标卡总种类数</li>
            <li><b>抽出全部目标卡</b> = 所有目标卡均满足需求量 → 1.0，否则 → 0.0（二值）</li>
            <li><b>SSR收集率</b> = 至少抽到1张的SSR种类数 / SSR总种类数</li>
        </ul>

        <h5>资源效率类</h5>
        <ul>
            <li><b>资源剩余</b> = 模拟结束时的 <code>final_resources[resource_id]</code>（<code>resource_id</code> 由 GDR key 中 <code>:</code> 后的部分指定，默认 <code>draw_resource</code>）</li>
            <li><b>资源消耗</b> <b>↓</b> = 模拟期间消耗的 <code>total_consumed[resource_id]</code></li>
            <li><b>目标卡出卡效率</b> = &Sigma; min(抽到数<sub>i</sub>, 需求量<sub>i</sub>) / 资源消耗量。分母取 <code>total_consumed[resource_id]</code></li>
            <li><b>每目标卡资源消耗</b> <b>↓</b> = 资源消耗量 / &Sigma; min(抽到数<sub>i</sub>, 需求量<sub>i</sub>)（与出卡效率互为倒数，分母为0时返回NaN）</li>
            <li><b>抽数转化效率</b> = (角色/武器池实际抽数 &times; 每抽成本) / 资源消耗量。<b>固定使用 <code>draw_resource</code>，不参与多资源类型展开。</b>原因：分子（实际抽数 × 每抽成本）和分母（资源消耗）处于同一资源体系（抽卡资源），衡量的是抽卡资源体系内部的转化效率；兑换货币有独立的获取/消耗路径，不存在「抽数」与「兑换货币消耗」之间的转化关系，公式本身对兑换货币无意义。</li>
            <li><b>额外目标卡</b> = &Sigma; max(抽到数<sub>i</sub> - 需求量<sub>i</sub>, 0)</li>
        </ul>
        <p><b>⚠ 语义警示</b>：「目标卡出卡效率」和「每目标卡资源消耗」使用 <code>exchange_currency</code>（兑换货币）时的解释力取决于兑换货币是否用于获取目标卡。若兑换货币仅用于兑换非目标卡，则这两个指标的分母（兑换货币消耗量）与分子（目标卡获得量）不在同一因果链上，指标数值可能不反映实际出卡效率。建议仅在兑换池产出目标卡时使用兑换货币维度的这两个指标。</p>

        <h5>抽卡过程类</h5>
        <ul>
            <li><b>非保底抽卡数</b> = 总抽数 - 保底触发次数</li>
            <li><b>保底抽卡数</b> = 保底触发次数</li>
            <li><b>目标卡出数</b> = &Sigma; 抽到数<sub>i</sub>（不按需求量截断，含溢出）</li>
            <li><b>每池下池出卡率</b> = &Sigma;<sub>各池</sub> (池内目标卡抽到次数) / 有抽卡记录的池数</li>
        </ul>

        <h5>加权综合类</h5>
        <ul>
            <li><b>加权满意度</b> = &Sigma;<sub>i</sub> [ min(抽到<sub>i</sub>, 需求<sub>i</sub>) &times; 抽取意愿<sub>i</sub> - max(需求<sub>i</sub>-抽到<sub>i</sub>, 0) &times; 错失代价<sub>i</sub> ]</li>
            <li><b>总出卡价值</b> = &Sigma; (抽到数<sub>i</sub> &times; 出卡价值权重<sub>i</sub>)</li>
            <li><b>专武角色比</b> = 已获取专武数 / 已获取角色数（仅当对应角色至少持有1张时计入专武；需配置角色-武器对应表）</li>
        </ul>

        <h4>脆弱性分析</h4>
        <p>对每个池子，使用三阶段管线估计条件失败概率 P(失败 | 资源剩余)：</p>
        <ol>
            <li><b>binsglm 分位数分箱</b>（CCFF 2024）——IMSE 准则自动选择箱数，每箱约等样本量，自适应数据密度</li>
            <li><b>PAVA 保序估计</b>（Pool Adjacent Violators Algorithm）——在单调递减约束下合并采样逆向波动，输出分段常数保序估计 θ̃_j</li>
            <li><b>Bootstrap 变更点推断</b>——ĵ* = max{j: θ̃_j > α}，在固定箱边界上非参数 Bootstrap 构造 95% 变更点置信区间</li>
        </ol>
        <p>脆弱区间右界取变更点 CI 上界（保守端），左界固定为第一个分箱左界（约等于数据最小值）。单调递减作为可检验的结构假设——检测到策略断点时通过状态栏警告提示，建议人工复核相关脆弱区间。</p>
        <p><b>注：</b>脆弱性分析估计的是「给定池结束时资源剩余为 X 时，最终失败的条件概率」，反映的是关联关系而非因果关系——低资源和高失败率可能源于共同的运气因素。</p>

        <h4>过程分析</h4>
        <p>对每次模拟的每个池子推断事件类型（7种）：保底命中（pity_hit）、提前出货（early_hit）、未出（miss）、跳过（skip）、忽略（ignore）、兑换（exchange）、未兑换（no_exchange）。四种交叉统计：</p>
        <ul>
            <li><b>AA（事件模式）</b>：事件序列的联合分布，支持 raw/sequence/set/count_set/custom 五种模式</li>
            <li><b>BB（成败模式）</b>：池子成败序列的联合分布</li>
            <li><b>AB（事件→成败）</b>：给定事件模式下各池成败的条件概率</li>
            <li><b>BA（成败→事件）</b>：给定成败模式下事件发生的条件概率</li>
        </ul>

        <h4>Bootstrap 稳定性分析</h4>
        <p>对已有模拟结果做有放回重抽样（B=1000），估计统计量的抽样分布和置信区间，<b>零额外模拟成本</b>。支持四种方法：</p>
        <ul>
            <li><b>标准 Bootstrap</b>：百分位法，一阶准确 O(1/√n)</li>
            <li><b>BCa</b>：偏差校正加速 Bootstrap，二阶准确 O(1/n)，校正偏态</li>
            <li><b>m-out-of-n</b>：厚尾分布下的一致性改进</li>
            <li><b>参数 GPD Bootstrap</b>：尾部分位数的参数化方法，从拟合广义 Pareto 分布抽样</li>
        </ul>
        <p>自动厚尾检测（Hill 估计量）+ 总变差（TVD）衡量分布估计稳定性。</p>

        <h4>方案搜索</h4>
        <p>统一搜索引擎，两种起点 × 四种模式：</p>
        <ul>
            <li><b>起点选择</b>：完整时间线（从第一个池开始）或 退路点（从指定池开始，模拟已消耗部分资源）</li>
            <li><b>最少资源</b>：在成功率 ≥ 阈值约束下，二分搜索最小额外资源投入——先翻倍找上界（15次），再二分精确定位</li>
            <li><b>最多目标卡</b>：在固定资源预算下最大化目标卡数量——前进法（按 desire_weight 降序逐个添加，直到成功率低于阈值）或后退法（按 miss_cost_weight 升序逐个移除，直到成功率高于阈值）</li>
            <li><b>Pareto 权衡曲线</b>：枚举目标集大小，每步搜索满足阈值的最少资源，描绘资源投入与目标数量的权衡边界（贪心近似）</li>
        </ul>

        <h4>最差影响分析</h4>
        <p>基于条件资源分布（按成功/失败分组），计算失败组资源的 α 分位数（VaR），评估最差情况下剩余资源能支撑多少个后续池子。使用蒙特卡洛模拟估计连续通关池数的分布。</p>

        <h4>风险分析</h4>
        <ul>
            <li><b>VaR</b>（Value at Risk）：极端分位数（p &le; 0.1 或 p &ge; 0.9）使用<b>广义 Pareto 分布（GPD）外推</b>（Pickands-Balkema-de Haan 定理），非极端分位数使用经验分位数（线性插值）</li>
            <li><b>CVaR</b>（Conditional VaR / Expected Shortfall）：极端尾部（&alpha; &le; 0.1）使用 GPD 外推，非极端尾部使用经验尾部均值</li>
            <li><b>经验 CDF</b>：排序数组的二分搜索</li>
            <li><b>条件分布</b>：按阈值分组后的子分布，同样享受 EVT 精度提升</li>
        </ul>

        <h4>经验分布</h4>
        <p>分位数计算根据分位水平自动选择方法：非极端分位数（0.1 &lt; p &lt; 0.9）使用<b>线性插值法</b>；极端分位数（p &le; 0.1 或 p &ge; 0.9）使用<b>广义 Pareto 分布（GPD）外推</b>，基于 Pickands-Balkema-de Haan 定理（超额分布收敛到 GPD）。直方图分箱使用<b>IQR 自适应法</b>：当四分位距/全距 &lt; 0.05 时（集中分布），使用 50-200 个 bin；否则使用 30 个 bin。</p>

        <h4>EVT 尾部拟合</h4>
        <p>极端分位数的经验估计标准误高（5% 分位数标准误约为中心分位数的 28 倍）。EVT 尾部拟合通过以下方式改善精度：</p>
        <ul>
            <li><b>Peaks Over Threshold（POT）</b>：选取超过自适应阈值的超额值，拟合广义 Pareto 分布</li>
            <li><b>自适应阈值</b>：保证 100-500 个超额样本，样本量越大阈值越高（Coles 2001「阈值尽可能高」原则）</li>
            <li><b>上下尾统一处理</b>：上尾直接拟合标准 POT；下尾通过取负法（Y = -X）转换为右尾问题，统一公式消除歧义</li>
            <li><b>MLE 正则性检查</b>：拟合后检查形状参数 &xi;，&xi; &lt; -1 强制回退经验方法（Smith 1985）</li>
            <li><b>0 行 GUI 改动</b>：在 EmpiricalDistribution 核心层集成，所有面板自动受益</li>
        </ul>

        <h4>转移矩阵</h4>
        <p>计算相邻池子之间成功/失败状态的 2×2 转移概率矩阵，用于分析池间成败依赖关系。</p>
        """)
        layout.addWidget(browser)
        return widget

    def _create_strategy_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        browser.setHtml("""
        <h3>策略行为说明</h3>
        <p>以下逐一说明每种策略的决策逻辑。所有策略均为<b>一阶启发式</b>（仅检查当前状态，不递归评估未来价值），这在抽卡最优策略 NP-hard 的背景下是有意的设计选择。</p>
        <p><b>通用规则</b>：所有策略优先检查兑换池——若目标卡可通过兑换获得且兑换池可用，优先执行兑换（兑换不消耗保底、不触发保底重置）。兑换检查失败后才进入各自的抽卡逻辑。</p>

        <h4>1. 按需追卡 (smart)</h4>
        <p><b>一句话</b>：当前池里有我还缺少的目标卡 → 抽；没有 → 等到池子过期。</p>
        <p><b>决策顺序</b>：</p>
        <ol>
            <li>有目标卡缺量且兑换池可用 → 兑换</li>
            <li>遍历当前开放池，找到第一个「含缺量目标卡 + 资源够抽」的池子 → 抽</li>
            <li>都不满足 → 等待（最短等到下一个池子过期）</li>
        </ol>
        <p><b>适用场景</b>：用户有明确的目标卡列表，只想为缺少的卡投入资源，不浪费在已完成的目标上。</p>
        <p><b>局限</b>：不比较池间优劣——两个池子同时开且都含目标卡时，按遍历顺序选第一个，不考虑「抽 A 池更划算」。</p>

        <h4>2. 指定池配额 (pool_quota)</h4>
        <p><b>一句话</b>：每个池子抽够指定数量就停手。</p>
        <p><b>决策顺序</b>：</p>
        <ol>
            <li>有目标卡缺量且兑换池可用 → 兑换</li>
            <li>遍历当前开放池，找到「含缺量目标卡 + 未达配额上限 + 资源够」的池子 → 抽</li>
            <li>若上一步无匹配，找任意「未达配额上限 + 资源够」的池子（即使不含目标卡）→ 抽</li>
            <li>都不满足 → 等待</li>
        </ol>
        <p><b>参数</b>：<code>pool_quotas</code>——字典，key=池ID，value=该池最多抽多少次；<code>prefer_target</code>（默认开）——是否优先抽还有目标的池，关闭后按池开放时间顺序抽到配额；<code>stop_when_target_met</code>（默认关）——全部目标满足后是否停止消耗剩余配额。</p>
        <p><b>适用场景</b>：用户想限制每个池子的投入上限（如「角色池最多 50 抽，武器池最多 30 抽」）。默认在配额内优先追目标卡；关闭 <code>prefer_target</code> 即为纯配额制（不看目标）；打开 <code>stop_when_target_met</code> 则目标达成后不再抽。</p>

        <h4>3. 保底预留 (pity_reserve)</h4>
        <p><b>一句话</b>：保底快到了才抽，否则憋着。</p>
        <p><b>决策顺序</b>：</p>
        <ol>
            <li>有目标卡缺量且兑换池可用 → 兑换</li>
            <li>遍历当前开放池，仅考虑含缺量目标卡的池子 → 检查该池当前保底概率（SSR 总概率）</li>
            <li>若 SSR 概率 ≥ 阈值（默认 80%，对应于软保底区间中后段）→ 抽</li>
            <li>否则 → 等待（不消耗资源在低概率抽卡上）</li>
        </ol>
        <p><b>参数</b>：<code>pity_threshold_pct</code>——保底概率阈值（百分比，默认 80%）。设得越高越保守（只在接近硬保底时才出手）。</p>
        <p><b>适用场景</b>：资源极度紧缺时最大化 SSR 期望产出——只在概率最高的时机抽卡。</p>
        <p><b>局限</b>：可能错过「提前出货」的机会（在低概率时不出手），且如果保底一直不到阈值就长期不抽、可能池子过期。</p>

        <h4>4. 目标即停 (stop_on_target)</h4>
        <p><b>一句话</b>：抽到目标就立即停手，见好就收。</p>
        <p><b>决策顺序</b>：</p>
        <ol>
            <li>若启用了 <code>stop_on_featured</code> 且上一发触发了保底（抽到了 up SSR）→ 立即停止</li>
            <li>若启用了 <code>stop_on_any_target</code> 且任意目标卡已满足需求量 → 立即停止</li>
            <li>有目标卡缺量且兑换池可用 → 兑换</li>
            <li>遍历当前开放池，找「含缺量目标卡 + 资源够」的池子 → 抽</li>
            <li>都不满足 → 等待</li>
        </ol>
        <p><b>参数</b>：<code>stop_on_featured</code>（默认开）——保底出 up 即停；<code>stop_on_any_target</code>（默认关）——任意目标卡满需求即停。</p>
        <p><b>适用场景</b>：模拟「抽到一个就跑」的玩家行为——不追求满破，只求拥有。</p>

        <h4>5. 指定池追卡 (target_hunting)</h4>
        <p><b>一句话</b>：只在用户指定的那几个池子里抽。</p>
        <p><b>决策顺序</b>：</p>
        <ol>
            <li>过滤当前开放池 → 仅保留 ID 在 <code>target_pool_ids</code> 中的池子</li>
            <li>遍历过滤后的池子，第一个资源够的 → 抽</li>
            <li>都不够 → 等待</li>
        </ol>
        <p><b>参数</b>：<code>target_pool_ids</code>——目标池 ID 列表。</p>
        <p><b>适用场景</b>：用户只想抽特定限定池（如「只抽周年庆限定，其他一概不理」），完全无视非目标池。</p>
        <p><b>局限</b>：不检查目标卡需求——即使目标卡已满也会继续抽（除非受停止条件约束）。</p>

        <h4>6. 固定次数 (fixed_count)</h4>
        <p><b>一句话</b>：抽满 N 次就停，不管结果。</p>
        <p><b>决策顺序</b>：</p>
        <ol>
            <li>总抽数已达 <code>count</code> → 立即停止</li>
            <li>否则 → 抽第一个当前开放的池子（不检查目标卡、不检查兑换池）</li>
        </ol>
        <p><b>参数</b>：<code>count</code>——抽卡总次数。</p>
        <p><b>适用场景</b>：模拟固定预算下的期望结果（如「100 抽能出多少金」），或作为其他策略的对照基线。</p>

        <h4>7. 不抽卡基线 (no_draw)</h4>
        <p><b>一句话</b>：一次都不抽，只积累每日资源。</p>
        <p><b>行为</b>：始终等待，跳过所有池子和兑换。</p>
        <p><b>适用场景</b>：计算资源累积的基线水平——「完全不抽卡的话到 T 时刻我有多少资源」，作为其他策略资源效率的比较基准；也用于单独查看资源的自然增长速度。</p>
        """)
        layout.addWidget(browser)
        return widget
