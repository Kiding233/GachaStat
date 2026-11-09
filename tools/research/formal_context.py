"""形式背景与概念格的最小计算示例。

运行：
    python tools/research/formal_context.py

本脚本只读内置矩阵，不修改任何文件。
它用附录 C 的示例矩阵演示：
1. 形式背景 (G, L, I)；
2. 导出算子 A' 与 B'；
3. 形式概念与概念格；
4. Hasse 图的覆盖边。
"""

from __future__ import annotations

import sys
from itertools import combinations

OBJECTS = ["C", "WR", "NR", "CB", "BG"]
ATTRIBUTES = ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8"]

INCIDENCE: dict[str, set[str]] = {
    "C": {"S1", "S2", "S3", "S4", "S5", "S8"},
    "WR": {"S1", "S2", "S5", "S8"},
    "NR": {"S1", "S2", "S8"},
    "CB": {"S1", "S2", "S4", "S6"},
    "BG": {"S1", "S2", "S7"},
}


def intent(objects: frozenset[str]) -> frozenset[str]:
    """A'：A 中所有对象共同满足的句子。"""
    if not objects:
        return frozenset(ATTRIBUTES)
    common = set(ATTRIBUTES)
    for obj in objects:
        common &= INCIDENCE[obj]
    return frozenset(common)


def extent(attributes: frozenset[str]) -> frozenset[str]:
    """B'：满足 B 中所有句子的对象。"""
    return frozenset(
        obj for obj in OBJECTS if attributes <= INCIDENCE[obj]
    )


def all_concepts() -> list[tuple[frozenset[str], frozenset[str]]]:
    """枚举所有形式概念。"""
    concepts: set[tuple[frozenset[str], frozenset[str]]] = set()
    for size in range(len(OBJECTS) + 1):
        for subset in combinations(OBJECTS, size):
            a = frozenset(subset)
            b = intent(a)
            a2 = extent(b)
            concepts.add((a2, b))
    return sorted(concepts, key=lambda c: (len(c[0]), sorted(c[0]), sorted(c[1])))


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
    concepts = all_concepts()
    print(f"objects={len(OBJECTS)} attributes={len(ATTRIBUTES)} concepts={len(concepts)}")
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
