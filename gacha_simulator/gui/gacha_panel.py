#!/usr/bin/env python3
"""抽卡面板 - 批量模拟"""

import copy
import traceback
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QLabel,
    QProgressBar, QTextEdit, QGroupBox, QFormLayout, QSpinBox,
    QTableWidget, QTableWidgetItem, QHeaderView
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont

from .slot_guard import guarded_slot

import sys
import os
_parent = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _parent not in sys.path:
    sys.path.insert(0, _parent)




class SimulationThread(QThread):
    progress = pyqtSignal(int, int)
    finished = pyqtSignal(object)
    error = pyqtSignal(str)
    status_update = pyqtSignal(str)

    def __init__(self, config_store, simulation_count=1000, max_workers=4, seed=42, parent=None):
        super().__init__(parent)
        self.config_store = config_store
        self.simulation_count = simulation_count
        self.max_workers = max_workers
        self.seed = seed

    def run(self):
        try:
            from gacha_simulator.service.batch_simulator import SimulationEnvBuilder

            config_store = self.config_store
            N = self.simulation_count
            max_workers = self.max_workers
            seed = self.seed

            # 1.5 进度条即时反馈：构建环境前发出状态信号
            self.progress.emit(0, N)
            self.status_update.emit("正在构建模拟环境…")

            env = SimulationEnvBuilder.from_config_store(config_store)

            target_ids = env.target_ids
            ssr_ids = env.ssr_ids
            self._target_ids = target_ids
            self._ssr_ids = ssr_ids
            self._pool_end_times = env.pool_end_times
            self._gdr_context = env.gdr_context

            import numpy as np
            from gacha_simulator.service.batch_simulator import run_batch_parallel

            target_specs = {tc.card_id: tc.quantity for tc in config_store.target_cards}
            n_heatmap_bins = max(20, min(100, int(N ** 0.5)))
            env.n_heatmap_bins = n_heatmap_bins  # 传递给 worker extractor

            # P0: 不再通过 collector 在主进程冗余累积——worker 内已并行提取
            env.return_compact = False

            strategy_key = config_store.strategy_key

            self.status_update.emit(f"正在启动 {max_workers} 个工作进程…")

            # P1: 进度信号批处理，每 ~N/50 次 emit 一次，减少 Qt 事件循环压力
            _batch_counter = 0
            _batch_interval = max(1, N // 50)

            def _batched_progress(done, total):
                nonlocal _batch_counter
                _batch_counter += 1
                if _batch_counter % _batch_interval == 0 or done >= total:
                    self.progress.emit(done, total)

            batch_result = run_batch_parallel(
                env=env,
                target_specs=target_specs,
                initial_resources=env.initial_resources,
                num_simulations=N,
                max_workers=max_workers,
                seed=seed,
                progress_callback=_batched_progress,
                strategy_key=strategy_key,
                strategy_params=config_store.strategy_params,
            )

            self.status_update.emit("正在计算基线…")

            no_draw_resource = None
            no_draw_resources = {}
            no_draw_pool_resources = {}
            try:
                # P79：基线不继承用户停止条件——no_draw 策略全程只返回等待，
                # fixed_action_count 一类条件会把基线截断、final_resources 偏低，
                # 「不抽卡资源基线」这一对比基准失真且无提示。用 env 的副本置空，
                # 不改 run_batch_parallel 的统一入口签名；基线仍由硬边界收口。
                _baseline_env = copy.deepcopy(env)
                _baseline_env.stop_condition = None
                no_draw_results = run_batch_parallel(
                    env=_baseline_env,
                    target_specs=target_specs,
                    initial_resources=env.initial_resources,
                    num_simulations=1,
                    max_workers=1,
                    seed=seed,
                    strategy_key='no_draw',
                )
                if no_draw_results and no_draw_results[0]:
                    no_draw_resources = no_draw_results[0].get('final_resources', {})
                    no_draw_resource = no_draw_resources.get('draw_resource', None)
                    # P61（Ph7 / AUDIT-BREAK-6）：字段已改 banner_end_resources（Ph2），
                    # 键为 banner_id——旧 pool_end_* .get 静默拿空 dict
                    no_draw_pool_resources = no_draw_results[0].get('banner_end_resources', {})
            except Exception:
                pass

            # 使用 worker 内提取结果（并行路径）
            ext = getattr(batch_result, 'extraction', None)
            if ext is not None:
                heatmap_bins = {
                    'achievement': np.linspace(0, 1.05, n_heatmap_bins + 1),
                    'resource': np.linspace(0, max(env.initial_resources.get('draw_resource', 0), 1.0) * 2,
                                             n_heatmap_bins + 1),
                }
                result_bundle = {
                    'aggregate_data': ext.get('aggregates', []),
                    'draw_sequences': ext.get('kept_sequences', []),
                    'heatmap_data': {
                        'data': {
                            'achievement': ext.get('heatmap_ach', {}),
                            'resource': ext.get('heatmap_res', {}),
                        },
                        'bins': heatmap_bins,
                    },
                    'cumulative_snapshots': ext.get('cumulative_snapshots', {}),
                    'transition_flags': ext.get('transition_flags', []),
                    'target_ids': target_ids,
                    'ssr_ids': ssr_ids,
                    'gdr_context': env.gdr_context,
                    'pool_end_times': env.pool_end_times,
                    'target_specs': target_specs,
                    'n_results': ext.get('n_results', 0),
                    'n_requested': N,
                    # 核心层告警（失败原因与条数 / 零进度兜底 / 迭代预算耗尽 / 路径降级）。
                    # **两个分支都要带**：下面 ext 为 None 的兜底分支漏了就静默丢，而那
                    # 正是「核心层整体失败」时唯一会走的分支。
                    'warnings': list(getattr(batch_result, 'warnings', []) or []),
                    'no_draw_resource': no_draw_resource,
                    'no_draw_resources': no_draw_resources,
                    'no_draw_pool_resources': no_draw_pool_resources,
                }
            else:
                # extraction 不可用（极少情况，例如单进程且无 extractor）
                result_bundle = {
                    'aggregate_data': [],
                    'draw_sequences': [],
                    'heatmap_data': {'data': {}, 'bins': {}},
                    'cumulative_snapshots': {},
                    'transition_flags': [],
                    'target_ids': target_ids,
                    'ssr_ids': ssr_ids,
                    'gdr_context': env.gdr_context,
                    'pool_end_times': env.pool_end_times,
                    'target_specs': target_specs,
                    'n_results': 0,
                    'n_requested': N,
                    'warnings': list(getattr(batch_result, 'warnings', []) or []),
                    'no_draw_resource': no_draw_resource,
                    'no_draw_resources': no_draw_resources,
                    'no_draw_pool_resources': no_draw_pool_resources,
                }

            self.finished.emit(result_bundle)

        except Exception:
            self.error.emit(traceback.format_exc())


class GachaPanel(QWidget):

    simulation_finished = pyqtSignal(object)
    status_update = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.simulation_thread = None
        self.result_bundle = None
        self.target_ids = set()
        self.target_specs = {}
        self.ssr_ids = set()
        self.gdr_context = None
        self.pool_end_times = {}
        self._config_panel = None
        self._setup_ui()

    def set_config_panel(self, config_panel):
        self._config_panel = config_panel

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        param_group = QGroupBox("模拟参数")
        param_layout = QFormLayout(param_group)

        self.sim_count = QSpinBox()
        self.sim_count.setRange(10, 100000)
        self.sim_count.setValue(1000)
        self.sim_count.setSingleStep(10)
        param_layout.addRow("模拟次数:", self.sim_count)

        self.max_workers = QSpinBox()
        self.max_workers.setRange(1, os.cpu_count() or 16)
        self.max_workers.setValue(max(1, (os.cpu_count() or 8) - 2))
        cpu_count = os.cpu_count() or 16
        param_layout.addRow("并行进程数:", self.max_workers)
        cpu_label = QLabel(f"(本机 {cpu_count} 核心)")
        cpu_label.setStyleSheet("color: #888; font-size: 11px;")
        param_layout.addRow("", cpu_label)

        self.seed = QSpinBox()
        self.seed.setRange(-1, 999999)
        self.seed.setValue(42)
        param_layout.addRow("随机种子(-1=随机):", self.seed)

        layout.addWidget(param_group)

        info_group = QGroupBox("模拟信息")
        info_layout = QFormLayout(info_group)

        self.status_label = QLabel("就绪")
        info_layout.addRow("状态:", self.status_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFormat('%p%')
        self.progress_bar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.progress_bar.setValue(0)
        self.progress_bar.setRange(0, 100)
        info_layout.addRow("进度:", self.progress_bar)

        layout.addWidget(info_group)

        self.run_btn = QPushButton("开始批量模拟")
        self.run_btn.clicked.connect(self.start_simulation)
        layout.addWidget(self.run_btn)

        log_group = QGroupBox("模拟日志")
        log_layout = QVBoxLayout(log_group)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMinimumHeight(150)
        self.log_text.setFont(QFont("Monospace", 9))
        log_layout.addWidget(self.log_text)

        layout.addWidget(log_group)

        results_group = QGroupBox("快速结果预览")
        results_layout = QVBoxLayout(results_group)

        self.results_table = QTableWidget()
        self.results_table.setColumnCount(3)
        self.results_table.setHorizontalHeaderLabels(["指标", "均值", "中位数"])
        self.results_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.results_table.setRowCount(5)

        # 达成率的列名取自注册表（Q6，2026-10-01）：与 _calculate_quick_stats 的算式
        # 同源。**不硬编码**——E3「同一个量在两处两个名字」正是硬编码造出来的。
        from gacha_simulator.core.gdr import UNIFIED_GDR_REGISTRY
        _ach_name = UNIFIED_GDR_REGISTRY['target_achievement'].display_name

        for i, label in enumerate(["总抽卡数", "SSR数量", f"{_ach_name}(%)", "保底触发次数", "模拟时长(天)"]):
            self.results_table.setItem(i, 0, QTableWidgetItem(label))
            self.results_table.setItem(i, 1, QTableWidgetItem("-"))
            self.results_table.setItem(i, 2, QTableWidgetItem("-"))

        results_layout.addWidget(self.results_table)
        layout.addWidget(results_group)

        layout.addStretch()

    def start_simulation(self):
        config_panel = self._config_panel
        if not config_panel:
            self._log("错误: 无法获取配置面板")
            return

        # P61（2026-08-04 保存校验覆盖模拟启动路径，D-3）：重复 Banner id / Pool id /
        # 空 cost 会致引擎 PityEngine 全限定键撞车（保底串池）或静默写错，开始模拟前拦截
        errors = config_panel.validate_banners()
        if errors:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.warning(
                self, "配置校验失败",
                "以下问题需修正后才能开始模拟：\n\n"
                + '\n'.join(f"  · {e}" for e in errors))
            return

        config_panel.apply_to_store()
        config_store = config_panel.get_store()
        if config_store is None:
            self._log("错误: 配置存储为空")
            return

        if not config_store.initial_resources:
            self._log("⚠️ 警告: initial_resources 为空——模拟将无法抽卡！")
        for p in config_store.pools:
            if not p.distribution:
                self._log(f"⚠️ 警告: 池子 {p.pool_id} 分布为空——无法出卡！")

        sim_count = self.sim_count.value()
        max_workers = self.max_workers.value()
        seed = self.seed.value()
        self._last_seed = seed

        config_store.simulation_count = sim_count
        config_store.max_workers = max_workers
        config_store.seed = seed

        self.status_label.setText("运行中...")
        self.run_btn.setEnabled(False)
        self.progress_bar.setValue(0)

        self._log(f"开始模拟: {sim_count} 次")
        self._log(f"并行进程: {max_workers}")

        if self.simulation_thread is not None and self.simulation_thread.isRunning():
            self.simulation_thread.terminate()
            self.simulation_thread.wait(3000)

        self.simulation_thread = SimulationThread(
            config_store,
            simulation_count=sim_count,
            max_workers=max_workers,
            seed=seed,
        )
        self.simulation_thread.finished.connect(self.on_simulation_finished)
        self.simulation_thread.error.connect(self.on_simulation_error)
        self.simulation_thread.progress.connect(self.on_simulation_progress)
        self.simulation_thread.status_update.connect(self.status_update)
        self.simulation_thread.start()

    @guarded_slot
    def on_simulation_finished(self, result_bundle):
        self.result_bundle = result_bundle
        if isinstance(result_bundle, dict):
            self.target_ids = result_bundle.get('target_ids', set())
            # 达成率需要 quantity（注册表定义按份数加权），故一并取规格
            self.target_specs = result_bundle.get('target_specs', {}) or {}
            self.ssr_ids = result_bundle.get('ssr_ids', set())
            self.gdr_context = result_bundle.get('gdr_context', None)
            self.pool_end_times = result_bundle.get('pool_end_times', {})
            aggregate_data = result_bundle.get('aggregate_data', [])
            n_results = len(aggregate_data)
        else:
            self.target_ids = getattr(self.simulation_thread, '_target_ids', set())
            self.ssr_ids = getattr(self.simulation_thread, '_ssr_ids', set())
            self.gdr_context = getattr(self.simulation_thread, '_gdr_context', None)
            self.pool_end_times = getattr(self.simulation_thread, '_pool_end_times', {})
            aggregate_data = result_bundle
            n_results = len(result_bundle)

        self.status_label.setText("完成")
        self.run_btn.setEnabled(True)
        self.progress_bar.setValue(100)

        self._log(f"模拟完成，共 {n_results} 次")

        if isinstance(result_bundle, dict):
            # 核心层的告警原样呈现。原实现在此处自行数一遍
            # `n_requested - n_results` 并附一句推测（「可能是配置错误或资源不足」）；
            # 现在核心层的计数是权威值（return_compact=False 形态下两者可证等价：
            # worker 失败 ⟺ ext_pkt 为 None ⟺ 不入 packets，故 n_results 恒等于
            # 请求数减失败数）且带**失败原因**，故改为直接呈现结论，不再自行推测。
            for _w in (result_bundle.get('warnings') or []):
                self._log(f"⚠️ {_w}")

        self._calculate_quick_stats(aggregate_data)

        self.simulation_finished.emit(result_bundle)
        # 此处**不再**补发 status_update：`simulation_finished` 是同线程直连信号，
        # MainWindow.on_simulation_finished 已在上面这次 emit 中同步写入
        # 「模拟完成，共 N 次模拟，已存入: <数据集名>」（main_window.py:508）。
        # 再补发一条不含数据集名的更笼统消息，会被 status_bar.showMessage 立即
        # 覆盖，用户于是看不到结果已自动入库、也不知道存成了什么名字。

    def on_simulation_error(self, error_msg):
        self.status_label.setText("错误")
        self.run_btn.setEnabled(True)
        self._log(f"错误: {error_msg}")

    def on_simulation_progress(self, done, total):
        pct = int(done / total * 100) if total > 0 else 0
        self.progress_bar.setValue(pct)
        self.status_label.setText(f"运行中... {done}/{total} ({pct}%)")

    def _calculate_quick_stats(self, results):
        import numpy as np

        # Q6（2026-10-01 裁决）：达成率口径统一为注册表的 target_achievement
        # （显示名「简单目标达成率」，列名在 _setup_ui 里取同一个来源）。
        # 原实现自搓 ``Σcount / 目标卡种类数``，与注册表的
        # ``Σmin(count_i, qty_i) / Σqty_i`` 是两个不同的量：前者不封顶（某张卡
        # quantity=3 抽满即显示 200%，超抽到 5 显示 300%），后者封顶 100%。
        # 注册表是本项目 GDR 的中央定义，快统计不应另立第三个算式。
        # 未配目标卡时 target_specs 为空，GDR 未定义；显示为 NaN。
        from gacha_simulator.core.gdr import compute_gdr_result_from_compact
        _ach = compute_gdr_result_from_compact

        total_draws = []
        ssr_counts = []
        target_rates = []
        pity_counts = []
        sim_durations = []

        ssr_ids = self.ssr_ids
        target_specs = self.target_specs

        for h in results:
            if isinstance(h, dict):
                total_draws.append(h.get('total_draws', 0))
                cc = h.get('card_counts', {})
                ssr_count = sum(cc.get(sid, 0) for sid in ssr_ids)
                ssr_counts.append(ssr_count)
                _gdr = _ach(h, target_specs, 'target_achievement')
                target_rates.append(
                    _gdr.value * 100 if _gdr.defined else float('nan'))
                pity_counts.append(h.get('pity_triggers', 0))
                final_time = h.get('final_time', 0)
                sim_durations.append(final_time / 86400.0)

        if not total_draws:
            for row in range(5):
                for col in [1, 2]:
                    self.results_table.setItem(row, col, QTableWidgetItem("-"))
            return

        self.results_table.setItem(0, 1, QTableWidgetItem(f"{np.mean(total_draws):.1f}"))
        self.results_table.setItem(0, 2, QTableWidgetItem(f"{np.median(total_draws):.1f}"))

        self.results_table.setItem(1, 1, QTableWidgetItem(f"{np.mean(ssr_counts):.2f}"))
        self.results_table.setItem(1, 2, QTableWidgetItem(f"{np.median(ssr_counts):.1f}"))

        self.results_table.setItem(2, 1, QTableWidgetItem(f"{np.mean(target_rates):.2f}"))
        self.results_table.setItem(2, 2, QTableWidgetItem(f"{np.median(target_rates):.2f}"))

        self.results_table.setItem(3, 1, QTableWidgetItem(f"{np.mean(pity_counts):.2f}"))
        self.results_table.setItem(3, 2, QTableWidgetItem(f"{np.median(pity_counts):.1f}"))

        self.results_table.setItem(4, 1, QTableWidgetItem(f"{np.mean(sim_durations):.1f}"))
        self.results_table.setItem(4, 2, QTableWidgetItem(f"{np.median(sim_durations):.1f}"))

    def _log(self, message):
        self.log_text.append(message)

    def get_results(self):
        return self.result_bundle
