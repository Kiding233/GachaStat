"""用多值背景与概念缩放构造现实模型的形式背景。

运行：
    python tools/research/scaled_real_context.py

本脚本只读内置参数表，不修改任何文件。
它演示：
1. 多值背景 (G, M, W, J)；
2. 每个参数的尺度；
3. 平铺缩放生成二值背景；
4. 概念与覆盖边。
"""

from __future__ import annotations

import sys

from formal_context import Context, all_concepts

MODELS: dict[str, dict[str, object]] = {
    "GenshinChar": {
        "pity_type": "hard_soft",
        "pity_threshold": 90,
        "soft_start": 74,
        "soft_step": 6,
        "spark_threshold": None,
        "spark_currency": "none",
        "up_guarantee": "50_50",
        "targeted_path": False,
    },
    "GenshinWeapon": {
        "pity_type": "hard",
        "pity_threshold": 80,
        "soft_start": None,
        "soft_step": 0,
        "spark_threshold": None,
        "spark_currency": "none",
        "up_guarantee": "75",
        "targeted_path": True,
    },
    "HSR": {
        "pity_type": "hard_soft",
        "pity_threshold": 90,
        "soft_start": 74,
        "soft_step": 6,
        "spark_threshold": None,
        "spark_currency": "none",
        "up_guarantee": "50_50",
        "targeted_path": False,
    },
    "Arknights": {
        "pity_type": "soft",
        "pity_threshold": None,
        "soft_start": 50,
        "soft_step": 2,
        "spark_threshold": 300,
        "spark_currency": "contract",
        "up_guarantee": "unknown",
        "targeted_path": False,
    },
    "Uma": {
        "pity_type": "none",
        "pity_threshold": None,
        "soft_start": None,
        "soft_step": 0,
        "spark_threshold": 200,
        "spark_currency": "point",
        "up_guarantee": "unknown",
        "targeted_path": False,
    },
    "GBF": {
        "pity_type": "none",
        "pity_threshold": None,
        "soft_start": None,
        "soft_step": 0,
        "spark_threshold": 300,
        "spark_currency": "token",
        "up_guarantee": "unknown",
        "targeted_path": False,
    },
}

SCALES: dict[str, list[tuple[str, object]]] = {
    "pity_type": [
        ("has_hard", lambda v: v in {"hard", "hard_soft"}),
        ("has_soft", lambda v: v in {"soft", "hard_soft"}),
    ],
    "pity_threshold": [
        ("pity_none", lambda v: v is None),
        ("pity_le50", lambda v: v is not None and v <= 50),
        ("pity_51_90", lambda v: v is not None and 51 <= v <= 90),
        ("pity_gt90", lambda v: v is not None and v > 90),
    ],
    "soft_start": [
        ("soft_none", lambda v: v is None),
        ("soft_le50", lambda v: v is not None and v <= 50),
        ("soft_51_74", lambda v: v is not None and 51 <= v <= 74),
        ("soft_gt74", lambda v: v is not None and v > 74),
    ],
    "soft_step": [
        ("step_0", lambda v: v == 0),
        ("step_le2", lambda v: 0 < v <= 2),
        ("step_gt2", lambda v: v > 2),
    ],
    "spark_threshold": [
        ("spark_none", lambda v: v is None),
        ("spark_le200", lambda v: v is not None and v <= 200),
        ("spark_201_300", lambda v: v is not None and 201 <= v <= 300),
        ("spark_gt300", lambda v: v is not None and v > 300),
    ],
    "spark_currency": [
        ("currency_none", lambda v: v == "none"),
        ("currency_contract", lambda v: v == "contract"),
        ("currency_point", lambda v: v == "point"),
        ("currency_token", lambda v: v == "token"),
    ],
    "up_guarantee": [
        ("up_50_50", lambda v: v == "50_50"),
        ("up_75", lambda v: v == "75"),
        ("up_unknown", lambda v: v == "unknown"),
    ],
    "targeted_path": [
        ("targeted_path_yes", lambda v: v is True),
    ],
}

STRUCTURAL = (
    "S1",
    "S2",
    "S3",
    "S7",
    "S10",
    "S11",
    "S12",
    "S13",
    "S14",
)


def build_scaled_context(include_structural: bool = True) -> Context:
    attributes = tuple(
        name for scales in SCALES.values() for name, _ in scales
    ) + (STRUCTURAL if include_structural else ())
    incidence: dict[str, frozenset[str]] = {}
    for model, params in MODELS.items():
        row: set[str] = set()
        for param, scales in SCALES.items():
            value = params[param]
            for name, predicate in scales:
                if predicate(value):
                    row.add(name)
        if include_structural:
            row.update(STRUCTURAL)
        incidence[model] = frozenset(row)
    return Context(
        name="realscaled" if include_structural else "realmechanism",
        objects=tuple(MODELS),
        attributes=attributes,
        incidence=incidence,
    )


def build_mechanism_context() -> Context:
    return build_scaled_context(include_structural=False)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ctx = build_scaled_context()
    concepts = all_concepts(ctx)
    print(
        f"context={ctx.name} models={len(ctx.objects)} "
        f"attributes={len(ctx.attributes)} concepts={len(concepts)}"
    )
    print("\n--- concepts ---")
    for i, (a, b) in enumerate(concepts, start=1):
        print(
            f"C{i:02d} extent={sorted(a)} "
            f"intent={sorted(b)}"
        )


if __name__ == "__main__":
    main()
