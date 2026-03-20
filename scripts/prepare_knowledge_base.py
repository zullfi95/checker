"""
Одноразовый скрипт: OCR всех PDF-регламентов → knowledge_base/regulations.json

Запуск:
    cd e:/Cheker
    python scripts/prepare_knowledge_base.py

Требования:
    - OPENAI_API_KEY заполнен в .env
    - Папка Reglaments/ содержит все 22 PDF
"""
import asyncio
import json
import sys
import unicodedata
from pathlib import Path

# Принудительно UTF-8 для вывода в Windows-терминале
if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Добавляем корень проекта в sys.path
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from app.config import settings
from app.services.pdf_service import pdf_to_images
from app.services.ocr_service import ocr_image


# Маппинг файлов → метаданные
REGULATION_META = {
    "тон оф войс.pdf": {
        "title": "Тон оф войс (Tone of Voice)",
        "category": "communication",
        "tags": ["тон", "вежливость", "стиль", "обращение", "приветствие"],
    },
    "работа с возражениями.pdf": {
        "title": "Работа с возражениями",
        "category": "communication",
        "tags": ["возражения", "жалобы", "конфликт", "недовольство"],
    },
    "чего хотят клиенты.pdf": {
        "title": "Чего хотят клиенты",
        "category": "communication",
        "tags": ["клиент", "ожидания", "потребности"],
    },
    "Правила_работы_с_клиентами_Rules_for_working_with_clients.pdf": {
        "title": "Правила работы с клиентами",
        "category": "general",
        "tags": ["правила", "стандарты", "обслуживание"],
    },
    "Pегламент работы оператора (1).pdf": {
        "title": "Регламент работы оператора",
        "category": "general",
        "tags": ["регламент", "процедуры", "оператор"],
    },
    "17644-export.pdf": {
        "title": "Третья линия поддержки",
        "category": "routing",
        "tags": ["3 линия", "эскалация", "нетипичные запросы", "JIRA"],
    },
    "18266-export.pdf": {
        "title": "Другие ГЕО — передача чата",
        "category": "routing",
        "tags": ["ГЕО", "передача", "другой регион", "перевод чата"],
    },
    "37168-export.pdf": {
        "title": "Передача клиента на другую линию",
        "category": "routing",
        "tags": ["передача", "линии", "маршрутизация", "Premium", "Welcome"],
    },
    "Депозит не поступил на счёт.pdf": {
        "title": "Депозит не поступил на счёт",
        "category": "finance_deposit",
        "tags": ["депозит", "пополнение", "не поступил", "баланс"],
    },
    "Не поступил вывод.pdf": {
        "title": "Не поступил вывод",
        "category": "finance_withdrawal",
        "tags": ["вывод", "выплата", "не поступил", "задержка"],
    },
    "Поступила_некорректная_сумма_выплаты.pdf": {
        "title": "Некорректная сумма выплаты",
        "category": "finance_withdrawal",
        "tags": ["вывод", "сумма", "некорректно", "выплата"],
    },
    "Изменение данных учётной записи.pdf": {
        "title": "Изменение данных учётной записи",
        "category": "account",
        "tags": ["аккаунт", "данные", "изменение", "верификация"],
    },
    "Номер телефона не подходит.pdf": {
        "title": "Номер телефона не подходит",
        "category": "account",
        "tags": ["телефон", "верификация", "номер", "SMS"],
    },
    "Требование_вернуть_проигранные_деньги.pdf": {
        "title": "Требование вернуть проигранные деньги",
        "category": "disputes",
        "tags": ["возврат", "проигрыш", "жалоба", "спор"],
    },
    "Переговоры и ставки_Negotiations and bets.pdf": {
        "title": "Переговоры и ставки",
        "category": "disputes",
        "tags": ["ставки", "споры", "переговоры", "купоны"],
    },
    "22690-export.pdf": {
        "title": "Расчёт спортивных купонов",
        "category": "procedures",
        "tags": ["купоны", "расчёт", "ставки", "Rocket Chat"],
    },
    "28691-export.pdf": {
        "title": "Начисление бонусов (Online Benefits)",
        "category": "procedures",
        "tags": ["бонусы", "начисление", "промокоды", "акции"],
    },
    "26353-export.pdf": {
        "title": "JivoChat — работа в системе",
        "category": "procedures",
        "tags": ["JivoChat", "интерфейс", "диалоги", "фиксация"],
    },
    "Взаимодействие_с_отделами_Interaction_with_departments.pdf": {
        "title": "Взаимодействие с отделами",
        "category": "procedures",
        "tags": ["отделы", "взаимодействие", "эскалация"],
    },
    "временной таргетинг.pdf": {
        "title": "Временной таргетинг",
        "category": "procedures",
        "tags": ["тайминг", "время", "смены", "расписание"],
    },
    "политика предоставления инф.pdf": {
        "title": "Политика предоставления информации",
        "category": "procedures",
        "tags": ["информация", "политика", "конфиденциальность"],
    },
    "возможные вопросы клиента.pdf": {
        "title": "Возможные вопросы клиента",
        "category": "general",
        "tags": ["вопросы", "FAQ", "типичные обращения"],
    },
}

# Категории, которые всегда подключаются к промпту
ALWAYS_INCLUDE = {"communication", "general"}

# Маппинг темы диалога → категории регламентов
TOPIC_TO_CATEGORIES = {
    "deposit": {"finance_deposit"},
    "withdrawal": {"finance_withdrawal"},
    "account": {"account"},
    "bonus": {"procedures"},
    "betting": {"procedures", "disputes"},
    "routing": {"routing"},
    "disputes": {"disputes"},
    "general": set(),
}


async def ocr_pdf(pdf_path: Path, out_dir: Path) -> str:
    """OCR одного PDF, возвращает распознанный текст."""
    out_file = out_dir / (pdf_path.stem + ".txt")

    if out_file.exists():
        print(f"  [пропуск] {pdf_path.name} — уже распознан")
        return out_file.read_text(encoding="utf-8")

    print(f"  [OCR] {pdf_path.name} ...", end=" ", flush=True)
    images = pdf_to_images(pdf_path)
    pages_text = []
    for i, img_bytes in enumerate(images):
        text = await ocr_image(img_bytes)
        pages_text.append(text)
        print(f"стр.{i+1}", end=" ", flush=True)

    full_text = "\n\n---\n\n".join(pages_text)
    out_file.write_text(full_text, encoding="utf-8")
    print(f"→ сохранён ({len(full_text)} символов)")
    return full_text


async def main():
    reglaments_dir = settings.reglaments_dir
    kb_dir = settings.knowledge_base_dir
    raw_dir = kb_dir / "raw_texts"
    raw_dir.mkdir(parents=True, exist_ok=True)

    # Нормализованный маппинг для сравнения имён файлов
    norm_meta = {unicodedata.normalize("NFC", k): v for k, v in REGULATION_META.items()}

    pdfs = list(reglaments_dir.glob("*.pdf"))
    print(f"Найдено PDF: {len(pdfs)}")

    regulations = []
    for pdf_path in sorted(pdfs):
        meta = norm_meta.get(unicodedata.normalize("NFC", pdf_path.name))
        if not meta:
            print(f"  [нет метаданных] {pdf_path.name} — пропуск")
            continue

        text = await ocr_pdf(pdf_path, raw_dir)

        regulations.append({
            "id": f"reg_{len(regulations)+1:03d}",
            "source_file": pdf_path.name,
            "title": meta["title"],
            "category": meta["category"],
            "tags": meta["tags"],
            "content": text,
        })

    # Сохраняем JSON базы знаний
    output = {
        "version": "1.0",
        "total_documents": len(regulations),
        "always_include_categories": list(ALWAYS_INCLUDE),
        "topic_to_categories": {k: list(v) for k, v in TOPIC_TO_CATEGORIES.items()},
        "regulations": regulations,
    }

    out_path = kb_dir / "regulations.json"
    out_path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nГотово! Сохранено {len(regulations)} регламентов → {out_path}")


if __name__ == "__main__":
    asyncio.run(main())
