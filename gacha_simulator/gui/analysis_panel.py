#!/usr/bin/env python3

from pathlib import Path

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QGroupBox, QScrollArea, QCheckBox, QSplitter, QComboBox,
    QSpinBox, QDoubleSpinBox,
    QGridLayout, QProgressBar, QSizePolicy,
    QFrame,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal

from ..paths import get_user_data_dir


ANALYSIS_CATEGORIES = {
    '总体广义出率分析': [
        ('gdr_dist', 'GDR分布'),
        ('joint_gdr', 'GDR联合分布'),
        ('gdr_statistics', 'GDR指标统计'),
        ('correlation', 'GDR指标相关性'),
    ],
    '成功率分析': [
        ('success_rate', '成功率分析'),
    ],
    '风险分析': [
        ('risk_var_cvar', 'VaR/CVaR分析'),
        ('risk_worst_case', '最差情形分析'),
        ('risk_best_case', '最好情形分析'),
        ('conditional_dist', '条件分布'),
    ],
    '时间演化': [
        ('time_series', 'GDR时间序列演化'),
        ('time_heatmap', '时间-GDR热力图'),
        ('draws_vs_gdr', '抽卡数-目标达成率散点图'),
        ('waterfall_3d', '3D瀑布图'),
        ('waterfall_2d', '2D压缩瀑布图'),
    ],
    '每池分析': [
        ('per_pool_draws', '每池抽卡数统计'),
        ('per_pool_target_rate', '每池目标卡数'),
        ('per_pool_pity_rate', '每池保底数'),
        ('cumulative_by_banner', '截止每 banner 的GDR分布'),
        ('transition_analysis', '转变分析'),
    ],
}


_EXPANDABLE_KEYS = {'gdr_dist', 'joint_gdr', 'risk_worst_case', 'risk_best_case', 'conditional_dist', 'transition_analysis', 'cumulative_by_banner', 'success_rate'}

# 渲染顺序：按 ANALYSIS_CATEGORIES 中定义的出现顺序排列图表
_CHART_DISPLAY_ORDER: dict[str, int] = {}
_order_idx = 0
for _cat, _items in ANALYSIS_CATEGORIES.items():
    for _key, _label in _items:
        _CHART_DISPLAY_ORDER[_key] = _order_idx
        _order_idx += 1


class AnalysisItemWidget(QFrame):
    checked_changed = pyqtSignal(str, bool)

    def __init__(self, key, label, parent=None):
        super().__init__(parent)
        self.key = key
        self._expanded = False
        self._setup_ui(label)

    def _setup_ui(self, label):
        self.setFrameShape(QFrame.Shape.StyledPanel)

        self._main_layout = QVBoxLayout(self)
        self._main_layout.setContentsMargins(0, 0, 0, 0)
        self._main_layout.setSpacing(0)

        self._header = QWidget()
        header_layout = QHBoxLayout(self._header)
        header_layout.setContentsMargins(6, 4, 6, 4)
        header_layout.setSpacing(4)

        self._toggle_btn = QPushButton("▶")
        self._toggle_btn.setFixedSize(16, 16)
        self._toggle_btn.setStyleSheet("""
            QPushButton {
                border: none;
                background: transparent;
                font-size: 10px;
                padding: 0px;
            }
        """)
        self._toggle_btn.clicked.connect(self._toggle_expand)
        header_layout.addWidget(self._toggle_btn)

        self._checkbox = QCheckBox(label)
        self._checkbox.toggled.connect(self._on_checked)
        header_layout.addWidget(self._checkbox)
        header_layout.addStretch()

        self._main_layout.addWidget(self._header)

        self._config_widget = QWidget()
        self._config_layout = QVBoxLayout(self._config_widget)
        self._config_layout.setContentsMargins(28, 4, 8, 6)
        self._config_layout.setSpacing(3)
        self._config_widget.setVisible(False)
        self._main_layout.addWidget(self._config_widget)

    def _toggle_expand(self):
        self._expanded = not self._expanded
        self._config_widget.setVisible(self._expanded)
        self._toggle_btn.setText("▼" if self._expanded else "▶")

    def _on_checked(self, checked):
        self.checked_changed.emit(self.key, checked)
        if checked and not self._expanded:
            self._toggle_expand()
        if not checked and self._expanded:
            self._toggle_expand()

    def isChecked(self):
        return self._checkbox.isChecked()

    def setChecked(self, checked):
        self._checkbox.setChecked(checked)

    def config_layout(self):
        return self._config_layout

    def add_config_row(self, label_text, widget):
        row = QHBoxLayout()
        row.setSpacing(4)
        lbl = QLabel(label_text)
        lbl.setStyleSheet("font-size: 11px;")
        row.addWidget(lbl)
        row.addWidget(widget)
        self._config_layout.addLayout(row)
        return row

    def add_config_widget(self, widget):
        self._config_layout.addWidget(widget)
        return widget



class AnalysisWorker(QThread):
    finished = pyqtSignal(dict)
    progress = pyqtSignal(str, int)
    error = pyqtSignal(str)

    def __init__(self, results, ctx, pool_end_times, selected, alpha, output_dir, store=None, success_criteria='all_targets', cond_gdr='抽出全部目标卡', target_gdr='资源剩余', cond_threshold=0.5, primary_gdr='简单目标达成率', best_primary_gdr='简单目标达成率', gdr_dist_selections=None, joint_gdr_keys=None, joint_gdr_density=True, joint_gdr_marginals=False, cumulative_by_pool_selections=None, worst_case_cond_selections=None, best_case_cond_selections=None, draw_sequences=None, heatmap_data=None, cumulative_snapshots=None, transition_flags=None, use_draw_units=False, cost_per_draw=160, no_draw_resource=None, no_draw_resources=None, no_draw_pool_resources=None, pool_names=None, success_rate_gdr=None, success_rate_scope='overall', success_rate_threshold=1.0, success_rate_conf=0.95, success_rate_pool_idx=0):
        super().__init__()
        self._store = store
        self.results = results
        self.ctx = ctx
        self.pool_end_times = pool_end_times
        self.selected = selected
        self.alpha = alpha
        self.output_dir = Path(output_dir)
        self.success_criteria = success_criteria
        self.cond_gdr = cond_gdr
        self.target_gdr = target_gdr
        self.cond_threshold = cond_threshold
        self.primary_gdr = primary_gdr
        self.best_primary_gdr = best_primary_gdr
        self.gdr_dist_selections = gdr_dist_selections or {}
        self.joint_gdr_keys = tuple(joint_gdr_keys or ())
        self.joint_gdr_density = bool(joint_gdr_density)
        self.joint_gdr_marginals = bool(joint_gdr_marginals)
        self.cumulative_by_pool_selections = cumulative_by_pool_selections or set()
        self.worst_case_cond_selections = worst_case_cond_selections or set()
        self.best_case_cond_selections = best_case_cond_selections or set()
        self.draw_sequences = draw_sequences or []
        self.heatmap_data = heatmap_data or {}
        self.cumulative_snapshots = cumulative_snapshots or {}
        self.transition_flags = transition_flags or []
        self.use_draw_units = use_draw_units
        self.cost_per_draw = cost_per_draw
        if store and hasattr(store, 'pools'):
            from gacha_simulator.core.retreat_search import extract_cost_per_draw_by_resource
            self._cost_per_draw_by_resource = extract_cost_per_draw_by_resource(store.pools)
        else:
            self._cost_per_draw_by_resource = {}
        self.no_draw_resource = no_draw_resource
        self.no_draw_resources = no_draw_resources or {}
        self.no_draw_pool_resources = no_draw_pool_resources or {}
        self.pool_names = pool_names or {}
        # P43: 成功率分析参数
        self.success_rate_gdr = success_rate_gdr
        self.success_rate_scope = success_rate_scope
        self.success_rate_threshold = success_rate_threshold
        self.success_rate_conf = success_rate_conf
        self.success_rate_pool_idx = success_rate_pool_idx

    def _emit(self, msg, pct):
        self.progress.emit(msg, pct)

    def run(self):
        try:
            self._run_impl()
        except Exception as e:
            import traceback
            self.error.emit(f"分析过程发生异常：{e}\n{traceback.format_exc()}")

    def _run_impl(self):
        import numpy as np
        from gacha_simulator.visualization.chart_spec import (
            ChartSpec, ChartAnnotation,
            HistogramData, HistogramOverlay, CDFData, RidgeData,
            ScatterData, Scatter3DData, ScatterTrace, BarData, HeatmapData, Waterfall3DData,
            TableData,
        )
        def _strip_pid(pid: str) -> str:
            """返回池子显示名：优先配置中文名，fallback 为原始 ID。"""
            return self.pool_names.get(pid, pid)

        charts = {}
        ctx = self.ctx
        aggregate_data = self.results
        alpha = self.alpha

        from gacha_simulator.core.gdr import make_gdr_calculator, compute_gdr_result_from_cumulative, get_expanded_gdr_entries, resolve_gdr_definition, is_resource_gdr, parse_gdr_key, ReachabilityIndex
        from gacha_simulator.core.gdr_binning import compute_bins
        from gacha_simulator.core.distribution import EmpiricalDistribution, JointSamples
        from gacha_simulator.core.per_pool_analysis import (
            per_pool_summary_stats,
        )

        ANALYSIS_STEPS = [
            ('_prepare_gdr_dists', '计算GDR分布'),
            ('gdr_dist', 'GDR分布'),
            ('joint_gdr', 'GDR联合分布'),
            ('risk_var_cvar', 'VaR/CVaR分析'),
            ('risk_worst_case', '最差情形分析'),
            ('risk_best_case', '最好情形分析'),
            ('conditional_dist', '条件分布'),
            ('time_series', '时间序列'),
            ('draws_vs_gdr', '抽卡数-目标达成率'),
            ('waterfall_3d', '3D瀑布图'),
            ('waterfall_2d', '2D压缩瀑布图'),
            ('per_pool_draws', '每池分析'),
            ('cumulative_by_banner', '截止每 banner 的GDR分布'),
            ('transition_analysis', '转变分析'),
            ('correlation', '相关性分析'),
            ('success_rate', '成功率分析'),
        ]

        active_steps = []
        for key, label in ANALYSIS_STEPS:
            if key == '_prepare_gdr_dists':
                active_steps.append((key, label))
            elif key in ('per_pool_target_rate', 'per_pool_pity_rate'):
                if 'per_pool_draws' not in [s[0] for s in active_steps] and any(k in self.selected for k in ('per_pool_draws', 'per_pool_target_rate', 'per_pool_pity_rate')):
                    active_steps.append(('per_pool_draws', '每池分析'))
            elif key == 'per_pool_draws':
                if any(k in self.selected for k in ('per_pool_draws', 'per_pool_target_rate', 'per_pool_pity_rate')):
                    active_steps.append((key, label))
            elif key in self.selected:
                active_steps.append((key, label))

        total_steps = len(active_steps)
        completed = 0

        def step_done(label):
            nonlocal completed
            completed += 1
            pct = int(completed / total_steps * 100)
            self._emit(f'{label} ({completed}/{total_steps})', pct)

        target_specs = ctx.target_specs if ctx else {}
        ssr_ids = ctx.ssr_ids if ctx else set()
        weapon_character_map = (
            getattr(ctx, 'weapon_character_map', None) if ctx else None
        )
        _gdr_entries = get_expanded_gdr_entries(
            self._store.resource_defs if self._store else None
        )
        _display_to_key = {
            (('(-)' + display) if lower_is_better else display): key
            for key, display, lower_is_better, _thr in _gdr_entries
        }
        _key_to_display = {
            key: (('(-)' + display) if lower_is_better else display)
            for key, display, lower_is_better, _thr in _gdr_entries
        }

        gdr_dists = {}
        undefined_gdrs = {}
        if any(s[0] == '_prepare_gdr_dists' for s in active_steps):
            self._emit('计算GDR分布 (0/1)...', 0)
            for gdr_key, display, lower_is_better, _thr in _gdr_entries:
                try:
                    checker = make_gdr_calculator(
                        self._store, target_specs, gdr_key, ssr_ids=ssr_ids,
                        weapon_character_map=weapon_character_map,
                    )
                    batch = checker.compute_batch_result(aggregate_data)
                    if not batch.defined:
                        undefined_gdrs[gdr_key] = batch
                        continue
                    gdr_dists[gdr_key] = EmpiricalDistribution(list(batch.values))
                except Exception:
                    pass
            step_done('GDR分布计算完成')

        if self.use_draw_units and self.cost_per_draw > 0:
            for _key in list(gdr_dists.keys()):
                if is_resource_gdr(_key):
                    _orig = gdr_dists[_key]
                    _converted = [v / self.cost_per_draw for v in _orig.samples]
                    gdr_dists[_key] = EmpiricalDistribution(_converted)

        self.output_dir.mkdir(parents=True, exist_ok=True)

        if 'gdr_dist' in self.selected and self.gdr_dist_selections:
            self._emit('生成GDR分布...', int(completed / total_steps * 100))
            for metric_name, chart_types in self.gdr_dist_selections.items():
                metric_key = _display_to_key.get(metric_name, metric_name)
                _batch = undefined_gdrs.get(metric_key)
                if _batch is not None:
                    charts[f'gdr_undefined_{metric_key}'] = ChartSpec(
                        chart_type="table",
                        data=TableData(
                            headers=["项目", "值"],
                            rows=[
                                ["指标", metric_name],
                                ["状态", "标量分布不可用"],
                                ["未定义样本", f"{_batch.n_undefined} / {_batch.n_total}"],
                                ["原因", "；".join(dict.fromkeys(_batch.reasons)) or _batch.reason],
                                ["建议", "改用联合 GDR 选择两个或三个始终有定义的指标"],
                            ],
                        ),
                        title=f'{metric_name} 未定义',
                    )
                    continue
                dist = gdr_dists.get(metric_key)
                if not dist or dist.n == 0:
                    continue

                no_draw_ref = None
                if parse_gdr_key(metric_key)[0] == 'resource_remaining':
                    _rid = parse_gdr_key(metric_key)[1]
                    _raw_ref = self.no_draw_resources.get(_rid, self.no_draw_resource)
                    if _raw_ref is not None:
                        no_draw_ref = _raw_ref
                        if self.use_draw_units and self.cost_per_draw > 0:
                            no_draw_ref = no_draw_ref / self.cost_per_draw

                _unit_suffix = ' (抽)' if (is_resource_gdr(metric_key) and self.use_draw_units) else ''
                annotations = []
                if no_draw_ref is not None:
                    annotations.append(ChartAnnotation(
                        type="vline", value=no_draw_ref, color="green",
                        dash="dash", text=f'不抽卡基线: {no_draw_ref:.1f}',
                    ))

                if 'hist' in chart_types:
                    samples_arr = np.array(dist.samples)
                    bin_result = compute_bins(
                        metric_key, samples_arr,
                        target_specs=target_specs,
                        cost_per_draw=self.cost_per_draw if is_resource_gdr(metric_key) else None,
                        use_draw_units=False,
                    )
                    _title = f'{metric_name}{_unit_suffix} 分布'
                    if bin_result.inf_label:
                        _title += f' ({bin_result.inf_label})'
                    spec = ChartSpec(
                        chart_type="histogram",
                        data=HistogramData(
                            samples=samples_arr,
                            mean_line=True,
                            quantile_lines=[alpha],
                        ),
                        title=_title,
                        xlabel=f'{metric_name}{_unit_suffix}',
                        ylabel='频数' if not bin_result.density else '概率密度',
                        annotations=list(annotations),
                        layout_hints=bin_result.to_layout_hints(),
                    )
                    # 替换默认分位数线标签为 VaR 格式
                    if spec.annotations:
                        for a in spec.annotations:
                            if a.type == "vline" and a.color == "green":
                                a.text = f'不抽卡基线: {no_draw_ref:.1f}'
                    charts[f'gdr_dist_{metric_name}_hist'] = spec

                if 'cdf' in chart_types:
                    spec = ChartSpec(
                        chart_type="cdf",
                        data=CDFData(samples=np.array(dist.samples)),
                        title=f'{metric_name}{_unit_suffix} 累积分布',
                        xlabel=f'{metric_name}{_unit_suffix}',
                        ylabel='累积概率',
                        annotations=[
                            ChartAnnotation(type="hline", value=alpha, color="orange", dash="dot", text=f'α={alpha:.2f}'),
                        ] + list(annotations),
                    )
                    charts[f'gdr_dist_{metric_name}_cdf'] = spec
            step_done('GDR分布')

        if 'joint_gdr' in self.selected:
            self._emit('生成GDR联合分布...', int(completed / total_steps * 100))
            _joint_keys = tuple(self.joint_gdr_keys or ())
            _joint_batch = None
            _joint_error = ''
            if len(_joint_keys) not in (2, 3) or len(set(_joint_keys)) != len(_joint_keys):
                _joint_error = '需要选择 2 个或 3 个互不相同的 GDR'
            else:
                from gacha_simulator.core.joint_gdr import (
                    JointGDRSpec, compute_joint_gdr_batch, estimate_joint_density,
                )
                _spec = JointGDRSpec(_joint_keys)
                try:
                    _calcs = [
                        make_gdr_calculator(
                            self._store, target_specs, _k, ssr_ids=ssr_ids,
                            weapon_character_map=weapon_character_map,
                        )
                        for _k in _joint_keys
                    ]
                    _joint_batch = compute_joint_gdr_batch(aggregate_data, _spec, _calcs)
                except Exception as exc:
                    _joint_error = f'GDR 计算器构造失败：{exc}'

            if _joint_batch is not None and _joint_batch.defined:
                _arr = np.asarray(_joint_batch.samples, dtype=float)
                _labels = [_key_to_display.get(_k, _k) for _k in _joint_keys]
                for _idx, _k in enumerate(_joint_keys):
                    if self.use_draw_units and self.cost_per_draw > 0 and is_resource_gdr(_k):
                        _arr[:, _idx] = _arr[:, _idx] / self.cost_per_draw
                        _labels[_idx] = f'{_labels[_idx]} (抽)'
                if len(_joint_keys) == 2:
                    charts['joint_gdr'] = ChartSpec(
                        chart_type="scatter",
                        data=ScatterData(x=_arr[:, 0], y=_arr[:, 1], mode="markers"),
                        title=f'GDR联合分布：{_labels[0]} vs {_labels[1]}',
                        xlabel=_labels[0], ylabel=_labels[1],
                    )
                else:
                    _density = (
                        estimate_joint_density(_arr, bins=20)
                        if self.joint_gdr_density else None
                    )
                    charts['joint_gdr'] = ChartSpec(
                        chart_type="scatter3d",
                        data=Scatter3DData(
                            x=_arr[:, 0], y=_arr[:, 1], z=_arr[:, 2], mode="markers",
                            color_values=_density,
                            colorbar_title=("样本密度" if _density is not None else ""),
                        ),
                        title=(
                            f'GDR联合分布：{_labels[0]} vs {_labels[1]} vs {_labels[2]}'
                        ),
                        xlabel=_labels[0], ylabel=_labels[1],
                        layout_hints={"zlabel": _labels[2]},
                    )
                if self.joint_gdr_marginals:
                    for _axis, _label, _col in zip(
                        ('x', 'y', 'z')[:len(_joint_keys)], _labels, range(len(_joint_keys)),
                    ):
                        charts[f'joint_gdr_{_axis}_hist'] = ChartSpec(
                            chart_type="histogram",
                            data=HistogramData(
                                samples=_arr[:, _col], mean_line=True,
                            ),
                            title=f'{_label} 边际分布',
                            xlabel=_label, ylabel='频数',
                        )
            else:
                _rows = [
                    ["状态", "联合 GDR 不可用"],
                    ["未定义样本", (
                        f"{_joint_batch.n_undefined} / {_joint_batch.n_total}"
                        if _joint_batch is not None else '未知'
                    )],
                    ["原因", (
                        "；".join(dict.fromkeys(_joint_batch.reasons)) or _joint_batch.reason
                        if _joint_batch is not None else _joint_error
                    )],
                    ["建议", "改选两个或三个始终有定义的 GDR"],
                ]
                charts['joint_gdr'] = ChartSpec(
                    chart_type="table",
                    data=TableData(headers=["项目", "值"], rows=_rows),
                    title='GDR联合分布',
                )
            step_done('GDR联合分布')

        if 'risk_var_cvar' in self.selected:
            self._emit('生成VaR/CVaR分析...', int(completed / total_steps * 100))
            rows = []
            for name, dist in gdr_dists.items():
                if dist.n < 2:
                    continue
                _display_name = _key_to_display.get(name, name)
                if is_resource_gdr(name) and self.use_draw_units:
                    _display_name = f'{_display_name} (抽)'
                rows.append({
                    'name': _display_name,
                    'VaR': dist.var(alpha),
                    'CVaR': dist.cvar(alpha),
                    'VaR-均值差': dist.var_mean_diff(alpha),
                    'VaR-中位数差': dist.var_median_diff(alpha),
                    'mean': dist.mean(),
                    'median': dist.median(),
                    'std': dist.std(),
                })
            if rows:
                headers = ['GDR指标', '均值', '中位数', '标准差', f'VaR({alpha})', f'CVaR({alpha})', 'VaR-均值差', 'VaR-中位数差']
                table_rows = []
                for r in rows:
                    table_rows.append([
                        r['name'], f"{r['mean']:.4f}", f"{r['median']:.4f}",
                        f"{r['std']:.4f}", f"{r['VaR']:.4f}", f"{r['CVaR']:.4f}",
                        f"{r['VaR-均值差']:.4f}", f"{r['VaR-中位数差']:.4f}",
                    ])
                from gacha_simulator.visualization.chart_spec import TableData
                charts['risk_var_cvar'] = ChartSpec(
                    chart_type="table",
                    data=TableData(headers=headers, rows=table_rows),
                    title='GDR 风险指标 (VaR/CVaR)',
                )
            if undefined_gdrs:
                _rows = []
                for _k, _b in undefined_gdrs.items():
                    _rows.append([
                        _key_to_display.get(_k, _k),
                        f"{_b.n_undefined} / {_b.n_total}",
                        "；".join(dict.fromkeys(_b.reasons)) or _b.reason,
                    ])
                charts['risk_var_cvar_undefined'] = ChartSpec(
                    chart_type="table",
                    data=TableData(
                        headers=["GDR", "未定义样本", "原因"],
                        rows=_rows,
                    ),
                    title='未参与风险表的 GDR',
                )
            step_done('VaR/CVaR分析')

        if 'risk_worst_case' in self.selected:
            self._emit('生成最差情形分析...', int(completed / total_steps * 100))
            primary_name = self.primary_gdr
            primary_key = _display_to_key.get(primary_name, primary_name)
            primary_dist = gdr_dists.get(primary_key)
            primary_defn = resolve_gdr_definition(primary_key)
            primary_lib = primary_defn.lower_is_better if primary_defn else False
            if not primary_dist or primary_dist.n == 0:
                _b = undefined_gdrs.get(primary_key)
                charts['risk_worst_case'] = ChartSpec(
                    chart_type="table",
                    data=TableData(
                        headers=["项目", "值"],
                        rows=[
                            ["状态", "不可用"],
                            ["指标", primary_name],
                            ["未定义样本", f"{_b.n_undefined} / {_b.n_total}" if _b else "未知"],
                            ["原因", ("；".join(dict.fromkeys(_b.reasons)) or _b.reason) if _b else "无数据"],
                            ["建议", "改用联合 GDR 选择两个或三个始终有定义的指标"],
                        ],
                    ),
                    title='最差情形分析',
                )
            if primary_dist and primary_dist.n > 0:
                from gacha_simulator.core.distribution import JointSamples
                if primary_lib:
                    var_val = primary_dist.quantile(1 - alpha)
                    is_in_tail = [v >= var_val for v in primary_dist.samples]
                    tail_label = f'≥上{1-alpha}分位数'
                    tail_label_short = f'上{1-alpha}分位数'
                else:
                    var_val = primary_dist.quantile(alpha)
                    is_in_tail = [v <= var_val for v in primary_dist.samples]
                    tail_label = f'≤VaR({alpha})'
                    tail_label_short = f'VaR({alpha})'
                tail_samples = [primary_dist.samples[i] for i in range(primary_dist.n) if is_in_tail[i]]
                tail_dist = EmpiricalDistribution(tail_samples) if tail_samples else EmpiricalDistribution([])

                table_rows = []
                for name, dist in gdr_dists.items():
                    if dist.n < 2:
                        continue
                    joint = JointSamples([(primary_dist.samples[i], dist.samples[i]) for i in range(primary_dist.n) if i < dist.n])
                    cond_filter = (lambda f: f >= var_val) if primary_lib else (lambda f: f <= var_val)
                    cond_dist = joint.conditional_second(cond_filter)
                    if cond_dist.n > 0:
                        g_mean = dist.mean()
                        g_var = dist.var(alpha)
                        _wc_display = _key_to_display.get(name, name)
                        if is_resource_gdr(name) and self.use_draw_units:
                            _wc_display = f'{_wc_display} (抽)'
                        table_rows.append([
                            _wc_display,
                            f"{cond_dist.n}",
                            f"{g_mean:.4f}",
                            f"{cond_dist.mean():.4f}",
                            f"{cond_dist.mean() - g_mean:.4f}",
                            f"{cond_dist.median():.4f}",
                            f"{cond_dist.std():.4f}",
                            f"{cond_dist.var(alpha):.4f}",
                            f"{g_var - g_mean:.4f}",
                            f"{g_var - dist.median():.4f}",
                            f"{cond_dist.min_val():.4f}",
                            f"{cond_dist.max_val():.4f}",
                        ])
                if table_rows:
                    var_label = f'上{1-alpha}分位数' if primary_lib else f'VaR({alpha})'
                    headers = ['GDR指标', '样本数', '全局均值', '条件均值', '均值差', '中位数', '标准差', var_label, 'VaR-均值差', 'VaR-中位数差', '最小值', '最大值']
                    from gacha_simulator.visualization.chart_spec import TableData
                    charts['risk_worst_case'] = ChartSpec(
                        chart_type="table",
                        data=TableData(headers=headers, rows=table_rows),
                        title=f'各GDR在 {primary_name} 条件分布下的统计量',
                    )
                if undefined_gdrs:
                    _rows = []
                    for _k, _b in undefined_gdrs.items():
                        _rows.append([_key_to_display.get(_k, _k),
                                      f"{_b.n_undefined} / {_b.n_total}",
                                      "；".join(dict.fromkeys(_b.reasons)) or _b.reason])
                    charts['risk_worst_case_undefined'] = ChartSpec(
                        chart_type="table",
                        data=TableData(headers=["GDR", "未定义样本", "原因"], rows=_rows),
                        title='未参与最差情形表的 GDR',
                    )

                # 主概览图: 直方图 + 尾部叠加
                _wc_use_du = False  # 样本已在 gdr_dists 阶段换算为抽数
                _wc_bins = compute_bins(primary_key, np.array(primary_dist.samples),
                                        target_specs=target_specs,
                                        cost_per_draw=self.cost_per_draw if is_resource_gdr(primary_key) else None,
                                        use_draw_units=_wc_use_du)
                wc_overlays = []
                wc_anns = [
                    ChartAnnotation(type="vline", value=var_val, color="orange", dash="dash",
                                    text=f'{tail_label_short}={var_val:.4f}'),
                ]
                if tail_dist.n > 0:
                    uc_tail = AnalysisPanel._unique_count(tail_dist.samples)
                    if uc_tail <= 1 and AnalysisPanel._unique_count(primary_dist.samples) > 1:
                        wc_anns.append(ChartAnnotation(
                            type="vline", value=float(tail_dist.samples[0]), color="red", dash="solid",
                            text=f'{tail_label}, n={tail_dist.n} (值={float(tail_dist.samples[0]):.2f})',
                        ))
                    else:
                        wc_overlays.append(HistogramOverlay(
                            samples=np.array(tail_dist.samples),
                            color='red', opacity=0.6, label=f'{tail_label}, n={tail_dist.n}',
                        ))
                charts['risk_worst_case_chart'] = ChartSpec(
                    chart_type="histogram",
                    data=HistogramData(
                        samples=np.array(primary_dist.samples),
                        mean_line=False,
                        overlays=wc_overlays,
                        density=_wc_bins.density,
                    ),
                    title=f'最差情形分析: {primary_name} (α={alpha})',
                    xlabel=primary_name,
                    ylabel='频次' if not _wc_bins.density else '密度',
                    annotations=wc_anns,
                    layout_hints=_wc_bins.to_layout_hints(),
                )

                # 各指标条件分布图
                for name, dist in gdr_dists.items():
                    if name == primary_key or dist.n < 2:
                        continue
                    display = _key_to_display.get(name, name)
                    if display not in self.worst_case_cond_selections:
                        continue
                    joint = JointSamples([(primary_dist.samples[i], dist.samples[i]) for i in range(primary_dist.n) if i < dist.n])
                    cond = joint.conditional_second(lambda f: f >= var_val) if primary_lib else joint.conditional_second(lambda f: f <= var_val)
                    if cond.n < 2:
                        continue
                    _wc2_use_du = False  # 样本已换算
                    _wc_bins2 = compute_bins(name, np.array(dist.samples),
                                             target_specs=target_specs,
                                             cost_per_draw=self.cost_per_draw if is_resource_gdr(name) else None,
                                             use_draw_units=_wc2_use_du)
                    _wc_xlabel = f'{display} (抽)' if (is_resource_gdr(name) and self.use_draw_units) else display
                    wc_cond_op = '≥' if primary_lib else '≤'
                    wc_cond_label = tail_label_short if primary_lib else f'VaR({alpha})'
                    ovs2 = [HistogramOverlay(
                        samples=np.array(cond.samples), color='red', opacity=0.6,
                        label=f'{display}(最差条件, n={cond.n})',
                    )]
                    charts[f'risk_worst_case_{name}'] = ChartSpec(
                        chart_type="histogram",
                        data=HistogramData(
                            samples=np.array(dist.samples),
                            mean_line=False,
                            overlays=ovs2,
                            density=_wc_bins2.density,
                        ),
                        title=f'最差情形: {display} | {primary_name}{wc_cond_op}{wc_cond_label}',
                        xlabel=_wc_xlabel,
                        ylabel='频次' if not _wc_bins2.density else '密度',
                        layout_hints=_wc_bins2.to_layout_hints(),
                    )
            step_done('最差情形分析')

        if 'risk_best_case' in self.selected:
            self._emit('生成最好情形分析...', int(completed / total_steps * 100))
            primary_name = self.best_primary_gdr
            primary_key = _display_to_key.get(primary_name, primary_name)
            primary_dist = gdr_dists.get(primary_key)
            primary_defn_best = resolve_gdr_definition(primary_key)
            primary_lib_best = primary_defn_best.lower_is_better if primary_defn_best else False
            if not primary_dist or primary_dist.n == 0:
                _b = undefined_gdrs.get(primary_key)
                charts['risk_best_case'] = ChartSpec(
                    chart_type="table",
                    data=TableData(
                        headers=["项目", "值"],
                        rows=[
                            ["状态", "不可用"],
                            ["指标", primary_name],
                            ["未定义样本", f"{_b.n_undefined} / {_b.n_total}" if _b else "未知"],
                            ["原因", ("；".join(dict.fromkeys(_b.reasons)) or _b.reason) if _b else "无数据"],
                            ["建议", "改用联合 GDR 选择两个或三个始终有定义的指标"],
                        ],
                    ),
                    title='最好情形分析',
                )
            if primary_dist and primary_dist.n > 0:
                from gacha_simulator.core.distribution import JointSamples
                if primary_lib_best:
                    upper_val = primary_dist.quantile(alpha)
                    is_in_top = [v <= upper_val for v in primary_dist.samples]
                    best_tail_label = f'≤VaR({alpha})'
                    best_tail_label_short = f'VaR({alpha})'
                else:
                    upper_val = primary_dist.quantile(1 - alpha)
                    is_in_top = [v >= upper_val for v in primary_dist.samples]
                    best_tail_label = f'≥上{1-alpha}分位数'
                    best_tail_label_short = f'上{1-alpha}分位数'
                top_samples = [primary_dist.samples[i] for i in range(primary_dist.n) if is_in_top[i]]
                top_dist = EmpiricalDistribution(top_samples) if top_samples else EmpiricalDistribution([])

                table_rows = []
                for name, dist in gdr_dists.items():
                    if dist.n < 2:
                        continue
                    joint = JointSamples([(primary_dist.samples[i], dist.samples[i]) for i in range(primary_dist.n) if i < dist.n])
                    bc_cond_filter = (lambda f: f <= upper_val) if primary_lib_best else (lambda f: f >= upper_val)
                    cond_dist = joint.conditional_second(bc_cond_filter)
                    if cond_dist.n > 0:
                        g_mean = dist.mean()
                        display = _key_to_display.get(name, name)
                        if is_resource_gdr(name) and self.use_draw_units:
                            display = f'{display} (抽)'
                        g_var = dist.var(alpha)
                        table_rows.append([
                            display,
                            f"{cond_dist.n}",
                            f"{g_mean:.4f}",
                            f"{cond_dist.mean():.4f}",
                            f"{cond_dist.mean() - g_mean:.4f}",
                            f"{cond_dist.median():.4f}",
                            f"{cond_dist.std():.4f}",
                            f"{cond_dist.var(alpha):.4f}",
                            f"{g_var - g_mean:.4f}",
                            f"{g_var - dist.median():.4f}",
                            f"{cond_dist.min_val():.4f}",
                            f"{cond_dist.max_val():.4f}",
                        ])
                if table_rows:
                    bc_var_label = f'VaR({alpha})' if primary_lib_best else f'上{1-alpha}分位数'
                    headers = ['GDR指标', '样本数', '全局均值', '条件均值', '均值差', '中位数', '标准差', bc_var_label, 'VaR-均值差', 'VaR-中位数差', '最小值', '最大值']
                    from gacha_simulator.visualization.chart_spec import TableData
                    best_primary_name = self.best_primary_gdr
                    charts['risk_best_case'] = ChartSpec(
                        chart_type="table",
                        data=TableData(headers=headers, rows=table_rows),
                        title=f'各GDR在 {best_primary_name} 条件分布下的统计量',
                    )
                if undefined_gdrs:
                    _rows = []
                    for _k, _b in undefined_gdrs.items():
                        _rows.append([_key_to_display.get(_k, _k),
                                      f"{_b.n_undefined} / {_b.n_total}",
                                      "；".join(dict.fromkeys(_b.reasons)) or _b.reason])
                    charts['risk_best_case_undefined'] = ChartSpec(
                        chart_type="table",
                        data=TableData(headers=["GDR", "未定义样本", "原因"], rows=_rows),
                        title='未参与最好情形表的 GDR',
                    )

                # 主概览图: 直方图 + 顶部叠加
                _bc_use_du = False  # 样本已在 gdr_dists 阶段换算为抽数
                _bc_bins = compute_bins(primary_key, np.array(primary_dist.samples),
                                        target_specs=target_specs,
                                        cost_per_draw=self.cost_per_draw if is_resource_gdr(primary_key) else None,
                                        use_draw_units=_bc_use_du)
                bc_overlays = []
                bc_anns = [
                    ChartAnnotation(type="vline", value=upper_val, color="green", dash="dash",
                                    text=f'{best_tail_label_short}={upper_val:.4f}'),
                ]
                if top_dist.n > 0:
                    uc_top = AnalysisPanel._unique_count(top_dist.samples)
                    if uc_top <= 1 and AnalysisPanel._unique_count(primary_dist.samples) > 1:
                        bc_anns.append(ChartAnnotation(
                            type="vline", value=float(top_dist.samples[0]), color="green", dash="solid",
                            text=f'{best_tail_label}, n={top_dist.n} (值={float(top_dist.samples[0]):.2f})',
                        ))
                    else:
                        bc_overlays.append(HistogramOverlay(
                            samples=np.array(top_dist.samples),
                            color='green', opacity=0.6, label=f'{best_tail_label}, n={top_dist.n}',
                        ))
                charts['risk_best_case_chart'] = ChartSpec(
                    chart_type="histogram",
                    data=HistogramData(
                        samples=np.array(primary_dist.samples),
                        mean_line=False,
                        overlays=bc_overlays,
                        density=_bc_bins.density,
                    ),
                    title=f'最好情形分析: {primary_name} (α={alpha})',
                    xlabel=primary_name,
                    ylabel='频次' if not _bc_bins.density else '密度',
                    annotations=bc_anns,
                    layout_hints=_bc_bins.to_layout_hints(),
                )

                # 各指标条件分布图
                for name, dist in gdr_dists.items():
                    if name == primary_key or dist.n < 2:
                        continue
                    display = _key_to_display.get(name, name)
                    if display not in self.best_case_cond_selections:
                        continue
                    joint = JointSamples([(primary_dist.samples[i], dist.samples[i]) for i in range(primary_dist.n) if i < dist.n])
                    bc_cond_filter2 = (lambda f: f <= upper_val) if primary_lib_best else (lambda f: f >= upper_val)
                    cond = joint.conditional_second(bc_cond_filter2)
                    if cond.n < 2:
                        continue
                    _bc2_use_du = False  # 样本已换算
                    _bc_bins2 = compute_bins(name, np.array(dist.samples),
                                             target_specs=target_specs,
                                             cost_per_draw=self.cost_per_draw if is_resource_gdr(name) else None,
                                             use_draw_units=_bc2_use_du)
                    _bc_xlabel = f'{display} (抽)' if (is_resource_gdr(name) and self.use_draw_units) else display
                    bc_cond_op = '≤' if primary_lib_best else '≥'
                    bc_cond_label2 = best_tail_label_short if primary_lib_best else f'上{1-alpha}分位数'
                    ovs2 = [HistogramOverlay(
                        samples=np.array(cond.samples), color='green', opacity=0.6,
                        label=f'{display}(最好条件, n={cond.n})',
                    )]
                    charts[f'risk_best_case_{name}'] = ChartSpec(
                        chart_type="histogram",
                        data=HistogramData(
                            samples=np.array(dist.samples),
                            mean_line=False,
                            overlays=ovs2,
                            density=_bc_bins2.density,
                        ),
                        title=f'最好情形: {display} | {primary_name}{bc_cond_op}{bc_cond_label2}',
                        xlabel=_bc_xlabel,
                        ylabel='频次' if not _bc_bins2.density else '密度',
                        layout_hints=_bc_bins2.to_layout_hints(),
                    )
            step_done('最好情形分析')

        if 'conditional_dist' in self.selected:
            self._emit('生成条件分布...', int(completed / total_steps * 100))
            cond_name = self.cond_gdr
            target_name = self.target_gdr
            _gdr_key_by_name_cond = _display_to_key
            cond_key = _gdr_key_by_name_cond.get(cond_name)
            target_key = _gdr_key_by_name_cond.get(target_name)
            if cond_key and target_key:
                cond_checker = make_gdr_calculator(
                    self._store, target_specs, cond_key, ssr_ids=ssr_ids,
                    weapon_character_map=weapon_character_map,
                )
                target_checker = make_gdr_calculator(
                    self._store, target_specs, target_key, ssr_ids=ssr_ids,
                    weapon_character_map=weapon_character_map,
                )
                cond_batch = cond_checker.compute_batch_result(aggregate_data)
                target_batch = target_checker.compute_batch_result(aggregate_data)
                if not cond_batch.defined or not target_batch.defined:
                    charts['conditional_dist'] = ChartSpec(
                        chart_type="table",
                        data=TableData(
                            headers=["项目", "值"],
                            rows=[
                                ["状态", "不可用"],
                                ["条件指标未定义", (
                                    f"{cond_batch.n_undefined} / {cond_batch.n_total}"
                                    if not cond_batch.defined else "0"
                                )],
                                ["目标指标未定义", (
                                    f"{target_batch.n_undefined} / {target_batch.n_total}"
                                    if not target_batch.defined else "0"
                                )],
                                ["建议", "改用联合 GDR 选择两个或三个始终有定义的指标"],
                            ],
                        ),
                        title='条件分布',
                    )
                    cond_values = []
                    target_values = []
                else:
                    cond_values = list(cond_batch.values)
                    target_values = list(target_batch.values)
                _target_unit_suffix = ''
                if is_resource_gdr(target_key) and self.use_draw_units and self.cost_per_draw > 0:
                    target_values = [v / self.cost_per_draw for v in target_values]
                    _target_unit_suffix = ' (抽)'
                joint = JointSamples(list(zip(cond_values, target_values)))
                cond_dist = joint.first_distribution()
                if cond_dist.n > 0:
                    success_threshold = self.cond_threshold
                    success_target = joint.conditional_second(lambda f, t=success_threshold: f >= t)
                    fail_target = joint.conditional_second(lambda f, t=success_threshold: f < t)
                    all_target = joint.second_distribution()

                    table_rows = []
                    for label, cd in [('全部', all_target), (f'{cond_name}≥{success_threshold:.4f}', success_target), (f'{cond_name}<{success_threshold:.4f}', fail_target)]:
                        if cd.n > 0:
                            table_rows.append([
                                label,
                                f"{cd.n}",
                                f"{cd.mean():.4f}",
                                f"{cd.median():.4f}",
                                f"{cd.std():.4f}",
                                f"{cd.var(alpha):.4f}",
                                f"{cd.quantile(0.25):.4f}",
                                f"{cd.quantile(0.75):.4f}",
                            ])
                    if table_rows:
                        headers = ['条件', '样本数', '均值', '中位数', '标准差', f'VaR({alpha})', 'Q25', 'Q75']
                        from gacha_simulator.visualization.chart_spec import TableData
                        cond_gdr_name = self.cond_gdr
                        target_gdr_name = self.target_gdr
                        charts['conditional_dist'] = ChartSpec(
                            chart_type="table",
                            data=TableData(headers=headers, rows=table_rows),
                            title=f'{cond_gdr_name} 条件下 {target_gdr_name} 的分布统计量',
                        )

                    _cond_use_du = False  # target_values 已换算
                    _cond_bins = compute_bins(target_key, np.array(all_target.samples),
                                              target_specs=target_specs,
                                              cost_per_draw=self.cost_per_draw if is_resource_gdr(target_key) else None,
                                              use_draw_units=_cond_use_du)
                    _cond_unit_suffix = ' (抽)' if (is_resource_gdr(target_key) and self.use_draw_units) else ''
                    overlays_cond = []
                    cond_anns = []
                    if success_target.n > 0:
                        overlays_cond.append(HistogramOverlay(
                            samples=np.array(success_target.samples), color='green', opacity=0.5,
                            label=f'条件≥{success_threshold:.4f}(n={success_target.n})',
                        ))
                    if fail_target.n > 0:
                        overlays_cond.append(HistogramOverlay(
                            samples=np.array(fail_target.samples), color='red', opacity=0.5,
                            label=f'条件<{success_threshold:.4f}(n={fail_target.n})',
                        ))
                    if parse_gdr_key(target_key)[0] == 'resource_remaining':
                        _rid = parse_gdr_key(target_key)[1]
                        _ref = self.no_draw_resources.get(_rid, self.no_draw_resource)
                        if _ref is not None and self.use_draw_units and self.cost_per_draw > 0:
                            _ref = _ref / self.cost_per_draw
                        if _ref is not None:
                            cond_anns.append(ChartAnnotation(
                                type="vline", value=_ref, color="green", dash="dash",
                                text=f'不抽卡基线: {_ref:.1f}',
                            ))
                    charts['conditional_dist_chart'] = ChartSpec(
                        chart_type="histogram",
                        data=HistogramData(
                            samples=np.array(all_target.samples),
                            mean_line=False,
                            overlays=overlays_cond,
                            density=_cond_bins.density,
                        ),
                        title=f'条件分布: {target_name}{_target_unit_suffix} | {cond_name} (阈值={success_threshold:.4f})',
                        xlabel=f'{target_name}{_cond_unit_suffix}',
                        ylabel='频数' if not _cond_bins.density else '密度',
                        annotations=cond_anns,
                        layout_hints=_cond_bins.to_layout_hints(),
                    )
            step_done('条件分布')

        if 'time_series' in self.selected:
            self._emit('生成时间序列...', int(completed / total_steps * 100))
            if self.draw_sequences:
                target_ids = set(ctx.target_specs.keys())
                target_count = sum(ctx.target_specs.values())
                n_sample = min(20, len(self.draw_sequences))
                indices = np.random.choice(len(self.draw_sequences), n_sample, replace=False) if len(self.draw_sequences) > n_sample else range(len(self.draw_sequences))
                ts_traces = []
                for idx in indices:
                    seq = self.draw_sequences[idx]
                    card_ids = seq.get('draw_card_ids', [])
                    gdr_series = []
                    obtained = 0
                    for cid in card_ids:
                        if cid in target_ids:
                            obtained += 1
                        gdr_series.append(obtained / target_count if target_count > 0 else 0)
                    ts_traces.append(ScatterTrace(
                        x=np.arange(len(gdr_series)), y=np.array(gdr_series),
                        mode="lines", name=f"样本{idx}",
                        marker_size=1, line_color=None,
                    ))
                charts['time_series'] = ChartSpec(
                    chart_type="scatter",
                    data=ScatterData(traces=ts_traces),
                    title='GDR演化（样本路径）',
                    xlabel='抽卡序号',
                    ylabel='目标达成率',
                )
            step_done('时间序列')

        if 'time_heatmap' in self.selected:
            self._emit('生成时间热力图...', int(completed / total_steps * 100))
            if self.heatmap_data or self.draw_sequences:
                target_ids = set(ctx.target_specs.keys())
                target_count = sum(ctx.target_specs.values()) or 1

                n_sims = len(aggregate_data)
                max_draw_steps = 40

                if isinstance(self.heatmap_data, dict) and 'data' in self.heatmap_data:
                    heatmap_raw = self.heatmap_data['data']
                    heatmap_bins = self.heatmap_data.get('bins', {})
                else:
                    heatmap_raw = self.heatmap_data
                    heatmap_bins = {}

                gdr_configs = [
                    ('目标达成率', 'achievement', 0, 1.05, 25),
                    ('资源剩余', 'resource', None, None, 25),
                    ('SSR出数', 'ssr_count', None, None, 25),
                ]

                has_content = False

                for row_idx, (gdr_name, gdr_key, vmin_default, vmax_default, n_gdr_bins) in enumerate(gdr_configs):
                    time_gdr_data = {}
                    is_prebinned = gdr_key in heatmap_bins

                    if gdr_key in ('achievement', 'resource') and heatmap_raw:
                        for step_idx, step_data in heatmap_raw.items():
                            if gdr_key in step_data:
                                time_gdr_data[step_idx] = step_data[gdr_key]
                    elif gdr_key == 'ssr_count' and self.draw_sequences:
                        for seq in self.draw_sequences:
                            card_ids = seq.get('draw_card_ids', [])
                            ssr_so_far = 0
                            for i, cid in enumerate(card_ids):
                                if cid in ssr_ids:
                                    ssr_so_far += 1
                                if i not in time_gdr_data:
                                    time_gdr_data[i] = []
                                time_gdr_data[i].append(ssr_so_far)

                    if not time_gdr_data:
                        continue

                    if gdr_key == 'resource' and self.use_draw_units and self.cost_per_draw > 0:
                        time_gdr_data = {k: [v / self.cost_per_draw for v in vals] for k, vals in time_gdr_data.items()}
                        gdr_name = '资源剩余 (抽)'

                    has_content = True
                    sorted_draws = sorted(time_gdr_data.keys())
                    if len(sorted_draws) > max_draw_steps:
                        step = len(sorted_draws) / max_draw_steps
                        sample_indices = sorted(set(int(i * step) for i in range(max_draw_steps)))
                        sample_indices.append(len(sorted_draws) - 1)
                        sampled_draws = [sorted_draws[i] for i in sample_indices]
                    else:
                        sampled_draws = sorted_draws

                    if is_prebinned:
                        gdr_bin_edges = heatmap_bins[gdr_key]
                        n_bins = len(gdr_bin_edges) - 1
                        density_matrix = np.zeros((n_bins, len(sampled_draws)))
                        for ci, d in enumerate(sampled_draws):
                            counts = np.array(time_gdr_data[d], dtype=np.float64)
                            total = max(counts.sum(), 1)
                            density_matrix[:, ci] = counts / total
                        y_lo = gdr_bin_edges[0]
                        y_hi = gdr_bin_edges[-1]
                    else:
                        y_all = []
                        for d in sampled_draws:
                            y_all.extend(time_gdr_data[d])
                        y_valid = [v for v in y_all if np.isfinite(v)]
                        if len(y_valid) == 0:
                            continue

                        y_lo = float(np.min(y_valid)) if vmin_default is None else vmin_default
                        y_hi = float(np.max(y_valid)) if vmax_default is None else vmax_default
                        if abs(y_hi - y_lo) < 1e-9:
                            y_hi = y_lo + 1.0

                        gdr_bin_edges = np.linspace(y_lo, y_hi, n_gdr_bins + 1)
                        density_matrix = np.zeros((n_gdr_bins, len(sampled_draws)))
                        for ci, d in enumerate(sampled_draws):
                            col_vals = np.array(time_gdr_data[d])
                            col_valid = col_vals[np.isfinite(col_vals)]
                            if len(col_valid) == 0:
                                continue
                            counts, _ = np.histogram(col_valid, bins=gdr_bin_edges)
                            density_matrix[:, ci] = counts / max(len(col_valid), 1)

                    n_yticks = min(7, len(gdr_bin_edges) - 1)
                    y_tick_vals = np.linspace(y_lo, y_hi, n_yticks)
                    if gdr_key == 'achievement':
                        y_tick_labels = [f'{v:.0%}' for v in y_tick_vals]
                    elif gdr_key == 'ssr_count':
                        y_tick_labels = [f'{v:.0f}' for v in y_tick_vals]
                    elif gdr_key == 'resource':
                        y_tick_labels = [f'{v:.0f}' for v in y_tick_vals]
                    else:
                        y_tick_labels = [f'{v:.2f}' for v in y_tick_vals]

                    col_labels = [f'{sampled_draws[i]}' for i in range(0, len(sampled_draws))]
                    charts[f'time_heatmap_{gdr_key}'] = ChartSpec(
                        chart_type="heatmap",
                        data=HeatmapData(
                            matrix=density_matrix,
                            row_labels=y_tick_labels,
                            col_labels=col_labels,
                            colorscale="YlOrRd",
                        ),
                        title=f'{gdr_name} 分布随抽卡次数演化 ({n_sims} 次模拟)',
                        xlabel='抽卡次数',
                        ylabel=gdr_name,
                    )

                if has_content:
                    pass  # 各 heatmap 已添加到 charts
            step_done('时间热力图')

        if 'waterfall_3d' in self.selected and self.draw_sequences:
            self._emit('生成3D瀑布图...', int(completed / total_steps * 100))
            target_ids = set(ctx.target_specs.keys())
            target_count = sum(ctx.target_specs.values())
            time_gdr_data = {}
            for seq in self.draw_sequences:
                card_ids = seq.get('draw_card_ids', [])
                obtained = 0
                draw_idx = 0
                for cid in card_ids:
                    if cid in target_ids:
                        obtained += 1
                    if draw_idx not in time_gdr_data:
                        time_gdr_data[draw_idx] = []
                    time_gdr_data[draw_idx].append(obtained)
                    draw_idx += 1
            if time_gdr_data:
                sorted_times = sorted(time_gdr_data.keys())
                t_sample = min(40, len(sorted_times))
                t_indices = np.linspace(0, len(sorted_times) - 1, t_sample, dtype=int)
                t_indices = sorted(set(t_indices))
                gdr_range = range(0, target_count + 1)
                wf_x = []
                wf_y = []
                wf_z = []
                for idx in t_indices:
                    t_val = sorted_times[idx]
                    data = time_gdr_data[t_val]
                    counts_per = {g: 0 for g in gdr_range}
                    for v in data:
                        if v in counts_per:
                            counts_per[v] += 1
                    total = len(data)
                    for g in gdr_range:
                        wf_x.append(float(t_val))
                        wf_y.append(float(g))
                        wf_z.append(counts_per[g] / total)
                charts['waterfall_3d'] = ChartSpec(
                    chart_type="waterfall_3d",
                    data=Waterfall3DData(
                        x=np.array(wf_x),
                        y=np.array(wf_y),
                        z=np.array(wf_z),
                    ),
                    title='3D瀑布图',
                    xlabel='时间步',
                    ylabel='目标卡数',
                    layout_hints={'zlabel': '概率'},
                )
            step_done('3D瀑布图')

        if 'waterfall_2d' in self.selected and self.draw_sequences:
            self._emit('生成2D瀑布图...', int(completed / total_steps * 100))
            target_ids = set(ctx.target_specs.keys())
            target_count = sum(ctx.target_specs.values())
            time_gdr_data = {}
            for seq in self.draw_sequences:
                card_ids = seq.get('draw_card_ids', [])
                obtained = 0
                draw_idx = 0
                for cid in card_ids:
                    if cid in target_ids:
                        obtained += 1
                    if draw_idx not in time_gdr_data:
                        time_gdr_data[draw_idx] = []
                    time_gdr_data[draw_idx].append(obtained)
                    draw_idx += 1
            if time_gdr_data:
                sorted_times = sorted(time_gdr_data.keys())
                t_sample = min(25, len(sorted_times))
                t_indices = np.linspace(0, len(sorted_times) - 1, t_sample, dtype=int)
                t_indices = sorted(set(t_indices))
                t_min = sorted_times[t_indices[0]]
                t_max = sorted_times[t_indices[-1]]
                gdr_range = range(0, target_count + 1)
                wf2d_traces = []
                for idx in t_indices:
                    t_val = sorted_times[idx]
                    data = time_gdr_data[t_val]
                    counts_per = {g: 0 for g in gdr_range}
                    for v in data:
                        if v in counts_per:
                            counts_per[v] += 1
                    total = len(data)
                    probs = [counts_per[g] / total for g in gdr_range]
                    # 使用 viridis 色阶计算颜色
                    frac = (t_val - t_min) / max(t_max - t_min, 1)
                    r = int((0.267 + frac * (0.993 - 0.267)) * 255)
                    g2 = int((0.004 + frac * (0.906 - 0.004)) * 255)
                    b = int((0.329 + frac * (0.144 - 0.329)) * 255)
                    color_hex = f'#{r:02x}{g2:02x}{b:02x}'
                    wf2d_traces.append(ScatterTrace(
                        x=np.array(list(gdr_range)), y=np.array(probs),
                        mode="lines", name=f't={int(t_val)}',
                        marker_size=1, line_color=color_hex,
                    ))
                charts['waterfall_2d'] = ChartSpec(
                    chart_type="scatter",
                    data=ScatterData(traces=wf2d_traces),
                    title='2D瀑布图',
                    xlabel='目标卡数量',
                    ylabel='概率',
                )
            step_done('2D瀑布图')

        if any(k in self.selected for k in ('per_pool_draws', 'per_pool_target_rate', 'per_pool_pity_rate')):
            self._emit('生成每池分析...', int(completed / total_steps * 100))
            from gacha_simulator.core.per_pool_analysis import PoolSnapshot
            target_ids_set = set(ctx.target_specs.keys())
            batch_snaps = {}
            for agg in aggregate_data:
                pool_draw_counts = agg.get('pool_draw_counts', {})
                pool_card_counts = agg.get('pool_card_counts', {})
                pool_pity_counts = agg.get('pool_pity_counts', {})
                pool_res_consumed = agg.get('pool_resources_consumed', {})
                all_pool_ids = set(pool_draw_counts.keys()) | set(pool_card_counts.keys()) | set(pool_pity_counts.keys())
                for pid in all_pool_ids:
                    snap = PoolSnapshot(
                        pool_id=pid,
                        draw_count=pool_draw_counts.get(pid, 0),
                        target_card_draws=sum(cnt for cid, cnt in pool_card_counts.get(pid, {}).items() if cid in target_ids_set),
                        pity_draws=pool_pity_counts.get(pid, 0),
                        resources_consumed=dict(pool_res_consumed.get(pid, {})),
                    )
                    if pid not in batch_snaps:
                        batch_snaps[pid] = []
                    batch_snaps[pid].append(snap)
            stats = per_pool_summary_stats(batch_snaps)
            if stats:
                pool_ids = sorted(stats.keys())
                short_ids = [_strip_pid(pid) for pid in pool_ids]

                if 'per_pool_draws' in self.selected:
                    vals = [stats[pid].get('mean_draws', 0) for pid in pool_ids]
                    charts['per_pool_draws'] = ChartSpec(
                        chart_type="bar",
                        data=BarData(labels=short_ids, values=np.array(vals), orientation="h"),
                        title='每池平均抽卡数',
                        xlabel='抽卡数',
                        ylabel='池子',
                        layout_hints={'color': '#2196F3'},
                    )

                if 'per_pool_target_rate' in self.selected:
                    vals = [stats[pid].get('target_count', 0) for pid in pool_ids]
                    charts['per_pool_target_rate'] = ChartSpec(
                        chart_type="bar",
                        data=BarData(labels=short_ids, values=np.array(vals), orientation="h"),
                        title='每池目标卡数',
                        xlabel='目标卡数',
                        ylabel='池子',
                        layout_hints={'color': '#4CAF50'},
                    )

                if 'per_pool_pity_rate' in self.selected:
                    vals = [stats[pid].get('pity_count', 0) for pid in pool_ids]
                    charts['per_pool_pity_rate'] = ChartSpec(
                        chart_type="bar",
                        data=BarData(labels=short_ids, values=np.array(vals), orientation="h"),
                        title='每池保底数',
                        xlabel='保底数',
                        ylabel='池子',
                        layout_hints={'color': '#FF9800'},
                    )

            step_done('每池分析')

        if 'cumulative_by_banner' in self.selected and self.cumulative_by_pool_selections and self.pool_end_times:
            self._emit('生成截止每 banner 的GDR分布...', int(completed / total_steps * 100))
            if not self.cumulative_snapshots:
                step_done('截止每 banner 的GDR分布')
            else:
                pool_ids = sorted(self.cumulative_snapshots.keys())
                short_ids = [_strip_pid(pid) for pid in pool_ids]
                _gdr_key_by_name = _display_to_key
                _reachability_index = ReachabilityIndex.from_store(self._store)
                for metric_name in self.cumulative_by_pool_selections:
                    metric_key = _gdr_key_by_name.get(metric_name)
                    if metric_key is None:
                        continue

                    pool_dists = []
                    undefined_pools = []
                    for pid in pool_ids:
                        raw = []
                        snap_reasons = []
                        for snap in self.cumulative_snapshots.get(pid, []):
                            try:
                                result = compute_gdr_result_from_cumulative(
                                    snap, target_specs, metric_key, ssr_ids=ssr_ids,
                                    weapon_character_map=weapon_character_map,
                                    desire_weights=self._store.desire_weights if self._store else None,
                                    miss_cost_weights=self._store.miss_cost_weights if self._store else None,
                                    card_value_weights=self._store.card_value_weights if self._store else None,
                                    store=self._store,
                                    reachability_index=_reachability_index,
                                )
                                if not result.defined:
                                    snap_reasons.append(result.reason)
                                    continue
                                raw.append(float(result.value))
                            except Exception as exc:
                                snap_reasons.append(str(exc))
                        if snap_reasons:
                            undefined_pools.append((pid, snap_reasons))
                            raw = []
                        pool_dists.append(raw)
                    if undefined_pools:
                        _rows = [
                            [_strip_pid(pid), '；'.join(dict.fromkeys(reasons))]
                            for pid, reasons in undefined_pools
                        ]
                        charts[f'cumulative_by_banner_undefined_{metric_name}'] = ChartSpec(
                            chart_type="table",
                            data=TableData(
                                headers=["池子", "未定义原因"],
                                rows=_rows,
                            ),
                            title=f'{metric_name} 未定义的池子',
                        )

                    # 防御全空快照（所有池 snaps 均为 []）
                    # 旧代码通过 if not cum_data: 安全退出；新代码 if not self.cumulative_snapshots
                    # 不捕获 {'poolA':[],'poolB':[]}，需在此处退守。
                    if not any(d for d in pool_dists):
                        continue

                    if is_resource_gdr(metric_key) and self.use_draw_units and self.cost_per_draw > 0:
                        pool_dists = [[v / self.cost_per_draw for v in d] for d in pool_dists]

                    per_pool_baselines = {}
                    if parse_gdr_key(metric_key)[0] == 'resource_remaining' and self.no_draw_pool_resources:
                        _, _rid = parse_gdr_key(metric_key)
                        for pid in pool_ids:
                            # P61（Ph7 / ISSUE-323）：no_draw 基线键为 banner 级
                            #（banner_end_resources，gacha_panel 读点修复后非空）；
                            # pool_ids 为累积快照键（banner id）。取段为防御性
                            #（当前数据为裸 banner id、无 '.'），与全限定消费端
                            # 口径兼容，不恒 miss
                            pid_banner = pid.split('.')[0] if '.' in pid else pid
                            pool_res = self.no_draw_pool_resources.get(pid_banner, {})
                            if _rid in pool_res:
                                baseline = float(pool_res[_rid])
                                if self.use_draw_units and self.cost_per_draw > 0:
                                    baseline = baseline / self.cost_per_draw
                                per_pool_baselines[pid] = baseline

                    # P51: 使用 pool_id 作为内部键（保证唯一），避免重名显示名静默覆盖
                    ridge_series = {}
                    ridge_labels = {}  # {pool_id: 显示名}
                    for pid, dist in zip(pool_ids, pool_dists):
                        if dist:
                            ridge_series[pid] = np.array(dist)
                            ridge_labels[pid] = _strip_pid(pid)
                    # 基线 key 保持完整 pool_id（与 ridge_series 键一致）
                    ridge_baselines = {}
                    for pid, baseline in per_pool_baselines.items():
                        if pid in ridge_series:
                            ridge_baselines[pid] = baseline

                    # 合并全部池子样本后统一判定分箱——山脊线图各组共享 bin_edges
                    _all_ridge_vals = np.concatenate(list(ridge_series.values()))
                    _use_du = False  # pool_dists 已换算
                    _ridge_bins = compute_bins(
                        metric_key, _all_ridge_vals,
                        target_specs=target_specs,
                        cost_per_draw=self.cost_per_draw if is_resource_gdr(metric_key) else None,
                        use_draw_units=_use_du,
                    )

                    _xlabel = metric_name
                    if is_resource_gdr(metric_key) and self.use_draw_units:
                        _xlabel = f'{metric_name} (抽)'
                    _cum_title = f'{metric_name} (截止每 banner)'  # P72 ISSUE-111：累积语义为 banner 段
                    if is_resource_gdr(metric_key) and self.use_draw_units:
                        _cum_title = f'{metric_name} (抽, 截止每 banner)'
                    if ridge_series:
                        _ridge_hints = {}
                        if _ridge_bins.bin_edges is not None:
                            _ridge_hints["bin_edges"] = _ridge_bins.bin_edges
                        elif _ridge_bins._extra.get("nbins"):
                            _ridge_hints["nbins"] = _ridge_bins._extra["nbins"]
                        charts[f'cumulative_by_banner_{metric_name}'] = ChartSpec(
                            chart_type="ridge",
                            data=RidgeData(series=ridge_series, baselines=ridge_baselines,
                                           labels=ridge_labels),
                            title=_cum_title,
                            xlabel=_xlabel,
                            ylabel='池子',
                            layout_hints=_ridge_hints,
                        )
                step_done('截止每 banner 的GDR分布')  # P72 ISSUE-124：文案随语义更正

        if 'draws_vs_gdr' in self.selected:
            self._emit('生成抽卡数-目标达成率散点图...', int(completed / total_steps * 100))
            dist = gdr_dists.get('target_achievement')
            if dist and dist.n > 0:
                draws_per = [agg.get('total_draws', 0) for agg in aggregate_data]
                draws_per = [agg.get('total_draws', 0) for agg in aggregate_data]
                charts['draws_vs_gdr'] = ChartSpec(
                    chart_type="scatter",
                    data=ScatterData(x=np.array(draws_per), y=np.array(dist.samples), mode="markers"),
                    title='抽卡数 vs 简单目标达成率',
                    xlabel='总抽卡数',
                    ylabel='简单目标达成率',
                )
            step_done('抽卡数-目标达成率散点图')

        if 'correlation' in self.selected:
            self._emit('生成相关性分析...', int(completed / total_steps * 100))
            names = [n for n in gdr_dists if gdr_dists[n].n > 1]
            if len(names) >= 2:
                data_matrix = np.array([gdr_dists[n].samples for n in names])
                # 过滤零方差 GDR（如二元指标全部为 0 或全部为 1，导致 corrcoef 除零）
                stds = np.std(data_matrix, axis=1)
                valid_mask = stds > 1e-12
                if valid_mask.sum() >= 2:
                    data_matrix = data_matrix[valid_mask]
                    names = [n for n, v in zip(names, valid_mask) if v]
                    corr = np.corrcoef(data_matrix)
                else:
                    corr = np.zeros((len(names), len(names)))
                short = [_key_to_display.get(n, n)[:8] for n in names]
                charts['correlation'] = ChartSpec(
                    chart_type="heatmap",
                    data=HeatmapData(
                        matrix=corr[::-1],            # 反向行顺序，使矩阵对称排列
                        row_labels=short[::-1],       # 反向行标签，配合 matrix 行反转
                        col_labels=short,
                        colorscale="RdBu_r",
                    ),
                    title='GDR指标相关性',
                )
            if undefined_gdrs:
                _rows = []
                for _k, _b in undefined_gdrs.items():
                    _rows.append([
                        _key_to_display.get(_k, _k),
                        f"{_b.n_undefined} / {_b.n_total}",
                        "；".join(dict.fromkeys(_b.reasons)) or _b.reason,
                    ])
                charts['correlation_undefined'] = ChartSpec(
                    chart_type="table",
                    data=TableData(
                        headers=["GDR", "未定义样本", "原因"],
                        rows=_rows,
                    ),
                    title='未参与相关矩阵的 GDR',
                )
            step_done('相关性分析')

        # P43: 成功率分析
        if 'success_rate' in self.selected and self.success_rate_gdr:
            self._emit('计算成功率...', int(completed / total_steps * 100))
            gdr_key = self.success_rate_gdr
            threshold = self.success_rate_threshold
            scope = self.success_rate_scope
            pool_idx = self.success_rate_pool_idx
            conf_level = self.success_rate_conf

            calc = make_gdr_calculator(
                self._store, target_specs, gdr_key,
                gdr_threshold=threshold, ssr_ids=ssr_ids,
                weapon_character_map=weapon_character_map,
            )
            ok = False

            if scope == 'single_pool' and is_resource_gdr(gdr_key):
                defn = resolve_gdr_definition(gdr_key)
                display_name = defn.display_name if defn else gdr_key
                from gacha_simulator.visualization.chart_spec import TableData
                charts['success_rate'] = ChartSpec(
                    chart_type="table",
                    data=TableData(
                        headers=["指标", "值"],
                        rows=[
                            ["状态", "范围不支持"],
                            ["说明", f"资源类 GDR（{display_name}）仅支持「总体」和「第k池累积」范围"],
                        ],
                    ),
                    title='成功率分析',
                )
            elif scope == "overall":
                success_batch = calc.check_batch_result(self.results)
                if not success_batch.defined:
                    charts['success_rate'] = ChartSpec(
                        chart_type="table",
                        data=TableData(
                            headers=["项目", "值"],
                            rows=[
                                ["状态", "不可用"],
                                ["未定义样本", f"{success_batch.n_undefined} / {success_batch.n_total}"],
                                ["原因", success_batch.reason],
                                ["建议", "改用联合 GDR 选择两个或三个始终有定义的指标"],
                            ],
                        ),
                        title='成功率分析',
                    )
                    ok = False
                    success_flags = []
                else:
                    success_flags = (
                        [True] * success_batch.n_success
                        + [False] * (success_batch.n_total - success_batch.n_success)
                    )
                    ok = True
            else:
                cumulative_snapshots = self.cumulative_snapshots
                if self.pool_end_times:
                    sorted_pools = sorted(self.pool_end_times.items(), key=lambda x: x[1])
                    pool_ids_ordered = [pid for pid, _ in sorted_pools]
                elif cumulative_snapshots:
                    pool_ids_ordered = sorted(cumulative_snapshots.keys())
                else:
                    pool_ids_ordered = []

                if cumulative_snapshots:
                    pool_ids_ordered = [pid for pid in pool_ids_ordered if pid in cumulative_snapshots]

                if not cumulative_snapshots or not pool_ids_ordered or pool_idx >= len(pool_ids_ordered):
                    from gacha_simulator.visualization.chart_spec import TableData
                    charts['success_rate'] = ChartSpec(
                        chart_type="table",
                        data=TableData(
                            headers=["指标", "值"],
                            rows=[
                                ["状态", "数据不足"],
                                ["说明", "逐池分析需要 cumulative_snapshots，当前批次未提供或池索引越界"],
                            ],
                        ),
                        title='成功率分析',
                    )
                else:
                    from gacha_simulator.core.per_pool_analysis import (
                        compute_transition_flags_from_gdr)
                    try:
                        all_flags = compute_transition_flags_from_gdr(
                            cumulative_snapshots, pool_ids_ordered,
                            target_specs, gdr_key=gdr_key, threshold=threshold,
                            scope=scope, aggregates=self.results,
                            ssr_ids=ssr_ids, store=self._store,
                            weapon_character_map=weapon_character_map,
                            desire_weights=self._store.desire_weights if self._store else None,
                            miss_cost_weights=self._store.miss_cost_weights if self._store else None,
                            card_value_weights=self._store.card_value_weights if self._store else None,
                            bonus_events=[r.get('bonus_events', []) for r in self.results],   # P58（ISSUE-312）：per-sim 赠卡透传，draw-only 口径
                        )
                        success_flags = [flags[pool_idx] for flags in all_flags]
                        ok = True
                    except Exception as exc:
                        charts['success_rate'] = ChartSpec(
                            chart_type="table",
                            data=TableData(
                                headers=["项目", "值"],
                                rows=[
                                    ["状态", "不可用"],
                                    ["原因", str(exc)],
                                    ["建议", "改用联合 GDR 选择两个或三个始终有定义的指标"],
                                ],
                            ),
                            title='成功率分析',
                        )
                        ok = False

            if ok and not success_flags:
                charts['success_rate'] = ChartSpec(
                    chart_type="table",
                    data=TableData(
                        headers=["项目", "值"],
                        rows=[["状态", "不可用"], ["原因", "没有可用于成功率分母的样本"]],
                    ),
                    title='成功率分析',
                )
                ok = False
            if ok:
                success = sum(success_flags)
                total = len(success_flags)
                rate = success / total

                from gacha_simulator.core.process_analysis import wilson_ci
                ci_lower, ci_upper = wilson_ci(success, total, conf_level)

                defn = resolve_gdr_definition(gdr_key)
                display_name = defn.display_name if defn else gdr_key
                lower_is_better = defn.lower_is_better if defn else False
                direction = "≤ 阈值" if lower_is_better else "≥ 阈值"
                ci_pct = conf_level * 100

                subtitle = f"成功判定：GDR {display_name} {direction} {threshold} 算成功"
                if total > 0 and total < 1.0 / (1.0 - conf_level):
                    subtitle += f"  Warning: 样本量({total})不足以支持{ci_pct:.1f}%置信水平，区间可能过宽"

                from gacha_simulator.visualization.chart_spec import TableData
                charts['success_rate'] = ChartSpec(
                    chart_type="table",
                    data=TableData(
                        headers=["成功数 / 总数", "成功率",
                                 f"{ci_pct:.1f}% Wilson CI"],
                        rows=[[
                            f"{success} / {total}",
                            f"{rate * 100:.2f}%",
                            f"[{ci_lower * 100:.2f}%, {ci_upper * 100:.2f}%]",
                        ]],
                    ),
                    title='成功率分析',
                    layout_hints={'footnote': subtitle},
                )
            step_done('成功率分析')

        if 'transition_analysis' in self.selected:
            trans = []
            if not self.pool_end_times:
                self._emit('警告: 转变分析需要池结束时间数据，但当前为空，已跳过',
                           int(completed / total_steps * 100))
            else:
                self._emit('生成转变分析...', int(completed / total_steps * 100))
                from gacha_simulator.core.per_pool_analysis import (
                    compute_transition_matrices_from_flags,
                    compute_transition_flags_from_gdr,
                )

                sorted_pools = sorted(self.pool_end_times.items(), key=lambda x: x[1])
                pool_ids_ordered = [pid for pid, _ in sorted_pools]

                # 优先使用 streaming 提取器预计算的 transition_flags（已修正计数逻辑）
                if self.transition_flags:
                    success_flags_per_sim = self.transition_flags
                elif self.cumulative_snapshots or self.draw_sequences:
                    criteria_map = {
                        'all_targets':      ('all_targets',       'cumulative',  1.0),
                        'any_ssr':          ('ssr_collection',    'cumulative',  0.01),
                        'per_pool_target':  ('target_card_draws', 'single_pool', 1.0),
                    }
                    gdr_key, scope, threshold = criteria_map.get(
                        self.success_criteria, ('all_targets', 'cumulative', 1.0)
                    )
                    try:
                        success_flags_per_sim = compute_transition_flags_from_gdr(
                            self.cumulative_snapshots, pool_ids_ordered,
                            target_specs, gdr_key=gdr_key, threshold=threshold,
                            scope=scope, aggregates=self.results,
                            ssr_ids=ssr_ids, store=self._store,
                            weapon_character_map=weapon_character_map,
                            desire_weights=self._store.desire_weights if self._store else None,
                            miss_cost_weights=self._store.miss_cost_weights if self._store else None,
                            card_value_weights=self._store.card_value_weights if self._store else None,
                            bonus_events=[r.get('bonus_events', []) for r in self.results],   # P58（ISSUE-312）：per-sim 赠卡透传，draw-only 口径
                        )
                    except Exception as exc:
                        charts['transition_analysis'] = ChartSpec(
                            chart_type="table",
                            data=TableData(
                                headers=["项目", "值"],
                                rows=[
                                    ["状态", "不可用"],
                                    ["原因", str(exc)],
                                    ["建议", "改用联合 GDR 选择两个或三个始终有定义的指标"],
                                ],
                            ),
                            title='转变分析',
                        )
                        success_flags_per_sim = []
                else:
                    self._emit('警告: 转变分析缺少数据——transition_flags 和 cumulative_snapshots 均为空',
                               int(completed / total_steps * 100))
                    success_flags_per_sim = []

                trans = compute_transition_matrices_from_flags(
                    success_flags_per_sim, pool_ids_ordered,
                )
                if not trans:
                    self._emit('警告: 转变分析无足够数据生成转移矩阵（池数={}，模拟数={}）'.format(
                        len(pool_ids_ordered), len(success_flags_per_sim)),
                        int(completed / total_steps * 100))
            if trans:
                n_trans = len(trans)
                # 使用池名替代池 ID
                def _pool_label(pid):
                    return self.pool_names.get(pid, pid)
                [f'{_pool_label(t.from_pool_id)}→{_pool_label(t.to_pool_id)}' for t in trans]

                # 成功率变化折线图
                ts_rates_traces = [
                    ScatterTrace(
                        x=np.arange(n_trans),
                        y=np.array([t.success_rate_before for t in trans]),
                        mode="lines+markers", name='转移前成功率',
                        marker_size=8, line_color='#2196F3',
                    ),
                    ScatterTrace(
                        x=np.arange(n_trans),
                        y=np.array([t.success_rate_after for t in trans]),
                        mode="lines+markers", name='转移后成功率',
                        marker_size=8, line_color='#4CAF50',
                        marker_symbol="square",
                    ),
                ]
                charts['transition_analysis_rates'] = ChartSpec(
                    chart_type="scatter",
                    data=ScatterData(traces=ts_rates_traces),
                    title='相邻池子间成功率变化',
                    xlabel='转移',
                    ylabel='成功率',
                )

                # 所有转移矩阵合并为一张子图网格
                matrices = []
                grid_titles = []
                for t in trans:
                    mat = np.array([
                        [t.success_to_success, t.success_to_fail],
                        [t.fail_to_success, t.fail_to_fail],
                    ])
                    matrices.append(mat)
                    grid_titles.append(f'{_pool_label(t.from_pool_id)}→{_pool_label(t.to_pool_id)}')
                from gacha_simulator.visualization.chart_spec import SubplotGridData
                charts['transition_analysis_matrices'] = ChartSpec(
                    chart_type="subplot_grid",
                    data=SubplotGridData(
                        matrices=matrices,
                        titles=grid_titles,
                        row_labels=['成功', '失败'],
                        col_labels=['成功', '失败'],
                        colorscale="Blues",
                        cols=4,
                    ),
                    title='转移概率矩阵',
                )
            step_done('转变分析')

        self._emit('完成', 100)
        self.finished.emit(charts)


class AnalysisPanel(QWidget):
    def __init__(self):
        super().__init__()
        self.results = None
        self._gdr_context = None
        self._pool_end_times = {}
        self._draw_sequences = []
        self._heatmap_data = {}
        self._cumulative_snapshots = {}
        self._transition_flags = []
        self._computed_conditions = {}
        self._chart_specs_cache: dict[str, object] = {}
        self._chart_webview_initialized = False
        self._summary_data = {}
        self._store = None
        self._cost_per_draw_by_resource = {}
        self.cost_per_draw = 160
        self.output_dir = Path(get_user_data_dir('output', 'analysis'))
        self._worker = None
        # P22: 动态 GDR 条目——_setup_ui 初始化时 _store 为空，set_store 后刷新
        self._gdr_entries = []
        self._gdr_names = []
        self._gdr_dist_widget = None
        self._wc_cond_widget = None
        self._bc_cond_widget = None
        self._cum_widget = None
        self._setup_ui()

    def _build_gdr_names(self):
        """(重新)构建 GDR 条目列表与显示名列表，依赖 self._store。"""
        from gacha_simulator.core.gdr import get_expanded_gdr_entries
        self._gdr_entries = get_expanded_gdr_entries(
            self._store.resource_defs if self._store else None
        )
        self._gdr_names = [
            ('(-)' + display) if lower_is_better else display
            for _key, display, lower_is_better, _thr in self._gdr_entries
        ]
        # P43: display_name -> gdr_key O(1) 反查映射
        self._gdr_key_by_name = {
            ('(-)' + d) if lib else d: k
            for k, d, lib, _thr in self._gdr_entries
        }

    @staticmethod
    def _clear_container_layout(container_widget):
        """安全清空容器 widget 内所有子控件（QHBoxLayout 行）。"""
        if container_widget is None:
            return
        layout = container_widget.layout()
        if layout is None:
            return
        while layout.count():
            item = layout.takeAt(0)
            row_layout = item.layout()
            if row_layout:
                while row_layout.count():
                    w = row_layout.takeAt(0)
                    if w.widget():
                        w.widget().deleteLater()

    @staticmethod
    def _resolve_joint_combo_index(combo, key):
        """按完整键或 base key 查找下拉项；资源类优先 draw_resource。"""
        if key is None:
            return -1
        idx = combo.findData(key)
        if idx >= 0:
            return idx
        base = key.split(':', 1)[0] if ':' in key else key
        fallback = -1
        for i in range(combo.count()):
            data = combo.itemData(i)
            if not data:
                continue
            data_base = data.split(':', 1)[0] if ':' in data else data
            if data_base != base:
                continue
            if data.endswith(':draw_resource'):
                return i
            if fallback < 0:
                fallback = i
        return fallback

    @staticmethod
    def _pick_alternative_joint_index(combo, forbidden_data):
        """选一个与已选键不同的项；资源类优先 draw_resource。"""
        forbidden_base = (
            forbidden_data.split(':', 1)[0] if ':' in forbidden_data else forbidden_data
        )
        fallback = -1
        for i in range(combo.count()):
            data = combo.itemData(i)
            if not data:
                continue
            data_base = data.split(':', 1)[0] if ':' in data else data
            if data_base == forbidden_base:
                continue
            if data.endswith(':draw_resource'):
                return i
            if fallback < 0:
                fallback = i
        return fallback

    def _repopulate_gdr_combos(self):
        """重填所有 GDR 相关下拉框（primary/best/cond/target），保留用户之前的选择。"""
        combos = [
            (self.primary_gdr_combo, '简单目标达成率'),
            (self.best_primary_gdr_combo, '简单目标达成率'),
            (self.cond_gdr_combo, '抽出全部目标卡'),
            (self.target_gdr_combo, None),
        ]
        for combo, default_display in combos:
            old_text = combo.currentText()
            combo.blockSignals(True)
            combo.clear()
            combo.addItems(self._gdr_names)
            if old_text and old_text in self._gdr_names:
                combo.setCurrentText(old_text)
            elif default_display and default_display in self._gdr_names:
                combo.setCurrentText(default_display)
            else:
                combo.setCurrentIndex(0)
            combo.blockSignals(False)
        # target_gdr_combo 特殊处理：匹配 resource_remaining base_key
        _i_rr = 0
        for _idx, (_k, _d, _lib, _thr) in enumerate(self._gdr_entries):
            if _k.split(':')[0] if ':' in _k else _k == 'resource_remaining':
                _i_rr = _idx
                break
        self.target_gdr_combo.blockSignals(True)
        self.target_gdr_combo.setCurrentIndex(_i_rr)
        self.target_gdr_combo.blockSignals(False)

        # P43: success_rate_gdr_combo 专用重填（保留 itemData）
        if hasattr(self, 'success_rate_gdr_combo'):
            combo = self.success_rate_gdr_combo
            old_key = combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            for key, display, lower_is_better, thr in self._gdr_entries:
                display_text = ('(-)' + display) if lower_is_better else display
                combo.addItem(display_text, key)
            if old_key is not None:
                idx = combo.findData(old_key)
                if idx >= 0:
                    combo.setCurrentIndex(idx)
            combo.blockSignals(False)

        # 联合 GDR 的三个下拉：X/Y 必填，Z 可空
        if hasattr(self, 'joint_gdr_x_combo'):
            for combo, default_key, allow_empty in (
                (self.joint_gdr_x_combo, 'target_achievement', False),
                (self.joint_gdr_y_combo, 'resource_consumed', False),
                (self.joint_gdr_z_combo, '', True),
            ):
                old_key = combo.currentData()
                combo.blockSignals(True)
                combo.clear()
                for key, display, lower_is_better, thr in self._gdr_entries:
                    display_text = ('(-)' + display) if lower_is_better else display
                    combo.addItem(display_text, key)
                if allow_empty:
                    combo.addItem("（不选，二维）", "")
                target_key = old_key if old_key is not None else default_key
                idx = self._resolve_joint_combo_index(combo, target_key)
                if idx < 0 and allow_empty:
                    idx = combo.findData("")
                if idx < 0:
                    idx = 0
                combo.setCurrentIndex(idx)
                combo.blockSignals(False)

            # 资源类 key 展开后，旧裸键可能解析到别的项；确保 X/Y 不重复。
            _x_data = self.joint_gdr_x_combo.currentData()
            _y_data = self.joint_gdr_y_combo.currentData()
            if _y_data == _x_data:
                _y_idx = self._pick_alternative_joint_index(self.joint_gdr_y_combo, _x_data)
                if _y_idx >= 0:
                    self.joint_gdr_y_combo.blockSignals(True)
                    self.joint_gdr_y_combo.setCurrentIndex(_y_idx)
                    self.joint_gdr_y_combo.blockSignals(False)
            _z_data = self.joint_gdr_z_combo.currentData()
            if _z_data and _z_data in (_x_data, self.joint_gdr_y_combo.currentData()):
                self.joint_gdr_z_combo.blockSignals(True)
                self.joint_gdr_z_combo.setCurrentIndex(self.joint_gdr_z_combo.findData(""))
                self.joint_gdr_z_combo.blockSignals(False)

    def _rebuild_checkbox_group(self, container_widget, checks_dict, checkbox_label):
        """清空容器并重建 GDR 复选框组。

        Args:
            container_widget: 含 QVBoxLayout 的容器 QWidget
            checks_dict: 要重建的字典 {gdr_name: checkbox_or_dict}
            checkbox_label: 复选框文本标签；'___gdr_dist___' 表示双复选框模式
        """
        if container_widget is None:
            return
        self._clear_container_layout(container_widget)
        checks_dict.clear()
        layout = container_widget.layout()
        if layout is None:
            return
        is_gdr_dist = (checkbox_label == '___gdr_dist___')
        for gdr_name in self._gdr_names:
            row = QHBoxLayout()
            row.setSpacing(4)
            name_lbl = QLabel(gdr_name)
            name_lbl.setStyleSheet("font-size: 11px;")
            name_lbl.setMinimumWidth(90)
            row.addWidget(name_lbl)
            if is_gdr_dist:
                hist_cb = QCheckBox("分布")
                hist_cb.setStyleSheet("font-size: 11px;")
                row.addWidget(hist_cb)
                cdf_cb = QCheckBox("累积分布")
                cdf_cb.setStyleSheet("font-size: 11px;")
                row.addWidget(cdf_cb)
                checks_dict[gdr_name] = {'hist': hist_cb, 'cdf': cdf_cb}
            else:
                cb = QCheckBox(checkbox_label)
                cb.setChecked(False)
                cb.setStyleSheet("font-size: 11px;")
                row.addWidget(cb)
                checks_dict[gdr_name] = cb
            row.addStretch()
            layout.addLayout(row)

    def set_store(self, store):
        self._store = store
        # P22 S2.3：用公共函数提取多资源类型成本
        if store and hasattr(store, 'pools'):
            from gacha_simulator.core.retreat_search import extract_cost_per_draw_by_resource
            self._cost_per_draw_by_resource = extract_cost_per_draw_by_resource(store.pools)
            self.cost_per_draw = int(self._cost_per_draw_by_resource.get('draw_resource', 160.0))
        self._update_cost_per_draw_default()
        # P22: 刷新 GDR 依赖的所有 UI 元素（_setup_ui 时 _store 为空，条目仅 17 条）
        if hasattr(self, '_gdr_names') and store is not None:
            self._build_gdr_names()
            self._repopulate_gdr_combos()
            self._rebuild_checkbox_group(self._gdr_dist_widget, self._gdr_dist_checks, '___gdr_dist___')
            self._rebuild_checkbox_group(self._wc_cond_widget, self._worst_case_cond_checks, '条件分布')
            self._rebuild_checkbox_group(self._bc_cond_widget, self._best_case_cond_checks, '条件分布')
            self._rebuild_checkbox_group(self._cum_widget, self._cumulative_by_pool_checks, '分析')

    def _get_pool_names(self):
        """构建 {pool_id: pool_name} 映射。

        P61（2026-08-04 修复 D5 / ISSUE-324）：多池 Banner 时 label 按 banner_id.pool_id
        拆分区分——同一 Banner 的 main/free_10pull 若共用相同中文名则图表标签歧义，
        多池场景 label 用「banner 中文名.裸池 id」。
        P72 ISSUE-701：额外补一层 banner_id → banner.name 映射——时间域消费点
        （cumulative_by_banner 山脊图 ridge_labels、转变矩阵标题 _pool_label）用 banner 键
        查此层，不再退化裸 banner id（原全限定键表对 banner 键恒 miss）。
        """
        names = {}
        if self._store and hasattr(self._store, 'pools'):
            banner_pool_count = {}
            pool_ids = []
            for pe in self._store.pools:
                banner_id = pe.pool_id.split('.')[0] if '.' in pe.pool_id else pe.pool_id
                banner_pool_count[banner_id] = banner_pool_count.get(banner_id, 0) + 1
                pool_ids.append((pe, banner_id))
            for pe, banner_id in pool_ids:
                name = getattr(pe, 'name', pe.pool_id) or pe.pool_id
                if banner_pool_count.get(banner_id, 0) > 1:
                    pool_part = pe.pool_id.split('.', 1)[1] if '.' in pe.pool_id else pe.pool_id
                    names[pe.pool_id] = f"{name}.{pool_part}"
                else:
                    names[pe.pool_id] = name
                # P72 ISSUE-701：banner 级映射（banner_id → banner.name），时间域消费点经此查询；
                # setdefault 保证同 banner 多 pe 取同一 banner 名（banner 级名一致，无取首分歧）
                names.setdefault(banner_id, name)
        return names

    def _extract_cost_per_draw(self):
        """【P22 S2.3】取 draw_resource 的每抽成本，回退 160。"""
        if self._cost_per_draw_by_resource:
            return int(self._cost_per_draw_by_resource.get('draw_resource', 160.0))
        if self._store and hasattr(self._store, 'pools') and self._store.pools:
            from gacha_simulator.core.retreat_search import extract_cost_per_draw_by_resource
            self._cost_per_draw_by_resource = extract_cost_per_draw_by_resource(self._store.pools)
            return int(self._cost_per_draw_by_resource.get('draw_resource', 160.0))
        return 160

    def _update_cost_per_draw_default(self):
        if hasattr(self, 'cost_per_draw_spin'):
            self.cost_per_draw_spin.setValue(self._extract_cost_per_draw())

    def _setup_ui(self):
        main_layout = QHBoxLayout(self)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        main_layout.addWidget(splitter)

        left = self._build_options_panel()
        splitter.addWidget(left)

        right = self._build_results_panel()
        splitter.addWidget(right)

        splitter.setSizes([280, 920])

    def _build_options_panel(self):
        outer = QWidget()
        outer.setMinimumWidth(240)
        outer.setMaximumWidth(340)
        outer_layout = QVBoxLayout(outer)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(4)

        scroll = QScrollArea()
        scroll.verticalScrollBar().setSingleStep(15)
        scroll.setWidgetResizable(True)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        btn_layout = QHBoxLayout()
        self.select_all_btn = QPushButton("全选")
        self.select_all_btn.clicked.connect(self._select_all)
        btn_layout.addWidget(self.select_all_btn)
        self.deselect_all_btn = QPushButton("全不选")
        self.deselect_all_btn.clicked.connect(self._deselect_all)
        btn_layout.addWidget(self.deselect_all_btn)
        layout.addLayout(btn_layout)

        param_group = QGroupBox("全局参数")
        param_layout = QGridLayout(param_group)
        param_layout.addWidget(QLabel("风险α:"), 0, 0)
        self.alpha_spin = QDoubleSpinBox()
        self.alpha_spin.setRange(0.01, 0.5)
        self.alpha_spin.setValue(0.05)
        self.alpha_spin.setSingleStep(0.01)
        self.alpha_spin.setDecimals(2)
        param_layout.addWidget(self.alpha_spin, 0, 1)
        param_layout.addWidget(QLabel("Bootstrap 置信水平:"), 1, 0)
        self.ci_level_spin = QDoubleSpinBox()
        self.ci_level_spin.setRange(0.80, 0.99)
        self.ci_level_spin.setValue(0.95)
        self.ci_level_spin.setSingleStep(0.01)
        self.ci_level_spin.setDecimals(2)
        self.ci_level_spin.setToolTip("Bootstrap 置信区间的置信水平（80%~99%），影响均值/中位数/VaR 列的 CI 宽度")
        param_layout.addWidget(self.ci_level_spin, 1, 1)
        layout.addWidget(param_group)

        unit_group = QGroupBox("图表单位")
        unit_layout = QGridLayout(unit_group)
        self.draw_unit_cb = QCheckBox("以抽数为单位")
        self.draw_unit_cb.setToolTip("将资源类指标（如资源剩余）除以单抽消耗，以抽数显示")
        unit_layout.addWidget(self.draw_unit_cb, 0, 0, 1, 2)
        unit_layout.addWidget(QLabel("单抽消耗:"), 1, 0)
        self.cost_per_draw_spin = QSpinBox()
        self.cost_per_draw_spin.setRange(1, 999999)
        self.cost_per_draw_spin.setValue(self._extract_cost_per_draw())
        self.cost_per_draw_spin.setSingleStep(10)
        unit_layout.addWidget(self.cost_per_draw_spin, 1, 1)
        layout.addWidget(unit_group)

        self._build_gdr_names()  # P22: 统一入口，_gdr_entries/_gdr_names 写入实例属性

        self._items = {}
        self._gdr_dist_checks = {}
        self._cumulative_by_pool_checks = {}
        self._worst_case_cond_checks = {}
        self._best_case_cond_checks = {}

        _gdr_names = self._gdr_names  # 局部别名，避免冗长 self._
        _gdr_entries = self._gdr_entries

        for category, items in ANALYSIS_CATEGORIES.items():
            cat_label = QLabel(f"── {category} ──")
            cat_label.setStyleSheet("color: #888; font-size: 11px; padding: 4px 0 0 0;")
            layout.addWidget(cat_label)

            for key, label in items:
                if key in _EXPANDABLE_KEYS:
                    item_w = AnalysisItemWidget(key, label)
                    self._items[key] = item_w

                    if key == 'gdr_dist':
                        gdr_config_widget = QWidget()
                        gdr_config_layout = QVBoxLayout(gdr_config_widget)
                        gdr_config_layout.setContentsMargins(0, 0, 0, 0)
                        gdr_config_layout.setSpacing(2)
                        for gdr_name in _gdr_names:
                            row = QHBoxLayout()
                            row.setSpacing(4)
                            name_label = QLabel(gdr_name)
                            name_label.setStyleSheet("font-size: 11px;")
                            name_label.setMinimumWidth(90)
                            row.addWidget(name_label)
                            hist_cb = QCheckBox("分布")
                            hist_cb.setStyleSheet("font-size: 11px;")
                            row.addWidget(hist_cb)
                            cdf_cb = QCheckBox("累积分布")
                            cdf_cb.setStyleSheet("font-size: 11px;")
                            row.addWidget(cdf_cb)
                            row.addStretch()
                            gdr_config_layout.addLayout(row)
                            self._gdr_dist_checks[gdr_name] = {'hist': hist_cb, 'cdf': cdf_cb}
                        item_w.add_config_widget(gdr_config_widget)
                        self._gdr_dist_widget = gdr_config_widget
                        _joint_link_hint = QLabel(
                            "联合分布请在下方「GDR联合分布」中单独选择。")
                        _joint_link_hint.setStyleSheet("color: #888; font-size: 10px;")
                        _joint_link_hint.setWordWrap(True)
                        item_w.add_config_widget(_joint_link_hint)

                    if key == 'joint_gdr':
                        self.joint_gdr_x_combo = QComboBox()
                        self.joint_gdr_y_combo = QComboBox()
                        self.joint_gdr_z_combo = QComboBox()
                        for _combo in (
                            self.joint_gdr_x_combo, self.joint_gdr_y_combo, self.joint_gdr_z_combo,
                        ):
                            _combo.setMaxVisibleItems(30)
                            for _gdr_name in _gdr_names:
                                _combo.addItem(
                                    _gdr_name,
                                    self._gdr_key_by_name.get(_gdr_name, _gdr_name),
                                )
                        self.joint_gdr_z_combo.addItem("（不选，二维）", "")
                        _defaults = (
                            (self.joint_gdr_x_combo, 'target_achievement'),
                            (self.joint_gdr_y_combo, 'resource_consumed'),
                            (self.joint_gdr_z_combo, ''),
                        )
                        for _combo, _key in _defaults:
                            _idx = _combo.findData(_key)
                            if _idx >= 0:
                                _combo.setCurrentIndex(_idx)
                        item_w.add_config_row("X 轴:", self.joint_gdr_x_combo)
                        item_w.add_config_row("Y 轴:", self.joint_gdr_y_combo)
                        item_w.add_config_row("Z 轴:", self.joint_gdr_z_combo)
                        _joint_hint = QLabel(
                            "二维选 X/Y；三维再选 Z。三个指标必须互不相同。")
                        _joint_hint.setStyleSheet("color: #888; font-size: 10px;")
                        _joint_hint.setWordWrap(True)
                        item_w.add_config_widget(_joint_hint)
                        self.joint_gdr_status_label = QLabel("")
                        self.joint_gdr_status_label.setStyleSheet(
                            "color: #c0392b; font-size: 10px;")
                        self.joint_gdr_status_label.setWordWrap(True)
                        self.joint_gdr_status_label.setVisible(False)
                        item_w.add_config_widget(self.joint_gdr_status_label)
                        self.joint_gdr_density_cb = QCheckBox("按样本密度着色")
                        self.joint_gdr_density_cb.setChecked(True)
                        self.joint_gdr_density_cb.setStyleSheet("font-size: 11px;")
                        item_w.add_config_widget(self.joint_gdr_density_cb)
                        self.joint_gdr_marginal_cb = QCheckBox("同时显示边际分布")
                        self.joint_gdr_marginal_cb.setChecked(False)
                        self.joint_gdr_marginal_cb.setStyleSheet("font-size: 11px;")
                        item_w.add_config_widget(self.joint_gdr_marginal_cb)

                    if key == 'risk_worst_case':
                        self.primary_gdr_combo = QComboBox()
                        self.primary_gdr_combo.setMaxVisibleItems(30)
                        self.primary_gdr_combo.addItems(_gdr_names)
                        _i_star = _gdr_names.index('简单目标达成率') if '简单目标达成率' in _gdr_names else 0
                        self.primary_gdr_combo.setCurrentIndex(_i_star)
                        item_w.add_config_row("主指标:", self.primary_gdr_combo)

                        wc_cond_widget = QWidget()
                        wc_cond_layout = QVBoxLayout(wc_cond_widget)
                        wc_cond_layout.setContentsMargins(0, 0, 0, 0)
                        wc_cond_layout.setSpacing(2)
                        for gdr_name in _gdr_names:
                            row = QHBoxLayout()
                            row.setSpacing(4)
                            name_lbl = QLabel(gdr_name)
                            name_lbl.setStyleSheet("font-size: 11px;")
                            name_lbl.setMinimumWidth(90)
                            row.addWidget(name_lbl)
                            cb = QCheckBox("条件分布")
                            cb.setChecked(False)
                            cb.setStyleSheet("font-size: 11px;")
                            row.addWidget(cb)
                            row.addStretch()
                            wc_cond_layout.addLayout(row)
                            self._worst_case_cond_checks[gdr_name] = cb
                        item_w.add_config_row("条件分布指标:", wc_cond_widget)
                        self._wc_cond_widget = wc_cond_widget

                    if key == 'risk_best_case':
                        self.best_primary_gdr_combo = QComboBox()
                        self.best_primary_gdr_combo.setMaxVisibleItems(30)
                        self.best_primary_gdr_combo.addItems(_gdr_names)
                        _i_star2 = _gdr_names.index('简单目标达成率') if '简单目标达成率' in _gdr_names else 0
                        self.best_primary_gdr_combo.setCurrentIndex(_i_star2)
                        item_w.add_config_row("主指标:", self.best_primary_gdr_combo)

                        bc_cond_widget = QWidget()
                        bc_cond_layout = QVBoxLayout(bc_cond_widget)
                        bc_cond_layout.setContentsMargins(0, 0, 0, 0)
                        bc_cond_layout.setSpacing(2)
                        for gdr_name in _gdr_names:
                            row = QHBoxLayout()
                            row.setSpacing(4)
                            name_lbl = QLabel(gdr_name)
                            name_lbl.setStyleSheet("font-size: 11px;")
                            name_lbl.setMinimumWidth(90)
                            row.addWidget(name_lbl)
                            cb = QCheckBox("条件分布")
                            cb.setChecked(False)
                            cb.setStyleSheet("font-size: 11px;")
                            row.addWidget(cb)
                            row.addStretch()
                            bc_cond_layout.addLayout(row)
                            self._best_case_cond_checks[gdr_name] = cb
                        item_w.add_config_row("条件分布指标:", bc_cond_widget)
                        self._bc_cond_widget = bc_cond_widget

                    if key == 'conditional_dist':
                        self.cond_gdr_combo = QComboBox()
                        self.cond_gdr_combo.setMaxVisibleItems(30)
                        self.cond_gdr_combo.addItems(_gdr_names)
                        _i_ato = _gdr_names.index('抽出全部目标卡') if '抽出全部目标卡' in _gdr_names else 0
                        self.cond_gdr_combo.setCurrentIndex(_i_ato)
                        item_w.add_config_row("条件指标:", self.cond_gdr_combo)

                        self.target_gdr_combo = QComboBox()
                        self.target_gdr_combo.setMaxVisibleItems(30)
                        self.target_gdr_combo.addItems(_gdr_names)
                        # 展开后显示名含资源类型（如「资源剩余 (抽卡资源)」），遍历匹配 base_key
                        _i_rr = 0
                        for _idx, (_k, _d, _lib, _thr) in enumerate(_gdr_entries):
                            if _k.split(':')[0] if ':' in _k else _k == 'resource_remaining':
                                _i_rr = _idx
                                break
                        self.target_gdr_combo.setCurrentIndex(_i_rr)
                        item_w.add_config_row("目标指标:", self.target_gdr_combo)

                        self.threshold_spin = QDoubleSpinBox()
                        self.threshold_spin.setRange(-1e7, 1e7)
                        self.threshold_spin.setValue(0.5)
                        self.threshold_spin.setDecimals(4)
                        self.threshold_spin.setSingleStep(0.01)
                        item_w.add_config_row("条件阈值:", self.threshold_spin)

                        preset_row = QHBoxLayout()
                        preset_row.setSpacing(3)
                        preset_lbl = QLabel("预设:")
                        preset_lbl.setStyleSheet("font-size: 11px;")
                        preset_row.addWidget(preset_lbl)
                        self.preset_var_btn = QPushButton("VaR(α)")
                        self.preset_var_btn.setFixedHeight(22)
                        self.preset_var_btn.setStyleSheet("font-size: 10px;")
                        self.preset_var_btn.clicked.connect(lambda checked, t='var': self._on_preset_threshold(t))
                        preset_row.addWidget(self.preset_var_btn)
                        self.preset_upper_btn = QPushButton("上1-α")
                        self.preset_upper_btn.setFixedHeight(22)
                        self.preset_upper_btn.setStyleSheet("font-size: 10px;")
                        self.preset_upper_btn.clicked.connect(lambda checked, t='upper': self._on_preset_threshold(t))
                        preset_row.addWidget(self.preset_upper_btn)
                        self.preset_median_btn = QPushButton("中位数")
                        self.preset_median_btn.setFixedHeight(22)
                        self.preset_median_btn.setStyleSheet("font-size: 10px;")
                        self.preset_median_btn.clicked.connect(lambda checked, t='median': self._on_preset_threshold(t))
                        preset_row.addWidget(self.preset_median_btn)
                        item_w.config_layout().addLayout(preset_row)

                    if key == 'transition_analysis':
                        self.success_criteria_combo = QComboBox()
                        self.success_criteria_combo.addItem("全部目标卡达成", "all_targets")
                        self.success_criteria_combo.addItem("至少一张SSR", "any_ssr")
                        self.success_criteria_combo.addItem("每池至少一张目标卡", "per_pool_target")
                        item_w.add_config_row("成功判据:", self.success_criteria_combo)

                    if key == 'success_rate':
                        self.success_rate_gdr_combo = QComboBox()
                        self.success_rate_gdr_combo.setMaxVisibleItems(30)
                        for gdr_k, display, lower_is_better, thr in self._gdr_entries:
                            display_text = ('(-)' + display) if lower_is_better else display
                            self.success_rate_gdr_combo.addItem(display_text, gdr_k)
                        item_w.add_config_row("GDR指标:", self.success_rate_gdr_combo)
                        self.success_rate_gdr_combo.currentIndexChanged.connect(
                            self._on_success_rate_gdr_changed)

                        self.success_rate_threshold_spin = QDoubleSpinBox()
                        self.success_rate_threshold_spin.setRange(-1e9, 1e9)
                        self.success_rate_threshold_spin.setDecimals(4)
                        self.success_rate_threshold_spin.setMaximumWidth(120)
                        item_w.add_config_row("成功阈值:", self.success_rate_threshold_spin)

                        self.success_rate_scope_combo = QComboBox()
                        self.success_rate_scope_combo.addItem("总体（最终结果）", "overall")
                        self.success_rate_scope_combo.addItem("第k池累积", "cumulative")
                        self.success_rate_scope_combo.addItem("第k池单池", "single_pool")
                        self.success_rate_scope_combo.currentIndexChanged.connect(
                            self._on_success_rate_scope_changed)
                        item_w.add_config_row("范围:", self.success_rate_scope_combo)

                        self.success_rate_pool_spin = QSpinBox()
                        self.success_rate_pool_spin.setMinimum(1)
                        self.success_rate_pool_spin.setEnabled(False)
                        self.success_rate_scope_status_label = QLabel("")
                        self.success_rate_scope_status_label.setStyleSheet(
                            "color: #c09853; font-size: 11px;")
                        self.success_rate_scope_status_label.setVisible(False)
                        pool_row = QWidget()
                        pool_row_layout = QHBoxLayout(pool_row)
                        pool_row_layout.setContentsMargins(0, 0, 0, 0)
                        pool_row_layout.addStretch()
                        pool_row_layout.addWidget(self.success_rate_pool_spin)
                        pool_row_layout.addWidget(self.success_rate_scope_status_label)
                        item_w.add_config_row("第k个池:", pool_row)

                        self.success_rate_conf_spin = QDoubleSpinBox()
                        self.success_rate_conf_spin.setRange(0.50, 0.9999)
                        self.success_rate_conf_spin.setValue(0.95)
                        self.success_rate_conf_spin.setSingleStep(0.01)
                        self.success_rate_conf_spin.setDecimals(4)
                        self.success_rate_conf_spin.setToolTip(
                            "Wilson 得分区间的置信水平（50%~99.99%）")
                        item_w.add_config_row("置信水平:", self.success_rate_conf_spin)

                        self._on_success_rate_gdr_changed(0)

                    if key == 'cumulative_by_banner':
                        cum_widget = QWidget()
                        cum_layout = QVBoxLayout(cum_widget)
                        cum_layout.setContentsMargins(0, 0, 0, 0)
                        cum_layout.setSpacing(2)
                        for gdr_name in _gdr_names:
                            row = QHBoxLayout()
                            row.setSpacing(4)
                            name_lbl = QLabel(gdr_name)
                            name_lbl.setStyleSheet("font-size: 11px;")
                            name_lbl.setMinimumWidth(90)
                            row.addWidget(name_lbl)
                            cb = QCheckBox("分析")
                            cb.setStyleSheet("font-size: 11px;")
                            row.addWidget(cb)
                            row.addStretch()
                            cum_layout.addLayout(row)
                            self._cumulative_by_pool_checks[gdr_name] = cb
                        item_w.add_config_widget(cum_widget)
                        self._cum_widget = cum_widget

                    layout.addWidget(item_w)
                else:
                    cb = QCheckBox(label)
                    self._items[key] = cb
                    layout.addWidget(cb)

        layout.addStretch()
        scroll.setWidget(container)
        outer_layout.addWidget(scroll, stretch=1)

        bottom_bar = QWidget()
        sb_width = scroll.verticalScrollBar().sizeHint().width() + 2  # 滚动条宽度 + 边框余量
        bottom_layout = QVBoxLayout(bottom_bar)
        bottom_layout.setContentsMargins(0, 0, sb_width, 0)
        bottom_layout.setSpacing(4)

        action_layout = QHBoxLayout()
        self.run_btn = QPushButton("运行分析")
        self.run_btn.setStyleSheet("QPushButton { background-color: #4CAF50; color: white; font-weight: bold; padding: 8px; }")
        self.run_btn.clicked.connect(self._run_analysis)
        action_layout.addWidget(self.run_btn)
        self.clear_btn = QPushButton("清除结果")
        self.clear_btn.setStyleSheet("QPushButton { background-color: #f44336; color: white; padding: 8px; }")
        self.clear_btn.clicked.connect(self._clear_results)
        action_layout.addWidget(self.clear_btn)
        bottom_layout.addLayout(action_layout)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFormat('%p%')
        self.progress_bar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.progress_bar.setMaximumHeight(20)
        bottom_layout.addWidget(self.progress_bar)

        self.status_label = QLabel("就绪")
        self.status_label.setStyleSheet("color: #666;")
        bottom_layout.addWidget(self.status_label)

        outer_layout.addWidget(bottom_bar)
        return outer

    def _build_results_panel(self):
        self._results_scroll = QScrollArea()
        self._results_scroll.verticalScrollBar().setSingleStep(15)
        self._results_scroll.setWidgetResizable(True)
        self._results_scroll.setStyleSheet("QScrollArea { background: #f5f5f5; border: none; }")

        self._results_container = QWidget()
        self._results_container.setStyleSheet("background: #f5f5f5;")
        self._results_layout = QVBoxLayout(self._results_container)
        self._results_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._results_layout.setSpacing(12)
        self._results_layout.setContentsMargins(8, 8, 8, 8)

        self._placeholder_label = QLabel("请选择分析项并点击\"运行分析\"")
        self._placeholder_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._placeholder_label.setStyleSheet("color: #999; font-size: 14px; padding: 40px;")
        self._results_layout.addWidget(self._placeholder_label)

        from gacha_simulator.gui.chart_webview import ChartWebView
        self.chart_webview = ChartWebView()
        self.chart_webview.setVisible(False)
        self.chart_webview.setMinimumHeight(300)
        self.chart_webview.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._results_layout.addWidget(self.chart_webview)

        self._results_scroll.setWidget(self._results_container)
        return self._results_scroll

    def _select_all(self):
        for item in self._items.values():
            item.setChecked(True)

    def _deselect_all(self):
        for item in self._items.values():
            item.setChecked(False)

    @staticmethod
    def _unique_count(samples):
        if not samples:
            return 0
        seen = set()
        for v in samples[:5000]:
            seen.add(v)
            if len(seen) > 2:
                break
        return len(seen)

    def _on_preset_threshold(self, preset_type):
        if not self.results:
            self.status_label.setText("无模拟结果，无法计算预设阈值")
            return
        from gacha_simulator.core.gdr import get_expanded_gdr_entries, make_gdr_calculator
        from gacha_simulator.core.distribution import EmpiricalDistribution
        cond_name = self.cond_gdr_combo.currentText()
        _entries = get_expanded_gdr_entries(
            self._store.resource_defs if self._store else None
        )
        # combo 显示名含 '(-)' 前缀，条目中的 display 不含前缀
        _gdr_key_by_name = {}
        for _k, _d, _lib, _thr in _entries:
            _d_with_prefix = ('(-)' + _d) if _lib else _d
            _gdr_key_by_name[_d_with_prefix] = _k
         # 同步填充组合框的 data（key 存储在 combo item data 中）
        cond_key = self.cond_gdr_combo.currentData()
        if not cond_key:
            # 回退：通过显示名查找
            cond_key = _gdr_key_by_name.get(cond_name)
        if not cond_key:
            return
        target_specs = self._gdr_context.target_specs if self._gdr_context else {}
        ssr_ids = self._gdr_context.ssr_ids if self._gdr_context else set()
        weapon_character_map = (
            getattr(self._gdr_context, 'weapon_character_map', None)
            if self._gdr_context else None
        )
        checker = make_gdr_calculator(
            self._store, target_specs, cond_key, ssr_ids=ssr_ids,
            weapon_character_map=weapon_character_map,
        )
        batch = checker.compute_batch_result(self.results)
        if not batch.defined:
            self.status_label.setText(
                f"该指标有 {batch.n_undefined}/{batch.n_total} 条轨道未定义，无法生成预设阈值"
            )
            return
        vals = list(batch.values)
        dist = EmpiricalDistribution(vals)
        if dist.n == 0:
            return
        alpha = self.alpha_spin.value()
        preset_labels = {'var': f'VaR({alpha})', 'upper': f'上{1-alpha}分位数', 'median': '中位数'}
        if preset_type == 'var':
            threshold = dist.quantile(alpha)
        elif preset_type == 'upper':
            threshold = dist.quantile(1 - alpha)
        elif preset_type == 'median':
            threshold = dist.median()
        else:
            return
        self.threshold_spin.setValue(threshold)
        self.status_label.setText(f"已设置{cond_name}的{preset_labels.get(preset_type, preset_type)}={threshold:.4f}")
        for btn, pt in [(self.preset_var_btn, 'var'), (self.preset_upper_btn, 'upper'), (self.preset_median_btn, 'median')]:
            if pt == preset_type:
                btn.setStyleSheet("QPushButton { background-color: #4CAF50; color: white; font-weight: bold; font-size: 10px; }")
            else:
                btn.setStyleSheet("font-size: 10px;")

    def _get_selected(self):
        return [key for key, item in self._items.items() if item.isChecked()]

    def _get_gdr_dist_selections(self):
        selections = {}
        for name, checks in self._gdr_dist_checks.items():
            selected = set()
            if checks['hist'].isChecked():
                selected.add('hist')
            if checks['cdf'].isChecked():
                selected.add('cdf')
            if selected:
                selections[name] = selected
        return selections

    def _get_joint_gdr_keys(self):
        if not hasattr(self, 'joint_gdr_x_combo'):
            return ()
        return tuple(
            key for key in (
                self.joint_gdr_x_combo.currentData(),
                self.joint_gdr_y_combo.currentData(),
                self.joint_gdr_z_combo.currentData(),
            )
            if key
        )

    def _get_cumulative_by_pool_selections(self):
        return {name for name, cb in self._cumulative_by_pool_checks.items() if cb.isChecked()}

    def _get_worst_case_cond_selections(self):
        return {name for name, cb in self._worst_case_cond_checks.items() if cb.isChecked()}

    def _get_best_case_cond_selections(self):
        return {name for name, cb in self._best_case_cond_checks.items() if cb.isChecked()}

    def _get_conditions_for_key(self, key):
        cond = {'alpha': self.alpha_spin.value()}
        if key == 'gdr_statistics':
            cond['ci_level'] = self.ci_level_spin.value()
        if key == 'transition_analysis':
            cond['success_criteria'] = self.success_criteria_combo.currentData()
        if key == 'success_rate':
            if hasattr(self, 'success_rate_gdr_combo'):
                cond['success_rate_gdr'] = self.success_rate_gdr_combo.currentData()
                cond['success_rate_scope'] = self.success_rate_scope_combo.currentData()
                cond['success_rate_threshold'] = self.success_rate_threshold_spin.value()
                cond['success_rate_conf'] = self.success_rate_conf_spin.value()
        if key in ('conditional_dist', 'conditional_dist_chart'):
            cond['cond_gdr'] = self.cond_gdr_combo.currentText()
            cond['target_gdr'] = self.target_gdr_combo.currentText()
            cond['cond_threshold'] = self.threshold_spin.value()
        if key in ('risk_worst_case', 'risk_worst_case_chart'):
            cond['primary_gdr'] = self.primary_gdr_combo.currentText()
            cond['worst_case_cond_selections'] = frozenset(self._get_worst_case_cond_selections())
        if key in ('risk_best_case', 'risk_best_case_chart'):
            cond['primary_gdr'] = self.best_primary_gdr_combo.currentText()
            cond['best_case_cond_selections'] = frozenset(self._get_best_case_cond_selections())
        if key.startswith('gdr_dist_') or key == 'gdr_dist':
            sel = self._get_gdr_dist_selections()
            cond['gdr_dist_selections'] = frozenset((k, frozenset(v)) for k, v in sel.items())
        if key == 'joint_gdr':
            cond['joint_gdr_keys'] = self._get_joint_gdr_keys()
            cond['joint_gdr_density'] = self.joint_gdr_density_cb.isChecked()
            cond['joint_gdr_marginals'] = self.joint_gdr_marginal_cb.isChecked()
        if key.startswith('cumulative_by_banner_') or key == 'cumulative_by_banner':
            cond['cumulative_by_pool_selections'] = frozenset(self._get_cumulative_by_pool_selections())
        cond['use_draw_units'] = self.draw_unit_cb.isChecked()
        cond['cost_per_draw'] = self.cost_per_draw_spin.value()
        return cond

    def _needs_computation(self, key):
        if key not in self._computed_conditions:
            return True
        return self._get_conditions_for_key(key) != self._computed_conditions[key]

    def _run_analysis(self):
        selected = self._get_selected()
        if not selected:
            self.status_label.setText("请至少选择一项分析")
            return
        if not self.results:
            self.status_label.setText("无模拟结果，请先运行模拟")
            return

        to_compute = [k for k in selected if self._needs_computation(k)]
        if not to_compute:
            self.status_label.setText("所有选中项已有结果且条件未变")
            return

        if 'joint_gdr' in to_compute:
            _joint_keys = self._get_joint_gdr_keys()
            _joint_err = ''
            if len(_joint_keys) not in (2, 3):
                _joint_err = '联合 GDR 需要选择 2 个或 3 个指标（X、Y 必填，Z 可选）。'
            elif len(set(_joint_keys)) != len(_joint_keys):
                _joint_err = '联合 GDR 的三个指标不能重复。'
            if hasattr(self, 'joint_gdr_status_label'):
                self.joint_gdr_status_label.setText(_joint_err)
                self.joint_gdr_status_label.setVisible(bool(_joint_err))
            if _joint_err:
                self.status_label.setText(_joint_err)
                return

        chart_keys = [k for k in to_compute if k != 'gdr_statistics']
        need_statistics = 'gdr_statistics' in to_compute

        if chart_keys:
            self.run_btn.setEnabled(False)
            self.progress_bar.setValue(0)
            self.status_label.setText("分析中...")

            self._pending_statistics = need_statistics

            pool_names = self._get_pool_names()
            # P43: 防御纵深
            _sr_gdr = None
            if hasattr(self, 'success_rate_gdr_combo'):
                _sr_gdr = self.success_rate_gdr_combo.currentData()
                if not _sr_gdr and hasattr(self, '_gdr_key_by_name'):
                    _sr_gdr = self._gdr_key_by_name.get(
                        self.success_rate_gdr_combo.currentText(), '')
            if self._worker is not None and self._worker.isRunning():
                self._worker.terminate()
                self._worker.wait(3000)
            self._worker = AnalysisWorker(
                self.results, self._gdr_context, self._pool_end_times,
                chart_keys, self.alpha_spin.value(), self.output_dir,
                store=self._store,
                success_criteria=self.success_criteria_combo.currentData(),
                cond_gdr=self.cond_gdr_combo.currentText(),
                target_gdr=self.target_gdr_combo.currentText(),
                cond_threshold=self.threshold_spin.value(),
                primary_gdr=self.primary_gdr_combo.currentText(),
                best_primary_gdr=self.best_primary_gdr_combo.currentText(),
                gdr_dist_selections=self._get_gdr_dist_selections(),
                joint_gdr_keys=self._get_joint_gdr_keys(),
                joint_gdr_density=(
                    self.joint_gdr_density_cb.isChecked()
                    if hasattr(self, 'joint_gdr_density_cb') else True
                ),
                joint_gdr_marginals=(
                    self.joint_gdr_marginal_cb.isChecked()
                    if hasattr(self, 'joint_gdr_marginal_cb') else False
                ),
                cumulative_by_pool_selections=self._get_cumulative_by_pool_selections(),
                worst_case_cond_selections=self._get_worst_case_cond_selections(),
                best_case_cond_selections=self._get_best_case_cond_selections(),
                draw_sequences=self._draw_sequences,
                heatmap_data=self._heatmap_data,
                cumulative_snapshots=self._cumulative_snapshots,
                transition_flags=self._transition_flags,
                use_draw_units=self.draw_unit_cb.isChecked(),
                cost_per_draw=self.cost_per_draw_spin.value(),
                no_draw_resource=self._no_draw_resource,
                no_draw_resources=getattr(self, '_no_draw_resources', {}),
                no_draw_pool_resources=self._no_draw_pool_resources,
                pool_names=pool_names,
                success_rate_gdr=_sr_gdr,
                success_rate_scope=self.success_rate_scope_combo.currentData() if hasattr(self, 'success_rate_scope_combo') else 'overall',
                success_rate_threshold=self.success_rate_threshold_spin.value() if hasattr(self, 'success_rate_threshold_spin') else 1.0,
                success_rate_conf=self.success_rate_conf_spin.value() if hasattr(self, 'success_rate_conf_spin') else 0.95,
                success_rate_pool_idx=self.success_rate_pool_spin.value() - 1 if hasattr(self, 'success_rate_pool_spin') else 0,
            )
            self._worker.progress.connect(self._on_progress)
            self._worker.finished.connect(self._on_analysis_done)
            self._worker.error.connect(self._on_analysis_error)
            self._worker.start()
        else:
            if need_statistics:
                self._compute_statistics_unit()
            if self._placeholder_label:
                self._placeholder_label.setVisible(False)
            self.status_label.setText("完成")

    def _on_progress(self, msg, pct):
        self.status_label.setText(msg)
        self.progress_bar.setValue(pct)

    def _on_analysis_error(self, err_msg):
        self.run_btn.setEnabled(True)
        self.progress_bar.setValue(0)
        self.status_label.setText(f"分析失败：{err_msg[:100]}...")
        if self._placeholder_label:
            self._placeholder_label.setVisible(False)
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.critical(self, "分析异常", err_msg)

    def _on_analysis_done(self, charts):
        self.run_btn.setEnabled(True)
        try:
            from gacha_simulator.core.gdr import get_expanded_gdr_entries
            from gacha_simulator.visualization.chart_spec import ChartSpec
            _gdr_entries_done = get_expanded_gdr_entries(
                self._store.resource_defs if self._store else None
            )
            {k: d for k, d, _lib, _thr in _gdr_entries_done}

            # 收集所有 ChartSpec（表格已统一为 chart_type="table"）
            chart_specs = {}
            for key, data in charts.items():
                if isinstance(data, ChartSpec):
                    chart_specs[key] = data

            # 图表型结果：使用 ChartWebView
            if chart_specs:
                self.chart_webview.setVisible(True)
                # 判断哪些 chart key 是全新的（HTML 中尚无对应 div）
                new_keys = {k for k in chart_specs if not self.chart_webview.has_chart(k)}
                if self._chart_webview_initialized and not new_keys:
                    # 纯增量更新：所有 key 均已存在于 HTML 中，只更新数据
                    for key, spec in chart_specs.items():
                        self.chart_webview.update_chart(key, spec)
                        self._computed_conditions[key] = self._get_conditions_for_key(key)
                    self._chart_specs_cache.update(chart_specs)  # 同步缓存，避免后续全量重建时混入过期数据
                else:
                    # 有新增图表或首次加载：合并到缓存后全量重建 HTML
                    self._chart_specs_cache.update(chart_specs)
                    self.chart_webview.set_charts(self._get_ordered_charts(), use_tabs=False)
                    self._chart_webview_initialized = True
                    for key in chart_specs:
                        self._computed_conditions[key] = self._get_conditions_for_key(key)

            if any(k.startswith('gdr_dist_') for k in charts):
                self._computed_conditions['gdr_dist'] = self._get_conditions_for_key('gdr_dist')
            if any(k.startswith('cumulative_by_banner_') for k in charts):
                self._computed_conditions['cumulative_by_banner'] = self._get_conditions_for_key('cumulative_by_banner')
            if any(k.startswith('risk_worst_case_') for k in charts):
                self._computed_conditions['risk_worst_case'] = self._get_conditions_for_key('risk_worst_case')
            if any(k.startswith('risk_best_case_') for k in charts):
                self._computed_conditions['risk_best_case'] = self._get_conditions_for_key('risk_best_case')
            if any(k.startswith('time_heatmap_') for k in charts):
                self._computed_conditions['time_heatmap'] = self._get_conditions_for_key('time_heatmap')
            if any(k.startswith('transition_analysis_') for k in charts):
                self._computed_conditions['transition_analysis'] = self._get_conditions_for_key('transition_analysis')

            if getattr(self, '_pending_statistics', False):
                self._compute_statistics_unit()
                self._pending_statistics = False

            selected = self._get_selected()
            if 'gdr_statistics' in selected and self._needs_computation('gdr_statistics'):
                self._compute_statistics_unit()

            if self._placeholder_label:
                self._placeholder_label.setVisible(False)

            self.progress_bar.setValue(100)
            chart_count = len(chart_specs)
            self.status_label.setText(f"完成，共 {chart_count} 个图表")
        except Exception:
            import traceback
            traceback.print_exc()
            self.status_label.setText("结果展示失败，请查看控制台")

    def _compute_statistics_unit(self):
        if not self.results or not self._gdr_context:
            return

        from gacha_simulator.core.gdr import get_expanded_gdr_entries, make_gdr_calculator, is_resource_gdr
        from gacha_simulator.core.bootstrap import BootstrapEngine
        import numpy as np

        target_specs = self._gdr_context.target_specs if self._gdr_context else {}
        ssr_ids = self._gdr_context.ssr_ids if self._gdr_context else set()
        weapon_character_map = (
            getattr(self._gdr_context, 'weapon_character_map', None)
            if self._gdr_context else None
        )

        alpha = self.alpha_spin.value()
        ci_level = self.ci_level_spin.value()
        ci_pct = f"{ci_level:.0%}"
        headers = [
            "指标",
            "均值", f"均值 {ci_pct} CI",
            "中位数", f"中位数 {ci_pct} CI",
            "标准差",
            f"VaR({alpha:.0%})", f"VaR {ci_pct} CI",
        ]
        rows = []
        self._summary_data = {}

        use_draw_units = self.draw_unit_cb.isChecked()
        cost_per_draw = self.cost_per_draw_spin.value()
        engine = BootstrapEngine(B=1000, ci_level=ci_level, random_seed=42)

        _entries = get_expanded_gdr_entries(
            self._store.resource_defs if self._store else None
        )

        from gacha_simulator.core.distribution import EmpiricalDistribution
        for key, _d_name, lower_is_better, _thr in _entries:
            try:
                checker = make_gdr_calculator(
                    self._store, target_specs, key, ssr_ids=ssr_ids,
                    weapon_character_map=weapon_character_map,
                )
                batch = checker.compute_batch_result(self.results)
                _display_name = ('(-)' + _d_name) if lower_is_better else _d_name
                if is_resource_gdr(key) and use_draw_units:
                    _display_name = f'{_display_name} (抽)'
                if not batch.defined:
                    rows.append([_display_name, "不可用", "-", "-", "-", "-", "-", "-"])
                    self._summary_data[_display_name] = {'mean': "-"}
                    continue
                vals = list(batch.values)
                if is_resource_gdr(key) and use_draw_units and cost_per_draw > 0:
                    vals = [v / cost_per_draw for v in vals]
                n = len(vals)
                mean_val = np.mean(vals)
                median_val = np.median(vals)
                std_val = np.std(vals)
                var_val = EmpiricalDistribution(vals).var(alpha)
                _display_name = ('(-)' + _d_name) if lower_is_better else _d_name
                if is_resource_gdr(key) and use_draw_units:
                    _display_name = f'{_display_name} (抽)'

                if n >= 100:
                    try:
                        mean_res = engine.bootstrap_mean(vals, use_bca=True)
                        mean_ci = f"[{mean_res.ci_lower:.4f}, {mean_res.ci_upper:.4f}]"
                    except Exception:
                        mean_ci = "—"

                    try:
                        median_res = engine.bootstrap_quantile(vals, q=0.5)
                        median_ci = f"[{median_res.ci_lower:.4f}, {median_res.ci_upper:.4f}]"
                    except Exception:
                        median_ci = "—"

                    try:
                        if alpha <= 0.1:
                            var_ci = "待实现"
                        else:
                            var_res = engine.bootstrap_quantile(vals, q=alpha, use_gpd=False)
                            var_ci = f"[{var_res.ci_lower:.4f}, {var_res.ci_upper:.4f}]"
                    except Exception:
                        var_ci = "—"
                else:
                    mean_ci = "样本不足"
                    median_ci = "样本不足"
                    var_ci = "样本不足"

                from PyQt6.QtWidgets import QApplication
                QApplication.processEvents()

                rows.append([
                    _display_name,
                    f"{mean_val:.4f}", mean_ci,
                    f"{median_val:.4f}", median_ci,
                    f"{std_val:.4f}",
                    f"{var_val:.4f}", var_ci,
                ])
                self._summary_data[_display_name] = {'mean': f"{mean_val:.4f}"}
            except Exception:
                _display_name = ('(-)' + _d_name) if lower_is_better else _d_name
                if is_resource_gdr(key) and use_draw_units:
                    _display_name = f'{_display_name} (抽)'
                rows.append([_display_name, "-", "-", "-", "-", "-", "-", "-"])
                self._summary_data[_display_name] = {'mean': "-"}

        key = 'gdr_statistics'
        from gacha_simulator.visualization.chart_spec import TableData, ChartSpec
        spec = ChartSpec(
            chart_type="table",
            data=TableData(headers=headers, rows=rows),
            title='GDR 指标统计',
        )
        self._chart_specs_cache[key] = spec
        self.chart_webview.setVisible(True)
        if self._placeholder_label:
            self._placeholder_label.setVisible(False)
        self.chart_webview.set_charts(self._get_ordered_charts(), use_tabs=False)
        self._chart_webview_initialized = True
        self._computed_conditions[key] = self._get_conditions_for_key(key)

    def _get_ordered_charts(self) -> dict:
        """按 ANALYSIS_CATEGORIES 中定义的顺序排列图表缓存。

        扩展键（如 gdr_dist_xxx）排在父键（如 gdr_dist）附近。
        未在 CATEGORIES 中出现的键排在末尾。
        """
        # P72 ISSUE-105：重命名 cumulative_by_pool_ → cumulative_by_banner_ 后清理旧前缀缓存键，
        # 防止旧键经下方「未匹配键」段排在尾部呈无名图表（消费侧重建不等价于产键侧清理）
        self._prune_legacy_cumulative_keys()
        cache = self._chart_specs_cache
        if not cache:
            return {}
        ordered: dict[str, object] = {}
        seen: set[str] = set()
        for base_key in _CHART_DISPLAY_ORDER:
            if base_key in cache:
                ordered[base_key] = cache[base_key]
                seen.add(base_key)
            prefix = base_key + '_'
            for k in sorted(cache):
                if k not in seen and k.startswith(prefix):
                    ordered[k] = cache[k]
                    seen.add(k)
        for k in cache:
            if k not in seen:
                ordered[k] = cache[k]
        return ordered

    def _prune_legacy_cumulative_keys(self):
        """P72 ISSUE-105：清理旧前缀缓存键（cumulative_by_pool_ → cumulative_by_banner_）。

        改名后若同进程残留旧前缀键（长驻会话/热更新），_get_ordered_charts 会将其当
        「未匹配键」排在尾部呈无名图表；此处从产键侧缓存删除（幂等）。
        """
        legacy = [k for k in self._chart_specs_cache if k.startswith('cumulative_by_pool_')]
        for k in legacy:
            del self._chart_specs_cache[k]


    # -- P43: 成功率分析槽函数 --

    def _on_success_rate_gdr_changed(self, idx):
        """GDR 切换时更新默认阈值"""
        gdr_key = self.success_rate_gdr_combo.currentData()
        if not gdr_key:
            display_name = self.success_rate_gdr_combo.currentText()
            gdr_key = self._gdr_key_by_name.get(display_name, '')
        if gdr_key:
            from gacha_simulator.core.gdr import resolve_gdr_definition
            defn = resolve_gdr_definition(gdr_key)
            if defn:
                self.success_rate_threshold_spin.setValue(defn.default_threshold)
        else:
            self.success_rate_threshold_spin.setValue(0)

    def _on_success_rate_scope_changed(self, idx):
        """范围切换时启用/禁用第k个池输入"""
        scope = self.success_rate_scope_combo.currentData()
        self.success_rate_pool_spin.setEnabled(scope != "overall")
        if scope != "overall" and not self._cumulative_snapshots:
            self.success_rate_scope_combo.setToolTip(
                "需要 cumulative_snapshots，当前批次未提供。请重新运行批量模拟。")
            self.success_rate_scope_status_label.setText(
                "Warning: 流式分析未启用，逐池范围不可用")
            self.success_rate_scope_status_label.setVisible(True)
            self.success_rate_pool_spin.setEnabled(False)
        else:
            self.success_rate_scope_combo.setToolTip("")
            self.success_rate_scope_status_label.setVisible(False)
            self.success_rate_scope_status_label.clear()
            if scope != "overall":
                self.success_rate_pool_spin.setEnabled(True)

    def _clear_results(self):

        # 清除表格型结果帧（即除 placeholder_label 和 chart_webview 外的所有 widget）
        i = 0
        while i < self._results_layout.count():
            w = self._results_layout.itemAt(i).widget()
            if w is self._placeholder_label or w is self.chart_webview:
                i += 1
                continue
            self._results_layout.removeWidget(w)
            w.deleteLater()
            # 不递增 i，因为移除后下一个元素索引仍为 i
        # 隐藏并清理 chart_webview
        self.chart_webview.setVisible(False)
        self._chart_webview_initialized = False
        self._chart_specs_cache.clear()
        self._computed_conditions.clear()
        self._summary_data.clear()
        if self._placeholder_label:
            self._placeholder_label.setVisible(True)
        self.status_label.setText("已清除所有结果")
        self.progress_bar.setValue(0)

    def update_results(self, results, target_ids=None, ssr_ids=None, gdr_context=None, pool_end_times=None,
                       draw_sequences=None, heatmap_data=None, cumulative_snapshots=None, transition_flags=None,
                       no_draw_resource=None, no_draw_resources=None, no_draw_pool_resources=None):
        self.results = results
        self._gdr_context = gdr_context
        self._pool_end_times = pool_end_times or {}
        self._draw_sequences = draw_sequences or []
        self._heatmap_data = heatmap_data or {}
        self._cumulative_snapshots = cumulative_snapshots or {}
        self._transition_flags = transition_flags or []
        self._no_draw_resource = no_draw_resource
        self._no_draw_resources = no_draw_resources or {}
        self._no_draw_pool_resources = no_draw_pool_resources or {}
        self._clear_results()
        self.status_label.setText(f"已加载 {len(results)} 条模拟结果，请选择分析项并运行")
        # P43: 新数据到达后刷新 scope 状态
        if hasattr(self, 'success_rate_scope_combo'):
            self._on_success_rate_scope_changed(self.success_rate_scope_combo.currentIndex())

    def get_summary(self):
        return dict(self._summary_data)
    def charts_ready(self) -> bool:
        """本面板持有的全部图表是否就绪（P83 §3.11 第 8 段「图表可用」）。

        只读查询，供启动测量轮询；**不得以「某次取到 True」当完成判据**——
        `ChartWebView.closeEvent` 会把就绪状态置回 False，判据须为连续多次
        （见 §3.11 第 8 段第 3 条）。
        """
        from gacha_simulator.gui.chart_webview import views_ready
        return views_ready(self.chart_webview)
