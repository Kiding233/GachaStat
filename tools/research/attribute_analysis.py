"""分析缩放后形式背景的属性：常值、重复、去重与不可约化。

运行：
    python tools/research/attribute_analysis.py

本脚本只读 06 章使用的缩放背景，不修改任何文件。

两个概念必须分开：
1. 去重：删常值列与重复列。保持外延，容易验证。
2. 约简：找一个极小的列集，使概念外延集合不变。比去重强，要穷举。

v1 把第 1 步叫“约简”，并报告 34 到 10。本版分别报告两个数：
去重后 10 列，不可约化后 6 列。
"""

from __future__ import annotations

import sys
from collections import defaultdict
from itertools import combinations

from formal_context import Context, all_concepts, extent, intent
from scaled_real_context import build_scaled_context

MAX_ENUM_ATTRS = 18


def extents_of(ctx: Context) -> set[frozenset[str]]:
    return {frozenset(extent) for extent, _ in all_concepts(ctx)}


def minimal_extent_preserving_sets(
    ctx: Context,
) -> tuple[int, list[tuple[str, ...]]]:
    """穷举最小列集，使概念外延集合不变。返回 (最小列数, 所有达到最小的列集)。"""
    target = extents_of(ctx)
    attrs = list(ctx.attributes)
    if len(attrs) > MAX_ENUM_ATTRS:
        return 0, []
    for size in range(1, len(attrs) + 1):
        found: list[tuple[str, ...]] = []
        for combo in combinations(attrs, size):
            trial = Context(
                name=f"{ctx.name}-min{size}",
                objects=ctx.objects,
                attributes=combo,
                incidence={
                    obj: frozenset(a for a in ctx.incidence[obj] if a in combo)
                    for obj in ctx.objects
                },
            )
            if extents_of(trial) == target:
                found.append(combo)
        if found:
            return size, found
    return 0, []


def reducible_attributes(ctx: Context) -> list[str]:
    """按形式概念分析的判据，列出可被其余列蕴含的列。"""
    concepts = all_concepts(ctx)
    reducible: list[str] = []
    for attr in ctx.attributes:
        implied_everywhere = True
        for _, intent_attrs in concepts:
            if attr in intent_attrs:
                rest = frozenset(intent_attrs - {attr})
                if attr not in intent(ctx, extent(ctx, rest)):
                    implied_everywhere = False
                    break
        if implied_everywhere:
            reducible.append(attr)
    return reducible


def build_reduced_context(ctx: Context) -> Context:
    """删常值列与重复列，每组重复只留一个代表。"""
    by_extent: dict[frozenset[str], list[str]] = defaultdict(list)
    all_objects = frozenset(ctx.objects)
    for attr in ctx.attributes:
        ext = frozenset(obj for obj in ctx.objects if attr in ctx.incidence[obj])
        if ext and ext != all_objects:
            by_extent[ext].append(attr)
    representatives = tuple(sorted(sorted(attrs)[0] for attrs in by_extent.values()))
    incidence = {
        obj: frozenset(attr for attr in representatives if attr in ctx.incidence[obj])
        for obj in ctx.objects
    }
    return Context(
        name="realscaled-dedup",
        objects=ctx.objects,
        attributes=representatives,
        incidence=incidence,
    )


def build_irredundant_context(ctx: Context) -> Context | None:
    """取最小列集的第一个，供其他脚本使用。列太多时放弃。"""
    size, found = minimal_extent_preserving_sets(ctx)
    if not found:
        return None
    combo = found[0]
    return Context(
        name=f"{ctx.name}-min{size}",
        objects=ctx.objects,
        attributes=combo,
        incidence={
            obj: frozenset(a for a in ctx.incidence[obj] if a in combo)
            for obj in ctx.objects
        },
    )


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ctx = build_scaled_context()
    all_objects = frozenset(ctx.objects)

    extents: dict[str, frozenset[str]] = {
        attr: frozenset(obj for obj in ctx.objects if attr in ctx.incidence[obj])
        for attr in ctx.attributes
    }

    constant_true = [attr for attr, ext in extents.items() if ext == all_objects]
    constant_false = [attr for attr, ext in extents.items() if not ext]

    by_extent: dict[frozenset[str], list[str]] = defaultdict(list)
    for attr, ext in extents.items():
        if ext and ext != all_objects:
            by_extent[ext].append(attr)

    duplicates = {
        tuple(sorted(attrs)): sorted(ext)
        for ext, attrs in by_extent.items()
        if len(attrs) > 1
    }

    rows = {frozenset(ctx.incidence[obj]) for obj in ctx.objects}
    print(
        f"context={ctx.name} models={len(ctx.objects)} "
        f"attributes={len(ctx.attributes)} distinct_rows={len(rows)}"
    )
    print(f"\nconstant_true ({len(constant_true)}): {constant_true}")
    print(f"constant_false ({len(constant_false)}): {constant_false}")
    print(f"\nduplicate_groups ({len(duplicates)}):")
    for attrs, models in sorted(duplicates.items()):
        print(f"  {attrs} extent={models}")

    reduced = build_reduced_context(ctx)
    original_extents = extents_of(ctx)
    dedup_extents = extents_of(reduced)
    print(
        f"\ndedup: attributes={len(reduced.attributes)} "
        f"concepts={len(dedup_extents)} "
        f"extents_preserved={dedup_extents == original_extents}"
    )
    reducible = reducible_attributes(reduced)
    print(f"reducible_in_dedup ({len(reducible)}): {reducible}")

    minimal = build_irredundant_context(reduced)
    if minimal is None:
        print("irredundant: skipped, too many attributes")
    else:
        size, found = minimal_extent_preserving_sets(reduced)
        minimal_extents = extents_of(minimal)
        print(
            f"irredundant: attributes={size} minimal_sets={len(found)} "
            f"concepts={len(minimal_extents)} "
            f"extents_preserved={minimal_extents == original_extents}"
        )
        for combo in found:
            print(f"irredundant_set: {sorted(combo)}")

    print("\n--- binary implications in dedup context (non-trivial) ---")
    for left in reduced.attributes:
        for right in reduced.attributes:
            if left == right:
                continue
            if extents[left] and extents[left] <= extents[right]:
                print(f"{left} => {right}")


if __name__ == "__main__":
    main()
