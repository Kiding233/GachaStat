"""提取早期问题地图 `理论参考.svg` 的文本标签与说明。

运行：
    python tools/research/svg_problem_map.py

本脚本只读 SVG，不修改任何文件。
它不是正式测试；它是问题目录重建的探针。
"""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_SVG = _ROOT / '理论参考.svg'


def main() -> None:
    sys.stdout.reconfigure(encoding='utf-8')
    root = ET.parse(_SVG).getroot()

    texts = [
        e.text.strip()
        for e in root.iter()
        if e.tag.endswith('text') and e.text and e.text.strip()
    ]
    details = [
        e.get('data-details').strip()
        for e in root.iter()
        if e.get('data-details') and e.get('data-details').strip()
    ]

    unique_texts = []
    for text in texts:
        if text not in unique_texts:
            unique_texts.append(text)

    print(f'text_nodes={len(texts)} unique_texts={len(unique_texts)} details={len(details)}')
    print('\n--- unique text labels ---')
    print('\n'.join(unique_texts))
    print('\n--- details ---')
    print('\n'.join(details))


if __name__ == '__main__':
    main()
