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

## v1.2.0 (16 dic 2026), con muestras reales de Jorge
- [x] Guías: también peso y bultos. LAAR escribe el peso de cada pieza (se multiplica por las piezas); Servientrega el total redondeado. El peso que ya está escrito manda
- [x] Guía mal nombrada: avisa si el destinatario o la factura de adentro no coinciden
- [x] Lista "Facturación" de OneView (ListaFacturas.do): trae el No. de identificación; completa el RUC de los clientes
- [x] Facturas PDF (botón Ride): RUC, dirección de la factura y correo. La dirección de envío no se pisa

## Plan por partes (pedido del 17 dic 2026, noche)
Jorge pasó una lista grande y eligió hacerla por partes. Decidió: WhatsApp al cliente = mensaje listo que envía él; mantener viva la sesión de OneView está permitido; Excel en línea sí.
- [x] Parte 1 (v1.12.0): diseño JanOceans
- [x] Parte 2 (v1.13.0): traer facturas de OneView solas
- [ ] Parte 3: Excel en línea. Ya existe la doble vía por el archivo de OneDrive (`sinc.py`): falta que Jorge lo conecte en Ajustes y probar el bloqueo y la falta de internet
- [ ] Parte 4: escáner en la casilla Guía, etiqueta térmica 1 de X, Ctrl+Shift+P para imprimir el lote, aviso con sonido de guía repetida, mensaje de despacho para el cliente
- [ ] Parte 5: pruebas duras de la lista (sesión rota, Excel bloqueado, 3000+ PDF en menos de 3 s, letras raras, red caída, archivos solo en la nube) y modo de bajo consumo en segundo plano
- Ya estaba: tabla de 100 en 100, PDF leídos una sola vez (caché por fecha y tamaño), aviso de guía repetida, colores por transporte.

## v1.22.0 (30 dic 2026): devolver a cliente
- [x] Botón en el Inicio: guía Servientrega, guía Tecnodigi y carta de constancia de una devolución
- [x] Pendientes sacadas solas del Excel de devoluciones
- [x] Texto listo para DOCUMENTO SOLUCION
- [x] (v1.24.0) Llenar sola la primera hoja de la GRM en OneView
- [ ] Llenar también los productos de la GRM: falta el HTML de la guía después de Guardar
- [ ] Confirmar en el OneView real la búsqueda del destinatario y del transportista
- [ ] Propuesta: escribir solo DOCUMENTO SOLUCION en el Excel, con copia antes de tocarlo
- [x] (v1.23.0) La etiqueta de Servientrega dentro de la carta, sacada del PDF de OneDrive, y la carta igual al modelo HAT OCÉANO v1.5
- [ ] Confirmar el recorte con un PDF real de una guía nueva y con uno de LAAR
- [ ] Propuesta: avisar las devoluciones con más de 5 días sin resolver
- [ ] Confirmar con la página real de Servientrega

Lluvia de ideas: guardarlas en Ventas online (descartado: ensucia el Excel en línea); hacer nosotros un PDF de la GRM (descartado: sin autorización del SRI no vale); un programa aparte (descartado: las direcciones y el llenado de Servientrega ya están aquí); una sección con tres pasos (elegido).

## v1.21.0 (30 dic 2026): chats por leer y ver la guía
- [x] Lista de chats de TECNODIGI por leer, con "No es de facturas"
- [x] Botón "Ver la guía" en el buscador
- [ ] Confirmar con el WhatsApp real la hora y el último mensaje de cada chat
- [ ] Propuesta: botón para mandar el PDF de la guía al cliente o al vendedor

Lluvia de ideas: usar el número verde de no leídos (descartado: se borra al ver el chat en el celular, aunque el programa no lo haya leído); abrir el PDF en otra ventana (descartado: se amontonan); comparar el último mensaje de la lista (elegido).

## v1.20.0 (30 dic 2026): buscador, llenado solo y avisos
- [x] Buscador en el Inicio; fuera la hoja del Reporte y el formulario Llenar datos
- [x] WhatsApp y las guías llenan solos lo vacío, también Observaciones en el Excel
- [x] Avisar solo lo que no cuadra en los dos últimos días, con "Vale la guía", "Hacer la guía" y "Está bien así"
- [x] Leer solo los chats de la lista TECNODIGI
- [ ] Confirmar con el WhatsApp real que reconoce la lista y el nombre del chat
- [x] (v1.21.0) Avisar qué chats de TECNODIGI tienen mensajes nuevos sin leer por el programa
- [ ] Propuesta: buscar también por voz
- [x] (v1.21.0) Desde el resultado del buscador, abrir el PDF de la guía

Lluvia de ideas: abrir los chats de TECNODIGI uno por uno sin la persona (descartado: los marca como vistos y WhatsApp puede bloquear la cuenta); que el buscador lea el Excel por internet cada vez (descartado: lento; se usa la copia que ya se mantiene al día); borrar también las rutas internas del Reporte (descartado: las usan el Excel y las guías); avisar de todo lo viejo (descartado: taparía lo de hoy).

## v1.19.0 (30 dic 2026): el Excel manda y conserva sus fórmulas
Pedido de Jorge: "Debe actualizarse con Excel y si no encuentra llenada una celda, primero debe buscar la guía, luego llenar los datos faltantes"; "además tienes que llenar los datos en la hoja de ventas online".
- [x] Lo del Excel entra al programa; si los dos cambian lo mismo, manda el Excel
- [x] Casilla vacía o en 0: busca la guía PDF y pone dirección, ciudad, peso y bultos, en el programa y en el Excel
- [x] Ventas online: llena lo vacío y agrega las ventas que falten en la hoja
- [x] Escribe solo esas casillas: fórmulas, colores, hojas y enlace quedan igual
- [x] No deja conectar un Excel viejo ni una copia hecha por el programa; la lista muestra la fecha del último cambio
- [x] Lee la guía nueva de Servientrega (diciembre de 2026)
- [ ] Probar con el Excel en línea real abierto en el navegador: OneDrive puede no aceptar lo escrito y sacar otra copia (se avisa y no se insiste)
- [ ] Propuesta: marcar con color en el Excel las casillas que llenó el programa
- [ ] Propuesta: escribir directo en el Excel en línea con una cuenta de Microsoft conectada, para no depender de que nadie lo tenga abierto
- [ ] Propuesta: pegar también en “tabla facturas” las facturas nuevas de OneView

Lluvia de ideas: seguir reemplazando el Excel entero (descartado: borraba las fórmulas y las hojas de apoyo); usar openpyxl para guardar (descartado: pierde partes del archivo); pisar la dirección calculada del Excel con la de la guía (descartado: solo se llena lo vacío); escribir la dirección de la ficha del cliente cuando no hay guía (descartado: puede no ser a donde va).

## v1.18.0 (29 dic 2026): inicio con 3 botones
Pedido de Jorge: "Sigo pensando que es un poco complicada la interfaz, debe ser más sencilla, más fácil de entender". Vio el dibujo de la idea y dijo "Hazlo".
- [x] Inicio "¿Qué vas a hacer?": Imprimir facturas y Hacer guías con su número, y Ver ventas online
- [x] Cada tarea aparte, una factura a la vez. Imprimir: 2 botones. Guía: dirección, peso, bultos y un botón que dice el transporte
- [x] El menú, en Otras cosas. Ventas online también se abre sin menú
- [x] El estado es un punto: verde "Todo al día", rojo "Falta arreglar algo. Toca aquí"
- [x] Lo poco usado, junto y escondido: cambiar la dirección, solo factura, retiran en bodega
- [x] La guía se puede hacer antes de imprimir y la factura no se pierde
- [ ] Que Jorge la use un día y diga qué sobra
- [ ] Propuesta: letra más grande con un botón, para quien no ve bien

Lluvia de ideas: quitar las secciones viejas (descartado: las usan los compañeros); un asistente que obligue a imprimir y luego hacer la guía (era lo de antes, mezclaba las dos tareas).

## v1.17.0 (29 dic 2026): la hoja Ventas online se llena sola
Pedido de Jorge: "tienes que llenar el cuadro de ventas online con los datos de WhatsApp y o de la guías".
- [x] Con la guía PDF: dirección, ciudad, teléfono, cédula, transporte, peso y bultos (también en los egresos)
- [x] Sin guía todavía: con el mensaje de WhatsApp. Cuando llega la guía, ella corrige lo que puso WhatsApp
- [x] Solo casillas vacías. Lo escrito, corregido o borrado a mano se respeta. Historial con deshacer
- [x] La dirección de la factura ya no entra en esta hoja; si estaba, la guía la reemplaza
- [x] Mensaje de varias facturas o con direcciones distintas: no adivina, se decide en Pendientes
- [ ] Probar con los mensajes y las guías reales de Jorge
- [ ] Propuesta: marcar con color las casillas que se llenaron solas

Lluvia de ideas: llenar también con la dirección de la factura (descartado: no es a donde va); reemplazar siempre con la guía (descartado: borraría lo escrito a mano).

## v1.16.0 (29 dic 2026): ventas online en Pendientes
Pedido de Jorge: "Cómo hacemos con ventas en online". Respondió que las envía a la dirección que le mandan por WhatsApp o correo, no a la de la factura.
- [x] Salen en Pendientes con la etiqueta VENTA ONLINE: imprimir, dirección, peso, bultos y guía
- [x] La dirección sale de la nota de WhatsApp, o de un mensaje que se pega con un toque (`recado.py`)
- [x] La de la factura nunca se usa sola: es un botón aparte
- [x] Si recibe otra persona, no se le pone la cédula ni el celular del comprador
- [x] Varias facturas en un mensaje, o direcciones distintas: pregunta
- [ ] Egresos (EGR) en Pendientes, si Jorge lo pide: se le preguntó y no respondió
- [ ] Propuesta: leer los correos con la dirección directamente

Lluvia de ideas: usar la dirección de la factura si no hay mensaje (descartado: Jorge dijo que va a otra); poner la primera ciudad que aparezca (descartado: hay calles que se llaman Loja o Quito).

## v1.15.0 (29 dic 2026): una factura a la vez y direcciones solas
Pedido de Jorge: "Sigue siendo compleja. Debe cotejar direcciones internamente y validar con OneDrive. Y las guías hechas. No me debe pedir llenar lo que ya existe en OneDrive".
- [x] Lee dirección, ciudad, teléfono y cédula de los PDF: Servientrega nuevo, Servientrega antiguo y LAAR
- [x] Compara esa dirección con el Excel. Manda lo escrito en la factura, después la última guía, al final la ficha del cliente
- [x] Pregunta con un toque solo si la nota habla de otra dirección, o si hay varias y ninguna guía
- [x] Si falta un dato pide solo ese. LAAR sin calle secundaria: S/N
- [x] Una factura a la vez; al terminar pasa a la siguiente. Ver todas para escoger
- [x] Con guía ya hecha no se muestra (sigue en Por imprimir). Guía del cliente sin número de factura en el archivo: pregunta
- [ ] Probar con el OneDrive real de Jorge
- [ ] Propuesta: avisar cuando la dirección de un cliente cambió respecto a su guía anterior

Lluvia de ideas: poner sola la guía cuyo archivo no dice la factura (descartado: si se equivoca, el pedido no sale); usar direcciones de clientes con nombre parecido (descartado: otra persona).

## v1.14.0 (28 dic 2026): pantalla Pendientes
Pedido de Jorge: "la interfaz es muy complicada; solo necesito saber qué facturas están pendientes de imprimir, escoger cada una y hacer las guías"; "debe estar actualizada con OneDrive y cotejar la información antes de decirme qué falta". Eligió comparar las dos cosas: los PDF de guías y el Excel en línea.
- [x] Pantalla de inicio con una lista (qué le falta a cada factura) y la factura escogida al lado: Imprimir, peso, bultos, Hacer guía
- [x] Antes de decir qué falta lee el Excel en línea y los PDF. El Excel se lee sin esperar el minuto de calma y sin escribir en él
- [x] Verde si todo se revisó; rojo si algo no se pudo (OneDrive cerrado, Excel sin conectar, sesión de OneView cerrada), con botón para arreglarlo
- [x] PDF dudoso: se ve en su factura y se acepta con un toque. Factura con guía sin marcar impresa: avisa que seguramente ya salió
- [x] Solo va la factura y Retiran en bodega, con un toque
- [x] Si faltan datos o el cliente tiene varias direcciones, abre el formulario completo con lo ya escrito
- [x] Lo de más de una semana va aparte. Todo lo demás, en Más opciones
- [x] El icono del .exe ya es el sello de cera (al compilar seguía saliendo el antiguo)
- [ ] Probar con el OneDrive y el OneView reales de Jorge
- [ ] Propuesta: pesar con la balanza conectada y que el peso entre solo
- [ ] Propuesta: después de imprimir, pasar el cursor directo al peso y, al guardar la guía, saltar a la siguiente factura
- [ ] Propuesta: resumen del día al cerrar (impresas, guías, lo que quedó)

Lluvia de ideas: quitar las pantallas viejas (descartado: las usan los compañeros y ahí está el Excel); marcar sola como impresa la que ya tiene guía (descartado: puede no haber salido el papel); esconder la lista si algo falla (descartado: lo dejaría sin trabajar; mejor avisar); escribir también en el Excel al revisar (descartado: estorba a quien esté escribiendo).

## v1.13.0 (18 dic 2026): facturas de OneView solas (parte 2)
- [x] El Navegador JAT lee la lista de OneView cada 5 minutos (10 si nadie usa la computadora o está minimizado). Eso mantiene viva la sesión
- [x] Aprende cuál es la lista la primera vez que se toca JAT Facturas
- [x] No duplica: entra solo lo nuevo, con "OneView automático" en el Historial. Avisa cuántas llegaron y cuántas faltan por imprimir
- [x] Si OneView pide la clave, lo dice arriba en rojo; no escribe claves
- [x] No mueve la página si la persona está usando OneView, tiene algo a medio escribir o una factura abierta para imprimir
- [x] Arriba: estado y cuenta regresiva. Tocarlo lee al instante. Se apaga y prende en Menú del Navegador JAT
- [x] La pantalla no consulta nada mientras está escondida
- [ ] Confirmar con el OneView real: si la lista necesita fechas o botón Buscar, leerla así

Lluvia de ideas: tocar un botón invisible de OneView para mantener la sesión (descartado: no se sabe cuál sin el OneView real; recargar la lista sirve igual y además trae las facturas); entrar solo con la clave guardada (descartado: el programa no escribe claves).

## v1.12.0 (17 dic 2026): diseño JanOceans
- [x] Barra lateral verde esmeralda con 4 grupos plegables (recuerda cuáles cerraste) y los números de cada pestaña
- [x] Abajo: Traer facturas de OneView, Sacar Excel y Actualizaciones
- [x] Arriba, cabecera blanca con el estado real: última factura de OneView, Excel en línea, Guías PDF y último mensaje de Alertas JAT. Verde al día, ámbar mirar, gris sin conectar
- [x] Servientrega, LAAR y Excel en línea abren su pestaña del Navegador JAT
- [x] Reporte: botón Imprimir pendientes; Imprimir pasa a llamarse Imprimir reporte
- [x] En pantallas angostas la barra queda arriba

Lluvia de ideas: un reloj "próximo en 03:42" (por ahora no: la única tarea con horario es la de guías; se agrega en la parte 2); "Alertas Clientes" del pedido no existe todavía: falta que Jorge diga qué es.

## v1.11.0 (17 dic 2026): formulario para llenar datos, con notas de WhatsApp
Pedido de Jorge: "las facturas pendientes de ingresar datos, como un formulario, y que busque notas de WhatsApp"
- [x] Pestaña Llenar datos: una factura a la vez, con lo que le falta, letra grande y Enter para avanzar
- [x] Notas de WhatsApp al lado: las de Alertas JAT llegan solas; las de un chat, con Buscar en WhatsApp y JAT WhatsApp
- [x] Une por número de factura, por cédula o RUC, por nombre completo, y el mensaje siguiente de la misma persona
- [x] Lo que dice la nota se pone en amarillo para revisarlo; nada se guarda hasta tocar Guardar
- [x] SOLO FAC y retiro en bodega con un toque, con las frases que más se usan
- [x] Si otra persona cambia la factura mientras tanto, avisa y no pisa
- [x] Historial de Alertas JAT unido (pendiente de v1.9.0)
- [ ] Confirmar el buscador con el WhatsApp real
- [ ] Ventas online en el mismo formulario, si Jorge lo pide

Lluvia de ideas: leer todos los chats solo (descartado otra vez: entra en chats privados y WhatsApp puede bloquear la cuenta); guardar lo de la nota sin preguntar (descartado: un mensaje mal entendido manda mercadería a otro lado); mostrar todas en una tabla (ya existe y es donde se pierde).

## v1.10.0 (17 dic 2026): fila de facturas por imprimir
Pedido de Jorge: "necesito que se pongan en fila las facturas pendientes de imprimir, debes darme la opción de imprimir; me pierdo, no sé cuál ya imprimí"
- [x] Pestaña Por imprimir con cuántas faltan; las facturas nuevas entran solas y las anuladas no
- [x] Imprimir la siguiente: en el Navegador JAT busca la factura en OneView, toca su Imprimir y abre la impresora
- [x] Pregunta si salió bien el papel: solo con Sí queda impresa. Si no se contesta, queda en amarillo
- [x] También cuenta si la persona toca Imprimir en OneView por su cuenta, y avisa si ya la había impreso
- [x] Marcar varias de una vez, quitar las que no hace falta, y volver a la fila
- [x] Columna Impresa en Tabla facturas, con día y hora. Todo queda en los respaldos
- [ ] Confirmar con el OneView real
- [ ] Ventas online y egresos en la misma fila, si Jorge lo pide

Lluvia de ideas: marcar impresa al tocar Imprimir (descartado: si el papel se atasca o cancela, se perdería la factura); armar el papel de la factura dentro del programa (descartado: no tendría los productos ni sería el documento oficial); imprimir todas de golpe (por ahora no: OneView abre una ventana por factura y un atasco dejaría sin saber cuáles salieron).

## v1.9.3 (17 dic 2026): las guías se registran solas
Pedido de Jorge: "no coteja bien; hay guías que no se están registrando en facturas que ya se fueron"
- [x] Revisa la carpeta cada 2 minutos y al llegar facturas; registra sola la guía segura (factura en el nombre del archivo y el cliente o la factura adentro)
- [x] Las dudosas no se escriben: la pestaña dice cuántas hay por revisar
- [x] Ventas online y egresos: los encuentra aunque digan VENTAS ONLINE, CCI QUITO, MALL DEL ALTO, EGR… o les falte un cero
- [x] Un 0 puesto para llenar la casilla cuenta como sin guía
- [x] Avisa si el PDF tiene una guía que no está en ninguna factura, y si la guía ya está en otra
- [x] Devoluciones, ajustes y servicio técnico: pregunta antes
- [x] Lo que se deshace en Historial no se vuelve a poner solo. Se puede apagar
- [x] Instalar encima de una versión que aún se está cerrando ya no falla

Lluvia de ideas: emparejar por nombre de cliente y fecha cuando el archivo no dice la factura (descartado: probado con datos reales, se equivoca mucho); registrar también las dudosas (descartado: pondría guías ajenas).

## v1.9.2 (17 dic 2026): botón Actualizaciones
Pedido de Jorge: "pon el botón de actualizaciones en el programa"
- [x] Botón Actualizaciones siempre visible arriba en Reporte JAT, y en la ventana pequeña. En verde si hay versión nueva
- [x] Muestra qué trae, el avance de la descarga, y la página vuelve sola al terminar. Antes de cerrarse hace respaldo
- [x] Comprueba que la descarga llegó completa e igual a la publicada; si no, el programa sigue igual
- [x] Solo en la computadora principal: los compañeros no tienen nada que instalar
- [x] Si el navegador quedó en la versión anterior, pide cerrarlo y abrirlo

Lluvia de ideas: actualizar solo, sin preguntar (descartado: dejaría sin programa a los compañeros a media jornada); mirar cada minuto en GitHub (descartado: pone límite; se mira cada 6 horas y al tocar el botón).

## v1.9.1 (17 dic 2026): Servientrega por cédula
Pedido de Jorge: "para registrar clientes de Servientrega se hace con el número de cédula; no sirve poniendo la razón social y el nombre"
- [x] Para Servientrega la cédula o RUC es obligatoria y se revisa que esté completa
- [x] JAT Guía busca y registra por cédula, nunca por nombre. Botones: Buscar por cédula, Buscar por RUC, Registrar nuevo
- [x] Si sale alguien con el mismo nombre y otra cédula, pregunta antes de llenar
- [x] En Crear guía, la cédula encuentra también al cliente guardado con RUC o sin el cero inicial
- [x] Copia de prueba de Servientrega que no encuentra por nombre: `pruebas/servientrega.py`
- [ ] Confirmar con la página real de Servientrega

Lluvia de ideas: probar solo cédula y RUC, una tras otra, sin tocar (descartado: la página se recarga y no se sabe si terminó de buscar); bloquear cédulas que no pasan el dígito verificador (por ahora no: podría frenar a un cliente verdadero); dejar el nombre como segunda opción (descartado: no sirve en la página).

## v1.9.0 (17 dic 2026): pedidos de WhatsApp
Pedido de Jorge: "también debe tener WhatsApp, para que identifique qué facturas van a tal dirección, cuántos bultos, solo factura, etc."
- [x] Pestaña WhatsApp en el Navegador JAT y botón amarillo JAT WhatsApp: lee el chat abierto (lo marcado, o los últimos mensajes)
- [x] Reconoce factura (varias a la vez, rangos, 31630/31/32), dirección, ciudad, bultos, peso, solo factura, no despachar, retira el cliente, urgente
- [x] Si el lugar coincide con una dirección que el cliente ya tiene, pone esa completa
- [x] Une el mensaje siguiente de la misma persona y las respuestas que citan la factura; manda el mensaje más nuevo
- [x] Nada se guarda solo: se revisa, se corrige y se marca. Lo que ya estaba escrito no se marca. Se deshace en Historial
- [x] También copiando y pegando, para el WhatsApp instalado en la PC
- [ ] Afinar con mensajes reales de los vendedores
- [ ] Leer fotos y PDF que llegan por WhatsApp
- [ ] Unir con el historial de Alertas JAT

Lluvia de ideas: leer todos los chats solo, sin tocar nada (descartado: entra en chats privados y WhatsApp puede bloquear la cuenta); guardar directo sin revisar (descartado: un mensaje mal entendido manda mercadería a otro lado); mandar los mensajes a una inteligencia artificial (descartado: cuesta y saca datos de clientes de la PC); reglas propias más revisión (elegido).

## v1.8.0 (16 dic 2026): Navegador JAT (pedido de Jorge: "un navegador web que trabaje solo con Reportes JAT y su entorno")
- [x] Navegador propio con pestañas fijas: Reporte JAT, OneView, LAAR, Servientrega, Excel en línea. Letra grande, A+ y A− por página
- [x] JAT Facturas y JAT Guía son botones: ya no hay que arrastrar favoritos. Usan los mismos códigos que ya funcionaban
- [x] Cualquier otra página se detiene (enlace, redirección o ventana) y ofrece abrirla en el navegador de siempre o permitirla (solo en la PC principal)
- [x] Si Reporte JAT está apagado lo enciende; cuando contesta, se abre solo
- [x] Si el navegador falla, Reporte JAT abre el de siempre; en su ventana hay un botón para usar cualquiera de los dos
- [x] Ajustes con respaldo en Documentos › Reporte JAT
- [ ] Confirmar con OneView, LAAR, Servientrega y el Excel en línea reales
- [ ] Guardar el PDF de la guía directo en la carpeta de OneDrive, con su nombre
- [ ] Traer las facturas solo, cada cierto tiempo: ahora es posible porque la sesión de OneView vive en este navegador
- [ ] Compañeros: instalador con icono y actualización propia
- [ ] Al actualizar con el navegador abierto, usar la versión nueva sin tener que cerrarlo

Lluvia de ideas: extensión de Edge (descartada: hay que instalarla a mano y no limita las páginas); meter las páginas dentro de Reporte JAT (OneView y los transportes no siempre lo permiten y se pierde la sesión); Chromium propio (150 MB y habría que actualizarlo); el motor de Edge que ya trae Windows (elegido: liviano y Microsoft lo mantiene al día). Para que abra rápido, cada página se carga recién cuando se toca.

## v1.7.0 (16 dic 2026): Servientrega, egresos y ventas online
- [x] El mismo favorito JAT Guía llena Servientrega: busca o crea al destinatario y llena el envío; nunca toca Guardar
- [x] Si el destinatario puesto es otro, pregunta antes de llenar
- [x] Guía de egreso u otro desde Ventas online, o desde una fila que ya está
- [x] Botón para copiar el nombre del PDF (documento + cliente)
- [ ] Confirmar con la página real de Servientrega (se programó con capturas)

## v1.6.0 (16 dic 2026): crear guía en LAAR (pedido de Jorge)
- [x] Botón Crear guía en la casilla GUÍA: con el peso dice el transporte; los datos del cliente salen solos (también por nombre o cédula)
- [x] Favorito "JAT Guía": llena Crear Guías de LAAR. Nunca toca GUIA: eso lo hace la persona
- [x] Al salir la etiqueta, el número LC pasa al Reporte, solo si la etiqueta es del mismo cliente
- [x] Lo que faltaba del cliente queda guardado para la próxima
- [ ] Confirmar con la página real de LAAR (se programó con capturas)
- [x] Lo mismo para Servientrega (v1.7.0)

## v1.5.0 (16 dic 2026): series de teclados
- [x] La serie se encuentra como se anota en la factura (YHZZ99032), sin el 21 inicial; también con cero tachado u O por 0
- [x] En el Reporte, escribir o escanear en la casilla SERIES YAMAHA abre el panel de la factura; una tras otra con Enter
- [x] Si hay varias parecidas, si ya salió en otra factura o si no está registrada, pregunta
- [x] Hoja Series Yamaha como la del Excel; fila vacía al final para ingresar con pistola o pegando; FACTURA acepta 99628 y llena cliente y envío
- [x] Las series antiguas de 4 letras (YBUO) ya no chocan como repetidas

## v1.4.0 (16 dic 2026): igual que el Excel (pedido de Jorge)
- [x] Pestaña "Tabla facturas" con las mismas columnas de la hoja; Ctrl + V pega las filas de OneView y quedan registradas de una vez
- [x] Aviso de saltos de numeración siempre a la vista
- [x] Deshacer lo recién pegado (no toca lo que ya se llenó)
- [x] Reporte con las mismas columnas, orden y colores de la hoja, lo nuevo abajo
- [x] Se maneja como Excel: flechas, Enter, Tab, F2, Supr, Esc, Ctrl + C, Ctrl + V de varias casillas, Ctrl + Z
- [x] "De hoy" incluye las facturas de hoy aunque no tengan guía (antes las nuevas no se veían)

## v1.3.2 (16 dic 2026)
- [x] Las facturas de OneView se reconocen aunque lleguen con texto al lado, sin columnas, en una casilla por línea o con guiones raros (Jorge: "trae las facturas pero no las registra")
- [x] Si no entiende, lo dice en rojo y muestra lo que llegó (antes decía en verde "No hay nada nuevo")
- [x] Al pegar una tabla se usan sus columnas exactas

## v1.3.1 (16 dic 2026)
- [x] Se instala solo en un lugar fijo y deja su icono en el Escritorio y en el menú Inicio (Jorge no encontraba el programa: el navegador lo abría desde una carpeta temporal)
- [x] Si se abre la versión nueva con la anterior encendida, lo avisa

## v1.3.0 (16 dic 2026)
- [x] Cotejar solo las facturas SIN guía contra toda la carpeta del año (pedido de Jorge), sin abrir los demás PDF
- [x] Botón "Buscar guías en OneDrive" en el Reporte
- [x] Una guía para varias facturas; guía de remisión GRM; etiqueta antigua de Servientrega; secuenciales escritos de varias formas; los EGR no se confunden con facturas
- [x] Lista de las que no tienen guía ni PDF, y aviso cuando el peso del PDF es muy distinto

## Siguiente: sacar las facturas de OneView solo (pedido de Jorge, 15 dic 2026)
- [ ] Cada cierto tiempo, con su sesión iniciada en la PC, leer la lista y traer las facturas nuevas
- [ ] Abrir cada factura nueva por Imprimir y guardar los datos del cliente (RUC, dirección, teléfono, correo). NO quiere productos ni PDF
- Antes de programar: muestra real de la lista de facturas y de una factura impresa
- Lo aprendido con los egresos (JAT_Control_Suite_Movil/MEJORAS.md): no abrir la lista ni Imprimir por dirección directa ("Session Expired"); llegar por el menú; Imprimir muestra "Procesando" y abre una ventana nueva; poner fechas antes de buscar

## Ideas para después
- [x] Leer peso y bultos de las guías PDF
- [ ] "Vendido hasta la fecha" calculado solo
- [ ] Unir clientes repetidos
- [ ] Reporte por transporte y mes
- [ ] Usarlo desde la casa
- [ ] Recibir series desde JAT Control Suite
- [ ] Crear columnas nuevas desde la pantalla

## Regla: datos inventados
- En las pruebas, ejemplos y bitácora nunca van nombres, RUC, teléfonos, direcciones, series ni guías reales: el repositorio es público.

## v1.25.0 (30 dic 2026)
- [x] Buscar la factura en OneView y leer el Ride: celular y valor de la devolución
- [x] Clientes nuevos y direcciones nuevas en CLIENTES UNIFICADOS
- [x] Va a otra persona y NO ENVIAR FACTURA en Observaciones
- [ ] Llenar solos los productos de la guía Tecnodigi (falta la página después de Guardar)
- [ ] Idea: usar los productos del Ride para armar la lista de lo que va en cada caja
