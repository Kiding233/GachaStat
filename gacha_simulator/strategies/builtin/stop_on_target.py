"""目标即停策略——抽到当期up/目标卡就停止。

P64 S9-5（ISSUE-730/944）：本文件的「是否已拥有」判据一律取
`ctx.state.total_holding(card_id)`（含 `initial_count` 初始持有）；`ctx.acquired`
是 P60 语义「本次模拟新获得」，不含初始持有，不得用于该判据。
"""
from __future__ import annotations

from gacha_simulator.core.strategy import (
    Strategy, StrategyContext, register_strategy, next_event_wait,
)
from gacha_simulator.core.param_descriptor import BoolParam
from gacha_simulator.core.action import Action


@register_strategy('stop_on_target', '目标即停',
    params=[
        BoolParam('stop_on_featured', '抽到up即停', default=True),
        BoolParam('stop_on_any_target', '抽到任意目标即停', default=False),
    ])
class StopOnTargetStrategy(Strategy):
    lookahead = None

    def __init__(self, stop_on_featured: bool = True, stop_on_any_target: bool = False):
        self.stop_on_featured = stop_on_featured
        self.stop_on_any_target = stop_on_any_target

    @classmethod
    def description(cls) -> str:
        return "目标即停：抽到当期up/目标卡就停止"

    def _pool_needs_target(self, banner_id: str, ctx: StrategyContext) -> bool:
        # P61（ISSUE-303/315）：匹配口径为 banner.id
        for t in ctx.target_cards.targets:
            if banner_id in t.pool_ids and ctx.state.total_holding(t.card_id) < t.quantity_needed:
                return True
        return False

    def select_action(self, ctx: StrategyContext) -> Action:
        from gacha_simulator.core.action import DrawAction, WaitAction

        # 2026-10-28（F 面 B1）：判据改读独立的 featured 事实——pity_triggered 现在是
        # 「保底触发」语义，不能代表「出了 UP」。
        if self.stop_on_featured and ctx.last_draw_featured:
            return WaitAction(duration=next_event_wait(ctx))
        if self.stop_on_any_target:
            for t in ctx.target_cards.targets:
                if ctx.state.total_holding(t.card_id) >= t.quantity_needed:
                    return WaitAction(duration=next_event_wait(ctx))

        for t in ctx.target_cards.targets:
            if ctx.state.total_holding(t.card_id) >= t.quantity_needed:
                continue
            for banner in ctx.all_banners:
                pool = banner.active_pool
                if pool.is_exchange and pool.exchange_card_id == t.card_id:
                    if banner.is_available(ctx.state.real_time) and ctx.state.can_afford_batch(pool.cost, pool.batch_size):
                        return DrawAction(banner_id=banner.id)

        for banner in ctx.banners:
            pool = banner.active_pool
            if not pool.is_exchange and self._pool_needs_target(banner.id, ctx) and ctx.state.can_afford_batch(pool.cost, pool.batch_size):
                return DrawAction(banner_id=banner.id)

        return WaitAction(duration=next_event_wait(ctx))
