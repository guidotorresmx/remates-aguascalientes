#!/usr/bin/env python3
"""
Consulta el API del Periódico Oficial del Estado de Aguascalientes (POE),
detecta ediciones nuevas de la Segunda Sección (Judiciales y Generales),
descarga los PDFs faltantes en `periodicos/` y extrae el texto de las páginas
candidatas con edictos de remate en `scripts/.work/`.

Uso:
  python scripts/fetch_poe.py                 # Busca nuevas ediciones posteriores al último PDF
  python scripts/fetch_poe.py --check-only    # Solo lista nuevas ediciones sin descargar
  python scripts/fetch_poe.py --since 2026-12-01
"""

import argparse
import datetime as dt
import json
import os
import re
import shutil
import urllib.request

try:
    import pymupdf
except ImportError:
    pymupdf = None

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PERIODICOS_DIR = os.path.join(REPO_ROOT, "periodicos")
WORK_DIR = os.path.join(REPO_ROOT, "scripts", ".work")
RAW_BACKUP_DIR = os.path.join(WORK_DIR, "raw_pdfs")

API_URL = "https://eservicios2.aguascalientes.gob.mx/PeriodicoOficial/Default.aspx/obtenerInformacion"
PDF_URL_TMPL = "https://eservicios2.aguascalientes.gob.mx/PeriodicoOficial/Archivos/{id_periodico}.pdf"

STRICT_RE = re.compile(
    r"ALMONEDA|POSTURA\s+LEGAL|REM[AÁ]TESE|SE\s+REMATAR[AÁ]|SUBASTA\s+P[UÚ]BLICA|AUDIENCIA\s+DE\s+REMATE",
    re.I,
)
BROAD_RE = re.compile(r"remat|subast|postor|aval[uú]o|almoneda", re.I)


def existing_ids_and_latest_date():
    ids = set()
    dates = []
    if not os.path.isdir(PERIODICOS_DIR):
        return ids, None
    for fname in os.listdir(PERIODICOS_DIR):
        m = re.match(r"POE_(\d{4}-\d{2}-\d{2})_Num\d+_Sec2_ID(\d+)\.pdf$", fname)
        if m:
            dates.append(m.group(1))
            ids.add(int(m.group(2)))
    return ids, (max(dates) if dates else None)


def query_poe(fipub: str, ffpub: str):
    payload = {
        "fipub": fipub,
        "ffpub": ffpub,
        "actualIndice": 0,
        "IdOrdenGobierno": "",
        "IdDependencia": "",
        "numero": "",
        "IdEdicion": "",
        "IdTipoPublicacion": "",
        "NombreDocumento": "",
        "IdTomo": "",
        "IdSeccion": "",
        "Contenido": "",
        "indiceActual": 0,
    }
    req = urllib.request.Request(
        API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "Mozilla/5.0",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    d = res.get("d", [])
    return json.loads(d) if isinstance(d, str) else d


def scan_pdf(pdf_path: str, dump_path: str):
    if pymupdf is None:
        print("  [!] pymupdf no instalado; instala con `pip install -r requirements.txt` para escanear páginas.")
        return
    doc = pymupdf.open(pdf_path)
    strict_pages = []
    broad_pages = []
    low_text_pages = []
    for i, page in enumerate(doc):
        txt = page.get_text("text")
        if len(txt.strip()) < 200:
            low_text_pages.append(i + 1)
        if STRICT_RE.search(txt):
            strict_pages.append(i + 1)
        elif BROAD_RE.search(txt):
            broad_pages.append(i + 1)

    print(f"  Total páginas: {len(doc)}")
    print(f"  Páginas con coincidencia ESTRICTA (revisar todas): {strict_pages}")
    print(f"  Páginas extra con coincidencia AMPLIA (verificar): {broad_pages}")
    if low_text_pages:
        print(f"  [!] Páginas con poco texto (posible imagen escaneada): {low_text_pages}")

    os.makedirs(os.path.dirname(dump_path), exist_ok=True)
    pages_to_dump = sorted(set(strict_pages))
    with open(dump_path, "w", encoding="utf-8") as f:
        for p in pages_to_dump:
            f.write(f"\n================ PAGE {p} ================\n")
            f.write(doc[p - 1].get_text("text"))
    doc.close()
    print(f"  Texto de páginas estrictas guardado en: {dump_path}")


def main():
    parser = argparse.ArgumentParser(description="Descarga y escanea nuevas ediciones del POE de Aguascalientes.")
    parser.add_argument("--since", help="Fecha inicio YYYY-MM-DD (por defecto: último PDF en periodicos/)")
    parser.add_argument("--until", help="Fecha fin YYYY-MM-DD (por defecto: hoy + 7 días)")
    parser.add_argument("--check-only", action="store_true", help="Solo consulta nuevas ediciones sin descargar")
    args = parser.parse_args()

    existing_ids, latest_date = existing_ids_and_latest_date()
    fipub = args.since or latest_date or (dt.date.today() - dt.timedelta(days=30)).isoformat()
    ffpub = args.until or (dt.date.today() + dt.timedelta(days=7)).isoformat()

    print(f"Último PDF local: {latest_date or 'ninguno'} ({len(existing_ids)} PDFs en periodicos/)")
    print(f"Consultando POE API ({fipub} .. {ffpub})...")
    rows = query_poe(fipub, ffpub)

    sec2 = [
        r for r in rows
        if str(r.get("Edicion", "")).upper() == "ORDINARIO"
        and "SEGUNDA" in str(r.get("Seccion", "")).upper()
    ]
    sec2.sort(key=lambda r: (r["FechaPublicacion"], r["IdPeriodico"]))

    new_editions = [r for r in sec2 if int(r["IdPeriodico"]) not in existing_ids]
    if not new_editions:
        print("No hay nuevas ediciones de la Segunda Sección posteriores a las descargadas.")
        return

    print(f"Encontradas {len(new_editions)} nueva(s) edición(es):")
    for r in new_editions:
        pub_date = r["FechaPublicacion"][:10]
        num = int(r["Numero"])
        pid = int(r["IdPeriodico"])
        fname = f"POE_{pub_date}_Num{num:02d}_Sec2_ID{pid}.pdf"
        url = PDF_URL_TMPL.format(id_periodico=pid)
        print(f"- {fname}  ({url})")
        if args.check_only:
            continue

        os.makedirs(PERIODICOS_DIR, exist_ok=True)
        os.makedirs(RAW_BACKUP_DIR, exist_ok=True)
        raw_path = os.path.join(RAW_BACKUP_DIR, fname)
        dst_path = os.path.join(PERIODICOS_DIR, fname)

        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        data = urllib.request.urlopen(req, timeout=60).read()
        with open(raw_path, "wb") as f:
            f.write(data)
        shutil.copy2(raw_path, dst_path)
        print(f"  Descargado: {len(data):,} bytes -> {dst_path}")

        dump_path = os.path.join(WORK_DIR, f"hits_Num{num:02d}_ID{pid}.txt")
        scan_pdf(raw_path, dump_path)


if __name__ == "__main__":
    main()
