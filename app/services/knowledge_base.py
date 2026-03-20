import json
from pathlib import Path
from app.config import settings

# Категории и их маппинг к типам диалогов
CATEGORY_MAP = {
    "communication": ["general", "deposit", "withdrawal", "account", "bonus", "betting", "routing"],
    "general": ["general", "deposit", "withdrawal", "account", "bonus", "betting", "routing"],
    "routing": ["routing"],
    "finance_deposit": ["deposit"],
    "finance_withdrawal": ["withdrawal"],
    "account": ["account"],
    "disputes": ["disputes", "betting", "general"],
    "procedures": ["bonus", "betting", "procedures"],
}

_regulations: list[dict] | None = None


def load_regulations() -> list[dict]:
    global _regulations
    if _regulations is not None:
        return _regulations

    reg_file = settings.knowledge_base_dir / "regulations.json"
    if not reg_file.exists():
        _regulations = []
        return _regulations

    with open(reg_file, encoding="utf-8") as f:
        data = json.load(f)

    _regulations = data.get("regulations", [])
    return _regulations


def get_relevant(dialogue_type: str) -> list[dict]:
    """Возвращает список регламентов, релевантных для данного типа диалога."""
    regulations = load_regulations()
    if not regulations:
        return []

    relevant = []
    for reg in regulations:
        cat = reg.get("category", "general")
        applicable_types = CATEGORY_MAP.get(cat, [])
        # communication и general — всегда включаем
        if cat in ("communication", "general") or dialogue_type in applicable_types:
            relevant.append(reg)

    return relevant


def format_regulations_for_prompt(regulations: list[dict]) -> str:
    """Форматирует регламенты в текст для системного промпта."""
    if not regulations:
        return "(база знаний не загружена — проверьте что скрипт prepare_knowledge_base.py был запущен)"

    parts = []
    for reg in regulations:
        title = reg.get("title", reg.get("source_file", "Без названия"))
        content = reg.get("content", "")
        parts.append(f"### {title}\n{content}")

    return "\n\n---\n\n".join(parts)


def get_regulation_titles(regulations: list[dict]) -> list[str]:
    return [reg.get("title", reg.get("source_file", "")) for reg in regulations]


def reload():
    global _regulations
    _regulations = None
    load_regulations()
