import fitz
import pytest
from PIL import Image, ImageOps, ImageStat

from app import pdf_engine as eng


@pytest.fixture
def mark(tmp_path):
    """400x100 image: left half black, right half mid gray."""
    im = Image.new("RGB", (400, 100), (128, 128, 128))
    im.paste((0, 0, 0), (0, 0, 200, 100))
    path = str(tmp_path / "mark.png")
    im.save(path)
    return path


def _placement(tmp_path, mark, page_rot, angle):
    """Rendered (as displayed) placement of the watermark: center offset
    from the page center, shape, and on which side its black half is."""
    path = str(tmp_path / f"p{page_rot}_{angle}.pdf")
    doc = fitz.open()
    doc.new_page().set_rotation(page_rot)
    doc.save(path)
    doc.close()
    d = eng.PdfDocument(path)
    d.add_image_watermark(mark, opacity=1, scale=0.5, rotation=angle)
    pix = d.doc[0].get_pixmap()
    d.close()
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples).convert("L")
    x0, y0, x1, y1 = ImageOps.invert(img).getbbox()
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    halves = {"left": (x0, y0, int(cx), y1), "right": (int(cx), y0, x1, y1),
              "top": (x0, y0, x1, int(cy)), "bottom": (x0, int(cy), x1, y1)}
    dark = {k: ImageStat.Stat(img.crop(b)).mean[0]
            for k, b in halves.items()}
    side = min(dark, key=dark.get)
    shape = "wide" if x1 - x0 > y1 - y0 else "tall"
    return (cx - pix.width / 2, cy - pix.height / 2), shape, side


@pytest.mark.parametrize("page_rot", [90, 180, 270])
@pytest.mark.parametrize("angle", [0, 90])
def test_image_watermark_matches_unrotated_page(tmp_path, mark, page_rot, angle):
    _, want_shape, want_side = _placement(tmp_path, mark, 0, angle)
    (dx, dy), shape, side = _placement(tmp_path, mark, page_rot, angle)
    assert abs(dx) <= 1.5 and abs(dy) <= 1.5, (dx, dy)
    assert (shape, side) == (want_shape, want_side)
