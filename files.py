"""Word (.docx) va PowerPoint (.pptx) fayllarini yaratish."""
import io
import re

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from pptx import Presentation
from pptx.dml.color import RGBColor as PRGB
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches
from pptx.util import Pt as PPt

# ------------------------------------------------------------------ Word

FONT = "Times New Roman"


def _set_font(run, size=14, bold=None):
    run.font.name = FONT
    run.font.size = Pt(size)
    run._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    if bold is not None:
        run.bold = bold


def _add_inline(paragraph, text, size=14):
    """**qalin** belgilarini qo'llab-quvvatlaydigan matn qo'shish."""
    for i, chunk in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
        if chunk:
            _set_font(paragraph.add_run(chunk), size, bold=(i % 2 == 1))


def _para(doc, text="", align=WD_ALIGN_PARAGRAPH.JUSTIFY, size=14, bold=False, indent=True):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.line_spacing = 1.5
    pf.space_after = Pt(0)
    if indent:
        pf.first_line_indent = Cm(1.25)
    if bold:
        _set_font(p.add_run(text), size, bold=True)
    else:
        _add_inline(p, text, size)
    return p


def build_docx(text: str, mavzu: str, info: dict, doc_title: str = "MUSTAQIL ISH") -> bytes:
    doc = Document()
    sec = doc.sections[0]
    sec.page_height, sec.page_width = Cm(29.7), Cm(21)
    sec.left_margin, sec.right_margin = Cm(3), Cm(1.5)
    sec.top_margin, sec.bottom_margin = Cm(2), Cm(2)

    style = doc.styles["Normal"]
    style.font.name = FONT
    style.font.size = Pt(14)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)

    # --- Muqova sahifasi
    center = WD_ALIGN_PARAGRAPH.CENTER
    _para(doc, "O'ZBEKISTON RESPUBLIKASI OLIY TA'LIM, FAN VA INNOVATSIYALAR VAZIRLIGI",
          center, 14, True, False)
    if info.get("universitet"):
        _para(doc, info["universitet"].upper(), center, 14, True, False)
    if info.get("fakultet"):
        _para(doc, info["fakultet"], center, 14, False, False)
    for _ in range(5):
        _para(doc, "", center, 14, False, False)
    _para(doc, doc_title, center, 26, True, False)
    if info.get("fan"):
        _para(doc, f"Fan: {info['fan']}", center, 14, False, False)
    _para(doc, f"Mavzu: {mavzu}", center, 16, True, False)
    for _ in range(5):
        _para(doc, "", center, 14, False, False)
    right = WD_ALIGN_PARAGRAPH.RIGHT
    if info.get("talaba"):
        _para(doc, f"Bajardi: {info['talaba']}", right, 14, False, False)
    if info.get("guruh"):
        _para(doc, f"Guruh: {info['guruh']}", right, 14, False, False)
    if info.get("oqituvchi"):
        _para(doc, f"Qabul qildi: {info['oqituvchi']}", right, 14, False, False)
    doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)

    # --- Asosiy matn
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = re.match(r"^(#{1,4})\s+(.*)$", line)
        if m:
            level = len(m.group(1))
            t = m.group(2).replace("**", "")
            p = _para(doc, t, WD_ALIGN_PARAGRAPH.CENTER if level == 1 else WD_ALIGN_PARAGRAPH.LEFT,
                      16 if level == 1 else 14, True, False)
            p.paragraph_format.space_before = Pt(12)
            p.paragraph_format.space_after = Pt(6)
            p.paragraph_format.keep_with_next = True
            continue
        m = re.match(r"^[-*•]\s+(.*)$", line)
        if m:
            p = _para(doc, "– " + m.group(1), indent=False)
            p.paragraph_format.left_indent = Cm(1.0)
            continue
        m = re.match(r"^(\d+)[.)]\s+(.*)$", line)
        if m:
            p = _para(doc, f"{m.group(1)}. {m.group(2)}", indent=False)
            p.paragraph_format.left_indent = Cm(1.0)
            continue
        _para(doc, line)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ------------------------------------------------------------ PowerPoint

THEMES = {
    "kok": {"main": "1E5EFF", "dark": "0B2E8A", "light": "EAF1FF", "accent": "5AA9FF"},
    "tunggi": {"main": "1B3A6B", "dark": "0D1F3C", "light": "E8EEF7", "accent": "4F8FE6"},
    "moviy": {"main": "0EA5C6", "dark": "075E73", "light": "E3F7FB", "accent": "38BDF8"},
}


def _rgb(hexstr):
    return PRGB.from_string(hexstr)


def _rect(slide, x, y, w, h, color, shape=MSO_SHAPE.RECTANGLE):
    s = slide.shapes.add_shape(shape, x, y, w, h)
    s.fill.solid()
    s.fill.fore_color.rgb = _rgb(color)
    s.line.fill.background()
    s.shadow.inherit = False
    return s


def _text(slide, x, y, w, h, text, size, color, bold=False, align=PP_ALIGN.LEFT,
          anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = text
    r.font.size = PPt(size)
    r.font.bold = bold
    r.font.color.rgb = _rgb(color)
    r.font.name = "Segoe UI"
    return tb


def build_pptx(data: dict, theme_name: str = "kok") -> bytes:
    t = THEMES.get(theme_name, THEMES["kok"])
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    W, H = prs.slide_width, prs.slide_height
    blank = prs.slide_layouts[6]

    # --- Muqova
    s = prs.slides.add_slide(blank)
    _rect(s, 0, 0, W, H, t["main"])
    _rect(s, 0, H - Inches(1.2), W, Inches(1.2), t["dark"])
    _rect(s, W - Inches(4.2), Inches(-1.5), Inches(5.5), Inches(5.5), t["accent"], MSO_SHAPE.OVAL)
    _rect(s, W - Inches(2.4), Inches(3.4), Inches(1.6), Inches(1.6), t["accent"], MSO_SHAPE.OVAL)
    _text(s, Inches(0.9), Inches(2.2), Inches(8.3), Inches(2.2), data.get("title", ""), 40, "FFFFFF",
          bold=True, anchor=MSO_ANCHOR.BOTTOM)
    if data.get("subtitle"):
        _text(s, Inches(0.9), Inches(4.5), Inches(10.5), Inches(1.2), data["subtitle"], 20, "DCE8FF")

    # --- Mazmunli slaydlar
    slides = data.get("slides", [])
    for i, sd in enumerate(slides, start=1):
        s = prs.slides.add_slide(blank)
        _rect(s, 0, 0, W, H, "FFFFFF")
        _rect(s, 0, 0, Inches(0.35), H, t["main"])
        _rect(s, Inches(0.35), 0, W, Inches(1.45), t["light"])
        _text(s, Inches(0.9), Inches(0.25), Inches(11.5), Inches(1.0), sd["title"], 30, t["dark"],
              bold=True, anchor=MSO_ANCHOR.MIDDLE)

        bullets = sd.get("bullets", [])
        size = 22 if len(bullets) <= 4 else 20
        tb = s.shapes.add_textbox(Inches(1.0), Inches(1.9), Inches(11.3), Inches(5.0))
        tf = tb.text_frame
        tf.word_wrap = True
        for j, b in enumerate(bullets):
            p = tf.paragraphs[0] if j == 0 else tf.add_paragraph()
            p.space_after = PPt(14)
            dot = p.add_run()
            dot.text = "●  "
            dot.font.size = PPt(size - 6)
            dot.font.color.rgb = _rgb(t["main"])
            r = p.add_run()
            r.text = b
            r.font.size = PPt(size)
            r.font.color.rgb = _rgb("1F2937")
            r.font.name = "Segoe UI"

        _text(s, W - Inches(1.6), H - Inches(0.7), Inches(1.2), Inches(0.5), f"{i + 1}", 14, t["main"],
              bold=True, align=PP_ALIGN.RIGHT)

    # --- Yakuniy slayd
    s = prs.slides.add_slide(blank)
    _rect(s, 0, 0, W, H, t["main"])
    _text(s, 0, Inches(2.6), W, Inches(1.5), "E'tiboringiz uchun rahmat!", 48, "FFFFFF", bold=True,
          align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    _text(s, 0, Inches(4.1), W, Inches(0.8), "Savollaringiz bo'lsa, marhamat", 22, "DCE8FF",
          align=PP_ALIGN.CENTER)

    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def safe_filename(name: str, ext: str) -> str:
    base = re.sub(r"[^\w\s-]", "", name, flags=re.UNICODE).strip()[:60] or "fayl"
    return re.sub(r"\s+", "_", base) + "." + ext
