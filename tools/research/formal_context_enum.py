"""系统穷举一组抽卡模型，计算概念格与句子蕴含。

运行：
    python tools/research/formal_context_enum.py homo
    python tools/research/formal_context_enum.py het

本脚本只读内置生成规则，不修改任何文件。

注意：这里的 40 个模型不是机制观测，是生成器按标志位赋值的网格。
同质样本 = 5 种保底类型 x 2 等待 x 2 资源 x 2 里程碑。
异质样本 = 位模式设计的 40 行。
两者的属性都由生成器规则直接给出，所以概念格反映的是生成规则，
不是抽卡机制。v1 把同质样本的 41 个概念写成“系统穷举的发现”，
本版保留计算，但输出里同时报告常值列与不同行，提醒读者这两个数。
"""

from __future__ import annotations

import sys
from itertools import product

from formal_context import Context, constant_attributes, distinct_rows, extent, intent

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


def build_heterogeneous_context() -> Context:
    """异质性更高的 40 模型样本。

    变化维度：保底类型、等待、资源、里程碑、放回、多池、策略、GDR、
    Banner 生命周期、资源到期。
    """
    objects: list[str] = []
    incidence: dict[str, frozenset[str]] = {}
    for i in range(40):
        model_id = f"H{i:02d}"
        objects.append(model_id)
        pity = PITY_TYPES[i % len(PITY_TYPES)]
        wait = bool(i & 1)
        resource = bool(i & 2)
        milestone = bool(i & 4)
        replacement = bool(i & 8)
        pools = bool(i & 16)
        strategy = bool(i & 32)
        gdr = bool((i // 3) % 2)
        banner = bool((i // 5) % 2)
        expiry = bool((i // 7) % 2)

        attrs = {"S1", "S2"}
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
        if expiry:
            attrs.add("S8")
        if milestone:
            attrs.add("S9")
        if banner:
            attrs.add("S10")
        if pools:
            attrs.add("S11")
        if strategy:
            attrs.add("S12")
        if gdr:
            attrs.add("S13")
        if replacement:
            attrs.add("S14")
        incidence[model_id] = frozenset(attrs)
    return Context(
        name="het40",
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
    name = sys.argv[1] if len(sys.argv) > 1 else "homo"
    if name == "het":
        ctx = build_heterogeneous_context()
    elif name == "homo":
        ctx = build_context()
    else:
        raise SystemExit(f"unknown context: {name}; choose homo or het")

    concepts = all_concepts_by_attributes(ctx)
    constant_true, constant_false = constant_attributes(ctx)
    print(
        f"context={ctx.name} models={len(ctx.objects)} "
        f"sentences={len(ctx.attributes)} concepts={len(concepts)} "
        f"distinct_rows={distinct_rows(ctx)} "
        f"constant_true={len(constant_true)} constant_false={len(constant_false)}"
    )

    top = max(concepts, key=lambda c: len(c[0]))
    bottom = min(concepts, key=lambda c: len(c[0]))
    print("\n--- top ---")
    print(f"extent_size={len(top[0])}")
    print(f"intent={sorted(top[1])}")
    print("\n--- bottom ---")
    print(f"extent_size={len(bottom[0])}")
    print(f"intent={sorted(bottom[1])}")

    if len(concepts) <= 60:
        print("\n--- concepts by extent size ---")
        for concept in concepts:
            if len(concept[0]) >= 2:
                print(
                    f"extent_size={len(concept[0])} "
                    f"extent={sorted(concept[0])} "
                    f"intent={sorted(concept[1])}"
                )
    else:
        print("\n--- concepts omitted: too many ---")

    print("\n--- binary implications ---")
    for left, right in implications(ctx):
        print(f"{left} => {right}")


if __name__ == "__main__":
    main()
