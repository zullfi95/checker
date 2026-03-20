import json
import traceback
from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from sqlalchemy.orm import Session

from app.schemas import TextCheckRequest, CheckResultResponse
from app.services import parser_service, analyzer_service, ocr_service
from app.database import get_db
from app.models import CheckResult, CheckViolation

router = APIRouter()


def _get_score(criteria: dict, key: str) -> float | None:
    c = criteria.get(key)
    return c.score if c else None


def _save_result(result: CheckResultResponse, db: Session):
    criteria = result.criteria
    violations = []
    for ann in result.annotations:
        violations.append(CheckViolation(
            check_id=result.id,
            rule=ann.comment[:200],
            source=ann.regulation,
            description=ann.comment,
            severity="critical" if ann.type == "error" else ("major" if ann.type == "warning" else "minor"),
            criterion=",".join(ann.criteria),
        ))

    record = CheckResult(
        id=result.id,
        created_at=result.created_at,
        input_type=result.input_type,
        dialogue_text=result.messages and "\n".join(
            f"{'Оператор' if m.role == 'operator' else 'Клиент'}: {m.text}"
            for m in result.messages
        ) or "",
        dialogue_preview=result.dialogue_preview,
        dialogue_type=result.dialogue_type,
        overall_score=result.overall_score,
        dialogue_structure_score=_get_score(criteria, "dialogue_structure"),
        request_clarification_score=_get_score(criteria, "request_clarification"),
        response_quality_score=_get_score(criteria, "response_quality"),
        objection_handling_score=_get_score(criteria, "objection_handling"),
        communication_quality_score=_get_score(criteria, "communication_quality"),
        program_usage_score=_get_score(criteria, "program_usage"),
        critical_errors_score=_get_score(criteria, "critical_errors"),
        result_json=result.model_dump_json(),
        regulations_used=json.dumps(result.regulations_used, ensure_ascii=False),
        violations=violations,
    )
    db.add(record)
    db.commit()


@router.post("/check/text", response_model=CheckResultResponse)
async def check_text(body: TextCheckRequest, db: Session = Depends(get_db)):
    try:
        dialogue = parser_service.parse_text(body.dialogue_text)
        if not dialogue.messages:
            raise HTTPException(400, "Не удалось распознать сообщения в тексте")
        result = await analyzer_service.analyze_dialogue(dialogue, "text")
        _save_result(result, db)
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, detail=f"{type(e).__name__}: {e}\n{traceback.format_exc()}")


@router.post("/check/file", response_model=CheckResultResponse)
async def check_file(file: UploadFile = File(...), db: Session = Depends(get_db)):
    allowed = {"txt", "csv", "json", "xlsx"}
    ext = (file.filename or "").rsplit(".", 1)[-1].lower()
    if ext not in allowed:
        raise HTTPException(400, f"Формат .{ext} не поддерживается. Допустимые: {', '.join(allowed)}")
    content = await file.read()
    dialogue = parser_service.parse_file(content, file.filename or "file.txt")
    if not dialogue.messages:
        raise HTTPException(400, "Не удалось распознать сообщения в файле")
    result = await analyzer_service.analyze_dialogue(dialogue, "file")
    _save_result(result, db)
    return result


@router.post("/check/screenshot", response_model=CheckResultResponse)
async def check_screenshot(file: UploadFile = File(...), db: Session = Depends(get_db)):
    allowed = {"png", "jpg", "jpeg", "webp"}
    ext = (file.filename or "").rsplit(".", 1)[-1].lower()
    if ext not in allowed:
        raise HTTPException(400, f"Формат .{ext} не поддерживается. Допустимые: {', '.join(allowed)}")
    content = await file.read()
    ocr_text = await ocr_service.ocr_screenshot(content)
    dialogue = parser_service.parse_text(ocr_text)
    if not dialogue.messages:
        raise HTTPException(400, "Не удалось распознать текст на скриншоте")
    result = await analyzer_service.analyze_dialogue(dialogue, "screenshot")
    _save_result(result, db)
    return result
