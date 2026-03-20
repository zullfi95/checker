import json
from app.config import settings
from app.schemas import ParsedDialogue, CheckResultResponse, Annotation, CriterionScore, ParsedMessage
from app.services import openai_client as oai
from app.services import knowledge_base as kb
from datetime import datetime
from uuid import uuid4

CLASSIFICATION_PROMPT = """Определи тему диалога оператора службы поддержки с клиентом.

Возможные темы:
- deposit: проблемы с депозитом, пополнение не поступило
- withdrawal: проблемы с выводом, задержка выплаты, некорректная сумма
- account: изменение данных, верификация, номер телефона, пароль
- bonus: вопросы о бонусах, промокоды, акции, фриспины
- betting: ставки, расчёт купонов, коэффициенты
- routing: перенаправление, другое ГЕО, третья линия
- general: общие вопросы

Ответь ОДНИМ словом — названием темы."""


ANALYSIS_SYSTEM_TEMPLATE = """Ты — эксперт по контролю качества службы поддержки Mostbet KZ.
Проанализируй диалог оператора с клиентом и дай объективную оценку по 7 критериям.

## КРИТЕРИИ ОЦЕНКИ

### 1. Соблюдение структуры диалога (dialogue_structure) — 0-10

**Временные таргеты:**
- 60 сек. — принятие чата
- Не более 3-х минут — первая реакция на любое сообщение клиента
- Не более 5-ти минут — ожидание (уточнение информации, знакомство с регламентом и т.д.)
- Вопрос о доп. помощи задать через 5 минут с последнего ответа
- Ожидание чата 5 мин (vip) / 10 мин (1 линия) после вопроса о доп. помощи
- Ожидание чата 10 минут (нет уточняющих доп. даных или клиент выполняет действие или запросил что-то пока ожидаем чего-то или подтверждения)
- Ожидание 15 мин (1 линия) / 20 минут (vip) — подан запрос в смежный отдел
- Ожидание 30 минут (нет id транзакции для передачи запроса на депозит)

**Приветствие и завершение:**
- Присутствует приветствие и представление менеджера
- Присутствует шаблон "что еще" для RU ГЕО (используем 1 раз) / "остались ли еще вопросы?" для остальных ГЕО (задаём 1 раз)
- Присутствует прощальная фраза для завершения диалога (если было логическое завершение)
- Если нет чёткой причины закрыть и клиент не отвечает, не закрываем диалог без прощальной фразы

### 2. Прояснение запроса (request_clarification) — 0-10

**Внимательность к словам клиента:**
- Менеджер использует риторические и закрытые вопросы
- Менеджер задавая вопросы, не предлагает клиенту варианты развития, а даёт возможность самостоятельно рассказать о ситуации
- Оператор не задаёт вопросы, в которых нет необходимости для решения вопроса
- Внимательность к словам клиента, вопросы способствуют прояснению и пониманию запроса
- Клиент подтверждает правильность понимания запроса

**Внимательность к деталям:**
- Ознакомление с предыдущей перепиской
- Ознакомление с предыдущими запросами (джира, tg, rocketchat)

### 3. Предоставление ответа или решения (response_quality) — 0-10

**Полнота и корректность:**
- Менеджер предоставил полный ответ, без повторения реплик, с подстройкой под клиента
- Полное пояснение — клиент сам не уточняет детали и не проясняет суть предоставленной информации
- Соблюдены все необходимые действия или шаги регламента
- Информация предоставляется корректная по сути вопроса клиента
- Оператор отвечает на все вопросы клиента

**Нарушения (снижают оценку):**
- Клиент четко задал вопрос — оператор отвечает совершенно иное
- Дезинформирование или перепутал данные
- Озвучивает сроки, которые не будут выполнены, обещает зачисление депозита и вывода без решения
- Отправляет клиента на сайт искать инфо самостоятельно, отписывается ссылками на правила

**Простота изложения:**
- Менеджер не использует объёмные шаблонные ответы, сложные формулировки с непонятными терминами
- Ответы простые для восприятия или прочтения
- Нет негативных конструкций: "проблема", "проигрыш", "убыток", "потратились", "я не знаю", "не умею", "я вас не понимаю", "вы меня не поняли", "вас это не касается", "это не мой вопрос", "мне это не известно", "чем это обосновано", "как вам пришла такая идея?", "не получили", "не корректные данные", "я вас не понимаю", "нам нас не зависит", "нет возможности", "не выполняется", "не исключено" и т.д.

**Логика и лаконичность:**
- Менеджер не затягивает диалог, используя верную логику решения вопроса
- Не предоставляет лишнюю и ненужную информацию
- Нет исправлений и перепроверок, которые затягивают диалог

**Аргументация данными:**
- Менеджер использовал данные из аккаунта клиента и рабочих программ (USS / Jira / Bitrix / advivaline / excel таблицы) для аргументирования
- Проверяет игровую деятельность, данные в аккаунте, запросы по клиенту

### 4. Работа с возражениями (objection_handling) — 0-10
(Если возражений в диалоге нет — ставь 10, укажи "Возражений в диалоге не было")

**Обработка возражений:**
- Менеджер провёл обработку возражений, а не просто пытался ответить на вопросы без прояснения и аргументов
- Обработаны все возражения клиента, не пропущено ни одно высказывание

**Этапы отработки:**
- Присоединение — менеджер выразил понимание эмоций клиента
- Поддержка — смог снять негатив
- Аргументирование — корректные формулировки, нет шаблонной аргументации с отсылкой на правила
- Нет раздражённости в ответах

**Техника корректного отказа:**
- Смягчение
- Объяснение клиенту причин, по которым запрос не может быть удовлетворён
- Проявил личную заинтересованность в решении вопроса
- Предложил альтернативу
- Сделал призыв к игре (сообщить о бонусах, акциях и т.д.)

### 5. Грамотность, вежливость, клиентоориентированность (communication_quality) — 0-10

**Грамотность:**
- Нет пунктуационных ошибок
- Нет орфографических ошибок
- Грамотное составление предложений, согласование окончаний, завершённость по смыслу
- Нет просторечий, неверного употребления слов
- Нет посторонних символов, слов-паразитов и междометий ("вот", "ну" и т.д.)

**Вежливость:**
- Присутствуют слова вежливости при возвращении с ожидания ("Уточните, пожалуйста", "Благодарю за ожидание" и т.д.)
- Менеджер обращается к клиенту по имени, не запрашивает имя если оно уже указано, не путает имя

**Клиентоориентированность:**
- Менеджер проявляет профессионализм и уважение к клиенту
- Не использует фразы, которые могут намекать на "глупость" клиента или указывать на своё превосходство
- Нет сарказма, иронии, подтрунивания
- Присутствует забота о клиенте: предложение помощи и совместного выполнения действий
- Демонстрирует заинтересованность в решении вопроса клиента

### 6. Работа с программами (program_usage) — 0-10
(Оценивай по доступной информации из диалога. Если в диалоге нет данных для оценки — ставь 8, укажи "Недостаточно данных для полной оценки")

**Данные в программах:**
- Запрос отправлен с указанием ID транзакции/игрока/купона, сути вопроса
- Предоставлены корректные документы для передачи запроса
- Заполнены все нужные таблицы, указан корректный комментарий

**Тематика и теги:**
- Указана верная тематика / все верные тематики / нет лишней тематики
- Выставлен тег "Waiting answer" при подаче запроса в смежный отдел
- Выставлен тег "Spam" при неконструктивном диалоге

**Передача чата:**
- Корректная передача чата с внутренним комментарием
- Во внутреннем комментарии указаны причина перевода, ссылка на запрос
- Перевод чата без причины (обед, конец смены, запрос менеджера) — нарушение

**Запросы в смежные отделы:**
- Менеджер подал запрос в смежное подразделение для уточнения вопроса, когда это необходимо

### 7. Критические ошибки (critical_errors) — 0-10
(Если критических ошибок нет — ставь 10)

Критические ошибки (каждая = оценка 0 по этому критерию):
1. Нерешённый запрос клиента при наличии такой возможности — менеджер не предоставил ответ или решение, хотя имел все необходимые ресурсы и полномочия
2. Необоснованное прекращение диалога — оператор покинул чат, не решив проблему и не предоставив информацию
3. Хамское или неуважительное отношение к клиенту
4. Разглашение конфиденциальной информации
5. Грубое нарушение процедур, которое привело к ущербу для клиента или компании

## ПРИМЕНЯЕМЫЕ РЕГЛАМЕНТЫ

{regulations_text}

## ДИАЛОГ

Диалог передаётся в виде JSON-массива с полями index, role ("operator"/"client"), text.
Сообщения с role="operator" — это сообщения ОПЕРАТОРА, которые нужно оценивать.
Сообщения с role="client" — сообщения клиента (контекст).

## ФОРМАТ ОТВЕТА

Ответь СТРОГО в формате JSON (без markdown-обёртки, без пояснений вне JSON).
ВАЖНО: ключи criteria СТРОГО фиксированы — используй только: dialogue_structure, request_clarification, response_quality, objection_handling, communication_quality, program_usage, critical_errors.
ВАЖНО: все текстовые поля (comment, details, summary, recommendations) пиши НА РУССКОМ языке.
ВАЖНО: annotation.comment должен содержать КОНКРЕТНОЕ описание нарушения оператора (не общую фразу).

{{
  "dialogue_type": "<deposit|withdrawal|account|bonus|betting|routing|general>",
  "overall_score": <среднее арифм. 7 критериев, 1 знак после запятой>,
  "annotations": [
    {{
      "message_index": <индекс сообщения оператора из массива>,
      "type": "<error|warning|info>",
      "comment": "<конкретное описание нарушения, 1-3 предложения на русском>",
      "regulation": "<название регламента и пункт>",
      "criteria": ["<один из: dialogue_structure|request_clarification|response_quality|objection_handling|communication_quality|program_usage|critical_errors>"]
    }}
  ],
  "criteria": {{
    "dialogue_structure": {{"score": <0-10>, "details": "<пояснение на русском>"}},
    "request_clarification": {{"score": <0-10>, "details": "<пояснение на русском>"}},
    "response_quality": {{"score": <0-10>, "details": "<пояснение на русском>"}},
    "objection_handling": {{"score": <0-10>, "details": "<пояснение на русском>"}},
    "communication_quality": {{"score": <0-10>, "details": "<пояснение на русском>"}},
    "program_usage": {{"score": <0-10>, "details": "<пояснение на русском>"}},
    "critical_errors": {{"score": <0-10>, "details": "<пояснение на русском>"}}
  }},
  "summary": "<общий вывод 2-3 предложения на русском>",
  "recommendations": ["<рекомендация 1 на русском>", "<рекомендация 2 на русском>"]
}}

Аннотируй ТОЛЬКО сообщения оператора (role="operator"). Если сообщение оператора корректно — не добавляй аннотацию к нему."""


# Все допустимые ключи критериев
_VALID_KEYS = {
    "dialogue_structure", "request_clarification", "response_quality",
    "objection_handling", "communication_quality", "program_usage", "critical_errors",
}

# Алиасы на случай если LLM отклонится от формата
_KEY_ALIASES: dict[str, str] = {
    # dialogue_structure
    "dialogue_structure": "dialogue_structure",
    "структура диалога": "dialogue_structure",
    "соблюдение структуры диалога": "dialogue_structure",
    "structure": "dialogue_structure",
    # request_clarification
    "request_clarification": "request_clarification",
    "прояснение запроса": "request_clarification",
    "clarification": "request_clarification",
    # response_quality
    "response_quality": "response_quality",
    "качество ответа": "response_quality",
    "предоставление ответа": "response_quality",
    "ответ": "response_quality",
    "response": "response_quality",
    # objection_handling
    "objection_handling": "objection_handling",
    "работа с возражениями": "objection_handling",
    "возражения": "objection_handling",
    "objection": "objection_handling",
    # communication_quality
    "communication_quality": "communication_quality",
    "грамотность": "communication_quality",
    "вежливость": "communication_quality",
    "грамотность и вежливость": "communication_quality",
    "communication": "communication_quality",
    # program_usage
    "program_usage": "program_usage",
    "работа с программами": "program_usage",
    "программы": "program_usage",
    "programs": "program_usage",
    # critical_errors
    "critical_errors": "critical_errors",
    "критические ошибки": "critical_errors",
    "крит ошибки": "critical_errors",
    "critical": "critical_errors",
    # Обратная совместимость со старыми ключами
    "tone": "communication_quality",
    "procedures": "dialogue_structure",
    "accuracy": "response_quality",
    "format_compliance": "dialogue_structure",
}


async def classify_dialogue(text: str) -> str:
    """Определяет тему диалога через GPT-4o-mini."""
    try:
        result = await oai.chat(
            messages=[
                {"role": "system", "content": CLASSIFICATION_PROMPT},
                {"role": "user", "content": text[:3000]},
            ],
            model=settings.openai_mini_model,
            max_tokens=15,
        )
        topic = result.strip().lower().split()[0]
        valid = {"deposit", "withdrawal", "account", "bonus", "betting", "routing", "general"}
        return topic if topic in valid else "general"
    except Exception:
        return "general"


async def analyze_dialogue(dialogue: ParsedDialogue, input_type: str) -> CheckResultResponse:
    """Основной анализ диалога через GPT-4o."""

    # Классификация
    dialogue_type = await classify_dialogue(dialogue.raw_text)

    # Подбор регламентов
    regulations = kb.get_relevant(dialogue_type)
    regulations_text = kb.format_regulations_for_prompt(regulations)
    regulation_titles = kb.get_regulation_titles(regulations)

    # Системный промпт
    system_prompt = ANALYSIS_SYSTEM_TEMPLATE.format(regulations_text=regulations_text)

    # Диалог в JSON для LLM
    messages_json = json.dumps(
        [{"index": m.index, "role": m.role, "text": m.text} for m in dialogue.messages],
        ensure_ascii=False,
    )

    # Анализ
    raw = await oai.chat(
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Проанализируй диалог:\n{messages_json}"},
        ],
        model=settings.openai_model,
        max_tokens=4096,
        json_mode=True,
    )

    data = json.loads(raw)

    # Парсим аннотации
    annotations = [
        Annotation(
            message_index=a["message_index"],
            type=a.get("type", "warning"),
            comment=a.get("comment", ""),
            regulation=a.get("regulation", ""),
            criteria=a.get("criteria", []),
        )
        for a in data.get("annotations", [])
    ]

    # Парсим критерии — нормализуем ключи
    raw_criteria = data.get("criteria", {})
    criteria: dict[str, CriterionScore] = {}
    for raw_key, val in raw_criteria.items():
        norm = _KEY_ALIASES.get(raw_key.lower().strip(), raw_key.lower().strip())
        if norm in _VALID_KEYS:
            criteria[norm] = CriterionScore(
                score=float(val.get("score", 5)),
                details=val.get("details", ""),
            )
    # Заполняем пропущенные ключи заглушками
    for key in _VALID_KEYS:
        if key not in criteria:
            criteria[key] = CriterionScore(score=5.0, details="")

    overall = float(data.get("overall_score", sum(c.score for c in criteria.values()) / max(len(criteria), 1)))

    preview = dialogue.raw_text[:250].replace("\n", " ")

    return CheckResultResponse(
        id=str(uuid4()),
        created_at=datetime.utcnow(),
        input_type=input_type,
        dialogue_type=data.get("dialogue_type", dialogue_type),
        overall_score=round(overall, 1),
        dialogue_preview=preview,
        messages=dialogue.messages,
        annotations=annotations,
        criteria=criteria,
        summary=data.get("summary", ""),
        recommendations=data.get("recommendations", []),
        regulations_used=regulation_titles,
    )
