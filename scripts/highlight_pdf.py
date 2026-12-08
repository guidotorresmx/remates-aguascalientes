#!/usr/bin/env python3
"""
Subraya en 5 colores pastel la información clave de los edictos de remate
inmobiliario dentro de uno o más PDFs del POE de Aguascalientes.

Paleta:
  - Lavanda  : Juzgado / Tribunal / Junta / Expediente
  - Amarillo : Almoneda, fecha y hora de la subasta
  - Azul     : Ubicación, dirección, superficie, folio real / clave catastral
  - Verde    : Postura legal, avalúo, rebaja
  - Coral    : Adeudos fiscales / predial / embargos / acreedores diversos

Uso:
  python scripts/highlight_pdf.py periodicos/POE_2026-12-07_Num49_Sec2_ID10978.pdf --pages 8,11 --preview
  python scripts/highlight_pdf.py periodicos/POE_2026-12-07_Num49_Sec2_ID10978.pdf  # usa páginas referenciadas en data.js
"""

import argparse
import json
import os
import re
import pymupdf

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_JS = os.path.join(REPO_ROOT, "data.js")
WORK_DIR = os.path.join(REPO_ROOT, "scripts", ".work")
RAW_BACKUP_DIR = os.path.join(WORK_DIR, "raw_pdfs")
PREVIEW_DIR = os.path.join(WORK_DIR, "previews")

# Pastel highlight palette (RGB 0..1)
C_EXP   = (0.85, 0.78, 1.00)  # Lavender: Juzgado / Expediente
C_DATE  = (1.00, 0.90, 0.42)  # Warm Yellow: Fecha, hora y almoneda
C_ADDR  = (0.64, 0.85, 1.00)  # Sky Blue: Ubicación, dirección, superficie, folio real
C_PRICE = (0.62, 0.93, 0.68)  # Mint Green: Postura legal, avalúo, rebaja
C_DEBT  = (1.00, 0.70, 0.70)  # Soft Coral: Adeudos fiscales / predial / acreedores

# Match characters without crossing sentence end (period + space + uppercase)
S = r"(?:(?!\.\s+[A-ZÁÉÍÓÚÑ]|\.-|;\s+[A-ZÁÉÍÓÚÑ]).)"

PATTERNS = [
    (C_EXP, "Expediente / Juzgado", re.compile(
        r"(?:JUZGADO\s+(?:PRIMERO|SEGUNDO|TERCERO|CUARTO|QUINTO|SEXTO|MIXTO|DE\s+PRIMERA)[\sA-ZÁÉÍÓÚÑ,]{2,85}|"
        r"TRIBUNAL\s+UNITARIO\s+AGRARIO\s+DISTRITO\s+\d+|"
        r"Junta\s+Especial\s+\d+|"
        r"(?:En\s+el\s+)?[Ee]xpediente(?:\s+laboral)?\s*(?:n[úu]mero\s+|n[úu]m\.?\s*|:\s*)?[\d/\-A-Za-z]{3,16})",
        re.I,
    )),
    (C_DATE, "Fecha / Almoneda", re.compile(
        r"(?:(?:en\s+)?(?:Primera|Segunda|Tercera|Cuarta|Quinta|1[ªa]|2[ªa]|3[ªa]|3ERA)\s+(?:y\s+p[úu]blica\s+|p[úu]blica\s+)?[Aa]lmoneda|"
        r"(?:rem[áa]tese|se\s+rematar[áa]|se\s+llevar[áa]\s+subasta\s+p[úu]blica|se\s+pone\s+a\s+la\s+venta|se\s+se[ñn]alan)" + S + r"{5,190}?(?:veintis[ée]is|veintisiete|veintiocho|2026|2027|2028)|"
        r"a\s+las\s+" + S + r"{4,105}?(?:veintis[ée]is|veintisiete|veintiocho|2026|2027|2028))",
        re.I,
    )),
    (C_PRICE, "Postura Legal / Avalúo", re.compile(
        r"(?:(?:Sirve\s+como\s+|Sirviendo\s+como\s+|Siendo\s+(?:la\s+)?|Se\s+fija\s+como\s+|se\s+le\s+asigna\s+una\s+|se\s+le\s+asign[óo]\s+una\s+)?[Pp]ostura\s+[Ll]egal" + S + r"{0,280}?(?:MONEDA\s+NACIONAL\)|M\.?N\.?\)|MXN\)|CENTAVOS\)|MONEDA\s+NACIONAL|M\.?N\.?|MXN|aval[úu]o|art[íi]culo\s+(?:496|953))|"
        r"(?:valor\s+(?:total\s+)?pericial|valor\s+de\s+aval[úu]o|valuado\s+en\s+la\s+cantidad\s+total\s+de|sirviendo\s+de\s+precio\s+para\s+ello\s+la\s+cantidad\s+de)" + S + r"{0,210}?(?:MONEDA\s+NACIONAL\)|M\.?N\.?\)|MXN\)|MONEDA\s+NACIONAL|M\.?N\.?)|"
        r"(?:con\s+la\s+)?rebaja\s+del\s+(?:diez|veinte)\s+por\s+ciento" + S + r"{0,120}|"
        r"menos\s+el\s+veinte\s+por\s+ciento" + S + r"{0,120}|"
        r"aplica\s+(?:el\s+|nuevamente\s+el\s+)?20%\s+en\s+(?:2da|3ra)\.\s*almoneda" + S + r"{0,220}?(?:M\.?N\.?\)|NACIONAL\)|MXN\)))",
        re.I,
    )),
    (C_ADDR, "Ubicación / Superficie", re.compile(
        r"(?:(?:Casa[\s\-]*habitaci[óo]n|Condominio\s+habitacional|Inmueble\s+que\s+comprende|Inmueble\s+ubicado|Inmueble\s+de\s+\d|Bien\s+[Ii]nmueble|Un\s+[Ii]nmueble|Un\s+bien\s+inmueble|Lote\s+(?:n[úu]mero\s+|terreno\s+)?(?:\d|[a-zñ]+\s*,?\s*(?:de\s+la\s+)?manzana|\d+,\s*manzana)|Predio\s+(?:\d|r[úu]stico)|Parcela[s]?\s+\d|Unidad\s+condominal|R[ée]gimen\s+de\s+propiedad\s+en\s+[Cc]ondominio|Avenida\s+Arroll?o|El\s+bien\s+inmueble|El\s+ubicado\s+en\s+calle|Ubicado\s+en)" + S + r"{12,420}?(?:metros\s+cuadrados|dec[íi]metros\s+cuadrados|hect[áa]reas|m2|has|indiviso(?:\s+del?\s+[\d\.]+%?)?|Aguascalientes|de\s+esta\s+ciudad|Tabasco|Guanajuato|Jalisco)|"
        r"Superficie(?:\s+de\s+la\s+Construcci[óo]n|\s+Terreno|\s+construida|\s+exclusiva|\s+de\s+departamento)?\s*:?\s*[\d,\.\-]+\s*(?:M2|m2|metros\s+cuadrados|hect[áa]reas)|"
        r"Folio\s+[Rr]eal\s*:?\s*\d+|"
        r"Clave\s+[Cc]atastral\s*:?\s*[\d\-]+)",
        re.I,
    )),
    (C_DEBT, "Adeudos / Acreedores", re.compile(
        r"(?:(?:tiene|reporta|presenta|cuenta\s+con|no\s+cuenta\s+con|no\s+presenta)\s+(?:un\s+|ning[úu]n\s+)?adeudos?\s*(?:fiscales?|prediales?)?" + S + r"{0,230}|"
        r"no\s+existe\s+adeudo" + S + r"{0,260}|"
        r"embargo\s+por\s+la\s+cantidad" + S + r"{0,160}|"
        r"(?:Acreedor(?:es)?\s*(?:Diverso[s]?)?|tiene\s+como\s+Acreedor\s+al|cr[ée]ditos?\s+hipotecarios?\s+a\s+favor\s+del)" + S + r"{0,220})",
        re.I,
    )),
]

AUCTION_SPAN_RE = re.compile(
    r"ALMONEDA|POSTURA\s+LEGAL|CONV[ÓO]QUENSE\s+POSTORES|REM[ÁA]TESE|SE\s+REMATAR[ÁA]|SUBASTA\s+P[ÚU]BLICA|"
    r"valor\s+(?:total\s+)?pericial|Se\s+pone\s+a\s+la\s+venta|rebaja\s+del\s+diez\s+por\s+ciento",
    re.I,
)
NON_AUCTION_RE = re.compile(
    r"Rectificaci[óo]n\s+del?\s+Acta|Nulidad\s+de\s+Acta|Nulificaci[óo]n\s+del?\s+Acta|"
    r"Informaci[óo]n\s+Testimonial|Ad[\-\s]Perpetuam|Juicio\s+Intestamentario|"
    r"derechos\s+hereditarios|AVISO\s+NOTARIAL|absolver\s+posiciones|conteste\s+la\s+demanda",
    re.I,
)


def get_reading_order_words(page):
    words = page.get_text("words")
    h = page.rect.height
    return [w for w in words if w[1] >= 62 and w[3] <= h - 42]


def build_char_map(words):
    chars, char_to_word = [], []
    for wi, w in enumerate(words):
        t = w[4]
        is_soft_hyph = t.endswith("\u00ad") or (
            t.endswith("-") and len(t) > 2 and wi + 1 < len(words) and words[wi + 1][4][0:1].islower()
        )
        clean = t.replace("\u00ad", "")
        if is_soft_hyph and clean.endswith("-"):
            clean = clean[:-1]
            for ch in clean:
                chars.append(ch)
                char_to_word.append(wi)
        else:
            for ch in clean:
                chars.append(ch)
                char_to_word.append(wi)
            chars.append(" ")
            char_to_word.append(-1)
    return "".join(chars), char_to_word


def split_page_into_notice_spans(text):
    cuts = [0]
    for m in re.finditer(r"(?:\d+-\d+/\d+\s+EN\s+\d+)?\(\d{1,5}\)\s*", text):
        end_pos = m.end()
        if end_pos < len(text) - 10:
            cuts.append(end_pos)
    if cuts[-1] < len(text):
        cuts.append(len(text))
    return [
        (cuts[i], cuts[i + 1], text[cuts[i]:cuts[i + 1]])
        for i in range(len(cuts) - 1)
        if cuts[i + 1] - cuts[i] > 20
    ]


def add_merged_highlight(page, words, word_indices, color, title):
    if not word_indices:
        return 0
    rects, cur = [], None
    for wi in sorted(set(word_indices)):
        if wi < 0 or wi >= len(words):
            continue
        x0, y0, x1, y1, _, _, _, _ = words[wi]
        r = pymupdf.Rect(x0, y0, x1, y1)
        if cur is not None and abs(r.y0 - cur.y0) < 3.5 and r.x0 >= cur.x0 - 2 and (r.x0 - cur.x1) < 24:
            cur |= r
        else:
            if cur is not None:
                rects.append(cur)
            cur = r
    if cur is not None:
        rects.append(cur)
    if not rects:
        return 0
    annot = page.add_highlight_annot(rects)
    annot.set_colors(stroke=color)
    annot.set_opacity(0.42)
    annot.set_info(title=title)
    annot.update()
    return 1


def pages_from_data_js(pdf_basename: str):
    if not os.path.exists(DATA_JS):
        return []
    djs = open(DATA_JS, encoding="utf-8").read()
    props = json.loads(djs.split("window.REMATES_DATA = ", 1)[1].rstrip().rstrip(";"))
    pages = set()
    for p in props:
        for field, pag_field in [("pdf", "pag"), ("poe_prev", "poe_prev_pag")]:
            if p.get(field) == pdf_basename and p.get(pag_field):
                parts = [int(x) for x in str(p[pag_field]).split("-")]
                if len(parts) == 2:
                    pages.update(range(parts[0], parts[1] + 1))
                else:
                    pages.add(parts[0])
    return sorted(pages)


def highlight_pdf(pdf_path: str, pages: list[int], preview: bool = False):
    basename = os.path.basename(pdf_path)
    raw_candidate = os.path.join(RAW_BACKUP_DIR, basename)
    src_path = raw_candidate if os.path.exists(raw_candidate) else pdf_path

    doc = pymupdf.open(src_path)
    total = 0
    for pg in pages:
        page = doc[pg - 1]
        # Remove existing highlight annotations on target page to stay idempotent
        for annot in list(page.annots() or []):
            if annot.type[0] == 8:  # Highlight
                page.delete_annot(annot)

        words = get_reading_order_words(page)
        text, char_to_word = build_char_map(words)
        spans = split_page_into_notice_spans(text)
        used_words = set()
        pg_count = 0
        for st, en, chunk in spans:
            if NON_AUCTION_RE.search(chunk) and not re.search(
                r"POSTURA\s+LEGAL|ALMONEDA|REM[ÁA]TESE|SE\s+REMATAR[ÁA]", chunk, re.I
            ):
                continue
            if not AUCTION_SPAN_RE.search(chunk):
                continue
            for color, label, pat in PATTERNS:
                for m in pat.finditer(chunk):
                    a, b = st + m.start(), st + m.end()
                    w_idxs = [
                        char_to_word[k]
                        for k in range(a, min(b, len(char_to_word)))
                        if char_to_word[k] >= 0
                    ]
                    w_idxs = [wi for wi in w_idxs if wi not in used_words]
                    if not w_idxs:
                        continue
                    used_words.update(w_idxs)
                    pg_count += add_merged_highlight(page, words, w_idxs, color, label)
        total += pg_count
        print(f"  {basename} pág. {pg}: {pg_count} subrayados")

    tmp_out = pdf_path + ".tmp"
    doc.save(tmp_out, garbage=3, deflate=True)
    doc.close()
    os.replace(tmp_out, pdf_path)
    print(f"Guardado {pdf_path}: {total} subrayados totales ({os.path.getsize(pdf_path):,} bytes)")

    if preview and pages:
        os.makedirs(PREVIEW_DIR, exist_ok=True)
        doc = pymupdf.open(pdf_path)
        for pg in pages[:4]:
            out_png = os.path.join(PREVIEW_DIR, f"{os.path.splitext(basename)[0]}_p{pg}.png")
            doc[pg - 1].get_pixmap(dpi=150).save(out_png)
            print(f"  Preview PNG: {out_png}")
        doc.close()


def main():
    parser = argparse.ArgumentParser(description="Subraya edictos de remate en PDFs del POE.")
    parser.add_argument("pdf", help="Ruta al PDF en periodicos/")
    parser.add_argument("--pages", help="Lista de páginas separadas por coma (ej. 2,5,8). Si se omite, lee data.js.")
    parser.add_argument("--preview", action="store_true", help="Renderiza PNGs en scripts/.work/previews/ para inspección visual")
    args = parser.parse_args()

    pdf_path = os.path.abspath(args.pdf)
    if args.pages:
        pages = sorted({int(x.strip()) for x in args.pages.split(",") if x.strip()})
    else:
        pages = pages_from_data_js(os.path.basename(pdf_path))
    if not pages:
        raise SystemExit("No se especificaron páginas ni se encontraron referencias en data.js.")

    highlight_pdf(pdf_path, pages, preview=args.preview)


if __name__ == "__main__":
    main()
