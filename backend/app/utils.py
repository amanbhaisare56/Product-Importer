# utils.py
import os
import uuid

def make_upload_path():
    os.makedirs("/uploads", exist_ok=True)
    uid = str(uuid.uuid4())
    return uid, f"/uploads/{uid}.csv"
