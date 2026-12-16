"""Mapa del programa: qué secciones hay y qué columnas tiene cada una.

PARA HACER CRECER EL PROGRAMA: agregar aquí una columna o una sección nueva.
La base de datos, la pantalla, el buscador, el historial, el respaldo, la importación
y la exportación a Excel la toman de aquí sin tocar nada más.

Tipos: texto, largo (varias líneas), numero, fecha.
"""


class Campo:
    def __init__(self, id, titulo, tipo="texto", ancho=0, lista=True):
        self.id, self.titulo, self.tipo, self.ancho, self.lista = id, titulo, tipo, ancho, lista

    def publico(self):
        return {"id": self.id, "titulo": self.titulo, "tipo": self.tipo, "ancho": self.ancho, "lista": self.lista}


C = Campo

# Secciones sencillas: una hoja del Excel = una tabla.
# "titulo" de cada campo es el encabezado exacto de la hoja del Excel.
SECCIONES = {
    "clientes": {
        "titulo": "Clientes", "uno": "cliente", "hoja": "CLIENTES UNIFICADOS", "orden": "razon IS NULL, razon",
        "clave": "razon", "exige": ["razon"],
        "campos": [
            C("ruc", "RUC", ancho=150), C("razon", "Razon Social", ancho=300),
            C("nombre", "Nombre", lista=False), C("apellido", "Apellido", lista=False),
            C("direccion", "Direccion", "largo", 380), C("telefono", "Telefono", ancho=150),
            C("ciudad", "Ciudad", ancho=150), C("correo", "Correo", ancho=230),
            C("direccion_factura", "DIRECCION FACTURA", "largo", lista=False),
            C("notas", "Notas", "largo", lista=False), C("correccion", "Notas_Correccion", "largo", lista=False),
        ]},
    "series": {
        "titulo": "Series Yamaha", "uno": "serie", "hoja": "SERIES YAMAHA", "orden": "id DESC",
        "clave": "serie", "exige": ["teclado", "serie"],
        "campos": [
            C("teclado", "TECLADO", ancho=130), C("serie", "SERIE ALFABETICA", ancho=170),
            C("numero", "SERIE NUMERICA", ancho=110), C("factura", "FAC-001-101-00000", ancho=250),
            C("cliente", "NOMBRE CLIENTE", ancho=270), C("envio", "FECHA DE ENVIO", "fecha", 130),
            C("ingreso", "FECHA INGRESO", "fecha", 130), C("eljuri", "JUAN ELJURI FACTURA No", ancho=190),
            C("numero_factura", "NUMERO SERIE FACTURA", lista=False),
            C("bodega", "BODEGA QUE TRANSFIERE", lista=False),
            C("otros", "DATOS SIN UBICAR", "largo", lista=False),
        ]},
    "online": {
        "titulo": "Ventas online", "uno": "venta", "hoja": "VENTAS ONLINE", "orden": "id DESC",
        "clave": "serie", "exige": ["serie"],
        "campos": [
            C("fecha", "FECHA", "fecha", 125), C("serie", "SERIE", ancho=250), C("cliente", "CLIENTE", ancho=250),
            C("cedula", "CEDULA", lista=False), C("direccion", "DIRECCION", "largo", 320),
            C("telefono", "telefono", lista=False), C("correo", "CORREO", lista=False),
            C("ciudad", "CIUDAD", ancho=130), C("transporte", "TRANSPORTE", ancho=150), C("guia", "GUIA", ancho=140),
            C("peso", "PESO EN KILOS", "numero", 90), C("bultos", "BULTOS", ancho=80),
            C("valor", "VALOR FACTURA", "numero", lista=False),
            C("vendido", "VENDIDO HASTA LA FECHA", lista=False), C("alertas", "ALERTAS", "largo", lista=False),
            C("observaciones", "OBSERVACIONES", "largo", lista=False), C("segmento", "SEGMENTO", lista=False),
            C("otros", "DATOS SIN UBICAR", "largo", lista=False),
        ]},
    "servicio": {
        "titulo": "Servicio técnico", "uno": "ingreso", "hoja": "SERVICIO TECNICO", "orden": "id DESC",
        "clave": "guia", "exige": ["fecha"],
        "campos": [
            C("fecha", "FECHA", "fecha", 125), C("transporte", "TRANSPORTE", ancho=180),
            C("guia", "GUIA NUMERO", ancho=200), C("guia_tecnodigi", "GUIA TECNODIGI", ancho=230),
            C("remitente", "REMITENTE", "largo", 260), C("codigo", "CODIGO DE BARRA", lista=False),
            C("descripcion", "DESCRIPCION", "largo", 360), C("unidad", "UNIDAD", lista=False),
            C("cantidad", "CANTIDAD", lista=False),
            C("otros", "DATOS SIN UBICAR", "largo", lista=False),
        ]},
}

# Columnas que el Excel original no tiene: no se avisa si faltan.
PROPIAS = {"otros", "direccion_factura"}

# Reporte de facturación: factura (viene de OneView) + despacho (lo que se llena en bodega).
FACTURA = [
    C("no", "No."), C("secuencial", "Secuencial"), C("fecha", "Fecha de comprobante", "fecha"),
    C("cliente", "Razón social"), C("agente", "Agente"), C("evento", "Evento"), C("recibo", "Secuencial recibo"),
    C("base", "Base imponible", "numero"), C("descuento", "Descuento", "numero"), C("subtotal", "Subtotal", "numero"),
    C("impuesto", "Impuesto", "numero"), C("total", "Total", "numero"), C("cancelado", "Cancelado", "numero"),
    C("saldo", "Saldo", "numero"),
]
# En despacho, vacío = lo calcula el programa con las reglas; con texto = lo escribió alguien a mano.
DESPACHO = [
    C("fecha_guia", "Fecha de la guía", "fecha"), C("observaciones", "Observaciones", "largo"),
    C("direccion", "Dirección", "largo"), C("ciudad", "Ciudad"), C("transporte", "Transporte"),
    C("guia", "Guía"), C("peso", "Peso (kg)", "numero"), C("bultos", "Bultos"),
    C("vendido", "Vendido hasta la fecha"),
]

TABLAS = {k: v["campos"] for k, v in SECCIONES.items()} | {"facturas": FACTURA, "despachos": DESPACHO}
