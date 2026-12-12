# Hiring day: backend starter

Read the task PDF first. This repo gives you the plumbing so you can spend the hour on the money logic.

## What is here

| Path | What it is |
|------|------------|
| `CONTRACT.md` | The fixed HTTP contract. Our tools call it; do not change routes or field names. |
| `tools/replay.py` | Sends the 11-event sequence from the PDF and prints every response plus final funds. It does not tell you if you are right. |
| `python/` | FastAPI stub, every route returns 501. |
| `node-ts/` | Express 5 + TypeScript (strict) stub, every route returns 501. |
| `go/` | Go 1.22+ `net/http` stub, standard library only, every route returns 501. |
| `docker-compose.yml` | Optional Postgres 16 and Redis 7, if you choose them. |
| `DECISIONS.md` | Fill this in. |

Pick one stub and delete the other two. Another language is fine if you keep the contract and port 8000.

## Start

Use this repo as a GitHub template ("Use this template"), so your submission is your own repo.

```bash
# Python 3.10+
cd python && python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
uvicorn app.main:app --port 8000

# Node 20+
cd node-ts && npm install && npm run dev

# Go 1.22+
cd go && go run .

# Optional storage
docker compose up -d postgres
```

Then, in another terminal:

```bash
python3 tools/replay.py                    # default http://localhost:8000
python3 tools/replay.py http://localhost:9000
```

## What is NOT here, on purpose

Storage, money handling, locking, idempotency, order states, the concurrency test. That is the task.

## Submit

Push to your repo and share the link by minute 50. Paste the output of `tools/replay.py` at the end of this README.
