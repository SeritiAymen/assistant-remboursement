from pathlib import Path

import pytest
from pypdf import PdfWriter

from remboursement.extraction.reader import EmptyDocumentError, read_text


def test_read_text():
    assert "A074" in read_text(Path("data/justificatifs/dev/D01.pdf"))


def test_empty_file(tmp_path: Path):
    pdf_path = tmp_path / "vide.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.write(pdf_path)

    with pytest.raises(EmptyDocumentError):
        read_text(pdf_path)
