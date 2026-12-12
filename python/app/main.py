from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

app = FastAPI(title="order-hold-service")


class CreateUser(BaseModel):
    user_id: str
    available: str


class PlaceOrder(BaseModel):
    user_id: str
    symbol: str
    side: str
    qty: int
    limit_price: str


class Fill(BaseModel):
    fill_id: str
    order_id: str
    seq: int
    qty: int
    price: str


@app.exception_handler(HTTPException)
async def http_error(_: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"error": str(exc.detail)})


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"error": "invalid request", "details": exc.errors()})


def todo():
    raise HTTPException(status_code=501, detail="not implemented")


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.post("/admin/users", status_code=201)
def create_user(body: CreateUser):
    todo()


@app.post("/orders", status_code=201)
def place_order(body: PlaceOrder, idempotency_key: str = Header(...)):
    todo()


@app.post("/orders/{order_id}/cancel")
def cancel_order(order_id: str):
    todo()


@app.post("/exchange/fills")
def exchange_fill(body: Fill):
    todo()


@app.get("/orders/{order_id}")
def get_order(order_id: str):
    todo()


@app.get("/users/{user_id}/funds")
def get_funds(user_id: str):
    todo()
