import re
import fitz
import pytesseract
from pdf2image import convert_from_bytes
from typing import Any


def clean_text(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pdf(data: bytes, filename: str, ocr_fallback: bool = True) -> tuple[list[dict[str, Any]], int]:
    try:
        pdf = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise ValueError("The uploaded file is not a valid readable PDF.") from exc

    if pdf.page_count == 0:
        pdf.close()
        raise ValueError("The PDF contains no pages.")

    page_count = pdf.page_count
    pages = []
    for index in range(page_count):
        page = pdf[index]
        text = clean_text(page.get_text("text"))
        if not text and ocr_fallback:
            try:
                images = convert_from_bytes(data, first_page=index + 1, last_page=index + 1)
                if images:
                    text = clean_text(pytesseract.image_to_string(images[0]))
            except Exception:
                text = ""
        if text:
            pages.append({"page_number": index + 1, "text": text})
    pdf.close()
    return pages, page_count


def chunk_text(text: str, chunk_size: int = 700, overlap: int = 100) -> list[str]:
    text = clean_text(text)
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end == len(text):
            break
        start = end - overlap
        if start < 0:
            start = 0
    return chunks
