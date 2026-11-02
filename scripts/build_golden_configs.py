"""Golden 配置生成器。

用户 2026-11-02 裁定：
- 一个维度对应**一组配置**（组内每个选项一个配置）；
- 测试配置也不能过度简化：池结构、概率分布、时间轴、资源曲线、目标卡、绑定都要接近真实；
- 一个池子只配一条保底；多个 banner 每个一池（保证每个池都能被抽到）；
- 另有一组「真实形态」配置 + 「一个 banner 多池」的专项配置。

用法：python scripts/build_golden_configs.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'tests', 'fixtures', 'golden_configs')
os.makedirs(OUT, exist_ok=True)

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

# 真实池结构：1 UP + 6 常驻 SSR + 6 SR + 6 R
def _cards(up_id):
    out = [(up_id, 'ssr')]
    out += [('std_ssr_%d' % i, 'ssr') for i in range(1, 7)]
    out += [('sr_%d' % i, 'sr') for i in range(1, 7)]
    out += [('r_%d' % i, 'r') for i in range(1, 7)]
    return out


def _rewards(up_id):
    r = [(up_id, 0.01, 'ssr', True)]
    r += [('std_ssr_%d' % i, 0.01 / 6, 'ssr', False) for i in range(1, 7)]
    r += [('sr_%d' % i, 0.13 / 6, 'sr', False) for i in range(1, 7)]
    r += [('r_%d' % i, 0.85 / 6, 'r', False) for i in range(1, 7)]
    return r


def _targets(up_id, pool_ids):
    L = ['[[targets]]', 'card_id = "%s"' % up_id, 'quantity = 1',
         'pool_ids = [%s]' % ', '.join('"%s"' % p for p in pool_ids), '']
    return L


def _head(cards, initial=30000, gain_days=60):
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
    if gain_days:
        L.append('[resources]')
        L.append('gain_rules = [')
        L.append('    { type = "every_n_days", param = "1", gains = { draw_resource = %d } },' % gain_days)
        L.append(']')
        L.append('')
    return L


def _pool(bid, name, start, end, rewards, cost='draw_resource:160',
          batch_size=None, excludes=False):
    L = ['[[banner]]', 'id = "%s"' % bid, 'name = "%s"' % name,
         'start_day = %d' % start, 'end_day = %d' % end, '',
         '[[banner.pool]]', 'id = "main"', 'cost = "%s"' % cost]
    if batch_size is not None:
        L.append('batch_size = %d' % batch_size)
    if excludes:
        L.append('excludes_all_pity = true')
    L.append('')
    for cid, prob, rar, feat in rewards:
        L.append('[[banner.pool.reward]]')
        L.append('card_id = "%s"' % cid)
        L.append('probability = %.6f' % prob)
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


def _write(name, lines):
    path = os.path.join(OUT, name)
    with open(path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    return path


# ── 维度 A：保底类型（13 个配置，其余结构完整）──
def build_a_pity_types():
    paths = []
    for bt, kw in PITY_TYPES:
        up = 'up_%s' % bt
        L = _head(_cards(up))
        L += _targets(up, ['b1.main', 'b2.main', 'b3.main'])
        # 3 个 banner 依次开启，每个一池；保底只绑 b1（只测该类型）
        for i, bid in enumerate(('b1', 'b2', 'b3')):
            L += _pool(bid, '%s 池%d' % (bt, i + 1), i * 21, (i + 1) * 21, _rewards(up))
        extra = dict(kw)
        if bt in ('targeted', 'targeted_soft'):
            extra['selected_card_init'] = up
        L += _pity('p_%s' % bt, bt, ['b1.main'], extra)
        paths.append(_write('a_%s.toml' % bt, L))
    return paths


# ── 维度 B：停止条件（7 个配置，每个一种）──
def build_b_stop_conditions():
    cases = [
        ('fixed_action_count', '[stop_condition]\nmode = "all"\n\n'
                               '[[stop_condition.conditions]]\ntype = "fixed_action_count"\nmax_draws = 50'),
        ('resource_threshold', '[stop_condition]\nmode = "all"\n\n'
                               '[[stop_condition.conditions]]\ntype = "resource_threshold"\n'
                               'resource = "draw_resource"\noperator = "<="\nthreshold = 20000.0'),
        ('target_acquired', '[stop_condition]\nmode = "all"\n\n'
                            '[[stop_condition.conditions]]\ntype = "target_acquired"\n'
                            'target_id = "up_hard"\nquantity = 1'),
        ('last_draw_card', '[stop_condition]\nmode = "all"\n\n'
                           '[[stop_condition.conditions]]\ntype = "last_draw_card"\n'
                           'card_id = "up_hard"'),
        ('time_limit', '[stop_condition]\nmode = "all"\n\n'
                       '[[stop_condition.conditions]]\ntype = "time_limit"\nmax_time = 432000.0'),
        ('compound', '[stop_condition]\nmode = "any"\n\n'
                     '[[stop_condition.conditions]]\ntype = "fixed_action_count"\nmax_draws = 80\n\n'
                     '[[stop_condition.conditions]]\ntype = "resource_threshold"\n'
                     'resource = "draw_resource"\noperator = "<="\nthreshold = 25000.0'),
        ('not_node', '[stop_condition]\nmode = "all"\n\n'
                     '[[stop_condition.conditions]]\nmode = "not"\n\n'
                     '[[stop_condition.conditions.conditions]]\ntype = "fixed_action_count"\nmax_draws = 50\n\n'
                     '[[stop_condition.conditions]]\ntype = "target_acquired"\n'
                     'target_id = "up_hard"\nquantity = 1'),
    ]
    paths = []
    for name, sc in cases:
        up = 'up_hard'
        L = _head(_cards(up))
        L += _targets(up, ['b1.main'])
        L += _pool('b1', '停止条件 %s 池' % name, 0, 21, _rewards(up))
        L += _pity('p_hard', 'hard', ['b1.main'], {'threshold': 90})
        L.append('')
        L.extend(sc.split('\n'))
        L.append('')
        paths.append(_write('b_%s.toml' % name, L))
    return paths


if __name__ == '__main__':
    ps = build_a_pity_types() + build_b_stop_conditions()
    print('generated', len(ps), 'configs')