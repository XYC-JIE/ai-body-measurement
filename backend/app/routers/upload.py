from fastapi import APIRouter, UploadFile, File, Form, HTTPException
import os
from datetime import datetime
import uuid

from app.config import settings
from app.services.photo_quality import check_image_bytes

router = APIRouter()

UPLOAD_DIR = "uploads"
MAX_FILE_SIZE = settings.MAX_FILE_SIZE
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}


def _save_bytes(content: bytes, extension: str) -> str:
    today = datetime.now().strftime("%Y%m%d")
    save_dir = os.path.join(UPLOAD_DIR, today)
    os.makedirs(save_dir, exist_ok=True)
    file_path = os.path.join(save_dir, f"{uuid.uuid4().hex}{extension}")
    with open(file_path, "wb") as buffer:
        buffer.write(content)
    return file_path.replace("\\", "/")


@router.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    file_extension = os.path.splitext(file.filename or "")[1]
    content = await file.read()
    url_path = _save_bytes(content, file_extension)
    return {"url": url_path}


@router.post("/check")
def check_photo(file: UploadFile = File(...), view: str = Form(None)):
    extension = os.path.splitext(file.filename or "")[1].lower().lstrip(".")
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="仅支持 JPG/PNG 图片")

    content = file.file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="图片超过 10MB")

    try:
        quality = check_image_bytes(content, view_hint=view or None)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    url_path = _save_bytes(content, f".{extension}")
    return {"url": url_path, **quality}
