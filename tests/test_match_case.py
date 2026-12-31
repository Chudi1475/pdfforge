import fitz
import pytest

from app import pdf_engine as eng


@pytest.fixture
def case_pdf(tmp_path):
    path = str(tmp_path / "case.pdf")
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Apple apple APPLE", fontsize=12)
    page.insert_text((72, 120), "Pineapple pie", fontsize=12)
    doc.new_page().insert_text((72, 72), "apple on page two", fontsize=12)
    doc.save(path)
    doc.close()
    d = eng.PdfDocument(path)
    yield d
    d.close()


def test_search_case_insensitive_default(case_pdf):
    hits = case_pdf.search("apple")
    assert len(hits) == 5  # Apple, apple, APPLE, Pine-apple, page-two apple


def test_search_case_sensitive(case_pdf):
    hits = case_pdf.search("apple", case_sensitive=True)
    assert [p for p, _ in hits] == [0, 0, 1]  # "apple", "Pine-apple", page two
    hits = case_pdf.search("APPLE", case_sensitive=True)
    assert [p for p, _ in hits] == [0]


def test_search_case_sensitive_whole_words(case_pdf):
    hits = case_pdf.search("apple", case_sensitive=True, whole_words=True)
    assert [p for p, _ in hits] == [0, 1]


def test_find_and_replace_case_sensitive(case_pdf):
    n = case_pdf.find_and_replace("apple", "pear", case_sensitive=True)
    assert n == 3
    text = case_pdf.get_text(0)
    assert "Apple" in text and "APPLE" in text


def test_redact_text_case_sensitive(case_pdf):
    n = case_pdf.redact_text("APPLE", case_sensitive=True)
    assert n == 1
    text = case_pdf.get_text(0)
    assert "Apple" in text and "apple" in text and "APPLE" not in text


def test_redact_text_case_insensitive_default(case_pdf):
    assert case_pdf.redact_text("apple") == 5
