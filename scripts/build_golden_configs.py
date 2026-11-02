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
    L.append('[resources.defs]')
    L.append('draw_resource = "抽卡资源"')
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


# ── 维度 D：world 机制（每个配置一个机制）──
def build_d_world():
    paths = []
    base_cards = _cards('up_hard')
    # D1：十连批大小
    L = _head(base_cards)
    L += _targets('up_hard', ['b1.main'])
    L += _pool('b1', '十连池', 0, 21, _rewards('up_hard'), batch_size=10)
    L += _pity('p_hard', 'hard', ['b1.main'], {'threshold': 90})
    paths.append(_write('d_batch_size.toml', L))
    # D2：保底旁路池
    L = _head(base_cards)
    L += _targets('up_hard', ['b1.main'])
    L += _pool('b1', '旁路池', 0, 21, _rewards('up_hard'), excludes=True)
    L += _pity('p_hard', 'hard', ['b1.main'], {'threshold': 90})
    paths.append(_write('d_excludes_pity.toml', L))
    # D3：里程碑（每 10 抽送 1 个兑换币 + 第 300 抽送一次）
    L = _head(base_cards)
    L += _targets('up_hard', ['b1.main'])
    L += _pool('b1', '里程碑池', 0, 21, _rewards('up_hard'))
    L += _pity('p_hard', 'hard', ['b1.main'], {'threshold': 90})
    L.append('')
    L.append('[[milestone]]')
    L.append('name = "every10"')
    L.append('threshold = 10')
    L.append('repeat = true')
    L.append('max_triggers = 0')
    L.append('banner = ""')
    L.append('')
    L.append('[milestone.bonus_reward.resources]')
    L.append('draw_resource = 100')
    L.append('')
    paths.append(_write('d_milestone.toml', L))
    # D4：资源到期转换
    L = _head(base_cards)
    L += _targets('up_hard', ['b1.main'])
    L += _pool('b1', '资源到期池', 0, 21, _rewards('up_hard'))
    L += _pity('p_hard', 'hard', ['b1.main'], {'threshold': 90})
    L.append('')
    L.append('[resources.lifecycle]')
    L.append('enabled = true')
    L.append('rules = [')
    L.append('    { resource_id = "draw_resource", expire_at = 21, on_expire = { clear = true } },')
    L.append(']')
    L.append('')
    paths.append(_write('d_resource_lifecycle.toml', L))
    return paths


# ── 维度 E：保底绑定点（每个配置一种）──
def build_e_binding():
    paths = []
    # E1：通配绑定
    L = _head(_cards('up_hard'))
    L += _targets('up_hard', ['b1.main'])
    L += _pool('b1', '通配池', 0, 21, _rewards('up_hard'))
    L += _pity('p_wild', 'hard', ['*'], {'threshold': 90})
    paths.append(_write('e_wildcard.toml', L))
    # E2：depends_on 链（p_base 触发后 p_dep 才激活）
    L = _head(_cards('up_hard'))
    L += _targets('up_hard', ['b1.main'])
    L += _pool('b1', '依赖池', 0, 21, _rewards('up_hard'))
    L += _pity('p_base', 'hard', ['b1.main'], {'threshold': 60})
    L.append('[[pity]]')
    L.append('name = "p_dep"')
    L.append('type = "soft_interval"')
    L.append('scope = "ssr"')
    L.append('pools = ["b1.main"]')
    L.append('start = 74')
    L.append('end = 90')
    L.append('')
    L.append('[pity.lifecycle]')
    L.append('depends_on = "p_base"')
    L.append('')
    paths.append(_write('e_depends_on.toml', L))
    return paths


# ── 维度 G：一个 banner 多池 ──
def build_g_multipool():
    L = _head(_cards('up_hard'))
    L += _targets('up_hard', ['b_main.main', 'b_main.secondary'])
    L.append('[[banner]]')
    L.append('id = "b_main"')
    L.append('name = "多池 banner"')
    L.append('start_day = 0')
    L.append('end_day = 21')
    L.append('')
    for pid in ('main', 'secondary'):
        L.append('[[banner.pool]]')
        L.append('id = "%s"' % pid)
        L.append('cost = "draw_resource:160"')
        L.append('')
        for cid, prob, rar, feat in _rewards('up_hard'):
            L.append('[[banner.pool.reward]]')
            L.append('card_id = "%s"' % cid)
            L.append('probability = %.6f' % prob)
            L.append('rarity = "%s"' % rar)
            L.append('featured = %s' % ('true' if feat else 'false'))
            L.append('')
    L += _pity('p_hard', 'hard', ['b_main.main'], {'threshold': 90})
    L.append('')
    L.append('[[banner.lifecycle]]')
    L.append('condition = "pool_draws"')
    L.append('pool = "main"')
    L.append('at = 50')
    L.append('action = "switch_to"')
    L.append('target = "secondary"')
    L.append('')
    return [_write('g_multipool.toml', L)]


# ── 维度 F：真实形态组合（多个机制合理组合）──
def _pool_entry(bid, name, pid, start, end, rewards, cost, batch_size=None, excludes=False):
    L = ['[[banner.pool]]', 'id = "%s"' % pid, 'cost = "%s"' % cost]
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


def build_f_realistic():
    paths = []
    # F1：角色池 + 武器池同时开启、同时结束（不同成本/独立保底）
    cards = _cards('up_char') + [('up_weapon', 'ssr')]
    L = _head(cards)
    L.append('[[targets]]')
    L.append('card_id = "up_char"')
    L.append('quantity = 1')
    L.append('pool_ids = ["b_char.main"]')
    L.append('')
    L.append('[[targets]]')
    L.append('card_id = "up_weapon"')
    L.append('quantity = 1')
    L.append('pool_ids = ["b_weapon.main"]')
    L.append('')
    L.append('[[banner]]')
    L.append('id = "b_char"')
    L.append('name = "角色池"')
    L.append('start_day = 0')
    L.append('end_day = 21')
    L.append('')
    L += _pool_entry('b_char', '角色池', 'main', 0, 21, _rewards('up_char'), 'draw_resource:160')
    L.append('[[banner]]')
    L.append('id = "b_weapon"')
    L.append('name = "武器池"')
    L.append('start_day = 0')
    L.append('end_day = 21')
    L.append('')
    L += _pool_entry('b_weapon', '武器池', 'main', 0, 21, _rewards('up_weapon'), 'draw_resource:100')
    L += _pity('p_char', 'hard', ['b_char.main'], {'threshold': 90})
    L += _pity('p_weapon', 'hard', ['b_weapon.main'], {'threshold': 80})
    paths.append(_write('f_char_weapon.toml', L))
    # F2：限定 + 常驻并行（常驻跨全程，限定只开 21 天）
    cards = _cards('up_limited')
    L = _head(cards)
    L.append('[[targets]]')
    L.append('card_id = "up_limited"')
    L.append('quantity = 1')
    L.append('pool_ids = ["b_limited.main"]')
    L.append('')
    L.append('[[banner]]')
    L.append('id = "b_limited"')
    L.append('name = "限定池"')
    L.append('start_day = 0')
    L.append('end_day = 21')
    L.append('')
    L += _pool_entry('b_limited', '限定池', 'main', 0, 21, _rewards('up_limited'), 'draw_resource:160')
    L.append('[[banner]]')
    L.append('id = "b_std"')
    L.append('name = "常驻池"')
    L.append('start_day = 0')
    L.append('end_day = 99')
    L.append('')
    L += _pool_entry('b_std', '常驻池', 'main', 0, 99, _rewards('std_ssr_1'), 'draw_resource:160')
    L += _pity('p_limited', 'hard', ['b_limited.main'], {'threshold': 90})
    paths.append(_write('f_limited_std.toml', L))
    # F3：十连 + 里程碑 + 保底
    L = _head(_cards('up_ten'))
    L += _targets('up_ten', ['b1.main'])
    L += _pool('b1', '十连+里程碑池', 0, 21, _rewards('up_ten'), batch_size=10)
    L += _pity('p_hard', 'hard', ['b1.main'], {'threshold': 90})
    L.append('')
    L.append('[[milestone]]')
    L.append('name = "every10"')
    L.append('threshold = 10')
    L.append('repeat = true')
    L.append('max_triggers = 0')
    L.append('banner = ""')
    L.append('')
    L.append('[milestone.bonus_reward.resources]')
    L.append('draw_resource = 100')
    L.append('')
    paths.append(_write('f_tenpull_milestone.toml', L))
    return paths


if __name__ == '__main__':
    ps = (build_a_pity_types() + build_b_stop_conditions()
          + build_d_world() + build_e_binding() + build_g_multipool()
          + build_f_realistic())
    print('generated', len(ps), 'configs')