from sqlalchemy import Column, String, Float, Text, DateTime, Integer, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from uuid import uuid4
from app.database import Base


class CheckResult(Base):
    __tablename__ = "check_results"

    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    input_type = Column(String)          # text | file | screenshot
    dialogue_text = Column(Text)
    dialogue_preview = Column(String(300))
    dialogue_type = Column(String)       # deposit | withdrawal | account | bonus | betting | routing | general

    overall_score = Column(Float)

    # 7 критериев
    dialogue_structure_score = Column(Float)
    request_clarification_score = Column(Float)
    response_quality_score = Column(Float)
    objection_handling_score = Column(Float)
    communication_quality_score = Column(Float)
    program_usage_score = Column(Float)
    critical_errors_score = Column(Float)

    result_json = Column(Text)           # полный JSON от LLM
    regulations_used = Column(Text)      # JSON-массив

    violations = relationship("CheckViolation", back_populates="check_result", cascade="all, delete-orphan")


class CheckViolation(Base):
    __tablename__ = "check_violations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    check_id = Column(String, ForeignKey("check_results.id"))

    rule = Column(String)
    source = Column(String)
    description = Column(Text)
    severity = Column(String)    # critical | major | minor
    criterion = Column(String)

    check_result = relationship("CheckResult", back_populates="violations")
