"""概率参数分区的冗余审计。

运行：
    python tools/research/probability_parameter_audit.py

本脚本只读内置参数表，不修改任何文件。
它检查：
1. 概率参数分箱是否产生机制背景之外的新外延；
2. 概率参数分区的概念外延是否已在机制格中出现。
"""

from __future__ import annotations

import sys

from formal_context import Context, all_concepts, extent
from scaled_prob_context import build_prob_context
from scaled_real_context import build_mechanism_context


def _extent_of(ctx: Context, attr: str) -> frozenset[str]:
    return extent(ctx, frozenset({attr}))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    prob = build_prob_context()
    mechanism = build_mechanism_context()
    mechanism_extents = {
        attr: _extent_of(mechanism, attr) for attr in mechanism.attributes
    }
    concepts = all_concepts(prob)

    print(
        f"context={prob.name} models={len(prob.objects)} "
        f"attributes={len(prob.attributes)} concepts={len(concepts)}"
    )

    redundant = 0
    new_attribute_extents = 0
    for attr in prob.attributes:
        ext = _extent_of(prob, attr)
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

    print(f"\nredundant_attributes={redundant}/{len(prob.attributes)}")
    print(f"new_attribute_extents={new_attribute_extents}")
    print(
        f"concepts={len(concepts)} "
        f"new_concept_extents={len(new_concepts)}"
    )
    for ext in new_concepts:
        print(f"  new_concept_extent={sorted(ext)}")


if __name__ == "__main__":
    main()
