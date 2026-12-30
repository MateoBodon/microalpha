"""Broker wrapper delegating to execution models."""

from __future__ import annotations

from typing import Optional

from .events import FillEvent, OrderEvent
from .execution import (
    TWAP,
    VWAP,
    ExecutionPlan,
    Executor,
    ImplementationShortfall,
    KyleLambda,
    SquareRootImpact,
)


class SimulatedBroker:
    def __init__(self, executor: Executor):
        self.executor = executor

    def execute(self, order: OrderEvent, market_timestamp: int) -> Optional[FillEvent]:
        return self.executor.execute(order, market_timestamp)

    def quote_sizes(self, order: OrderEvent) -> tuple[int, ...] | None:
        """Use the event clock only for the built-in quote-based executors."""
        # Custom planners and the order book retain their own timing rules.
        if type(self) is not SimulatedBroker or type(self.executor) not in (
            Executor,
            TWAP,
            VWAP,
            ImplementationShortfall,
            KyleLambda,
            SquareRootImpact,
        ):
            return None
        return self.executor.quote_sizes(order)

    def plan(self, order: OrderEvent, market_timestamp: int) -> list[ExecutionPlan]:
        return self.executor.plan(order, market_timestamp)

    def materialize(self, plan: ExecutionPlan) -> Optional[FillEvent]:
        return self.executor.materialize(plan)
