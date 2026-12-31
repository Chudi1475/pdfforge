"""Sanitize must also empty JavaScript chained inline through /Next."""
import re

import fitz
import pytest

from app import pdf_engine as eng

SCRIPT = "app.alert\\('chained'\\)"


def _scripts_left(path):
    """Every JavaScript body still in the file, read from the raw objects."""
    with fitz.open(path) as doc:
        raw = "".join(doc.xref_object(x, compressed=True)
                      for x in range(1, doc.xref_length()))
    return re.findall(r"/JS\s*\(([^)]+)", raw)


@pytest.mark.parametrize("nxt", [
    # single inline action
    f"<< /S /JavaScript /JS ({SCRIPT}) >>",
    # array of inline actions
    f"[ << /S /URI /URI (https://example.com) >> << /S /JavaScript /JS ({SCRIPT}) >> ]",
    # deeper chain: Next of a Next
    f"<< /S /URI /URI (https://example.com) /Next << /S /JavaScript /JS ({SCRIPT}) >> >>",
])
@pytest.mark.parametrize("where", ["OpenAction", "link", "page AA"])
def test_sanitize_empties_chained_javascript(tmp_path, nxt, where):
    src, out = str(tmp_path / "in.pdf"), str(tmp_path / "out.pdf")
    doc = fitz.open()
    page = doc.new_page()
    action = f"<< /S /URI /URI (https://example.com) /Next {nxt} >>"
    if where == "OpenAction":
        doc.xref_set_key(doc.pdf_catalog(), "OpenAction", action)
    elif where == "link":
        page.insert_link({"kind": fitz.LINK_URI, "from": fitz.Rect(72, 100, 150, 120),
                          "uri": "http://x"})
        doc.xref_set_key(page.annot_xrefs()[0][0], "A", action)
    else:
        doc.xref_set_key(page.xref, "AA", f"<< /O {action} >>")
    doc.save(src)
    doc.close()
    assert _scripts_left(src), "fixture must contain the script"

    d = eng.PdfDocument(src)
    d.sanitize()
    d.save_copy(out)
    d.close()

    assert _scripts_left(out) == []


def test_chained_array_keeps_other_actions_and_handles_tricky_strings(tmp_path):
    src, out = str(tmp_path / "in.pdf"), str(tmp_path / "out.pdf")
    doc = fitz.open()
    doc.new_page()
    tricky = "x = '\\)>> [ <<'; app.alert\\(x\\)"
    doc.xref_set_key(doc.pdf_catalog(), "OpenAction",
                     "<< /S /URI /URI (https://a.example) /Next [ "
                     "<< /S /URI /URI (https://b.example\\)>>) >> "
                     f"<< /S /JavaScript /JS ({tricky}) >> "
                     "<< /S /URI /URI (https://c.example) >> ] >>")
    doc.save(src)
    doc.close()

    d = eng.PdfDocument(src)
    d.sanitize()
    d.save_copy(out)
    d.close()

    assert _scripts_left(out) == []
    with fitz.open(out) as doc:
        raw = "".join(doc.xref_object(x, compressed=True)
                      for x in range(1, doc.xref_length()))
    for uri in ("https://a.example", "https://b.example\\)>>", "https://c.example"):
        assert uri in raw
