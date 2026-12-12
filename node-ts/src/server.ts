import express, { type Request, type Response } from "express";

type CreateUser = { user_id: string; available: string };
type PlaceOrder = { user_id: string; symbol: string; side: "BUY"; qty: number; limit_price: string };
type Fill = { fill_id: string; order_id: string; seq: number; qty: number; price: string };

const app = express();
app.use(express.json());

const todo = (_req: Request, res: Response): void => {
  res.status(501).json({ error: "not implemented" });
};

app.get("/healthz", (_req, res) => {
  res.json({ ok: true });
});

app.post("/admin/users", (req: Request<{}, unknown, CreateUser>, res) => todo(req, res));

app.post("/orders", (req: Request<{}, unknown, PlaceOrder>, res) => {
  const key = req.header("Idempotency-Key");
  if (!key) {
    res.status(400).json({ error: "Idempotency-Key header required" });
    return;
  }
  todo(req, res);
});

app.post("/orders/:orderId/cancel", todo);

app.post("/exchange/fills", (req: Request<{}, unknown, Fill>, res) => todo(req, res));

app.get("/orders/:orderId", todo);

app.get("/users/:userId/funds", todo);

const port = Number(process.env.PORT ?? 8000);
app.listen(port, () => {
  console.log(`listening on :${port}`);
});
