from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal, Dict, Optional


class Action(ABC):
    type: str

    @abstractmethod
    def __repr__(self) -> str:
        pass


@dataclass
class DrawAction(Action):
    """抽卡动作。

    P61（§3.5 要点 5 / ISSUE-004）：banner_id 优先；banner_id=None 时按 pool_id 反查
    唯一 Banner（旧单池兼容路径）；pool_id=None 时服务层经 banner.active_pool 路由。
    pool_id 对池选择无功能角色（单活跃池模型，派发恒取 banner.active_pool），
    仅用于 banner_id=None 时的反查歧义规避（ISSUE-316）。
    """

    banner_id: Optional[str] = None
    pool_id: Optional[str] = None
    type: Literal['draw'] = 'draw'

    def __repr__(self) -> str:
        return f"DrawAction(banner_id='{self.banner_id}', pool_id='{self.pool_id}')"


@dataclass
class WaitAction(Action):
    """等待动作。

    ``duration`` 是**上限**，不是必须等满的时长。引擎会在最近的状态等价
    段边界（收入日、资源到期、Banner 开放/结束、time_window、停止条件时间、
    硬边界）截断等待并返回策略；策略必须能被重复询问，不得假定单次等待
    一定推进完整的 ``duration``。
    """

    duration: float
    type: Literal['wait'] = 'wait'

    def __repr__(self) -> str:
        return f"WaitAction(duration={self.duration})"


# ── P56：NonDrawAction —— 非抽卡动作（定轨切换/取消） ──

@dataclass
class NonDrawAction(Action):
    """非抽卡动作——由策略返回，执行保底状态管理操作。"""
    action_id: str
    params: dict
    type: Literal['non_draw'] = 'non_draw'

    def __repr__(self) -> str:
        return f"NonDrawAction('{self.action_id}', {self.params})"


NON_DRAW_ACTION_REGISTRY: Dict[str, dict] = {
    'switch_epitomized_target': {
        'description': '设置或切换定轨目标卡片',
        'required_params': ('pool_id', 'card_id'),
        'optional_params': (),
    },
    'cancel_epitomized_path': {
        'description': '取消定轨（回到不定轨状态）',
        'required_params': ('pool_id',),
        'optional_params': (),
    },
}


class InvalidActionError(ValueError):
    """运行时动作拒绝——如切换不允许的目标、未注册的 action_id 等。"""
    pass
