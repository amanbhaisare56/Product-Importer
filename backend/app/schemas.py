# schemas.py
from pydantic import BaseModel, HttpUrl
from typing import Optional

class ProductIn(BaseModel):
    sku: str
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[str] = None
    active: Optional[bool] = True

class ProductOut(ProductIn):
    id: int

    class Config:
        orm_mode = True

class WebhookIn(BaseModel):
    url: HttpUrl
    event: str
    enabled: bool = True

class WebhookOut(WebhookIn):
    id: int
    class Config:
        orm_mode = True
