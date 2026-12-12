from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, PlainSerializer

from app.domain.models import Funds, Order
from app.domain.money import average_price_paise, format_money, parse_money

MoneyIn = Annotated[int, BeforeValidator(parse_money)]
MoneyOut = Annotated[int, PlainSerializer(format_money, return_type=str)]

MAX_INT32 = 2**31 - 1


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class CreateUserRequest(StrictModel):
    user_id: str = Field(min_length=1)
    available: MoneyIn


class FundsResponse(BaseModel):
    user_id: str
    available: MoneyOut
    on_hold: MoneyOut
    used: MoneyOut

    @classmethod
    def from_domain(cls, user_id: str, funds: Funds) -> "FundsResponse":
        return cls(
            user_id=user_id,
            available=funds.available,
            on_hold=funds.on_hold,
            used=funds.used,
        )


class PlaceOrderRequest(StrictModel):
    user_id: str = Field(min_length=1)
    symbol: str = Field(min_length=1)
    side: Literal["BUY"]
    qty: int = Field(gt=0, le=MAX_INT32)
    limit_price: MoneyIn


class OrderResponse(BaseModel):
    order_id: str
    user_id: str
    symbol: str
    side: str
    qty: int
    limit_price: MoneyOut
    filled_qty: int
    avg_price: MoneyOut
    status: str

    @classmethod
    def from_domain(cls, order: Order) -> "OrderResponse":
        return cls(
            order_id=order.order_id,
            user_id=order.user_id,
            symbol=order.symbol,
            side=order.side,
            qty=order.qty,
            limit_price=order.limit_price,
            filled_qty=order.filled_qty,
            avg_price=average_price_paise(order.spent, order.filled_qty),
            status=order.status.value,
        )


class FillRequest(StrictModel):
    fill_id: str = Field(min_length=1)
    order_id: str = Field(min_length=1)
    seq: int = Field(gt=0, le=MAX_INT32)
    qty: int = Field(gt=0, le=MAX_INT32)
    price: MoneyIn


class OkResponse(BaseModel):
    ok: bool = True
