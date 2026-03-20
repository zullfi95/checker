import json
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.database import get_db
from app.models import CheckResult
from app.schemas import HistoryResponse, CheckResultSummary, CheckResultResponse

router = APIRouter()


@router.get("/history", response_model=HistoryResponse)
async def get_history(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    offset = (page - 1) * per_page
    total = db.query(CheckResult).count()
    records = (
        db.query(CheckResult)
        .order_by(desc(CheckResult.created_at))
        .offset(offset)
        .limit(per_page)
        .all()
    )

    items = [
        CheckResultSummary(
            id=r.id,
            created_at=r.created_at,
            input_type=r.input_type,
            dialogue_type=r.dialogue_type or "general",
            overall_score=r.overall_score or 0,
            dialogue_preview=r.dialogue_preview or "",
            annotation_count=len(r.violations),
        )
        for r in records
    ]

    return HistoryResponse(items=items, total=total, page=page, per_page=per_page)


@router.get("/history/{check_id}", response_model=CheckResultResponse)
async def get_check_detail(check_id: str, db: Session = Depends(get_db)):
    record = db.query(CheckResult).filter(CheckResult.id == check_id).first()
    if not record:
        from fastapi import HTTPException
        raise HTTPException(404, "Проверка не найдена")
    return CheckResultResponse.model_validate_json(record.result_json)
