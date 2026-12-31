import fitz
import pytest

from app import pdf_engine as eng


def _js_bodies(doc):
    """All non-empty JavaScript bodies left anywhere in the file."""
    found = []
    for xref in range(1, doc.xref_length()):
        # action object, action inline in an annot, inline page open action
        for key in ("JS", "A/JS", "AA/O/JS"):
            t, val = doc.xref_get_key(xref, key)
            if t == "string" and val:
                found.append(val)
            elif t == "xref":
                stream = doc.xref_stream(int(val.split()[0]))
                if stream:
                    found.append(stream)
    return found


@pytest.fixture
def js_pdf(tmp_path):
    path = str(tmp_path / "js.pdf")
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "hello")
    cat = doc.pdf_catalog()
    # document open action
    js1 = doc.get_new_xref()
    doc.update_object(js1, "<< /S /JavaScript /JS (app.alert\\('open'\\)) >>")
    doc.xref_set_key(cat, "OpenAction", f"{js1} 0 R")
    # document-level named script
    js2 = doc.get_new_xref()
    doc.update_object(js2, "<< /S /JavaScript /JS (app.alert\\('names'\\)) >>")
    doc.xref_set_key(cat, "Names", f"<< /JavaScript << /Names [(x) {js2} 0 R] >> >>")
    # link annotation that runs a script
    page.insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(72, 100, 150, 120), "uri": "http://x"})
    link_xref = page.annot_xrefs()[0][0]
    doc.xref_set_key(link_xref, "A", "<< /S /JavaScript /JS (app.alert\\('link'\\)) >>")
    # page open action (additional-actions dictionary, inline)
    doc.xref_set_key(page.xref, "AA", "<< /O << /S /JavaScript /JS (app.alert\\('page'\\)) >> >>")
    # a normal link that must survive
    page.insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(72, 140, 150, 160), "uri": "https://example.com"})
    doc.set_metadata({"author": "Alice", "title": "Secret plan"})
    doc.set_xml_metadata("<x:xmpmeta xmlns:x='adobe:ns:meta/'><rdf>Alice</rdf></x:xmpmeta>")
    doc.save(path)
    doc.close()
    assert len(_js_bodies(fitz.open(path))) == 4
    return path


def test_sanitize_removes_all_javascript(js_pdf, tmp_path):
    out = str(tmp_path / "clean.pdf")
    d = eng.PdfDocument(js_pdf)
    d.sanitize()
    d.save_copy(out)
    d.close()

    with fitz.open(out) as doc:
        assert _js_bodies(doc) == []


def test_sanitize_clears_metadata_keeps_content(js_pdf, tmp_path):
    out = str(tmp_path / "clean.pdf")
    d = eng.PdfDocument(js_pdf)
    d.sanitize()
    d.save_copy(out)
    d.close()

    with fitz.open(out) as doc:
        assert doc.metadata["author"] == ""
        assert doc.metadata["title"] == ""
        assert "Alice" not in (doc.get_xml_metadata() or "")
        assert "hello" in doc[0].get_text()
        uris = [l.get("uri") for l in doc[0].get_links()]
        assert "https://example.com" in uris


def test_sanitize_is_undoable(js_pdf):
    d = eng.PdfDocument(js_pdf)
    d.sanitize()
    assert d.can_undo()
    d.undo()
    assert d.metadata()["author"] == "Alice"
    d.close()
