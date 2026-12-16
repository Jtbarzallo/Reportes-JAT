# MEJORAS: Reporte JAT
Lista interna: revisarla antes de cada cambio y agregar aquí cada mejora nueva.
Regla fija: todo tiene respaldo. Ninguna mejora debe dañar lo que ya funciona.

## Hecho en v1.0.0 (15 dic 2026)
- [x] Reporte con guía, peso y bultos que se llenan como en Excel (Enter baja a la siguiente)
- [x] Botón "JAT Facturas" para OneView, y copiar y pegar. No duplica, avisa las saltadas, otras series van a Ventas online
- [x] Elegir la dirección entre las del cliente; varias guías en una factura; enlazar series
- [x] Aviso si la guía es de otro transporte
- [x] Historial de quién cambió qué, con deshacer
- [x] Si dos personas cambian el mismo dato, avisa en vez de pisar
- [x] Sacar Excel con las mismas hojas
- [x] Excel en línea en doble vía: el mismo Excel compartido por OneDrive se mantiene igual al programa, con el mismo enlace

Pedido de Jorge: "el Excel estaba en línea y lo revisan los compañeros de ventas"; "que mantengas el enlace" y "que sea doble vía".
Lluvia de ideas: un archivo aparte de solo lectura (se hizo y se reemplazó: cambiaba el enlace y era una sola vía); abrir el programa a internet (descartado: expone los datos); manejar el Excel de escritorio por dentro (descartado: frágil y obliga a tenerlo abierto); comparar el archivo contra una foto de lo último igual (elegido).

Lo que hacía lento al Excel: recalculaba todas las fórmulas en cada cambio. Ahora solo se recalcula la línea que cambió.

## v1.1.0 (15 dic 2026)
- [x] Imprimir el reporte en papel, con los filtros puestos y muchas líneas por hoja

- [x] Guías PDF: coteja la carpeta de OneDrive con las facturas después de traer las de OneView. Pone las que faltan (con su visto bueno), avisa las distintas, las ilegibles y las guías sin PDF

Lluvia de ideas (guías): escribirlas solas sin preguntar (descartado por ahora: un PDF mal nombrado pondría una guía equivocada); leer también peso y bultos (falta una muestra de cada transporte); leer fotos con OCR (pesado, se verá si hay muchas ilegibles); leer toda la carpeta siempre (lento: se leen los últimos 45 días y cada PDF una sola vez).

## Siguiente: sacar las facturas de OneView solo (pedido de Jorge, 15 dic 2026)
- [ ] Cada cierto tiempo, con su sesión iniciada en la PC, leer la lista y traer las facturas nuevas
- [ ] Abrir cada factura nueva por Imprimir y guardar los datos del cliente (RUC, dirección, teléfono, correo). NO quiere productos ni PDF
- Antes de programar: muestra real de la lista de facturas y de una factura impresa
- Lo aprendido con los egresos (JAT_Control_Suite_Movil/MEJORAS.md): no abrir la lista ni Imprimir por dirección directa ("Session Expired"); llegar por el menú; Imprimir muestra "Procesando" y abre una ventana nueva; poner fechas antes de buscar

## Ideas para después
- [ ] Leer peso y bultos de las guías PDF (hacen falta muestras)
- [ ] "Vendido hasta la fecha" calculado solo
- [ ] Unir clientes repetidos
- [ ] Reporte por transporte y mes
- [ ] Usarlo desde la casa
- [ ] Recibir series desde JAT Control Suite
- [ ] Crear columnas nuevas desde la pantalla
