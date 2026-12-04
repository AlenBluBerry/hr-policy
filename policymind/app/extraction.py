from pathlib import Path
import fitz

SUPPORTED = {".pdf", ".txt", ".md"}

def extract_document(path: Path) -> list[dict]:
    suffix = path.suffix.lower()
    pages: list[dict] = []
    if suffix == ".pdf":
        with fitz.open(path) as pdf:
            for number, page in enumerate(pdf, start=1):
                text = page.get_text("text").strip()
                if text:
                    pages.append({"page": number, "text": text})
    elif suffix in {".txt", ".md"}:
        text = path.read_text(encoding="utf-8", errors="replace")
        pages = [{"page": None, "text": text}]
    else:
        raise ValueError(f"Unsupported file type: {suffix}. Supported: PDF, TXT, MD.")
    if not pages:
        raise ValueError(
            "No extractable text was found. If this is a scanned PDF, run OCR before uploading; "
            "this build does not silently invent OCR text."
        )
    return pages
