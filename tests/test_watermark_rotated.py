import fitz
import pytest

from app import pdf_engine as eng


def _make_pdf(path, rotation):
    doc = fitz.open()
    page = doc.new_page()  # A4 portrait 595 x 842
    page.set_rotation(rotation)
    doc.save(path)
    doc.close()


def _displayed_line(page):
    """The single text line as the reader sees it: (bbox center, direction)
    in rotated (displayed) page coordinates."""
    m = page.rotation_matrix
    lin = fitz.Matrix(m.a, m.b, m.c, m.d, 0, 0)
    (line,) = [l for b in page.get_text("dict")["blocks"] for l in b.get("lines", [])]
    quad = fitz.Rect(line["bbox"]).quad * m
    d = fitz.Point(line["dir"]) * lin
    r = quad.rect
    return fitz.Point((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2), (round(d.x, 3), round(d.y, 3))


@pytest.mark.parametrize("page_rot", [0, 90, 180, 270])
@pytest.mark.parametrize("angle", [0, 45])
def test_watermark_centered_and_angled_as_displayed(tmp_path, page_rot, angle):
    path = str(tmp_path / "p.pdf")
    _make_pdf(path, page_rot)
    d = eng.PdfDocument(path)
    d.add_watermark("CONFIDENTIAL", fontsize=40, rotation=angle)
    page = d.doc[0]
    center, direction = _displayed_line(page)
    r = page.rect
    assert abs(center.x - r.width / 2) < 3, (center, r)
    assert abs(center.y - r.height / 2) < 3, (center, r)
    # same reading direction the reader gets on an unrotated page
    want = fitz.Point(1, 0) * fitz.Matrix(-angle)
    assert direction == pytest.approx((want.x, want.y), abs=0.01)
    d.close()
