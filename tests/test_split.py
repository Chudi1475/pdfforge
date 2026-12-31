import io
import os

import fitz
from PIL import Image

from app import pdf_engine as eng


def _noisy_pdf(path, pages=4, side=300):
    """Pages with incompressible random images so each page has a known size."""
    doc = fitz.open()
    for _ in range(pages):
        page = doc.new_page()
        im = Image.frombytes("RGB", (side, side), os.urandom(side * side * 3))
        buf = io.BytesIO()
        im.save(buf, "PNG")
        page.insert_image(page.rect, stream=buf.getvalue())
    doc.save(path)
    doc.close()


def _one_page_size(path):
    with fitz.open(path) as src, fitz.open() as one:
        one.insert_pdf(src, from_page=0, to_page=0)
        return len(one.tobytes())


def test_split_by_size_respects_limit(tmp_path):
    src = str(tmp_path / "big.pdf")
    _noisy_pdf(src)
    one = _one_page_size(src)
    # room for one page but clearly not two
    limit_kb = one // 1024 + 20
    assert 2 * one > limit_kb * 1024

    files = eng.split_pdf(src, str(tmp_path), mode="by_size", by_size_kb=limit_kb)

    assert len(files) == 4
    for f in files:
        assert os.path.getsize(f) <= limit_kb * 1024, f
        with fitz.open(f) as d:
            assert d.page_count == 1


def test_split_by_size_groups_pages_that_fit(tmp_path):
    src = str(tmp_path / "big.pdf")
    _noisy_pdf(src)
    one = _one_page_size(src)
    # room for two pages but not three
    limit_kb = (2 * one) // 1024 + 40

    files = eng.split_pdf(src, str(tmp_path), mode="by_size", by_size_kb=limit_kb)

    counts = []
    for f in files:
        with fitz.open(f) as d:
            counts.append(d.page_count)
    assert counts == [2, 2]


def test_split_by_size_single_oversized_page_still_written(tmp_path):
    src = str(tmp_path / "big.pdf")
    _noisy_pdf(src, pages=2)

    files = eng.split_pdf(src, str(tmp_path), mode="by_size", by_size_kb=1)

    assert len(files) == 2
    for f in files:
        with fitz.open(f) as d:
            assert d.page_count == 1
