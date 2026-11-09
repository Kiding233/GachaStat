"""计算约简背景的 Duquenne-Guigues 蕴含基，并验证完备性。

运行：
    python tools/research/implication_basis.py

本脚本只读 16 章的约简背景，不修改任何文件。
"""

from __future__ import annotations

import sys
from itertools import combinations

from attribute_analysis import build_reduced_context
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
            if all(
                q_closure <= p
                for q, q_closure in pseudo
                if q < p
            ):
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


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ctx = build_reduced_context(build_scaled_context())
    pseudo = compute_pseudo_intents(ctx)
    all_basis = [
        (p, p_closure - p)
        for p, p_closure in pseudo
        if p_closure - p
    ]
    basis = [
        (p, conclusion)
        for p, conclusion in all_basis
        if extent(ctx, p)
    ]
    vacuous = len(all_basis) - len(basis)

    print(
        f"context={ctx.name} models={len(ctx.objects)} "
        f"attributes={len(ctx.attributes)}"
    )
    print(
        f"pseudo_intents={len(pseudo)} all_implications={len(all_basis)} "
        f"nonvacuous={len(basis)} vacuous={vacuous}"
    )
    print("\n--- basis ---")
    for premise, conclusion in basis:
        print(
            f"{{{','.join(sorted(premise))}}} => "
            f"{{{','.join(sorted(conclusion))}}}"
        )

    # 完备性验证：对所有属性子集，蕴含闭包等于背景闭包
    attrs = list(ctx.attributes)

    def failures_for(implications):
        failures = []
        for size in range(len(attrs) + 1):
            for subset in combinations(attrs, size):
                a = frozenset(subset)
                if closure_by_implications(implications, a) != closure(ctx, a):
                    failures.append(a)
        return failures

    all_failures = failures_for(all_basis)
    nonvacuous_failures = failures_for(basis)
    print(f"\ncompleteness_failures_all={len(all_failures)}")
    print(f"completeness_failures_nonvacuous={len(nonvacuous_failures)}")


if __name__ == "__main__":
    main()
