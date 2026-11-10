"""形式背景与概念格的最小计算示例。

运行：
    python tools/research/formal_context.py
    python tools/research/formal_context.py code

本脚本只读内置矩阵，不修改任何文件。
它演示：
1. 形式背景 (G, L, I)；
2. 导出算子 A' 与 B'；
3. 形式概念与概念格；
4. Hasse 图的覆盖边。
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from itertools import combinations


@dataclass(frozen=True)
class Context:
    name: str
    objects: tuple[str, ...]
    attributes: tuple[str, ...]
    incidence: dict[str, frozenset[str]]


TOY = Context(
    name="toy",
    objects=("C", "WR", "NR", "CB", "BG"),
    attributes=tuple(f"S{i}" for i in range(1, 9)),
    incidence={
        "C": frozenset({"S1", "S2", "S3", "S4", "S5", "S8"}),
        "WR": frozenset({"S1", "S2", "S5", "S8"}),
        "NR": frozenset({"S1", "S2", "S8"}),
        "CB": frozenset({"S1", "S2", "S4", "S6"}),
        "BG": frozenset({"S1", "S2", "S7"}),
    },
)

CODE = Context(
    name="code",
    objects=("C", "CH", "CS", "CN", "WR", "NR", "CB", "BG"),
    attributes=tuple(f"S{i}" for i in range(1, 17)),
    incidence={
        "C": frozenset(
            {
                "S1",
                "S2",
                "S3",
                "S4",
                "S5",
                "S6",
                "S7",
                "S8",
                "S9",
                "S10",
                "S11",
                "S12",
                "S13",
                "S14",
            }
        ),
        "CH": frozenset(
            {"S1", "S2", "S3", "S4", "S7", "S10", "S11", "S12", "S13", "S14"}
        ),
        "CS": frozenset(
            {"S1", "S2", "S3", "S5", "S7", "S10", "S11", "S12", "S13", "S14"}
        ),
        "CN": frozenset(
            {"S1", "S2", "S3", "S7", "S10", "S11", "S12", "S13", "S14"}
        ),
        "WR": frozenset({"S1", "S2", "S11", "S14"}),
        "NR": frozenset({"S1", "S2", "S11"}),
        "CB": frozenset({"S1", "S2", "S4", "S15"}),
        "BG": frozenset({"S1", "S2", "S16"}),
    },
)

REAL4 = Context(
    name="real4",
    objects=("Genshin", "HSR", "Arknights", "Uma"),
    attributes=tuple(f"S{i}" for i in range(1, 17)),
    incidence={
        "Genshin": frozenset(
            {"S1", "S2", "S3", "S4", "S5", "S7", "S10", "S11", "S12", "S13", "S14"}
        ),
        "HSR": frozenset(
            {"S1", "S2", "S3", "S4", "S5", "S7", "S10", "S11", "S12", "S13", "S14"}
        ),
        "Arknights": frozenset(
            {"S1", "S2", "S3", "S5", "S7", "S9", "S10", "S11", "S12", "S13", "S14"}
        ),
        "Uma": frozenset(
            {"S1", "S2", "S3", "S7", "S9", "S10", "S11", "S12", "S13", "S14"}
        ),
    },
)

REAL4_FINE = Context(
    name="real4fine",
    objects=("Genshin", "HSR", "Arknights", "Uma"),
    attributes=(
        "S1",
        "S2",
        "S3",
        "S4",
        "S5",
        "S6",
        "S7",
        "S8",
        "S9",
        "S17",
        "S18",
        "S19",
        "S20",
        "S21",
        "S22",
        "S23",
    ),
    incidence={
        "Genshin": frozenset(
            {"S1", "S2", "S3", "S4", "S5", "S7", "S17", "S19", "S21"}
        ),
        "HSR": frozenset(
            {"S1", "S2", "S3", "S4", "S5", "S7", "S17", "S19", "S21"}
        ),
        "Arknights": frozenset(
            {"S1", "S2", "S3", "S5", "S7", "S9", "S18", "S20", "S23"}
        ),
        "Uma": frozenset({"S1", "S2", "S3", "S7", "S9", "S22"}),
    },
)

PITY = Context(
    name="pity",
    objects=("C", "CH", "CS", "CN"),
    attributes=tuple(f"S{i}" for i in range(1, 17)),
    incidence={
        "C": CODE.incidence["C"],
        "CH": CODE.incidence["CH"],
        "CS": CODE.incidence["CS"],
        "CN": CODE.incidence["CN"],
    },
)

CONTEXTS = {"toy": TOY, "code": CODE, "pity": PITY}


def intent(ctx: Context, objects: frozenset[str]) -> frozenset[str]:
    """A'：A 中所有对象共同满足的句子。"""
    if not objects:
        return frozenset(ctx.attributes)
    common = set(ctx.attributes)
    for obj in objects:
        common &= ctx.incidence[obj]
    return frozenset(common)


def extent(ctx: Context, attributes: frozenset[str]) -> frozenset[str]:
    """B'：满足 B 中所有句子的对象。"""
    return frozenset(
        obj for obj in ctx.objects if attributes <= ctx.incidence[obj]
    )


def all_concepts(ctx: Context) -> list[tuple[frozenset[str], frozenset[str]]]:
    """枚举所有形式概念。"""
    concepts: set[tuple[frozenset[str], frozenset[str]]] = set()
    for size in range(len(ctx.objects) + 1):
        for subset in combinations(ctx.objects, size):
            a = frozenset(subset)
            b = intent(ctx, a)
            a2 = extent(ctx, b)
            concepts.add((a2, b))
    return sorted(concepts, key=lambda c: (len(c[0]), sorted(c[0]), sorted(c[1])))


def distinct_rows(ctx: Context) -> int:
    """不同行的个数。相同的行在格中不可分。"""
    return len({frozenset(ctx.incidence[obj]) for obj in ctx.objects})


def constant_attributes(ctx: Context) -> tuple[list[str], list[str]]:
    """返回恒真列与恒假列。两者都不区分任何对象。"""
    constant_true = [
        attr
        for attr in ctx.attributes
        if all(attr in ctx.incidence[obj] for obj in ctx.objects)
    ]
    constant_false = [
        attr
        for attr in ctx.attributes
        if all(attr not in ctx.incidence[obj] for obj in ctx.objects)
    ]
    return constant_true, constant_false


def is_cover(
    lower: tuple[frozenset[str], frozenset[str]],
    upper: tuple[frozenset[str], frozenset[str]],
    concepts: list[tuple[frozenset[str], frozenset[str]]],
) -> bool:
    """判断 lower 是否被 upper 覆盖。"""
    if not (lower[0] < upper[0]):
        return False
    for middle in concepts:
        if lower[0] < middle[0] < upper[0]:
            return False
    return True


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    name = sys.argv[1] if len(sys.argv) > 1 else "toy"
    if name not in CONTEXTS:
        raise SystemExit(f"unknown context: {name}; choose from {sorted(CONTEXTS)}")
    ctx = CONTEXTS[name]
    concepts = all_concepts(ctx)
    constant_true, constant_false = constant_attributes(ctx)
    print(
        f"context={ctx.name} objects={len(ctx.objects)} "
        f"attributes={len(ctx.attributes)} concepts={len(concepts)} "
        f"distinct_rows={distinct_rows(ctx)} "
        f"constant_true={len(constant_true)} constant_false={len(constant_false)}"
    )
    print("\n--- concepts ---")
    for i, (a, b) in enumerate(concepts, start=1):
        print(
            f"C{i:02d} | extent={{{','.join(sorted(a))}}} "
            f"| intent={{{','.join(sorted(b))}}}"
        )

    print("\n--- cover edges ---")
    for lower in concepts:
        for upper in concepts:
            if is_cover(lower, upper, concepts):
                li = concepts.index(lower) + 1
                ui = concepts.index(upper) + 1
                print(f"C{li:02d} -> C{ui:02d}")


if __name__ == "__main__":
    main()
