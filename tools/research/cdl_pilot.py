"""代码描述层试验 v2：用 JSON schema 校验 dataclass 字段。

运行：
    python tools/research/cdl_pilot.py

本脚本只读生产代码与 JSON schema，不修改任何文件。
它不是正式测试；它是描述层 schema 的试验探针。
"""

# ruff: noqa: E402

from __future__ import annotations

import importlib
import json
import sys
from dataclasses import fields
from pathlib import Path
from typing import Any, Dict, List

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

_SCHEMA_PATH = Path(__file__).resolve().with_name('cdl_schema.json')

_ALLOWED_KINDS = {
    'State', 'Action', 'Transition', 'Policy', 'RandomSource',
    'Representation', 'Evaluation', 'Entry',
    'Experiment', 'Coupling', 'AlgorithmState', 'Resume',
}
_ALLOWED_ROLES = {
    'dynamic', 'dynamic_refinement', 'static', 'derived', 'metadata', 'algorithm',
}
_REQUIRED_FIELD_KEYS = {
    'type', 'role', 'theory', 'semantic', 'group',
    'derivation', 'snapshot_at', 'opaque',
}


def _resolve_class(path: str) -> type:
    module_name, class_name = path.split(':', 1)
    module = importlib.import_module(module_name)
    return getattr(module, class_name)


def _check_field(desc_id: str, name: str, f: Dict[str, Any], groups: List[str]) -> List[str]:
    errors: List[str] = []
    for key in sorted(_REQUIRED_FIELD_KEYS):
        if key not in f:
            errors.append(f'{desc_id}.{name}: missing field key {key!r}')

    role = f.get('role')
    if role not in _ALLOWED_ROLES:
        errors.append(f'{desc_id}.{name}: invalid role {role!r}')

    semantic = f.get('semantic')
    if not isinstance(semantic, bool):
        errors.append(f'{desc_id}.{name}: semantic must be bool')
    if semantic and not f.get('theory'):
        errors.append(f'{desc_id}.{name}: semantic field needs theory')
    if not semantic and f.get('theory') is not None:
        errors.append(f'{desc_id}.{name}: non-semantic field must have theory=null')
    if role == 'metadata' and semantic:
        errors.append(f'{desc_id}.{name}: metadata role must be non-semantic')
    if role == 'derived' and not f.get('derivation'):
        errors.append(f'{desc_id}.{name}: derived field needs derivation')

    group = f.get('group')
    if groups:
        if group not in groups:
            errors.append(f'{desc_id}.{name}: group {group!r} not in {groups!r}')
    elif group is not None:
        errors.append(f'{desc_id}.{name}: group must be null when groups is empty')

    snapshot_at = f.get('snapshot_at')
    if snapshot_at and group != 'snapshots':
        errors.append(f'{desc_id}.{name}: snapshot_at requires group=snapshots')
    if group == 'snapshots' and not snapshot_at:
        errors.append(f'{desc_id}.{name}: snapshots group needs snapshot_at')

    if not isinstance(f.get('opaque'), bool):
        errors.append(f'{desc_id}.{name}: opaque must be bool')

    return errors


def _check_descriptor(desc_id: str, desc: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    kind = desc.get('kind')
    if kind not in _ALLOWED_KINDS:
        errors.append(f'{desc_id}: invalid kind {kind!r}')
    if not desc.get('class'):
        errors.append(f'{desc_id}: missing class')
        return errors
    if not desc.get('generated_from'):
        errors.append(f'{desc_id}: missing generated_from')

    cls = _resolve_class(desc['class'])
    actual = {f.name for f in fields(cls)}
    described = set(desc.get('fields', {}))
    missing = sorted(actual - described)
    extra = sorted(described - actual)
    if missing:
        errors.append(f'{desc_id}: fields missing from descriptor: {missing}')
    if extra:
        errors.append(f'{desc_id}: descriptor has unknown fields: {extra}')

    groups = desc.get('groups', [])
    if len(groups) != len(set(groups)):
        errors.append(f'{desc_id}: duplicate group names')

    field_map = desc.get('fields', {})
    for name, f in field_map.items():
        errors.extend(_check_field(desc_id, name, f, groups))
        for dep in f.get('derivation') or []:
            if dep not in field_map:
                errors.append(f'{desc_id}.{name}: derivation references unknown field {dep!r}')

    if kind == 'AlgorithmState' and not desc.get('projection'):
        errors.append(f'{desc_id}: AlgorithmState needs projection')

    return errors


def _summarize(desc: Dict[str, Any]) -> str:
    field_map = desc.get('fields', {})
    semantic = sum(1 for f in field_map.values() if f.get('semantic'))
    metadata = len(field_map) - semantic
    derived = sum(1 for f in field_map.values() if f.get('role') == 'derived')
    opaque = sum(1 for f in field_map.values() if f.get('opaque'))
    return f'fields={len(field_map)} semantic={semantic} metadata={metadata} derived={derived} opaque={opaque}'


def main() -> None:
    data = json.loads(_SCHEMA_PATH.read_text(encoding='utf-8'))
    all_errors: List[str] = []
    for desc_id, desc in data.items():
        errors = _check_descriptor(desc_id, desc)
        status = 'PASS' if not errors else 'FAIL'
        print(f'[{status}] {desc_id} {_summarize(desc)}')
        for err in errors:
            print(f'  - {err}')
        all_errors.extend(errors)

    if all_errors:
        print(f'\nFAIL: {len(all_errors)} issue(s)')
        sys.exit(1)
    print('\nPASS: all descriptors match dataclasses and schema rules')


if __name__ == '__main__':
    main()
