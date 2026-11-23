"""联合 GDR：样本 -> 两个或三个标量 GDR 的元组。

单 GDR 是部分函数，批次内只要有一条轨道未定义，整批标量分布就不存在。
联合 GDR 不修复这个部分性；它让分析者改用一组始终有定义的分量，
从而保留那些在失败标量里被丢掉的信息（例如零获得轨道的资源消耗）。
"""

from dataclasses import dataclass
from typing import Optional, Sequence, Tuple
import math

import numpy as np

from .gdr import GDRCalculator


@dataclass(frozen=True)
class JointGDRSpec:
    """联合 GDR 的选择规格：2 个或 3 个互不相同的标量 GDR。"""

    keys: Tuple[str, ...]
    labels: Tuple[str, ...] = ()

    def __post_init__(self):
        if isinstance(self.keys, str):
            raise ValueError('JointGDRSpec keys must be a sequence, not a string')
        keys = tuple(self.keys)
        labels = tuple(self.labels)
        if any(not isinstance(k, str) or not k for k in keys):
            raise ValueError(f'JointGDRSpec keys must be non-empty strings, got {keys!r}')
        if len(keys) not in (2, 3):
            raise ValueError(f'JointGDRSpec requires 2 or 3 keys, got {len(keys)}')
        if len(set(keys)) != len(keys):
            raise ValueError(f'JointGDRSpec keys must be distinct, got {keys!r}')
        if labels and len(labels) != len(keys):
            raise ValueError(
                f'JointGDRSpec labels must match keys: {len(labels)} != {len(keys)}'
            )
        object.__setattr__(self, 'keys', keys)
        object.__setattr__(self, 'labels', labels)

    @property
    def arity(self) -> int:
        return len(self.keys)

    def display_labels(self) -> Tuple[str, ...]:
        if self.labels:
            return tuple(self.labels)
        return tuple(self.keys)


@dataclass(frozen=True)
class JointGDRBatch:
    """联合 GDR 的批次结果。

    ``defined=True`` 当且仅当所有样本的所有分量都有定义。
    只要存在一个未定义分量，整批联合分布就不存在；不做剔除后继续画。
    """

    defined: bool
    n_total: int
    n_defined: int
    n_undefined: int
    samples: Optional[Tuple[Tuple[float, ...], ...]] = None
    reasons: Tuple[str, ...] = ()
    reason: str = ''

    @classmethod
    def ok(cls, samples, arity: Optional[int] = None) -> 'JointGDRBatch':
        rows = tuple(tuple(float(v) for v in row) for row in samples)
        if not rows:
            return cls.undefined(0, 0, 0, reason='empty batch')
        if rows:
            width = len(rows[0])
            if arity is not None and width != arity:
                raise ValueError(
                    f'JointGDRBatch row width {width} does not match arity {arity}'
                )
            for row in rows:
                if len(row) != width:
                    raise ValueError('JointGDRBatch rows must have equal width')
                for v in row:
                    if not math.isfinite(v):
                        raise ValueError(
                            f'JointGDRBatch.ok requires finite values, got {v!r}'
                        )
        return cls(
            defined=True,
            n_total=len(rows),
            n_defined=len(rows),
            n_undefined=0,
            samples=rows,
        )

    @classmethod
    def undefined(cls, n_total: int, n_defined: int, n_undefined: int,
                  reasons=(), reason: str = '') -> 'JointGDRBatch':
        return cls(
            defined=False,
            n_total=n_total,
            n_defined=n_defined,
            n_undefined=n_undefined,
            samples=None,
            reasons=tuple(reasons),
            reason=reason,
        )


def _check_calculators(spec: JointGDRSpec,
                       calculators: Sequence[GDRCalculator]) -> None:
    if len(calculators) != spec.arity:
        raise ValueError(
            f'JointGDRSpec has {spec.arity} keys but {len(calculators)} calculators given'
        )
    for key, calc in zip(spec.keys, calculators):
        if calc.gdr_key != key:
            raise ValueError(
                f'calculator key {calc.gdr_key!r} does not match spec key {key!r}'
            )


def compute_joint_gdr_sample(compact, spec: JointGDRSpec,
                             calculators: Sequence[GDRCalculator]):
    """返回单条轨道的联合结果 (defined, values, reasons)。"""
    _check_calculators(spec, calculators)
    values = []
    reasons = []
    for calc in calculators:
        result = calc.compute_gdr_result(compact)
        if result.defined:
            values.append(result.value)
        else:
            reasons.append(f'{calc.gdr_key}: {result.reason}')
    if reasons:
        return False, None, tuple(reasons)
    return True, tuple(values), ()


def compute_joint_gdr_batch(compacts, spec: JointGDRSpec,
                            calculators: Sequence[GDRCalculator]) -> JointGDRBatch:
    """批次门同样适用于联合 GDR：任一样本任一分量未定义，整批未定义。"""
    _check_calculators(spec, calculators)
    total = 0
    defined = 0
    undefined = 0
    rows = []
    reasons = []
    for compact in compacts:
        total += 1
        if compact is None:
            undefined += 1
            if 'missing sample (None)' not in reasons:
                reasons.append('missing sample (None)')
            continue
        ok, values, sample_reasons = compute_joint_gdr_sample(compact, spec, calculators)
        if not ok:
            undefined += 1
            for r in sample_reasons:
                if r not in reasons:
                    reasons.append(r)
            continue
        defined += 1
        rows.append(values)

    if undefined:
        return JointGDRBatch.undefined(
            n_total=total,
            n_defined=defined,
            n_undefined=undefined,
            reasons=tuple(reasons),
            reason=f'{undefined}/{total} samples undefined',
        )
    if total == 0:
        return JointGDRBatch.undefined(0, 0, 0, reason='empty batch')
    return JointGDRBatch.ok(rows, spec.arity)


def estimate_joint_density(samples, bins: int = 20) -> np.ndarray:
    """用三维直方图估计每个样本所在格的样本数。

    这是渲染辅助量，不是新的 GDR：它只回答「这个点附近有多挤」，不改变
    X/Y/Z 三个数据轴的含义。返回与样本同序的频数数组，供三维散点按密度着色。
    """
    arr = np.asarray(samples, dtype=float)
    if arr.ndim != 2 or arr.shape[1] != 3:
        raise ValueError(f'estimate_joint_density expects N×3 samples, got {arr.shape!r}')
    n = arr.shape[0]
    if n == 0:
        return np.zeros(0, dtype=float)
    if n < 8:
        return np.ones(n, dtype=float)

    # 立方根规律：n=1000 约 20 格/轴；限制在 [4, 30] 避免过稀或过密。
    bins = int(round(n ** (1.0 / 3.0) * 2.0))
    bins = max(4, min(30, bins))
    counts, edges = np.histogramdd(arr, bins=bins)
    idx = []
    for axis in range(3):
        axis_edges = edges[axis]
        axis_idx = np.searchsorted(axis_edges[1:-1], arr[:, axis], side='right')
        idx.append(np.clip(axis_idx, 0, len(axis_edges) - 2))
    return counts[idx[0], idx[1], idx[2]].astype(float)
