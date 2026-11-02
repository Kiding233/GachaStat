"""统一 golden 基线：生成与校验。

用户 2026-11-02 裁定的标准（docs/00-meta/golden固化标准与覆盖矩阵.md）：
- golden 只保留最新行为，不设整组豁免；
- 每次涉及结果面的提交都整体重固化；
- 配置覆盖所有应测选项，每个选项至少在一个组合里出现一次；
- 一个池子只配一条保底；多个 banner 每个一池（保证每个池都能被抽到），
  另单独测「一个 banner 多池」的行为。

用法：
  python scripts/golden_baseline.py --freeze
  python scripts/golden_baseline.py --verify
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gacha_simulator.core.config_toml import load_toml  # noqa: E402
from gacha_simulator.core.strategy import STRATEGY_REGISTRY  # noqa: E402
from gacha_simulator.core.strategy_loader import load_plugin_strategies  # noqa: E402
from gacha_simulator.service.batch_simulator import (  # noqa: E402
    SimulationEnvBuilder, _build_target_set, _run_single,
)

CONFIG_DIR = ROOT / 'tests' / 'fixtures' / 'golden_configs'
GOLDEN_DIR = ROOT / 'tests' / 'fixtures' / 'golden'
SIM_START_DATE = '2026-09-12'
SEED = 42
SKIP_FIELDS = {'generated_at'}

BUILTIN = ['smart', 'pool_quota', 'pity_reserve', 'stop_on_target',
           'fixed_count', 'target_hunting', 'no_draw', 'draw_target']
PLUGIN = ['plugin/example_phased']

# 配置矩阵：维度 A = 保底类型，一组 13 个配置，每个只含一种保底。
CONFIGS = {}
for _bt in [
    'soft_interval', 'soft_additive', 'soft_step', 'hard',
    'hard_exclude_owned_skip', 'hard_exclude_owned_any',
    'rotating', 'rotating_inverse', 'rotating_soft',
    'rotating_cr', 'rotating_cr_soft', 'targeted', 'targeted_soft',
]:
    CONFIGS['a_' + _bt] = {
        'toml': 'a_%s.toml' % _bt,
        'strategies': {
            'smart': {},
            'fixed_count': {'count': 300},
        },
        'covers': '保底类型 %s' % _bt,
    }

# 配置矩阵：维度 B = 停止条件，一组 7 个配置，每个只开一种条件。
for _sc in ['fixed_action_count', 'resource_threshold', 'target_acquired',
            'last_draw_card', 'time_limit', 'compound', 'not_node']:
    CONFIGS['b_' + _sc] = {
        'toml': 'b_%s.toml' % _sc,
        'strategies': {'fixed_count': {'count': 400}},
        'covers': '停止条件 %s' % _sc,
    }



# 配置矩阵：维度 C = 策略。复用 a_hard 的池结构，跑 10 种策略。
CONFIGS['c_strategy'] = {
    'toml': 'a_hard.toml',
    'strategies': {k: {} for k in BUILTIN + PLUGIN},
    'covers': '9 种策略（8 内置 + 1 插件）',
}


# 配置矩阵：维度 D = world 机制（每个配置一个机制）。
for _d, _cover in [
    ('batch_size', '十连批大小'),
    ('excludes_pity', '保底旁路池'),
    ('milestone', '里程碑奖励'),
    ('resource_lifecycle', '资源到期转换'),
]:
    CONFIGS['d_' + _d] = {
        'toml': 'd_%s.toml' % _d,
        'strategies': {'fixed_count': {'count': 300}},
        'covers': _cover,
    }


# 配置矩阵：维度 E = 绑定点、维度 G = 一 banner 多池。
CONFIGS['e_wildcard'] = {'toml': 'e_wildcard.toml',
                         'strategies': {'fixed_count': {'count': 200}},
                         'covers': '通配绑定 pools=["*"]'}
CONFIGS['e_depends_on'] = {'toml': 'e_depends_on.toml',
                           'strategies': {'fixed_count': {'count': 200}},
                           'covers': 'depends_on 依赖链'}
CONFIGS['g_multipool'] = {'toml': 'g_multipool.toml',
                          'strategies': {'fixed_count': {'count': 200}},
                          'covers': '一 banner 多池 + lifecycle switch_to'}


# 配置矩阵：维度 F = 真实形态组合。
for _f, _cover in [
    ('char_weapon', '角色池+武器池同时开启/结束'),
    ('limited_std', '限定+常驻并行'),
    ('tenpull_milestone', '十连+里程碑+保底'),
]:
    CONFIGS['f_' + _f] = {
        'toml': 'f_%s.toml' % _f,
        'strategies': {'smart': {}, 'fixed_count': {'count': 300}},
        'covers': _cover,
    }


def _prepare(cfg_path: str):
    store = load_toml(cfg_path)
    store.sim_start_date = SIM_START_DATE
    env = SimulationEnvBuilder.from_config_store(store)
    specs = {tc.card_id: getattr(tc, 'quantity', 1) for tc in store.target_cards}
    target_set = _build_target_set(env.card_defs, specs,
                                   getattr(env, 'target_pool_ids', None))
    return env, target_set


def _run(env, target_set, key, params, seed):
    env.strategy_key = key
    env.strategy_params = dict(params or {})
    return _run_single(env, target_set, seed, env.initial_resources)


def _diff(old, new):
    return [k for k in sorted(set(old) | set(new))
            if k not in SKIP_FIELDS and old.get(k) != new.get(k)]


def freeze():
    load_plugin_strategies()
    total = 0
    for name, spec in CONFIGS.items():
        env, target_set = _prepare(str(CONFIG_DIR / spec['toml']))
        out = GOLDEN_DIR / name
        out.mkdir(parents=True, exist_ok=True)
        print(f'[{name}] {spec["covers"]}')
        for key, params in spec['strategies'].items():
            t0 = time.time()
            compact = _run(env, target_set, key, params, SEED)
            if compact is None:
                print(f'  FAIL {key} 模拟返回 None', file=sys.stderr)
                return 1
            payload = {
                'meta': {
                    'config': name,
                    'strategy_key': key,
                    'strategy_params': params,
                    'seed': SEED,
                    'sim_start_date': SIM_START_DATE,
                    'covers': spec['covers'],
                    'generated_at': time.time(),
                },
                'compact': compact.to_dict(),
            }
            path = out / (key.replace('/', '__') + '.json')
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                             encoding='utf-8')
            print(f'  {key:24s} {time.time() - t0:6.2f}s draws={compact.total_draws:6d} '
                  f'time={compact.final_time:.0f}')
            total += 1
    print(f'已固化 {total} 组 → {GOLDEN_DIR}')
    return 0


def verify():
    load_plugin_strategies()
    failures = []
    total = 0
    for name, spec in CONFIGS.items():
        env, target_set = _prepare(str(CONFIG_DIR / spec['toml']))
        for key, params in spec['strategies'].items():
            path = GOLDEN_DIR / name / (key.replace('/', '__') + '.json')
            if not path.exists():
                print(f'  FAIL {name}/{key}: 快照缺失')
                failures.append(f'{name}/{key}')
                continue
            payload = json.loads(path.read_text(encoding='utf-8'))
            compact = _run(env, target_set, key, payload['meta']['strategy_params'],
                           payload['meta']['seed'])
            if compact is None:
                print(f'  FAIL {name}/{key}: 模拟返回 None')
                failures.append(f'{name}/{key}')
                continue
            changed = _diff(payload['compact'], compact.to_dict())
            if changed:
                print(f'  FAIL {name}/{key}: 计划外变化 {changed}')
                failures.append(f'{name}/{key}')
            total += 1
    if failures:
        print(f'\n等价对照结果：FAIL（{len(failures)} 组：{failures}）')
        return 1
    print(f'\n等价对照结果：PASS（{total} 组）')
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--freeze', action='store_true')
    ap.add_argument('--verify', action='store_true')
    args = ap.parse_args()
    if args.freeze:
        return freeze()
    if args.verify:
        return verify()
    ap.print_help()
    return 1


if __name__ == '__main__':
    sys.exit(main())