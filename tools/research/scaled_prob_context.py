"""概率参数的多值背景与概念缩放。

运行：
    python tools/research/scaled_prob_context.py

本脚本只读内置参数表，不修改任何文件。

与 v1 的差别：
1. 赛马娘的 0.75% 是 UP 目标率，不是 3 星基础率。v1 把它放在 base_rate，
   等于把两个不同的量放进同一列比较。本版改记为 up_rate。
2. 有序尺度的区间改为半开区间，保证每个实数落在且只落在一档。
3. 输出增加常值列与不同行的统计，因为这两个数决定格能区分多少模型。
"""

from __future__ import annotations

import sys

from formal_context import Context, all_concepts

MODELS: dict[str, dict[str, object]] = {
    "GenshinChar": {"base_rate": 0.6, "comprehensive_rate": 1.6, "up_rate": 50},
    "GenshinWeapon": {"base_rate": 0.7, "comprehensive_rate": 1.85, "up_rate": 75},
    "HSR": {"base_rate": 0.6, "comprehensive_rate": 1.6, "up_rate": 50},
    "Arknights": {"base_rate": 2.0, "comprehensive_rate": None, "up_rate": None},
    "Uma": {"base_rate": None, "comprehensive_rate": None, "up_rate": 0.75},
    "GBF": {"base_rate": None, "comprehensive_rate": None, "up_rate": None},
}

SCALES: dict[str, list[tuple[str, object]]] = {
    "base_rate": [
        ("base_le0_7", lambda v: v is not None and v <= 0.7),
        ("base_0_71_1", lambda v: v is not None and 0.7 < v <= 1.0),
        ("base_gt1", lambda v: v is not None and v > 1.0),
        ("base_unknown", lambda v: v is None),
    ],
    "comprehensive_rate": [
        ("comp_le1_6", lambda v: v is not None and v <= 1.6),
        ("comp_1_61_2", lambda v: v is not None and 1.6 < v <= 2.0),
        ("comp_gt2", lambda v: v is not None and v > 2.0),
        ("comp_unknown", lambda v: v is None),
    ],
    "up_rate": [
        ("up_50", lambda v: v == 50),
        ("up_75", lambda v: v == 75),
        ("up_0_75", lambda v: v == 0.75),
        ("up_unknown", lambda v: v is None),
    ],
}


def build_prob_context() -> Context:
    attributes = tuple(name for scales in SCALES.values() for name, _ in scales)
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


def check_scales() -> list[str]:
    """每个观察值在每个参数上必须恰好落在一档。"""
    issues: list[str] = []
    for param, scales in SCALES.items():
        for model, params in MODELS.items():
            value = params[param]
            hits = [name for name, predicate in scales if predicate(value)]
            if len(hits) != 1:
                issues.append(
                    f"{model}.{param}={value!r} hits {hits}; expected exactly one"
                )
    return issues


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    issues = check_scales()
    if issues:
        print("scale issues:")
        for issue in issues:
            print("  " + issue)

    ctx = build_prob_context()
    concepts = all_concepts(ctx)
    rows = {frozenset(ctx.incidence[obj]) for obj in ctx.objects}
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
    print(
        f"context={ctx.name} models={len(ctx.objects)} "
        f"attributes={len(ctx.attributes)} concepts={len(concepts)} "
        f"distinct_rows={len(rows)}"
    )
    print(
        f"constant_true={len(constant_true)} constant_false={len(constant_false)} "
        f"total_constant={len(constant_true) + len(constant_false)}"
    )
    for i, (a, b) in enumerate(concepts, start=1):
        print(f"C{i:02d} extent={sorted(a)} intent={sorted(b)}")


if __name__ == "__main__":
    main()
