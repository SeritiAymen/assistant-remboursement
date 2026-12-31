from pathlib import Path

from pypdf import PdfReader


class EmptyDocumentError(Exception):
    pass


def read_text(path: Path) -> str:
    reader = PdfReader(path)
    pages = [page.extract_text() or "" for page in reader.pages]
    text = "\n".join(pages)
    if not text.strip():
        raise EmptyDocumentError(f"Le document {path} ne contient pas de texte.")
    return text
