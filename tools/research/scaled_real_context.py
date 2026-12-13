"""用多值背景与概念缩放构造现实模型的形式背景。

运行：
    python tools/research/scaled_real_context.py

本脚本只读内置参数表，不修改任何文件。
它演示：
1. 多值背景 (G, M, W, J)；
2. 每个参数的尺度；
3. 平铺缩放生成二值背景；
4. 概念与覆盖边。

另做一项检查：尺度是否覆盖声明的取值域。有序尺度要求每档都落进某个
谓词；名义尺度要求不同取值可区分。检查结果会直接打印。
"""

from __future__ import annotations

import sys

from formal_context import (
    Context,
    all_concepts,
    constant_attributes,
    distinct_rows,
)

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
        ("pity_51_90", lambda v: v is not None and 50 < v <= 90),
        ("pity_gt90", lambda v: v is not None and v > 90),
    ],
    "soft_start": [
        ("soft_none", lambda v: v is None),
        ("soft_le50", lambda v: v is not None and v <= 50),
        ("soft_51_74", lambda v: v is not None and 50 < v <= 74),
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
        ("spark_201_300", lambda v: v is not None and 200 < v <= 300),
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

# 声明的取值域。检查尺度是否覆盖它。
DECLARED_DOMAIN: dict[str, tuple[object, ...]] = {
    "pity_type": ("none", "hard", "soft", "hard_soft", "rotating", "targeted"),
    "pity_threshold": (None, 50, 80, 90, 200, 300),
    "soft_start": (None, 50, 74),
    "soft_step": (0, 2, 6),
    "spark_threshold": (None, 200, 300),
    "spark_currency": ("none", "contract", "point", "token"),
    "up_guarantee": ("50_50", "75", "unknown"),
    "targeted_path": (False, True),
}

NOMINAL = {"pity_type", "spark_currency", "up_guarantee"}
# 这些取值按设计不产生任何谓词，属“无此机制”。
NONE_VALUES = {("targeted_path", False)}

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


def check_scales() -> list[str]:
    """检查声明取值域是否被尺度覆盖，名义尺度是否可区分。"""
    issues: list[str] = []
    for param, domain in DECLARED_DOMAIN.items():
        scales = SCALES[param]
        hits_by_value: dict[object, frozenset[str]] = {}
        for value in domain:
            hits = frozenset(name for name, predicate in scales if predicate(value))
            hits_by_value[value] = hits
            if not hits and (param, value) not in NONE_VALUES:
                issues.append(f"{param}={value!r} hits no attribute")
        if param in NOMINAL:
            seen: dict[frozenset[str], object] = {}
            for value, hits in hits_by_value.items():
                if hits in seen:
                    issues.append(
                        f"{param}: {value!r} and {seen[hits]!r} share {sorted(hits)}"
                    )
                else:
                    seen[hits] = value
    return issues


def build_scaled_context(include_structural: bool = True) -> Context:
    attributes = tuple(name for scales in SCALES.values() for name, _ in scales) + (
        STRUCTURAL if include_structural else ()
    )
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
    issues = check_scales()
    if issues:
        print("scale issues:")
        for issue in issues:
            print("  " + issue)
    else:
        print("scale issues: none")

    ctx = build_scaled_context()
    concepts = all_concepts(ctx)
    constant_true, constant_false = constant_attributes(ctx)
    print(
        f"context={ctx.name} models={len(ctx.objects)} "
        f"attributes={len(ctx.attributes)} concepts={len(concepts)} "
        f"distinct_rows={distinct_rows(ctx)} "
        f"constant_true={len(constant_true)} constant_false={len(constant_false)}"
    )
    print("\n--- concepts ---")
    for i, (a, b) in enumerate(concepts, start=1):
        print(f"C{i:02d} extent={sorted(a)} intent={sorted(b)}")


if __name__ == "__main__":
    main()
