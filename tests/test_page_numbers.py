import fitz
import pytest

from app import pdf_engine as eng


def _make_pdf(path, rotations):
    doc = fitz.open()
    for rot in rotations:
        page = doc.new_page()  # A4 portrait 595 x 842
        page.set_rotation(rot)
    doc.save(path)
    doc.close()


def _displayed_lines(page):
    """Text lines as the reader sees them: (text, bbox, direction) in the
    rotated (displayed) page coordinates."""
    m = page.rotation_matrix
    lin = fitz.Matrix(m.a, m.b, m.c, m.d, 0, 0)
    out = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            text = "".join(s["text"] for s in line["spans"])
            bbox = fitz.Rect(line["bbox"]) * m
            d = fitz.Point(line["dir"]) * lin
            out.append((text, bbox, (round(d.x, 3), round(d.y, 3))))
    return out


def test_bottom_right_long_label_stays_on_page(tmp_path):
    path = str(tmp_path / "p.pdf")
    _make_pdf(path, [0, 0])
    d = eng.PdfDocument(path)
    d.add_page_numbers(position="bottom-right", pattern="Page {n} of {N}")
    page = d.doc[0]
    assert "Page 1 of 2" in page.get_text()
    (text, bbox, _), = _displayed_lines(page)
    assert bbox.x1 <= page.rect.width - 20
    d.close()


@pytest.mark.parametrize("rot", [90, 180, 270])
@pytest.mark.parametrize("position", ["bottom-center", "bottom-right", "top-left"])
def test_page_numbers_on_rotated_page(tmp_path, rot, position):
    path = str(tmp_path / "p.pdf")
    _make_pdf(path, [rot])
    d = eng.PdfDocument(path)
    d.add_page_numbers(position=position, pattern="Page {n} of {N}")
    page = d.doc[0]
    lines = _displayed_lines(page)
    assert [t for t, _, _ in lines] == ["Page 1 of 1"]
    _, bbox, direction = lines[0]
    assert direction == (1.0, 0.0)  # reads left to right, not sideways
    assert page.rect.contains(bbox)
    if position.startswith("bottom"):
        assert bbox.y0 > page.rect.height - 60
    else:
        assert bbox.y1 < 60
    d.close()


@pytest.mark.parametrize("rot", [0, 90, 270])
def test_header_footer_on_rotated_page(tmp_path, rot):
    path = str(tmp_path / "p.pdf")
    _make_pdf(path, [rot])
    d = eng.PdfDocument(path)
    d.add_header_footer(header_left="LEFT", footer_right="{n}/{N}")
    page = d.doc[0]
    lines = {t: (b, dr) for t, b, dr in _displayed_lines(page)}
    assert set(lines) == {"LEFT", "1/1"}
    for bbox, direction in lines.values():
        assert direction == (1.0, 0.0)
        assert page.rect.contains(bbox)
    assert lines["LEFT"][0].x0 < 60 and lines["LEFT"][0].y1 < 60
    assert lines["1/1"][0].x1 > page.rect.width - 60
    assert lines["1/1"][0].y0 > page.rect.height - 60
    d.close()
