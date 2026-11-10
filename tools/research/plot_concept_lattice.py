"""绘制形式背景的概念格 Hasse 图。

运行：
    python tools/research/plot_concept_lattice.py

输出：
    docs/理论体系/新体系/图-概念格-*.png

本脚本只读内置矩阵，生成图片，不修改理论正文。

与 v1 的差别：节点标签先列非常值谓词，再列常值谓词的数量，避免
所有节点都显示同一串 S1,S10,S11,...；文字按像素宽度截断，不再溢出节点。
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from attribute_analysis import build_reduced_context
from formal_context import (
    CODE,
    PITY,
    REAL4,
    REAL4_FINE,
    TOY,
    Context,
    all_concepts,
)
from formal_context_enum import all_concepts_by_attributes, build_context
from scaled_prob_context import build_prob_context
from scaled_real_context import build_mechanism_context, build_scaled_context

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "docs" / "理论体系" / "新体系"

MARGIN_X = 40
MARGIN_Y = 70


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("arial.ttf", "C:/Windows/Fonts/arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _text_width(draw: ImageDraw.ImageDraw, text: str, font) -> int:
    box = draw.textbbox((0, 0), text, font=font)
    return box[2] - box[0]


def _fit_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    font,
    max_width: int,
    max_lines: int,
) -> list[str]:
    """按像素宽度折行，优先在逗号处断；放不下时末行加省略号。"""
    lines: list[str] = []
    rest = text
    while rest and len(lines) < max_lines:
        lo, hi = 0, len(rest)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if _text_width(draw, rest[:mid], font) <= max_width:
                lo = mid
            else:
                hi = mid - 1
        if lo == 0:
            break
        if lo >= len(rest):
            lines.append(rest)
            rest = ""
            break
        cut = rest.rfind(",", 0, lo + 1)
        if 0 < cut < lo:
            lines.append(rest[:cut])
            rest = rest[cut + 1 :]
        else:
            lines.append(rest[:lo])
            rest = rest[lo:]
    if rest:
        last = lines[-1] if lines else ""
        while last and _text_width(draw, last + "...", font) > max_width:
            last = last[:-1]
        if lines:
            lines[-1] = last + "..."
        else:
            lines = [last + "..."]
    return lines


def _label_text(
    intent: frozenset[str],
    constant: frozenset[str],
    limit: int = 8,
) -> str:
    """非常值谓词在前，常值谓词只报数量。"""
    nonconstant = sorted(attr for attr in intent if attr not in constant)
    hidden = len(intent) - len(nonconstant)
    items = nonconstant[:limit]
    if len(nonconstant) > limit:
        items.append(f"+{len(nonconstant) - limit}")
    if hidden:
        items.append(f"const{hidden}")
    return ",".join(items) if items else "none"


def cover_edges(
    concepts: list[tuple[frozenset[str], frozenset[str]]],
) -> list[
    tuple[
        tuple[frozenset[str], frozenset[str]],
        tuple[frozenset[str], frozenset[str]],
    ]
]:
    edges = []
    for lower in concepts:
        for upper in concepts:
            if lower[0] < upper[0] and not any(
                lower[0] < middle[0] < upper[0] for middle in concepts
            ):
                edges.append((lower, upper))
    return edges


def order_rows(
    concepts: list[tuple[frozenset[str], frozenset[str]]],
    edges: list[
        tuple[
            tuple[frozenset[str], frozenset[str]],
            tuple[frozenset[str], frozenset[str]],
        ]
    ],
) -> list[list[tuple[frozenset[str], frozenset[str]]]]:
    """按层排序，用重心法减少交叉。"""
    by_rank: dict[int, list[tuple[frozenset[str], frozenset[str]]]] = {}
    for concept in concepts:
        by_rank.setdefault(len(concept[0]), []).append(concept)
    rows = [sorted(by_rank[r]) for r in sorted(by_rank, reverse=True)]
    if len(rows) <= 2:
        return rows

    parents: dict[
        tuple[frozenset[str], frozenset[str]],
        list[tuple[frozenset[str], frozenset[str]]],
    ] = {}
    children: dict[
        tuple[frozenset[str], frozenset[str]],
        list[tuple[frozenset[str], frozenset[str]]],
    ] = {}
    for lower, upper in edges:
        parents.setdefault(lower, []).append(upper)
        children.setdefault(upper, []).append(lower)

    for _ in range(4):
        index = {
            concept: (row_index, col_index)
            for row_index, row in enumerate(rows)
            for col_index, concept in enumerate(row)
        }
        for row_index in range(1, len(rows)):

            def parent_key(concept):
                ps = parents.get(concept, [])
                if not ps:
                    return index[concept][1]
                return sum(index[p][1] for p in ps) / len(ps)

            rows[row_index].sort(key=parent_key)
        index = {
            concept: (row_index, col_index)
            for row_index, row in enumerate(rows)
            for col_index, concept in enumerate(row)
        }
        for row_index in range(len(rows) - 2, -1, -1):

            def child_key(concept):
                cs = children.get(concept, [])
                if not cs:
                    return index[concept][1]
                return sum(index[c][1] for c in cs) / len(cs)

            rows[row_index].sort(key=child_key)
    return rows


def concepts_for(ctx: Context) -> list[tuple[frozenset[str], frozenset[str]]]:
    if len(ctx.attributes) <= 18:
        return all_concepts_by_attributes(ctx)
    return all_concepts(ctx)


def draw_context(ctx: Context, out_path: Path) -> None:
    concepts = concepts_for(ctx)
    edges = cover_edges(concepts)
    rows = order_rows(concepts, edges)

    all_objects = frozenset(ctx.objects)
    constant = frozenset(
        attr
        for attr in ctx.attributes
        if all(attr in ctx.incidence[obj] for obj in ctx.objects)
        or all(attr not in ctx.incidence[obj] for obj in ctx.objects)
    )

    compact = len(concepts) > 20
    node_w = 210 if compact else 280
    node_h = 62 if compact else 84
    x_gap = 18 if compact else 30
    y_gap = 92 if compact else 126
    label_font = _font(11 if compact else 13)
    small_font = _font(9 if compact else 11)
    title_font = _font(17 if compact else 20)

    max_row = max(len(row) for row in rows)
    width = max(1100, MARGIN_X * 2 + max_row * (node_w + x_gap))
    height = MARGIN_Y + len(rows) * (node_h + y_gap) + 30

    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    title = (
        f"Concept lattice: {ctx.name} context, "
        f"{len(ctx.objects)} models, {len(ctx.attributes)} predicates, "
        f"{len(concepts)} concepts, {len(constant)} constant"
    )
    draw.text((MARGIN_X, 20), title, fill="black", font=title_font)

    positions: dict[tuple[frozenset[str], frozenset[str]], tuple[int, int]] = {}
    for row_index, row in enumerate(rows):
        row_width = len(row) * node_w + (len(row) - 1) * x_gap
        start_x = (width - row_width) // 2
        y = MARGIN_Y + row_index * (node_h + y_gap)
        for col_index, concept in enumerate(row):
            x = start_x + col_index * (node_w + x_gap)
            positions[concept] = (x, y)

    for lower, upper in edges:
        lx, ly = positions[lower]
        ux, uy = positions[upper]
        x1 = lx + node_w // 2
        y1 = ly
        x2 = ux + node_w // 2
        y2 = uy + node_h
        draw.line((x1, y1, x2, y2), fill="#777777", width=1 if compact else 2)

    for index, concept in enumerate(concepts, start=1):
        a, b = concept
        x, y = positions[concept]
        fill = "#eef5ff"
        outline = "#3b6ea5"
        if a == all_objects:
            fill = "#e8f7ee"
            outline = "#2f7d4f"
        elif not a:
            fill = "#f2f2f2"
            outline = "#888888"
        draw.rounded_rectangle(
            (x, y, x + node_w, y + node_h),
            radius=6,
            fill=fill,
            outline=outline,
            width=1 if compact else 2,
        )
        draw.text((x + 6, y + 3), f"C{index:02d}", fill="#222222", font=label_font)
        intent_text = _label_text(b, constant, 6 if compact else 8)
        intent_lines = _fit_text(
            draw, intent_text, small_font, node_w - 12, 2 if compact else 3
        )
        cursor = y + (16 if compact else 20)
        for line in intent_lines:
            draw.text((x + 6, cursor), line, fill="#222222", font=small_font)
            cursor += 12 if compact else 14
        extent_text = ",".join(sorted(a)) if a else "empty"
        prefix = "extent: "
        extent_width = node_w - 12 - _text_width(draw, prefix, small_font)
        extent_lines = _fit_text(draw, extent_text, small_font, extent_width, 1)
        draw.text(
            (x + 6, y + node_h - 16),
            prefix + extent_lines[0],
            fill="#555555",
            font=small_font,
        )

    image.save(out_path)
    print(
        f"saved {out_path} "
        f"({width}x{height}, concepts={len(concepts)}, edges={len(edges)}, "
        f"constant={len(constant)})"
    )


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    draw_context(CODE, OUT_DIR / "图-概念格-code.png")
    draw_context(PITY, OUT_DIR / "图-概念格-pity.png")
    draw_context(REAL4, OUT_DIR / "图-概念格-real4.png")
    draw_context(REAL4_FINE, OUT_DIR / "图-概念格-real4-fine.png")
    draw_context(build_scaled_context(), OUT_DIR / "图-概念格-real-scaled.png")
    draw_context(
        build_reduced_context(build_scaled_context()),
        OUT_DIR / "图-概念格-real-scaled-reduced.png",
    )
    draw_context(
        build_mechanism_context(),
        OUT_DIR / "图-概念格-real-mechanism.png",
    )
    draw_context(
        build_prob_context(),
        OUT_DIR / "图-概念格-real-prob.png",
    )
    draw_context(TOY, OUT_DIR / "图-概念格-toy.png")
    draw_context(build_context(), OUT_DIR / "图-概念格-enum40.png")


if __name__ == "__main__":
    main()
