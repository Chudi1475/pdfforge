"""Tools that reopen the file from disk (split, compress, export, OCR) must
work on a password-protected PDF the user already unlocked."""
import sys
import types

import fitz
import pytest

from app import converters
from app import pdf_engine as eng

PW = "secret"


@pytest.fixture
def locked(tmp_path):
    p = str(tmp_path / "locked.pdf")
    doc = fitz.open()
    for i in range(2):
        doc.new_page().insert_text((72, 72), f"hello page {i + 1}")
    doc.save(p, encryption=fitz.PDF_ENCRYPT_AES_256, user_pw=PW, owner_pw=PW)
    doc.close()
    return p


def test_document_remembers_password(locked):
    t = eng.PdfDocument(locked, password=PW)
    assert t.password == PW
    t.close()


def test_split(locked, tmp_path):
    files = eng.split_pdf(locked, str(tmp_path), mode="single", password=PW)
    assert len(files) == 2


def test_compress(locked, tmp_path):
    out = str(tmp_path / "c.pdf")
    eng.compress_pdf(locked, out, password=PW)
    with fitz.open(out) as d:
        assert d.page_count == 2


def test_text_and_images(locked, tmp_path):
    out = str(tmp_path / "t.txt")
    eng.extract_text(locked, out, password=PW)
    assert "hello page 2" in open(out, encoding="utf-8").read()
    assert len(eng.pdf_to_images(locked, str(tmp_path), dpi=50, password=PW)) == 2
    assert eng.extract_images(locked, str(tmp_path), password=PW) == []


@pytest.mark.parametrize("fn,ext", [(converters.pdf_to_docx, "docx"),
                                    (converters.pdf_to_xlsx, "xlsx"),
                                    (converters.pdf_to_html, "html"),
                                    (converters.pdf_to_rtf, "rtf")])
def test_converters(locked, tmp_path, fn, ext):
    out = tmp_path / f"x.{ext}"
    fn(locked, str(out), password=PW)
    assert out.stat().st_size > 0


def test_ocr(locked, tmp_path, monkeypatch):
    def fake_ocr(img, lang, extension):
        d = fitz.open(); d.new_page()
        return d.tobytes()
    monkeypatch.setitem(sys.modules, "pytesseract",
                        types.SimpleNamespace(image_to_pdf_or_hocr=fake_ocr,
                                              pytesseract=types.SimpleNamespace()))
    out = str(tmp_path / "o.pdf")
    assert eng.ocr_pdf(locked, out, password=PW) is True
    with fitz.open(out) as d:
        assert d.page_count == 2


def test_wrong_password_raises(locked, tmp_path):
    with pytest.raises(PermissionError):
        eng.split_pdf(locked, str(tmp_path), password="nope")


def test_revert_keeps_document_unlocked(locked):
    t = eng.PdfDocument(locked, password=PW)
    t.revert()
    assert not t.doc.is_encrypted
    assert t.render(0)
    t.close()
