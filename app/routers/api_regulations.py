import json
import io
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from pydantic import BaseModel

from app.config import settings
from app.services import knowledge_base as kb
from app.services.pdf_service import pdf_to_images
from app.services.ocr_service import ocr_image

router = APIRouter()

REGULATIONS_FILE = settings.knowledge_base_dir / "regulations.json"
CATEGORIES = [
    "general", "communication", "routing",
    "finance_deposit", "finance_withdrawal",
    "account", "disputes", "procedures",
]


def _load_data() -> dict:
    if not REGULATIONS_FILE.exists():
        return {"version": "1.0", "total_documents": 0, "regulations": []}
    with open(REGULATIONS_FILE, encoding="utf-8") as f:
        return json.load(f)


def _save_data(data: dict):
    data["total_documents"] = len(data.get("regulations", []))
    with open(REGULATIONS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    kb.reload()


# --- Список регламентов ---
@router.get("/regulations")
async def list_regulations():
    data = _load_data()
    items = []
    for r in data.get("regulations", []):
        items.append({
            "id": r.get("id", ""),
            "title": r.get("title", ""),
            "category": r.get("category", "general"),
            "source_file": r.get("source_file", ""),
            "content_length": len(r.get("content", "")),
        })
    return {"items": items, "total": len(items), "categories": CATEGORIES}


# --- Получить один регламент ---
@router.get("/regulations/{reg_id}")
async def get_regulation(reg_id: str):
    data = _load_data()
    for r in data.get("regulations", []):
        if r.get("id") == reg_id:
            return r
    raise HTTPException(404, "Регламент не найден")


# --- Обновить регламент (title, category, content) ---
class RegulationUpdate(BaseModel):
    title: str
    category: str
    content: str


@router.put("/regulations/{reg_id}")
async def update_regulation(reg_id: str, body: RegulationUpdate):
    data = _load_data()
    for r in data.get("regulations", []):
        if r.get("id") == reg_id:
            r["title"] = body.title
            r["category"] = body.category
            r["content"] = body.content
            _save_data(data)
            return {"ok": True}
    raise HTTPException(404, "Регламент не найден")


# --- Удалить регламент ---
@router.delete("/regulations/{reg_id}")
async def delete_regulation(reg_id: str):
    data = _load_data()
    regs = data.get("regulations", [])
    new_regs = [r for r in regs if r.get("id") != reg_id]
    if len(new_regs) == len(regs):
        raise HTTPException(404, "Регламент не найден")
    data["regulations"] = new_regs
    _save_data(data)
    return {"ok": True}


# --- Добавить регламент вручную (текст) ---
class RegulationCreate(BaseModel):
    title: str
    category: str
    content: str


@router.post("/regulations")
async def create_regulation(body: RegulationCreate):
    data = _load_data()
    regs = data.get("regulations", [])
    new_id = f"reg_{len(regs)+1:03d}_{hash(body.title) % 10000:04d}"
    reg = {
        "id": new_id,
        "source_file": "manual",
        "title": body.title,
        "category": body.category,
        "tags": [],
        "content": body.content,
    }
    regs.append(reg)
    data["regulations"] = regs
    _save_data(data)
    return {"ok": True, "id": new_id}


# --- Загрузить файл (PDF/TXT) → OCR → добавить ---
@router.post("/regulations/upload")
async def upload_regulation(
    file: UploadFile = File(...),
    title: str = Form(...),
    category: str = Form("general"),
):
    filename = file.filename or "file"
    ext = filename.rsplit(".", 1)[-1].lower()

    if ext == "txt":
        content_bytes = await file.read()
        text = content_bytes.decode("utf-8", errors="replace")
    elif ext == "pdf":
        content_bytes = await file.read()
        # Сохраняем PDF временно для PyMuPDF
        tmp_path = settings.knowledge_base_dir / f"_tmp_upload.pdf"
        tmp_path.write_bytes(content_bytes)
        try:
            images = pdf_to_images(tmp_path)
            pages_text = []
            for img_bytes in images:
                page_text = await ocr_image(img_bytes)
                pages_text.append(page_text)
            text = "\n\n---\n\n".join(pages_text)
        finally:
            tmp_path.unlink(missing_ok=True)
    else:
        raise HTTPException(400, f"Формат .{ext} не поддерживается. Допустимые: PDF, TXT")

    if not text.strip():
        raise HTTPException(400, "Файл пуст или не удалось извлечь текст")

    data = _load_data()
    regs = data.get("regulations", [])
    new_id = f"reg_{len(regs)+1:03d}_{hash(title) % 10000:04d}"
    reg = {
        "id": new_id,
        "source_file": filename,
        "title": title,
        "category": category,
        "tags": [],
        "content": text,
    }
    regs.append(reg)
    data["regulations"] = regs
    _save_data(data)
    return {"ok": True, "id": new_id, "content_length": len(text)}
