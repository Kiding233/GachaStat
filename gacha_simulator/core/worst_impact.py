from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set
from collections import defaultdict

from .distribution import EmpiricalDistribution
from .pool import Pool, Reward, parse_cost_string
from .banner import Banner
from .pity import (
    PityEngine, PoolPitySpec, PityState,
    compute_scope_mappings,
)
from .stop_condition import ConsecutivePoolTargetCondition
from .schedule import PoolSchedule, PoolScheduleManager


import fnmatch
import os

import logging
logger = logging.getLogger(__name__)


DAY = 86400
MAX_POOLS = 99


class ConditionalResourceDistribution:
    def __init__(self, simulation_results, success_checker,
                 resource='draw_resource'):
        self.success_resources: List[float] = []
        self.failure_resources: List[float] = []
        undefined = 0

        for r in simulation_results:
            is_success = success_checker(r)
            if is_success is None:
                undefined += 1
                continue
            final_res = r.get('final_resources', {})
            res_val = final_res.get(resource, 0.0)

            if is_success:
                self.success_resources.append(res_val)
            else:
                self.failure_resources.append(res_val)

        if undefined:
            from .gdr import GDRUndefinedError
            raise GDRUndefinedError(
                f'worst impact conditional distribution: {undefined} samples have '
                'an undefined GDR; success/failure split is unavailable'
            )

    def get_conditional_distribution(self, condition='all', use_evt=True):
        if condition == 'success':
            samples = self.success_resources
        elif condition == 'failure':
            samples = self.failure_resources
        else:
            samples = self.success_resources + self.failure_resources
        return EmpiricalDistribution(samples)

    def get_worst_case_resource(self, condition='all', alpha=0.05, use_evt=True):
        dist = self.get_conditional_distribution(condition, use_evt=use_evt)
        return dist.quantile(alpha, use_evt=use_evt)


@dataclass
class WorstImpactResult:
    worst_resource: float
    pity_coverage: float
    pool_distribution: Dict[int, float] = field(default_factory=dict)
    expected_pools: float = 0.0

    def get_p_ge(self, k: int) -> float:
        return sum(p for kk, p in self.pool_distribution.items() if kk >= k)

    def get_max_consecutive_at_threshold(self, threshold: float) -> int:
        for k in sorted(self.pool_distribution.keys(), reverse=True):
            if self.get_p_ge(k) >= threshold:
                return k
        return 0


class WorstImpactAnalyzer:
    def __init__(self, simulation_results, target_specs, store,
                 gdr_key='all_targets', gdr_threshold=1.0,
                 custom_pool_config=None):
        self.simulation_results = simulation_results
        self.target_specs = target_specs
        self.store = store
        self.gdr_key = gdr_key
        self.gdr_threshold = gdr_threshold
        self.custom_pool_config = custom_pool_config
        self.cond_dist = None
        self._pity_engine = None
        self._ref_pool_entry = None
        self._featured_ids: Set[str] = set()
        self._ssr_ids: Set[str] = set()
        self._featured_prob: float = 0.0
        self._pool_duration = 21 * DAY
        self._parsed_cost = [{'draw_resource': 160}]
        self._resource_name = 'draw_resource'
        # 单抽消耗单价（覆盖倍数分母的单价因子）。由 `_prepare_pool_info` /
        # `_apply_custom_pool_config` 按**参照池**写入；None = 参照池不可得
        # （两条选择路径都早退），此时 `_draw_unit_cost()` 走原回退。
        self._unit_cost: Optional[int] = None
        self._rewards = []
        self._main_ssr_ids: Set[str] = set()
        for cd in store.card_defs:
            if getattr(cd, 'rarity', '').upper() == 'SSR':
                self._main_ssr_ids.add(cd.card_id)
        if not self._main_ssr_ids:
            for pe in store.pools:
                for de in getattr(pe, 'distribution', []):
                    if getattr(de, 'rarity', '').upper() == 'SSR' and de.card_id != '_no_card':
                        self._main_ssr_ids.add(de.card_id)

    def analyze(self, condition='failure', alpha=0.05,
                num_simulations=500, progress_callback=None,
                custom_resource=None):
        self._prepare_pool_info()

        if custom_resource is not None:
            worst_resource = float(custom_resource)
        else:
            main_checker = self._build_success_checker(
                target_specs=self.target_specs,
                ssr_ids=self._main_ssr_ids,
            )
            self.cond_dist = ConditionalResourceDistribution(
                self.simulation_results, main_checker.is_success,
                resource=self._resource_name,
            )
            from .gdr import is_resource_gdr
            # 资源类 GDR + success 条件时，成功组资源被下界截断，EVT 外推可能越界
            _skip_evt = (
                is_resource_gdr(self.gdr_key)
                and condition == 'success'
            )
            worst_resource = self.cond_dist.get_worst_case_resource(
                condition, alpha, use_evt=not _skip_evt,
            )

        pity_coverage = self._compute_pity_coverage(worst_resource)

        sim_config = self.prepare_simulation_config(worst_resource)

        from .streaming import SharedResultCollector, extract_aggregate
        collector = SharedResultCollector()
        collector.add_extractor('aggregate', extract_aggregate)

        from gacha_simulator.service.batch_simulator import SimulationEnvBuilder, run_batch_parallel

        sim_env = SimulationEnvBuilder.from_dict(sim_config)

        run_batch_parallel(
            env=sim_env,
            target_specs=sim_config['target_specs'],
            initial_resources=sim_config['initial_resources'],
            num_simulations=num_simulations,
            max_workers=os.cpu_count() or 4,
            seed=42,
            progress_callback=lambda done, total: progress_callback(
                f"模拟中: {done}/{total}", int(done / total * 100)
            ) if progress_callback else None,
            strategy_key='draw_target',
            strategy_params={'pool_id': ''},
            on_result=collector.on_result,
        )

        aggregate_data = collector.get_extracted('aggregate')
        result = self.analyze_batch_results(aggregate_data, num_simulations)

        return WorstImpactResult(
            worst_resource=worst_resource,
            pity_coverage=pity_coverage,
            pool_distribution=result['distribution'],
            expected_pools=result['expected'],
        )

    def prepare_simulation_config(self, worst_resource: float,
                                  require_target: bool = True) -> dict:
        self._prepare_pool_info()
        if require_target and not self._ssr_ids:
            # 2026-10-26 修复（收口汇总 §一 1.2b）：参照池无 SSR 卡时，原实现仍登记 99 个
            # `_wi_featured_{i}` 目标，而合成池内一张都没有，成功判据永不成立、读数静默失真。
            # 现改为明确报错——最差影响分析的前提是「参照池存在可命中的限定目标」。
            raise ValueError(
                '参照池无 SSR 卡（或无法确定限定目标），最差影响分析无法构造目标集')

        pools = []
        schedules = []
        pool_targets = {}
        pool_schedules_list = []
        all_featured_ids = set()
        all_ssr_ids = set()
        card_defs = []

        for i in range(MAX_POOLS):
            pid = f'_worst_impact_pool_{i}'
            featured_id = f'_wi_featured_{i}'

            _renamed = set()
            new_rewards = []
            for r, prob in self._rewards:
                if r.id in self._featured_ids and r.id in _renamed:
                    new_rewards.append((r, prob))   # 重复 card_id：只重命名首张，避免同名目标
                    continue
                if r.id in self._featured_ids:
                    _renamed.add(r.id)
                    # 2026-11-02（用户裁定 2）：虚拟池的 featured 卡是本分析自己构造的，
                    # 必须自己保证"一定是 featured"——显式写 featured=True，不依赖参照池
                    # 原 reward 的标记（原 reward 无标记时 compute_scope_mappings 会得到空集，
                    # 导致保底目标集与成功判定同时失效）。
                    new_r = Reward(
                        id=featured_id,
                        name=f'限定#{i}',
                        resources_gained=dict(r.resources_gained) if r.resources_gained else {},
                        extra_info={**(dict(r.extra_info) if r.extra_info else {}),
                                    'featured': True},
                    )
                    new_rewards.append((new_r, prob))
                else:
                    new_rewards.append((r, prob))

            start_time = i * self._pool_duration
            end_time = (i + 1) * self._pool_duration

            # P61（Ph1a / ISSUE-302）：from_dict 直构 List[Banner]——99 池错峰时间窗口
            # 由 Banner 级 available_from/available_until 承载（构造桥对 Banner 直接收纳、窗口保留）；
            # Pool 已删除 available_from/available_until，窗口不再放池上。
            pool = Pool(
                id=pid,
                name=f'新池子#{i}',
                cost=self._parsed_cost,
                rewards=new_rewards,
                excludes_all_pity=getattr(self, '_ref_excludes_all_pity', False),
                batch_size=getattr(self, '_ref_batch_size', 1),
                max_draws=getattr(self, '_ref_max_draws', None),
            )
            banner = Banner(
                id=pid,
                name=f'新池子#{i}',
                pools={'main': pool},
                available_from=start_time,
                available_until=end_time,
            )
            pools.append(banner)
            schedules.append(PoolSchedule(
                pool_id=pid,
                available_from=start_time,
                available_until=end_time,
            ))
            if self._featured_ids:      # 无目标时不登记（仅供「无 SSR 池」的构造型用例）
                pool_targets[pid] = featured_id
                pool_schedules_list.append((pid, start_time, end_time))
                all_featured_ids.add(featured_id)
                all_ssr_ids.add(featured_id)
                card_defs.append({
                    'card_id': featured_id,
                    'name': f'限定#{i}',
                    'rarity': 'SSR',
                    'pools': [pid],
                })

        for r, prob in self._rewards:
            if r.id not in self._featured_ids:
                rarity = r.extra_info.get('rarity', '').upper()
                if rarity == 'SSR':
                    all_ssr_ids.add(r.id)
                card_defs.append({
                    'card_id': r.id,
                    'name': r.name or r.id,
                    'rarity': rarity,
                    'pools': [p.id for p in pools],
                })

        schedule_mgr = PoolScheduleManager(schedules)
        total_end_time = MAX_POOLS * self._pool_duration

        target_specs = {fid: 1 for fid in all_featured_ids}

        stop_condition = ConsecutivePoolTargetCondition(
            pool_schedules=pool_schedules_list,
            pool_targets=pool_targets,
            resource_name=self._resource_name,
            end_time=total_end_time,
        )

        pity_engine = self._build_pity_engine(pools)

        # P75（阶段 3）：无条件产出完整初始状态快照——engine 构造后立即取，与 A 同源
        # （含 counter / guaranteed / fate_points / selected_card + _active=True，ISSUE-106）
        pity_state_init = None
        if pity_engine is not None:
            _ps_snapshot = getattr(pity_engine, '_state', None)
            if _ps_snapshot is not None:
                pity_state_init = _ps_snapshot.to_dict()

        # 2026-10-27：合成池把 featured 卡改名成 `_wi_featured_{i}`，原 `selected_card` 必成池外卡；
        # 且 `PityState` 只有一个 `selected_card`、没有「每池切换目标」机制，改名无法表达 99 池各自
        # 的定轨目标。故一律置 None：targeted 在本分析中**不生效**（少一层保底 → 需要更多抽），
        # 与「最差影响」语义一致（保守下界），并登记缺口（P91 / P92 池分模型）。
        if pity_state_init:
            from .pity_primitives import TARGETED_TYPES as _T
            _targeted_names = {
                pd.name for pd in (getattr(getattr(self.store, 'pity', None), 'pities', None) or [])
                if getattr(pd, 'btype', '') in _T}
            _stripped = []
            for _name in sorted(_targeted_names):
                _ns = pity_state_init.get('data', {}).get(_name)
                if _ns is None:
                    continue
                _ns['selected_card'] = None
                _stripped.append(_name)
            if _stripped:
                logger.warning(
                    "worst_impact：合成池无法表达「每池切换定轨目标」，已把 %s 的 selected_card "
                    "置 None；targeted 在最差影响分析中不生效（保守下界，缺口已登记）", _stripped)

        return {
            'pools': pools,
            'schedule_mgr': schedule_mgr,
            'end_time': total_end_time,
            'pity_engine': pity_engine,
            'resource_gain': None,
            'pity_state_init': pity_state_init,
            'card_defs': card_defs,
            'target_specs': target_specs,
            'initial_resources': {self._resource_name: worst_resource},
            'ssr_ids': all_ssr_ids,
            'stop_condition': stop_condition,
            'pool_targets': pool_targets,
        }

    def analyze_batch_results(self, aggregate_data: list, num_simulations: int = 0,
                              condition: str = 'all') -> dict:
        """按条件过滤后统计连续成功池数分布（worst_dist 消费已有 dataset）。

        condition: 'all' 全部模拟 | 'success' 仅成功模拟 | 'failure' 仅失败模拟
        （对齐旧 get_conditional_distribution 的条件语义；需成功判据时经 GDR checker）
        """
        success_counts = defaultdict(int)
        checker = None
        if condition in ('success', 'failure'):
            from .gdr import GDRUndefinedError
            checker = self._build_success_checker(
                target_specs=self.target_specs, ssr_ids=self._ssr_ids)
            batch = checker.check_batch_result(aggregate_data)
            if not batch.defined:
                raise GDRUndefinedError(
                    f'worst impact analysis: {batch.n_undefined}/{batch.n_total} '
                    'samples have an undefined GDR; success/failure split is unavailable'
                )

        filtered = []
        for result in aggregate_data:
            if checker is not None:
                is_success = bool(checker.is_success(result))
                if condition == 'success' and not is_success:
                    continue
                if condition == 'failure' and is_success:
                    continue
            filtered.append(result)

        for result in filtered:
            card_counts = result.get('card_counts', {})
            consecutive = 0
            for i in range(MAX_POOLS):
                featured_id = f'_wi_featured_{i}'
                if card_counts.get(featured_id, 0) >= 1:
                    consecutive += 1
                else:
                    break
            success_counts[consecutive] += 1

        if condition == 'all':
            n = num_simulations if num_simulations > 0 else (len(filtered) or 1)
            n_failed = n - len(filtered)
            if n_failed > 0:
                success_counts[0] += n_failed
        else:
            # 条件分布只在过滤后的子集内归一，不能拿全量分母。
            n = len(filtered) or 1

        distribution = {k: count / n for k, count in sorted(success_counts.items())}
        expected = sum(k * prob for k, prob in distribution.items())

        return {'distribution': distribution, 'expected': expected}

    def _compute_pity_coverage(self, resource):
        pity_cost = self._get_pity_cost()
        return resource / pity_cost if pity_cost > 0 else float('inf')

    def _build_success_checker(self, target_specs=None, ssr_ids=None):
        from .gdr import make_gdr_calculator
        self._checker = make_gdr_calculator(
            self.store,
            target_specs or self.target_specs,
            self.gdr_key,
            gdr_threshold=self.gdr_threshold,
            ssr_ids=ssr_ids or self._ssr_ids,
        )
        return self._checker

    @staticmethod
    def _get_pity_end(pdef) -> int:
        """从 P55 新字段推导保底所需的抽数上限。"""
        if pdef.threshold is not None:
            return pdef.threshold
        if getattr(pdef, 'deltas', None) is not None:
            return sum(n for n, _ in pdef.deltas)
        if getattr(pdef, 'soft_end', None) is not None:
            return pdef.soft_end
        return 90  # 兜底默认值

    def _get_pity_cost(self):
        if not self.store.pity.enabled or not self.store.pity.pities:
            # 保底关闭时的退化分母，保持既有口径不变（与参照池无关）
            return 90 * 160
        # 取所有 PityDef 中最大的 end 值（替代仅读 pities[0]）
        max_end = max((self._get_pity_end(p) for p in self.store.pity.pities), default=90)
        return max_end * self._draw_unit_cost()

    def _draw_unit_cost(self) -> int:
        """单抽消耗（覆盖倍数分母的单价因子）——取**参照池**的成本。

        「参照池」= `_prepare_pool_info` 选定的那个池（非自定义池路径下是
        `pool_entries[-1]`，自定义池路径下是 `custom_pool_config['cost']`）——
        两条路径都把它的消耗解析进 `self._parsed_cost` 并据它定
        `self._resource_name`，本函数从同一份解析结果取单价，故与参照池同源。

        **原实现固定读 `store.pools[0].cost`（第一个池）**：池成本异构时分母取到
        一个与分析无关的单价，覆盖倍数随之失真（默认配置 8 池同价，故在随包配置上
        不可见；2026-10-15 修复）。

        参照池不可得时（无 enabled 池且无自定义池配置 → 两条选择路径都早退）
        保留原回退：读 `store.pools[0].cost`，仍不可解析则用 160。
        """
        if self._unit_cost is not None:
            return self._unit_cost
        # 回退分支也须与 `_parsed_cost` 同源（2026-10-25，审查 3.4）：原实现读
        # `store.pools[0].cost`（第一个池），与本次分析实际使用的参照池解析结果
        # 不同源；全池禁用时分析实际单价是构造期默认的 160，而旧代码会取到 999。
        try:
            parsed = self._parse_unit_cost()
        except Exception:
            parsed = None
        if parsed is not None:
            return parsed
        return 160

    def _parse_unit_cost(self) -> Optional[int]:
        """从 `self._parsed_cost` 取 `self._resource_name` 的单价（参照池口径）。

        `_parsed_cost` 是 `parse_cost_string()` 的产物（OR 分支列表，每支一个
        `{资源: 数量}`），`_resource_name` 已定为**首支**里的分析资源名，故首支
        里它的数量就是单抽消耗。解析不出（空成本串 / 非数值）返回 None——调用方
        据此保留 `_unit_cost = None`，走 `_draw_unit_cost()` 的原回退。
        """
        if not self._parsed_cost:
            return None
        option = self._parsed_cost[0]
        if not isinstance(option, dict):
            return None
        try:
            return int(option.get(self._resource_name))
        except (TypeError, ValueError):
            return None

    def _log_narrow_warning(self, rewards):
        """目标收敛的日志（多 featured 或回退取第一张 SSR 时各打一次）。"""
        if len(self._featured_ids) > 1:
            _first = next((r.id for r, _ in rewards if r.id in self._featured_ids), None)
            logger.warning(
                '参照池有 %d 张 featured 卡，每个虚拟池只取一张目标卡（保序第一张 %r）；'
                '多 UP 的语义待收口汇总 §五 5.26 设计', len(self._featured_ids), _first)
        elif self._ssr_ids and not self._featured_ids:
            logger.warning(
                '参照池的 SSR 卡均无 featured 标记，回退取保序第一张 SSR 作为目标卡；'
                '若该池确实没有 UP 卡，最差影响读数应视为近似')

    def _narrow_featured_to_single(self, rewards):
        """把 `_featured_ids` 收敛为**恰好一张**（保序第一张）。

        最差影响模型的每个虚拟池只放一张限定目标（`_wi_featured_{i}`），故合成前必须
        保证目标恰好一张：参照池有 0 张 featured 时回退取第一张 SSR，有多张时取保序
        第一张。源分布含重复 card_id 时（GUI 分布对话框不校验唯一性）先记日志；去重
        **只覆盖目标卡改名**（非目标重复 id 会原样保留、card_defs 也可能重复，属源配置
        缺陷，见收口汇总 §五 5.26 的待决问题 ⑥）。多 UP 池的「任意一张命中」语义与 99
        个虚拟池的默认构建逻辑，见收口汇总 §五 5.26 的待讨论条目。
        """
        _ids = [r.id for r, _ in rewards]
        _dups = sorted({c for c in _ids if _ids.count(c) > 1})
        if _dups and not getattr(self, '_narrow_warned', False):
            logger.warning('参照池分布含重复 card_id（%s），目标卡按 id 去重', _dups)
        if not getattr(self, '_narrow_warned', False):
            self._narrow_warned = True
            self._log_narrow_warning(rewards)
        if len(self._featured_ids) > 1:
            _first = next((r.id for r, _ in rewards if r.id in self._featured_ids), None)
            self._featured_ids = {_first} if _first else set()
        elif not self._featured_ids and self._ssr_ids:
            _first = next((r.id for r, _ in rewards if r.id in self._ssr_ids), None)
            self._featured_ids = {_first} if _first else set()
        if self._featured_ids:
            self._featured_prob = sum(
                prob for r, prob in rewards if r.id in self._featured_ids)

    def _prepare_pool_info(self):
        if self.custom_pool_config and self.custom_pool_config.get('distribution'):
            self._apply_custom_pool_config()
            return

        pool_entries = [pe for pe in self.store.pools if pe.enabled]
        if not pool_entries:
            return

        self._ref_pool_entry = pool_entries[-1]
        pe = self._ref_pool_entry
        # 2026-10-28（第三道 debug）：参照池的保底旁路/批次/上限透传到每个合成池。
        self._ref_excludes_all_pity = bool(getattr(pe, 'excludes_all_pity', False))
        self._ref_batch_size = int(getattr(pe, 'batch_size', 1) or 1)
        self._ref_max_draws = getattr(pe, 'max_draws', None)

        cost_str = getattr(pe, 'cost', 'draw_resource:160')
        self._parsed_cost = parse_cost_string(cost_str)
        # 优先从 gdr_key 解析 resource_id；解析失败则从 cost 字段提取；最终回退 'draw_resource'
        from .gdr import parse_gdr_key
        _, parsed_rid = parse_gdr_key(self.gdr_key)
        if parsed_rid != 'draw_resource' and self._parsed_cost and parsed_rid in self._parsed_cost[0]:
            self._resource_name = parsed_rid
        else:
            self._resource_name = list(self._parsed_cost[0].keys())[0] if self._parsed_cost else 'draw_resource'
        self._unit_cost = self._parse_unit_cost()   # 参照池单价（覆盖倍数分母）

        rewards = []
        if pe.distribution:
            for de in pe.distribution:
                r = Reward(
                    id=de.card_id,
                    name='',
                    resources_gained=dict(de.resources_gained) if de.resources_gained else {},
                    extra_info={'rarity': de.rarity, 'featured': de.featured},
                )
                # P61（Ph1a / ISSUE-319）：概率归一化——Pool.random 推导假定 0-1
                # （与 from_config_store de.probability/100.0 同口径），百分制会误判
                # 单卡 100% 池 is_exchange=True → draw() 恒返回首卡、连续目标判定被绕过
                prob = de.probability / 100.0
                rewards.append((r, prob))

        self._featured_ids = set()
        self._ssr_ids = set()
        self._featured_prob = 0.0
        for r, prob in rewards:
            rarity = r.extra_info.get('rarity', '').upper()
            featured = r.extra_info.get('featured', False)
            if rarity == 'SSR':
                self._ssr_ids.add(r.id)
                if featured:
                    self._featured_ids.add(r.id)
                    self._featured_prob += prob

        self._narrow_featured_to_single(rewards)

        # P61（ISSUE-333）：end_day=None（永久 Banner）时展平视图回填 None——
        # 减法 TypeError；按永久池语义兜底 21 天
        if pe.end_day is None:
            pool_duration_days = 21
        else:
            pool_duration_days = pe.end_day - pe.start_day
        if pool_duration_days <= 0:
            pool_duration_days = 21

        self._pool_duration = pool_duration_days * DAY
        self._rewards = rewards

    def _apply_custom_pool_config(self):
        cfg = self.custom_pool_config
        duration_days = cfg.get('duration_days', 21)
        self._pool_duration = duration_days * DAY

        cost_str = cfg.get('cost', 'draw_resource:160')
        self._parsed_cost = parse_cost_string(cost_str)
        from .gdr import parse_gdr_key
        _, parsed_rid = parse_gdr_key(self.gdr_key)
        if parsed_rid != 'draw_resource' and self._parsed_cost and parsed_rid in self._parsed_cost[0]:
            self._resource_name = parsed_rid
        else:
            self._resource_name = list(self._parsed_cost[0].keys())[0] if self._parsed_cost else 'draw_resource'
        self._unit_cost = self._parse_unit_cost()   # 参照池（自定义池配置）单价

        rewards = []
        for d in cfg.get('distribution', []):
            r = Reward(
                id=d.get('card_id', ''),
                name='',
                resources_gained=d.get('resources_gained', {}),
                extra_info={'rarity': d.get('rarity', 'R'), 'featured': d.get('featured', False)},
            )
            # P61（Ph1a / ISSUE-319）：概率归一化（0-1），同 _prepare_pool_info 口径
            rewards.append((r, d.get('probability', 0.0) / 100.0))

        self._featured_ids = set()
        self._ssr_ids = set()
        self._featured_prob = 0.0
        for r, prob in rewards:
            rarity = r.extra_info.get('rarity', '').upper()
            featured = r.extra_info.get('featured', False)
            if rarity == 'SSR':
                self._ssr_ids.add(r.id)
                if featured:
                    self._featured_ids.add(r.id)
                    self._featured_prob += prob

        self._narrow_featured_to_single(rewards)
        self._rewards = rewards

    def _build_pity_engine(self, pools):
        """按合成池逐个构造 `PoolPitySpec`。

        **卡集合必须按池内真实 reward id 生成**（2026-10-09 修复，原 ISSUE-006）。
        原实现把 `scope_cards` / `featured_cards` / `scope_slots` / `featured_slots` /
        `card_to_slot` 从 `self._ssr_ids` / `self._featured_ids`（**原始**卡 id）一次性
        建好、99 个池共用，而池内限定卡已在 `prepare_simulation_config` 里改名为
        `_wi_featured_{i}`，于是：
          · `featured_cards` 认不出池内那张 UP 卡 → 它被聚合进槽位 `'ssr'` 而非
            `'ssr_featured'` → 软保底的目标槽概率为 0 → 每次早退，**保底完全空转**
          · `featured_ids` / `ssr_ids`（新名）与 `scope_cards`（旧名）描述的是同一张卡
            的两个名字，同一份 spec 内部自相矛盾
        现改为按池调 `compute_scope_mappings()`：两个卡集合与池内 reward id 同源生成，
        `ssr_ids == scope_cards['ssr']` 与 `featured_ids ⊆ scope_cards` 两条不变量
        由构造保证（守卫测试见 `test_pity_integration.TestRarityInferenceConsistency`）。
        """
        if not self.store.pity.enabled:
            return None

        # P55：从扁平化 PityDef 构造引擎
        # P81 §4.1-6：原「假兼容」检测已删除；空列表显式 early-return，保持
        # 「无引擎」语义（原由该检测的隐式 return None 顺带产生）。
        if not self.store.pity.pities:
            return None

        from gacha_simulator.core.config_store import PityDef as _PityDef
        import dataclasses as _dc
        from gacha_simulator.core.pity_primitives import TARGETED_TYPES as _TARGETED
        _wi_keys = [f'_worst_impact_pool_{k}.main' for k in range(MAX_POOLS)]
        pity_defs_list = []
        for pd in self.store.pity.pities:
            if not isinstance(pd, _PityDef):
                continue
            _kw = {f.name: getattr(pd, f.name) for f in _dc.fields(pd)}
            # 2026-10-27：per-banner 的 pools 是真实 banner 键，与合成池键全部不匹配；
            # 未绑定会让 PityEngine 抛 ConfigError。合成池语义上「每个池一个」，退化为全池。
            _pats = _kw.get('pools') or ('*',)
            if _pats and not any(fnmatch.fnmatch(k, p) for p in _pats for k in _wi_keys):
                _kw['pools'] = ('*',)
            # targeted 的定轨目标在合成池里已被改名，与状态快照同步置 None（见
            # prepare_simulation_config）；否则构造期 featured 校验会拒。
            if _kw.get('btype') in _TARGETED:
                _kw['selected_card_init'] = None
            pity_defs_list.append(_PityDef(**_kw))

        state = PityState()
        from gacha_simulator.core.pity import _build_pity_state_init
        state = _build_pity_state_init(pity_defs_list)

        pool_specs = {}
        for pool_idx in range(MAX_POOLS):
            pid = f'_worst_impact_pool_{pool_idx}'
            # P61（Ph1a / ISSUE-301）：pool_specs 键全限定 {pid}.main（单池包装口径），
            # pdef.pools 的 fnmatch 按全限定键匹配——否则 gacha_service 查询键
            # '_worst_impact_pool_0.main' 查裸键引擎为 None、before_draw 保底调整静默跳过
            qualified_key = f"{pid}.main"
            matching = []
            for pdef in pity_defs_list:
                pools_ptn = getattr(pdef, 'pools', ('*',))
                if pools_ptn == ('*',) or any(fnmatch.fnmatch(qualified_key, ptn) for ptn in pools_ptn):
                    matching.append(pdef.name)

            # 卡集合按池生成——与池内 reward id 同源，覆盖性由下方 `_missing` 校验兜住
            wi_pool = pools[pool_idx].pools['main']
            scope_cards, featured_cards = compute_scope_mappings(wi_pool)

            # 构造期不变量（强制）：卡集合必须覆盖池内每一张卡。两者一旦错开，保底不会
            # 报错，只会静默不生效（聚合把卡算进别的槽位 / 卡级稀有度推断落空），故在此
            # 拦下。见 §3.9.3 ISSUE-006 与 tests/core/test_worst_impact.py 的对齐测试。
            _covered = {c for cards in scope_cards.values() for c in cards}
            _missing = {r.id for r, _ in wi_pool.rewards} - _covered
            if _missing:
                raise ValueError(
                    f'{qualified_key}: 卡集合未覆盖池内 reward {sorted(_missing)}——'
                    'scope_cards 必须与池内 id 一致，否则保底静默失效（ISSUE-006）')

            pool_specs[qualified_key] = PoolPitySpec(
                pity_names=matching,
                featured_ids={c for cs in featured_cards.values() for c in cs},
                ssr_ids={c for c in scope_cards.get('ssr', ())},
                scope_cards=scope_cards,
                featured_cards=featured_cards,
            )

        rr = {k.lower(): v for k, v in self.store.rarity_rank.items()} if hasattr(self, 'store') and self.store else {'ssr': 0, 'sr': 1, 'r': 2}
        return PityEngine(pool_specs, pity_defs_list,
                        state=state, rarity_rank=rr)


def coverage_trace_text(alpha=None, n=None, worst_resource=None,
                        pity_cost=None) -> str:
    """覆盖倍数读数的**可追溯后缀**（GUI 与 WebUI 共用的一处实现，2026-10-15）。

    覆盖倍数对 α **极敏感**（同一版本 α=0.05 读 0.2125、α=0.15 读 0.2792，P64 报告
    §八 实测），而 α / N 原先只存在于面板的输入控件里，读数一旦离开界面就无法回溯
    自己对应哪套参数。故把 α / N 与两个原始量（分子 `worst_resource`、分母
    `pity_cost`）拼成一串，印在读数旁。

    **两处展示共用本函数**：GUI 的 `PityCoverageGauge` 经
    `gui/worst_impact_panel._coverage_trace_text` 调用它，WebUI 的 `analyze_worst_dist`
    经 `webui/worst_impact_service` 调用它。此前 GUI 侧有一份实现、WebUI 侧**没有**
    该展示（口径不一致）；下沉到本层后是**一处实现**，WebUI 侧的读数与 GUI 侧逐字
    同构，也不再有「同一展示两处实现、改一处另一处静默分叉」的失效模式（同型先例：
    缺陷 12 的 `infer_rarity_from_spec` 与 `_infer_rarity` 两份实现）。

    **纯展示**：不参与任何计算。缺项即略（`analyze()` 未产出 / 分母不可得时不写
    占位符，不臆造未观测到的值）。
    """
    parts = []
    if alpha is not None:
        parts.append(f"α={alpha:g}")
    if n is not None:
        parts.append(f"N={n}")
    if worst_resource is not None:
        parts.append(f"保守资源 {worst_resource:.0f}")
    if pity_cost is not None:
        parts.append(f"大保底成本 {pity_cost:.0f}")
    return " · ".join(parts)
