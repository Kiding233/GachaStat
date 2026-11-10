"""从代码读注册表与解析器，核对理论文档的能力表。

运行：
    python tools/research/code_family_snapshot.py

本脚本只读代码，不修改任何文件。任何一项与预期不符就退出非零。

核对三类东西：
1. 四个注册表的条目数；
2. 配置解析器的构造入口是否存在；
3. 随包配置里是否出现了现实游戏的名字。

第 3 项用来支撑“仓库里没有现实游戏配置”这条断言。
"""

# ruff: noqa: E402

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from gacha_simulator.core import config_toml
from gacha_simulator.core.gdr import UNIFIED_GDR_REGISTRY
from gacha_simulator.core.pity import BEHAVIOR_REGISTRY
from gacha_simulator.core.stop_condition import STOP_CONDITION_REGISTRY
from gacha_simulator.core.strategy import STRATEGY_REGISTRY

EXPECTED_COUNTS = {
    "pity": 13,
    "gdr": 21,
    "strategy": 8,
    "stop": 7,
}

EXPECTED_PITY_KEYS = {
    "hard",
    "hard_exclude_owned_any",
    "hard_exclude_owned_skip",
    "rotating",
    "rotating_cr",
    "rotating_cr_soft",
    "rotating_inverse",
    "rotating_soft",
    "soft_additive",
    "soft_interval",
    "soft_step",
    "targeted",
    "targeted_soft",
}

REQUIRED_BUILDERS = (
    "_build_banners",
    "_build_milestone",
    "_build_resource_lifecycle",
    "_build_select_voucher",
)

REQUIRED_MODULES = (
    "core/milestone.py",
    "core/overflow.py",
    "core/resource_lifecycle.py",
)

REQUIRED_CONFIG_KEYS = (
    "banner.lifecycle",
    "banner.pool",
    "select_voucher",
)

GAME_MARKERS = (
    "genshin",
    "arknights",
    "honkai",
    "starrail",
    "umamusume",
    "granblue",
)

CONFIG_PATH = ROOT / "gacha_simulator" / "config" / "config.toml"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    failures: list[str] = []

    actual = {
        "pity": len(BEHAVIOR_REGISTRY),
        "gdr": len(UNIFIED_GDR_REGISTRY),
        "strategy": len(STRATEGY_REGISTRY),
        "stop": len(STOP_CONDITION_REGISTRY),
    }
    for name, expected in EXPECTED_COUNTS.items():
        got = actual[name]
        status = "ok" if got == expected else "MISMATCH"
        print(f"registry {name}: {got} (expected {expected}) {status}")
        if got != expected:
            failures.append(f"registry {name}: {got} != {expected}")

    pity_keys = set(BEHAVIOR_REGISTRY)
    missing = EXPECTED_PITY_KEYS - pity_keys
    extra = pity_keys - EXPECTED_PITY_KEYS
    print(f"pity keys: {len(pity_keys)}")
    if missing:
        failures.append(f"pity keys missing: {sorted(missing)}")
    if extra:
        failures.append(f"pity keys extra: {sorted(extra)}")

    for builder in REQUIRED_BUILDERS:
        present = hasattr(config_toml, builder)
        print(f"builder {builder}: {'ok' if present else 'MISSING'}")
        if not present:
            failures.append(f"builder missing: {builder}")

    for relative in REQUIRED_MODULES:
        present = (ROOT / "gacha_simulator" / relative).exists()
        print(f"module {relative}: {'ok' if present else 'MISSING'}")
        if not present:
            failures.append(f"module missing: {relative}")

    parser_text = (
        ROOT / "gacha_simulator" / "core" / "config_toml.py"
    ).read_text(encoding="utf-8")
    for key in REQUIRED_CONFIG_KEYS:
        present = key in parser_text
        print(f"config key {key}: {'ok' if present else 'MISSING'}")
        if not present:
            failures.append(f"config key missing: {key}")

    text = CONFIG_PATH.read_text(encoding="utf-8").lower()
    found = [marker for marker in GAME_MARKERS if marker in text]
    print(f"shipped config: {CONFIG_PATH.name}")
    if found:
        print(f"  real game markers found: {found}")
        failures.append(f"shipped config mentions real games: {found}")
    else:
        print("  no real game markers: ok")

    if failures:
        print("\nFAIL")
        for failure in failures:
            print("  " + failure)
        return 1
    print("\nall checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
