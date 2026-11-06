"""代码描述层试验：检查 dataclass 字段能否进入描述子。

运行：
    python tools/research/cdl_pilot.py

本脚本只读生产代码，不修改任何文件。
它不是正式测试；它是描述层 schema 的试验探针。
"""

# ruff: noqa: E402

from __future__ import annotations

import sys
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any, Dict, List

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from gacha_simulator.core.result_types import CompactResult
from gacha_simulator.core.state import GachaState


GACHA_STATE_FIELDS = [
    'resources',
    'acquired',
    'acquired_by_path',
    'real_time',
    'total_actions',
    'extra_state',
    'initial_counts',
]

COMPACT_SEMANTIC_FIELDS = [
    'draw_card_ids',
    'draw_pool_ids',
    'draw_times',
    'draw_pity',
    'draw_pity_names',
    'draw_pity_counter_max',
    'draw_resources_consumed',
    'draw_resources_gained',
    'wait_durations',
    'total_consumed',
    'total_gained',
    'card_counts',
    'initial_counts',
    'pool_draw_counts',
    'pool_card_counts',
    'pool_pity_counts',
    'total_draws',
    'total_waits',
    'pity_triggers',
    'iterations',
    'final_resources',
    'final_time',
    'final_pity_state',
    'banner_end_resources',
    'banner_end_pity_states',
    'bonus_events',
]

COMPACT_METADATA_FIELDS = [
    'warnings',
    'pool_types',
    'strategy_name',
    'strategy_key',
    'result_version',
    'generated_at',
]


@dataclass
class ResumeState:
    """O26 §8.4 / O27 提议的续跑状态；代码尚未落地，这里只做 schema 试验。"""

    state: GachaState
    pity_state: Dict[str, Any]
    banner_state: Dict[str, Dict]
    stats: Dict[str, Any]
    milestone: Dict[str, Any]
    settled_expiries: List[str]
    rng_state: Any
    schema_version: int


RESUME_FIELDS = [
    'state',
    'pity_state',
    'banner_state',
    'stats',
    'milestone',
    'settled_expiries',
    'rng_state',
    'schema_version',
]


def check_fields(name: str, cls: type, expected: List[str]) -> None:
    actual = [f.name for f in fields(cls)]
    missing = [f for f in actual if f not in expected]
    extra = [f for f in expected if f not in actual]
    print(f'[{name}] actual={len(actual)} expected={len(expected)}')
    print(f'  missing_from_descriptor={missing}')
    print(f'  extra_in_descriptor={extra}')


def main() -> None:
    check_fields('GachaState', GachaState, GACHA_STATE_FIELDS)
    check_fields(
        'CompactResult',
        CompactResult,
        COMPACT_SEMANTIC_FIELDS + COMPACT_METADATA_FIELDS,
    )
    check_fields('ResumeState', ResumeState, RESUME_FIELDS)

    compact_semantic = set(COMPACT_SEMANTIC_FIELDS)
    compact_metadata = set(COMPACT_METADATA_FIELDS)
    overlap = compact_semantic & compact_metadata
    print(f'[CompactResult] semantic={len(compact_semantic)} metadata={len(compact_metadata)} overlap={sorted(overlap)}')

    print('[CompactResult] field_types:')
    for f in fields(CompactResult):
        print(f'  {f.name}: {f.type}')


if __name__ == '__main__':
    main()
