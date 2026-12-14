#!/usr/bin/env python3
"""
Valida `data.js`, actualiza estados según la fecha de corte (`--cutoff YYYY-MM-DD`),
ordena y renumera IDs, regenera `remates_todos_aguascalientes.csv` y
`remates_aguascalientes.kml`, y sincroniza los contadores y fecha de corte en
`index.html` y `README.md`.

Uso:
  python scripts/rebuild_outputs.py --cutoff 2026-12-08
  python scripts/rebuild_outputs.py --cutoff 2026-12-08 --dry-run
"""

import argparse
import csv
import datetime as dt
import json
import os
import re
import xml.sax.saxutils as saxutils

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_JS = os.path.join(REPO_ROOT, "data.js")
CSV_PATH = os.path.join(REPO_ROOT, "remates_todos_aguascalientes.csv")
KML_PATH = os.path.join(REPO_ROOT, "remates_aguascalientes.kml")
INDEX_HTML = os.path.join(REPO_ROOT, "index.html")
README_MD = os.path.join(REPO_ROOT, "README.md")
PERIODICOS_DIR = os.path.join(REPO_ROOT, "periodicos")

MESES_ES = {
    1: ("enero", "ene"), 2: ("febrero", "feb"), 3: ("marzo", "mar"),
    4: ("abril", "abr"), 5: ("mayo", "may"), 6: ("junio", "jun"),
    7: ("julio", "jul"), 8: ("agosto", "ago"), 9: ("septiembre", "sep"),
    10: ("octubre", "oct"), 11: ("noviembre", "nov"), 12: ("diciembre", "dic"),
}

REQUIRED_FIELDS = [
    "sec", "cat", "st", "tipo", "estatus", "fecha", "fecha_iso",
    "short", "precio_str", "precio", "sup", "fiscal", "dir",
    "lat", "lon", "maps", "pdf", "pag", "first_pag", "poe_url",
    "avaluo", "avaluo_str", "avaluo_nota", "descuento_pct",
    "acreedor_tipo", "acreedor_lbl",
    "riesgo_pago", "hipoteca_alerta", "folio_real", "garantia_str", "notas_utiles",
]


def validate_props(props):
    errors = []
    for i, p in enumerate(props, 1):
        for k in REQUIRED_FIELDS:
            if k not in p or p[k] is None:
                errors.append(f"Item #{i} ({p.get('dir', '?')}): falta campo '{k}'")
        if p.get("sec") not in ("sec1", "sec2", "sec3"):
            errors.append(f"Item #{i}: sec inválida '{p.get('sec')}'")
        if p.get("cat") not in ("casa", "rustico", "industrial"):
            errors.append(f"Item #{i}: cat inválida '{p.get('cat')}'")
        if p.get("st") not in ("futura", "remanente", "reciente"):
            errors.append(f"Item #{i}: st inválido '{p.get('st')}'")
        if p.get("acreedor_tipo") not in ("banco", "sofom", "particular", "familiar", "laboral"):
            errors.append(f"Item #{i}: acreedor_tipo inválido '{p.get('acreedor_tipo')}'")
        if p.get("riesgo_pago") not in ("alto", "medio", "bajo"):
            errors.append(f"Item #{i}: riesgo_pago inválido '{p.get('riesgo_pago')}'")
        # Bounding box sanity check for Aguascalientes (sec1 & sec3)
        if p.get("sec") in ("sec1", "sec3"):
            lat, lon = float(p["lat"]), float(p["lon"])
            if not (21.60 <= lat <= 22.50 and -102.90 <= lon <= -101.80):
                errors.append(f"Item #{i} ({p['dir']}): coordenadas fuera de Aguascalientes ({lat}, {lon})")
        pdf_path = os.path.join(PERIODICOS_DIR, p["pdf"])
        if not os.path.exists(pdf_path):
            errors.append(f"Item #{i}: no existe PDF local {pdf_path}")
        if p.get("poe_prev") and not os.path.exists(os.path.join(PERIODICOS_DIR, p["poe_prev"])):
            errors.append(f"Item #{i}: no existe PDF previo {p['poe_prev']}")
    if errors:
        raise ValueError("Errores de validación en data.js:\n  - " + "\n  - ".join(errors))


def latest_pdf_date_es():
    dates = []
    for fname in os.listdir(PERIODICOS_DIR):
        m = re.match(r"POE_(\d{4}-\d{2}-\d{2})_.*\.pdf$", fname)
        if m:
            dates.append(m.group(1))
    count = len(dates)
    if not dates:
        return count, ""
    d = dt.date.fromisoformat(max(dates))
    return count, f"{d.day} de {MESES_ES[d.month][0]} de {d.year}"


def main():
    parser = argparse.ArgumentParser(description="Valida y regenera CSV, KML, index.html y README.md desde data.js.")
    parser.add_argument("--cutoff", default=dt.date.today().isoformat(), help="Fecha de corte YYYY-MM-DD (default: hoy)")
    parser.add_argument("--no-rollforward", action="store_true", help="No mover subastas pasadas automáticamente")
    parser.add_argument("--dry-run", action="store_true", help="Solo valida y muestra resumen sin escribir archivos")
    args = parser.parse_args()

    cutoff_date = dt.date.fromisoformat(args.cutoff)
    cutoff_iso = f"{args.cutoff}T00:00"
    mes_largo, mes_corto = MESES_ES[cutoff_date.month]
    corte_largo = f"{cutoff_date.day} de {mes_largo} de {cutoff_date.year}"
    corte_corto = f"{cutoff_date.day} {mes_corto} {cutoff_date.year}"

    raw_js = open(DATA_JS, encoding="utf-8").read()
    props = json.loads(raw_js.split("window.REMATES_DATA = ", 1)[1].rstrip().rstrip(";"))

    moved_to_sec3 = 0
    marked_past_rem = 0
    if not args.no_rollforward:
        for p in props:
            if p["sec"] == "sec1" and p["fecha_iso"] < cutoff_iso:
                if p["st"] == "futura":
                    p["sec"] = "sec3"
                    p["st"] = "reciente"
                    p["estatus"] = "1ª Alm. reciente (verificar si desierta)"
                    moved_to_sec3 += 1
                elif p["st"] == "remanente" and p["estatus"].startswith("Futura"):
                    alm = "3ª Alm." if "3ª" in p["estatus"] else "2ª Alm."
                    p["estatus"] = f"No comprada → {alm} (pasada)"
                    marked_past_rem += 1
            elif p["sec"] == "sec2" and p["fecha_iso"] < cutoff_iso and p["st"] == "futura":
                p["st"] = "reciente"
                p["estatus"] = "1ª Alm. reciente (verificar si desierta)"

    validate_props(props)

    sec1_all = [p for p in props if p["sec"] == "sec1"]
    sec2_all = [p for p in props if p["sec"] == "sec2"]
    sec3_all = [p for p in props if p["sec"] == "sec3"]

    sec1_sorted = (
        sorted([p for p in sec1_all if p["fecha_iso"] >= cutoff_iso], key=lambda x: (x["fecha_iso"], x["precio"]))
        + sorted([p for p in sec1_all if p["fecha_iso"] < cutoff_iso], key=lambda x: x["fecha_iso"], reverse=True)
    )
    sec2_sorted = (
        sorted([p for p in sec2_all if p["fecha_iso"] >= cutoff_iso], key=lambda x: x["fecha_iso"])
        + sorted([p for p in sec2_all if p["fecha_iso"] < cutoff_iso], key=lambda x: x["fecha_iso"], reverse=True)
    )
    sec3_sorted = sorted(sec3_all, key=lambda x: x["fecha_iso"], reverse=True)

    all_props = sec1_sorted + sec2_sorted + sec3_sorted
    for idx, p in enumerate(all_props, 1):
        p["id"] = idx

    pdf_count, last_pdf_es = latest_pdf_date_es()
    print(
        f"Validación OK | Corte: {corte_largo} | Total={len(all_props)} "
        f"(sec1={len(sec1_sorted)}, sec3={len(sec3_sorted)}, sec2={len(sec2_sorted)}) | "
        f"PDFs={pdf_count} | roll-forward: +{moved_to_sec3} a sec3, {marked_past_rem} remanentes pasadas"
    )
    if args.dry_run:
        return

    # 1. Write data.js
    with open(DATA_JS, "w", encoding="utf-8") as f:
        f.write(f"// Datos extraídos del Periódico Oficial del Estado de Aguascalientes (Sept–{mes_corto.capitalize()} {cutoff_date.year})\n")
        f.write(f"// Fecha de corte: {corte_largo}\n")
        f.write("window.REMATES_DATA = ")
        json.dump(all_props, f, ensure_ascii=False, indent=2)
        f.write(";\n")

    # 2. Write CSV (sin columnas de expediente/juzgado ni institución/acreedor)
    sec_labels = {
        "sec1": "1_Aguascalientes_Futuras_o_NoCompradas",
        "sec2": "2_Fuera_de_Aguascalientes_Futuras_o_NoCompradas",
        "sec3": f"3_Aguascalientes_Recientes_Nov{mes_corto.capitalize()}{cutoff_date.year}_PorVerificar",
    }
    fields = [
        "grupo", "tipo", "estatus", "fecha_subasta", "direccion", "superficie",
        "valuacion_original", "postura_legal", "descuento_pct", "garantia_requerida",
        "riesgo_pago_extra", "hipotecas_y_cargas", "folio_real", "notas_utiles",
        "adeudo_fiscal", "google_maps_url", "poe_pdf", "poe_pagina", "poe_url_oficial",
    ]
    with open(CSV_PATH, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for p in all_props:
            w.writerow({
                "grupo": sec_labels[p["sec"]],
                "tipo": p["tipo"],
                "estatus": p["estatus"],
                "fecha_subasta": p["fecha"],
                "direccion": p["dir"],
                "superficie": p["sup"],
                "valuacion_original": p["avaluo_str"],
                "postura_legal": p["precio_str"],
                "descuento_pct": f"-{p['descuento_pct']}%",
                "garantia_requerida": p["garantia_str"],
                "riesgo_pago_extra": p["riesgo_pago"],
                "hipotecas_y_cargas": p["hipoteca_alerta"],
                "folio_real": p["folio_real"],
                "notas_utiles": p["notas_utiles"],
                "adeudo_fiscal": p["fiscal"],
                "google_maps_url": p["maps"],
                "poe_pdf": f"periodicos/{p['pdf']}",
                "poe_pagina": p["pag"],
                "poe_url_oficial": p["poe_url"],
            })

    # 3. Write KML
    folders = [
        (f"1. Aguascalientes — Futuras y No Compradas ({len(sec1_sorted)})", "sec1"),
        (f"2. Aguascalientes — Recientes Nov–{mes_corto.capitalize()} {cutoff_date.year} por verificar ({len(sec3_sorted)})", "sec3"),
        (f"3. Otros Estados publicados en POE Ags ({len(sec2_sorted)})", "sec2"),
    ]
    kml_parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<kml xmlns="http://www.opengis.net/kml/2.2">',
        '  <Document>',
        f'    <name>Remates Judiciales — Periódico Oficial de Aguascalientes ({cutoff_date.year})</name>',
    ]
    for fname, sec_key in folders:
        kml_parts.append(f'    <Folder><name>{saxutils.escape(fname)}</name>')
        for p in [x for x in all_props if x["sec"] == sec_key]:
            nm = saxutils.escape(f"{p['short']} — {p['tipo']} ({p['estatus']})")
            desc = saxutils.escape(
                f"Valuación original: {p['avaluo_str']} MXN ({p['avaluo_nota']})\n"
                f"Postura legal: {p['precio_str']} MXN (-{p['descuento_pct']}%)\n"
                f"{p['garantia_str']}\n"
                f"Riesgo pagos extra ({p['riesgo_pago'].upper()}): {p['hipoteca_alerta']}\n"
                f"Info útil: {p['notas_utiles'] or '—'}\n"
                f"Subasta: {p['fecha']}\n"
                f"Estatus: {p['estatus']}\n"
                f"Dirección: {p['dir']}\n"
                f"Superficie: {p['sup']} | Adeudo: {p['fiscal']}\n"
                f"Fuente: {p['pdf']} (p. {p['pag']})\n"
                f"Google Maps: {p['maps']}"
            )
            kml_parts.append(
                f'      <Placemark><name>{nm}</name><description>{desc}</description>'
                f'<Point><coordinates>{p["lon"]},{p["lat"]},0</coordinates></Point></Placemark>'
            )
        kml_parts.append('    </Folder>')
    kml_parts.extend(['  </Document>', '</kml>'])
    with open(KML_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(kml_parts))

    # 4. Sync counts & cut-off date in index.html
    html = open(INDEX_HTML, encoding="utf-8").read()
    html = re.sub(
        r"Extraído del Periódico Oficial del Estado \([^)]*\)",
        f"Extraído del Periódico Oficial del Estado (Sept–{mes_corto.capitalize()} {cutoff_date.year} · Corte: {corte_corto})",
        html,
    )
    html = re.sub(
        r'(data-sec="sec1">)1\. Ags: Futuras y No Compradas \(\d+\)',
        rf'\g<1>1. Ags: Futuras y No Compradas ({len(sec1_sorted)})',
        html,
    )
    html = re.sub(
        r'(data-sec="sec3">)2\. Ags: Recientes [^<]+\(\d+\)',
        rf'\g<1>2. Ags: Recientes Nov–{mes_corto.capitalize()} {cutoff_date.year} ({len(sec3_sorted)})',
        html,
    )
    html = re.sub(
        r'(data-sec="sec2">)3\. Otros Estados \(\d+\)',
        rf'\g<1>3. Otros Estados ({len(sec2_sorted)})',
        html,
    )
    html = re.sub(
        r'(data-sec="all">)Todas \(\d+\)',
        rf'\g<1>Todas ({len(all_props)})',
        html,
    )
    html = re.sub(r'(<span id="mapCounter">)\d+ pines', rf'\g<1>{len(sec1_sorted)} pines', html)
    html = re.sub(
        r'(<span id="resultSummary">Mostrando <strong>)\d+(</strong> inmuebles)',
        rf'\g<1>{len(sec1_sorted)}\g<2>',
        html,
    )
    with open(INDEX_HTML, "w", encoding="utf-8") as f:
        f.write(html)

    # 5. Sync counts & dates in README.md
    readme = open(README_MD, encoding="utf-8").read()
    readme = re.sub(
        r"corte al [^)]+\)",
        f"corte al {corte_largo})",
        readme,
    )
    readme = re.sub(
        r"`periodicos/`: \d+ ejemplares originales en PDF del Periódico Oficial del Estado de Aguascalientes \(del 31 de agosto al [^)]+\)",
        f"`periodicos/`: {pdf_count} ejemplares originales en PDF del Periódico Oficial del Estado de Aguascalientes (del 31 de agosto al {last_pdf_es})",
        readme,
    )
    readme = re.sub(
        r"archivo KML con los \d+ inmuebles",
        f"archivo KML con los {len(all_props)} inmuebles",
        readme,
    )
    with open(README_MD, "w", encoding="utf-8") as f:
        f.write(readme)

    print("Actualizados: data.js, CSV, KML, index.html y README.md.")


if __name__ == "__main__":
    main()
