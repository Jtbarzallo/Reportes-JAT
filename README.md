# Reporte JAT
Programa de Windows que reemplaza al Excel del reporte de facturación de bodega: facturas, guías, alertas, clientes, series Yamaha, ventas online y servicio técnico.

- Descarga: pestaña **Releases** → `ReporteJAT.exe`
- Una computadora lo tiene encendido y guarda los datos; las demás, en la misma red, entran con el navegador, nombre y clave.
- **Navegador JAT** (`navegador/`, C# + WebView2): viene dentro del programa. Solo abre Reporte JAT, OneView, LAAR, Servientrega, WhatsApp y el Excel en línea, con los botones JAT Facturas, JAT Guía y JAT WhatsApp.
- Los datos quedan solo en esa computadora. Aquí no hay datos de clientes: nunca subir el Excel ni la base.
- Pruebas (con datos inventados): `python pruebas/probar.py` y `python pruebas/mensajes.py`. Las del navegador (`pruebas/navegador.py`) corren solas en GitHub Actions.
- Para agregar una columna o una sección: `reporte_jat/modulos.py`

**JanOceans** · JAT – Jorge Andrés Toledo · Cuenca, Ecuador · diciembre 2026
