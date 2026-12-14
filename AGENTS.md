# Instrucciones para Agentes — Actualización de Remates Judiciales (Aguascalientes)

Este documento contiene todo lo necesario para que cualquier agente de IA o desarrollador actualice periódicamente el repositorio `guidotorresmx/remates-aguascalientes` con las nuevas ediciones del **Periódico Oficial del Estado de Aguascalientes (POE)**.

- **Sitio en vivo (GitHub Pages):** https://www.guidotorres.mx/remates-aguascalientes/
- **Fuente oficial:** Periódico Oficial del Estado de Aguascalientes — **Edición Ordinaria, Segunda Sección (*Judiciales y Generales*)**, publicada cada lunes.

---

## Reglas obligatorias (NO romper)

1. **Columnas prohibidas en la tabla web y CSV:** NO agregar columnas de `Expediente / Juzgado` ni de `Institución / Acreedor` en `index.html` ni en `remates_todos_aguascalientes.csv`. (Esos datos permanecen únicamente dentro de los PDFs subrayados).
2. **Alcance amplio de inmuebles:** Incluir **casas, departamentos, terrenos urbanos, terrenos rústicos, parcelas ejidales y lotes industriales**, tanto de **remates bancarios** como **entre particulares** (divorcios, sucesiones, disolución de copropiedad, juntas laborales, tribunales agrarios).
3. **Qué EXCLUIR siempre:**
   - Meros **emplazamientos** de demanda hipotecaria (dicen *"se ordena emplazar..."* o *"en su caso se rematen"*, pero **no** tienen fecha de audiencia ni postura legal).
   - **Avisos notariales** de sucesión testamentaria (*"ofreciendo formular inventario y avalúo"*).
   - **Jurisdicción voluntaria / Ad-Perpetuam / Prescripción positiva** e **intestados**.
   - **Bienes muebles** (vehículos, maquinaria sin inmueble).
4. **Valuación original y descuento obligatorio:** Todo inmueble debe llevar `avaluo`, `avaluo_str`, `avaluo_nota` y `descuento_pct`.
5. **PDFs subrayados en 5 colores:** Cada PDF nuevo en `periodicos/` debe llevar subrayado pastel estrictamente sobre los edictos de remate (sin manchar avisos notariales ni edictos vecinos).
6. **Geocodificación verificada:** Nunca confiar ciegamente en el primer resultado de Nominatim. Verificar que cada coordenada caiga en el **municipio y fraccionamiento real** en Aguascalientes.
7. **Mantener `.nojekyll`** en la raíz del repositorio para que GitHub Pages sirva todos los archivos estáticos tal cual.

---

## Prerrequisitos

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

---

## Procedimiento paso a paso para cada actualización semanal

### Paso 1 — Consultar el API del POE y descargar nuevas ediciones

Ejecuta:
```bash
python scripts/fetch_poe.py
```

- Consulta `POST https://eservicios2.aguascalientes.gob.mx/PeriodicoOficial/Default.aspx/obtenerInformacion` con el payload completo (`fipub`, `ffpub`, `actualIndice`, `IdOrdenGobierno`, `IdDependencia`, `numero`, `IdEdicion`, `IdTipoPublicacion`, `NombreDocumento`, `IdTomo`, `IdSeccion`, `Contenido`, `indiceActual`).
- Filtra únicamente `Edicion == "ORDINARIO"` y `Seccion` con `"SEGUNDA"`.
- Descarga cada edición nueva desde:
  `https://eservicios2.aguascalientes.gob.mx/PeriodicoOficial/Archivos/{IdPeriodico}.pdf`
  con el nombre exacto:
  `periodicos/POE_YYYY-MM-DD_NumNN_Sec2_IDXXXXX.pdf`
  (y guarda copia limpia sin subrayar en `scripts/.work/raw_pdfs/`).
- Escanea todas las páginas del PDF con búsqueda **estricta** (`ALMONEDA|POSTURA LEGAL|REMÁTESE|SE REMATARÁ|SUBASTA PÚBLICA|AUDIENCIA DE REMATE`) y **amplia** (`remat|subast|postor|avalúo|almoneda`), además de detectar páginas con poco texto (escaneadas), y guarda el texto extraído en `scripts/.work/hits_NumNN_IDXXXXX.txt`.

> Si `fetch_poe.py` reporta que no hay nuevas ediciones, igualmente puedes ejecutar `python scripts/rebuild_outputs.py --cutoff YYYY-MM-DD` si pasaron fechas de subasta y quieres mover las 1ª almonedas recién vencidas de `sec1` a `sec3`.

---

### Paso 2 — Leer los edictos extraídos y detectar duplicados o reprogramaciones

Revisa **todas** las páginas con coincidencia estricta en `scripts/.work/hits_NumNN_IDXXXXX.txt` (y verifica brevemente las páginas amplias y las páginas adyacentes por si algún edicto continúa en la siguiente página).

Para cada edicto de remate inmobiliario genuino:
1. **Revisa duplicados o promociones contra `data.js`:**
   - Si el inmueble ya existía en `sec3` (1ª almoneda pasada) o `sec1` y ahora sale en **2ª/3ª almoneda** o **reprogramado**:
     - **Elimina** la entrada vieja de `sec3` (o actualízala en `sec1`).
     - Promueve el inmueble a `sec1` con `st: "remanente"`, guardando el PDF/página anterior en `poe_prev` y `poe_prev_pag`.
2. **Calcula `avaluo` (valuación original) y `descuento_pct` según la redacción exacta del edicto:**
   - **Avalúo explícito en el texto:** úsalo directo (`avaluo_nota: "Explícito (avalúo)"` o `"Explícito (pericial)"`).
   - **1ª Almoneda (2/3 del avalúo — CPC Ags):** `avaluo = postura * 1.5`, `descuento_pct = 33.3`, `avaluo_nota = "Calculado (base 2/3)"`.
   - **2ª o 3ª Almoneda (CPC Ags Art. 496: 2/3 con rebaja del 10% = 60% del avalúo):** `avaluo = postura / 0.60`, `descuento_pct = 40.0`, `avaluo_nota = "Calculado (2/3 -10%)"`.
   - **División de cosa común (Art. 953 CC Ags) o venta de albacea al 100%:** `avaluo = postura`, `descuento_pct = 0.0`, `avaluo_nota = "Explícito (100% avalúo)"` o `"Explícito (valor albacea)"`.
   - **Juntas Laborales (LFT Art. 970):** rebajas del 20% por almoneda sobre la postura de 1ª almoneda (2/3 del pericial); usar el valor pericial explícito del edicto.

---

### Paso 3 — Geocodificar y verificar cada dirección nueva

Geocodifica con Nominatim (`https://nominatim.openstreetmap.org/search`) y **valida** cada resultado:
- Verifica que `lat` esté entre `21.60` y `22.50` y `lon` entre `-102.90` y `-101.80` para inmuebles en Aguascalientes.
- **Trampas conocidas en Aguascalientes (verificar CP y colonia siempre):**
  - *Fracc. Parras* está en Aguascalientes capital (`~21.911, -102.279`), NO en San Francisco de los Romo.
  - *Real de Haciendas* está al oriente de la capital (CP 20196, `~21.890, -102.236`), NO en *Paseo de las Haciendas* (Jesús María).
  - *Fracc. Villalta* (incl. *Privada Villa Plata*, *Villa Hermosa*) está al sureste de la capital (CP 20299, `~21.854, -102.243`), NO en *Calzada Villa Plata* (Jesús María).
  - *Fracc. Gómez Portugal* (*Cruz del Sur*) está en `~21.872, -102.266`, NO en *Jesús Gómez Portugal (Margaritas)* (Jesús María).
  - Si hay dos inmuebles en la misma calle/fraccionamiento, separa ligeramente las coordenadas (~`0.0003°`) para que ambos pines sean seleccionables en el mapa.
- Genera el link de Google Maps como:
  `https://www.google.com/maps/search/?api=1&query=<direccion_url_encoded>`

---

### Paso 4 — Agregar las entradas nuevas a `data.js`

Cada objeto dentro del arreglo `window.REMATES_DATA = [...]` en `data.js` debe respetar este esquema exacto:

```json
{
  "id": 1,
  "sec": "sec1",
  "cat": "casa",
  "st": "futura",
  "tipo": "Casa habitación",
  "estatus": "Futura — 1ª Alm.",
  "fecha": "15/02/2027 09:00",
  "fecha_iso": "2027-02-15T09:00",
  "short": "$423K",
  "precio_str": "$423,240",
  "precio": 423240.0,
  "sup": "120.00 m²",
  "fiscal": "Fiscal: $8,083.00",
  "dir": "Calle ..., Fracc. ..., Aguascalientes, Ags.",
  "lat": 21.8543,
  "lon": -102.24295,
  "maps": "https://www.google.com/maps/search/?api=1&query=...",
  "pdf": "POE_2026-12-07_Num49_Sec2_ID10978.pdf",
  "pag": "11",
  "first_pag": "11",
  "poe_url": "https://eservicios2.aguascalientes.gob.mx/PeriodicoOficial/Archivos/10978.pdf#page=11",
  "poe_prev": "",
  "poe_prev_pag": "",
  "avaluo": 634860.0,
  "avaluo_str": "$634,860",
  "avaluo_nota": "Calculado (base 2/3)",
  "descuento_pct": 33.3,
  "acreedor_tipo": "familiar",
  "acreedor_lbl": "Familiar / Sucesión",
  "riesgo_pago": "medio",
  "hipoteca_alerta": "Sin dato de adeudo fiscal en el edicto (verificar en municipio/IRCEA)",
  "folio_real": "",
  "garantia_str": "Garantía 20%: $84,648",
  "notas_utiles": ""
}
```

Valores permitidos:
- `riesgo_pago` (alerta visual de posibles pagos grandes pendientes):
  - `"alto"` — Hipoteca adicional reportada (INFONAVIT/FOVISSSTE), acreedores diversos hipotecarios/particulares, embargo preventivo, predial > \$30,000 MXN, o juicio laboral/agrario (que omite gravámenes en el edicto).
  - `"medio"` — Condominio/coto privado (posibles cuotas atrasadas), predial \$10,000–\$30,000, predial a cargo del comprador aparte, o sin dato fiscal en el edicto.
  - `"bajo"` — Sin hipotecas extra reportadas y predial bajo (< \$10,000) o nulo (la hipoteca del propio juicio bancario se cancela conforme al Art. 502 CPC Ags).
- `folio_real`, `garantia_str`, `hipoteca_alerta`, `notas_utiles` — Metadatos prácticos extraídos del PDF (Folio Real para pedir CLG en IRCEA, depósito de garantía 20% civil / 10% laboral / 10% avalúo BIDE, alertas de condominio, copropiedad o quién cubre el predial).
- `acreedor_tipo` (colorea los marcadores del mapa sin agregar columna de acreedor a la tabla):
  - `"banco"` (`"Banco"`) — Bancos y fideicomisos bancarios (Banorte, BBVA, Scotiabank, Afirme, ABC Capital, SIFIA, etc.).
  - `"sofom"` (`"SOFOM / Cesión"`) — SOFOMes, financieras y cesionarios de cartera bancaria/litigiosa.
  - `"particular"` (`"Particular"`) — Remates civiles/hipotecarios entre particulares y disolución de copropiedad.
  - `"familiar"` (`"Familiar / Sucesión"`) — Divorcios y sucesiones en juzgados familiares.
  - `"laboral"` (`"Laboral / Agrario"`) — Juntas Locales de Conciliación y Arbitraje y Tribunal Unitario Agrario.
- `sec`:
  - `"sec1"` — Inmuebles en Aguascalientes con subasta futura (`>= fecha de corte`) o confirmados no comprados (2ª/3ª almoneda o reprogramados).
  - `"sec3"` — Inmuebles en Aguascalientes con 1ª almoneda recién pasada (~últimos 30–35 días) pendientes de verificar si quedaron desiertos.
  - `"sec2"` — Inmuebles publicados en el POE de Aguascalientes pero ubicados físicamente en otros estados.
- `cat`: `"casa"` (casas/deptos/lotes urbanos residenciales), `"rustico"` (terrenos rústicos/parcelas ejidales), `"industrial"` (lotes/naves industriales).
- `st`: `"futura"`, `"remanente"` (2ª/3ª almoneda o reprogramada), `"reciente"` (1ª almoneda pasada en seguimiento).
- `short`: etiqueta corta para el pin del mapa (`"$423K"`, `"$1.12M"`, `"$415K*"` si hay nota especial).

---

### Paso 5 — Subrayar el PDF nuevo en 5 colores y verificar visualmente

```bash
python scripts/highlight_pdf.py periodicos/POE_YYYY-MM-DD_NumNN_Sec2_IDXXXXX.pdf --preview
```

- Lee automáticamente las páginas referenciadas en `data.js` (o puedes pasar `--pages 2,3,8,11`).
- Aplica la paleta de 5 colores (Lavanda: juzgado/expediente; Amarillo: fecha/almoneda; Azul: dirección/superficie; Verde: postura/avalúo; Coral: adeudos/acreedores) aislando cada edicto por su número de control `(NNN)` para evitar sangrado sobre avisos vecinos.
- **Inspección visual obligatoria:** abre los PNG generados en `scripts/.work/previews/` y verifica que no falte ningún dato importante ni haya subrayado fuera del edicto de remate.

---

### Paso 6 — Validar, actualizar fechas de corte y regenerar todos los archivos

```bash
python scripts/rebuild_outputs.py --cutoff YYYY-MM-DD
```

Este script hace todo automáticamente:
1. Mueve de `sec1` → `sec3` las 1ª almonedas con `fecha_iso < YYYY-MM-DDT00:00` y actualiza el texto de las 2ª/3ª almonedas pasadas a `"No comprada → 2ª Alm. (pasada)"`.
2. Valida todos los campos obligatorios, rangos de coordenadas de Aguascalientes y existencia de cada PDF en `periodicos/`.
3. Ordena cronológicamente y renumera `id` (`1..N`).
4. Reescribe `data.js`, `remates_todos_aguascalientes.csv` y `remates_aguascalientes.kml`.
5. Sincroniza los contadores de pestañas y la fecha de corte en `index.html` y `README.md`.

---

### Paso 7 — Commit, push y verificación de GitHub Pages

```bash
git status -s
git add periodicos/ data.js index.html README.md remates_todos_aguascalientes.csv remates_aguascalientes.kml
git commit -m "Actualización semanal (DD mes YYYY): POE Num. NN (+X nuevos, corte DD mes)"
git push origin main
```

Verifica que GitHub Pages termine de compilar sin errores (`"status": "built"`, `"error": {"message": null}`):
```bash
gh api repos/guidotorresmx/remates-aguascalientes/pages/builds/latest
```

---

## Cómo verificar el estatus en vivo de un expediente (Listas de Acuerdos)

Cuando el usuario pregunte qué pasó con una subasta pasada (si se vendió, quedó desierta o se reprogramó) y no exista aún un nuevo edicto en el POE, consulta el portal público del **Poder Judicial del Estado de Aguascalientes** (sin login ni CAPTCHA):

- **Consulta por expediente:** `http://serviciosweb.poderjudicialags.gob.mx/Majat/Acuerdos/HistorialDeAcuerdos`
- **Lista de Acuerdos diaria:** `http://serviciosweb.poderjudicialags.gob.mx/Majat/Acuerdos/ListaDeAcuerdos`

Filtros: `Área` (ej. `JUZGADO TERCERO CIVIL`), `Materia` (`CIVIL` o `FAMILIAR`), `Tipo de documento` (`EXPEDIENTE`), `Consecutivo` (`NNNN/AAAA` extraído del PDF del edicto). *(Nota: no usar `Consulta Autos y Resoluciones` porque requiere inicio de sesión; los remates laborales/agrarios/foráneos se consultan en su tribunal respectivo).*
