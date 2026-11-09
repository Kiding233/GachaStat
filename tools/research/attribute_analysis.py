"""分析缩放后形式背景的属性：常值、重复与二元蕴含。

运行：
    python tools/research/attribute_analysis.py

本脚本只读 15 章的缩放背景，不修改任何文件。
"""

from __future__ import annotations

import sys
from collections import defaultdict

from formal_context import Context, all_concepts
from scaled_real_context import build_scaled_context


def build_reduced_context(ctx: Context) -> Context:
    """去掉常值与重复属性，保留每个不同外延的一个代表。"""
    by_extent: dict[frozenset[str], list[str]] = defaultdict(list)
    all_objects = frozenset(ctx.objects)
    for attr in ctx.attributes:
        ext = frozenset(
            obj for obj in ctx.objects if attr in ctx.incidence[obj]
        )
        if ext and ext != all_objects:
            by_extent[ext].append(attr)
    representatives = tuple(
        sorted(sorted(attrs)[0] for attrs in by_extent.values())
    )
    incidence = {
        obj: frozenset(
            attr for attr in representatives if attr in ctx.incidence[obj]
        )
        for obj in ctx.objects
    }
    return Context(
        name="realscaled-reduced",
        objects=ctx.objects,
        attributes=representatives,
        incidence=incidence,
    )


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ctx = build_scaled_context()
    all_objects = frozenset(ctx.objects)

    extents: dict[str, frozenset[str]] = {
        attr: frozenset(
            obj for obj in ctx.objects if attr in ctx.incidence[obj]
        )
        for attr in ctx.attributes
    }

    constant_true = [
        attr for attr, ext in extents.items() if ext == all_objects
    ]
    constant_false = [
        attr for attr, ext in extents.items() if not ext
    ]

    by_extent: dict[frozenset[str], list[str]] = defaultdict(list)
    for attr, ext in extents.items():
        if ext and ext != all_objects:
            by_extent[ext].append(attr)

    duplicates = {
        tuple(sorted(attrs)): sorted(ext)
        for ext, attrs in by_extent.items()
        if len(attrs) > 1
    }

    print(
        f"context={ctx.name} models={len(ctx.objects)} "
        f"attributes={len(ctx.attributes)}"
    )
    print(f"\nconstant_true ({len(constant_true)}): {constant_true}")
    print(f"constant_false ({len(constant_false)}): {constant_false}")
    print(f"\nduplicate_groups ({len(duplicates)}):")
    for attrs, models in sorted(duplicates.items()):
        print(f"  {attrs} extent={models}")

    reduced = build_reduced_context(ctx)
    reduced_attributes = reduced.attributes
    concepts = all_concepts(reduced)
    print(
        f"\nreduced: attributes={len(reduced.attributes)} "
        f"concepts={len(concepts)}"
    )
    for i, (a, b) in enumerate(concepts, start=1):
        print(f"C{i:02d} extent={sorted(a)} intent={sorted(b)}")

    print("\n--- binary implications (non-trivial) ---")
    for left in reduced_attributes:
        for right in reduced_attributes:
            if left == right:
                continue
            if extents[left] and extents[left] <= extents[right]:
                print(f"{left} => {right}")


if __name__ == "__main__":
    main()
