"""统一 golden 基线的 pytest 门禁。

用户 2026-11-02 裁定：golden 每次整体重固化、基线 = 当前行为；
本测试只做 verify，不自动重固化（重固化须显式跑 scripts/golden_baseline.py --freeze）。
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_golden_baseline_verify_passes():
    """全部维度配置与当前行为逐字段一致。"""
    result = subprocess.run(
        [sys.executable, str(ROOT / 'scripts' / 'golden_baseline.py'), '--verify'],
        cwd=str(ROOT), capture_output=True, text=True,
        encoding='utf-8', errors='replace',
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert '等价对照结果：PASS' in result.stdout
