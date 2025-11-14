# tasks.py
import os
import csv
import time
import json
import redis
import psycopg2
from psycopg2.extras import execute_values
from celery import Celery
from dotenv import load_dotenv
load_dotenv()

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
DATABASE_URL = os.environ.get("DATABASE_URL")

redis_client = redis.Redis.from_url(REDIS_URL, decode_responses=True)

celery_app = Celery('tasks', broker=REDIS_URL, backend=REDIS_URL)
celery_app.conf.task_routes = {'app.tasks.import_csv_task': {'queue': 'imports'}}

BATCH_SIZE = 2000  # tune for performance

def set_progress(upload_id, percent, status, extra=None):
    payload = {"percent": percent, "status": status}
    if extra:
        payload.update(extra)
    redis_client.set(f"progress:{upload_id}", json.dumps(payload))

@celery_app.task(bind=True)
def import_csv_task(self, upload_id: str, filepath: str):
    set_progress(upload_id, 0, "Starting")
    conn = psycopg2.connect(DATABASE_URL)
    cur = conn.cursor()
    total = 0
    # First, get number of lines (fast enough)
    with open(filepath, 'r', newline='', encoding='utf-8') as f:
        for _ in f:
            total += 1
    if total == 0:
        set_progress(upload_id, 100, "No rows found")
        return {"status":"no_rows"}
    set_progress(upload_id, 1, "Parsing CSV", {"rows": total})
    processed = 0
    batch = []
    with open(filepath, 'r', newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        columns = ['sku', 'name', 'description', 'price']  # expected CSV columns. If different, adapt
        for row in reader:
            sku = (row.get('sku') or row.get('SKU') or row.get('Sku') or "").strip()
            if not sku:
                # skip if no SKU
                processed += 1
                continue
            name = row.get('name') or row.get('Name') or ""
            description = row.get('description') or row.get('Description') or ""
            price = row.get('price') or row.get('Price') or ""
            sku_lower = sku.lower()
            batch.append( (sku, sku_lower, name, description, price, True) )
            if len(batch) >= BATCH_SIZE:
                # upsert batch
                sql = """
                INSERT INTO products (sku, sku_lower, name, description, price, active)
                VALUES %s
                ON CONFLICT (sku_lower) DO UPDATE
                SET sku = EXCLUDED.sku,
                    name = EXCLUDED.name,
                    description = EXCLUDED.description,
                    price = EXCLUDED.price,
                    active = EXCLUDED.active
                """
                execute_values(cur, sql, batch)
                conn.commit()
                processed += len(batch)
                percent = int(processed / total * 100)
                set_progress(upload_id, percent, "Importing", {"processed": processed})
                batch = []
        # final batch
        if batch:
            sql = """
            INSERT INTO products (sku, sku_lower, name, description, price, active)
            VALUES %s
            ON CONFLICT (sku_lower) DO UPDATE
            SET sku = EXCLUDED.sku,
                name = EXCLUDED.name,
                description = EXCLUDED.description,
                price = EXCLUDED.price,
                active = EXCLUDED.active
            """
            execute_values(cur, sql, batch)
            conn.commit()
            processed += len(batch)
            set_progress(upload_id, int(processed/total*100), "Importing", {"processed": processed})
    cur.close()
    conn.close()
    set_progress(upload_id, 100, "Import Complete", {"processed": processed})
    # trigger webhooks by pushing a list; a separate small function could read webhooks and fire them
    redis_client.publish("events", json.dumps({"event":"import_complete","upload_id": upload_id, "rows": processed}))
    return {"processed": processed}
