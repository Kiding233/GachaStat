"""Golden 配置生成器。

用户 2026-11-02 裁定的结构：
- 一个维度对应**一组配置**（组内每个选项一个配置，语义单一、差异可归因）；
- 另有一组「真实形态」配置：各种机制的合理组合；
- 一个池子只配一条保底；多个 banner 每个一池（保证每个池都能被抽到），
  另单独测「一个 banner 多池」。

用法：python scripts/build_golden_configs.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'tests', 'fixtures', 'golden_configs')
os.makedirs(OUT, exist_ok=True)

# 13 种保底类型 + 参数（合法键集见 config_toml._PITY_TYPE_KEYS）
PITY_TYPES = [
    ('soft_interval', {'start': 74, 'end': 90}),
    ('soft_additive', {'start': 74, 'increment': 0.01}),
    ('soft_step', {'deltas': '[[74, 0.0625], [90, 0.0]]'}),
    ('hard', {'threshold': 90}),
    ('hard_exclude_owned_skip', {'threshold': 90}),
    ('hard_exclude_owned_any', {'threshold': 90}),
    ('rotating', {}),
    ('rotating_inverse', {}),
    ('rotating_soft', {'start': 74, 'end': 90}),
    ('rotating_cr', {'cr_base_rate': 0.018}),
    ('rotating_cr_soft', {'cr_base_rate': 0.018, 'start': 74, 'end': 90}),
    ('targeted', {'fate_threshold': 1}),
    ('targeted_soft', {'fate_threshold': 1, 'start': 74, 'end': 90}),
]


def _write(name, lines):
    path = os.path.join(OUT, name)
    with open(path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    return path


def _head(cards, initial=300000, gain=None):
    """公共头：meta/rarities/card/资源初值。"""
    L = ['# 生成器：scripts/build_golden_configs.py（勿手改）',
         '',
         '[meta]',
         'version = "2.3.0"',
         '',
         '[rarities]',
         'ranks = [["SSR"], ["SR"], ["R"]]',
         '',
         'card = [']
    for cid, rar in cards:
        L.append('    { card_id = "%s", name = "%s", rarity = "%s", initial_count = 0 },' % (cid, cid, rar))
    L.append(']')
    L.append('')
    L.append('[resources.initial]')
    L.append('draw_resource = %d' % initial)
    L.append('')
    if gain:
        L.append('[resources]')
        L.append('gain_rules = [')
        for g in gain:
            L.append('    ' + g + ',')
        L.append(']')
        L.append('')
    return L


def _pool(bid, name, start, end, rewards, cost='draw_resource:160',
          batch_size=None, excludes=False, epitomizable=None):
    """单 banner 单池的段。"""
    L = ['[[banner]]', 'id = "%s"' % bid, 'name = "%s"' % name,
         'start_day = %d' % start, 'end_day = %d' % end, '',
         '[[banner.pool]]', 'id = "main"', 'cost = "%s"' % cost]
    if batch_size is not None:
        L.append('batch_size = %d' % batch_size)
    if excludes:
        L.append('excludes_all_pity = true')
    if epitomizable:
        L.append('epitomizable_cards = [%s]' % ', '.join('"%s"' % c for c in epitomizable))
    L.append('')
    for cid, prob, rar, feat in rewards:
        L.append('[[banner.pool.reward]]')
        L.append('card_id = "%s"' % cid)
        L.append('probability = %s' % prob)
        L.append('rarity = "%s"' % rar)
        L.append('featured = %s' % ('true' if feat else 'false'))
        L.append('')
    return L


def _pity(name, btype, pools, extra=None, scope='ssr'):
    L = ['[[pity]]', 'name = "%s"' % name, 'type = "%s"' % btype,
         'scope = "%s"' % scope, 'pools = [%s]' % ', '.join('"%s"' % p for p in pools)]
    for k, v in (extra or {}).items():
        if isinstance(v, str) and v.startswith('['):
            L.append('%s = %s' % (k, v))
        elif isinstance(v, str):
            L.append('%s = "%s"' % (k, v))
        else:
            L.append('%s = %s' % (k, v))
    L.append('')
    return L

# ── 维度 A：保底类型（13 个配置）──
def build_a_pity_types():
    paths = []
    for bt, kw in PITY_TYPES:
        up = 'up_%s' % bt
        cards = [(up, 'ssr'), ('std_ssr_a', 'ssr'), ('std_ssr_b', 'ssr'),
                 ('sr_a', 'sr'), ('sr_b', 'sr'), ('r_a', 'r')]
        L = _head(cards)
        L += _pool('b_main', '%s 池' % bt, 0, 21, [
            (up, 0.2, 'ssr', True),
            ('std_ssr_a', 0.05, 'ssr', False),
            ('std_ssr_b', 0.05, 'ssr', False),
            ('sr_a', 0.3, 'sr', False),
            ('sr_b', 0.3, 'sr', False),
            ('r_a', 0.1, 'r', False),
        ])
        extra = dict(kw)
        if bt in ('targeted', 'targeted_soft'):
            extra['selected_card_init'] = up
        L += _pity('p_%s' % bt, bt, ['b_main.main'], extra)
        paths.append(_write('a_%s.toml' % bt, L))
    return paths


if __name__ == '__main__':
    ps = build_a_pity_types()
    print('generated', len(ps), 'configs')