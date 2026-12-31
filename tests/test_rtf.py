import re

import fitz

from app import converters


def _make_pdf(path, pages):
    doc = fitz.open()
    for text in pages:
        doc.new_page().insert_text((72, 72), text, fontsize=12)
    doc.save(path)
    doc.close()


def test_rtf_non_ascii_is_escaped(tmp_path):
    src, out = str(tmp_path / "u.pdf"), str(tmp_path / "u.rtf")
    _make_pdf(src, ["caf\u00e9 na\u00efve \u00fcber"])

    converters.pdf_to_rtf(src, out)

    raw = open(out, "rb").read()
    raw.decode("ascii")  # RTF must be 7-bit; raises if UTF-8 bytes leaked in
    rtf = raw.decode("ascii")
    assert r"caf\u233?" in rtf
    assert r"na\u239?ve" in rtf
    assert r"\u252?ber" in rtf


def test_rtf_escape_astral_and_ascii():
    assert converters._rtf_escape_unicode("abc{") == "abc{"
    # U+1F600 -> UTF-16 surrogate pair D83D DE00 as signed 16-bit ints
    assert converters._rtf_escape_unicode("\U0001F600") == r"\u-10179?\u-8704?"


def test_rtf_page_break_does_not_swallow_next_word(tmp_path):
    src, out = str(tmp_path / "p.pdf"), str(tmp_path / "p.rtf")
    _make_pdf(src, ["First page", "Second page"])

    converters.pdf_to_rtf(src, out)

    rtf = open(out, encoding="ascii").read()
    # "\pageSecond" would be read as one unknown control word, dropping
    # both the page break and the word "Second"
    assert not re.search(r"\\page[A-Za-z]", rtf)
    assert r"\page Second" in rtf
