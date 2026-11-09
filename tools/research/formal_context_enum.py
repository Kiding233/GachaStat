"""系统穷举一组抽卡模型，计算概念格与句子蕴含。

运行：
    python tools/research/formal_context_enum.py

本脚本只读内置生成规则，不修改任何文件。
模型由四个特征组合生成：
1. 保底类型：none / hard / soft / rotating / targeted；
2. 是否有等待；
3. 是否有资源获取；
4. 是否有里程碑。

句子使用 16 条示例句子 S1 至 S16。
"""

from __future__ import annotations

import sys
from itertools import product

from formal_context import Context, extent, intent

PITY_TYPES = ("none", "hard", "soft", "rotating", "targeted")
ATTRIBUTES = tuple(f"S{i}" for i in range(1, 17))


def build_context() -> Context:
    objects: list[str] = []
    incidence: dict[str, frozenset[str]] = {}
    for pity, wait, resource, milestone in product(
        PITY_TYPES, (False, True), (False, True), (False, True)
    ):
        model_id = f"M{len(objects):02d}"
        objects.append(model_id)
        attrs = {"S1", "S2", "S10", "S11", "S12", "S13", "S14"}
        if wait:
            attrs.add("S3")
        if pity in {"hard", "targeted"}:
            attrs.add("S4")
        if pity == "soft":
            attrs.add("S5")
        if pity in {"rotating", "targeted"}:
            attrs.add("S6")
        if resource:
            attrs.add("S7")
        if milestone:
            attrs.add("S9")
        incidence[model_id] = frozenset(attrs)
    return Context(
        name="enum40",
        objects=tuple(objects),
        attributes=ATTRIBUTES,
        incidence=incidence,
    )


def all_concepts_by_attributes(ctx: Context) -> list[tuple[frozenset[str], frozenset[str]]]:
    """按属性子集枚举概念。适合模型多、句子少的场景。"""
    attrs = list(ctx.attributes)
    concepts: set[tuple[frozenset[str], frozenset[str]]] = set()
    for mask in range(1 << len(attrs)):
        b = frozenset(attrs[i] for i in range(len(attrs)) if mask & (1 << i))
        a = extent(ctx, b)
        b2 = intent(ctx, a)
        concepts.add((a, b2))
    return sorted(concepts, key=lambda c: (len(c[0]), sorted(c[0]), sorted(c[1])))


def implications(ctx: Context) -> list[tuple[str, str]]:
    """找出在所有模型中成立的二元蕴含 S_i => S_j。"""
    result: list[tuple[str, str]] = []
    for left in ctx.attributes:
        models_with_left = [
            attrs for attrs in ctx.incidence.values() if left in attrs
        ]
        if not models_with_left:
            continue
        for right in ctx.attributes:
            if left == right:
                continue
            if all(right in attrs for attrs in models_with_left):
                result.append((left, right))
    return result


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ctx = build_context()
    concepts = all_concepts_by_attributes(ctx)
    print(
        f"context={ctx.name} models={len(ctx.objects)} "
        f"sentences={len(ctx.attributes)} concepts={len(concepts)}"
    )

    top = max(concepts, key=lambda c: len(c[0]))
    bottom = min(concepts, key=lambda c: len(c[0]))
    print("\n--- top ---")
    print(f"extent={sorted(top[0])}")
    print(f"intent={sorted(top[1])}")
    print("\n--- bottom ---")
    print(f"extent={sorted(bottom[0])}")
    print(f"intent={sorted(bottom[1])}")

    print("\n--- concepts by extent size ---")
    for concept in concepts:
        if len(concept[0]) >= 2:
            print(
                f"extent_size={len(concept[0])} "
                f"extent={sorted(concept[0])} "
                f"intent={sorted(concept[1])}"
            )

    print("\n--- binary implications ---")
    for left, right in implications(ctx):
        print(f"{left} => {right}")


if __name__ == "__main__":
    main()
