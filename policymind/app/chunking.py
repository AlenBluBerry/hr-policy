import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


@dataclass
class TextChunk:
    text: str
    page: Optional[int]
    section: Optional[str]
    chunk_index: int


def chunk_pages(
    pages: List[Dict], max_chars: int = 1800, overlap: int = 250
) -> List[TextChunk]:
    """Split extracted pages into overlapping chunks while retaining metadata."""
    if max_chars < 100:
        raise ValueError("max_chars must be at least 100.")
    if overlap < 0 or overlap >= max_chars:
        raise ValueError("overlap must be >= 0 and smaller than max_chars.")

    output = []
    chunk_index = 0

    for item in pages:
        page_no = item.get("page")
        page_text = item.get("text", "")
        if not page_text or not page_text.strip():
            continue

        sections = []  # type: List[Tuple[Optional[str], str]]
        heading = None
        buffer = []

        for line in page_text.splitlines():
            clean = line.strip()
            is_heading = bool(
                re.match(r"^(#{1,6}\s+|[A-Z][A-Z0-9 /&(),'-]{3,}$)", clean)
            )
            if is_heading:
                if buffer:
                    sections.append((heading, "\n".join(buffer).strip()))
                heading = clean.lstrip("#").strip()
                buffer = [clean]
            else:
                buffer.append(line)

        if buffer:
            sections.append((heading, "\n".join(buffer).strip()))

        for section, content in sections:
            content = re.sub(r"\n{3,}", "\n\n", content).strip()
            if len(content) < 25:
                continue

            start = 0
            while start < len(content):
                end = min(start + max_chars, len(content))
                piece = content[start:end].strip()
                if len(piece) >= 25:
                    output.append(
                        TextChunk(
                            text=piece,
                            page=page_no,
                            section=section,
                            chunk_index=chunk_index,
                        )
                    )
                    chunk_index += 1

                if end >= len(content):
                    break
                start = end - overlap

    return output
