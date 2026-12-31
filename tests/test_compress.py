import io

import fitz
from PIL import Image

from app import pdf_engine as eng


def _gradient(w=400, h=300):
    im = Image.new("RGB", (w, h))
    im.putdata([(x % 256, y % 256, 128) for y in range(h) for x in range(w)])
    return im


def _pdf_with_image(path, im, pages=1):
    buf = io.BytesIO()
    im.save(buf, "PNG")
    doc = fitz.open()
    for _ in range(pages):
        page = doc.new_page()
        page.insert_image(fitz.Rect(50, 50, 450, 350), stream=buf.getvalue())
    doc.save(path)
    doc.close()


def _first_image(path):
    with fitz.open(path) as doc:
        xref = doc[0].get_images()[0][0]
        pix = fitz.Pixmap(doc, xref)
        return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def test_compress_keeps_image_pixels(tmp_path):
    src, out = str(tmp_path / "in.pdf"), str(tmp_path / "out.pdf")
    orig = _gradient()
    _pdf_with_image(src, orig)

    eng.compress_pdf(src, out, image_quality=75, max_image_dim=1500)

    after = _first_image(out)
    assert after.size == orig.size
    for xy in [(10, 10), (100, 100), (250, 200), (399, 299)]:
        a, b = orig.getpixel(xy), after.getpixel(xy)
        assert all(abs(c1 - c2) <= 12 for c1, c2 in zip(a, b)), (xy, a, b)


def test_compress_downscales_large_image(tmp_path):
    src, out = str(tmp_path / "in.pdf"), str(tmp_path / "out.pdf")
    _pdf_with_image(src, _gradient(800, 600))

    eng.compress_pdf(src, out, image_quality=60, max_image_dim=400)

    after = _first_image(out)
    assert after.size == (400, 300)
    # still the gradient, not a blank image
    assert after.getpixel((0, 0)) != after.getpixel((399, 299))


def test_compress_shared_image_on_many_pages(tmp_path):
    src, out = str(tmp_path / "in.pdf"), str(tmp_path / "out.pdf")
    orig = _gradient()
    _pdf_with_image(src, orig, pages=3)

    eng.compress_pdf(src, out)

    with fitz.open(out) as doc:
        assert doc.page_count == 3
        for page in doc:
            xref = page.get_images()[0][0]
            pix = fitz.Pixmap(doc, xref)
            im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            a, b = orig.getpixel((100, 100)), im.getpixel((100, 100))
            assert all(abs(c1 - c2) <= 12 for c1, c2 in zip(a, b))
