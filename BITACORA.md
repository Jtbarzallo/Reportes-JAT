# BITÁCORA: Reporte JAT

> 📌 **Regla fija de Jorge (24 dic 2026), para todas las aplicaciones:** estar siempre a la vanguardia.
> En cada cambio: hacer lluvia de ideas, buscar mejoras en cualquier aspecto (no solo las que pide Jorge), avisarle y proponerle innovaciones. Lo propuesto se anota en la lista de mejoras y lo hecho, aquí.

## 30 dic 2026: v1.25.0, lee la factura en OneView y cuida la hoja de clientes
- Jorge pidió: buscar cualquier factura en OneView por su número; corregir el celular del cliente o agregar uno más; llenar CLIENTES UNIFICADOS con clientes nuevos y direcciones nuevas; si va a otra persona, no guardarla en la ficha pero sí aclararlo en Observaciones; y poder anotar NO ENVIAR FACTURA.
- El Navegador JAT pide por dentro (sin mover la pestaña) ListaFacturas.do con el número y baja el Ride (`buscaRide` en app.js, `TraerRide` en Ventana.cs). Si la sesión está en Inventarios cambia a ADMINISTRADOR COMERCIAL y después regresa. Si hay algo a medio hacer en OneView, no cambia de grupo. Solo usa Buscar, Seleccionar y Ride.
- `fichas.py`: celular (mal escrito se corrige; otro bueno se agrega y va primero), valor de lo devuelto (con IVA y hacia arriba), direcciones nuevas y observaciones. Lo que una persona deshizo no se repite.
- Con la lista de cada 5 minutos se leen solas hasta 3 facturas de clientes que faltan en la hoja o tienen la ficha incompleta. Lo leído queda en la tabla `rides`, dentro del mismo respaldo.
- Si algo no se entiende, avisa y ofrece bajar la página para corregir con datos.
- Falta ver en el OneView real: la ventana de Cambiar grupo por dentro (se imitó con la foto) y que el Ride baje directo.

## 30 dic 2026: v1.24.2, busca el celular y muestra el que está mal escrito
- El celular salía vacío aunque estaba en el Excel y en las guías anteriores: tenía 11 cifras y el programa descartaba en silencio los que no son de 10.
- Ahora `lugar.celular()` lo busca en la ficha, en Ventas online y en las últimas 15 guías del cliente. Si encuentra uno bueno, lo usa. Si solo hay uno largo, lo pone tal cual y avisa de dónde salió; no adivina qué cifra sobra.
- Si la persona lo corrige, el bueno reemplaza al malo en la ficha del cliente. Vale en Devolver a cliente y en Hacer guías.

## 30 dic 2026: v1.24.1, cliente y transportista quedan escogidos de verdad
- Jorge, con foto del OneView real: "no se selecciona cliente y transporte" ("Debe seleccionar un transportista"). El nombre quedaba escrito, sin escoger.
- Causa: OneView escoge con el evento change de la casilla. El programa solo lo mandaba si la página no había cambiado, y el aviso para lectores de pantalla de jQuery UI la cambiaba. Se reprodujo antes de corregir.
- Ahora `confirmar()` lo intenta de tres formas y `escogido()` mira el código oculto (fld17b/fld53b, fld50b/fld52b) o los datos debajo. Solo dice "Guía llena" si los dos quedaron escogidos.
- Si no lo logra, lo dice y ofrece bajar la página con el detalle de lo intentado, para corregir con datos y no a ciegas.

## 30 dic 2026: v1.24.0, la guía Tecnodigi se llena sola en OneView
- Jorge mandó la lista y la guía nueva vacía (HTML). Casillas: fld18b destinatario y fld29b transportista (buscan desde 5 letras), fld16b/fld15b fechas, fld33b placa, fld12b motivo, fld5b ruta (no obligatoria: queda vacía).
- `llenaGRM()` en app.js arma el código; el Navegador JAT lo pone en la página cuando está en GuiaRemision.do. Destinatario por RUC, cédula o nombre; si hay varios parecidos no escoge.
- Placa, transportista, motivo y días de viaje no los sabíamos: los aprende de la primera guía ("Ya está, recordar"), uno por transporte. Ajuste `grm_fijos`.
- Nunca toca Guardar. Al escoger, OneView refresca y puede borrar lo escrito: lo demás va al final y se comprueba tres veces.
- Los productos salen después de Guardar y esa parte no se conoce: muestra la lista, copia los códigos y baja la página (sin la llave de sesión) para programarla.
- OneView solo puede dejar por el puente el número GRM y lo aprendido; no recibe datos.
- El vigía de facturas no mueve la pestaña mientras hay una guía de remisión abierta.
- Probado con la página real que mandó, con jQuery UI 1.9.2 y búsquedas imitadas. Falta el OneView real.
- Respaldo: `grm_fijos` va en la misma base.

## 30 dic 2026: v1.23.1, abrir directo la lista de guías Tecnodigi
- Jorge mandó los enlaces de OneView: lista `Inventario/ListaGuiasRemision.do` y guía nueva `Inventario/GuiaRemision.do` (casillas fld3b, fld4b, fld8b…). Los demás datos del enlace (orig, cbck, nav) son de su sesión: no se guardan.
- El botón del paso 2 abre la lista. No se pudo mirar la página desde fuera (acceso denegado, 403): para llenarla sola falta el archivo de la página vacía.

## 30 dic 2026: v1.23.0, la carta igual al modelo de Jorge
- Jorge mandó HAT_OCEANS_V1_5 ("Ya tenemos el modelo"). Se comparó la misma devolución de su ejemplo en los dos lados: mismas medidas, letra, firma y etiqueta.
- Vuelve la imagen de la etiqueta (`etiqueta.py`, pypdfium2): mismo recorte de su HTML. Se saca sola del PDF de OneDrive, comprobando el número; si no está, se elige a mano. Funciona sin internet (su HTML lo necesitaba).
- Se quitó la línea de la GRM y el cuadro de datos, que su modelo no lleva. Línea BODEGA solo si el Excel la trae; REVISADO POR sin la fecha.
- La fecha es la del día en que se hace. Su HTML ponía la de ingreso: se le avisó.
- Con varios productos se aprieta para que quepa en una hoja.
- Respaldo: la imagen queda en la misma base (columna `etiqueta`).
- El armado de Windows comprueba que el lector de etiquetas vaya dentro del programa.

## 30 dic 2026: v1.22.0, devolver a cliente
- Jorge: "Quiero automatizar la devolución de mercadería a clientes. Que genere la carta de constancia, la guía Tecnodigi y la guía Servientrega".
- `devoluciones.py` lee su Excel DEVOLUCIONES CLIENTES (nunca escribe). Pendiente = solución CAMBIO, REEMPLAZO o devolver al cliente, sin guía de salida en DOCUMENTO SOLUCION o BODEGA, de los últimos 120 días. No cuenta NCC, REP, EGR, ING ni "enviado desde local". Lo demás se encuentra con el buscador.
- Un envío = mismo cliente, misma guía de ingreso y mismo día. Se puede quitar un producto antes de hacer la guía.
- Guía Servientrega: usa el mismo camino de Hacer guías (`crear_guia`, tabla `devoluciones`). No crea filas en Ventas online ni toca la guía de la factura original.
- La dirección sale de la factura original, comparada con el Excel y las guías anteriores. Queda guardada la que se usó (`datos.destino`), para que la carta diga lo mismo que la guía.
- Guía Tecnodigi (GRM): es un documento electrónico del SRI y se hace en OneView. Aquí salen los datos para copiar y se guarda el número. Falta ver esa pantalla para llenarla sola.
- Carta: el formato de JAT Control Suite (HAT OCÉANO v1.5), con el número GRM y un cuadro con los datos de la guía en vez de la foto. Con varios productos repite el detalle.
- Respaldo: tabla `devoluciones` en la misma base, con sus copias.
- Probado con el Excel real (983 filas, unos 4 s la primera lectura; después solo si cambia). Falta la página real de Servientrega con una devolución.

## 30 dic 2026: v1.21.0, chats por leer y ver la guía
- Jorge aprobó las dos ideas ("Hazlo. Me parece buena idea").
- Chats: `lectorSolo` manda también la hora y el último mensaje que se ven en la lista. `Notas.por_leer()` compara con lo que había al leer cada chat (`wa_filas`). Solo mensajes de hoy o de ayer; si lo último lo escribió Jorge o es una llamada, no avisa. Sin abrir ningún chat.
- "No es de facturas" (`wa_no`): ese chat ni se avisa ni se lee. Se devuelve en Otras cosas › WhatsApp.
- Con WhatsApp cerrado más de 10 minutos no dice nada: la lista estaría vieja.
- PDF: `Guias.pdf()` exige que adentro diga el mismo número de guía. Se muestra dentro del programa, con Cerrar o Esc.
- Respaldo: los ajustes nuevos van en la misma base, con sus copias.
- Límite: solo conoce los chats que se han visto en la lista; si hay muchos, hay que bajar una vez hasta el final.

## 30 dic 2026: v1.20.0, buscador en vez de la hoja del Reporte
- Jorge: "es innecesario tener una hoja de reporte, porque está en Excel en línea; tal vez sería mejor un buscador". Y: "el programa tiene que llenar la tabla basándose en WhatsApp y en las guías; solo avisar si hay inconsistencia en los dos últimos días". Y: las indicaciones están en TECNODIGI de WhatsApp; "el resto descarta".
- Fuera de la pantalla: Reporte de facturación y Llenar datos (unas 170 líneas menos). Los datos y las rutas internas siguen: los usan el Excel, las guías y el buscador.
- `App.buscar()`: Reporte y Ventas online, con lo que se ve en el Excel (`Sincronizador.ve`).
- `Notas.llenar_solo()`: WhatsApp llena casillas vacías de facturas sin guía. Solo mensajes que nombran la factura; con varias facturas juntas no pone bultos ni peso.
- La guía corrige lo que puso WhatsApp. Por eso eso no sube al Excel hasta leer la guía o hasta los dos días (`App.retenidas`). Las observaciones suben enseguida; antes no subían nunca.
- `avisos.py`: WhatsApp contra guía, Excel contra guía, solo factura con guía, y pedido sin guía de un día anterior. Dos últimos días con facturas, hasta 5 atrás por fines de semana. "Vale la guía" es lo único que escribe encima de un dato del Excel.
- Si un dato no entra en el Excel en tres intentos, ahora se avisa; antes se callaba.
- WhatsApp estaba parado desde el 16 dic porque solo llegaba por Alertas JAT. Ahora el Navegador JAT lee cada 30 s el chat abierto (`lectorSolo`). Los nombres se aprenden mirando la lista con TECNODIGI elegido. No abre chats: los marcaría como vistos. TECNODIGI es una lista de chats, no un solo grupo.
- Error encontrado en las pruebas: "Av. Quito 100 y Loja, Ciudad: Ambato" daba QUITO. Ahora vale la que lleva título, o la del final.
- Respaldo: avisos aceptados, chats y fecha de lectura van en la misma base, con sus copias; el Excel, con su copia diaria.
- Falta confirmar con el WhatsApp y el Excel reales: se probó con páginas imitadas.

## 15 dic 2026: v1.0.0
- Pedido de Jorge: "un programa que haga lo mismo que este Excel" (reporte de facturación de bodega). Decidió: reemplaza al Excel; se usa en su PC de la oficina y sus compañeros también llenan; las facturas entran desde la página de OneView; incluye Clientes, Series Yamaha, Ventas online y Servicio técnico; y "tiene que seguir en expansión".
- Python 3.12 + SQLite + navegador. `modulos.py` (mapa de secciones y columnas), `reglas.py` (fórmulas del Excel), `datos.py`, `excel.py`, `oneview.py`, `servidor.py`, `ventana.py`.
- Regla del Excel conservada: lo escrito a mano manda; lo vacío se calcula. Orden del transporte: SOLO FAC/DOC → GRM- (Tecnodigi) → clientes que siempre van por LAAR (se leen de la fórmula del Excel para no publicar su nombre) → sin peso vacío → más de 10.4 kg LAAR, si no Servientrega.
- Comparado con el Excel real, línea por línea (6004). Diferencias explicadas:
  - Saldo vacío en 1171 líneas del Excel y uno guardado como fecha: el programa sí lo muestra.
  - 3 facturas sin todas sus series en el Excel porque la fórmula no llegaba a las últimas filas.
  - Transporte vacío en 1418 líneas viejas con peso: el programa lo calcula.
  - "CLIENTE CON N DIRECCIONES" era una lista fija de 48 clientes; ahora se calcula con los clientes actuales.
  - Nombres de transporte unificados: LAAR → LAAR COURIER, Servientrega → SERVIENTREGA.
  - Datos en la columna equivocada (236) quedan en "Datos sin ubicar".
- La fecha del reporte es la de la guía: se pone sola al escribir la guía.
- Respaldo: base en %LOCALAPPDATA%\ReporteJAT; copias en Documentos\Reporte JAT\Respaldos (una por día, 60 días, y la última de cada mes) y un Excel completo. Si la base se daña o se borra, se recupera sola del último respaldo.
- Error encontrado en las pruebas y corregido: al escribir rápido peso y bultos se perdía lo de la segunda casilla.
- Seguridad: la PC principal entra directo; las demás con nombre y clave; opción "solo ver"; nadie más que la PC principal toca ajustes, respaldos ni trae el Excel.
- Falta confirmar: el botón JAT Facturas con el OneView real (probado con una página imitada).
- Agregado antes de publicar: Excel en línea en doble vía (`sinc.py`). Reglas: cambio en un solo lado pasa al otro; si los dos cambian la misma casilla queda el programa y lo del Excel se anota en Historial; borrar una fila en el Excel no la borra del programa; si falta mucho de golpe se detiene y pregunta. Espera 60 segundos sin movimiento y escribe dentro del mismo archivo. Lee las copias en conflicto que crea OneDrive.
- Al conectar se guarda el Excel original en Documentos\Reporte JAT\Excel original. El Excel compartido queda con valores, sin fórmulas, y sin las hojas de apoyo (Soporte Series, Alertas Clientes, DICCIONARIO FÓRMULAS).
- Cada hoja lleva una columna escondida "ID JAT": no borrarla.
- Falta confirmar con el OneDrive real: cómo ve el cambio alguien que tiene el Excel abierto en el navegador.
- Publicado v1.0.0 en GitHub (repositorio Reportes-JAT). En Windows: 162 pruebas bien, el .exe abre, responde y no deja abrir dos.

## 15 dic 2026: v1.1.0
- Imprimir el reporte en papel. Jorge avisó que el .exe sigue bloqueado al descargar en su PC; falta ver el mensaje exacto.
- Pidió que las facturas salgan solas de OneView usando su botón Imprimir, guardando los datos del cliente y lo de la lista.
- Cotejo de guías PDF (`guias.py`, pypdf): la factura sale del nombre del archivo; el número de guía, del texto (LC… o 9 números que empiezan en 7). Solo lee, nunca modifica los PDF. Probado con PDF inventados; faltan los reales.

## 16 dic 2026: v1.2.0
- Jorge mandó la captura de la lista de facturas, una factura Ride, una guía de LAAR y una de Servientrega. Los lectores se ajustaron a esos formatos y los resultados coinciden con su Excel.
- OneView tiene dos listas: Facturación (RUC y evento, sin valores; botones Ride e Imprimir) y Reporte diario de facturación (con valores). "A CREDITO" se guarda como CR.
- En el Ride el teléfono sale cortado: solo se guarda si está completo.
- Un Excel en línea conectado con una versión anterior recibe solo las columnas nuevas.
- Falta: extracción automática. Hay que ver OneView con sesión iniciada (menú, Ride, cambio de página).

## 16 dic 2026: v1.3.0
- Jorge ya abrió el programa en su PC. Pidió cotejar las que no tienen guía con la carpeta GUIAS SERVIENTREGA / AÑO 2026 de su OneDrive.
- Se probó con 2000 nombres reales y 42 PDF reales (solo lectura): número, peso y bultos iguales a su Excel en todos los LAAR comparados; Servientrega igual salvo redondeo y 3 donde el Excel dice 1 kg.

## 16 dic 2026: v1.3.1
- "No encuentro el programa": no estaba en Descargas ni Escritorio; los datos sí (%LOCALAPPDATA%\ReporteJAT). Ahora se copia a %LOCALAPPDATA%\Programs\ReporteJAT y crea los iconos.

## 16 dic 2026: v1.3.2
- "Trae las facturas, pero no las registra": el lector exigía el número de factura solo en su casilla. Se agregó un segundo lector tolerante. Falta confirmar con la página real.

## 16 dic 2026: v1.4.0
- "No funciona, debe funcionar igual que en Excel". Las facturas sí se registraban (6007 a 6011), pero el filtro "Enviadas hoy" escondía las que no tenían guía.
- Se rehízo el flujo como su hoja: pegar en Tabla facturas, ver saltos, llenar en Reporte de facturación. Se guarda directo, sin pantalla previa, salvo que no se entienda lo pegado.
- Falta confirmar el pegado con la página real de OneView en su PC.

## 16 dic 2026: v1.5.0
- "No puedo registrar las series de teclados". En la factura de papel anota la serie sin el 21 (YHZZ99032) y el programa exigía la serie completa; además la casilla del Reporte no dejaba escribir.
- Probado con una factura real de 7 teclados: las 7 series existen en su Excel, estaban libres y entran escribiéndolas como en el papel.

## 16 dic 2026: v1.6.0
- Crear guía: peso, bultos, contenido y tamaño en el programa; se llena LAAR y vuelve el número. LAAR divide el peso: en "Peso Kg" va el total.
- Se buscan las casillas por su título, no por su nombre interno, porque no se pudo ver la página por dentro (pide iniciar sesión). Probado en una copia con las mismas casillas.

## 16 dic 2026: v1.7.0
- Servientrega: Destinatarios.aspx (buscar o crear) e ImprimirGuiaA4.aspx (producto MERCANCIA INDUSTRIAL, contenido INSTRUMENTOS MUSICALES, piezas, valor, peso físico). El número sale en "Número de Guía asignado".
- El mensaje no dice de quién es: el favorito recuerda para qué documento llenó y qué número había antes, para no poner uno ajeno.
- Los egresos van en Ventas online, como en su hoja. Valor de la mercancía: se propone el total de la factura redondeado; se puede cambiar.
- Se probó en una copia, con recarga completa y sin recarga. Falta la página real.

## 16 dic 2026: v1.8.0, Navegador JAT
- Jorge pidió un navegador que trabaje solo con Reporte JAT y su entorno. Va en `navegador/`, se arma en GitHub y viaja dentro de ReporteJAT.exe.
- No se tocó el código que llena las guías. JAT Facturas entrega las filas directo a la pestaña del Reporte (`jatRegistrar`); JAT Guía usa el mismo puente de antes, escondido.
- Probado en Windows con páginas imitadas: registrar, no duplicar, imprimir en ventana nueva, bloquear páginas ajenas, guía de LAAR completa, apagar y encender Reporte JAT, diálogos. Servientrega y las páginas reales faltan.
- Las claves las guarda el motor de Edge en esta PC, solo si la persona acepta. El programa no las ve ni las copia al respaldo.

## 17 dic 2026: v1.9.0, pedidos de WhatsApp
- Jorge pidió que el navegador tenga WhatsApp y que identifique qué facturas van a tal dirección, cuántos bultos, si es solo factura, etc.
- `reporte_jat/mensajes.py` lee y propone; la persona revisa y guarda. Solo lee el chat abierto y solo cuando se toca el botón. No escribe ni envía nada en WhatsApp. Los mensajes no se guardan ni salen de la PC; lo guardado queda en el Reporte, con su respaldo de siempre.
- Las frases se armaron sin mensajes reales: falta afinarlas con los de sus vendedores, y probar con su WhatsApp real.

## 17 dic 2026: v1.9.1, Servientrega por cédula
- Jorge avisó que en Servientrega los clientes se registran con la cédula; con razón social y nombre no sirve. Cuando el cliente no tenía cédula guardada, el programa buscaba por razón social. Ya no.
- Cliente nuevo: se registra con la cédula (10 números); una empresa, con su RUC. Los registrados antes con RUC se encuentran con Buscar por RUC.
- Cuidado al programar: `favoritoGuia` viaja en una sola línea, así que adentro no se puede usar `//` para comentar; solo `/* */`. La prueba `pruebas/servientrega.py` lo detecta.
- Probado en una copia de la página. Falta la página real.

## 17 dic 2026: v1.9.2, botón Actualizaciones
- Jorge pidió el botón. Antes solo salía en la ventana pequeña, al encender y si había versión nueva: casi no se veía.
- El reemplazo del .exe esperaba 30 segundos; si el respaldo tardaba más, la actualización se perdía. Ahora espera hasta 5 minutos.
- En GitHub Actions se prueba de verdad en Windows: el programa baja la versión publicada, se cierra, se reemplaza y vuelve a abrir.

## 17 dic 2026: v1.9.3, cotejo automático
- Jorge: hay guías que no se registran en facturas que ya se fueron. Se revisó su base y los nombres de sus PDF, en solo lectura. Causas: el cotejo corría solo al tocar el botón; las ventas online con texto delante y los egresos no se buscaban; un 0 en la casilla contaba como guía; las distintas no salían en "Solo las facturas sin guía".
- Repetido con una copia de sus datos: 24 guías seguras y 2 distintas, más los egresos que antes se saltaban.
- Todo lo que pone solo queda en Historial como "Cotejo automático".

## 17 dic 2026: v1.10.0, fila por imprimir
- Jorge se pierde entre las impresas y las que faltan. `impresion.py` guarda el estado de cada factura en la tabla `impresas` de la misma base (entra en los respaldos).
- Al estrenarla quedan en la fila solo las de los últimos 7 días que siguen sin guía; las demás se dan por impresas.
- El Navegador JAT toca el Imprimir de la fila en OneView y abre la ventana de impresión. Cuidado: en la tabla de OneView la fecha va pegada al número de factura al leer el texto.
- Probado en Windows con un OneView imitado. Falta el OneView real.

## 17 dic 2026: v1.11.0, Llenar datos
- `llenado.py`: qué le falta a cada factura, notas y guardado. Las notas quedan en la tabla `notas` de la misma base (entra en los respaldos). Cambia lo dicho en v1.9.0: ahora sí se guardan los mensajes, pero solo los que se unen a una factura.
- Se leyó en solo lectura el historial real de Alertas JAT: los vendedores pegan FAC-…, fecha, RUC y cliente, y debajo "ENVIAR HOY", "Ocupar 1 solo bulto". En los grupos, quien escribe va delante del texto.
- Alertas JAT solo guarda lo que llega mientras está abierto y con avisos. Para lo demás: Buscar en WhatsApp escribe el número en el buscador de la lista de chats, nunca dentro de un chat.
- Faltan datos: peso y bultos (y dirección si no hay). Las SOLO FAC, retiradas y anuladas no entran. Se miran los últimos 45 días.

## 17 dic 2026: v1.12.0, diseño JanOceans (parte 1 de 5)
- Jorge mandó una lista grande escrita como pedido. Se hace por partes. Decidió: WhatsApp al cliente lo envía él; la sesión de OneView se puede mantener; Excel en línea sí.
- La barra de arriba muestra solo datos reales; no se pusieron los números de ejemplo del pedido.
- Colores: --azul ahora es esmeralda oscuro (#064E3B). Se quitaron las reglas viejas de `nav`.

## 18 dic 2026: v1.13.0, OneView solo (parte 2 de 5)
- Jorge dijo que en su empresa está permitido mantener la sesión de OneView. `Vigia()` en Ventana.cs recarga la lista guardada (`listaOneView`, se aprende con JAT Facturas) y usa el mismo lector de JAT Facturas. Manda todo a `/api/oneview/vigia`.
- Pruebas: NAVEGADOR_JAT_VIGIA cambia los 300 segundos. En la prueba de Windows se usa 3600 y se dispara con "vigia:ahora".
- Falta probar con el OneView real: si la lista sale vacía al abrir su dirección, habrá que tocar su botón Buscar.

## 30 dic 2026: v1.19.0, el Excel manda y conserva sus fórmulas
- Qué pasaba: el programa se conectó a una copia de octubre que estaba en el OneDrive de la PC. Por eso le faltaban 711 facturas y pedía guías de facturas que en el Excel real ya decían SOLO FAC. Además, conectar reemplazaba el Excel entero por valores.
- `sinc.py` se escribió de nuevo. Cambia lo decidido en v1.0.0: ahora manda el Excel, y hacia el Excel solo salen casillas vacías o en 0 (Reporte de los últimos 60 días y Ventas online) y las ventas online que falten.
- `libro.py` cambia solo el texto de esas casillas dentro del .xlsx. Quita `calcChain.xml` y pide recálculo al abrir; Excel lo rehace. Si la casilla es la primera de una fórmula compartida, la siguiente pasa a ser la dueña.
- Casilla llenada y luego borrada por alguien: no se vuelve a llenar (`puestas`). Máximo 3 intentos por casilla.
- Lee el Excel por el título de las columnas, no por su lugar.
- Lo conectado con versiones anteriores se suelta solo al actualizar: hay que conectar otra vez el Excel correcto.
- Guía nueva de Servientrega: empieza con "CL CIUDAD"; la ciudad verdadera es la última línea; el nombre de la persona va después del peso.
- Respaldo: copia del Excel al conectar y una por día antes de escribir, en Documentos › Reporte JAT › Excel original.
- Probado con una copia del Excel real de octubre (6800 filas): cambiaron solo las casillas pedidas. Falta el Excel en línea actual.

## 29 dic 2026: v1.18.0, inicio con 3 botones
- `E.pend.modo`: vacío es el inicio; "papel" y "guia" son las dos tareas. Usan la misma lista de `/api/pendientes`.
- Estado nuevo en `impresas`: "falta". Se pone al preparar o crear una guía de una factura sin imprimir (`impresion.sigue`). Sin eso, al tener guía se daba por salida y desaparecía de Imprimir.
- Las guías que llegan de OneDrive o del Excel siguen contando como ya salidas.
- Respaldo: el estado va en la misma base, con sus copias.

## 29 dic 2026: v1.17.0, Ventas online se llena sola
- `lugar.completar()` corre después de cada cotejo (2 minutos) y solo si cambió la base o la carpeta. Mira las ventas del último año; abre hasta 60 PDF por vuelta para no recargar OneDrive.
- En el historial firma como "Guía PDF (solo)" y "WhatsApp (solo)". Con eso sabe qué puso él y no insiste si alguien lo corrige.
- El PDF tiene que decir el mismo número de guía que la fila; el nombre del archivo solo no basta.
- La cédula se llena solo si recibe el mismo comprador.
- Respaldo: son cambios normales de la base, con sus copias y el historial.
- Velocidad: la primera prueba en Windows tardó 27 s con 5000 ventas, y con 5000 PDF en la carpeta pasaba de 4 minutos. Se arregló con un índice de nombres de archivo (`Guias._por_nombre`, sirve también a Pendientes) y guardando de 200 en 200: 1,5 s. Sin cambios, no trabaja.
- `Base.cambio()` ya se puede usar dentro de otro: es la misma transacción.

## 29 dic 2026: v1.16.0, ventas online en Pendientes
- En la API las ventas online llevan el id en negativo, para no confundirlas con las del Reporte.
- `recado.leer()` entiende datos con título ("Dirección: …"), con el dato en la línea de abajo, o sueltos. Una cédula sin título se acepta si pasa el dígito verificador.
- El mensaje pegado se guarda en `notas` (origen "Pegado"), dentro de la base que ya tiene respaldo.
- Al hacer la guía, la dirección del mensaje reemplaza a la de la factura en la hoja Ventas online (historial con deshacer).
- Sin el número completo (FAC-000-012-101-000003775) OneView no la puede abrir: esas solo piden la guía.

## 29 dic 2026: v1.15.0, direcciones solas y una factura a la vez
- `guias.destinatario()` lee el destinatario; `Guias.destinos()` busca las últimas guías del cliente por el nombre del archivo y comprueba que adentro diga el mismo nombre. `lugar.elegir()` decide la dirección.
- LAAR pega parroquia y cantón ("EL EMPALMEQuevedo"): se usa la primera. La línea del comentario con la factura se quita de la dirección.
- Si va a una dirección distinta de la del Excel, queda escrita en su fila (historial con deshacer).
- Lo que Jorge responde "No es de esta" se guarda en el ajuste `guias_no`, dentro de la base que ya tiene respaldo.
- Los cuatro PDF de muestra de Jorge se leyeron bien. No están en el repositorio: es público y tienen datos de clientes.

## 28 dic 2026: v1.14.0, pantalla Pendientes
- Jorge: la interfaz es muy complicada. Lo llamó "Explorador JAT", pero las facturas están en este programa.
- `pendientes.py` arma la lista; `App.revisar()` lee primero el Excel (`Sincronizador.leer`, no escribe) y luego los PDF (`Guias.automatico(True)`). Corre cada 2 minutos y con el botón Revisar ahora; el resultado va en `/api/pulso` como `estado.revision`.
- `leer()` nunca salta el freno de seguridad (`alto`) del Excel. Con el registro solo apagado, mira los PDF y no escribe.
- No se puede saber si OneDrive está en pausa, solo si está cerrado (`onedrive_apagado`).
- Respaldo: no hay datos nuevos; impresas, guías y pesos siguen en la misma base con sus copias.
- Pruebas: 22 nuevas en `probar.py`, 25 en la pantalla real con datos inventados, y el paso de imprimir en `navegador.py`. Falta el OneView y el OneDrive reales.

## 20 dic 2026 — 🔴 Ícono nuevo: sello de cera
- Ícono cambiado al sello de cera de JAT (dibujado por código, liviano): cera gruesa con relieve, brillo y burbujas; símbolo de la app en metal cromado. Colores por tipo: rojo = música, verde oscuro = estudio, azul = trabajo, negro = herramientas.
- Archivos: res/drawable/jat_sello_bg.xml, jat_sello_fg.xml, mipmap-anydpi-v26/jat_sello.xml y PNG por densidad (si es Android); .ico / favicon / sello.png según el programa. Los íconos viejos quedan sin usar.
