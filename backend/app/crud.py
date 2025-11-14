# crud.py
from sqlalchemy.orm import Session
from . import models, schemas
from typing import List, Optional

def get_product(db: Session, product_id: int):
    return db.query(models.Product).filter(models.Product.id == product_id).first()

def get_products(db: Session, skip: int = 0, limit: int = 50, filters: dict = None):
    q = db.query(models.Product)
    if filters:
        if 'sku' in filters:
            q = q.filter(models.Product.sku.ilike(f"%{filters['sku']}%"))
        if 'name' in filters:
            q = q.filter(models.Product.name.ilike(f"%{filters['name']}%"))
        if 'active' in filters:
            q = q.filter(models.Product.active == filters['active'])
    total = q.count()
    items = q.offset(skip).limit(limit).all()
    return total, items

def create_or_update_product(db: Session, p: schemas.ProductIn):
    sku_lower = p.sku.strip().lower()
    existing = db.query(models.Product).filter(models.Product.sku_lower == sku_lower).first()
    if existing:
        existing.sku = p.sku
        existing.name = p.name
        existing.description = p.description
        existing.price = p.price
        existing.active = p.active
        db.add(existing)
        db.commit()
        db.refresh(existing)
        return existing
    obj = models.Product(
        sku=p.sku.strip(),
        sku_lower=sku_lower,
        name=p.name,
        description=p.description,
        price=p.price,
        active=p.active
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj

def delete_product(db: Session, product_id: int):
    obj = get_product(db, product_id)
    if obj:
        db.delete(obj)
        db.commit()
        return True
    return False

def delete_all_products(db: Session):
    db.query(models.Product).delete()
    db.commit()

# Webhooks
def list_webhooks(db: Session):
    return db.query(models.Webhook).all()

def create_webhook(db: Session, wh: schemas.WebhookIn):
    obj = models.Webhook(url=str(wh.url), event=wh.event, enabled=wh.enabled)
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj

def update_webhook(db: Session, webhook_id: int, wh: schemas.WebhookIn):
    obj = db.query(models.Webhook).get(webhook_id)
    if not obj:
        return None
    obj.url = str(wh.url)
    obj.event = wh.event
    obj.enabled = wh.enabled
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj

def delete_webhook(db: Session, webhook_id: int):
    obj = db.query(models.Webhook).get(webhook_id)
    if obj:
        db.delete(obj)
        db.commit()
        return True
    return False
