# Remates Judiciales · Aguascalientes (POE 2026)

Sitio web estático con mapa interactivo (marcadores de precio) y tabla sincronizada de inmuebles en remate publicados en la **Segunda Sección (*Judiciales y Generales*)** del **Periódico Oficial del Estado de Aguascalientes** (septiembre–diciembre 2026; corte al 14 de diciembre de 2026).

## Sitio en vivo
- **GitHub Pages:** https://www.guidotorres.mx/remates-aguascalientes/

## Contenido del repositorio
- `index.html` y `data.js`: sitio estático con mapa Leaflet (Calles OSM / Satélite) y tabla bidireccionalmente sincronizados (al seleccionar o pasar el cursor en el mapa o en la tabla se resalta y enfoca la contraparte), columna de **Valuación Original** con porcentaje de descuento respecto a la postura legal, pestañas por sección, búsqueda, filtros y enlaces directos a Google Maps y al PDF fuente.
- `periodicos/`: 15 ejemplares originales en PDF del Periódico Oficial del Estado de Aguascalientes (del 31 de agosto al 14 de diciembre de 2026), subrayados por código de colores sobre cada edicto de remate (lila: juzgado/expediente; amarillo: fecha/almoneda; azul: dirección/superficie; verde: postura/avalúo; coral: adeudos fiscales y acreedores).
- `remates_todos_aguascalientes.csv`: tabla completa (incluyendo valuación original y porcentaje de descuento) en formato CSV compatible con Excel.
- `remates_aguascalientes.kml`: archivo KML con los 56 inmuebles organizados en 3 carpetas para importar en Google My Maps o Google Earth.
- `AGENTS.md` y `scripts/`: guía operativa completa y scripts reutilizables (`fetch_poe.py`, `highlight_pdf.py`, `rebuild_outputs.py`) para que cualquier agente o desarrollador actualice el sitio con las nuevas ediciones del POE.

## Guía resumida para participar (CPC Aguascalientes)
1. **Revisión previa:** verifica el PDF del edicto, visita el inmueble por fuera y consulta en el juzgado el certificado de gravámenes, adeudos fiscales y estado de ocupación.
2. **Depósito de garantía (Art. 485 CPC Ags):** deposita el **20% de la postura legal** a disposición del juzgado *(en juicios laborales: 10% de postura; en exhortos CDMX/federales: 10% del avalúo vía BIDE del Banco del Bienestar)*.
3. **Escrito de postura (Art. 487 CPC Ags):** presenta generales del postor, precio ofrecido (igual o mayor a la postura legal), forma de pago, sumisión al juez y constancia original del depósito.
4. **Audiencia de remate:** asiste puntual con identificación oficial; tras 30 min se califican posturas y se abren pujas de viva voz. Si no ganas, tu depósito se devuelve al concluir la audiencia.
5. **Si ganas la subasta (Arts. 494–495 CPC Ags):**
   - Consigna el **remanente del precio (80% + pujas)** dentro de los **10 días hábiles** posteriores a la aprobación judicial (si no consignas a tiempo, pierdes la venta y el depósito).
   - Cubre/verifica adeudos fiscales y cancelación de gravámenes anteriores.
   - El juez requiere al deudor para firmar la escritura pública ante el notario que designes en **3 días**; en caso de negativa, el juez firma en rebeldía.
   - Tramita la entrega material y jurídica de la posesión (o lanzamiento judicial si está ocupado).

## Cómo checar el estatus actual de una casa en el juzgado
El Periódico Oficial no publica el resultado de las subastas, pero puedes verificar gratis y **sin registro** qué pasó con cualquier expediente civil o familiar en el portal público del **Poder Judicial de Aguascalientes**:
1. Abre el PDF subrayado del inmueble y copia el **Juzgado** y el **número de expediente** (resaltados en lila).
2. Entra a **Consulta por expediente (MAJAT):** http://serviciosweb.poderjudicialags.gob.mx/Majat/Acuerdos/HistorialDeAcuerdos (o a las listas diarias en http://serviciosweb.poderjudicialags.gob.mx/Majat/Acuerdos/ListaDeAcuerdos).
3. Selecciona **Área** (juzgado), **Materia** (`CIVIL` o `FAMILIAR`), **Tipo de documento** (`EXPEDIENTE`) y escribe el número en **Consecutivo** (ej. `1182/2022`).
4. Revisa los acuerdos a partir de la fecha de subasta:
   - *"NO ES POSIBLE REMATAR" / "NO SE ENCUENTRA DEBIDAMENTE PREPARADA" / "SE DIFIERE" / "SE DECLARA DESIERTA"* → **No se vendió**, pendiente nueva fecha.
   - *"SE SEÑALAN LAS ... PARA SEGUNDA/TERCERA ALMONEDA"* → **Nueva fecha ya fijada** (a menudo aparece aquí antes que en el POE).
   - *"SE APRUEBA EL REMATE" / "SE ADJUDICA"* → **Ya fue comprada/adjudicada**.
