import fitz
from app.document_processing import clean_text, chunk_text, extract_pdf


def test_clean_text():
    assert clean_text("  hello   \n\n\n world ") == "hello\n\nworld"


def test_chunk_overlap():
    text = "a" * 800
    chunks = chunk_text(text, chunk_size=700, overlap=100)
    assert len(chunks) == 2
    assert len(chunks[0]) == 700
    assert len(chunks[1]) == 200


def test_extract_text_pdf():
    pdf = fitz.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "Hemoglobin: 13.5 g/dL")
    data = pdf.tobytes()
    pdf.close()
    pages, count = extract_pdf(data, "sample.pdf", ocr_fallback=False)
    assert count == 1
    assert "13.5 g/dL" in pages[0]["text"]
