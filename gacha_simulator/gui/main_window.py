#!/usr/bin/env python3
"""GachaStat 主窗口"""

import sys
import os
import traceback
from datetime import datetime
from PyQt6.QtWidgets import (
    QMainWindow, QTabWidget, QWidget, QVBoxLayout, QMessageBox, QFileDialog, QStatusBar, QLabel,
    QApplication,
)
from PyQt6.QtCore import pyqtSignal, QThread, Qt
from PyQt6.QtGui import QAction, QIcon, QShortcut, QKeySequence

from .config_panel import ConfigPanel
from .gacha_panel import GachaPanel
from .analysis_panel import AnalysisPanel
from .retreat_panel import RetreatPanel
from .plan_search_panel import PlanSearchPanel
from .worst_impact_panel import WorstImpactPanel
from .process_analysis_panel import ProcessAnalysisPanel
from .comparison_analysis_panel import ComparisonAnalysisPanel
from ..core.result_store import (
    ResultStore, StoredDataset, ComparabilityFingerprint, compute_config_hash_for_store,
    canonical_stop_condition_summary,
)
from .data_manager_panel import DataManagerPanel
from .slot_guard import guarded_slot
from ..core.config_store import ConfigStore, derive_pool_type_from_distribution
from ..core.config_toml import load_toml, save_toml
from ..paths import get_config_dir, get_resource


_DEFAULT_CONFIG_FILE = os.path.join(get_config_dir(), 'config.toml')
_ICON_PATH = get_resource('app_icon.png')


class MainWindow(QMainWindow):

    simulation_requested = pyqtSignal(dict)
    batch_simulation_requested = pyqtSignal(dict, int)
    restart_requested = pyqtSignal()   # Ps03：Ctrl+R 重启快捷键

    def __init__(self):
        super().__init__()
        self.setWindowTitle("GachaStat")
        # 根据屏幕可用空间自适应窗口大小，避免超出屏幕
        screen_geo = self.screen().availableGeometry()
        w = min(1400, int(screen_geo.width() * 0.85))
        h = min(900, int(screen_geo.height() * 0.85))
        self.resize(w, h)
        # 居中显示
        x = (screen_geo.width() - w) // 2 + screen_geo.x()
        y = (screen_geo.height() - h) // 2 + screen_geo.y()
        self.move(x, y)
        # 允许用户自由缩小窗口（子面板最小高度设得过高时会撑大窗口，
        # 此处显式设置主窗口自身的最小尺寸，确保用户可拖拽缩小）
        self.setMinimumSize(800, 500)
        if os.path.exists(_ICON_PATH):
            self.setWindowIcon(QIcon(_ICON_PATH))

        self.config_data = {}
        self.simulation_results = None
        self._store = ConfigStore()
        self.result_store = ResultStore()

        self._setup_ui()
        self._setup_menu()
        self._connect_signals()
        self._load_default_config()
        # Ps03：Ctrl+R 重启快捷键（开发调试用，防抖）
        self._restarting = False
        QShortcut(QKeySequence("Ctrl+R"), self, activated=self._request_restart)

    def _setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)

        self.tabs = QTabWidget()
        self.tabs.currentChanged.connect(self._on_tab_changed)
        layout.addWidget(self.tabs)

        self.config_panel = ConfigPanel()
        self.gacha_panel = GachaPanel()
        self.analysis_panel = AnalysisPanel()
        # 方案搜索面板（三合一，P8 面板合并）
        self.plan_search_panel = PlanSearchPanel()
        # 脆弱性分析面板（独立一级 Tab）
        self.retreat_panel = RetreatPanel()

        self.worst_impact_panel = WorstImpactPanel()
        self.worst_impact_panel.set_store(self._store)

        self.process_analysis_panel = ProcessAnalysisPanel()

        self.comparison_analysis_panel = ComparisonAnalysisPanel(self.result_store)
        self.comparison_analysis_panel.set_config_store(self._store)

        # 数据管理面板
        self.data_manager_panel = DataManagerPanel(self.result_store)

        self.sensitivity_panel = QWidget()
        self.sensitivity_layout = QVBoxLayout(self.sensitivity_panel)
        hint = QLabel("敏感度分析（功能开发中）\n\n计划支持：单参数变化 + GDR 折线图")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setStyleSheet("color: #888; font-size: 14px;")
        self.sensitivity_layout.addWidget(hint)
        self.sensitivity_layout.addStretch()

        self.config_panel.set_store(self._store)
        self.gacha_panel.set_config_panel(self.config_panel)
        self.analysis_panel.set_store(self._store)
        self.plan_search_panel.set_store(self._store)
        self.plan_search_panel.set_config_panel(self.config_panel)
        self.retreat_panel.set_store(self._store)
        self.retreat_panel.set_config_panel(self.config_panel)
        self.worst_impact_panel.set_config_panel(self.config_panel)
        self.process_analysis_panel.set_store(self._store)

        self.tabs.addTab(self.config_panel, "配置")
        self.tabs.addTab(self.gacha_panel, "批量模拟")
        self.tabs.addTab(self.data_manager_panel, "数据管理")
        self.tabs.addTab(self.analysis_panel, "统计分析")
        self.tabs.addTab(self.process_analysis_panel, "过程分析")
        self.tabs.addTab(self.plan_search_panel, "方案搜索")
        self.tabs.addTab(self.retreat_panel, "脆弱性分析")
        self.tabs.addTab(self.worst_impact_panel, "最差影响")
        self.tabs.addTab(self.comparison_analysis_panel, "比较分析")
        self.tabs.addTab(self.sensitivity_panel, "敏感度分析")

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("就绪")

        self._current_dataset_label = QLabel("当前数据集: —")
        self.status_bar.addPermanentWidget(self._current_dataset_label)

    def _setup_menu(self):
        menubar = self.menuBar()

        file_menu = menubar.addMenu("文件")

        import_config_action = QAction("导入配置", self)
        import_config_action.setShortcut("Ctrl+O")
        import_config_action.triggered.connect(self.import_config)
        file_menu.addAction(import_config_action)

        export_config_action = QAction("导出配置", self)
        export_config_action.setShortcut("Ctrl+S")
        export_config_action.triggered.connect(self.export_config)
        file_menu.addAction(export_config_action)

        file_menu.addSeparator()

        reload_default_action = QAction("重置为默认配置", self)
        reload_default_action.triggered.connect(self._load_default_config)
        file_menu.addAction(reload_default_action)

        file_menu.addSeparator()

        export_results_action = QAction("导出结果", self)
        export_results_action.triggered.connect(self.export_results)
        file_menu.addAction(export_results_action)

        file_menu.addSeparator()

        exit_action = QAction("退出", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        tools_menu = menubar.addMenu("工具")

        plugin_manager_action = QAction("插件管理", self)
        plugin_manager_action.setObjectName("action_plugin_manager")
        plugin_manager_action.triggered.connect(self._open_plugin_manager)
        tools_menu.addAction(plugin_manager_action)

        help_menu = menubar.addMenu("帮助")

        about_action = QAction("关于", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

    def _connect_signals(self):
        self.gacha_panel.simulation_finished.connect(self.on_simulation_finished)
        self.gacha_panel.status_update.connect(self.status_bar.showMessage)
        self.plan_search_panel.status_update.connect(self.status_bar.showMessage)
        self.retreat_panel.status_update.connect(self.status_bar.showMessage)
        self.worst_impact_panel.status_update.connect(self.status_bar.showMessage)
        self.comparison_analysis_panel.status_update.connect(self.status_bar.showMessage)
        self.data_manager_panel.load_requested.connect(self._load_dataset_for_analysis)
        self.data_manager_panel.compare_requested.connect(self._on_compare_datasets)
        self.data_manager_panel.status_update.connect(self.status_bar.showMessage)
        self.result_store.connect_current_changed(self._on_current_dataset_changed)
        self.config_panel.config_changed.connect(self._on_config_changed)
        self.retreat_panel.vulnerability_finished.connect(self.plan_search_panel.set_vulnerability_result)

    def _on_config_changed(self, config):
        self.config_panel.apply_to_store()
        self.analysis_panel.set_store(self._store)
        self.plan_search_panel.set_store(self._store)
        self.retreat_panel.set_store(self._store)
        self.process_analysis_panel.set_store(self._store)

    def _on_tab_changed(self, index):
        widget = self.tabs.widget(index)
        if widget is self.plan_search_panel:
            self.plan_search_panel.set_store(self._store)
        elif widget is self.retreat_panel:
            self.retreat_panel.set_store(self._store)
        elif widget is self.analysis_panel:
            self.analysis_panel.set_store(self._store)
        elif widget is self.worst_impact_panel:
            self.worst_impact_panel.set_store(self._store)
        elif widget is self.data_manager_panel:
            self.data_manager_panel._refresh_table()

    def _load_default_config(self):
        try:
            load_toml(_DEFAULT_CONFIG_FILE, self._store)
            # P69：加载插件策略 + 应用 TOML [plugins].disabled 列表
            from gacha_simulator.core.strategy_loader import load_plugin_strategies
            load_plugin_strategies()
            # 插件加载完毕后，应用禁用列表
            try:
                import tomllib
            except ModuleNotFoundError:
                import tomli as tomllib
            with open(_DEFAULT_CONFIG_FILE, 'rb') as _f:
                _raw = tomllib.load(_f)
            from gacha_simulator.core.config_toml import _build_plugins
            _build_plugins(_raw, self._store)
            self.config_panel.refresh_from_store()
            self.analysis_panel.set_store(self._store)
            self.plan_search_panel.set_store(self._store)
            self.process_analysis_panel.set_store(self._store)
            self.status_bar.showMessage(f"已加载默认配置: {_DEFAULT_CONFIG_FILE}")
        except Exception as e:
            traceback.print_exc()
            self.status_bar.showMessage(f"加载默认配置失败: {e}")

    def import_config(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "导入配置文件", "",
            "TOML 配置文件 (*.toml);;所有文件 (*)"
        )
        if path:
            try:
                load_toml(path, self._store)
                # P69：导入配置后重新扫描插件 + 应用禁用列表
                from gacha_simulator.core.strategy_loader import load_plugin_strategies
                load_plugin_strategies()
                try:
                    import tomllib
                except ModuleNotFoundError:
                    import tomli as tomllib
                with open(path, 'rb') as _f:
                    _raw = tomllib.load(_f)
                from gacha_simulator.core.config_toml import _build_plugins
                _build_plugins(_raw, self._store)
                self.config_panel.refresh_from_store()
                self.analysis_panel.set_store(self._store)
                self.plan_search_panel.set_store(self._store)
                self.process_analysis_panel.set_store(self._store)
                self.status_bar.showMessage(f"配置已导入: {path}")
            except Exception as e:
                traceback.print_exc()
                QMessageBox.warning(self, "导入失败", str(e))

    def export_config(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "导出配置文件", "config.toml",
            "TOML 配置文件 (*.toml);;所有文件 (*)"
        )
        if path:
            try:
                # P61（2026-08-04 用户决策）：保存校验——Banner id 唯一/Pool id 唯一/
                # cost 必填，违反时拦截保存并提示（§3.10.2）
                errors = self.config_panel.validate_banners()
                if errors:
                    QMessageBox.warning(
                        self, "配置校验失败",
                        "以下问题需修正后才能保存：\n\n"
                        + '\n'.join(f"  · {e}" for e in errors))
                    return
                self.config_panel.apply_to_store()
                save_toml(self._store, path)
                # P61（Ph8c / ISSUE-005）：池子模板已移除，内联分布统计失去语义——
                # 展平视图无 distribution_template 字段、提示恒显示（误导），删除。
                self.status_bar.showMessage(f"配置已导出: {path}")
            except Exception as e:
                traceback.print_exc()
                QMessageBox.warning(self, "导出失败", str(e))

    def export_results(self):
        if self.simulation_results is None:
            QMessageBox.information(self, "提示", "请先运行模拟")
            return

        path, _ = QFileDialog.getSaveFileName(
            self, "导出结果", "", "JSON Files (*.json);;CSV Files (*.csv)"
        )
        if path:
            try:
                if path.endswith('.csv'):
                    self._export_csv(path)
                else:
                    self._export_json(path)
                self.status_bar.showMessage(f"结果已导出: {path}")
            except Exception as e:
                QMessageBox.warning(self, "导出失败", str(e))

    def _export_json(self, path):
        import json
        import dataclasses

        def _default(o):
            # 2026-10-27（debug 第四批）：card_defs 里的 overflow_bands 是 OverflowBand
            # dataclass，直接 json.dump 会 TypeError：Object of type ... is not JSON serializable。
            if dataclasses.is_dataclass(o) and not isinstance(o, type):
                return dataclasses.asdict(o)
            raise TypeError(f'Object of type {type(o).__name__} is not JSON serializable')

        data = {
            'config': self.config_panel.get_config(),
            'results_summary': self.analysis_panel.get_summary() if self.analysis_panel else {},
        }
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False, default=_default)

    def _export_csv(self, path):
        if not self.simulation_results:
            return
        import csv
        with open(path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['Sim_ID', 'Total_Draws', 'Pity_Triggers', 'Final_Resource', 'Card_Counts'])
            for sim_idx, sim_result in enumerate(self.simulation_results):
                if isinstance(sim_result, dict):
                    final_res = sim_result.get('final_resources', {}).get('draw_resource', 0)
                    card_counts = sim_result.get('card_counts', {})
                    writer.writerow([
                        f"Sim_{sim_idx}",
                        sim_result.get('total_draws', 0),
                        sim_result.get('pity_triggers', 0),
                        f"{final_res:.0f}",
                        str(card_counts),
                    ])

    @guarded_slot
    def on_simulation_finished(self, result_bundle):
        if isinstance(result_bundle, dict):
            aggregate_data = result_bundle.get('aggregate_data', [])
            target_ids = result_bundle.get('target_ids', set())
            ssr_ids = result_bundle.get('ssr_ids', set())
            gdr_context = result_bundle.get('gdr_context', None)
            pool_end_times = result_bundle.get('pool_end_times', {})
            target_specs = result_bundle.get('target_specs', {})
            draw_sequences = result_bundle.get('draw_sequences', [])
            heatmap_data = result_bundle.get('heatmap_data', {})
            cumulative_snapshots = result_bundle.get('cumulative_snapshots', {})
            transition_flags = result_bundle.get('transition_flags', [])
        else:
            aggregate_data = result_bundle
            target_ids = getattr(self.gacha_panel, 'target_ids', set())
            ssr_ids = getattr(self.gacha_panel, 'ssr_ids', set())
            gdr_context = getattr(self.gacha_panel, 'gdr_context', None)
            pool_end_times = getattr(self.gacha_panel, 'pool_end_times', {})
            target_specs = {}
            draw_sequences = []
            heatmap_data = {}
            cumulative_snapshots = {}
            transition_flags = []

        self.simulation_results = aggregate_data

        no_draw_resource = result_bundle.get('no_draw_resource') if isinstance(result_bundle, dict) else None
        no_draw_resources = result_bundle.get('no_draw_resources', {}) if isinstance(result_bundle, dict) else {}
        no_draw_pool_resources = result_bundle.get('no_draw_pool_resources', {}) if isinstance(result_bundle, dict) else {}

        self.analysis_panel.update_results(
            aggregate_data,
            draw_sequences=draw_sequences,
            heatmap_data=heatmap_data,
            cumulative_snapshots=cumulative_snapshots,
            transition_flags=transition_flags,
            target_ids=target_ids,
            ssr_ids=ssr_ids,
            gdr_context=gdr_context,
            pool_end_times=pool_end_times,
            no_draw_resource=no_draw_resource,
            no_draw_resources=no_draw_resources,
            no_draw_pool_resources=no_draw_pool_resources,
        )

        if not target_specs:
            target_specs = {}
            for tc in self._store.target_cards:
                target_specs[tc.card_id] = getattr(tc, 'quantity', 1)
        self.worst_impact_panel.set_simulation_results(aggregate_data, target_specs)
        self.worst_impact_panel._load_last_pool_config()
        self.retreat_panel.set_simulation_results(aggregate_data, target_specs, no_draw_resource=no_draw_resource, no_draw_resources=no_draw_resources, no_draw_pool_resources=no_draw_pool_resources)

        # P61（§3.13.1 / ISSUE-002）：pool_type 字段已退役，由 distribution 推导三值，
        # 键保持全限定 {banner_id}.{pool_id}（process_trace 按此键匹配，GDR 消费端同口径）
        pool_types = {
            pe.pool_id: derive_pool_type_from_distribution(pe.distribution)
            for pe in self._store.pools
        }

        self.process_analysis_panel.update_results(
            aggregate_data,
            target_ids=target_ids,
            ssr_ids=ssr_ids,
            gdr_context=gdr_context,
            target_specs=target_specs,
            pool_end_times=pool_end_times,
            initial_resources=getattr(gdr_context, 'initial_resources', {}) if gdr_context else {},
            cumulative_snapshots=cumulative_snapshots,
            pool_types=pool_types,
        )

        # —— 自动存入 ResultStore ——
        strategy_name = getattr(self._store, 'strategy_key', '') or 'unknown'
        seed_start = getattr(self.gacha_panel, '_last_seed', 0)

        # 自动命名：策略名 + 两位递增编号，如 smart_01, target_hunting_03
        existing = self.result_store.list_datasets()
        base = strategy_name
        counter = 1
        while any(d['name'] == f"{base}_{counter:02d}" for d in existing):
            counter += 1
        auto_name = f"{base}_{counter:02d}"

        # 构建指纹
        target_specs_for_fp = {}
        for tc in self._store.target_cards:
            target_specs_for_fp[tc.card_id] = getattr(tc, 'quantity', 1)

        initial_resources = {}
        ir_raw = getattr(self._store, 'initial_resources', {})
        if isinstance(ir_raw, dict):
            initial_resources = dict(ir_raw)
        elif hasattr(ir_raw, '__iter__') and not isinstance(ir_raw, str):
            for ir in ir_raw:
                rid = getattr(ir, 'resource_id', 'draw_resource')
                amt = getattr(ir, 'amount', 0)
                if amt > 0:
                    initial_resources[rid] = initial_resources.get(rid, 0) + float(amt)

        pool_ids = tuple(pe.pool_id for pe in self._store.pools)

        # P61（Ph7 / ISSUE-013）：config_hash 纳入 Banner 级配置——改传
        # store.banner.banners（含 lifecycle/时间窗口/featured），展平视图
        # 仅含 pool_id/cost 会漏掉 Banner 级差异致指纹误判可比
        # P79：停止条件的规范化摘要（含参数值；空树产出哨兵 ''）。
        # 原实现把指纹的 stop_condition 硬编码为 'all_pools_end'，与用户实际配置无关。
        _stop_summary = canonical_stop_condition_summary(
            getattr(self._store, 'stop_condition', None))
        # 2026-10-01：改走 compute_config_hash_for_store——原实现在此自行拼装参数，
        # 漏传了七项影响模拟结果的配置（收入规则 / 起始日期 / 稀有度层级 / 卡定义 /
        # 资源生命周期 / 溢出表），导致这些差异被静默判为「可比」。
        config_hash = compute_config_hash_for_store(
            self._store,
            stop_condition_summary=_stop_summary,   # P79：停止条件纳入可比性指纹
        )

        aggregate_count = len(aggregate_data) if isinstance(aggregate_data, list) else 0
        fingerprint = ComparabilityFingerprint(
            config_hash=config_hash,
            strategy_name=strategy_name,
            strategy_key=strategy_name,
            # 2026-10-01：策略参数参与「策略」维度判定（原实现不记录它，
            # 同一策略只改参数的两次运行会被判「所有维度相同」）
            strategy_params=dict(getattr(self._store, 'strategy_params', {}) or {}),
            target_cards=target_specs_for_fp,
            initial_resources=initial_resources,
            stop_condition=_stop_summary,   # P79：条件树渲染的规范化摘要（原为硬编码）
            seed_start=seed_start,
            seed_end=seed_start + aggregate_count - 1 if aggregate_count > 0 else seed_start,
            num_simulations=aggregate_count,
            pool_ids=pool_ids,
            created_at=datetime.now().isoformat(),
        )

        # GDRContext 序列化——使用 to_dict() 方法
        gdr_dict = gdr_context.to_dict() if hasattr(gdr_context, 'to_dict') else (
            gdr_context.__dict__ if hasattr(gdr_context, '__dict__') else gdr_context
        )

        dataset = StoredDataset(
            name=auto_name,
            fingerprint=fingerprint,
            created_at=fingerprint.created_at,
            strategy_name=strategy_name,
            strategy_key=strategy_name,
            num_simulations=fingerprint.num_simulations,
            aggregate_data=aggregate_data,
            target_specs=target_specs_for_fp,
            target_ids=list(target_ids),
            ssr_ids=list(ssr_ids),
            gdr_context=gdr_dict,
            pool_end_times=dict(pool_end_times) if pool_end_times else {},
            draw_sequences=draw_sequences,
            heatmap_data=heatmap_data,
            cumulative_snapshots=cumulative_snapshots,
            transition_flags=transition_flags,
            no_draw_resource=no_draw_resource,
            no_draw_resources=no_draw_resources,
            no_draw_pool_resources=no_draw_pool_resources,
            pool_types=pool_types,
            initial_resources=initial_resources,
        )
        actual_name = self.result_store.add(auto_name, dataset)
        self.result_store.set_current(actual_name)

        # 自动加载到分析面板，确保状态栏与面板数据一致
        self._load_dataset_for_analysis(actual_name)

        self.tabs.setCurrentIndex(2)
        self.status_bar.showMessage(f"模拟完成，共 {len(aggregate_data)} 次模拟，已存入: {actual_name}")

    def charts_ready(self) -> bool:
        """全部 `ChartWebView` 是否就绪（P83 §3.11 第 8 段「图表可用」）。

        **本窗口自身不持有任何 `ChartWebView`**——它持有的是面板（`self.result_store`
        与十次 `addTab`），10 个图表实例分落在 6 个面板文件里。故聚合只能对面板求
        与，且必须逐面板问，不能在本类里枚举图表控件（P83 §3.11 第 8 段的采集纪律
        第 1 条：一个按「MainWindow 持有 10 个 ChartWebView」实现的聚合入口，交出
        的是恒 False 或 AttributeError）。

        只读查询，不改任何既有行为。调用方**不得以某次取到 True 当完成判据**——
        面板内的 `ChartWebView.closeEvent` 会把就绪状态置回 False。
        """
        panels = (self.analysis_panel, self.comparison_analysis_panel,
                  self.plan_search_panel, self.process_analysis_panel,
                  self.retreat_panel, self.worst_impact_panel)
        return all(panel.charts_ready() for panel in panels)

    def _load_dataset_for_analysis(self, name: str):
        """从 ResultStore 加载数据集到所有分析面板"""
        ds = self.result_store.get(name)
        if ds is None:
            self.status_bar.showMessage(f"数据集 '{name}' 不存在")
            return

        self.result_store.set_current(name)

        # 重建 GDRContext
        gdr_context = None
        if ds.gdr_context:
            from gacha_simulator.core.gdr import GDRContext
            try:
                gdr_context = GDRContext.from_dict(ds.gdr_context)
            except Exception:
                pass

        # 分发给各面板
        self.simulation_results = ds.aggregate_data

        self.analysis_panel.update_results(
            ds.aggregate_data,
            draw_sequences=ds.draw_sequences,
            heatmap_data=ds.heatmap_data,
            cumulative_snapshots=ds.cumulative_snapshots,
            transition_flags=ds.transition_flags,
            target_ids=set(ds.target_ids),
            ssr_ids=set(ds.ssr_ids),
            gdr_context=gdr_context,
            pool_end_times=ds.pool_end_times,
            no_draw_resource=ds.no_draw_resource,
            no_draw_resources=getattr(ds, 'no_draw_resources', {}),
            no_draw_pool_resources=ds.no_draw_pool_resources,
        )

        self.worst_impact_panel.set_simulation_results(ds.aggregate_data, ds.target_specs)
        self.worst_impact_panel._load_last_pool_config()

        self.retreat_panel.set_simulation_results(
            ds.aggregate_data, ds.target_specs,
            no_draw_resource=ds.no_draw_resource,
            no_draw_resources=getattr(ds, 'no_draw_resources', {}),
            no_draw_pool_resources=ds.no_draw_pool_resources,
        )

        self.process_analysis_panel.update_results(
            ds.aggregate_data,
            target_ids=set(ds.target_ids),
            ssr_ids=set(ds.ssr_ids),
            gdr_context=gdr_context,
            target_specs=ds.target_specs,
            pool_end_times=ds.pool_end_times,
            initial_resources=ds.initial_resources,
            cumulative_snapshots=ds.cumulative_snapshots,
            pool_types=ds.pool_types,
        )

        self.status_bar.showMessage(f"已加载数据集: {name} ({ds.num_simulations} 次模拟)")

    def _on_current_dataset_changed(self, name: str):
        """ResultStore.current_changed → 更新状态栏永久标签"""
        assert QThread.currentThread() == QApplication.instance().thread(), \
            "_on_current_dataset_changed must run on main thread"
        if name:
            ds = self.result_store.get(name)
            if ds:
                self._current_dataset_label.setText(
                    f"当前数据集: {name} ({ds.num_simulations}次)"
                )
            else:
                self._current_dataset_label.setText(f"当前数据集: {name}")
        else:
            self._current_dataset_label.setText("当前数据集: —")

    def _on_compare_datasets(self, names: list):
        """从数据管理面板跳转到比较分析面板"""
        for i in range(self.tabs.count()):
            if self.tabs.tabText(i) == "比较分析":
                self.tabs.setCurrentIndex(i)
                break
        self.comparison_analysis_panel.set_datasets(names)
        self.status_bar.showMessage(f"正在比较 {len(names)} 个数据集")


    def _open_plugin_manager(self):
        """打开插件管理对话框（模态）。"""
        from gacha_simulator.gui.plugin_manager_panel import PluginManagerDialog
        dlg = PluginManagerDialog(self)
        dlg.finished.connect(self._on_plugin_manager_closed)
        dlg.exec()

    def _on_plugin_manager_closed(self, has_changes: bool):
        """插件管理对话框关闭后——若有变更，保存 TOML 以持久化禁用状态。"""
        if has_changes and self._store:
            from gacha_simulator.paths import get_config_dir
            import os
            path = os.path.join(get_config_dir(), 'config.toml')
            from gacha_simulator.core.config_toml import save_toml
            save_toml(self._store, path)

    def show_about(self):
        from .about_dialog import AboutDialog
        dialog = AboutDialog(self)
        dialog.exec()

    def _request_restart(self):
        """Ps03：Ctrl+R 触发重启（防抖——重启中忽略后续触发）。"""
        if self._restarting:
            return
        self._restarting = True
        self.restart_requested.emit()

    def cancel_restart(self):
        """Ps03：取消重启（main.py 重启失败路径调用，复位防抖标记）。"""
        self._restarting = False

    def closeEvent(self, event):
        if self._restarting:
            # Ps03：重启路径跳过「确定要退出吗」确认框（一键重启）
            event.accept()
            return
        reply = QMessageBox.question(
            self, "确认退出",
            "确定要退出吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            event.accept()
        else:
            event.ignore()


def main():
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtGui import QIcon
    app = QApplication(sys.argv)
    from .wheel_blocker import GlobalWheelBlocker
    app.installEventFilter(GlobalWheelBlocker(app))
    app.setStyle('Fusion')
    app.setApplicationName("GachaStat")
    app.setOrganizationName("GachaStat")
    app.setApplicationVersion("1.9.0")
    if os.path.exists(_ICON_PATH):
        app.setWindowIcon(QIcon(_ICON_PATH))
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
