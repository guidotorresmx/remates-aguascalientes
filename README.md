# Remates Judiciales · Aguascalientes (POE 2026)

Sitio web estático con mapa interactivo (marcadores de precio) y tabla sincronizada de inmuebles en remate publicados en la **Segunda Sección (*Judiciales y Generales*)** del **Periódico Oficial del Estado de Aguascalientes** (septiembre–noviembre 2026; corte al 29 de noviembre de 2026).

## Sitio en vivo
- **GitHub Pages:** https://www.guidotorres.mx/remates-aguascalientes/

## Contenido del repositorio
- `index.html` y `data.js`: sitio estático con mapa Leaflet (Calles OSM / Satélite) y tabla bidireccionalmente sincronizados (al seleccionar o pasar el cursor en el mapa o en la tabla se resalta y enfoca la contraparte), columna de **Valuación Original** con porcentaje de descuento respecto a la postura legal, pestañas por sección, búsqueda, filtros y enlaces directos a Google Maps y al PDF fuente.
- `periodicos/`: 12 ejemplares originales en PDF del Periódico Oficial del Estado de Aguascalientes (del 31 de agosto al 23 de noviembre de 2026).
- `remates_todos_aguascalientes.csv`: tabla completa (incluyendo valuación original y porcentaje de descuento) en formato CSV compatible con Excel.
- `remates_aguascalientes.kml`: archivo KML con los 45 inmuebles organizados en 3 carpetas para importar en Google My Maps o Google Earth.
