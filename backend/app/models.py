# models.py
from sqlalchemy import Column, Integer, String, Boolean, Text, UniqueConstraint
from sqlalchemy.sql import func
from .db import Base
from sqlalchemy import Index

class Product(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True, index=True)
    sku = Column(String(255), nullable=False)
    sku_lower = Column(String(255), nullable=False)
    name = Column(String(1000))
    description = Column(Text)
    price = Column(String(100))
    active = Column(Boolean, default=True)

    __table_args__ = (
        UniqueConstraint('sku_lower', name='uq_sku_lower'),
    )

class Webhook(Base):
    __tablename__ = "webhooks"
    id = Column(Integer, primary_key=True, index=True)
    url = Column(String(2048), nullable=False)
    event = Column(String(100), nullable=False)  # e.g., import_complete, product_created
    enabled = Column(Boolean, default=True)
