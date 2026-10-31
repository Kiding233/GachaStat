#!/usr/bin/env python3
"""Generate docs/assets/theory-map.svg without a TeX engine.

The LaTeX source of the same diagram is docs/assets/theory-map.tex.
Run from the repository root:

    python tools/theory_map_svg.py

The script uses only the Python standard library and writes UTF-8 SVG.
Presentation attributes are inline so the file renders in viewers that do
not support embedded CSS.
"""

from __future__ import annotations

import html
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "assets" / "theory-map.svg"

WIDTH = 1500
HEIGHT = 820
FONT = "Microsoft YaHei, Segoe UI, Arial, sans-serif"


def esc(value: str) -> str:
    return html.escape(value, quote=True)


def text(
    x: float,
    y: float,
    value: str,
    size: int = 20,
    fill: str = "#1f2d3d",
    anchor: str = "middle",
    weight: str = "normal",
) -> str:
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" '
        f'font-weight="{weight}" text-anchor="{anchor}" '
        f'dominant-baseline="middle">{esc(value)}</text>'
    )


def box(x: float, y: float, w: float, h: float, lines: list[str]) -> list[str]:
    parts = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" '
        'fill="#eef4ff" stroke="#4a6fa5" stroke-width="2"/>'
    ]
    line_h = 28
    start = y + h / 2 - (len(lines) - 1) * line_h / 2
    for i, line in enumerate(lines):
        parts.append(text(x + w / 2, start + i * line_h, line))
    return parts


def info_box(
    x: float, y: float, w: float, h: float, title: str, lines: list[str]
) -> list[str]:
    parts = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" '
        'fill="#f7fbf7" stroke="#4a7a5a" stroke-width="2"/>',
        text(x + 20, y + 30, title, weight="bold", anchor="start"),
    ]
    for i, line in enumerate(lines):
        parts.append(
            text(x + 20, y + 66 + i * 28, line, 18, "#333333", "start")
        )
    return parts


def arrow(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    label: str | None = None,
    sub: str | None = None,
) -> list[str]:
    parts = [
        f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
        'stroke="#333333" stroke-width="2" '
        'marker-end="url(#arrow)"/>'
    ]
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    if label:
        parts.append(text(mx, my - 14, label, 16, "#333333"))
    if sub:
        parts.append(text(mx, my + 18, sub, 14, "#555555"))
    return parts


def build() -> str:
    parts: list[str] = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" '
        f'height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" '
        f'font-family="{FONT}">',
        "<defs>",
        '<marker id="arrow" markerWidth="10" markerHeight="10" refX="9" '
        'refY="3" orient="auto" markerUnits="strokeWidth">',
        '<path d="M0,0 L0,6 L9,3 z" fill="#333333"/>',
        "</marker>",
        "</defs>",
        f'<rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" fill="#ffffff"/>',
        text(
            60,
            48,
            "核心图：机制、轨道分布与统计层",
            30,
            "#1f2d3d",
            "start",
            "bold",
        ),
        text(
            60,
            84,
            "机制 (S, A, μ0, Kθ) 生成轨道分布；轨道映射 Φ 压成特征；"
            "统计泛函 T 汇总为目标。",
            18,
            "#555555",
            "start",
        ),
    ]

    parts += box(40, 140, 230, 80, ["机制", "(S, A, μ0, Kθ)"])
    parts += box(330, 140, 270, 80, ["轨道分布", "P(θ,π) ∈ M(X)"])
    parts += box(670, 140, 280, 80, ["诱导特征分布", "Φ*P(θ,π) ∈ M(Y)"])
    parts += box(1020, 140, 340, 80, ["目标", "τ(P)=T(Φ*P) ∈ Z"])
    parts += box(330, 360, 270, 80, ["经验轨道分布", "P_N ∈ M(X)"])
    parts += box(670, 360, 280, 80, ["经验特征分布", "Φ*P_N ∈ M(Y)"])
    parts += box(1020, 360, 340, 80, ["估计量", "T(Φ*P_N) ∈ Z"])

    parts += arrow(270, 180, 330, 180, "机制", "Kθ, π")
    parts += arrow(600, 180, 670, 180, "Φ*", "推前")
    parts += arrow(950, 180, 1020, 180, "T", "汇总")
    parts += arrow(465, 220, 465, 360)
    parts.append(text(481, 270, "经验化", 16, "#333333", "start"))
    parts.append(text(481, 300, "N 条轨道", 14, "#555555", "start"))
    parts += arrow(600, 400, 670, 400, "Φ*", "推前")
    parts += arrow(950, 400, 1020, 400, "T", "汇总")

    parts.append(text(465, 118, "X = S^N0", 15, "#555555"))
    parts.append(text(810, 294, "Φ: X → Y", 15, "#555555"))
    parts.append(text(1190, 118, "T: M(Y) → Z", 15, "#555555"))

    parts += info_box(
        50,
        530,
        650,
        190,
        "合法复合",
        [
            "Φ2∘Φ1: X → Y1 → Y2",
            "h∘Φ: X → Y → R",
            "T∘Φ*: M(X) → M(Y) → Z",
            "T∘Φ*∘P_N: 样本 → Z",
        ],
    )
    parts += info_box(
        760,
        530,
        650,
        190,
        "方块交换",
        [
            "Φ*P_N = (1/N) Σ δ_{Φ(x_i)}",
            "T(Φ*P): 目标",
            "T(Φ*P_N): 估计量",
        ],
    )

    parts.append(
        text(
            60,
            780,
            "状态过程 S_t 是坐标过程；轨道分布 P 是主对象。",
            18,
            "#555555",
            "start",
        )
    )
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main() -> None:
    OUT.write_text(build(), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
