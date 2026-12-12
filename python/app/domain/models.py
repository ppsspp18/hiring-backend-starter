from dataclasses import dataclass
from enum import StrEnum


class OrderStatus(StrEnum):
    OPEN = "OPEN"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"


class MovementKind(StrEnum):
    HOLD = "HOLD"
    FILL = "FILL"
    CANCEL = "CANCEL"
    LATE_FILL = "LATE_FILL"


@dataclass(frozen=True, slots=True)
class Funds:
    available: int
    on_hold: int
    used: int


@dataclass(frozen=True, slots=True)
class Order:
    order_id: str
    user_id: str
    symbol: str
    side: str
    qty: int
    limit_price: int
    filled_qty: int
    spent: int
    status: OrderStatus


@dataclass(frozen=True, slots=True)
class PlaceOrderCommand:
    user_id: str
    symbol: str
    side: str
    qty: int
    limit_price: int


@dataclass(frozen=True, slots=True)
class HoldOutcome:
    funds: Funds
    amount: int


@dataclass(frozen=True, slots=True)
class FillOutcome:
    order: Order
    funds: Funds
    amount: int
    kind: MovementKind


@dataclass(frozen=True, slots=True)
class CancelOutcome:
    order: Order
    funds: Funds
    amount: int
    changed: bool
