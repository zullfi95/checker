"""Извлечение изображений из PDF-файлов через PyMuPDF."""
import io
from pathlib import Path
import fitz  # PyMuPDF
from PIL import Image


def pdf_to_images(pdf_path: Path) -> list[bytes]:
    """Возвращает список JPEG-байтов для каждой страницы PDF."""
    doc = fitz.open(str(pdf_path))
    result = []
    for page_num in range(len(doc)):
        page = doc[page_num]
        # Рендерим страницу в изображение с разрешением 150 DPI
        mat = fitz.Matrix(150 / 72, 150 / 72)
        pix = page.get_pixmap(matrix=mat)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=85)
        result.append(buf.getvalue())
    doc.close()
    return result
