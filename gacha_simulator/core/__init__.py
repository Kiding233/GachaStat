from .result_types import CompactResult
from .collector import SimulationCollector, CompactCollector
from .pool import Pool, Reward, CostOption, PoolCost, parse_cost_string, cost_to_string  # ← P61（Ph1）；`infer_rarity_from_spec` 随 S8-2 删、`aggregate_probs_by_rarity` 随 S8-4 删（ISSUE-504）
from .notifier import Notifier
from .overflow import OverflowBand, match_overflow_bands, expand_sugar_to_bands
from .banner import Banner, DrawOutcome, TransitionRule, TransitionPreview  # ← P61（Ph1c）
from .action import Action, DrawAction, WaitAction, NonDrawAction, NON_DRAW_ACTION_REGISTRY, InvalidActionError
from .state import GachaState
from .pity import (
    PityBehavior,
    PoolPitySpec,
    PityState, PityEngine,
    DrawInfo, PityContext, Counter, Flag, LifecycleConfig,
    BEHAVIOR_REGISTRY, create_behavior,
    compute_scope_mappings,
    # P64 S4-3（AUDIT-BREAK-8）：10 个旧符号的 re-export 已随 preset 化在本包公共面
    # 退役（本包内已无 registry 入口，留着只会诱惑新代码继续用旧类）。旧类本体、
    # `_redistribute_scope` 与槽位三字段已于 GATE-5 末条（2026-10-26）一次性删除。
)
from .milestone import MilestoneEngine, MilestoneDef, MilestoneConfig, register_milestone_engine  # P58
from .config_store import SelectVoucherDef  # P78
from .resource_lifecycle import ResourceLifecycle, ResourceLifecycleConfig, resolve_expire_time  # ← P77
from .strategy import (
    Strategy, StrategyContext, StrategyMeta, register_strategy,
    SmartStrategy, PoolQuotaStrategy, PityReserveStrategy, StopOnTargetStrategy,
    FixedCountStrategy, TargetHuntingStrategy, NoDrawStrategy, DrawTargetStrategy,
    DrawSegmentStrategy, PriorityChainStrategy, ConditionalStrategy,
    STRATEGY_REGISTRY, create_strategy, strategy_type_to_key, strategy_key_to_type,
    next_event_wait,
)
from .param_descriptor import (
    FloatParam, IntParam, BoolParam, StrParam, StringListParam, PoolIntMapParam,
)
from .stop_condition_expr import (
    StopConditionExprError, parse_stop_condition_expr,
    expr_ast_to_text, tree_to_conditions_and_expr, expr_to_tree,
    validate_stop_condition_config,
)
from .strategy_loader import load_plugin_strategies
from .strategy_context_builder import build_strategy_context
from .stop_condition import (
    StopCondition, FixedActionCountCondition, ResourceThresholdCondition,
    TargetAcquiredCondition, TimeLimitCondition, CompositeStopCondition,
    AllPoolsEndCondition, LastDrawCardCondition, NotCondition,
    STOP_CONDITION_REGISTRY, create_stop_condition, MAX_SIM_TIME,
    stop_condition_shape_issues,
)
from .resource_gain import ResourceGainFunction, CompositeResourceGain, ScheduleResourceGain, expand_gain_rules_to_schedule
from .schedule import PoolSchedule, PoolScheduleManager
from .target_card import TargetCard, TargetCardSet
from .config_toml import load_toml, save_toml
from .distribution import EmpiricalDistribution, JointSamples
from .gdr import GDRContext, GDRResult, GDRBatchResult, GDRSuccessResult, GDRUndefinedError, UNIFIED_GDR_REGISTRY, register_gdr, GDRCalculator, make_gdr_calculator, GDRDefinition, populate_gdr_combo, get_default_threshold, compute_gdr_from_compact, compute_gdr_result_from_compact, compute_gdr_batch, compute_gdr_from_cumulative, compute_gdr_result_from_cumulative, compute_success_probability, parse_gdr_key, get_expanded_gdr_entries, resolve_gdr_definition, is_resource_gdr, ReachabilityIndex
from .joint_gdr import JointGDRSpec, JointGDRBatch, compute_joint_gdr_sample, compute_joint_gdr_batch, estimate_joint_density
from .per_pool_analysis import (
    PoolSnapshot,
    per_pool_summary_stats,
    TransitionMatrix,
    compute_transition_matrices_from_flags, compute_transition_flags_from_gdr,
)
from .vulnerability import (
    VulnerabilityInterval, PityStatSnapshot, PoolVulnerabilityResult, VulnerabilityAnalysisResult,
    compute_vulnerability_analysis, plot_vulnerability, plot_vulnerability_ridge,
)
from .worst_impact import (
    WorstImpactAnalyzer, WorstImpactResult, ConditionalResourceDistribution,
)
from .result_store import (
    ResultStore, StoredDataset, ComparabilityFingerprint, ComparabilityDiff,
    compute_config_hash, canonical_stop_condition_summary,
)
from .gdr_binning import (
    BinningResult, compute_bins, detect_step_size, compute_aligned_bins,
)
from .comparison_analyzer import (
    DescriptiveStats, HypothesisTestResult, ParetoFrontier,
    ClassificationResult, classify_dominance,
    dd_bootstrap_test, dd_bootstrap_test_v2,
    compute_dominance_matrix, compute_dominance_matrix_v2,
    compute_pvalue_matrix, compute_integrated_cdf,
    compute_gdr_values_for_datasets, holm_bonferroni, benjamini_hochberg,
)
# BootstrapEngine / BootstrapResult 改为惰性导入（__getattr__），
# 避免顶层 import 时级联加载 scipy.stats。Windows spawn 下 worker
# 进程 import gacha_simulator.core 若同时加载 scipy 大 DLL 可触发
# 页面文件耗尽 (ImportError: DLL load failed)。
from .streaming import StreamingAnalyzer, StreamingSuccessCounter, SharedResultCollector, DrawSequenceExtractor, extract_aggregate, extract_process, WorkerLocalExtractor, merge_extraction_packets
from .process_trace import PoolEvent, SampleTrace, infer_events, compute_pool_gdr_cumulative, compute_pool_gdr_single_pool
from .process_analysis import (
    compute_aa, compute_bb, compute_ab, compute_ba,
    to_event_type_sequence, to_event_type_set, to_custom_pattern, to_raw_trajectory,
    to_success_sequence, to_success_set, to_success_count, to_success_custom,
    EVENT_MODE_MAP, SUCCESS_MODE_MAP,
)

__all__ = [
    'CompactResult',
    'SimulationCollector', 'CompactCollector',
    'Pool', 'Reward', 'CostOption', 'PoolCost', 'parse_cost_string', 'cost_to_string',
    # `infer_rarity_from_spec` 的条目随 S8-2 删（ISSUE-504）、`aggregate_probs_by_rarity`
    # 的条目随 S8-4 删（ISSUE-504 / §3.9.3）：两者的消费者链均已断（`banner.draw` 的
    # `scale_factors` 还原段与聚合调用），import 与 `__all__` 必须同批改（只删一处即
    # ImportError 或留下指向已删符号的 re-export）。
    'Notifier',
    'OverflowBand', 'match_overflow_bands', 'expand_sugar_to_bands',
    'Banner', 'DrawOutcome', 'TransitionRule', 'TransitionPreview',
    'Action', 'DrawAction', 'WaitAction', 'NonDrawAction', 'NON_DRAW_ACTION_REGISTRY', 'InvalidActionError',
    'GachaState',
    'PityBehavior',
    'PoolPitySpec',
    'PityState', 'PityEngine',
    'DrawInfo', 'PityContext', 'Counter', 'Flag', 'LifecycleConfig',
    'BEHAVIOR_REGISTRY', 'create_behavior',
    'compute_scope_mappings',
    # 10 个旧行为类 + `SoftPityMixin` + `_redistribute_scope` 的条目随 import 同批删除
    # （AUDIT-BREAK-8：只删 import 会留 `NameError`、只删 `__all__` 会留下指向已删符号的
    # re-export）。`_redistribute_scope` 的本体已随 GATE-5 末条（2026-10-26）删除。
    'MilestoneEngine', 'MilestoneDef', 'MilestoneConfig', 'register_milestone_engine',
    'SelectVoucherDef',
    'ResourceLifecycle', 'ResourceLifecycleConfig', 'resolve_expire_time',
    'Strategy', 'StrategyContext', 'StrategyMeta', 'register_strategy',
    'SmartStrategy', 'PoolQuotaStrategy', 'PityReserveStrategy', 'StopOnTargetStrategy',
    'FixedCountStrategy', 'TargetHuntingStrategy', 'NoDrawStrategy', 'DrawTargetStrategy',
    'DrawSegmentStrategy', 'PriorityChainStrategy', 'ConditionalStrategy',
    'STRATEGY_REGISTRY', 'create_strategy', 'strategy_type_to_key', 'strategy_key_to_type',
    'next_event_wait',
    'FloatParam', 'IntParam', 'BoolParam', 'StrParam', 'StringListParam', 'PoolIntMapParam',
    'StopConditionExprError', 'parse_stop_condition_expr',
    'expr_ast_to_text', 'tree_to_conditions_and_expr', 'expr_to_tree',
    'validate_stop_condition_config',
    'stop_condition_shape_issues',
    'load_plugin_strategies', 'build_strategy_context',
    'StopCondition', 'FixedActionCountCondition', 'ResourceThresholdCondition',
    'TargetAcquiredCondition', 'TimeLimitCondition', 'CompositeStopCondition',
    'AllPoolsEndCondition', 'LastDrawCardCondition', 'NotCondition',
    'STOP_CONDITION_REGISTRY', 'create_stop_condition', 'MAX_SIM_TIME',
    'ResourceGainFunction', 'CompositeResourceGain', 'ScheduleResourceGain', 'expand_gain_rules_to_schedule',
    'PoolSchedule', 'PoolScheduleManager',
    'TargetCard', 'TargetCardSet',
    'load_toml', 'save_toml',
    'EmpiricalDistribution', 'JointSamples',
    'GDRContext', 'GDRResult', 'GDRBatchResult', 'GDRSuccessResult', 'GDRUndefinedError', 'UNIFIED_GDR_REGISTRY', 'register_gdr', 'GDRCalculator', 'make_gdr_calculator', 'GDRDefinition', 'populate_gdr_combo', 'get_default_threshold', 'compute_gdr_from_compact', 'compute_gdr_result_from_compact', 'compute_gdr_batch', 'compute_gdr_from_cumulative', 'compute_gdr_result_from_cumulative', 'compute_success_probability', 'parse_gdr_key', 'get_expanded_gdr_entries', 'resolve_gdr_definition', 'is_resource_gdr', 'ReachabilityIndex', 'JointGDRSpec', 'JointGDRBatch', 'compute_joint_gdr_sample', 'compute_joint_gdr_batch', 'estimate_joint_density',
    'PoolSnapshot',
    'per_pool_summary_stats',
    'TransitionMatrix',
    'compute_transition_matrices_from_flags', 'compute_transition_flags_from_gdr',
    'VulnerabilityInterval', 'PityStatSnapshot', 'PoolVulnerabilityResult', 'VulnerabilityAnalysisResult',
    'compute_vulnerability_analysis', 'plot_vulnerability', 'plot_vulnerability_ridge',
    'WorstImpactAnalyzer', 'WorstImpactResult', 'ConditionalResourceDistribution',
    'StreamingAnalyzer', 'StreamingSuccessCounter', 'SharedResultCollector', 'DrawSequenceExtractor', 'extract_aggregate', 'extract_process', 'WorkerLocalExtractor', 'merge_extraction_packets',
    'PoolEvent', 'SampleTrace', 'infer_events', 'compute_pool_gdr_cumulative', 'compute_pool_gdr_single_pool',
    'compute_aa', 'compute_bb', 'compute_ab', 'compute_ba',
    'to_event_type_sequence', 'to_event_type_set', 'to_custom_pattern', 'to_raw_trajectory',
    'to_success_sequence', 'to_success_set', 'to_success_count', 'to_success_custom',
    'EVENT_MODE_MAP', 'SUCCESS_MODE_MAP',
    'ResultStore', 'StoredDataset', 'ComparabilityFingerprint', 'ComparabilityDiff', 'compute_config_hash',
    'canonical_stop_condition_summary',
    'BinningResult', 'compute_bins', 'detect_step_size', 'compute_aligned_bins',
    'DescriptiveStats', 'HypothesisTestResult', 'ParetoFrontier',
    'ClassificationResult', 'classify_dominance',
    'dd_bootstrap_test', 'dd_bootstrap_test_v2',
    'compute_dominance_matrix', 'compute_dominance_matrix_v2',
    'compute_pvalue_matrix', 'compute_integrated_cdf',
    'compute_gdr_values_for_datasets', 'holm_bonferroni', 'benjamini_hochberg',
]


def __getattr__(name):
    """惰性导入重依赖符号，避免 import gacha_simulator.core 时级联加载 scipy。

    Windows spawn 下每个 worker 进程 import gacha_simulator.service
    → core/__init__.py → bootstrap.py → scipy.stats，若 4 个 worker
    同时加载 scipy 大 DLL 可触发页面文件耗尽 (ImportError: DLL load
    failed: 页面文件太小)。BootstrapEngine 仅被 GUI analysis_panel 使用，
    在 worker 进程中永不调用，没必要在 spawn 关键路径上加载。
    """
    if name in ('BootstrapEngine', 'BootstrapResult'):
        from .bootstrap import BootstrapEngine, BootstrapResult  # noqa: F401
        val = locals()[name]
        globals()[name] = val  # 缓存，后续访问不再经过 __getattr__
        return val
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
