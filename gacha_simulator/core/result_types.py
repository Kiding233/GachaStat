from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


_RESULT_VERSION = 3  # P79（阶段 3）：新增 iterations / warnings 字段——2→3 反映序列化格式演进
# （1→2 为 P58 新增 bonus_events）


@dataclass
class CompactResult:
    draw_card_ids: List[str] = field(default_factory=list)
    draw_pool_ids: List[str] = field(default_factory=list)
    draw_times: List[float] = field(default_factory=list)
    draw_pity: List[bool] = field(default_factory=list)
    draw_pity_names: List[Optional[str]] = field(default_factory=list)
    draw_pity_counter_max: List[int] = field(default_factory=list)
    draw_resources_consumed: List[Dict[str, float]] = field(default_factory=list)
    draw_resources_gained: List[Dict[str, float]] = field(default_factory=list)
    wait_durations: List[float] = field(default_factory=list)
    total_consumed: Dict[str, float] = field(default_factory=dict)
    total_gained: Dict[str, float] = field(default_factory=dict)
    card_counts: Dict[str, int] = field(default_factory=dict)
    # 2026-10-28（D 面 S2）：初始持有（含 initial_count）。GDR 的目标类指标口径是
    # 「最终持有总数」，只读 card_counts 会漏掉初始持有（初始已满足的目标显示 0%）。
    initial_counts: Dict[str, int] = field(default_factory=dict)
    pool_draw_counts: Dict[str, int] = field(default_factory=dict)
    pool_card_counts: Dict[str, Dict[str, int]] = field(default_factory=dict)
    pool_pity_counts: Dict[str, int] = field(default_factory=dict)
    total_draws: int = 0
    total_waits: int = 0
    pity_triggers: int = 0
    # P79（阶段 3）：循环实际迭代数。8.1 断言 1 与 8.4 性能闸门的观测载体——
    # total_draws / total_waits 在 affordability 空转轮完全不增长，不能替代。
    # （P81 2026-09-17：原「写入点须在紧凑分支内」的约束随逐抽明细路径删除而作废）
    iterations: int = 0
    # P79（阶段 3）：运行期告警（零进度兜底触发、迭代预算耗尽）。取「结果字段」
    # 而非日志：_run_single 是 Pool worker 入口，子进程 logging 无回传机制；
    # GUI / pythonw 下 stderr 可能为 None。
    warnings: List[str] = field(default_factory=list)
    final_resources: Dict[str, float] = field(default_factory=dict)
    final_time: float = 0.0
    final_pity_state: Dict[str, Any] = field(default_factory=dict)
    banner_end_resources: Dict[str, Dict[str, float]] = field(default_factory=dict)      # ← P61（Ph2）：键为 banner_id
    banner_end_pity_states: Dict[str, Dict[str, Any]] = field(default_factory=dict)      # ← P61（Ph2）
    bonus_events: List[Dict[str, Any]] = field(default_factory=list)                     # ← P58（M5-serial）：milestone 赠礼归因事件
    pool_types: Dict[str, str] = field(default_factory=dict)
    strategy_name: str = ''
    strategy_key: str = ''                 # P69 ISSUE-002：策略注册 key（如 'smart'），与类名 strategy_name 互补
    result_version: int = _RESULT_VERSION
    generated_at: float = 0.0

    def get(self, key: str, default: Any = None) -> Any:
        if hasattr(self, key):
            return getattr(self, key)
        return default

    def __getitem__(self, key: str) -> Any:
        return getattr(self, key)

    def __contains__(self, key: str) -> bool:
        return hasattr(self, key) and not key.startswith('_')

    def to_dict(self) -> Dict[str, Any]:
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> CompactResult:
        known = {f.name for f in dataclasses.fields(cls)}
        filtered = {k: v for k, v in d.items() if k in known}
        return cls(**filtered)
