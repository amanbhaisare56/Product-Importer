# main.py
import os
import json
import time
import uuid
import redis
import asyncio
from fastapi import FastAPI, UploadFile, File, WebSocket, WebSocketDisconnect, Depends, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from .db import SessionLocal, engine, Base
from . import models, crud, schemas, tasks, utils

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Product Importer")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
redis_client = redis.Redis.from_url(REDIS_URL, decode_responses=True)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.post("/upload")
async def upload_csv(file: UploadFile = File(...)):
    uid, path = utils.make_upload_path()
    # save quickly to disk
    with open(path, "wb") as f:
        while True:
            chunk = await file.read(1024*1024)
            if not chunk:
                break
            f.write(chunk)
    # create initial progress
    tasks.set_progress(uid, 0, "Queued")
    # enqueue background task
    tasks.import_csv_task.delay(uid, path)
    return {"upload_id": uid, "status": "queued"}

@app.websocket("/ws/progress/{upload_id}")
async def websocket_progress(websocket: WebSocket, upload_id: str):
    await websocket.accept()
    try:
        while True:
            data = redis_client.get(f"progress:{upload_id}")
            if data:
                await websocket.send_text(data)
                parsed = json.loads(data)
                if parsed.get("percent", 0) >= 100:
                    await websocket.close()
                    break
            await websocket.send_text(json.dumps({"percent": 0, "status": "waiting"}))
            await asyncio.sleep(0.7)
    except WebSocketDisconnect:
        return

# --- CRUD endpoints for products
@app.get("/products")
def list_products(page: int = 1, per_page: int = 25, sku: str = None, name: str = None, active: str = None, db: Session = Depends(get_db)):
    filters = {}
    if sku:
        filters['sku'] = sku
    if name:
        filters['name'] = name
    if active is not None:
        # expect 'true' or 'false'
        filters['active'] = active.lower() == 'true'
    skip = (page - 1) * per_page
    total, items = crud.get_products(db, skip=skip, limit=per_page, filters=filters)
    return {"total": total, "items": items}

@app.post("/products", response_model=schemas.ProductOut)
def create_product(payload: schemas.ProductIn, db: Session = Depends(get_db)):
    obj = crud.create_or_update_product(db, payload)
    return obj

@app.put("/products/{product_id}", response_model=schemas.ProductOut)
def update_product(product_id: int, payload: schemas.ProductIn, db: Session = Depends(get_db)):
    existing = crud.get_product(db, product_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Product not found")
    payload.sku = payload.sku
    obj = crud.create_or_update_product(db, payload)
    return obj

@app.delete("/products/{product_id}")
def delete_product(product_id: int, db: Session = Depends(get_db)):
    ok = crud.delete_product(db, product_id)
    return {"ok": ok}

@app.delete("/products")
def delete_all(db: Session = Depends(get_db)):
    crud.delete_all_products(db)
    return {"ok": True}

# --- Webhook APIs
@app.get("/webhooks")
def list_webhooks(db: Session = Depends(get_db)):
    return crud.list_webhooks(db)

@app.post("/webhooks", response_model=schemas.WebhookOut)
def add_webhook(payload: schemas.WebhookIn, db: Session = Depends(get_db)):
    return crud.create_webhook(db, payload)

@app.put("/webhooks/{webhook_id}", response_model=schemas.WebhookOut)
def edit_webhook(webhook_id: int, payload: schemas.WebhookIn, db: Session = Depends(get_db)):
    obj = crud.update_webhook(db, webhook_id, payload)
    if not obj:
        raise HTTPException(status_code=404)
    return obj

@app.delete("/webhooks/{webhook_id}")
def remove_webhook(webhook_id: int, db: Session = Depends(get_db)):
    ok = crud.delete_webhook(db, webhook_id)
    return {"ok": ok}

@app.post("/webhooks/test")
def test_webhook(url: str):
    # simple test call
    import requests, time
    start = time.time()
    try:
        r = requests.post(url, json={"test": True}, timeout=5)
        return {"status_code": r.status_code, "elapsed_ms": int((time.time()-start)*1000)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
