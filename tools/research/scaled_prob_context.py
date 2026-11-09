"""概率参数的多值背景与概念缩放。

运行：
    python tools/research/scaled_prob_context.py

本脚本只读内置参数表，不修改任何文件。
"""

from __future__ import annotations

import sys

from formal_context import Context, all_concepts

MODELS: dict[str, dict[str, object]] = {
    "GenshinChar": {"base_rate": 0.6, "comprehensive_rate": 1.6, "up_rate": 50},
    "GenshinWeapon": {"base_rate": 0.7, "comprehensive_rate": 1.85, "up_rate": 75},
    "HSR": {"base_rate": 0.6, "comprehensive_rate": 1.6, "up_rate": 50},
    "Arknights": {"base_rate": 2.0, "comprehensive_rate": None, "up_rate": None},
    "Uma": {"base_rate": 0.75, "comprehensive_rate": None, "up_rate": None},
    "GBF": {"base_rate": None, "comprehensive_rate": None, "up_rate": None},
}

SCALES: dict[str, list[tuple[str, object]]] = {
    "base_rate": [
        ("base_le0_7", lambda v: v is not None and v <= 0.7),
        ("base_0_71_1", lambda v: v is not None and 0.71 <= v <= 1.0),
        ("base_gt1", lambda v: v is not None and v > 1.0),
        ("base_unknown", lambda v: v is None),
    ],
    "comprehensive_rate": [
        ("comp_le1_6", lambda v: v is not None and v <= 1.6),
        ("comp_1_61_2", lambda v: v is not None and 1.61 <= v <= 2.0),
        ("comp_gt2", lambda v: v is not None and v > 2.0),
        ("comp_unknown", lambda v: v is None),
    ],
    "up_rate": [
        ("up_50", lambda v: v == 50),
        ("up_75", lambda v: v == 75),
        ("up_unknown", lambda v: v is None),
    ],
}


def build_prob_context() -> Context:
    attributes = tuple(
        name for scales in SCALES.values() for name, _ in scales
    )
    incidence: dict[str, frozenset[str]] = {}
    for model, params in MODELS.items():
        row: set[str] = set()
        for param, scales in SCALES.items():
            value = params[param]
            for name, predicate in scales:
                if predicate(value):
                    row.add(name)
        incidence[model] = frozenset(row)
    return Context(
        name="realprob",
        objects=tuple(MODELS),
        attributes=attributes,
        incidence=incidence,
    )


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ctx = build_prob_context()
    concepts = all_concepts(ctx)
    print(
        f"context={ctx.name} models={len(ctx.objects)} "
        f"attributes={len(ctx.attributes)} concepts={len(concepts)}"
    )
    for i, (a, b) in enumerate(concepts, start=1):
        print(f"C{i:02d} extent={sorted(a)} intent={sorted(b)}")


if __name__ == "__main__":
    main()
