import os
import socket
import time
import redis
from fastapi import FastAPI, HTTPException
from prometheus_fastapi_instrumentator import Instrumentator

app = FastAPI(title="PulseOrder FinOps API")
Instrumentator().instrument(app).expose(app)

REDIS_HOST = os.getenv("REDIS_HOST", "pulseorder-redis")
r = redis.Redis(host=REDIS_HOST, port=6379, decode_responses=True, socket_connect_timeout=1)

@app.get("/healthz")
def healthz():
    return {"status": "alive"}

@app.get("/readyz")
def readyz():
    try:
        r.ping()
        return {"status": "ready"}
    except Exception:
        raise HTTPException(status_code=503, detail="Redis unavailable")

@app.get("/whoami")
def whoami():
    return {"pod": socket.gethostname(), "timestamp": time.time()}

@app.post("/order/{item_id}")
def create_order(item_id: str):
    try:
        count = r.incr(f"orders:{item_id}")
        return {"pod": socket.gethostname(), "item_id": item_id, "total_orders": count}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
