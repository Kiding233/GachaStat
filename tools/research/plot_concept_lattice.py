"""绘制形式背景的概念格 Hasse 图。

运行：
    python tools/research/plot_concept_lattice.py

输出：
    docs/理论体系/新体系/图-概念格-code.png
    docs/理论体系/新体系/图-概念格-toy.png

本脚本只读内置矩阵，生成图片，不修改理论正文。
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from formal_context import CODE, PITY, TOY, Context, all_concepts

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "docs" / "理论体系" / "新体系"

NODE_W = 210
NODE_H = 72
X_GAP = 40
Y_GAP = 120
MARGIN_X = 40
MARGIN_Y = 70


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in ("arial.ttf", "C:/Windows/Fonts/arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _short(text: frozenset[str], limit: int = 5) -> str:
    items = sorted(text)
    if len(items) <= limit:
        return ",".join(items)
    return ",".join(items[:limit]) + ",..."


def draw_context(ctx: Context, out_path: Path) -> None:
    concepts = all_concepts(ctx)
    by_rank: dict[int, list[tuple[frozenset[str], frozenset[str]]]] = {}
    for concept in concepts:
        by_rank.setdefault(len(concept[0]), []).append(concept)

    ranks = sorted(by_rank, reverse=True)  # 顶层在上
    positions: dict[tuple[frozenset[str], frozenset[str]], tuple[int, int]] = {}
    max_row = max(len(v) for v in by_rank.values())
    width = max(900, MARGIN_X * 2 + max_row * (NODE_W + X_GAP))
    height = MARGIN_Y + len(ranks) * (NODE_H + Y_GAP) + 40

    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    title_font = _font(20)
    label_font = _font(13)
    small_font = _font(11)

    title = f"Concept lattice: {ctx.name} context, {len(ctx.objects)} models, {len(ctx.attributes)} sentences"
    draw.text((MARGIN_X, 20), title, fill="black", font=title_font)

    for row_index, rank in enumerate(ranks):
        row = by_rank[rank]
        row_width = len(row) * NODE_W + (len(row) - 1) * X_GAP
        start_x = (width - row_width) // 2
        y = MARGIN_Y + row_index * (NODE_H + Y_GAP)
        for col_index, concept in enumerate(row):
            x = start_x + col_index * (NODE_W + X_GAP)
            positions[concept] = (x, y)

    # 先画边，后画节点
    for lower, (lx, ly) in positions.items():
        for upper, (ux, uy) in positions.items():
            if lower[0] < upper[0]:
                # 只画覆盖边
                if not any(
                    lower[0] < middle[0] < upper[0]
                    for middle in concepts
                ):
                    x1 = lx + NODE_W // 2
                    y1 = ly
                    x2 = ux + NODE_W // 2
                    y2 = uy + NODE_H
                    draw.line((x1, y1, x2, y2), fill="#666666", width=2)
                    # 箭头
                    draw.polygon(
                        [(x2, y2), (x2 - 5, y2 + 10), (x2 + 5, y2 + 10)],
                        fill="#666666",
                    )

    for index, concept in enumerate(concepts, start=1):
        a, b = concept
        x, y = positions[concept]
        fill = "#eef5ff"
        outline = "#3b6ea5"
        if len(a) == len(ctx.objects):
            fill = "#e8f7ee"
            outline = "#2f7d4f"
        elif not a:
            fill = "#f2f2f2"
            outline = "#888888"
        draw.rounded_rectangle(
            (x, y, x + NODE_W, y + NODE_H),
            radius=8,
            fill=fill,
            outline=outline,
            width=2,
        )
        draw.text((x + 8, y + 6), f"C{index:02d}", fill="#222222", font=label_font)
        draw.text(
            (x + 8, y + 25),
            "intent: " + _short(b),
            fill="#222222",
            font=small_font,
        )
        draw.text(
            (x + 8, y + 45),
            "extent: " + _short(a),
            fill="#555555",
            font=small_font,
        )

    image.save(out_path)
    print(f"saved {out_path} ({width}x{height}, concepts={len(concepts)})")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    draw_context(CODE, OUT_DIR / "图-概念格-code.png")
    draw_context(PITY, OUT_DIR / "图-概念格-pity.png")
    draw_context(TOY, OUT_DIR / "图-概念格-toy.png")


if __name__ == "__main__":
    main()
