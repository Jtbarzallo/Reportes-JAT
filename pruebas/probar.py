"""Pruebas duras con datos inventados. No abre internet ni usa datos reales."""
import contextlib, datetime as dt, http.client, json, os, sqlite3, sys, tempfile, threading, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["REPORTE_JAT_DATOS"] = tempfile.mkdtemp()      # los errores provocados no ensucian la carpeta real
import openpyxl
from reporte_jat import excel, oneview, reglas, servidor
from reporte_jat.datos import Base, Conflicto, Invalido

bien = mal = 0
def ok(n, c, extra=""):
    global bien, mal
    if c: bien += 1
    else: mal += 1; print("FALLA:", n, extra)
def falla(n, tipo, f):
    try: f()
    except tipo as e: ok(n, True); return e
    except Exception as e: ok(n, False, repr(e)); return
    ok(n, False, "no avisó")

# ------------------------------------------------------------------ reglas
for a, b in {"1,407.06": 1407.06, "12,5": 12.5, "1.234,50": 1234.5, "$ 30": 30, "7 kg": 7, "": None, ",": None, "abc": None, 5: 5.0, "0,450": 0.45, "1,500": 1500, "-3.2": -3.2, "\xa0": None, "nan": None}.items():
    ok(f"número {a!r}", reglas.numero(a) == b, reglas.numero(a))
for a, b in {"15/12/2026": "2026-12-15", "7/24/2026  5:00:00 AM": "2026-07-24", "7/4/2026 5:00:00 AM": "2026-07-04", "jueves, 17 de septiembre de 2026": "2026-09-17", "5-1-25": "2025-01-05", "31/02/2026": None, "K": None, "2026-01-02 00:00:00": "2026-01-02", dt.datetime(1900, 1, 14): None}.items():
    ok(f"fecha {a!r}", reglas.fecha(a) == b, reglas.fecha(a))
T = reglas.transporte; reglas.SIEMPRE_LAAR[:] = ["TIENDA GRANDE"]
ok("peso 10.4 es Servientrega", T("", "", "X", 10.4) == "SERVIENTREGA")
ok("peso 10.41 es LAAR", T("", "", "X", 10.41) == "LAAR COURIER")
ok("sin peso queda vacío", T("", "", "X", None) == "")
ok("GRM es Tecnodigi aunque pese", T("", "GRM-000-1", "TIENDA GRANDE", 50) == "TECNODIGI CIA LTDA")
ok("cliente siempre LAAR", T("", "", "Tienda Grande e Hijos", 1) == "LAAR COURIER" == T("", "", "TIENDA GRANDE", None))
ok("solo factura", T("solo fac, despacha gye", "GRM-1", "X", 3) == "SOLO DOCUMENTO")

# ------------------------------------------------------------------- Excel
d = tempfile.mkdtemp(); ruta = os.path.join(d, "a.xlsx")
def armar(ruta):
    w = openpyxl.Workbook(); f = w.active; f.title = "tabla facturas"; P = "FAC-000-001-101-00000000"
    f.append(["No.", "Secuencial", "Fecha de comprobante", "Razón social", "Agente", "Evento", "Secuencial recibo", "Base imponible", "Descuento", "Subtotal", "Impuesto", "Total", "Cancelado", "Saldo"])
    f.append([1, P + "1", dt.datetime(2026, 1, 5), "ANA PÉREZ", "AG A.", "CR", None, "1,000.00", "0.00", "1,000.00", "150.00", "1,150.00", "0", "1,150.00"])
    f.append([2, P + "2", "7/24/2026  5:00:00 AM", "TIENDA GRANDE SA", "AG A.", "CR", None, 10, 0, 10, 1.5, 11.5, 0, 11.5])
    f.append([3, P + "3", dt.datetime(2026, 1, 6), "LUIS  MORA", "AG B.", "CR", None, 10, 0, 10, 1.5, 11.5, 0, 11.5])
    f.append([3, P + "3", dt.datetime(2026, 1, 6), "REPETIDA"]); f.append([None] * 14)
    f.append([4, P + "4", dt.datetime(2026, 1, 7), "=1+1 SA", "AG B.", "CR", None, 10, 0, 10, 1.5, 11.5, 0, 11.5])
    r = w.create_sheet("reporte de facturacion")
    r.append(["Fecha de comprobante", "Secuencial", "Razón social", "SERIES YAMAHA", "ALERTAS", "OBSERVACIONES", "DIRECCIONES MULTIPLES", "DIRECCION", "CIUDAD", "TRANSPORTE", "GUIA", "PESO", "KG", "BULTOS", "Saldo", "VENDIDO"])
    r.append([dt.datetime(2026, 1, 6), P + "1", "ANA PÉREZ", None, None, "OJO FRÁGIL", None, "=1", "=1", "LAAR", "LC12345678\n", "10.2", "KG", 1])
    r.append([None, P + "2", "TIENDA", None, None, None, None, "OTRA CALLE", None, '=IF(LEFT(K3,4)="GRM-","TECNODIGI CIA LTDA",IF(ISNUMBER(SEARCH("TIENDA GRANDE",C3)),"LAAR COURIER",""))', 730000001, 2, "KG", "1/1"])
    r.append(["jueves, 17 de septiembre de 2026", P + "3", "LUIS", None, None, "SOLO FAC, DESPACHA X", None, None, None, None, None, None, "KG"])
    r.append([None, P + "9", "NO EXISTE"]); r.append([None, None, None])
    c = w.create_sheet("CLIENTES UNIFICADOS"); c.append(["RUC", "Razon Social", "Nombre", "Apellido", "Direccion", "Telefono", "Ciudad", "Correo", "Notas", "Notas_Correccion", "ALERTA RUC"])
    c.append(["0100000001001", "ANA PÉREZ", None, None, None, None, None]); c.append(["0100000001001", "ANA PÉREZ", None, None, "CALLE 1", None, "CUENCA"])
    c.append(["0100000001001", "ANA PÉREZ LOCAL 2", None, None, "CALLE 2", None, "QUITO"]); c.append([None, "LUIS MORA", None, None, "AV 3", None, "LOJA"])
    s = w.create_sheet("SERIES YAMAHA"); s.append(["JUAN ELJURI FACTURA No", "FECHA INGRESO", "TECLADO", "SERIE ALFABETICA", "SERIE NUMERICA", "FECHA DE ENVIO", "FAC-001-101-00000", "NUMERO SERIE FACTURA", "NOMBRE CLIENTE", "BODEGA QUE TRANSFIERE"])
    s.append(["001", dt.datetime(2026, 1, 1), "PSR-E583", "S001", 1, None, P + "1"]); s.append(["001", "001-001-000196289", "PSR-E383", "S002", 2])
    o = w.create_sheet("VENTAS ONLINE"); o.append(["FECHA", "SERIE", "CLIENTE", "CEDULA", "DIRECCION", "telefono", "CORREO", "CIUDAD", "TRANSPORTE", "GUIA", "PESO EN KILOS", "KG", "BULTOS", "VALOR FACTURA", "VENDIDO HASTA LA FECHA", "ALERTAS", "OBSERVACIONES", "CIUDAD", "SEGMENTO"])
    o.append([None, "FAC-011-101-000000001", "WEB UNO", None, "X", None, None, "QUITO", "Servientrega", 7, 2, "KG", 1]); o.append([None] * 11 + ["KG"])
    t = w.create_sheet("SERVICIO TECNICO"); t.append(["FECHA", "TRANSPORTE", "GUIA NUMERO", "GUIA TECNODIGI", "REMITENTE", "CODIGO DE BARRA", "DESCRIPCION", "UNIDAD", "CANTIDAD"])
    t.append(["9 de enero de 2017", "SERVIENTREGA", 5, 6, "YO", None, "PARLANTE"]); t.append(["      K", "\xa0"])
    w.save(ruta)
armar(ruta)
b = Base(os.path.join(d, "x", "r.db"), os.path.join(d, "Respaldos"))
datos, raros = excel.leer(ruta); r = excel.guardar(b, "Jorge", datos, raros)
ok("cuentas", r["cuenta"] == {"facturas": 4, "clientes": 4, "series": 2, "online": 1, "servicio": 1}, r["cuenta"])
ok("avisa lo raro", any("repetida" in x for x in raros) and any("00000009" in x for x in raros), raros)
L = lambda n: next(x for x in b.reporte() if x["secuencial"].endswith(str(n)))
a = L(1)
ok("texto a número", a["saldo"] == 1150 and a["peso"] == 10.2)
ok("guía sin saltos", a["guia"] == "LC12345678"); ok("LAAR normalizado", a["transporte_f"] == "LAAR COURIER")
ok("nombre repetido sin dirección usa la que sí tiene", a["direccion_f"] == "CALLE 1" and a["ciudad_f"] == "CUENCA")
ok("alerta de RUC", reglas.ALERTA_RUC in a["avisos"] and len(a["lugares"]) == 2)
ok("serie enlazada", reglas.series_excel(a) == "🔵 PSR-E583: S001"); ok("alertas del Excel", reglas.alertas_excel(a).startswith("● OJO FRÁGIL\n● "))
ok("dirección a mano manda", L(2)["direccion_f"] == "OTRA CALLE" and L(2)["guia"] == "730000001")
ok("guía 7… con LAAR se marca", L(2)["no_coincide"] == "SERVIENTREGA")
ok("aprende la regla del Excel", b.ajuste("siempre_laar") == ["TIENDA GRANDE"] and L(2)["transporte_f"] == "LAAR COURIER")
ok("solo documento", (L(3)["guia_f"], L(3)["peso_f"], L(3)["transporte_f"], L(3)["sin_guia"]) == ("SOLO DOCUMENTO", 0, "SOLO DOCUMENTO", False))
ok("nombre con doble espacio", L(3)["direccion_f"] == "AV 3"); ok("fecha escrita", L(3)["fecha_guia"] == "2026-09-17")
ok("factura sin línea recibe una", L(4)["sin_guia"])
ok("nada se pierde", "001-001-000196289" in b.q("SELECT otros FROM series WHERE serie='S002'")[0]["otros"])
falla("no es Excel", Invalido, lambda: excel.leer(__file__))
w = openpyxl.Workbook(); w.save(os.path.join(d, "v.xlsx")); falla("otro Excel", Invalido, lambda: excel.leer(os.path.join(d, "v.xlsx")))
foto = lambda: json.dumps([b.q(f"SELECT * FROM {t} ORDER BY id") for t in ("facturas", "despachos", "clientes", "series", "online", "servicio")], sort_keys=True)
antes = foto(); falla("Excel a medias no daña nada", KeyError, lambda: excel.guardar(b, "J", {**datos, "despachos": [{"secuencial": "NO"}]}, [])); ok("quedó igual", foto() == antes)
# ida y vuelta
b.cambiar("J", "facturas", L(4)["factura_id"], "cliente", "=1+1 SA")
sal = os.path.join(d, "s.xlsx"); excel.exportar(b, sal); d2, r2 = excel.leer(sal)
b2 = Base(os.path.join(d, "y", "r.db"), os.path.join(d, "R2")); excel.guardar(b2, "J", d2, r2)
cl = ("secuencial", "fecha_guia", "cliente", "direccion_f", "ciudad_f", "transporte_f", "guia_f", "peso_f", "bultos_f", "saldo", "observaciones")
ok("sacar y volver a traer da lo mismo", [[x[k] for k in cl] for x in b.reporte()] == [[x[k] for k in cl] for x in b2.reporte()], ([[x[k] for k in cl] for x in b.reporte()], [[x[k] for k in cl] for x in b2.reporte()]))
ok("texto con = no es fórmula", openpyxl.load_workbook(sal)["tabla facturas"]["D5"].data_type == "s"); b2.cerrar()

# ----------------------------------------------------------------- cambios
i = L(4)["id"]
b.cambiar("Jorge", "despachos", i, "peso", "12,5", antes=None); ok("peso con coma y transporte solo", L(4)["transporte_f"] == "LAAR COURIER")
b.cambiar("Jorge", "despachos", i, "guia", "LC99999999"); ok("la fecha se pone sola", L(4)["fecha_guia"] == dt.date.today().isoformat())
falla("peso con letras", Invalido, lambda: b.cambiar("J", "despachos", i, "peso", "doce")); falla("peso imposible", Invalido, lambda: b.cambiar("J", "despachos", i, "peso", "99999999"))
ok("dos personas a la vez", falla("conflicto", Conflicto, lambda: b.cambiar("Ana", "despachos", i, "guia", "OTRA", antes="")).actual == "LC99999999")
falla("columna inventada", Invalido, lambda: b.cambiar("J", "despachos", i, 'guia"=1;--', "x"))
h0 = b.q("SELECT id FROM historial WHERE campo='peso' ORDER BY id DESC")[0]["id"]; b.deshacer("J", h0); ok("deshacer", L(4)["peso"] is None); falla("deshacer dos veces", Invalido, lambda: b.deshacer("J", h0))
cid = b.q("SELECT id FROM clientes WHERE razon='LUIS MORA'")[0]["id"]; b.cambiar("J", "clientes", cid, "ciudad", "ZAMORA"); ok("cambiar cliente cambia el reporte", L(3)["ciudad_f"] == "ZAMORA")
b.borrar("J", "clientes", cid); ok("cliente borrado", L(3)["ciudad_f"] == ""); b.deshacer("J", b.q("SELECT MAX(id) m FROM historial")[0]["m"]); ok("cliente recuperado", L(3)["ciudad_f"] == "ZAMORA")
falla("no borra la única línea", Invalido, lambda: b.borrar("J", "despachos", i)); falla("serie repetida", Invalido, lambda: b.crear("J", "series", {"teclado": "X", "serie": "s001"})); falla("cliente sin nombre", Invalido, lambda: b.crear("J", "clientes", {"ciudad": "X"}))
j = b.crear("J", "despachos", {"factura_id": L(1)["factura_id"]}); ok("segunda guía", sum(x["secuencial"].endswith("1") for x in b.reporte()) == 2); b.borrar("J", "despachos", j); ok("y se borra", len(b.reporte()) == 4)
ok("buscar sin tildes", b.lista("clientes", "perez cuenca")[0] == 1); ok("buscar símbolos", b.lista("clientes", "%_'\"")[0] == 0)

# ----------------------------------------------------------------- OneView
P = "FAC-000-001-101-00000000"
cab = ["", "No.", "Secuencial", "Fecha de comprobante", "Razón social", "Agente", "Evento", "Secuencial recibo", "Base imponible", "Descuento", "Subtotal", "Impuesto", "Total", "Cancelado", "Saldo", "Detalles"]
fi = lambda s, c, saldo="11.50", f="15/12/2026": ["", "9", s, f, c, "AG A.", "CR", "", "10.00", "0.00", "10.00", "1.50", "11.50", "0.00", saldo, "Detalles"]
pag = [["menú", "x", "y", "z"], cab, fi(P + "1", "ANA PÉREZ", "500.00"), fi(P + "3", "LUIS MORA"), fi(P + "8", "NUEVO <b>UNO</b>"), fi(P + "8", "NUEVO"), fi("FAC-011-101-000000001", "WEB UNO"), fi("FAC-011-101-000000077", "WEB DOS"), fi("NCR-001-101-000000077", "NOTA"), fi(P + "7", "", f="")]
x = oneview.comparar(b, pag)
ok("OneView separa", ([f["secuencial"][-1] for f in x["nuevas"]], len(x["online"]), x["iguales"], x["otras"], x["incompletas"]) == (["8"], 1, 2, ["NCR-001-101-000000077"], 1), x)
ok("OneView saldo", x["cambiadas"][0]["cambios"] == {"saldo": [1150.0, 500.0], "cancelado": [0.0, 0.0]} or x["cambiadas"][0]["cambios"].get("saldo") == [1150.0, 500.0], x["cambiadas"]); ok("avisa las saltadas", [s[-1] for s in x["faltan"]] == ["5", "6", "7"], x["faltan"])
g = L(1)["guia"]; oneview.guardar(b, "J", pag); ok("OneView guarda", L(8)["cliente"] == "NUEVO <b>UNO</b>" and L(8)["total"] == 11.5 and L(1)["saldo"] == 500 and L(1)["guia"] == g)
n = len(b.reporte()); x = oneview.guardar(b, "J", pag); ok("OneView no duplica", len(b.reporte()) == n and not x["nuevas"] and not x["online"] and not x["cambiadas"], x)
ok("sin la casilla de más", oneview.entender([cab[1:], fi(P + "6", "Z")])[0][0]["cliente"] == "Z"); ok("sin títulos", oneview.entender([fi(P + "6", "Z")[1:]])[0][0]["total"] == 11.5)
otro = [["Fecha", "Cliente", "Secuencial", "Total"], ["15/12/2026", "Q", P + "6", "3"]]; ok("otro orden de columnas", (oneview.entender(otro)[0][0]["cliente"], oneview.entender(otro)[0][0]["total"]) == ("Q", 3))
ok("pegado", oneview.entender(oneview.filas_de_texto("\r\n".join("\t".join(f) for f in pag)))[0][0]["saldo"] == 500); falla("basura", Invalido, lambda: oneview.entender("hola")); ok("basura 2", oneview.entender([None, 3, [None], []]) == ([], 0))

# la misma factura llegando de muchas formas raras
L1 = ["", "26203063", P[:-8] + "00031633", "16/12/2026", "IVAN PAULINO PRUEBA", "BACUILIMA F.", "CR", "", "1,437.73", "0.00", "1,437.73", "65.66", "1,503.39", "0.00", "1,503.39", "Detalles"]
L2 = ["", "26203064", P[:-8] + "00031634", "16/12/2026", "JUSTO MANUEL DOS", "PUENTE P.", "CR", "", "390.11", "91.11", "299.00", "58.52", "357.52", "0.00", "357.52", "Detalles"]
CB = ["", "No.", "Secuencial", "Fecha de comprobante", "Razón social", "Agente", "Evento", "Secuencial recibo", "Base imponible", "Descuento", "Subtotal", "Impuesto", "Total", "Cancelado", "Saldo", "Detalles"]
con = lambda l, v: [v if x == l[2] else x for x in l]
formas = {"normal": [CB, L1, L2], "sin títulos": [L1[1:], L2[1:]], "con icono al lado": [CB, con(L1, L1[2] + " ver"), con(L2, "» " + L2[2])],
          "guiones raros": [CB, con(L1, L1[2].replace("-", "\u2011")), L2], "partido en dos líneas": [CB, con(L1, L1[2].replace("101-", "101-\n")), L2], "invisibles": [CB, con(L1, "\u200b" + L1[2] + "\ufeff"), L2],
          "solo espacios": oneview.filas_de_texto("\n".join("  ".join(x for x in l if x) for l in (CB, L1, L2))), "un solo espacio": oneview.filas_de_texto("\n".join(" ".join(x for x in l if x) for l in (CB, L1, L2))),
          "una casilla por línea": oneview.filas_de_texto("\n".join(x for l in (CB, L1, L2) for x in l)), "toda la página en una casilla": [[" ".join(x for l in (CB, L1, L2) for x in l if x), "a", "b", "c"]]}
for n, f in formas.items():
    g, inc = oneview.entender(f); ok("llega " + n, [(x["no"], x["secuencial"][-5:], x["fecha"], x["cliente"], x["agente"], x["evento"], x["descuento"], x["total"], x["saldo"]) for x in g] == [("26203063", "31633", "2026-12-16", "IVAN PAULINO PRUEBA", "BACUILIMA F.", "CR", 0, 1503.39, 1503.39), ("26203064", "31634", "2026-12-16", "JUSTO MANUEL DOS", "PUENTE P.", "CR", 91.11, 357.52, 357.52)] and inc == 0, (g, inc))
g, inc = oneview.entender(oneview.filas_de_texto("26202644 FAC-000-001-101- 000099628 16/12/2026 0703430000001 MARIO ANDRES PRUEBA A CREDITO Editar Eliminar Detalles Imprimir\n26202512 FAC-000-001-101-000031627 16/12/2026 0501940000001 EDWIN RAMIRO PRUEBA sí RECIBIDA AUTORIZADO ANULADO Editar Eliminar"))
ok("lista Facturación en texto", [(x["secuencial"][-5:], x["ruc"], x["cliente"], x["evento"]) for x in g] == [("99628", "0703430000001", "MARIO ANDRES PRUEBA", "CR"), ("31627", "0501940000001", "EDWIN RAMIRO PRUEBA", "ANULADO")], g)
x = oneview.comparar(b, [["hola", "mundo", "1", "2"]]); ok("si no entiende, muestra lo que llegó", x["muestra"] == {"total": 1, "filas": [["hola", "mundo", "1", "2"]]})

# --------------------------------------------------------------- respaldos
foto1 = foto(); nombre = os.path.basename(b.respaldar(obligar=True)); b.cambiar("J", "despachos", i, "bultos", "9"); os.rename(os.path.join(d, "Respaldos", nombre), os.path.join(d, "Respaldos", "respaldo_2020-01-01.db"))
b.restaurar("respaldo_2020-01-01.db"); ok("volver a un respaldo viejo", foto() == foto1); ok("guardó lo actual antes", any("antes-de-restaurar" in x["nombre"] for x in b.lista_respaldos())); falla("respaldo inventado", Invalido, lambda: b.restaurar("../../x.db"))
b.respaldar(obligar=True); b.cerrar()
with open(os.path.join(d, "x", "r.db"), "wb") as f: f.write(b"basura" * 9000)
b = Base(os.path.join(d, "x", "r.db"), os.path.join(d, "Respaldos")); ok("base dañada se recupera sola", bool(b.recuperada) and foto() == foto1); b.cerrar()
for e in ("", "-wal", "-shm"):
    with contextlib.suppress(OSError): os.remove(os.path.join(d, "x", "r.db" + e))
b = Base(os.path.join(d, "x", "r.db"), os.path.join(d, "Respaldos")); ok("base borrada se recupera sola", foto() == foto1)
c = sqlite3.connect(b.ruta); c.execute("ALTER TABLE online DROP COLUMN segmento"); c.commit(); c.close(); b.cerrar()
b = Base(b.ruta, os.path.join(d, "Respaldos")); ok("columna nueva no pierde datos", b.q("SELECT segmento, cliente FROM online")[0]["cliente"] == "WEB UNO"); b.cerrar()

# ---------------------------------------------------------------- servidor
app = servidor.App(os.path.join(d, "srv"), os.path.join(d, "docs")); s = servidor.crear(app, 0, "127.0.0.1"); threading.Thread(target=s.serve_forever, daemon=True).start(); puerto = s.server_address[1]
def ped(ruta, cuerpo=None, host="127.0.0.1", jat=True, galleta="", crudo=None):
    c = http.client.HTTPConnection("127.0.0.1", puerto, timeout=60); e = {"Host": f"{host}:{puerto}"} | ({"X-JAT": "1"} if jat else {}) | ({"Cookie": galleta} if galleta else {})
    c.request("POST" if cuerpo is not None or crudo else "GET", ruta, crudo or (json.dumps(cuerpo) if cuerpo is not None else None), e); r = c.getresponse(); t = r.read(); c.close()
    try: t = json.loads(t)
    except ValueError: pass
    return r.status, t, r.getheader("Set-Cookie")
ok("pantallas", all(ped(x, jat=False)[0] == 200 for x in ("/", "/app.js", "/estilo.css"))); ok("no sale de la carpeta", ped("/../datos.py", jat=False)[0] == 404)
ok("sin encabezado no entra", ped("/api/yo", jat=False)[0] == 404); ok("otra dirección pide clave", ped("/api/yo", host="192.168.1.9")[0] == 401 and ped("/api/yo", host="malo.com")[0] == 401)
with open(ruta, "rb") as f: ok("recibe el Excel", ped("/api/excel/importar", crudo=f.read())[0] == 200)
for _ in range(200):
    t = ped("/api/tarea")[1]
    if t["estado"] != "trabajando": break
    time.sleep(.1)
ok("lo trae", t["estado"] == "listo" and t["resultado"]["cuenta"]["facturas"] == 4, t); ok("deja respaldo y Excel", os.path.exists(os.path.join(app.docs, servidor.EXCEL_RESPALDO)) and app.base.lista_respaldos())
ped("/api/usuario", {"nombre": "Ana", "clave": "1234", "solo_ver": False}); ped("/api/usuario", {"nombre": "Leo", "clave": "5678", "solo_ver": True}); ok("clave corta", ped("/api/usuario", {"nombre": "Z", "clave": "1"})[0] == 400)
G = {}
for u, k in (("Ana", "1234"), ("Leo", "5678")): G[u] = ped("/api/entrar", {"nombre": u, "clave": k}, host="192.168.1.9")[2].split(";")[0]
R = lambda u, r, c=None: ped(r, c, host="192.168.1.9", galleta=G[u])
fs = R("Ana", "/api/reporte")[1]["filas"]; ok("compañero ve", len(fs) == 4); f4 = fs[0]
ok("compañero llena", R("Ana", "/api/cambiar", {"tabla": "despachos", "id": f4["id"], "campo": "guia", "valor": "LC1", "antes": None})[1]["fila"]["guia"] == "LC1"); ok("queda quién fue", R("Ana", "/api/historial")[1]["filas"][0]["quien"] == "Ana")
ok("conflicto avisa", ped("/api/cambiar", {"tabla": "despachos", "id": f4["id"], "campo": "guia", "valor": "LC2", "antes": None})[0] == 409)
ok("solo ver no cambia", R("Leo", "/api/cambiar", {"tabla": "despachos", "id": f4["id"], "campo": "guia", "valor": "X"})[0] == 403 and R("Leo", "/api/borrar", {"tabla": "clientes", "id": 1})[0] == 403 and R("Leo", "/api/reporte")[0] == 200)
ok("compañero no entra a ajustes", all(R("Ana", r, c)[0] == 403 for r, c in (("/api/ajustes", None), ("/api/usuario", {"nombre": "x", "clave": "9999"}), ("/api/restaurar", {"nombre": "x"}), ("/api/usuario/quitar", {"id": 1}), ("/api/excel/importar", {"a": 1}))))
ok("no cambia el total", ped("/api/cambiar", {"tabla": "facturas", "id": 1, "campo": "total", "valor": "1"})[0] == 400); ok("tabla inventada", ped("/api/cambiar", {"tabla": "usuarios", "id": 1, "campo": "nombre", "valor": "x"})[0] == 400 and ped("/api/lista?tabla=usuarios")[0] == 404)
ok("pedidos rotos", all(ped(*x)[0] in (400, 404) for x in (("/api/cambiar", {}), ("/api/linea?id=z",), ("/api/linea?id=999",), ("/api/nada",), ("/api/reporte?desde=x",), ("/api/oneview/comparar", {})))); ok("cuerpo roto", ped("/api/cambiar", crudo=b"{{{")[0] == 400)
ok("serie a factura", ped("/api/serie/poner", {"id": f4["id"], "serie": "s002"})[0] == 200 and ped(f"/api/linea?id={f4['id']}")[1]["series"][0]["serie"] == "S002"); ok("serie ya usada", ped("/api/serie/poner", {"id": fs[1]["id"], "serie": "S002"})[1]["ocupadas"][0]["factura"] == f4["secuencial"]); ok("serie que no existe", ped("/api/serie/poner", {"id": f4["id"], "serie": "NO"})[1]["faltan"] == ["NO"])
ped("/api/serie/quitar", {"id": ped(f"/api/linea?id={f4['id']}")[1]["series"][0]["id"]}); ok("serie libre otra vez", ped("/api/lista?tabla=series&filtro=libres")[1]["total"] == 1)
ok("Excel sale", ped("/api/excel")[1][:2] == b"PK"); ok("filtro sin guía", ped("/api/reporte?filtro=sin_guia")[1]["cuenta"]["sin_guia"] == ped("/api/reporte?filtro=sin_guia")[1]["total"])
pp = ped("/api/reporte?papel=1")[1]; ok("papel: todas y de vieja a nueva", len(pp["filas"]) == pp["total"] == 4 and pp["filas"][0]["secuencial"] < pp["filas"][-1]["secuencial"])
# guías PDF: PDF de verdad, hechos a mano con lo mínimo
from reporte_jat import guias
gc = os.path.join(d, "Guía Servientrega", "2026"); os.makedirs(gc)
def pdf(nombre, texto):
    c = ("BT /F1 12 Tf 14 TL 50 700 Td " + " T* ".join(f"({x}) Tj" for x in texto.split("\n")) + " ET").encode("latin-1"); o = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>", b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 600 800]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>", b"<</Length %d>>stream\n%s\nendstream" % (len(c), c), b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>"]
    s, pos = b"%PDF-1.4\n", []
    for k, x in enumerate(o, 1): pos.append(len(s)); s += b"%d 0 obj\n%s\nendobj\n" % (k, x)
    x = len(s); s += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % q for q in pos) + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % x
    open(os.path.join(gc, nombre), "wb").write(s)
app.base.crear("J", "facturas", {"secuencial": "FAC-000-001-101-000031777", "cliente": "SONIDO ANDINO"}); fx = app.base.q("SELECT id FROM facturas WHERE secuencial LIKE '%31777'")[0]["id"]; gx = app.base.crear("J", "despachos", {"factura_id": fx})
hoy = dt.date.today(); pdf("31777 SONIDO ANDINO.pdf", f"SERVIENTREGA Guia No. 730123456 Fecha {hoy:%d/%m/%Y} RUC 0190123456001 Tel 0991234567 Factura 000031777"); pdf("31777 OTRA EMPRESA.pdf", "LC11112222"); pdf("FAC-000-001-101-000000001 ANA.pdf", "LC12345678"); pdf("FAC-000-001-101-000000002 TIENDA.pdf", "LC55556666"); pdf("EGR-001 X.pdf", "730999999"); pdf("FAC-000-001-101-000000003.pdf", "solo letras, sin numero de envio"); open(os.path.join(gc, "roto FAC-000-001-101-000000003.pdf"), "wb").write(b"%PDF basura"); pdf("FAC-011-101-000000001 WEB.pdf", "730555555")
ok("carpeta inventada", ped("/api/guias/carpeta", {"carpeta": d + "/nada"})[0] == 400 and ped("/api/guias/carpeta", {"carpeta": ""})[0] == 400 and ped("/api/guias/cotejar", {})[0] == 400); ok("encuentra la carpeta", [os.path.basename(q) for q in guias.buscar_carpetas([d])] == [str(dt.date.today().year), "Guía Servientrega"][0 if dt.date.today().year == 2026 else 1:]); ok("compañero no la cambia", R("Ana", "/api/guias/carpeta", {"carpeta": gc})[0] == 403)
ped("/api/guias/carpeta", {"carpeta": os.path.dirname(gc)}); antes_pdf = {a: open(os.path.join(gc, a), "rb").read() for a in os.listdir(gc)}
def coteja():
    ped("/api/guias/cotejar", {"dias": 45})
    for _ in range(200):
        z = ped("/api/guias")[1]
        if z["estado"] != "trabajando": return z["resultado"]
        time.sleep(.05)
app.base.cambiar("J", "online", app.base.q("SELECT id FROM online WHERE cliente='WEB UNO'")[0]["id"], "guia", "730000007"); z = coteja(); ok("guía lista para poner", [(i["secuencial"][-5:], i["guia"], i["fecha"]) for i in z["poner"]] == [("31777", "730123456", hoy.isoformat())], z["poner"]); ok("coincide, distinta, sin factura", (z["coinciden"], [i["secuencial"][-1] for i in z["distintas"]], [i["archivo"] for i in z["sin_factura"]], z["egresos"]) == (1, ["2", "1"] if len(z["distintas"]) == 2 and z["distintas"][0]["secuencial"][-1] == "2" else [i["secuencial"][-1] for i in z["distintas"]], ["31777 OTRA EMPRESA.pdf"], 1), z); ok("ilegibles avisan", len(z["ilegibles"]) == 2, z["ilegibles"]); ok("venta online distinta", any(i["tabla"] == "online" for i in z["distintas"]))
ok("cotejar no escribe nada", not app.base.linea(gx)["guia"]); ok("solo ver no pone guías", R("Leo", "/api/guias/poner", {"guias": z["poner"]})[0] == 403)
ok("pone la guía", ped("/api/guias/poner", {"guias": z["poner"]})[1]["hechas"] == 1 and (app.base.linea(gx)["guia"], app.base.linea(gx)["fecha_guia"]) == ("730123456", hoy.isoformat())); app.base.cambiar("Ana", "despachos", gx, "guia", "LC77777777"); ok("no pisa la de otra persona", ped("/api/guias/poner", {"guias": z["poner"]})[1]["saltadas"] and ped("/api/guias/poner", {"guias": [z["poner"][0] | {"guia": "X"}]})[0] == 400)
app.base.cambiar("Ana", "despachos", gx, "guia", "730123456"); z = coteja(); ok("luego coincide", z["coinciden"] == 2 and not z["poner"]); os.remove(os.path.join(gc, "31777 SONIDO ANDINO.pdf")); ok("avisa guía sin PDF", "FAC-000-001-101-000031777" in [i["secuencial"] for i in coteja()["sin_pdf"]]); ok("los PDF quedan intactos", all(open(os.path.join(gc, a), "rb").read() == antes_pdf[a] for a in os.listdir(gc)))
# formatos reales de LAAR, Servientrega y la factura Ride, con datos inventados
pdf("X laar.pdf", "REMITENTE: BODEGA\nLC56000001\nDESTINO: SONIDO ANDINO\nFAC-000-001-101-000031777\nPESO: 10.83 KG, PKGS: 0\nPIEZAS\n1/3\nCARGA - 12/15/2026 3:48:13 PM")
l = guias.leer_pdf(os.path.join(gc, "X laar.pdf")); ok("LAAR: peso por pieza por piezas", (l["peso"], l["bultos"], l["guias"], l["fechas"], l["facturas"]) == (32.5, "3/3", ["LC56000001"], ["2026-12-15"], ["FAC-000-001-101-000031777"]), l)
pdf("31777 SONIDO.pdf", "15-Dec-2026   4:36 p.m.Fecha emisión:\n*748000001*NORMAL\nDestino:\nQUITO SURPalet Lo cubre: Piezas:\n 2 CL QUITO\nNombre: SONIDO ANDINO\nV. Mercancía $287,93\nPeso (Liq): Peso (Kg):  8 \nCI / RUC: 1700000000001")
l = guias.leer_pdf(os.path.join(gc, "31777 SONIDO.pdf")); ok("Servientrega: peso, piezas y fecha", (l["peso"], l["bultos"], l["guias"], l["fechas"]) == (8, "2/2", ["748000001"], ["2026-12-15"]), l)
for c in ("guia", "peso", "bultos", "fecha_guia"): app.base.cambiar("J", "despachos", gx, c, None)
os.remove(os.path.join(gc, "31777 SONIDO.pdf")); z = coteja(); ok("LAAR sin nombre útil: usa la factura escrita adentro", [(i["archivo"], i["peso"]) for i in z["poner"]] == [("X laar.pdf", 32.5)], z["poner"]); app.base.cambiar("J", "despachos", gx, "peso", 31); ped("/api/guias/poner", {"guias": z["poner"]}); x = app.base.linea(gx); ok("tu peso manda, lo vacío se llena", (x["guia"], x["peso"], x["bultos"]) == ("LC56000001", 31, "3/3"))
app.base.cambiar("J", "despachos", gx, "bultos", None); z = coteja(); ok("completa solo lo que falta", [(i.get("peso"), i["bultos"], i.get("completa")) for i in z["poner"]] == [(None, "3/3", True)], z["poner"])
app.base.cambiar("J", "despachos", gx, "guia", None); pdf("X laar.pdf", "LC56000001\nPARA PEDRO GOMEZ"); os.rename(os.path.join(gc, "X laar.pdf"), os.path.join(gc, "FAC-000-001-101-000031777.pdf")); z = coteja(); ok("PDF mal nombrado se marca", "otro nombre" in z["poner"][0].get("ojo", ""), z["poner"]); os.remove(os.path.join(gc, "FAC-000-001-101-000031777.pdf"))
import base64
RI = "R.U.C. 0190000000001\nFACTURA\nNo. 001-101-000031777\nFecha Emisión 01/12/2026\nRazón Social / Nombres y SONIDO ANDINO\nIdentificación 1700000000001\nTotal sin Impuestos 56.09\nTotal Descuento 0.00\nValor Total 64.50\nInformación\nDirecciónCALLE UNO y CALLE DOS QUITO -\nPICHINCHA\nTeléfono:\nEmail\n09984762\ncorreo-1@ejemplo.com\nConcepto"
pdf("ride.pdf", RI); rd = base64.b64encode(open(os.path.join(gc, "ride.pdf"), "rb").read()).decode(); os.remove(os.path.join(gc, "ride.pdf"))
ok("factura Ride", ped("/api/factura/pdf", {"pdf": rd})[1]["estado"] == "guardada"); c = app.base.q("SELECT * FROM clientes WHERE razon='SONIDO ANDINO'")[0]; ok("cliente nuevo con sus datos; teléfono cortado no entra", (c["ruc"], c["direccion"], c["ciudad"], c["correo"], c["telefono"]) == ("1700000000001", "CALLE UNO y CALLE DOS", "QUITO", "correo-1@ejemplo.com", None), c)
ok("valores vacíos completados", (app.base.linea(gx)["total"], app.base.linea(gx)["impuesto"]) == (64.5, 8.41)); ok("otra vez no cambia nada", ped("/api/factura/pdf", {"pdf": rd})[1]["estado"] == "igual"); app.base.cambiar("J", "clientes", c["id"], "direccion", "LA BUENA"); app.base.cambiar("J", "clientes", c["id"], "correo", None); ped("/api/factura/pdf", {"pdf": rd}); c = app.base.q("SELECT * FROM clientes WHERE razon='SONIDO ANDINO'")[0]; ok("nunca pisa tu dirección de envío", (c["direccion"], c["correo"]) == ("LA BUENA", "correo-1@ejemplo.com"))
ok("PDF que no es factura", ped("/api/factura/pdf", {"pdf": base64.b64encode(b"%PDF x").decode()})[1]["estado"] == "no_es" and ped("/api/factura/pdf", {"pdf": "??"})[0] == 400)
app.base.cambiar("J", "clientes", c["id"], "ruc", "700000000001")
LF = [["", "No. comprobante", "Secuencial", "Fecha de comprobante", "No. identificación", "Razón social", "Autorizado por el SRI", "Estado de recepción", "Estado de autorización", "Evento", "", ""], ["", "26202644", "FAC-000-001-101-\n000031777", "01/12/2026", "0700000000001", "SONIDO ANDINO", "", "", "", "A\nCREDITO", "Editar", "Eliminar"], ["", "26202645", "FAC-000-001-101-000031778", "16/12/2026", "0700000000009", "CLIENTE FLAMANTE", "sí", "RECIBIDA", "AUTORIZADO", "ANULADO", "Editar", "Eliminar"]]
x = ped("/api/oneview/comparar", {"filas": LF})[1]; ok("lista Facturación de OneView", ([f["secuencial"][-5:] for f in x["nuevas"]], x["nuevas"][0]["evento"], len(x["clientes"])) == (["31778"], "ANULADO", 2), x)
ped("/api/oneview/guardar", {"filas": LF}); ok("RUC con su cero y cliente nuevo", {c["ruc"] for c in app.base.q("SELECT ruc FROM clientes WHERE razon IN ('SONIDO ANDINO','CLIENTE FLAMANTE')")} == {"0700000000001", "0700000000009"}); x = ped("/api/oneview/comparar", {"filas": LF})[1]; ok("segunda vez nada nuevo", not (x["nuevas"] or x["cambiadas"] or x["clientes"]), x)
with app.base.cambio() as con: con.execute("DELETE FROM facturas WHERE secuencial LIKE '%31778'"); con.execute("DELETE FROM clientes WHERE razon IN ('SONIDO ANDINO','CLIENTE FLAMANTE')"); app.base._reporte = None
# modo principal: solo las que no tienen guía, en toda la carpeta, sin abrir las demás
def solo():
    ped("/api/guias/cotejar", {"dias": 0})
    for _ in range(200):
        z = ped("/api/guias")[1]
        if z["estado"] != "trabajando": return z["resultado"]
        time.sleep(.05)
app.base.crear("J", "facturas", {"secuencial": "FAC-000-001-101-000031778", "cliente": "CASA LIRA"}); fy = app.base.q("SELECT id FROM facturas WHERE secuencial LIKE '%31778'")[0]["id"]; gy = app.base.crear("J", "despachos", {"factura_id": fy})
for c in ("guia", "peso", "bultos", "fecha_guia"): app.base.cambiar("J", "despachos", gx, c, None)
ok("llaves", guias.llave("FAC-000-001-101-000031777") == guias.llave("FAC-001-001-101-000031777") == guias.llave("001-101-000031777") == guias.llave("FAC-000-001-101-00031777") == ("001", "101", 31777) and guias.llave("FAC-012-101000002703") == ("012", "101", 2703) and guias.llave("EGR-001-001-101-000031777") is None and guias.llave("FAC-000-001-101-0003177") is None)
VJ = "730222333\n08/Jan/2026\nREMITENTE\nNombreSONIDO ANDINO CASA LIRA\nL|ALT|A0|0|0 P.F.|P.Ver|Piezas16|  |1/3V. M|V. A$65.8|$0"
viejo = os.path.join(gc, "FAC-000-001-101-000031777 FAC-000-001-101-000031778 SONIDO Y CASA LIRA.pdf"); pdf(os.path.basename(viejo), VJ); os.utime(viejo, (time.time() - 340 * 86400,) * 2)
pdf("EGR-001-001-101-000031778 X.pdf", "730888888"); z = solo(); ok("una guía para dos facturas, aunque sea vieja", [(i["secuencial"][-5:], i["guia"], i["peso"], i["bultos"], i["fecha"], i["juntas"]) for i in z["poner"]] == [("31777", "730222333", 16, "3/3", "2026-01-08", 2), ("31778", "730222333", 16, "3/3", "2026-01-08", 2)], z["poner"])
ok("un egreso no se confunde con factura", z["egresos"] == 2 and "EGR" not in str(z["poner"]), (z["egresos"], z["pdf"])); os.remove(viejo)
GR = "GRM-000-001-101-000019229\nFecha de comprobante 01/04/2026\nComprobante GUIA DE REMISION\nSecuencial\n001-101-000031777\nSONIDO ANDINO"
pdf("FAC-000-001-101-000031777 SONIDO ANDINO.pdf", GR); pdf("FAC-000-001-101-000031778 CASA LIRA.pdf", "FACTURA001-101-000031778 Clave de acceso 0209 CASA LIRA"); z = solo(); ok("guía de remisión GRM", (z["poner"][0]["guia"], z["poner"][0]["fecha"], z["poner"][0].get("ojo")) == ("GRM-000-001-101-000019229", "2026-04-01", None), z["poner"]); ok("factura guardada como guía se explica", "factura" in z["ilegibles"][0]["otro"], z["ilegibles"])
ped("/api/guias/poner", {"guias": z["poner"]}); ok("GRM es Tecnodigi", app.base.linea(gx)["transporte_f"] == "TECNODIGI CIA LTDA")
os.remove(os.path.join(gc, "FAC-000-001-101-000031778 CASA LIRA.pdf")); ok("dice cuáles no tienen PDF", "FAC-000-001-101-000031778" in [i["secuencial"] for i in solo()["no_hay"]]); os.remove(os.path.join(gc, "FAC-000-001-101-000031777 SONIDO ANDINO.pdf")); os.remove(os.path.join(gc, "EGR-001-001-101-000031778 X.pdf"))
with app.base.cambio() as con: con.execute("DELETE FROM facturas WHERE id=?", (fy,)); app.base._reporte = None
app.base.borrar("J", "despachos", app.base.crear("J", "despachos", {"factura_id": fx}))
with app.base.cambio() as con: con.execute("DELETE FROM facturas WHERE id=?", (fx,)); app.base._reporte = None
# cotejo automático: registra sola la segura, deja la dudosa, respeta al que deshace
for a_ in os.listdir(gc): os.remove(os.path.join(gc, a_))
fa = {}
for n_, c_ in ((31801, "MARIA ELENA PRUEBA LOJA"), (31802, "PEDRO LUIS MUESTRA PAZ"), (31803, "ROSA INES EJEMPLO RIOS"), (31804, "LUIS ALBERTO MODELO SOL")):
    q_ = app.base.crear("J", "facturas", {"secuencial": f"FAC-000-001-101-0000{n_}", "cliente": c_}); fa[n_] = (app.base.crear("J", "despachos", {"factura_id": q_}), q_)
app.base.cambiar("J", "despachos", fa[31804][0], "guia", "0")
on_ = {t: app.base.crear("J", "online", {"fecha": "2026-12-01", "serie": t, "cliente": c_}) for t, c_ in (("VENTAS ONLINE FAC-012-101-000099775", "DANIEL PRUEBA GUERRA"), ("EGR-001-001-101-000099062", "TT GYE LOCAL PRUEBA"), ("COMPRAS PUBLICAS 2026-04-11", "PAOLA EJEMPLO INGA"))}
pdf("FAC-000-001-101-000031801 MARIA.pdf", "748111801 MARIA ELENA PRUEBA LOJA"); pdf("FAC-000-001-101-000031802 PEDRO.pdf", "748111802 OTRA PERSONA DISTINTA"); pdf("DEVOLUCION DE MERCADERIA FAC-000-001-101-000031803 ROSA.pdf", "748111803 ROSA INES EJEMPLO RIOS"); pdf("FAC-000-001-101-000031804 LUIS.pdf", "748111804 LUIS ALBERTO MODELO SOL")
pdf("VENTAS ONLINE FAC-012-101-000099775 DANIEL.pdf", "748199775 DANIEL PRUEBA GUERRA"); pdf("EGR-001-001-101-99062 TT GYE.pdf", "748199062 TT GYE LOCAL PRUEBA"); pdf("COMPRAS PUBLICAS 2026-04-11 PAOLA EJEMPLO INGA.pdf", "748199411 PAOLA EJEMPLO INGA")
gg = lambda n_: app.base.linea(fa[n_][0])["guia"]; go_ = lambda: [app.base.q("SELECT guia FROM online WHERE id=?", i)[0]["guia"] for i in on_.values()]
app.base.poner_ajuste("guias_auto", "0"); ok("apagado no registra", app.guias.automatico() == 0 and not gg(31801)); ped("/api/guias/auto", {"si": True})
ok("registra solas las seguras", (app.guias.automatico(), gg(31801), gg(31804)) == (5, "748111801", "748111804") and go_() == ["748199775", "748199062", "748199411"], (gg(31801), gg(31804), go_()))
ok("las dudosas se revisan", not gg(31802) and not gg(31803) and ped("/api/pulso")[1]["guias"] == 2 and len(ped("/api/guias")[1]["solas"]) == 5, app.guias.resultado["poner"])
hd = app.base.q("SELECT id FROM historial WHERE quien=? AND fila=? AND tabla='despachos' AND campo='guia'", guias.AUTO, fa[31801][0])[0]["id"]; ped("/api/deshacer", {"id": hd}); app.guias.automatico(); ok("si se deshace, no insiste", not gg(31801), gg(31801))
app.base.cambiar("J", "despachos", fa[31801][0], "guia", "748111802"); app.base.cambiar("J", "despachos", fa[31802][0], "guia", None); app.guias.automatico(); ok("guía ya usada en otra factura no se repite", not gg(31802))
ok("y avisa la del PDF que nadie tiene", [(i["secuencial"][-5:], i["guia"]) for i in app.guias.resultado["distintas"]] == [("31801", "748111801")], app.guias.resultado["distintas"])
for a_ in os.listdir(gc): os.remove(os.path.join(gc, a_))
with app.base.cambio() as con:
    for x_, y_ in fa.values(): con.execute("DELETE FROM despachos WHERE id=?", (x_,)); con.execute("DELETE FROM facturas WHERE id=?", (y_,))
    for x_ in on_.values(): con.execute("DELETE FROM online WHERE id=?", (x_,))
    app.base._reporte = None
# series: como se anotan en la factura de papel, sin el 21
nu = lambda s, **k: {"teclado": "psr-e483", "serie": s, "ingreso": "2026-12-16", **k}
cr = ped("/api/serie/crear", {"filas": [nu("21YHZZ99034"), nu("21YHZZ99032", numero="11"), nu("21YHZZ99041"), nu("21YEZZ91034"), nu("22YEZZ91034"), nu("21yhzz99034"), {"serie": "SOLA"}]})[1]
ok("ingreso de varias, repetida y sin teclado avisan", (len(cr["ids"]), len(cr["repetidas"]), len(cr["mal"]), cr["teclados_nuevos"]) == (5, 1, 1, ["PSR-E483"]), cr)
pon_ = lambda **k: ped("/api/serie/poner", {"id": f4["id"], **k})[1]; suyas = lambda i=f4["id"]: [x["serie"] for x in ped(f"/api/linea?id={i}")[1]["series"]]
ok("corta con guion y cero tachado", pon_(serie="- YHZZ99Ø34")["puestas"][0]["serie"] == "21YHZZ99034"); ok("O por cero", pon_(serie="yhzz99O32")["puestas"][0]["serie"] == "21YHZZ99032")
v = pon_(serie="YHZZ99041\nYEZZ91034"); ok("dos pegadas: una entra, la dudosa se pregunta", [x["serie"] for x in v["puestas"]] == ["21YHZZ99041"] and len(v["varias"][0]["opciones"]) == 2, v)
pon_(serie_id=v["varias"][0]["opciones"][0]["id"]); ok("las cuatro en la factura", len(suyas()) == 4 and v["fila"]["series"][-1]["serie"] == "21YHZZ99041", suyas())
fila = app.base.q("SELECT * FROM series WHERE serie='21YHZZ99032'")[0]; ok("factura, cliente y envío como la hoja", (fila["factura"], fila["cliente"]) == (f4["secuencial"], app.base.linea(f4["id"])["cliente"]) and fila["envio"], fila)
otra_ = next(x for x in fs if x["secuencial"] != f4["secuencial"]); q = ped("/api/serie/poner", {"id": otra_["id"], "serie": "YHZZ99032"})[1]["ocupadas"][0]; ok("ocupada no se mueve sola", "21YHZZ99032" in suyas())
ped("/api/serie/poner", {"id": otra_["id"], "serie_id": q["id"], "mover": True}); ok("se mueve si lo pide", "21YHZZ99032" in suyas(otra_["id"]) and "21YHZZ99032" not in suyas())
ok("no registrada se registra con el teclado", pon_(serie="21YXXX00001")["faltan"] == ["21YXXX00001"] and pon_(serie="21YXXX00001", teclado="psr-e583")["puestas"][0]["teclado"] == "PSR-E583")
C_ = lambda i, v: ped("/api/cambiar", {"tabla": "series", "id": i, "campo": "factura", "valor": v, "antes": app.base.q("SELECT factura FROM series WHERE id=?", i)[0]["factura"]}); libre = cr["ids"][3]
ok("factura que no existe", C_(libre, "987654")[0] == 400); ok("egreso queda igual", C_(libre, "EGR-000-001-110-12")[1]["fila"]["factura"] == "EGR-000-001-110-12")
with app.base.cambio() as con: con.execute("INSERT INTO facturas(secuencial,cliente,busca) VALUES('FAC-000-001-101-000099628','DE LA FOTO','X')")
z = C_(libre, "99628")[1]["fila"]; ok("número corto en la hoja de series", (z["factura"], z["cliente"]) == ("FAC-000-001-101-000099628", "DE LA FOTO"), z); z = C_(libre, "")[1]["fila"]; ok("vaciar la factura la deja libre", not (z["factura"] or z["cliente"] or z["envio"]))
ok("hoja en orden con lo nuevo abajo", ped("/api/lista?tabla=series&orden=excel&desde=fin")[1]["filas"][-1]["serie"] == "21YXXX00001"); ok("solo ver no pone series", R("Leo", "/api/serie/crear", {"filas": []})[0] == 403)
with app.base.cambio() as con: con.execute("DELETE FROM facturas WHERE cliente='DE LA FOTO'"); con.execute("DELETE FROM series WHERE id>=?", (cr["ids"][0],)); app.base._reporte = None
# crear guía: datos para LAAR y número de regreso
from reporte_jat import crear_guia as cg
for t, e in {"AV PRIMERA SN y CALLE SEGUNDA": ("AV PRIMERA", "SN", "CALLE SEGUNDA", ""), "CALLE 10 DE MARZO Y CALLE TERCERA": ("CALLE 10 DE MARZO", "", "CALLE TERCERA", ""), "CALLE CUARTA 10-11 ENTRE QUINTA Y SEXTA": ("CALLE CUARTA", "10-11", "QUINTA Y SEXTA", ""), "OFICINA DE LAAR": ("OFICINA DE LAAR", "", "", ""), "": ("", "", "", "")}.items(): ok("dirección " + t, cg.partir_direccion(t) == e, cg.partir_direccion(t))
ok("teléfonos", (cg.telefonos("072-000-111 • 95-000-2222"), cg.telefonos("593991112223"), cg.telefonos(None)) == (("072000111", "0950002222"), ("0991112223",) * 2, ("", "")))
ok("RUC sin cero", (cg.ruc_completo("702222333001"), cg.ruc_completo("702222333"), cg.ruc_completo("5"), cg.ruc_completo("C.I. 0702222333"), cg.ruc_completo("070222233-3"), cg.ruc_completo("ab 12345")) == ("0702222333001", "0702222333", "", "0702222333", "0702222333", "AB12345"))
ped("/api/oneview/guardar", {"filas": [["1", "FAC-000-001-101-000000090", "16/12/2026", "GUIA NUEVA", "A", "CR", "", "1", "0", "1", "0", "1", "0", "1"]]})
gi = next(x["id"] for x in app.base.reporte() if x["cliente"] == "GUIA NUEVA"); gx = {"id": gi, "nombre": "GUIA NUEVA", "ruc": "0102030405", "ciudad": "QUITO", "calle": "AV UNO", "numero": "1-2", "secundaria": "DOS", "telefono": "022345678", "celular": "0991112223", "correo": "a@b.ec", "contenido": "INSTRUMENTOS MUSICALES", "tamano": "Mixto", "comentario": "FAC", "peso": "55,6", "bultos": "5"}
ok("sin guía preparada avisa", ped("/api/guia/pendiente")[0] == 400); ok("falta algo, no guarda nada", all(ped("/api/guia/preparar", gx | x)[0] == 400 for x in ({"peso": ""}, {"bultos": "x"}, {"celular": ""}, {"tamano": ""}, {"peso": "8"})) and app.base.linea(gi)["peso"] is None)
ok("prepara", ped("/api/guia/preparar", gx)[0] == 200); pe = ped("/api/guia/pendiente")[1]; gl = app.base.linea(gi)
ok("peso, bultos y transporte al reporte", (gl["peso"], gl["bultos"], gl["transporte_f"], pe["peso"], pe["bultos"], pe["servicio"]) == (55.6, "5/5", "LAAR COURIER", "55.60", 5, "CARGA"), pe)
cn = app.base.q("SELECT * FROM clientes WHERE razon='GUIA NUEVA'"); ok("cliente nuevo queda guardado", len(cn) == 1 and (cn[0]["direccion"], cn[0]["correo"]) == ("AV UNO 1-2 Y DOS", "a@b.ec"), cn)
gd = ped(f"/api/guia/datos?id={gi}")[1]; ok("la próxima vez se llena solo", [gd[k] for k in ("ruc", "ciudad", "calle", "numero", "secundaria", "telefono", "celular", "bultos")] == ["0102030405", "QUITO", "AV UNO", "1-2", "DOS", "022345678", "0991112223", 5], gd)
ok("busca destinatario por cédula y nombre", all(ped("/api/guia/clientes?texto=" + t)[1]["filas"][0]["nombre"] == "GUIA NUEVA" for t in ("0102030405", "guia%20nue")))
cr_ = lambda g, d: ped("/api/guia/creada", {"guia": g, "destino": d})[0]
ok("etiqueta de otro no entra", (cr_("LC50000001", "OTRO"), cr_("56885952", "GUIA NUEVA"), cr_("LC50000001", "")) == (400, 400, 400)); ok("etiqueta suya entra", cr_("LC50000001", "GUIA NUEVA") == 200 and app.base.linea(gi)["guia"] == "LC50000001" and cr_("LC50000001", "GUIA NUEVA") == 200)
ok("no cambia una guía ya puesta", cr_("LC56885953", "GUIA NUEVA") == 400 and ped("/api/guia/preparar", gx)[0] == 400); ok("solo ver no crea guía", R("Leo", "/api/guia/preparar", gx)[0] == 403)
with app.base.cambio() as con: con.execute("DELETE FROM despachos WHERE id=?", (gi,)); con.execute("DELETE FROM facturas WHERE cliente='GUIA NUEVA'"); con.execute("DELETE FROM clientes WHERE razon='GUIA NUEVA'"); app.base._reporte = None
# Servientrega, egresos y ventas online
ok("nombres", [cg.partir_nombre(x) for x in ("MARIO ANDRES PRUEBA EJEMPLO", "EMPRESA SA - Juan Carlos Prueba Ejemplo", "ANA DE LA CRUZ", "CCI")] == [("MARIO ANDRES PRUEBA EJEMPLO", "MARIO ANDRES", "PRUEBA EJEMPLO"), ("EMPRESA SA", "Juan Carlos", "Prueba Ejemplo"), ("ANA DE LA CRUZ", "ANA", "DE LA CRUZ"), ("CCI", "CCI", "CCI")], [cg.partir_nombre(x) for x in ("ANA DE LA CRUZ", "CCI")])
ok("nombre del PDF sirve en Windows", cg.nombre_pdf("EGR-1", 'A/B: "C" ') == "EGR-1 A B C")
sx = gx | {"id": 0, "tabla": "online", "documento": "EGR-001-001-101-000025097", "nombre": "TT GYE", "peso": "262.70", "bultos": "18", "valor": "10000", "transporte": "SERVIENTREGA", "tamano": "", "secundaria": ""}
ok("Servientrega pide valor y documento", ped("/api/guia/preparar", sx | {"valor": ""})[0] == 400 and ped("/api/guia/preparar", sx | {"documento": ""})[0] == 400 and not app.base.q("SELECT 1 FROM online WHERE serie=?", sx["documento"]))
ok("Servientrega exige cédula o RUC bien escrito", all(ped("/api/guia/preparar", sx | {"ruc": n})[0] == 400 for n in ("", "12345", "01020304055")) and "cédula" in ped("/api/guia/preparar", sx | {"ruc": ""})[1]["error"] and not app.base.q("SELECT 1 FROM online WHERE serie=?", sx["documento"]))
with app.base.cambio() as con: con.execute("DELETE FROM clientes WHERE razon='SIN CERO'")
cz = app.base.crear("J", "clientes", {"razon": "SIN CERO", "ruc": "702222333001", "ciudad": "LOJA"})
ok("la cédula encuentra al que está con RUC o sin cero", all([x["nombre"] for x in ped("/api/guia/clientes?texto=" + t)[1]["filas"]] == ["SIN CERO"] for t in ("0702222333", "0702222333001", "702222333")))
with app.base.cambio() as con: con.execute("DELETE FROM clientes WHERE razon='SIN CERO'")
so = ped("/api/guia/preparar", sx); oi = so[1]["id"]; of = app.base.q("SELECT * FROM online WHERE id=?", oi)[0]; pe = ped("/api/guia/pendiente")[1]
ok("cédula y RUC de cada quien", (pe["ids"], cg.identificaciones("0702222333001"), cg.identificaciones("0190123456001"), cg.identificaciones("AB12345"), cg.identificaciones("")) == (["0102030405", "0102030405001"], ["0702222333", "0702222333001"], ["0190123456001"], ["AB12345"], []), pe)
ok("el egreso queda en Ventas online", (of["serie"], of["cliente"], of["peso"], of["bultos"], of["transporte"], of["ciudad"]) == (sx["documento"], "TT GYE", 262.7, "18/18", "SERVIENTREGA", "QUITO") and so[1]["pdf"] == "EGR-001-001-101-000025097 TT GYE", of)
ok("datos para la página", (pe["valor"], pe["peso"], pe["producto"], pe["tel1"], pe["tel2"], pe["direccion"]) == ("10000", "262.70", "MERCANCIA INDUSTRIAL", "0991112223", "022345678", "AV UNO 1-2"), pe)
ok("no repite el egreso", ped("/api/guia/preparar", sx)[0] == 400)
ok("otro documento no entra", ped("/api/guia/creada", {"guia": "748999101", "documento": "EGR-OTRO"})[0] == 400 and ped("/api/guia/creada", {"guia": "LC56885999", "destino": "TT GYE"})[0] == 400)
ok("número de Servientrega entra", ped("/api/guia/creada", {"guia": "748999101", "documento": sx["documento"]})[1].get("pdf") == "EGR-001-001-101-000025097 TT GYE" and app.base.q("SELECT guia FROM online WHERE id=?", oi)[0]["guia"] == "748999101")
ok("ya hecha, pide preparar la siguiente", "ya tiene la guía" in ped("/api/guia/pendiente")[1]["error"])
with app.base.cambio() as con: con.execute("DELETE FROM online WHERE id=?", (oi,)); con.execute("DELETE FROM clientes WHERE razon='TT GYE'"); app.base._reporte = None
# trabajar como en Excel: pegar en tabla facturas, ver saltos, deshacer
P0 = "FAC-000-001-101-000000"; linea = lambda n, c: ["9", f"{P0}{n:03d}", "16/12/2026", c, "AG A.", "CR", "", "10.00", "0.00", "10.00", "1.50", "11.50", "0.00", "11.50", "Detalles"]
g = ped("/api/oneview/guardar", {"filas": [linea(20, "SALTO UNO"), linea(22, "SALTO DOS")]})[1]; t = ped("/api/facturas")[1]
ok("tabla facturas en orden, con saltos", (t["filas"][-1]["secuencial"], t["ultima"], "FAC-000-001-101-000000021" in t["saltos"], "FAC-000-001-101-000000020" in t["saltos"]) == (P0 + "022", P0 + "022", True, False), t["saltos"][:5])
e = ped("/api/reporte?orden=excel&desde=fin")[1]; ok("reporte como la hoja: lo nuevo abajo", e["filas"][-1]["cliente"] == "SALTO DOS" and e["filas"][0]["secuencial"] < e["filas"][-1]["secuencial"] and e["desde"] == 0)
hoy_ = dt.date.today(); app.base.cambiar("J", "facturas", g["ids"][0], "fecha", hoy_.isoformat()); ok("una factura de hoy sale en De hoy aunque no tenga guía", "SALTO UNO" in [x["cliente"] for x in ped("/api/reporte?filtro=hoy")[1]["filas"]])
app.base.cambiar("J", "despachos", next(x["id"] for x in app.base.reporte() if x["cliente"] == "SALTO DOS"), "peso", 3)
ok("solo ver no quita", R("Leo", "/api/oneview/quitar", {"facturas": g["ids"], "online": []})[0] == 403); ok("deshacer lo pegado respeta lo ya llenado", ped("/api/oneview/quitar", {"facturas": g["ids"], "online": []})[1]["quitadas"] == 1 and [x["cliente"] for x in app.base.reporte() if "SALTO" in (x["cliente"] or "")] == ["SALTO DOS"])
hq = next(x["id"] for x in ped("/api/historial")[1]["filas"] if x["accion"] == "borrar"); ok("y se recupera en Historial", ped("/api/deshacer", {"id": hq})[0] == 200 and "SALTO UNO" in [x["cliente"] for x in app.base.reporte()])
with app.base.cambio() as con: con.execute("DELETE FROM facturas WHERE cliente LIKE 'SALTO%'"); app.base._reporte = None
# Excel en línea: aquí "el Excel" lo edita openpyxl como lo haría una persona. El programa solo llena lo vacío y nunca toca fórmulas
import shutil, zipfile
from reporte_jat import libro, sinc
od = os.path.join(d, "OneDrive"); os.makedirs(os.path.join(od, "BODEGA")); os.environ["OneDrive"] = od; vr = os.path.join(od, "BODEGA", "REPORTE_DE_FACTURACION.xlsx"); hx = dt.date.today()
REPO, FACT = "reporte de facturacion", "tabla facturas"; CO = {"fec": 1, "cli": 3, "obs": 6, "dir": 8, "ciu": 9, "tra": 10, "gui": 11, "pes": 12, "bul": 14}
def excel_edita(f, donde=None):
    w = openpyxl.load_workbook(vr); f(w); w.save(donde or vr); time.sleep(.02)
def fila(w, n, h=REPO): return next(r for r in range(2, w[h].max_row + 1) if str(w[h].cell(r, 2).value).endswith(str(n)))
def pon(n, **k):
    def f(w):
        for a_, v in k.items(): w[REPO].cell(fila(w, n), CO[a_]).value = v
    return f
def ve(n, c): w = openpyxl.load_workbook(vr); return w[REPO].cell(fila(w, n), CO[c]).value
def con_hoy(w):
    for k in range(1000, 1012): w[FACT].append([k, P + str(k)[-1] if 0 else f"FAC-000-001-101-00000{k}", dt.datetime(hx.year, hx.month, hx.day), f"CLIENTE {k}", "AG", "CR"] + [None] * 8); w[REPO].append([None, f"FAC-000-001-101-00000{k}", f"CLIENTE {k}"])
    w[REPO].cell(fila(w, 1001), 6).value = "SOLO FAC"; w[REPO].cell(fila(w, 1002), 11).value = 748000002; w[REPO].cell(fila(w, 1002), 12).value = 8.9
    for c_ in (8, 9): w[REPO].cell(fila(w, 1002), c_).value = "=0"
    w[REPO].cell(fila(w, 1003), 11).value = '=IF(F3="SOLO FAC","SOLO DOCUMENTO","")'; w.create_sheet("DICCIONARIO FÓRMULAS").append(["=1+1"]); w[REPO]["H2"].fill = openpyxl.styles.PatternFill("solid", fgColor="16A34A")
shutil.copyfile(ruta, vr); excel_edita(con_hoy); original = open(vr, "rb").read()
def tarea(r_):
    e_ = ped("/api/linea/conectar", {"ruta": r_})[0]
    for _ in range(300):
        if ped("/api/tarea")[1]["estado"] != "trabajando": break
        time.sleep(.1)
    return e_, ped("/api/tarea")[1]
ok("lo encuentra solo y dice de cuándo es", [x["ruta"] for x in ped("/api/linea/buscar")[1]["archivos"]] == [vr] and ped("/api/linea/buscar")[1]["archivos"][0]["cuando"] > 0); ok("solo dentro de OneDrive", all(ped("/api/linea/conectar", {"ruta": x})[0] == 400 for x in (ruta, od, os.path.join(od, "..", "a.xlsx"), vr + "z")))
ok("compañero no conecta", R("Ana", "/api/linea/conectar", {"ruta": vr})[0] == 403); ino = os.stat(vr).st_ino; B, S = app.base, app.sinc
# un Excel viejo no se conecta: fue lo que pasó el 30 de diciembre
nv = B.crear("J", "facturas", {"secuencial": "FAC-000-001-101-000009000", "cliente": "DE HOY", "fecha": hx.isoformat()}); B.crear("J", "despachos", {"factura_id": nv}); nf = len(B.q("SELECT 1 FROM facturas")); z = tarea(vr); ok("Excel viejo: no conecta y no cambia nada", z[1]["estado"] == "error" and "no es el actual" in z[1]["error"] and not S.ruta and len(B.q("SELECT 1 FROM facturas")) == nf, z)
with B.cambio() as con: con.execute("DELETE FROM facturas WHERE id=?", (nv,)); con.execute("DELETE FROM facturas WHERE secuencial LIKE '%0000770%' OR secuencial LIKE '%0000096%' OR secuencial LIKE '%0000097%'"); B._reporte = None
con_id = os.path.join(od, "REPORTE FACTURA id.xlsx"); w_ = openpyxl.load_workbook(vr); w_[REPO].cell(1, 17).value = "ID JAT"; w_.save(con_id); z = tarea(con_id); ok("una copia hecha por el programa no se conecta", "copia que hizo" in z[1].get("error", ""), z); os.remove(con_id)
with B.cambio() as con: con.execute("DELETE FROM facturas"); B._reporte = None
z = tarea(vr); ok("si le faltan muchas facturas en medio, tampoco", "faltan las facturas" in z[1].get("error", "") and not S.ruta, z)
llega = B.crear("J", "facturas", {"secuencial": "FAC-000-001-101-000001012", "cliente": "SOLO EN ONEVIEW", "fecha": hx.isoformat()}); B.crear("J", "despachos", {"factura_id": llega, "peso": 4})
sinc.Sincronizador._revisar_actual, rv_ = (lambda self, d: None), sinc.Sincronizador._revisar_actual; z = tarea(vr); sinc.Sincronizador._revisar_actual = rv_
ok("conecta", z[1]["estado"] == "listo" and S.ruta == vr, z); ok("al conectar no cambia el Excel y guarda una copia", open(vr, "rb").read() == original and any(open(os.path.join(app.docs, "Excel original", x), "rb").read() == original for x in os.listdir(os.path.join(app.docs, "Excel original"))))
X = lambda n: next(x for x in B.reporte() if x["secuencial"].endswith(str(n))); C = lambda n, c, v: B.cambiar("Jorge", "despachos", X(n)["id"], c, v); H = lambda: len(B.q("SELECT 1 FROM historial WHERE accion='choque'"))
ok("lo que solo está en OneView no se pierde", X(1012)["cliente"] == "SOLO EN ONEVIEW" and X(1012)["peso"] == 4); ok("SOLO FAC del Excel: no pide guía", not X(1001)["sin_guia"] and X(1001)["id"] not in {f["id"] for f in ped("/api/pendientes")[1]["filas"] if f["guia"]})
ok("nada que hacer: no escribe", not S.ciclo(ya=True) and open(vr, "rb").read() == original)
# casillas en 0 o vacías: el dato sale de la guía
gx = os.path.join(d, "gx"); os.makedirs(gx); gant = B.ajuste("carpeta_guias"); B.poner_ajuste("carpeta_guias", gx)
from reporte_jat import guias as g_
NUEVA = "CL {c}\n 2 \nTIENDA INVENTADA\n0990000001-022000001-\n*{g}*\nRemitente\nANTONIO 8-57\nContenido\nAdicional\nINSTRUMENTOS MUSICALES\nValor \nMercancía\nValor \nDeclarado\n$1,00 $0,00\nPeso\nKg\n 9.00\n{n}\nusuario\n{d} \nPISO 2 \nREIMPRESO\n|  17:10\nTECNODIGI CIA. LTDA.\nALGUIEN\n {g} \nDestinatario\n29-Dec-2026\n00 - 00\n1 /\nCUENCA\n{c2}"
t_ = NUEVA.format(c="LAGO AGRIO", g="748000002", n="CLIENTE 1002", d="AV. UNO Y DOS", c2="EL COCA"); x = g_.destinatario(t_)
ok("guía nueva de Servientrega: a dónde va", (x["nombre"], x["direccion"], x["ciudad"]) == ("CLIENTE 1002", "AV. UNO Y DOS PISO 2", "EL COCA") and __import__("reporte_jat.crear_guia").crear_guia.telefonos(x["telefono"]) == ("022000001", "0990000001"), x)
import pypdf; PR = pypdf.PdfReader; textos = {}
class Falso:
    def __init__(self, r): self.pages = [type("H", (), {"extract_text": lambda s_: textos[os.path.basename(r)]})()]
pypdf.PdfReader = Falso
def guia_en(n, g, cli, **k): a_ = f"FAC-000-001-101-00000{n} {cli}.pdf"; textos[a_] = NUEVA.format(**{"c": "X", "g": g, "n": cli, "d": "AV. UNO Y DOS", "c2": "EL COCA"} | k); open(os.path.join(gx, a_), "w").write("x")
guia_en(1002, "748000002", "CLIENTE 1002"); guia_en(1004, "748000004", "CLIENTE 1004", d="TRES & CUATRO <5>"); x = g_.leer_pdf(os.path.join(gx, "FAC-000-001-101-000001002 CLIENTE 1002.pdf")); ok("y su peso y bultos", (x["peso"], x["bultos"], x["guias"]) == (9, "2/2", ["748000002"]), x)
app.cotejar_solo(); ok("busca la guía y saca los datos que faltan", (X(1002)["direccion"], X(1002)["ciudad"], X(1002)["bultos"], X(1002)["peso"]) == ("AV. UNO Y DOS PISO 2", "EL COCA", "2/2", 8.9), X(1002)); ok("la factura sin guía recibe su guía y todo lo demás", (X(1004)["guia"], X(1004)["peso"], X(1004)["direccion"]) == ("748000004", 9, "TRES & CUATRO <5> PISO 2"), X(1004))
ok("leer nunca escribe en el Excel", open(vr, "rb").read() == original); ok("espera si alguien puede estar escribiendo", not S.ciclo() and "Espero" in S.espera and open(vr, "rb").read() == original, S.espera)
ok("llena las casillas en 0 y las vacías", S.ciclo(ya=True) and [ve(1002, c) for c in ("dir", "ciu", "gui", "pes", "bul")] == ["AV. UNO Y DOS PISO 2", "EL COCA", 748000002, 8.9, "2/2"] and (ve(1004, "gui"), ve(1004, "pes"), ve(1004, "dir")) == (748000004, 9, "TRES & CUATRO <5> PISO 2"), S.error)
wv = openpyxl.load_workbook(vr); ok("fórmulas, hojas y colores siguen igual", ve(1003, "gui").startswith("=IF(") and wv["DICCIONARIO FÓRMULAS"]["A1"].value == "=1+1" and wv[REPO]["H2"].fill.fgColor.rgb.endswith("16A34A") and ve(1, "dir") == "=1"); ok("mismo archivo, mismo enlace", os.stat(vr).st_ino == ino)
ok("la de solo factura no se toca", [ve(1001, c) for c in ("gui", "pes", "dir")] == [None] * 3); n_ = os.stat(vr).st_mtime_ns; app.cotejar_solo(); ok("al día: no vuelve a escribir", not S.ciclo(ya=True) and os.stat(vr).st_mtime_ns == n_, S.error)
# del Excel al programa
excel_edita(pon(1005, gui="LC5500001", pes="8,5", obs="OJO")); S.leer(); ok("Excel → programa", (X(1005)["guia"], X(1005)["peso"], X(1005)["observaciones"]) == ("LC5500001", 8.5, "OJO")); ok("queda quién fue", B.q("SELECT quien FROM historial WHERE campo='guia' ORDER BY id DESC")[0]["quien"] == "Excel en línea")
C(1005, "peso", 20); excel_edita(pon(1005, pes=21)); S.leer(); ok("si los dos cambian, manda el Excel", X(1005)["peso"] == 21); C(1005, "peso", 30); S.ciclo(ya=True); ok("lo que ya tiene dato en el Excel no se pisa", ve(1005, "pes") == 21 and X(1005)["peso"] == 30)
excel_edita(pon(1005, obs=None)); S.leer(); ok("borrar una casilla sí pasa", X(1005)["observaciones"] is None); h = H(); excel_edita(pon(1005, pes="-5")); S.leer(); ok("un peso imposible queda anotado", H() == h + 1 and X(1005)["peso"] == 30)
excel_edita(pon(1004, dir=None)); app.cotejar_solo(); S.ciclo(ya=True); ok("si alguien borra lo que se llenó solo, se respeta", ve(1004, "dir") is None and X(1004)["direccion"] is None, ve(1004, "dir"))
n = len(B.reporte()); excel_edita(lambda w: w[REPO].delete_rows(fila(w, 1006))); S.ciclo(ya=True); ok("borrar fila en el Excel no borra en el programa", len(B.reporte()) == n and not S.error)
# WhatsApp llena lo vacío, sube cuando se puede, y la guía manda
from reporte_jat import avisos as av_
def fab(n, **k): return {"cuando": dt.datetime.now().strftime("%H:%M, %d/%m/%Y"), "quien": "Ventas", "texto": k["t"]}
SQ = lambda n: f"FAC-000-001-101-00000{n}"
def abre(titulo, *m, nombres=("Colores Prueba", "Bodega Prueba")): return ped("/api/whatsapp/solo", {"nombres": list(nombres), "titulos": [titulo], "mensajes": [fab(0, t=t) for t in m]})[1]
B.poner_ajuste("wa_chats", []); r_ = abre("Familia", f"{SQ(1010)} son 9 bultos", nombres=()); ok("sin lista TECNODIGI no lee", r_["estado"] == "sin-lista" and not B.q("SELECT 1 FROM notas WHERE texto LIKE '%9 bultos%'"), r_)
r_ = abre("Familia", f"{SQ(1010)} son 9 bultos"); ok("chat que no es de TECNODIGI se descarta", r_["estado"] == "otro" and not B.q("SELECT 1 FROM notas WHERE texto LIKE '%9 bultos%'"), r_)
r_ = abre("Colores Prueba", f"{SQ(1010)}\nDirección: Av. Quito 100 y Loja\nCiudad: Ambato\n3 bultos 12 kg", f"{SQ(1011)} solo factura"); ok("chat de TECNODIGI: entra", (r_["estado"], r_["nuevas"]) == ("bien", 2), r_); ok("otra vez no repite", abre("Colores Prueba", f"{SQ(1011)} solo factura")["nuevas"] == 0)
app.cotejar_solo(); x = X(1010); ok("WhatsApp llena la fila", (x["direccion"], x["bultos"], x["peso"]) == ("Av. Quito 100 y Loja", "3/3", 12), x); ok("y solo factura", X(1011)["observaciones"] == "SOLO FACTURA")
S.ciclo(ya=True); ok("la observación llega al Excel; lo demás espera la guía", ve(1011, "obs") == "SOLO FACTURA" and ve(1010, "bul") is None and ve(1010, "pes") is None, (ve(1011, "obs"), ve(1010, "bul"), S.error))
guia_en(1010, "748000010", "CLIENTE 1010", d="AV. QUITO 100 Y LOJA", c2="LOJA"); app.cotejar_solo(); S.ciclo(ya=True); x = X(1010); ok("la guía corrige y así entra al Excel", (x["guia"], x["bultos"], x["peso"], x["ciudad"]) == ("748000010", "2/2", 9, "LOJA") and (ve(1010, "bul"), ve(1010, "pes"), ve(1010, "gui")) == ("2/2", 9, 748000010), (x, ve(1010, "bul")))
de = lambda n: next((a_ for a_ in app.avisos if a_["secuencial"] == SQ(n)), None); fz = B.q("SELECT fecha FROM facturas WHERE secuencial=?", SQ(1010))[0]["fecha"]; B.cambiar("J", "facturas", X(1010)["factura_id"], "fecha", hx.isoformat()); app.cotejar_solo(); a_ = de(1010)
ok("avisa bultos distintos", a_ and any("3 bultos y la guía 2" in t for t in a_["dice"]), app.avisos); ped("/api/avisos/bien", {"huella": a_["huella"]}); app.cotejar_solo(); ok("“Está bien así” no vuelve a avisar", de(1010) is None, app.avisos)
excel_edita(pon(1010, bul="5/5", ciu="TULCAN")); app.cotejar_solo(); a_ = de(1010); ok("el Excel distinto de la guía avisa", a_ and {"bultos", "ciudad"} <= set(a_["corregir"]), app.avisos)
S.ciclo(ya=True); ok("sin permiso no pisa el Excel", ve(1010, "bul") == "5/5"); ped("/api/avisos/corregir", {"huella": a_["huella"]}); S.ciclo(ya=True); ok("con permiso corrige el Excel", (ve(1010, "bul"), ve(1010, "ciu")) == ("2/2", "LOJA") and not S.e["obligar"] or S.ciclo(ya=True) is not None and ve(1010, "bul") == "2/2", (ve(1010, "bul"), S.error, S.e.get("obligar"))); app.cotejar_solo(); ok("y deja de avisar", de(1010) is None, app.avisos); n_ = os.stat(vr).st_mtime_ns; S.ciclo(ya=True); S.ciclo(ya=True); ok("no escribe en bucle", os.stat(vr).st_mtime_ns == n_)
B.cambiar("J", "facturas", X(1010)["factura_id"], "fecha", (hx - dt.timedelta(days=9)).isoformat()); B.poner_ajuste("avisos_ok", []); app.cotejar_solo(); ok("lo de antes de los dos días no molesta", de(1010) is None or len({x["fecha"] for x in B.reporte() if x["fecha"]}) < 3, app.avisos)
ok("aviso viejo o inventado", ped("/api/avisos/corregir", {"huella": "zz"})[0] == 400); ok("solo ver no toca avisos ni chats", all(R("Leo", "/api/" + u, {"huella": "z"})[0] in (401, 403) for u in ("avisos/bien", "avisos/corregir", "whatsapp/solo")))
for raro in ({}, {"nombres": None, "titulos": None, "mensajes": None}, {"nombres": [1, None, "x" * 900], "titulos": [None, 5], "mensajes": ["a", 3, {"texto": None}]}, {"titulos": ["Colores Prueba"], "mensajes": [{"texto": "x" * 90000, "cuando": "??"}]}): ok("chat raro no lo rompe", ped("/api/whatsapp/solo", raro)[0] == 200, raro)
# qué chats faltan por leer
F_l = lambda n, t, h_="5:46 p. m.", mio=False: {"nombre": n, "hora": h_, "texto": t, "mio": mio}
def lista(*f, abierto="Familia", m=()): ped("/api/whatsapp/solo", {"nombres": [], "titulos": [abierto], "filas": list(f), "mensajes": [fab(0, t=t) for t in m]}); return ped("/api/pulso")[1]["estado"]["wa"]["faltan"]
ok("faltan los de hoy y ayer", lista(F_l("Colores Prueba", "uno"), F_l("Bodega Prueba", "dos", "Ayer"), F_l("Familia", "hola")) == ["Colores Prueba", "Bodega Prueba"], app.notas.lista)
ok("viejo, propio o llamada no", lista(F_l("Colores Prueba", "Tú: ya", mio=True), F_l("Bodega Prueba", "x", "lunes")) == [] and lista(F_l("Colores Prueba", "Llamada")) == [])
ok("al abrirlo deja de faltar", lista(F_l("Colores Prueba", "tres"), abierto="Colores Prueba", m=["hola"]) == []); ok("cerrado sigue leído, y al pasar a Ayer también", lista(F_l("Colores Prueba", "tres")) == [] and lista(F_l("Colores Prueba", "tres", "Ayer")) == []); ok("mensaje nuevo: vuelve", lista(F_l("Colores Prueba", "cuatro", "5:50 p. m.")) == ["Colores Prueba"]); ok("mismo texto a otra hora también", lista(F_l("Colores Prueba", "tres", "6:10 p. m.")) == ["Colores Prueba"])
ok("chat sin cargar no cuenta como leído", lista(F_l("Colores Prueba", "tres", "6:10 p. m."), abierto="Colores Prueba") == ["Colores Prueba"])
ped("/api/whatsapp/no", {"chat": "Colores Prueba"}); ok("“No es de facturas”: ni avisa ni lee", ped("/api/pulso")[1]["estado"]["wa"]["faltan"] == [] and abre("Colores Prueba", f"{SQ(1010)} 8 bultos", nombres=())["estado"] == "otro"); ped("/api/whatsapp/no", {"chat": "Colores Prueba", "quitar": False}); ok("se puede volver a poner", ped("/api/pulso")[1]["estado"]["wa"]["faltan"] == ["Colores Prueba"])
app.notas.lista["colores prueba"]["visto"] -= 900; ok("con WhatsApp cerrado no se inventa", ped("/api/pulso")[1]["estado"]["wa"]["faltan"] == []); ok("solo ver no quita chats", R("Leo", "/api/whatsapp/no", {"chat": "x"})[0] in (401, 403)); ok("lista rara", ped("/api/whatsapp/solo", {"filas": [None, 3, {}, {"nombre": 5, "hora": None}, {"nombre": "Colores Prueba", "hora": "x" * 999, "texto": None}]})[0] == 200)
# ver el PDF de la guía
ok("encuentra el PDF por la guía", os.path.basename(app.guias.pdf(SQ(1010), "748000010") or "").startswith(SQ(1010))); ok("no da el de otra guía de la misma factura", app.guias.pdf(SQ(1010), "748999999") is None); ok("sin guía o basura", [app.guias.pdf(SQ(1010), z) for z in (None, "", "RETIRO", "../../x")] == [None] * 4)
pd_ = ped(f"/api/guia/pdf?tabla=despachos&id={X(1003)['id']}"); ok("sin PDF lo dice", pd_[0] == 400 and "PDF" in pd_[1]["error"], pd_); ok("sin entrar no se ve", ped(f"/api/guia/pdf?tabla=despachos&id={X(1010)['id']}", host="192.168.1.9")[0] in (401, 403))
bu = lambda t: ped("/api/buscar?" + __import__("urllib.parse").parse.urlencode({"texto": t}))[1]
ok("busca por número", bu("1010")["filas"][0]["secuencial"] == SQ(1010), bu("1010")); ok("por guía", bu("748000010")["total"] == 1); ok("por cliente y ciudad, sin tildes", bu("cliente 1002 el cóca")["filas"][0]["secuencial"] == SQ(1002), bu("cliente 1002 el coca")); ok("muestra lo que dice el Excel", bu("1010")["filas"][0]["bultos"] == "2/2"); ok("nada, una letra o basura", [bu(t)["total"] for t in ("", "a", "zzzzqq", "%%%'\"")] == [0] * 4)
if fz: B.cambiar("J", "facturas", X(1010)["factura_id"], "fecha", fz)
for n_x in (1010, 1011):
    for c_x in ("guia", "observaciones", "bultos", "direccion", "ciudad", "peso"): B.cambiar("J", "despachos", X(n_x)["id"], c_x, None)
os.remove(os.path.join(gx, "FAC-000-001-101-000001010 CLIENTE 1010.pdf"))
def limpia_(w):
    for n_x in (1010, 1011):
        for c_ in (6, 8, 9, 11, 12, 14): w[REPO].cell(fila(w, n_x), c_).value = None
excel_edita(limpia_); app.cotejar_solo()
with B.cambio() as con: con.execute("DELETE FROM notas")
# ventas online
def web(w): w["VENTAS ONLINE"].append([dt.datetime(hx.year, hx.month, hx.day), "VENTAS ONLINE FAC-012-101-000000055", "WEB NUEVA"] + [None] * 6 + [748000055]); w["SERVICIO TECNICO"].append(["ayer", "X", "G9"])
excel_edita(web); textos["VENTAS ONLINE FAC-012-101-000000055 WEB NUEVA.pdf"] = NUEVA.format(c="X", g="748000055", n="WEB NUEVA", d="SEIS Y SIETE", c2="LOJA"); open(os.path.join(gx, "VENTAS ONLINE FAC-012-101-000000055 WEB NUEVA.pdf"), "w").write("x")
B.crear("OneView automático", "online", {"fecha": hx.isoformat(), "serie": "FAC-000-012-101-000000055", "cliente": "WEB NUEVA"}); B.crear("J", "online", {"fecha": hx.isoformat(), "serie": "FAC-000-012-101-000000056", "cliente": "WEB SIN HOJA", "peso": 3}); B.crear("J", "online", {"fecha": "2026-01-02", "serie": "FAC-000-012-101-000000001", "cliente": "ANTIGUA"})
app.cotejar_solo(); S.ciclo(ya=True); von = lambda: {str(r[1])[-2:]: r for r in openpyxl.load_workbook(vr)["VENTAS ONLINE"].iter_rows(min_row=2, values_only=True) if r[1]}; o = von()
ok("Ventas online se llena con la guía", (o["55"][4], o["55"][7], o["55"][8], o["55"][10], o["55"][12]) == ("SEIS Y SIETE PISO 2", "LOJA", "SERVIENTREGA", 9, "2/2"), o.get("55")); ok("la misma venta escrita de otra forma no se duplica", len(B.q("SELECT 1 FROM online WHERE serie LIKE '%0055'")) == 1 and len(o) == 3, list(o)); ok("la venta que faltaba se agrega; las antiguas no", o["56"][2] == "WEB SIN HOJA" and o["56"][10] == 3 and "ANTIGUA" not in str(o))
n_ = os.stat(vr).st_mtime_ns; app.cotejar_solo(); S.ciclo(ya=True); ok("y una sola vez", os.stat(vr).st_mtime_ns == n_ and len(von()) == 3); ok("fecha rara no se pierde", "ayer" in B.q("SELECT otros FROM servicio WHERE guia='G9'")[0]["otros"])
# ordenar, insertar columnas, facturas nuevas pegadas en el Excel
def ordena(w):
    k = w[REPO]; f = sorted(([c.value for c in r] for r in k.iter_rows(min_row=2)), key=lambda r: str(r[2]), reverse=True)
    for a_, r in enumerate(f, 2):
        for c, v in enumerate(r, 1): k.cell(a_, c).value = v
fo_ = lambda: json.dumps([(x["secuencial"], x["guia"], x["peso"], x["observaciones"], x["bultos"]) for x in B.reporte()]); a = fo_(); excel_edita(ordena); S.leer(); ok("ordenar la hoja no mezcla datos", fo_() == a and not S.error, S.error)
excel_edita(lambda w: (w[REPO].insert_cols(3), w[REPO].cell(1, 3, "MI COLUMNA"))); S.leer(); ok("columna insertada no corre los datos", fo_() == a and not S.error, S.error); C(1007, "guia", "748000007"); S.ciclo(ya=True); w_ = openpyxl.load_workbook(vr)[REPO]; ok("y escribe en la columna correcta", w_.cell(next(r for r in range(2, 60) if str(w_.cell(r, 2).value).endswith("1007")), 12).value == 748000007); excel_edita(lambda w: w[REPO].delete_cols(3)); S.leer()
def pega(w): w[FACT].append([1012, "FAC-000-001-101-000001012", None, "SOLO EN ONEVIEW"]); w[FACT].append([1013, "FAC-000-001-101-000001013", dt.datetime(hx.year, hx.month, hx.day), "NUEVA EN EXCEL"]); w[REPO].append([None, "FAC-000-001-101-000001012", "SOLO EN ONEVIEW", None, None, "FRÁGIL"]); w[REPO].append([None, "FAC-000-001-101-000001013", "NUEVA EN EXCEL"]); w[REPO].append([None, "FAC-000-001-101-000001013", "NUEVA EN EXCEL", None, None, None, None, None, None, None, "LC5500013"])
excel_edita(pega); S.leer(); l13 = [x["guia"] for x in B.reporte() if x["secuencial"].endswith("1013")]; ok("facturas nuevas entran sin duplicar", sum(x["secuencial"].endswith("1012") for x in B.reporte()) == 1 and (X(1012)["observaciones"], X(1012)["peso"]) == ("FRÁGIL", 4) and l13 == [None, "LC5500013"], l13)
S.ciclo(ya=True); ok("el peso que solo tenía el programa llega al Excel", ve(1012, "pes") == 4)
# desastres
def falla_excel(nombre, f, dice):
    buen, antes = open(vr, "rb").read(), fo_(); f(); S.leer(); ok(nombre, dice in S.error and fo_() == antes, S.error); open(vr, "wb").write(buen); time.sleep(.02); S.leer(); ok(nombre + ", se recupera", not S.error, S.error)
falla_excel("columna borrada", lambda: excel_edita(lambda w: w[REPO].delete_cols(11)), "falta la columna"); falla_excel("archivo a medio bajar", lambda: open(vr, "wb").write(b"PK basura"), "No se pudo abrir"); falla_excel("archivo movido", lambda: os.remove(vr), "No encuentro")
ew, S._escribir = S._escribir, lambda *a: (_ for _ in ()).throw(PermissionError()); C(1008, "guia", "748000008"); S.ciclo(ya=True); ok("abierto en la PC: avisa", "abierto" in S.error); S._escribir = ew; S.ciclo(ya=True); ok("y después sí lo pone", ve(1008, "gui") == 748000008 and not S.error)
os.environ["COMPUTERNAME"] = "PC-BODEGA"; copia = vr[:-5] + "-PC-BODEGA.xlsx"; shutil.copyfile(vr, copia); n_ = os.stat(vr).st_mtime_ns; C(1009, "guia", "748000009"); S.ciclo(ya=True); ok("si OneDrive no aceptó y sacó otra copia, no insiste y lo dice", "otra copia" in S.error and os.stat(vr).st_mtime_ns == n_, S.error); os.remove(copia); S.ciclo(ya=True); ok("al borrarla sigue solo", ve(1009, "gui") == 748000009 and not S.error)
for k in range(120): B.crear("J", "servicio", {"fecha": "1/2/2026", "descripcion": f"M{k}"})
excel_edita(lambda w: [w["SERVICIO TECNICO"].append(["1/2/2026", "T", f"S{k}", None, None, None, f"M{k}"]) for k in range(130)]); S.leer(); n = fo_(); excel_edita(lambda w: w["SERVICIO TECNICO"].delete_rows(2, 110)); S.leer(); ok("si falta mucho, se detiene", bool(S.e.get("alto")) and fo_() == n and not S.ciclo(ya=True)); ped("/api/linea/resolver", {"usar_excel": False}); ok("queda lo del programa y sigue", not S.e.get("alto") and S.leer() == "" and len(B.q("SELECT 1 FROM servicio WHERE guia LIKE 'S%'")) >= 130, S.error)
def vacia_(w):
    for r in range(2, w["SERVICIO TECNICO"].max_row + 1): w["SERVICIO TECNICO"].cell(r, 7).value = w["SERVICIO TECNICO"].cell(r, 2).value = w["SERVICIO TECNICO"].cell(r, 1).value = w["SERVICIO TECNICO"].cell(r, 5).value = w["SERVICIO TECNICO"].cell(r, 6).value = None
excel_edita(lambda w: [w["SERVICIO TECNICO"].cell(r, c_, "R") for c_ in (5, 6) for r in range(2, w["SERVICIO TECNICO"].max_row + 1)]); S.leer(); excel_edita(vacia_); S.leer(); ok("borrado masivo se detiene", "datos borrados" in S.e.get("alto", ""), S.e.get("alto")); ped("/api/linea/resolver", {"usar_excel": True}); ok("se acepta a propósito", not S.e.get("alto") and not S.error, S.error)
C(1010, "guia", "748000010"); S.ciclo(ya=True); buen = open(vr, "rb").read(); open(os.path.join(app.docs, "Excel original", "~por escribir.xlsx"), "wb").write(buen); S.e["escribiendo"] = True; S._guardar(); open(vr, "wb").write(b"a medias"); app.sinc = S = sinc.Sincronizador(B, app.datos, app.docs); S.leer(); ok("apagón a media escritura: se completa", open(vr, "rb").read() == buen and not S.error, S.error)
# fórmula compartida: si se escribe en la primera, las de abajo siguen
co = os.path.join(d, "comp.xlsx"); w_ = openpyxl.Workbook(); w_.active.append(["=1", 2]); w_.save(co)
def meter(x_):
    z = zipfile.ZipFile(co); t = {n: z.read(n) for n in z.namelist()}; z.close(); k = "xl/worksheets/sheet1.xml"; t[k] = t[k].decode().replace("<sheetData>", "<sheetData>", 1).encode(); i_ = t[k].index(b"<sheetData>"); f_ = t[k].index(b"</sheetData>"); t[k] = t[k][:i_ + 11] + x_.encode() + t[k][f_:]
    with zipfile.ZipFile(co, "w") as z: [z.writestr(n, v) for n, v in t.items()]
meter('<row r="1"><c r="A1"><f t="shared" ref="A1:A3" si="0">B1&amp;"x"</f><v>1</v></c><c r="B1"><v>2</v></c></row><row r="2"><c r="A2"><f t="shared" si="0"/><v>1</v></c></row><row r="3"><c r="A3"><f t="shared" si="0"/><v>1</v></c></row><row r="4"/><row r="9"><c r="C9"><f t="array" ref="C9:C10">B1</f></c></row>')
dat, he = libro.poner(co, {"Sheet": {(1, 1): "MANO", (4, 2): 7, (6, 1): "a<b", (9, 3): "NO", (2, 2): 1.5}}); open(co, "wb").write(dat); w_ = openpyxl.load_workbook(co).active
ok("fórmula compartida sigue viva", (w_["A1"].value, w_["A2"].value, w_["A3"].value) == ("MANO", '=B2&"x"', '=B3&"x"'), (w_["A2"].value, w_["A3"].value)); ok("filas y casillas que no existían", (w_["B4"].value, w_["A6"].value, w_["B2"].value) == (7, "a<b", 1.5)); ok("fórmula de varias casillas no se rompe", ("Sheet", 9, 3) not in he and w_["C9"].value.text.endswith("B1"))
# lo conectado con la versión anterior (reemplazaba el Excel entero) se suelta
S.e["modo"] = 1; S._guardar(); app.sinc = S = sinc.Sincronizador(B, app.datos, app.docs); ok("la conexión de la versión anterior se suelta", not S.ruta and os.path.exists(vr)); C(1011, "bultos", "ZZ"); ok("desconectado no escribe", not S.ciclo(ya=True) and ve(1011, "bul") is None)
pypdf.PdfReader = PR; B.poner_ajuste("carpeta_guias", gant); app.guias._dest = {}; app.guias._lista = []; app.guias._vista = None; app.guias.resultado = None; os.environ.pop("COMPUTERNAME", None)
sn = ped("/api/lista?tabla=servicio")[1]["total"]
# diez personas escribiendo al mismo tiempo
er = []
def mucho(k):
    for n in range(15):
        e = ped("/api/crear", {"tabla": "servicio", "datos": {"fecha": "1/2/2026", "descripcion": f"P{k}-{n}"}})[0]; f = ped("/api/reporte")[0]
        if (e, f) != (200, 200): er.append((e, f))
hs = [threading.Thread(target=mucho, args=(k,)) for k in range(10)]; [x.start() for x in hs]; [x.join() for x in hs]
ok("10 a la vez sin perder nada", not er and ped("/api/lista?tabla=servicio")[1]["total"] == 150 + sn, er[:3])
for _ in range(8): z = ped("/api/entrar", {"nombre": "Ana", "clave": "mala"})
ok("clave mala", z[0] == 401); ok("frena a quien adivina", ped("/api/entrar", {"nombre": "Ana", "clave": "1234"})[0] == 403)
ped("/api/usuario/quitar", {"id": next(u["id"] for u in ped("/api/ajustes")[1]["usuarios"] if u["nombre"] == "Ana")}); ok("quitado ya no entra", R("Ana", "/api/reporte")[0] == 401)
# fila por imprimir
from reporte_jat import impresion
P_ = "FAC-000-001-101-00009"; hy = dt.date.today().isoformat(); I_ = lambda: [x["secuencial"][-4:] for x in ped("/api/imprimir")[1]["filas"] if x["secuencial"].startswith(P_)]
ped("/api/oneview/guardar", {"filas": [["1", P_ + n, hy, "IMP " + n, "A", e_, "", "1", "0", "1", "0", "1", "0", "1"] for n, e_ in (("0001", "CR"), ("0002", "CR"), ("0003", "ANULADO"), ("0004", "CR"))]})
ok("las nuevas entran solas; la anulada no", I_() == ["0001", "0002", "0004"], ped("/api/imprimir")[1]["filas"]); ok("las viejas no llenan la fila", all((x["fecha"] or hy) >= (dt.date.today() - dt.timedelta(days=7)).isoformat() for x in ped("/api/imprimir")[1]["filas"]))
mi = lambda l, e_: ped("/api/imprimir/marcar", {"facturas": [P_ + n for n in l], "estado": e_}); v0 = ped("/api/pulso")[1]["imprimir"]
mi(["0001"], "abierta"); ok("abierta sigue en la fila", I_() == ["0001", "0002", "0004"] and ped("/api/pulso")[1]["imprimir"] == v0); mi(["0001", "0002"], "impresa"); ok("impresas salen y quedan anotadas", I_() == ["0004"] and ped("/api/pulso")[1]["imprimir"] == v0 - 2 and {x["secuencial"][-4:] for x in ped("/api/imprimir")[1]["hechas"]} >= {"0001", "0002"})
ok("abrirla otra vez avisa y no la borra", mi(["0001"], "abierta")[1]["antes"]["estado"] == "impresa" and I_() == ["0004"]); mi(["0002"], "pendiente"); mi(["0004"], "no"); ok("vuelve a la fila, y la que no hace falta sale", I_() == ["0002"])
ok("se ve en Tabla facturas", [bool(x["impresa"]) for x in ped("/api/facturas?texto=IMP%20000")[1]["filas"]] == [True, False, False, False]); ok("marcar mal no entra", mi(["9999"], "impresa")[0] == 400 and mi(["0002"], "x")[0] == 400 and R("Leo", "/api/imprimir/marcar", {"facturas": [P_ + "0002"], "estado": "impresa"})[0] in (401, 403))
app.respaldo_completo(obligar=True); import glob as gl_; ult = max(gl_.glob(os.path.join(d, "docs", "Respaldos", "*.db")), key=os.path.getmtime); cx_ = sqlite3.connect(ult); ok("queda en el respaldo", cx_.execute("SELECT estado FROM impresas WHERE secuencial=?", (P_ + "0001",)).fetchone() == ("impresa",)); cx_.close()
with app.base.cambio() as con: con.execute("DELETE FROM facturas WHERE cliente LIKE 'IMP 000%'"); con.execute("DELETE FROM impresas WHERE secuencial LIKE ?", (P_ + "%",)); app.base._reporte = None
# formulario: facturas a las que les faltan datos y sus notas de WhatsApp
from reporte_jat import llenado
NW = lambda n: f"FAC-000-001-101-0000980{n}"; hy2 = dt.datetime.now(); hm = lambda m: (hy2 - dt.timedelta(minutes=m)).strftime("%Y-%m-%d %H:%M:%S")
ped("/api/oneview/guardar", {"filas": [["1", NW(n), hy, c_, "A", e_, "", "1", "0", "1", "0", "1", "0", "1"] for n, c_, e_ in (("01", "LLENA UNO PRUEBA", "CR"), ("02", "LLENA DOS PRUEBA", "CR"), ("03", "MARTA ROSA PRUEBA LINDO", "CR"), ("04", "LLENA ANULADA", "ANULADO"))]})
li = {x["secuencial"][-2:]: x["id"] for x in app.base.reporte() if x["secuencial"].startswith(NW(""))}; L_ = lambda: [x["secuencial"][-2:] for x in ped("/api/llenar")[1]["filas"] if x["secuencial"].startswith(NW(""))]; F_ = lambda n: ped(f"/api/llenar/ficha?id={li[n]}")[1]
ok("salen las que les faltan datos; la anulada no", L_() == ["01", "02", "03"], L_()); ok("y cuáles", ped("/api/llenar")[1]["filas"][-1]["falta"][:2] == ["peso", "bultos"])
hist = os.path.join(d, "historial.jsonl"); J_ = lambda h_, ch, t: json.dumps({"k": h_ + t[:5], "hora": h_, "chat": ch, "texto": t, "cat": ""}) + "\n"
app.base.poner_ajuste("wa_chats", ["Colores", "Marketing"]); open(hist, "w").write(J_(hm(50), "Colores", f"Dani Ventas\u200e: ⚠️{NW('01')}\t{hy}\t0101010101001\tLLENA UNO\nENVIAR HOY\nOcupar 1 solo bulto\u200e\n✉  2 mensajes no leídos") + J_(hm(40), "Colores", f"Dani Ventas\u200e: factura 98002") + J_(hm(39), "Colores", "Dani Ventas\u200e: son 3 bultos 12.5 kg") + J_(hm(38), "Colores", "Otro\u200e: 7 bultos")
    + J_(hm(30), "Marketing", "Nombres: Marta Rosa Prueba Lindo\nDirección: Av. Uno 2-3\nCiudad: Loja") + J_(hm(20), "Familia", "Nos vemos a las 5, traigan 3 cajas") + J_(hm(10), "FAC-000-012", "Download completed\nSaved to C:") + J_(hm(5), "Colores", f"Dani Ventas\u200e: {NW('09')} va 4 bultos") + "basura{\n")
app.notas = llenado.Notas(app.base, hist); ok("une las notas a su factura", app.notas.actualizar() == 5, app.base.q("SELECT secuencial, texto, motivo FROM notas")); ok("lo personal no se guarda", not app.base.q("SELECT 1 FROM notas WHERE chat='Familia' OR texto LIKE '%7 bultos%' OR texto LIKE 'Download%'")); ok("otra vez no repite", app.notas.actualizar() == 0)
x = F_("01"); ok("sugiere los bultos", x["sugerido"]["bultos"] == {"valor": "1", "seguro": True} and x["notas"][0]["quien"] == "Dani Ventas" and "no leídos" not in x["notas"][0]["texto"], x); x = F_("02"); ok("el mensaje siguiente de la misma persona", (x["sugerido"]["bultos"]["valor"], x["sugerido"]["peso"]["valor"]) == ("3", "12.5") and len(x["notas"]) == 2, x)
x = F_("03"); ok("por nombre: se muestra, no se da por seguro", "nombre" in x["notas"][0]["motivo"] and not any(v["seguro"] for v in x["sugerido"].values()), x)
ped("/api/oneview/guardar", {"filas": [["1", NW("09"), hy, "LLEGA DESPUES", "A", "CR", "", "1", "0", "1", "0", "1", "0", "1"]]}); li["09"] = next(x["id"] for x in app.base.reporte() if x["secuencial"] == NW("09")); ok("la nota espera a que llegue la factura", F_("09")["sugerido"]["bultos"]["valor"] == "4")
gu = lambda n, c_, a_={}: ped("/api/llenar/guardar", {"id": li[n], "campos": c_, "antes": a_}); ok("guarda y dice qué falta", gu("01", {"bultos": "1"})[1]["guardados"] == 1 and "peso" in F_("01")["falta"] and app.base.linea(li["01"])["bultos"] == "1/1")
ok("peso mal no entra y no guarda nada", gu("02", {"bultos": "3", "peso": "abc"})[0] == 400 and app.base.linea(li["02"])["bultos"] is None); ok("si otro cambió, avisa", gu("01", {"bultos": "5"}, {"bultos": None})[0] == 409 and app.base.linea(li["01"])["bultos"] == "1/1"); ok("otros datos no se tocan aquí", gu("01", {"cliente": "X"})[0] == 400)
gu("02", {"observaciones": "SOLO FACTURA"}); gu("03", {"guia": "RETIRO DIRECTO DE BODEGA"}); ok("solo factura y retiro salen de la fila", L_() == ["01", "09"], L_()); gu("09", {"peso": "3,5", "bultos": "2", "direccion": "CALLE X", "ciudad": "LOJA"}); ok("completa sale; queda esperando la guía", L_() == ["01"] and ped("/api/llenar")[1]["solo_guia"] >= 1 and app.base.linea(li["09"])["peso"] == 3.5)
ok("lo leído en un chat también queda", ped("/api/mensajes/leer", {"texto": f"[10:05, {hy2:%d/%m/%Y}] Ana: 98001 va a Loja, 9 kg\n[10:06, {hy2:%d/%m/%Y}] Ana: feliz día"})[1]["notas"] == 1 and len(F_("01")["notas"]) == 2); ok("fechas de WhatsApp", [llenado.cuando(x) for x in ("2:10 p. m., 15/12/2026", "14:09, 5/1/2026", "12:05 a. m., 1/2/26", "", "32/13/2026")] == ["2026-12-15 14:10", "2026-01-05 14:09", "2026-02-01 00:05", "", ""])
ok("solo ver no llena", R("Leo", "/api/llenar/guardar", {"id": li["01"], "campos": {}, "antes": {}})[0] in (401, 403)); os.remove(hist); ok("sin Alertas JAT no falla", app.buscar_notas() == 0 and ped("/api/llenar")[1]["alertas"] is None)
with app.base.cambio() as con: con.execute("DELETE FROM facturas WHERE secuencial LIKE ?", (NW("") + "%",)); con.execute("DELETE FROM notas"); app.base._reporte = None
# vigía de OneView: lo manda el Navegador JAT
VQ = lambda n: ["1", f"FAC-000-001-101-00009870{n}", hy, f"VIGIA {n}", "A", "CR", "", "1", "0", "1", "0", "1", "0", "1"]
r_ = ped("/api/oneview/vigia", {"estado": "bien", "proximo": 300, "filas": [VQ(1), VQ(2)]})[1]; ok("trae las nuevas", len(r_["nuevas"]) == 2 and app.base.q("SELECT quien FROM historial WHERE nombre LIKE '%VIGIA 1%'")[0]["quien"] == "OneView automático", r_)
ok("sin duplicar", ped("/api/oneview/vigia", {"estado": "bien", "proximo": 300, "filas": [VQ(1), VQ(2), VQ(3)]})[1]["nuevas"] == ["FAC-000-001-101-000098703"] and len(app.base.q("SELECT 1 FROM facturas WHERE cliente LIKE 'VIGIA%'")) == 3)
ped("/api/oneview/vigia", {"estado": "login", "proximo": 300}); ok("sesión cerrada se ve arriba", ped("/api/pulso")[1]["estado"]["vigia"]["estado"] == "login"); app.vigia["cuando"] -= 2000; ok("navegador cerrado: no se muestra", ped("/api/pulso")[1]["estado"]["vigia"] == {})
ok("solo ver no manda", R("Leo", "/api/oneview/vigia", {"estado": "bien", "filas": [VQ(4)]})[0] in (401, 403)); ok("lo raro no rompe", ped("/api/oneview/vigia", {"estado": "x" * 999, "proximo": "abc"})[0] in (200, 400) and ped("/api/oneview/vigia", {"proximo": -5, "filas": []})[0] == 200)
with app.base.cambio() as con: con.execute("DELETE FROM facturas WHERE cliente LIKE 'VIGIA%'"); app.base._reporte = None
# pantalla Pendientes: primero revisa el Excel en línea y los PDF, y después dice qué falta
import openpyxl as ox_
from reporte_jat import sistema as si_; oa = si_.onedrive_apagado; si_.onedrive_apagado = lambda: False      # la máquina de prueba tiene OneDrive cerrado de verdad
with app.base.cambio() as con: con.execute("DELETE FROM impresas")
app.base.poner_ajuste("imprimir_desde", (dt.date.today() - dt.timedelta(days=7)).isoformat())
PN = lambda n: f"FAC-000-001-101-0000770{n:02d}"; di = lambda n: (dt.date.today() - dt.timedelta(days=n)).isoformat(); Lp = {}
def nueva(n, cli, dia=0, **k):
    i = app.base.crear("J", "facturas", {"secuencial": PN(n), "cliente": cli, "fecha": di(dia), "total": "50", "evento": k.pop("evento", "CR")}); Lp[n] = app.base.crear("J", "despachos", {"factura_id": i})
    for c, v in k.items(): app.base.cambiar("J", "despachos", Lp[n], c, v)
    return i
nueva(1, "PEN UNO"); nueva(2, "PEN DOS", guia="748122002"); nueva(3, "PEN TRES", evento="ANULADO"); nueva(4, "PEN CUATRO", observaciones="SOLO FACTURA"); nueva(5, "PEN CINCO", 20); nueva(6, "PEN SEIS", 90); nueva(7, "PEN SIETE", guia="0"); nueva(8, "PEN OCHO", guia="RETIRO DIRECTO DE BODEGA"); i9 = nueva(9, "PEN NUEVE"); app.base.crear("J", "despachos", {"factura_id": i9})
Pe = lambda: {(x["secuencial"][-2:], x["id"]): x for x in ped("/api/pendientes")[1]["filas"] if x["secuencial"].startswith(PN(0)[:-2])}
qf = lambda: {n: (x["imprimir"], x["guia"], x["antigua"]) for (n, i), x in Pe().items() if n != "09"}
ok("qué le falta a cada una", qf() == {"01": (True, True, False), "04": (True, False, False), "05": (False, True, True), "07": (True, True, False), "08": (True, False, False)}, qf())
ok("dos guías: se imprime una sola vez", sorted((x["imprimir"], x["guia"]) for (n, i), x in Pe().items() if n == "09") == [(False, True), (True, True)])
ped("/api/imprimir/marcar", {"facturas": [PN(1), PN(2)], "estado": "impresa"}); ok("lo impreso sale; la guía sigue", "02" not in qf() and qf()["01"] == (False, True, False), qf())
# el Excel en línea trae una guía que el programa no tenía: se lee sin esperar el minuto y sin escribir en él
sv_ = (app.sinc.e, app.base.ajuste("excel_linea"), app.base.ajuste("carpeta_guias")); od = os.path.join(d, "od"); os.makedirs(od, exist_ok=True); xl = os.path.join(od, "linea.xlsx")
app.base.poner_ajuste("excel_linea", xl); excel.exportar(app.base, xl); app.sinc.e = {"modo": 2, "conectado": time.time(), "puestas": {}}; ok("al día no toca nada", app.sinc.leer() == "")
def enExcel(n, col, v):
    w = ox_.load_workbook(xl); h = next(x for x in w if reglas.clave(x.title) == reglas.clave(excel.REP)); cab = [reglas.clave(c.value) for c in h[1]]
    for r in h.iter_rows(min_row=2):
        if r[cab.index("SECUENCIAL")].value == PN(n): r[cab.index(col)].value = v; break
    w.save(xl)
enExcel(1, "GUIA", "748122001"); an = open(xl, "rb").read(); app.cotejar_solo(); ok("la guía del Excel entra antes de decir qué falta", "01" not in qf() and app.base.linea(Lp[1])["guia"] == "748122001", app.revision); ok("y no escribió en el Excel de los compañeros", open(xl, "rb").read() == an)
hn = len(app.base.q("SELECT 1 FROM historial")); app.cotejar_solo(); app.sinc._desde = app.sinc.escrito = 0; app.sinc._firma = app.sinc._sello(xl); app.sinc.ciclo(); ok("el ciclo de siempre sigue sin repetir", len(app.base.q("SELECT 1 FROM historial")) == hn and not app.sinc.error, app.sinc.error)
# los dos cambian lo mismo: queda lo del Excel
app.base.cambiar("J", "despachos", Lp[5], "guia", "748122005"); enExcel(5, "GUIA", "748199999"); app.cotejar_solo(); ok("si los dos cambian, manda el Excel", app.base.linea(Lp[5])["guia"] == "748199999")
# PDF: el seguro se pone solo; el dudoso se muestra en su factura
gp = os.path.join(d, "gp"); os.makedirs(gp, exist_ok=True); gc0, gc = gc, gp; app.base.poner_ajuste("carpeta_guias", gp); pdf(PN(7) + " PEN.pdf", "748122007 OTRA PERSONA DISTINTA"); app.cotejar_solo(); x = [v for (n, i), v in Pe().items() if n == "07"][0]
ok("PDF dudoso: lo muestra y pregunta", x["guia"] and x["pdf"] and x["pdf"]["guia"] == "748122007" and app.base.linea(Lp[7])["guia"] == "0", x); ped("/api/guias/poner", {"guias": [x["pdf"]]}); ok("al aceptar sale de la guía", "07" not in qf(), qf())
app.base.poner_ajuste("guias_auto", "0"); nueva(10, "PEDRO DECIMO EJEMPLO"); pdf(PN(10) + " PEDRO.pdf", "748122010 PEDRO DECIMO EJEMPLO"); app.cotejar_solo(); x = [v for (n, i), v in Pe().items() if n == "10"][0]; ok("registro solo apagado: mira, avisa y no escribe", x["pdf"] and not app.base.linea(Lp[10])["guia"], x)
app.base.poner_ajuste("guias_auto", "1"); app.guias._vista = None; app.cotejar_solo(); ok("prendido lo registra", app.base.linea(Lp[10])["guia"] == "748122010"); ok("sin problemas lo dice", app.revision["problemas"] == [] and app.revision["cuando"] > 0, app.revision)
# lo que no se pudo revisar se dice, y nunca se queda trabajando para siempre
qp = lambda: [z["que"] for z in (app.cotejar_solo(), app.revision["problemas"])[1]]
os.rename(xl, xl + "x"); ok("Excel perdido", qp() == ["excel"]); open(xl, "w").write("roto"); ok("Excel roto o a medio bajar", qp() == ["excel"]); os.remove(xl); os.rename(xl + "x", xl)
app.sinc.e["alto"] = "faltan 60 filas"; ok("detenido por seguridad: no se salta", qp() == ["excel"] and app.sinc.e["alto"]); app.sinc.e["alto"] = ""
app.base.poner_ajuste("carpeta_guias", os.path.join(d, "no-hay")); ok("carpeta perdida", qp() == ["guias"]); app.base.poner_ajuste("carpeta_guias", None); app.base.poner_ajuste("excel_linea", None); ok("sin conectar nada", qp() == ["excel", "guias"])
si_.onedrive_apagado = lambda: True; ok("OneDrive cerrado", qp()[0] == "onedrive"); si_.onedrive_apagado = lambda: False
app.base.poner_ajuste("carpeta_guias", gp); au, app.guias.automatico = app.guias.automatico, lambda *a: 1 / 0; ok("un error no la deja colgada", qp() == ["guias"] and app.revision["estado"] == "listo"); app.guias.automatico = au
hs = [threading.Thread(target=app.cotejar_solo) for _ in range(12)]; [q.start() for q in hs]; [q.join() for q in hs]; ok("doce a la vez, una revisión", app.revision["estado"] == "listo")
ok("botón Revisar ahora; solo ver no lo toca", ped("/api/pendientes/revisar", {})[0] == 200 and R("Leo", "/api/pendientes/revisar", {})[0] in (401, 403)); time.sleep(.5)

# la dirección sale sola de las guías anteriores (tres formatos) comparada con el Excel
from reporte_jat import guias as gu_, lugar as lu_
SN = "REMITENTE\nOrigen: CUENCA\nCliente:\nTECNODIGI CIA. LTDA.\nDir: ANTONIO 8-57\nTlf: Correo: 2891409 x@y.ec\nDESTINATARIO\nDestino:\n{c} Palet Lo cubre: Piezas:\n 1 CL {c}\nNombre: {n}\n{n}\nDir.: {d1} \n{d2} \nTeléfono: {t}--\nCod. Postal:\nCI / RUC: {r}\n"
SV = "REMITENTE\nCliente TECNODIGI CIA. LTDA./X\nCiudad CUENCA Teléfono 2891409\nDESTINATARIO\nNombre {n}\nDirección\n{d1}\nDestino {c}//PICHINCHA Teléfonos {t}//\nL|ALT|A 0|0|0"
LA = "REMITENTE: TECNODIGI CIA. LTDA.  -  03182 - BODEGA CUENCA\nANTONIO TEL: 095 880 1947 07\n289 1409\n{g}\nDESTINO: {n}\n {d1}\nAJUSTE FAC-001-101-000030138\n{c} TEL: {t}\n{t}\nPESO: 28 KG"
D = gu_.destinatario
ok("Servientrega nuevo", D(SN.format(n="ANA PRUEBA MUESTRA", d1="AV. UNO Y", d2="C.COM.DOS", c="LATACUNGA", t="0991112223", r="0102030405001")) == {"nombre": "ANA PRUEBA MUESTRA", "direccion": "AV. UNO Y C.COM.DOS", "ciudad": "LATACUNGA", "telefono": "0991112223", "ruc": "0102030405001"}, D(SN.format(n="ANA PRUEBA MUESTRA", d1="AV. UNO Y", d2="C.COM.DOS", c="LATACUNGA", t="0991112223", r="0102030405001")))
ok("Servientrega antiguo", D(SV.format(n="ANA PRUEBA/TIENDA", d1="UNO Y DOS", c="CAYAMBE", t="0991112223")) == {"nombre": "ANA PRUEBA/TIENDA", "direccion": "UNO Y DOS", "ciudad": "CAYAMBE", "telefono": "0991112223", "ruc": ""})
for c, e in (("EL EMPALMEQuevedo", "EL EMPALME"), ("SALITREDaule", "SALITRE"), ("QUITO", "QUITO"), ("Cuenca", "Cuenca")):
    x = D(LA.format(g="LC50000009", n="Ana Prueba", d1="vía Uno y Dos", c=c, t="0991112223")); ok("LAAR " + c, x == {"nombre": "Ana Prueba", "direccion": "vía Uno y Dos", "ciudad": e, "telefono": "0991112223", "ruc": ""}, x)
ok("a nosotros mismos no; basura tampoco", D(SV.format(n="TECNODIGI CIA LTDA", d1="X", c="CUENCA", t="1")) == {} and D("") == {} and D("DESTINO: X") == {} and D("Nombre: \nDir.: \nTeléfono: ") == {})
I = lambda a, b, c="", e="": lu_.iguales({"direccion": a, "ciudad": c}, {"direccion": b, "ciudad": e})
ok("misma dirección cortada", I("AV. 5 DE JUNIO MELCHOR DE BENAVIDES Y C.COM.GALAR", "Av 5 de junio, Melchor de Benavides y C. Com. Galarza, local 3")); ok("otra dirección u otra ciudad", not I("AV. LOJA 1-23 Y CUENCA", "GRAN COLOMBIA 5-60 Y SUCRE") and not I("UNO Y DOS", "UNO Y DOS", "QUITO", "LOJA") and not I("", "X"))
# en el programa, con PDF de verdad (el lector de la prueba los arma en una sola línea, así que se le da el texto)
txt, rd = {}, gu_.destinatario
def guiaDe(n, cli, num, dias, texto): a = pdf(n, f"{num} {cli} {dt.date.fromisoformat(di(dias)).strftime('%d/%m/%Y')}"); txt[num] = texto
gu_.destinatario = lambda t: next((rd(v) for k, v in txt.items() if k in t), {})
rap = lambda n: ped(f"/api/guia/rapida?id={Lp[n]}")[1]
app.base.poner_ajuste("carpeta_guias", gp); app.base.poner_ajuste("excel_linea", None)
A1 = "ROSA AMALIA EJEMPLO"; app.base.crear("J", "clientes", {"razon": A1, "direccion": "AV. LOJA 1-23 Y REMIGIO CRESPO, LOCAL 4", "ciudad": "CUENCA"}); nueva(20, A1)
guiaDe("FAC-000-001-101-000060001 " + A1 + ".pdf", A1, "748133001", 30, SN.format(n=A1, d1="AV. LOJA 1-23 Y", d2="REMIGIO CRE", c="CUENCA", t="0991112223", r="0102030405001")); app.cotejar_solo(); x = rap(20); L0 = x["lugar"]["opciones"][0]
ok("coincide: usa la completa del Excel y no pregunta", not x["lugar"]["pregunta"] and L0["direccion"].endswith("LOCAL 4") and "Coincide" in L0["origen"] and not L0["nueva"] and len(x["lugar"]["opciones"]) == 1, x["lugar"]); ok("teléfono y cédula salen de la guía", (L0["campos"]["celular"], L0["campos"]["ruc"]) == ("0991112223", "0102030405001"), L0)
A2 = "PABLO VARIAS CASAS"; app.base.crear("J", "clientes", {"razon": A2, "direccion": "BOLIVAR 1-11 Y SUCRE", "ciudad": "LOJA"}); app.base.crear("J", "clientes", {"razon": A2, "direccion": "ROCAFUERTE 9-99 Y OLMEDO", "ciudad": "MACHALA"}); nueva(21, A2); app.cotejar_solo(); ok("varias y sin guías: pregunta una vez", rap(21)["lugar"]["pregunta"] and len(rap(21)["lugar"]["opciones"]) == 2, rap(21)["lugar"])
guiaDe("FAC-000-001-101-000060002 " + A2 + ".pdf", A2, "748133002", 60, SN.format(n=A2, d1="ROCAFUERTE 9-99 Y OLMEDO", d2="", c="MACHALA", t="0991112224", r="0102030405")); guiaDe("FAC-000-001-101-000060003 " + A2 + ".pdf", A2, "748133003", 20, SN.format(n=A2, d1="BOLIVAR 1-11 Y SUCRE", d2="", c="LOJA", t="0991112224", r="0102030405")); app.guias._vista = None; app.cotejar_solo(); x = rap(21)["lugar"]; ok("con guías usa la última", not x["pregunta"] and x["opciones"][0]["ciudad"] == "LOJA", x)
app.base.cambiar("J", "despachos", Lp[21], "observaciones", "ENTREGAR EN MACHALA"); x = rap(21)["lugar"]; ok("la nota dice otra: pregunta", x["pregunta"].startswith("La nota"), x); app.base.cambiar("J", "despachos", Lp[21], "observaciones", "FRAGIL"); ok("nota cualquiera no pregunta", not rap(21)["lugar"]["pregunta"])
A3 = "CARLA SIN EXCEL MUESTRA"; nueva(22, A3); guiaDe("FAC-000-001-101-000060004 " + A3 + ".pdf", A3, "LC50000071", 15, LA.format(g="LC50000071", n=A3, d1="Vía a la Costa junto al parque", c="GUAYAQUILGuayaquil", t="0991112225")); app.guias._vista = None; app.cotejar_solo(); x = rap(22); o = x["lugar"]["opciones"][0]; ok("sin ficha: todo sale de la guía", o["nueva"] and o["ciudad"] == "GUAYAQUIL" and not x["lugar"]["pregunta"], x["lugar"])
e, r = ped("/api/guia/preparar", {**x, **o["campos"], "id": Lp[22], "tabla": "despachos", "peso": "20", "bultos": "2", "tamano": "Mediano", "transporte": "LAAR COURIER", "rapida": 1, "nueva": 1})[:2]; l = app.base.linea(Lp[22]); ok("prepara sin pedir la calle secundaria y deja la dirección en la fila", e == 200 and l["direccion"] == "Vía a la Costa junto al parque" and l["ciudad"] == "GUAYAQUIL" and l["bultos"] == "2/2", (e, r, l["direccion"])); ok("a LAAR le va S/N", app.por_crear and [q for v in app.por_crear.values() for q in v if q["id"] == Lp[22]][-1]["secundaria"] == "S/N")
nueva(23, "NADIE CONOCIDO NUEVO"); x = rap(23); ok("cliente nuevo: sin opciones, sin inventar", x["lugar"] == {"pregunta": "", "opciones": []} and not x["calle"], x)
A8 = "MARTA CELULAR LARGO"; ic = app.base.crear("J", "clientes", {"razon": A8, "direccion": "AZUAY 1-11 Y LOJA", "ciudad": "CAYAMBE", "telefono": "09912345670"}); nueva(28, A8); guiaDe("FAC-000-001-101-000060008 " + A8 + ".pdf", A8, "748133008", 9, SN.format(n=A8, d1="AZUAY 1-11 Y LOJA", d2="", c="CAYAMBE", t="09912345670--", r="0102030405")); app.guias._vista = None; app.cotejar_solo(); x = rap(28)
ok("celular con un número de más: se muestra y se avisa", x["celular_dudoso"] == {"dudoso": "09912345670", "origen": "el Excel y la guía 748133008"} and not x["celular"], x["celular_dudoso"]); D8 = app.devoluciones.destino(A8, "0102030405", [], app.guias, None); ok("igual en Devolver a cliente", D8["celular_dudoso"] and D8["celular_dudoso"]["dudoso"] == "09912345670", D8)
io8 = app.base.crear("J", "online", {"serie": "FAC-000-012-101-000008888", "cliente": A8, "telefono": "0991234567"}); x = rap(28); D8 = app.devoluciones.destino(A8, "0102030405", [], app.guias, None); ok("si otra hoja lo tiene bien, usa ese", x["lugar"]["opciones"][0]["campos"]["celular"] == D8["opciones"][0]["campos"]["celular"] == "0991234567" and not x["celular_dudoso"] and not D8["celular_dudoso"], (x["lugar"], D8)); app.base.borrar("J", "online", io8) if hasattr(app.base, "borrar") else app.base.q("DELETE FROM online WHERE id=?", io8)
x = rap(28); e, r = ped("/api/guia/preparar", {**x, "celular": "0991234567", "telefono": "0991234567", "id": Lp[28], "tabla": "despachos", "peso": "3", "bultos": "1", "valor": "50", "transporte": "SERVIENTREGA", "rapida": 1})[:2]; ok("lo corregido queda en la ficha del cliente", e == 200 and app.base.q("SELECT telefono FROM clientes WHERE id=?", ic)[0]["telefono"] == "0991234567", (e, r))
# lo que dice la factura de OneView, direcciones nuevas y observaciones
from reporte_jat import fichas as fi_
fila_ = lambda i: app.base.q("SELECT * FROM clientes WHERE id=?", i)[0]; todas_ = lambda n: [(x["direccion"], x["ciudad"]) for x in app.base.q("SELECT * FROM clientes WHERE razon=? ORDER BY id", n)]
i9 = app.base.crear("J", "clientes", {"razon": "TEL PRUEBA", "direccion": "UNO Y DOS", "ciudad": "LOJA", "telefono": "0991112223"})
ok("otro celular bueno: se agrega y va primero", fi_.telefono(app.base, fi_.SOLO, "TEL PRUEBA", "0985550001") == 1 and fila_(i9)["telefono"] == "0985550001 • 0991112223" and cg.telefonos(fila_(i9)["telefono"])[1] == "0985550001", fila_(i9)); ok("el mismo no se repite", fi_.telefono(app.base, fi_.SOLO, "TEL PRUEBA", "0985550001") == 0)
app.base.cambiar("J", "clientes", i9, "telefono", "0991112223"); ok("si la persona lo quita, no insiste", fi_.telefono(app.base, fi_.SOLO, "TEL PRUEBA", "0985550001") == 0); ok("cortado o de relleno no entra", not any(map(fi_.telefono_util, ("098500434", "0999999999", "09912345670x1", None))))
ok("direcciones de OneView limpias", [fi_.direccion_limpia(x) for x in ("UNO Y DOS SN y SN", "RICAURTE 8-57 y NO APLICA", "LOJA SN y SUCRE", "SAN JUAN")] == ["UNO Y DOS", "RICAURTE 8-57", "LOJA y SUCRE", "SAN JUAN"])
ok("dirección nueva: otra fila y la vieja queda", fi_.direccion_nueva(app.base, "J", "TEL PRUEBA", "ROCAFUERTE 9-99 Y OLMEDO", "MACHALA") and todas_("TEL PRUEBA") == [("UNO Y DOS", "LOJA"), ("ROCAFUERTE 9-99 Y OLMEDO", "MACHALA")]); ok("la misma escrita distinto no se repite", not fi_.direccion_nueva(app.base, "J", "TEL PRUEBA", "Rocafuerte 9-99 y Olmedo esquina", "Machala") and len(todas_("TEL PRUEBA")) == 2)
app.base.borrar("J", "clientes", app.base.q("SELECT max(id) x FROM clientes WHERE razon='TEL PRUEBA'")[0]["x"]); ok("si la borraron, no vuelve", not fi_.direccion_nueva(app.base, "J", "TEL PRUEBA", "ROCAFUERTE 9-99 Y OLMEDO", "MACHALA"))
ok("no enviar factura: se entiende", [fi_.pide_sin_factura(app.base, None, x) for x in ("No manden la factura por favor", "es regalo, no pongan el precio", "enviar sin factura", "NO ENVIAR FACTURA", "SOLO FACTURA", "enviar la factura", "no hay stock, factura 123 lista", "no contesta")] == [True] * 4 + [False] * 4, [fi_.pide_sin_factura(app.base, None, x) for x in ("No manden la factura por favor", "es regalo, no pongan el precio", "enviar sin factura", "NO ENVIAR FACTURA", "SOLO FACTURA", "enviar la factura", "no hay stock, factura 123 lista", "no contesta")]); ok("no se confunde con solo documento", not __import__("reporte_jat.reglas").reglas.es_solo_documento(fi_.observar("FRAGIL", "ANA, 099", True)))
A7 = "LUCIA PIDE OTRA CASA"; app.base.crear("J", "clientes", {"razon": A7, "ruc": "0102030405", "direccion": "BOLIVAR 1-11 Y SUCRE", "ciudad": "LOJA", "telefono": "0991112230"}); nueva(30, A7); nueva(31, A7); app.base.cambiar("J", "despachos", Lp[30], "observaciones", "FRAGIL")
pg7 = lambda n, **k: ped("/api/guia/preparar", {**rap(n), "id": Lp[n], "tabla": "despachos", "peso": "3", "bultos": "1", "valor": "50", "transporte": "SERVIENTREGA", "rapida": 1} | k)
e = pg7(30, nombre="MARIA PEREZ", ruc="1710034065", calle="ROCAFUERTE", numero="9-99", secundaria="OLMEDO", ciudad="MACHALA", celular="0991234567", telefono="0991234567", otra="1", sin_factura=1); l = app.base.linea(Lp[30])
ok("otra persona: se anota en su factura", e[0] == 200 and l["observaciones"] == "FRAGIL · VA A OTRA PERSONA POR SOLICITUD DEL CLIENTE: MARIA PEREZ, 0991234567 · NO ENVIAR FACTURA" and l["ciudad"] == "MACHALA" and "ROCAFUERTE" in l["direccion"], (e[:2], l["observaciones"], l["direccion"])); ok("y no entra en la ficha del cliente", todas_(A7) == [("BOLIVAR 1-11 Y SUCRE", "LOJA")] and app.base.q("SELECT telefono FROM clientes WHERE razon=?", A7)[0]["telefono"] == "0991112230", todas_(A7)); ok("la guía sabe que va sin factura", [q for v in app.por_crear.values() for q in v if q["id"] == Lp[30]][-1]["sin_factura"] is True)
pg7(30, nombre="MARIO PEREZ", calle="ROCAFUERTE", numero="9-99", secundaria="OLMEDO", ciudad="MACHALA", celular="0991234567", otra="1", sin_factura=""); ok("si se corrige no se repite", app.base.linea(Lp[30])["observaciones"] == "FRAGIL · VA A OTRA PERSONA POR SOLICITUD DEL CLIENTE: MARIO PEREZ, 0991234567" or app.base.linea(Lp[30])["observaciones"].count("OTRA PERSONA") == 1 and "NO ENVIAR" not in app.base.linea(Lp[30])["observaciones"], app.base.linea(Lp[30])["observaciones"])
pg7(31, calle="GRAN COLOMBIA", numero="7-77", secundaria="TARQUI", ciudad="CUENCA", otra="0"); ok("mismo cliente, otra dirección: fila nueva en CLIENTES UNIFICADOS", todas_(A7)[1:] == [("GRAN COLOMBIA 7-77 Y TARQUI", "CUENCA")] and app.base.linea(Lp[31])["ciudad"] == "CUENCA" and not app.base.linea(Lp[31])["observaciones"], todas_(A7))
A6 = "PEDRO PIDE POR WHATSAPP"; app.base.crear("J", "clientes", {"razon": A6, "direccion": "BOLIVAR 1-11 Y SUCRE", "ciudad": "LOJA", "telefono": "0991112231"}); nueva(32, A6)
with app.base.cambio() as con: con.execute("INSERT INTO notas(secuencial,cuando,quien,chat,texto,origen,motivo,clave) VALUES(?,?,?,?,?,?,?,?)", (app.base.linea(Lp[32])["secuencial"], di(0) + " 10:00", "Ana", "V", "Nombre: Rosa Vera Leon\nDirección: Rocafuerte 9-99 y Olmedo\nCiudad: Machala\nCelular: 0987654321\nno manden la factura", "WhatsApp", "factura", "k-pw"))
app.base.crear("J", "clientes", {"razon": "CIUDAD MACHALA", "direccion": "X", "ciudad": "MACHALA"}); x = rap(32); o = x["lugar"]["opciones"][0]; ok("WhatsApp pide otra dirección: pregunta", x["lugar"]["pregunta"].startswith("En WhatsApp") and o["ciudad"].upper() == "MACHALA" and o.get("otra") == "ROSA VERA LEON" and o["campos"]["celular"] == "0987654321" and x["sin_factura"], x["lugar"])
nueva(24, "ROSA EJEMPLO"); ok("nombre parecido no hereda la dirección", rap(24)["lugar"]["opciones"] == [], rap(24)["lugar"])
# guía ya hecha cuyo archivo no dice la factura
A5 = "BRUNO HECHO YA PRUEBA"; nueva(25, A5, 2); guiaDe("Bruno Hecho Ya Prueba.pdf", A5, "LC50000081", 1, LA.format(g="LC50000081", n="Bruno Hecho Ya Prueba", d1="Uno y Dos", c="QUITO", t="0991112226")); guiaDe("Bruno Hecho Ya Prueba viejo.pdf", A5, "LC50000082", 40, LA.format(g="LC50000082", n="Bruno Hecho Ya Prueba", d1="Uno y Dos", c="QUITO", t="0991112226")); app.guias._vista = None; app.cotejar_solo()
x = [v for (n, i), v in Pe().items() if n == "25"][0]["pdf"]; ok("la reconoce por el nombre y la fecha, y pregunta", x and x["guia"] == "LC50000081", x); ped("/api/pendientes/no-es", {"id": Lp[25], "guia": "LC50000081"}); ok("si no es, no insiste", [v for (n, i), v in Pe().items() if n == "25"][0]["pdf"] is None); app.base.poner_ajuste("guias_no", "[]"); ped("/api/guias/poner", {"guias": [x]}); ok("si es, sale de la lista", "25" not in qf() and app.base.linea(Lp[25])["guia"] == "LC50000081")
nueva(26, A5); ok("una guía ya puesta no se ofrece a otra", [v for (n, i), v in Pe().items() if n == "26"][0]["pdf"] is None)
# ventas online en Pendientes: la dirección llega por WhatsApp o correo
from reporte_jat import recado as rc_
app.base.crear("J", "clientes", {"razon": "CIUDADES DE PRUEBA", "direccion": "X", "ciudad": "SANTO DOMINGO"}); app.base.crear("J", "clientes", {"razon": "CIUDADES DE PRUEBA 2", "direccion": "X", "ciudad": "GUAYAQUIL"})
ON = lambda n: f"FAC-000-012-101-0000090{n:02d}"; Lo = {}
def venta(n, cli, dia=0, **k): Lo[n] = app.base.crear("J", "online", {"serie": k.pop("serie", ON(n)), "cliente": cli, "fecha": di(dia), "valor": 80, **k})
po = lambda: {-x["id"]: x for x in ped("/api/pendientes")[1]["filas"] if x["online"]}; oq = lambda: {n: (po()[i]["imprimir"], po()[i]["guia"]) for n, i in Lo.items() if i in po()}
venta(1, "ANA COMPRA ONLINE", direccion="CASA DE LA FACTURA 1 Y 2", ciudad="CUENCA", cedula="0102030400", telefono="0991110000"); venta(2, "CON GUIA ONLINE", guia="748144001"); venta(3, "EGRESO", serie="EGR-001-001-101-000025999"); venta(4, "SOLO PAPEL", observaciones="SOLO FACTURA"); venta(5, "VIEJA ONLINE", 20); venta(6, "ANULADA", observaciones="ANULADA"); venta(7, "A MANO", serie="VENTAS ONLINE FAC-012-101-000009007"); venta(8, "MUY VIEJA", 80)
ok("online: qué falta", oq() == {1: (True, True), 4: (True, False), 5: (False, True), 7: (False, True)}, oq())
ok("online: marcar impresa", ped("/api/imprimir/marcar", {"facturas": [ON(1)], "estado": "impresa"})[0] == 200 and oq()[1] == (False, True)); ok("inventada no", ped("/api/imprimir/marcar", {"facturas": ["FAC-000-099-101-000000001"], "estado": "impresa"})[0] == 400)
ro = lambda n: ped(f"/api/guia/rapida?id=-{Lo[n]}")[1]; x = ro(1)["lugar"]; ok("sin mensaje: lo pide, no usa la de la factura", x["pedir"] and not x["opciones"] and x["factura"]["direccion"].startswith("CASA"), x)
ok("mensaje sin dirección: no guarda", ped("/api/pendientes/mensaje", {"id": -Lo[1], "texto": "hola, gracias"})[0] == 400 and ro(1)["lugar"]["pedir"])
ok("solo ver no pega", R("Leo", "/api/pendientes/mensaje", {"id": -Lo[1], "texto": "x"})[0] in (401, 403))
ped("/api/pendientes/mensaje", {"id": -Lo[1], "texto": "Nombre: Luis Recibe Otro\nDirección: Av. Quito 100 y Loja\nCiudad: Santo Domingo\nCel: 099 111 2225"}); x = ro(1)["lugar"]; o = x["opciones"][0]
ok("pegado: datos de quien recibe", (o["ciudad"], o["campos"]["nombre"], o["campos"]["celular"]) == ("SANTO DOMINGO", "LUIS RECIBE OTRO", "0991112225") and not x["pregunta"], x); ok("la cédula del comprador no se le pone a otro", o["campos"]["ruc"] == "")
ped("/api/pendientes/mensaje", {"id": -Lo[1], "texto": "Dirección: Cdla. Kennedy mz 4 villa 5\nCiudad: Guayaquil"}); x = ro(1); o = x["lugar"]["opciones"][0]; ok("el último pegado manda; misma persona conserva cédula y celular", o["ciudad"] == "GUAYAQUIL" and (o["campos"]["ruc"], o["campos"]["celular"], o["campos"]["nombre"]) == ("0102030400", "0991110000", "ANA COMPRA ONLINE") and not x["lugar"]["pregunta"], x["lugar"])
e, r = ped("/api/guia/preparar", {**x, **o["campos"], "id": Lo[1], "tabla": "online", "peso": "5", "bultos": "1", "transporte": "SERVIENTREGA", "rapida": 1, "nueva": 1})[:2]; l = app.base.q("SELECT * FROM online WHERE id=?", Lo[1])[0]; ok("prepara y deja la dirección del mensaje en Ventas online", e == 200 and "Kennedy" in l["direccion"] and l["ciudad"] == "GUAYAQUIL" and l["cedula"] == "0102030400" and l["cliente"] == "ANA COMPRA ONLINE", (e, r, l))
app.base.cambiar("J", "online", Lo[1], "guia", "748144002"); ok("con guía sale", 1 not in oq())
venta(9, "MARIA WHATSAPP PRUEBA"); hoy_ = dt.datetime.now().strftime("%Y-%m-%d %H:%M"); app.notas.anotar([{"cuando": hoy_, "quien": "Ventas", "texto": f"factura {ON(9)}\nDirección: Av. Uno 1-2 y Dos\nCiudad: Guayaquil\nTel 0991112226"}], "Alertas JAT"); x = ro(9)["lugar"]; ok("la nota de WhatsApp entra sola", x["opciones"] and x["opciones"][0]["ciudad"] == "GUAYAQUIL" and "WhatsApp" in x["opciones"][0]["origen"] and not x["pregunta"], x)
venta(10, "PEDRO SIN NUMERO MENSAJE"); app.notas.anotar([{"cuando": hoy_, "quien": "Ventas", "texto": "Pedro Sin Numero Mensaje\nDirección: Calle Tres y Cuatro\nCiudad: Santo Domingo"}], "Alertas JAT"); ok("la reconoce por el nombre", ro(10)["lugar"]["opciones"] and ro(10)["lugar"]["opciones"][0]["ciudad"] == "SANTO DOMINGO", ro(10)["lugar"])
venta(11, "UNO JUNTO"); venta(12, "DOS JUNTO"); app.notas.anotar([{"cuando": hoy_, "quien": "V", "texto": f"{ON(11)} y {ON(12)}\nDirección: Av. Cinco y Seis\nCiudad: Guayaquil"}], "Alertas JAT"); ok("mensaje de varias facturas: pregunta", "varias" in ro(11)["lugar"]["pregunta"], ro(11)["lugar"])
guiaDe(ON(12) + " DOS JUNTO.pdf", "DOS JUNTO", "748144012", 0, SN.format(n="DOS JUNTO", d1="A Y B", d2="", c="QUITO", t="0991112226", r="0102030400")); app.guias._vista = None; app.cotejar_solo(); ok("guía ya hecha en OneDrive: no la pide", 12 not in oq() or not oq()[12][1] or po()[Lo[12]]["pdf"], oq())
for t in ("", None, "Dirección:", "\n" * 5000, "Dirección: " + "x" * 9000, "0" * 5000, "Nombre: <b>X</b>\nDirección: <script>1</script> y Dos", ": : :\n= =", "Cédula: 99999999999999999999"):
    x = rc_.leer(t, ["quito"]); ok("mensaje raro no lo rompe", len(x["direccion"]) <= 250 and len(x["nombre"]) <= 100, x)
# la guía se puede hacer antes de imprimir: la factura no se pierde de Imprimir
nueva(40, "GUIA ANTES PRUEBA"); venta(40, "GUIA ANTES ONLINE"); pq = lambda i: next(((x["imprimir"], x["guia"]) for x in ped("/api/pendientes")[1]["filas"] if x["id"] == i), None)
dg = dict(nombre="GUIA ANTES PRUEBA", ruc="0102030400", ciudad="QUITO", calle="UNO", numero="1", secundaria="DOS", telefono="0991112240", celular="0991112240", contenido="X", peso="3", bultos="1", valor="50", transporte="SERVIENTREGA", rapida=1)
for i, t, sx_, gn in ((Lp[40], "despachos", PN(40), "748166040"), (-Lo[40], "online", ON(40), "748166041")):
    ok("prepara " + t, ped("/api/guia/preparar", dg | {"id": abs(i), "tabla": t, "comentario": sx_})[0] == 200); ok("creada " + t, ped("/api/guia/creada", {"guia": gn, "documento": sx_})[0] == 200)
    ok("sigue por imprimir y ya no pide guía " + t, pq(i) == (True, False), pq(i)); ped("/api/imprimir/marcar", {"facturas": [sx_], "estado": "abierta"}); ped("/api/imprimir/marcar", {"facturas": [sx_], "estado": "pendiente"}); ok("“No salió” no la pierde " + t, pq(i) == (True, False), pq(i)); ped("/api/imprimir/marcar", {"facturas": [sx_], "estado": "impresa"}); ok("impresa sale " + t, pq(i) is None)
nueva(41, "GUIA DE FUERA", guia="748166042"); ok("con guía de OneDrive sin imprimir: no se pide", pq(Lp[41]) is None)
nueva(42, "IMPRESA ANTES"); ped("/api/imprimir/marcar", {"facturas": [PN(42)], "estado": "impresa"}); ped("/api/guia/preparar", dg | {"id": Lp[42], "tabla": "despachos", "comentario": PN(42)}); ok("preparar no borra que ya salió", pq(Lp[42]) == (False, True))
# la hoja Ventas online se llena sola con la guía y con WhatsApp
fo = lambda n: app.base.q("SELECT * FROM online WHERE id=?", Lo[n])[0]; llena = lambda: (setattr(app.guias, "_vista", None), app.cotejar_solo()); av = lambda n, t, q="Ventas": app.notas.anotar([{"cuando": hoy_, "quien": q, "texto": t}], "Alertas JAT")
venta(20, "ELSA GUIA PRUEBA", guia="748155020"); guiaDe(ON(20) + " ELSA.pdf", "ELSA GUIA PRUEBA", "748155020", 0, SN.format(n="ELSA GUIA PRUEBA", d1="AV. NUEVE 1-2 Y DIEZ", d2="", c="LATACUNGA", t="0991112230", r="0102030400")); llena(); x = fo(20)
ok("se llena con la guía", (x["direccion"], x["ciudad"], x["telefono"], x["cedula"], x["transporte"]) == ("AV. NUEVE 1-2 Y DIEZ", "LATACUNGA", "0991112230", "0102030400", "SERVIENTREGA"), x)
app.base.cambiar("J", "online", Lo[20], "telefono", None); app.base.cambiar("J", "online", Lo[20], "direccion", "CORREGIDA A MANO 5"); llena(); ok("lo borrado o corregido no se vuelve a poner", fo(20)["telefono"] is None and fo(20)["direccion"] == "CORREGIDA A MANO 5" and fo(20)["ciudad"] == "LATACUNGA", fo(20))
venta(21, "FABIO WHATS PRUEBA", valor=90); av(21, f"factura {ON(21)}\nDirección: Av. Once 1-2 y Doce\nCiudad: Guayaquil\nCel 0991112231\n2 bultos 14 kg"); llena(); x = fo(21); ok("se llena con WhatsApp", (x["direccion"], x["ciudad"], x["telefono"], x["bultos"], x["peso"], x["guia"]) == ("Av. Once 1-2 y Doce", "GUAYAQUIL", "0991112231", "2/2", 14, None), x)
app.base.cambiar("J", "online", Lo[21], "guia", "748155021"); guiaDe(ON(21) + " FABIO.pdf", "FABIO WHATS PRUEBA", "748155021", 0, SN.format(n="FABIO WHATS PRUEBA", d1="CALLE TRECE Y CATORCE", d2="", c="QUITO", t="0991112231", r="")); llena(); x = fo(21); ok("la guía corrige lo que puso WhatsApp", (x["direccion"], x["ciudad"], x["bultos"]) == ("CALLE TRECE Y CATORCE", "QUITO", "2/2"), x)
venta(22, "GINA MANO PRUEBA", direccion="ESCRITA A MANO 77", guia="748155022"); guiaDe(ON(22) + " GINA.pdf", "GINA MANO PRUEBA", "748155022", 0, SN.format(n="GINA MANO PRUEBA", d1="OTRA 1 Y 2", d2="", c="QUITO", t="0991112232", r="")); llena(); ok("lo escrito a mano manda", fo(22)["direccion"] == "ESCRITA A MANO 77" and fo(22)["ciudad"] == "QUITO", fo(22))
venta(23, "HUGO REGALO PRUEBA", cedula="0102030400"); av(23, f"factura {ON(23)}\nRecibe: Ines Distinta Persona\nCédula: 0912345675\nDirección: Quince 1 y Dieciseis\nCiudad: Guayaquil"); venta(24, "JULIA REGALO PRUEBA"); av(24, f"factura {ON(24)}\nRecibe: Ines Distinta Persona\nCédula: 0912345675\nDirección: Quince 1 y Dieciseis\nCiudad: Guayaquil"); llena(); ok("la cédula de quien recibe no es la del comprador", fo(23)["cedula"] == "0102030400" and fo(24)["cedula"] is None and fo(24)["ciudad"] == "GUAYAQUIL", (fo(23), fo(24)))
venta(25, "UNO PAR PRUEBA"); venta(26, "DOS PAR PRUEBA"); av(25, f"{ON(25)} y {ON(26)}\nDirección: Av. Veinte y Treinta\nCiudad: Guayaquil\n4 bultos"); llena(); ok("mensaje de varias: no adivina", fo(25)["direccion"] is None and fo(26)["bultos"] is None, fo(25))
venta(27, "KATY FICHA PRUEBA", direccion="FACTURA 10-20 Y SUCRE", ciudad="CUENCA", guia="748155027"); app.base.crear("J", "clientes", {"razon": "KATY FICHA PRUEBA", "direccion": "FACTURA 10-20 Y SUCRE", "ciudad": "CUENCA"}); guiaDe(ON(27) + " KATY.pdf", "KATY FICHA PRUEBA", "748155027", 0, SN.format(n="KATY FICHA PRUEBA", d1="VERDADERA 30-40 Y BOLIVAR", d2="", c="LOJA", t="0991112233", r="")); llena(); ok("la de la factura se cambia por la de la guía", (fo(27)["direccion"], fo(27)["ciudad"]) == ("VERDADERA 30-40 Y BOLIVAR", "LOJA"), fo(27))
hn = len(app.base.q("SELECT 1 FROM historial")); app._online_visto = None; llena(); llena(); ok("repetir no cambia nada", len(app.base.q("SELECT 1 FROM historial")) == hn); h_ = [x for x in app.base.q("SELECT quien FROM historial WHERE tabla='online' AND fila=?", Lo[21])]; ok("queda en el historial de dónde salió", {"WhatsApp (solo)", "Guía PDF (solo)"} <= {x["quien"] for x in h_})
with app.base.cambio() as con: con.executemany("INSERT INTO online(serie,cliente,fecha,guia) VALUES(?,?,?,?)", [(f"FAC-000-013-101-{i:09d}", f"MASIVA {i}", di(3), f"7490{i:05d}") for i in range(1, 5001)])
app.guias._lista = [*app.guias._lista, *((f"/x/FAC-000-001-101-{i:09d} JUAN PEREZ EJEMPLO {i}.pdf", 1.0, 1) for i in range(5000))]; app._online_visto = None; t0 = time.time(); app.llenar_online(); t1 = time.time() - t0; ok("5000 ventas contra 5000 PDF en menos de 6 s", t1 < 6, t1); t0 = time.time(); app.llenar_online(); ok("sin cambios no trabaja", time.time() - t0 < .05)
with app.base.cambio() as con: con.execute("DELETE FROM online WHERE serie LIKE 'FAC-000-013-101-%'"); con.execute("DELETE FROM clientes WHERE razon='KATY FICHA PRUEBA'")
with app.base.cambio() as con: con.execute("DELETE FROM online WHERE id IN (%s)" % ",".join(map(str, Lo.values()))); con.execute("DELETE FROM notas WHERE secuencial LIKE 'FAC-000-012-101-0000090%'"); con.execute("DELETE FROM clientes WHERE razon LIKE 'CIUDADES DE PRUEBA%'")
gu_.destinatario = rd; app.base.poner_ajuste("carpeta_guias", None)
with app.base.cambio() as con: con.execute("DELETE FROM clientes WHERE razon IN (?,?,?)", (A1, A2, A3))
app.base._reporte = None
si_.onedrive_apagado = oa; gc = gc0; app.sinc.e = sv_[0]; app.base.poner_ajuste("excel_linea", sv_[1]); app.base.poner_ajuste("carpeta_guias", sv_[2])
with app.base.cambio() as con: con.execute("DELETE FROM facturas WHERE secuencial LIKE ?", (PN(0)[:-2] + "%",)); app.base._reporte = None
# devolver a cliente (Excel inventado con los mismos títulos del real)
from reporte_jat import devoluciones as dv_
T_ = ["FECHA INGRESO", "FACTURA", "FECHA FACTURA", "No. identificación", "REMITE - CLIENTE", "GUIAS TRANSPORTE", "CODIGO DE BARRAS", "DESCRIPCION ", "CANTIDAD", "OBSERVACIONES ESTADO DEL PRODUCTO", "REVISADO POR", "FALLA QUE REPORTA EL CLIENTE", "SOLUCION SUGERIDA", "DOCUMENTO SOLUCION", "BODEGA"]
hy = dt.datetime.combine(dt.date.today(), dt.time()); FX = "FAC-000-001-101-0000777"; w = openpyxl.Workbook(); f = w.active; f.append(T_)
def fd(n, cli, guia, prod, sol, doc=None, fecha=hy, ruc="1710034065001", fac=None): f.append([fecha, fac or f"{FX}{n}", hy, ruc, cli, guia, "059320231039", prod, "1.00", "SIN FALLAS", "ANA", "NO <SUENA> & VIBRA", sol, doc, None])
fd("01", "ZOE PRUEBA DEV", "LC50000077", "GUITARRA A", "CAMBIO"); fd("02", "ZOE PRUEBA DEV", "LC50000077", "GUITARRA B", "CAMBIO", fac="FAC-001-101-000077702"); fd("03", "ZOE PRUEBA DEV", "LC50000077", "PARLANTE", "NCC")
fd("04", "HUGO PRUEBA DEV", "751000001", "BAJO", "CAMBIO", "CARTA DE CONSTANCIA GRM-000-001-101-000019694 - GUIA SERVIENTREGA:"); fd("05", "INES PRUEBA DEV", "751000002", "BAJO", "CAMBIO", "CARTA DE CONSTANCIA GUIA SERVIENTREGA:748580880"); fd("06", "LUIS PRUEBA DEV", "751000003", "BAJO", "GARANTIA", "REP-000-001-101-000000400")
fd("07", "OLGA PRUEBA DEV", "751000004", "BAJO", "CAMBIO ENVIADO DESDE LOCAL"); fd("08", "PEPE PRUEBA DEV", "751000005", "BAJO", "CAMBIO", fecha=hy - dt.timedelta(days=200)); fd("09", "RITA PRUEBA DEV", "751000006", "BAJO", "REEMPLAZO"); f.append([None] * 6 + ["123", "CUERDAS", 2, None, None, None, "REEMPLAZO"]); f.append([None] * 15); f.append([None] * 6 + ["9", "HUERFANA", 1])
rx = os.path.join(d, "DEVOLUCIONES CLIENTES 2026.xlsx"); w.save(rx)
ok("sin Excel lo pide", ped("/api/devoluciones")[1]["conectado"] is False); ok("otro Excel no sirve", ped("/api/devoluciones/excel", {"ruta": ruta})[0] == 400); ok("un archivo roto no sirve", ped("/api/devoluciones/subir", crudo=b"hola")[0] == 400 and not app.devoluciones.ruta)
ok("sube el Excel", ped("/api/devoluciones/subir", crudo=open(rx, "rb").read())[0] == 200 and ped("/api/devoluciones")[1]["copia"]); ok("o lo usa de su carpeta", ped("/api/devoluciones/excel", {"ruta": rx})[0] == 200); ok("lo encuentra solo", dv_.buscar_excel([d]) == [rx])
P_ = lambda: {x["cliente"].split()[0]: x for x in ped("/api/devoluciones")[1]["filas"]}; pd_ = P_(); ok("pendientes: solo lo que vuelve y no tiene guía", sorted(pd_) == ["HUGO", "RITA", "ZOE"], sorted(pd_)); ok("no cuenta la nota de crédito", pd_["ZOE"]["cuantos"] == 2); ok("casillas combinadas", pd_["RITA"]["cuantos"] == 2)
ok("busca las demás", [x["cliente"] for x in ped("/api/devoluciones?texto=luis+prueba")[1]["filas"]] == ["LUIS PRUEBA DEV"])
app.base.crear("J", "clientes", {"razon": "ZOE PRUEBA DEV", "ruc": "1710034065001", "direccion": "CALLE UNO 12 Y DOS", "ciudad": "AMBATO", "telefono": "0991112223"})
z = ped("/api/devoluciones/abrir", {"clave": pd_["ZOE"]["clave"]})[1]; iz = z["id"]; ok("marca solo lo que vuelve", [x["va"] for x in z["items"]] == [True, True, False]); ok("dirección sola", z["destino"]["opciones"][0]["campos"]["ciudad"] == "AMBATO", z["destino"]); ok("abrirla dos veces es la misma", ped("/api/devoluciones/abrir", {"clave": pd_["ZOE"]["clave"]})[1]["id"] == iz)
ok("completa la serie de la factura", z["documento"] == "DEVOLUCION DE MERCADERIA " + FX + "01 Y 77702", z["documento"]); gd = lambda **c: ped("/api/devoluciones/guardar", {"id": iz, "campos": c})
ok("no deja sin productos", gd(van=[])[0] == 400); ok("GRM corta", gd(grm="20309")[1]["grm"] == "GRM-000-001-101-000020309"); ok("GRM mala", gd(grm="hola")[0] == 400); ok("la guía con la que llegó no vale", gd(guia="LC50000077")[0] == 400); ok("guía mal escrita", gd(guia="123")[0] == 400)
q_ = z["destino"]["opciones"][0]["campos"] | {"id": iz, "tabla": "devoluciones", "peso": "4,5", "bultos": 1, "transporte": "SERVIENTREGA", "contenido": "INSTRUMENTOS MUSICALES", "rapida": 1}; n0 = [len(app.base.q("SELECT 1 FROM " + t)) for t in ("online", "despachos", "facturas")]
ap_ = lambda **k: ped("/api/devoluciones/aprender", {"transporte": "SERVIENTREGA", "fijos": {"transportista": "0990000000001 TRANSPORTE", "placa": "abc-123", "dias": 2, "motivo": "X"} | k})[0]
ok("aprende placa y transportista", (ap_(), ap_(placa=""), ap_(dias=-1), ped("/api/devoluciones/aprender", {"transporte": "OTRO", "fijos": {}})[0]) == (200, 400, 400, 400) and ped("/api/devoluciones/abrir", {"id": iz})[1]["grm_fijos"]["SERVIENTREGA"]["placa"] == "ABC-123")
ok("pide el valor", ped("/api/guia/preparar", q_)[0] == 400); r_ = ped("/api/guia/preparar", q_ | {"valor": 80, "ciudad": "BAÑOS"}); ok("prepara", r_[0] == 200 and r_[1]["pdf"].endswith("ZOE PRUEBA DEV"), r_); pg_ = ped("/api/guia/pendiente")[1]; ok("Servientrega recibe todo", (pg_["ids"], pg_["ciudad"], pg_["valor"], pg_["peso"]) == (["1710034065", "1710034065001"], "BAÑOS", "80", "4.50"), pg_)
ok("llega el número", ped("/api/guia/creada", {"guia": "748999001", "documento": pg_["documento"]})[0] == 200); z = ped("/api/devoluciones/abrir", {"id": iz})[1]; ok("la carta usa el destino de la guía", (z["guia"], z["usado"]["ciudad"], z["bultos"]) == ("748999001", "BAÑOS", 1), z)
ok("texto para el Excel", z["para_excel"] == "CARTA DE CONSTANCIA GRM-000-001-101-000020309 GUIA SERVIENTREGA: 748999001", z["para_excel"]); ok("no toca facturas ni ventas online", n0 == [len(app.base.q("SELECT 1 FROM " + t)) for t in ("online", "despachos", "facturas")]); ok("no cambia el Excel", dv_.leer(rx)[0]["documento"] == "")
ir_ = ped("/api/devoluciones/abrir", {"clave": pd_["RITA"]["clave"]})[1]["id"]; ok("no repite guía ni GRM", all(ped("/api/devoluciones/guardar", {"id": ir_, "campos": c})[0] == 400 for c in ({"guia": "748999001"}, {"grm": "20309"}))); ok("con guía hecha no cambia productos", gd(van=[z["items"][0]["fila"]])[0] == 400)
ok("a medias sale primero", ped("/api/devoluciones")[1]["filas"][0]["cliente"] == "ZOE PRUEBA DEV"); gd(carta=1, hecha=1); ok("terminada sale de la lista", "ZOE" not in P_()); ok("queda en el respaldo", bool(sqlite3.connect(app.base.respaldar("prueba", obligar=True) or max((os.path.join(app.base.respaldos, x) for x in os.listdir(app.base.respaldos)), key=os.path.getmtime)).execute("SELECT 1 FROM devoluciones WHERE guia='748999001'").fetchone()))
def hoja(num, x, y):        # PDF A4 mínimo con el número escrito en ese lugar
    c = f"BT /F1 14 Tf {x} {y} Td (*{num}*) Tj ET".encode(); o = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>", b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>", b"<</Length %d>>stream\n" % len(c) + c + b"\nendstream", b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    s_, pos = b"%PDF-1.4\n", []
    for n, q in enumerate(o, 1): pos.append(len(s_)); s_ += b"%d 0 obj" % n + q + b"endobj\n"
    return s_ + b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % v for v in pos) + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % len(s_)
import struct
from reporte_jat import etiqueta as et_
tam_ = lambda i: struct.unpack(">II", i[16:24]); i1, _ = et_.de_pdf(hoja("748999001", 400, 760), "748999001"); i2, _ = et_.de_pdf(hoja("748999001", 60, 200), "748999001")
ok("recorta la etiqueta", 1.2 < tam_(i1)[0] / tam_(i1)[1] < 1.6, tam_(i1)); ok("otra hoja va entera", tam_(i2)[1] > tam_(i2)[0]); ok("PDF de otra guía no", et_.de_pdf(hoja("748999002", 400, 760), "748999001") == (None, True)); ok("PDF roto no tumba", et_.de_pdf(b"%PDF-x", "1") == (None, False))
et = lambda c: ped(f"/api/devoluciones/etiqueta?id={iz}", crudo=c)[0]; ok("rechaza el de otra guía y lo que no es imagen", (et(hoja("748999002", 400, 760)), et(b"hola")) == (400, 400)); fz = lambda: ped("/api/devoluciones/abrir", {"id": iz})[1]["etiqueta"]; ok("sin etiqueta todavía", fz() == "")
pe_ = os.path.join(d, z["pdf"] + ".pdf"); open(pe_, "wb").write(hoja("748999001", 400, 760)); gl_ = app.guias._lista; app.guias._lista = [(pe_, os.path.getmtime(pe_), os.path.getsize(pe_))]; ok("la saca sola de la carpeta", fz().startswith("data:image/png")); os.remove(pe_); ok("queda guardada aunque muevan el PDF", bool(fz())); app.guias._lista = gl_; ok("también a mano", et(hoja("748999001", 400, 760)) == 200)
os.rename(rx, rx + "x"); e_ = ped("/api/devoluciones"); ok("si mueven el Excel lo dice", e_[0] == 200 and "No encuentro" in e_[1]["error"], e_); os.rename(rx + "x", rx)
with app.base.cambio() as con: con.execute("DELETE FROM clientes WHERE razon='ZOE PRUEBA DEV'"); con.execute("DELETE FROM devoluciones")
app.por_crear.clear()
# actualizaciones (sin internet: se imita a GitHub)
from reporte_jat import sistema
bv, iv = sistema.buscar_version, sistema.instalar_version; hay_ = {"version": "99.0.0", "url": "x", "peso": 1, "huella": "", "novedades": "Algo"}; act = lambda: ped("/api/actualizacion")[1]
def falla(*a): raise OSError("sin internet")
sistema.buscar_version = falla; ok("sin internet lo dice", ped("/api/actualizacion/buscar", {})[1]["estado"] == "mal"); ok("sin versión nueva no instala", ped("/api/actualizacion/instalar", {})[0] == 400)
sistema.buscar_version = lambda: None; ok("al día", (ped("/api/actualizacion/buscar", {})[1]["estado"], act()["actual"]) == ("aldia", sistema.VERSION)); ok("sola, no pregunta a cada rato", (setattr(sistema, "buscar_version", falla), app.buscar_act()["estado"])[1] == "aldia")
sistema.buscar_version = lambda: hay_; ok("hay nueva", (ped("/api/actualizacion/buscar", {})[1]["estado"], act()["version"]) == ("hay", "99.0.0"))
ped("/api/usuario", {"nombre": "Leo2", "clave": "1234"}); G["Leo2"] = "jat=" + app.base.entrar("Leo2", "1234"); ok("un compañero no actualiza", all(R("Leo2", "/api/actualizacion" + x, c)[0] in (401, 403) for x, c in (("", None), ("/buscar", {}), ("/instalar", {}))))
sistema.instalar_version = falla; ped("/api/actualizacion/instalar", {}); time.sleep(.3); ok("si falla la descarga sigue igual", act()["estado"] == "mal" and not app.debe_cerrar)
app.tarea = {"estado": "trabajando"}; ok("no interrumpe al traer el Excel", ped("/api/actualizacion/instalar", {})[0] == 400); app.tarea = {"estado": "nada"}
pasos = []; sistema.instalar_version = lambda x, av: (pasos.append(1), av(50), time.sleep(.4)); ped("/api/actualizacion/instalar", {}); ok("dos toques, una descarga", ped("/api/actualizacion/instalar", {})[1]["estado"] == "bajando" and len(pasos) == 1)
time.sleep(3.3); ok("al terminar pide cerrar", act()["estado"] == "cerrando" and app.debe_cerrar); sistema.buscar_version, sistema.instalar_version = bv, iv
import hashlib, pathlib
ex = pathlib.Path(d, "nuevo.exe"); ex.write_bytes(os.urandom(1_200_000)); hu = "sha256:" + hashlib.sha256(ex.read_bytes()).hexdigest(); dst = os.path.join(d, "bajado.exe")
def baja(**k):
    try: sistema.bajar({"url": ex.as_uri(), "peso": 1_200_000, "huella": hu} | k, dst); return os.path.exists(dst)
    except OSError: return "mal" if not os.path.exists(dst) else "quedó"
ok("descarga completa sirve; cortada o cambiada se borra", (baja(), baja(peso=1_300_000), baja(huella="sha256:00")) == (True, "mal", "mal"))
s.shutdown(); app.base.cerrar()
print(f"{bien} pruebas bien, {mal} mal"); sys.exit(bool(mal))
