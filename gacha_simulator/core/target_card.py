from dataclasses import dataclass, field
from typing import List


@dataclass
class TargetCard:
    card_id: str
    pool_ids: List[str]
    quantity_needed: int
    priority: int = 0

    def is_in_pool(self, pool_id: str) -> bool:
        return pool_id in self.pool_ids


@dataclass
class TargetCardSet:
    targets: List[TargetCard] = field(default_factory=list)

    def get_quantity_needed(self, card_id: str) -> int:
        for t in self.targets:
            if t.card_id == card_id:
                return t.quantity_needed
        return 0

    def get_cards_by_pool(self, pool_id: str) -> List[TargetCard]:
        return [t for t in self.targets if t.is_in_pool(pool_id)]

    def get_unfinished_targets(self, state) -> List[TargetCard]:
        """筛选未满足的目标。

        2.11（2026-10-26 裁决）：`quantity_needed` 是**最终持有总数**，判据必须含
        初始持有，故统一取 `state.total_holding(card_id)`（原实现读 `acquired`，
        只算本次新获得，与策略侧口径不一致）。生产侧零调用，测试同步更新。
        """
        result = []
        for t in self.targets:
            current = state.total_holding(t.card_id)
            if current < t.quantity_needed:
                result.append(t)
        return sorted(result, key=lambda x: x.priority, reverse=True)
