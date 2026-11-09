"""概率参数的分区审计。

运行：
    python tools/research/probability_parameter_audit.py

本脚本只读内置参数表，不修改任何文件。
它检查：
1. 基础概率、综合概率、UP 概率的分箱是否只是参数分区；
2. 这些分箱属性是否产生 15 章机制背景之外的外延；
3. 概率参数分区的概念是否已在机制格中出现。
"""

from __future__ import annotations

import sys

from formal_context import Context, all_concepts, extent
from scaled_real_context import build_mechanism_context

MODELS: dict[str, dict[str, object]] = {
    "GenshinChar": {
        "base_rate": 0.6,
        "comprehensive_rate": 1.6,
        "up_rate": 50,
    },
    "GenshinWeapon": {
        "base_rate": 0.7,
        "comprehensive_rate": 1.85,
        "up_rate": 75,
    },
    "HSR": {
        "base_rate": 0.6,
        "comprehensive_rate": 1.6,
        "up_rate": 50,
    },
    "Arknights": {
        "base_rate": 2.0,
        "comprehensive_rate": None,
        "up_rate": None,
    },
    "Uma": {
        "base_rate": 0.75,
        "comprehensive_rate": None,
        "up_rate": None,
    },
    "GBF": {
        "base_rate": None,
        "comprehensive_rate": None,
        "up_rate": None,
    },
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


def build_parameter_context() -> Context:
    """把三个概率参数按区间缩放成二值背景。"""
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
        name="realprobparams",
        objects=tuple(MODELS),
        attributes=attributes,
        incidence=incidence,
    )


def _extent_of(ctx: Context, attr: str) -> frozenset[str]:
    return extent(ctx, frozenset({attr}))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ctx = build_parameter_context()
    mechanism = build_mechanism_context()
    mechanism_extents = {
        attr: _extent_of(mechanism, attr) for attr in mechanism.attributes
    }
    concepts = all_concepts(ctx)

    print(
        f"context={ctx.name} models={len(ctx.objects)} "
        f"attributes={len(ctx.attributes)} concepts={len(concepts)}"
    )
    print("\n--- attribute extents ---")

    redundant = 0
    new_attribute_extents = 0
    for attr in ctx.attributes:
        ext = _extent_of(ctx, attr)
        if not ext:
            print(f"  {attr}: extent=[] constant_false")
            redundant += 1
            continue
        same_as = sorted(
            name
            for name, other in mechanism_extents.items()
            if other == ext
        )
        if same_as:
            print(
                f"  {attr}: extent={sorted(ext)} "
                f"same_as={','.join(same_as)}"
            )
            redundant += 1
        else:
            print(f"  {attr}: extent={sorted(ext)} new_extent")
            new_attribute_extents += 1

    mechanism_concept_extents = {
        a for a, _ in all_concepts(mechanism)
    }
    new_concepts = [
        a for a, _ in concepts if a not in mechanism_concept_extents
    ]

    print(f"\nredundant_attributes={redundant}/{len(ctx.attributes)}")
    print(f"new_attribute_extents={new_attribute_extents}")
    print(
        f"concepts={len(concepts)} "
        f"new_concept_extents={len(new_concepts)}"
    )
    for ext in new_concepts:
        print(f"  new_concept_extent={sorted(ext)}")


if __name__ == "__main__":
    main()
