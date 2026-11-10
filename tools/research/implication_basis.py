"""计算约简背景的 Duquenne-Guigues 蕴含基，并核对闭包。

运行：
    python tools/research/implication_basis.py

本脚本只读去重后的缩放背景，不修改任何文件。

完备性是定理，不是脚本证出来的。脚本核对两件事：
1. 实现是否正确：用基做前向闭包，应与背景闭包一致。
2. 删掉空前提蕴含会怎样：这是实际使用时的取舍，需要数字。
"""

from __future__ import annotations

import sys
from itertools import combinations

from attribute_analysis import build_irredundant_context, build_reduced_context
from formal_context import Context, extent, intent
from scaled_real_context import build_scaled_context


def closure(ctx: Context, attrs: frozenset[str]) -> frozenset[str]:
    return intent(ctx, extent(ctx, attrs))


def compute_pseudo_intents(
    ctx: Context,
) -> list[tuple[frozenset[str], frozenset[str]]]:
    attrs = list(ctx.attributes)
    pseudo: list[tuple[frozenset[str], frozenset[str]]] = []
    for size in range(len(attrs) + 1):
        for subset in combinations(attrs, size):
            p = frozenset(subset)
            p_closure = closure(ctx, p)
            if p == p_closure:
                continue
            if all(q_closure <= p for q, q_closure in pseudo if q < p):
                pseudo.append((p, p_closure))
    return pseudo


def closure_by_implications(
    basis: list[tuple[frozenset[str], frozenset[str]]],
    attrs: frozenset[str],
) -> frozenset[str]:
    current = set(attrs)
    changed = True
    while changed:
        changed = False
        for premise, conclusion in basis:
            if premise <= current and not conclusion <= current:
                current |= conclusion
                changed = True
    return frozenset(current)


def completeness_failures(
    ctx: Context,
    basis: list[tuple[frozenset[str], frozenset[str]]],
) -> list[frozenset[str]]:
    attrs = list(ctx.attributes)
    failures: list[frozenset[str]] = []
    for size in range(len(attrs) + 1):
        for subset in combinations(attrs, size):
            a = frozenset(subset)
            if closure_by_implications(basis, a) != closure(ctx, a):
                failures.append(a)
    return failures


def report(ctx: Context, label: str) -> None:
    pseudo = compute_pseudo_intents(ctx)
    all_basis = [(p, p_closure - p) for p, p_closure in pseudo if p_closure - p]
    nonvacuous = [(p, c) for p, c in all_basis if extent(ctx, p)]
    vacuous_count = len(all_basis) - len(nonvacuous)

    print(f"\n=== {label} ===")
    print(
        f"context={ctx.name} models={len(ctx.objects)} "
        f"attributes={len(ctx.attributes)}"
    )
    print(
        f"pseudo_intents={len(pseudo)} all_implications={len(all_basis)} "
        f"nonvacuous={len(nonvacuous)} vacuous={vacuous_count}"
    )

    print("\n--- basis (complete, including vacuous premises) ---")
    for premise, conclusion in all_basis:
        print(f"{{{','.join(sorted(premise))}}} => {{{','.join(sorted(conclusion))}}}")

    all_failures = completeness_failures(ctx, all_basis)
    nonvacuous_failures = completeness_failures(ctx, nonvacuous)
    print(f"\ncompleteness_failures_all={len(all_failures)}")
    print(f"completeness_failures_nonvacuous={len(nonvacuous_failures)}")
    print(
        "nonvacuous_failures_all_empty_extent="
        f"{all(not extent(ctx, a) for a in nonvacuous_failures)}"
    )


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    dedup = build_reduced_context(build_scaled_context())
    report(dedup, "dedup context")

    minimal = build_irredundant_context(dedup)
    if minimal is not None:
        report(minimal, "irredundant context")


if __name__ == "__main__":
    main()
