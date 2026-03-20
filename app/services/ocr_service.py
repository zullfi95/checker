"""OCR изображений через GPT-4o Vision."""
from app.services import openai_client


OCR_PROMPT = (
    "Извлеки весь текст с этого изображения. "
    "Сохрани структуру: заголовки, нумерованные списки, таблицы. "
    "Пиши только извлечённый текст, без комментариев и пояснений."
)


async def ocr_image(image_bytes: bytes) -> str:
    """Распознаёт текст на изображении через GPT-4o Vision."""
    return await openai_client.vision(image_bytes, OCR_PROMPT, max_tokens=4096)


async def ocr_screenshot(image_bytes: bytes) -> str:
    """Извлекает текст диалога со скриншота переписки."""
    prompt = (
        "На скриншоте показана переписка оператора с клиентом. "
        "Извлеки весь текст диалога. "
        "Формат: каждое сообщение на отдельной строке с указанием автора, "
        "например: 'Оператор: текст сообщения' или 'Клиент: текст сообщения'. "
        "Только текст переписки, ничего лишнего."
    )
    return await openai_client.vision(image_bytes, prompt, max_tokens=4096)
