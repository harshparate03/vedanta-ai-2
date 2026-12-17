"""Portable, shaped PDF text with searchable logical Unicode text."""
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph


@lru_cache(maxsize=1)
def script_fonts():
    root = Path(__file__).resolve().parent.parent / 'static' / 'fonts'
    fonts = {}
    for script, filename in [('latin', 'NotoSans-Regular.ttf'),
                             ('hi', 'NotoSansDevanagari-Regular.ttf'),
                             ('gu', 'NotoSansGujarati-Regular.ttf')]:
        name = 'VedantaNoto_' + script
        pdfmetrics.registerFont(TTFont(name, str(root / filename), shapable=script != 'latin'))
        pdfmetrics.registerFontFamily(name, normal=name, bold=name, italic=name, boldItalic=name)
        fonts[script] = name
    return fonts


def font_markup(text, primary):
    """Keep Indic syllables in contiguous shaping runs; escape all source text."""
    fonts = script_fonts()
    runs = []
    for char in text:
        code = ord(char)
        script = 'hi' if 0x0900 <= code <= 0x097f else 'gu' if 0x0a80 <= code <= 0x0aff else None
        font = fonts[script] if script else primary
        if char in '\u200c\u200d' and runs:
            font = runs[-1][0]
        if runs and runs[-1][0] == font:
            runs[-1][1] += char
        else:
            runs.append([font, char])
    return ''.join('<font name="' + font + '">' + escape(value).replace('\n', '<br/>') + '</font>'
                   for font, value in runs)


class UnicodeParagraph(Paragraph):
    """ActualText preserves source codepoints when shaping creates ligature glyphs.

    This is semantic PDF text, not a hidden duplicate text layer. Split flowables
    derive their text from their own fragments, avoiding repeated full paragraphs.
    """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # ReportLab mutates text fragments during HarfBuzz shaping.
        self._logical_text = self.getPlainText()

    def split(self, availWidth, availHeight):
        parts = super().split(availWidth, availHeight)
        if len(parts) == 2:
            import re
            # Paragraph splits use whitespace-delimited words. Preserve the
            # original Unicode for each part rather than shaped private glyphs.
            words = list(re.finditer(r'\S+\s*', self._logical_text))
            count = len(parts[0].getPlainText().split())
            boundary = words[min(count, len(words)) - 1].end() if words and count else 0
            parts[0]._logical_text = self._logical_text[:boundary].rstrip()
            parts[1]._logical_text = self._logical_text[boundary:].lstrip()
        return parts

    def draw(self):
        logical = self._logical_text
        encoded = ('\ufeff' + logical).encode('utf-16-be').hex()
        self.canv.addLiteral('/Span << /ActualText <' + encoded + '> >> BDC')
        try:
            super().draw()
        finally:
            self.canv.addLiteral('EMC')
