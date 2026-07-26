import pymupdf


def extract_pdf_text_from_bytes(data: bytes) -> str:
    text_parts: list[str] = []
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for page in doc:
            text_parts.append(page.get_text())
    return "\n".join(text_parts).strip()
