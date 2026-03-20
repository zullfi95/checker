import re
import csv
import json
import io
from typing import Optional
import pandas as pd
from app.schemas import ParsedMessage, ParsedDialogue


# Паттерны для определения роли по типичным форматам экспорта чатов
_OPERATOR_PATTERNS = re.compile(
    r"^(оператор|operator|agent|агент|support|саппорт|поддержка|сотрудник)\s*[:\-]?\s*",
    re.IGNORECASE | re.UNICODE,
)
_CLIENT_PATTERNS = re.compile(
    r"^(клиент|client|user|пользователь|посетитель|гость|visitor)\s*[:\-]?\s*",
    re.IGNORECASE | re.UNICODE,
)

# Формат JivoChat / LiveChat: "Иван Иванов (оператор): текст"
_ROLE_TAG_RE = re.compile(
    r"^(.+?)\s*\((оператор|operator|agent|агент|клиент|client|user)\)\s*[:\-]\s*",
    re.IGNORECASE,
)

# Формат с временем: "14:32 Оператор: текст" или "[14:32] Клиент: текст"
_TIME_PREFIX_RE = re.compile(
    r"^\[?(\d{1,2}:\d{2}(?::\d{2})?)\]?\s*",
)


def _detect_role(line: str) -> tuple[str, str, Optional[str]]:
    """Возвращает (role, cleaned_text, timestamp)."""
    timestamp = None
    # Вырезаем временную метку
    m = _TIME_PREFIX_RE.match(line)
    if m:
        timestamp = m.group(1)
        line = line[m.end():]

    # "(оператор)" или "(client)"
    m = _ROLE_TAG_RE.match(line)
    if m:
        tag = m.group(2).lower()
        role = "operator" if tag in ("оператор", "operator", "agent", "агент") else "client"
        return role, line[m.end():].strip(), timestamp

    # "Оператор:" / "Клиент:"
    if _OPERATOR_PATTERNS.match(line):
        text = _OPERATOR_PATTERNS.sub("", line).strip()
        return "operator", text, timestamp
    if _CLIENT_PATTERNS.match(line):
        text = _CLIENT_PATTERNS.sub("", line).strip()
        return "client", text, timestamp

    return "unknown", line.strip(), timestamp


def parse_text(raw: str) -> ParsedDialogue:
    """Парсит сырой текст в список сообщений."""
    lines = [l.strip() for l in raw.splitlines() if l.strip()]
    messages: list[ParsedMessage] = []
    pending_role = "unknown"
    pending_text: list[str] = []
    pending_ts: Optional[str] = None

    def flush():
        nonlocal pending_text, pending_role, pending_ts
        if pending_text:
            messages.append(ParsedMessage(
                index=len(messages),
                role=pending_role,
                text=" ".join(pending_text),
                timestamp=pending_ts,
            ))
            pending_text = []
            pending_role = "unknown"
            pending_ts = None

    for line in lines:
        role, text, ts = _detect_role(line)
        if role != "unknown":
            flush()
            pending_role = role
            pending_ts = ts
            if text:
                pending_text.append(text)
        else:
            pending_text.append(line)

    flush()

    # Если роли не определились вообще — пробуем формат "Имя на отдельной строке"
    all_unknown = all(m.role == "unknown" for m in messages)
    if all_unknown and messages:
        # Переразбиваем: каждая строка — отдельное сообщение
        line_messages = [
            ParsedMessage(index=i, role="unknown", text=l)
            for i, l in enumerate(lines)
        ]

        # Ищем короткие строки без двоеточия, которые повторяются ≥2 раза (имена-метки)
        from collections import Counter
        candidate_names = [
            m.text for m in line_messages
            if len(m.text) < 60 and ":" not in m.text and len(m.text.split()) <= 4
        ]
        name_counts = Counter(candidate_names)
        raw_candidates = {n for n, c in name_counts.items() if c >= 2}

        # Фильтруем: настоящее имя-метка никогда не идёт дважды подряд без сообщений между ними
        def is_valid_speaker(name: str) -> bool:
            occ = [i for i, m in enumerate(line_messages) if m.text == name]
            for a, b in zip(occ, occ[1:]):
                # Между двумя вхождениями имени должна быть хотя бы одна строка-НЕ-имя
                between = [line_messages[k].text for k in range(a + 1, b)]
                if not any(t not in raw_candidates for t in between):
                    return False
            return True

        speaker_names = {n for n in raw_candidates if is_valid_speaker(n)}

        if len(speaker_names) >= 2:
            # Определяем порядок появления
            first_speakers: list[str] = []
            for m in line_messages:
                if m.text in speaker_names and m.text not in first_speakers:
                    first_speakers.append(m.text)
                    if len(first_speakers) == 2:
                        break
            # Первый говорящий → клиент, второй → оператор
            role_map = {first_speakers[0]: "client", first_speakers[1]: "operator"}

            # Переназначаем роли, склеиваем сообщения одного спикера подряд
            filtered: list[ParsedMessage] = []
            current_role = "unknown"
            current_parts: list[str] = []

            def flush_speaker():
                if current_parts and current_role != "unknown":
                    filtered.append(ParsedMessage(
                        index=len(filtered),
                        role=current_role,
                        text=" ".join(current_parts),
                    ))

            for m in line_messages:
                if m.text in role_map:
                    flush_speaker()
                    current_role = role_map[m.text]
                    current_parts = []
                else:
                    current_parts.append(m.text)

            flush_speaker()
            messages = filtered

        else:
            # Последний фолбэк — чередование по строкам
            messages = line_messages
            for i, msg in enumerate(messages):
                msg.role = "client" if i % 2 == 0 else "operator"

    return ParsedDialogue(messages=messages, raw_text=raw)


def parse_file(content: bytes, filename: str) -> ParsedDialogue:
    """Парсит файл в диалог. Поддерживает TXT, CSV, JSON, XLSX."""
    ext = filename.rsplit(".", 1)[-1].lower()

    if ext == "txt":
        return parse_text(content.decode("utf-8", errors="replace"))

    if ext == "json":
        data = json.loads(content.decode("utf-8", errors="replace"))
        # Поддержка форматов: список строк, список {role, text}, одна строка
        if isinstance(data, str):
            return parse_text(data)
        if isinstance(data, list):
            if data and isinstance(data[0], str):
                return parse_text("\n".join(data))
            if data and isinstance(data[0], dict):
                messages = []
                for i, item in enumerate(data):
                    role = str(item.get("role", item.get("sender", "unknown"))).lower()
                    if role in ("operator", "agent", "оператор", "агент", "support"):
                        role = "operator"
                    elif role in ("client", "user", "клиент", "пользователь"):
                        role = "client"
                    else:
                        role = "unknown"
                    text = str(item.get("text", item.get("message", item.get("content", ""))))
                    messages.append(ParsedMessage(index=i, role=role, text=text))
                raw = "\n".join(f"{'Оператор' if m.role == 'operator' else 'Клиент'}: {m.text}" for m in messages)
                return ParsedDialogue(messages=messages, raw_text=raw)
        return parse_text(str(data))

    if ext in ("csv", "xlsx"):
        if ext == "csv":
            df = pd.read_csv(io.BytesIO(content))
        else:
            df = pd.read_excel(io.BytesIO(content))

        df.columns = [c.lower().strip() for c in df.columns]
        # Ищем колонки role/sender и text/message
        role_col = next((c for c in df.columns if c in ("role", "sender", "роль", "отправитель")), None)
        text_col = next((c for c in df.columns if c in ("text", "message", "content", "текст", "сообщение")), None)

        if role_col and text_col:
            messages = []
            for i, row in df.iterrows():
                role_raw = str(row[role_col]).lower()
                if any(x in role_raw for x in ("operator", "agent", "оператор", "агент")):
                    role = "operator"
                elif any(x in role_raw for x in ("client", "user", "клиент")):
                    role = "client"
                else:
                    role = "unknown"
                messages.append(ParsedMessage(index=len(messages), role=role, text=str(row[text_col])))
            raw = "\n".join(f"{'Оператор' if m.role == 'operator' else 'Клиент'}: {m.text}" for m in messages)
            return ParsedDialogue(messages=messages, raw_text=raw)

        # Нет явных колонок — конкатенируем всё в текст
        text = df.to_string(index=False)
        return parse_text(text)

    # Fallback
    return parse_text(content.decode("utf-8", errors="replace"))
