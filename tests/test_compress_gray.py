import io

import fitz
from PIL import Image

from app import pdf_engine as eng


def _gray_pdf(path, w=2400, h=1800):
    im = Image.new("L", (w, h))
    im.putdata([(x * 7 + y * 3) % 256 for y in range(h) for x in range(w)])
    buf = io.BytesIO()
    im.save(buf, "PNG")
    doc = fitz.open()
    doc.new_page().insert_image(fitz.Rect(50, 50, 450, 350), stream=buf.getvalue())
    doc.save(path)
    doc.close()


def _image_info(path):
    with fitz.open(path) as doc:
        xref = doc[0].get_images()[0][0]
        return doc.extract_image(xref), fitz.Pixmap(doc, xref)


def test_compress_recompresses_grayscale_images(tmp_path):
    src, out = str(tmp_path / "in.pdf"), str(tmp_path / "out.pdf")
    _gray_pdf(src)

    eng.compress_pdf(src, out, image_quality=60, max_image_dim=1200)

    info, pix = _image_info(out)
    assert info["ext"] == "jpeg"
    assert max(pix.width, pix.height) == 1200
    # stays grayscale: no need to triple the samples by going to RGB
    assert pix.n == 1


def test_compress_leaves_bilevel_images_alone(tmp_path):
    src, out = str(tmp_path / "in.pdf"), str(tmp_path / "out.pdf")
    im = Image.new("1", (800, 600))
    im.putdata([((x // 20 + y // 20) % 2) * 255 for y in range(600) for x in range(800)])
    buf = io.BytesIO()
    im.save(buf, "PNG")
    doc = fitz.open()
    doc.new_page().insert_image(fitz.Rect(50, 50, 450, 350), stream=buf.getvalue())
    doc.save(src)
    doc.close()
    with fitz.open(src) as d:
        assert d[0].get_images(full=True)[0][4] == 1

    eng.compress_pdf(src, out, image_quality=60, max_image_dim=400)

    with fitz.open(out) as d:
        img = d[0].get_images(full=True)[0]
        assert img[4] == 1 and img[2:4] == (800, 600)
