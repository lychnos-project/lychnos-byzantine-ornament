#!/usr/bin/env python3
"""Lychnos: build an A5 parish leaflet (HTML + PDF) from a JSON description.

usage: python build_leaflet.py content.json OUTDIR

content.json:
{
  "variant": "chetyrehlistnik" | "pascha" | "skromnyj" | "mozaika",
  "lang": "ru",
  "title": "Рождество Христово",          # Ponomar, cinnabar
  "subtitle": "Приходской листок · 7 января",
  "troparion": ["Рождество Твое, Христе Боже наш,", "возсия мирови свет разума..."],
  "body": [ {"p": "текст..."}, {"h": "Расписание"}, {"border": true}, {"p": "..."} ],
  "footer": "Храм святителя Николая · г. ..."
}
Writes OUTDIR/leaflet.html and, if a renderer is available, OUTDIR/leaflet.pdf
and OUTDIR/leaflet.png (preview).
"""
import html
import re
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORN = os.path.join(ROOT, "assets", "ornaments")
FONTS = os.path.join(ROOT, "fonts")
BORDERS = os.path.join(ORN, "borders")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_border import build_border  # noqa: E402
from fetch_assets import ensure  # noqa: E402

TEXT_WIDTH_MM, BORDER_HEIGHT_MM, DPI = 122, 6, 300   # A5 minus 13 mm margins


def make_border(cat, outdir, style=None, width_mm=TEXT_WIDTH_MM, height_mm=BORDER_HEIGHT_MM,
                name="bordyur.png"):
    """Build the leaflet border at exactly the text width from its kit
    (beginning + whole rapports + end), never by repeating a whole band.
    style: take the first border of that style (e.g. "mosaic"); default: the first border."""
    b = next(o for o in cat["ornaments"] if o["kind"] == "border"
             and (style is None or o.get("style") == style))
    mm = DPI / 25.4
    img, _ = build_border(os.path.join(ORN, b["kit"]), int(width_mm * mm),
                          int(height_mm * mm))
    import cv2
    path = os.path.abspath(os.path.join(outdir, name))
    cv2.imwrite(path, img)
    return path


def esc(s):
    return html.escape(s or "")


MOSAIC_CSS = """<style>
/* стиль «мозаика»: лазурный мозаичный фон по краям, пергаменная панель в золотой рамке */
body { background: #1B2266; }
.page { position: relative; overflow: visible; border: solid transparent; border-width: 27mm 11mm 11mm;
  padding: 15mm 7mm 4mm;
  background: linear-gradient(var(--parchment), var(--parchment)) padding-box,
              url("{ORN}/mozaika/galla-rozetki-fon.jpg") 5mm 8.3mm / 46mm auto repeat border-box;
  box-shadow: inset 0 0 0 1.1mm #D4A93A, inset 0 0 0 1.5mm #3A2A0A; }
.roz { position: absolute; left: 50%; top: -20mm; width: 40mm; margin-left: -20mm;
  filter: drop-shadow(0 .6mm 1.2mm rgba(0,0,0,.6)); }
.plain-title h1 { color: #1F3A9A; }
.text h2, .text p.first::first-letter { color: #1F3A9A; }
.border { height: 12mm; margin: 3mm -7mm; box-shadow: 0 .7mm 0 #D4A93A, 0 -.7mm 0 #D4A93A; }
</style>"""


def header(c, cat):
    v = c.get("variant", "chetyrehlistnik")
    title, sub = esc(c.get("title")), esc(c.get("subtitle"))
    if v == "mozaika":
        return (MOSAIC_CSS.replace("{ORN}", ORN)
                + f'<img class="roz" src="{ORN}/mozaika/galla-rozetka.png" alt="">'
                f'<div class="plain-title"><h1>{title}</h1><p>{sub}</p></div>')
    if v == "skromnyj":
        return (f'<img class="vignette" src="{ORN}/istochnik-s-pticami.png" alt="">'
                f'<div class="plain-title"><h1>{title}</h1><p>{sub}</p></div>'
                f'<div class="border"></div>')
    if v == "pascha":
        return (f'<div class="head"><img src="{ORN}/zastavka-pascha.png" alt=""></div>'
                f'<div class="plain-title" style="margin-top:2mm"><h1>{title}</h1><p>{sub}</p></div>')
    return (f'<div class="head"><img src="{ORN}/zastavka-chetyrehlistnik.png" alt="">'
            f'<div class="title"><h1>{title}</h1><p>{sub}</p></div></div>')


def tail(c):
    if c.get("variant") == "mozaika":
        return '<div class="border"></div>'
    if c.get("variant") == "skromnyj":
        return '<div class="border"></div>'
    return f'<img class="tail" src="{ORN}/istochnik-s-pticami.png" alt="">'


def body(blocks):
    out, first = [], True
    for b in blocks:
        if "h" in b:
            out.append(f"<h2>{esc(b['h'])}</h2>")
        elif b.get("border"):
            out.append('<div class="border"></div>')
        elif "p" in b:
            cls = ' class="first"' if first else ""
            first = False
            out.append(f"<p{cls}>{esc(b['p'])}</p>")
    return "\n".join(out)


def title_size(t):
    n = len(t or "")
    return "19pt" if n <= 10 else "16pt" if n <= 18 else "13.5pt" if n <= 28 else "11.5pt"


def render_pdf(html_path, outdir):
    """Try Chrome/Chromium, then WeasyPrint. Returns list of produced files."""
    made = []
    for exe in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        if shutil.which(exe):
            pdf = os.path.join(outdir, "leaflet.pdf")
            png = os.path.join(outdir, "leaflet.png")
            base = [exe, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars"]
            subprocess.run(base + ["--no-pdf-header-footer", f"--print-to-pdf={pdf}", "file://" + html_path],
                           capture_output=True, timeout=120)
            subprocess.run(base + ["--window-size=560,794", "--force-device-scale-factor=2",
                                   f"--screenshot={png}", "file://" + html_path],
                           capture_output=True, timeout=120)
            made += [p for p in (pdf, png) if os.path.exists(p)]
            if made:
                return made
    try:
        from weasyprint import HTML  # type: ignore
        pdf = os.path.join(outdir, "leaflet.pdf")
        HTML(html_path).write_pdf(pdf)
        made.append(pdf)
    except Exception as e:  # noqa: BLE001
        print("PDF renderer not available:", e, file=sys.stderr)
    return made


def main():
    content_path, outdir = sys.argv[1], sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    c = json.load(open(content_path, encoding="utf-8"))
    cat = json.load(open(os.path.join(ORN, "catalog.json"), encoding="utf-8"))
    tb = next(o for o in cat["ornaments"] if o["id"] == "zastavka-chetyrehlistnik")["title_box_pct"]
    tpl = open(os.path.join(ROOT, "templates", "listok-a5.html"), encoding="utf-8").read()
    trop = c.get("troparion") or []
    trop_html = f'<div class="troparion">{"<br>".join(esc(x) for x in trop)}</div>' if trop else ""
    lang = c.get("lang", "ru")
    mosaic_band = None
    credit = cat["source"]["credit_ru" if lang == "ru" else "credit_en"]
    if c.get("variant") == "mozaika":
        src = cat["sources"]["galla-placidia"]
        credit = src["credit_ru" if lang == "ru" else "credit_en"]
        # mosaic band: 12 mm high across the panel (text width + panel padding)
        mosaic_band = make_border(cat, outdir, style="mosaic", width_mm=126, height_mm=12,
                                  name="mozaika-polosa.png")
    rep = {
        "{{LANG}}": esc(lang), "{{TITLE_PLAIN}}": esc(c.get("title")),
        "{{FONTS}}": FONTS, "{{ORN}}": ORN, "{{BORDER}}": mosaic_band if c.get("variant") == "mozaika" else make_border(cat, outdir),
        "{{HEAD_WIDTH}}": {"pascha": "62%", "skromnyj": "100%"}.get(c.get("variant"), "78%"),
        "{{TB_LEFT}}": str(tb["left"] + 2), "{{TB_RIGHT}}": str(100 - tb["right"] + 2),
        "{{TB_TOP}}": str(tb["top"] + 4), "{{TB_BOTTOM}}": str(100 - tb["bottom"] + 4),
        "{{TITLE_SIZE}}": title_size(c.get("title")),
        "{{HEADER}}": header(c, cat), "{{TROPARION}}": trop_html,
        "{{BODY}}": body(c.get("body", [])), "{{TAIL}}": tail(c),
        "{{FOOTER}}": esc(c.get("footer")), "{{CREDIT}}": esc(credit),
    }
    for k, v in rep.items():
        tpl = tpl.replace(k, v)
    # slim skill: download any full-size ornament the page uses but the skill lacks
    used = sorted(set(re.findall(re.escape(ORN) + r"/([^\"')\s]+)", tpl)))
    ensure([u for u in used if u != "catalog.json"])
    html_path = os.path.abspath(os.path.join(outdir, "leaflet.html"))
    open(html_path, "w", encoding="utf-8").write(tpl)
    made = render_pdf(html_path, os.path.abspath(outdir))
    print("written:", html_path, *made, sep="\n  ")


if __name__ == "__main__":
    main()
