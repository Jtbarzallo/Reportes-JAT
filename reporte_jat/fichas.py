"""Lo que dice la factura autorizada (Ride) de OneView: celular y direcciones del cliente, y el valor de lo que se devuelve.

Nunca borra una dirección. Un celular mal escrito se corrige; si es otro bueno, se agrega. Lo que una persona deshizo no se repite.
"""
import datetime as dt, json, math, re

from . import crear_guia, reglas

SOLO = "OneView (solo)"
OTRA, SINF = "VA A OTRA PERSONA POR SOLICITUD DEL CLIENTE", "NO ENVIAR FACTURA"
_NOF = re.compile(r"\bno (?:\w+ ){0,3}?(?:envi|mand|inclu|pon|pong|adjunt|met|lleva)\w*(?: \w+){0,2}? (?:facturas?|precios?|valor(?:es)?)\b|\bsin (?:la |poner |enviar )?(?:factura|precios?)\b|\bfactura no (?:enviar|mandar|incluir|va|poner)\b")
CANTONES = """CUENCA|GUALACEO|PAUTE|SIGSIG|GIRON|NABON|CAMILO PONCE ENRIQUEZ|SANTA ISABEL|GUARANDA|SAN MIGUEL|CALUMA|ECHEANDIA|LAS NAVES|AZOGUES|BIBLIAN|CAÑAR|LA TRONCAL|EL TAMBO|TULCAN|MONTUFAR|SAN GABRIEL|EL ANGEL|LATACUNGA|LA MANA|PUJILI|SALCEDO|SAQUISILI|RIOBAMBA|ALAUSI|GUANO|CUMANDA|CHAMBO|COLTA|MACHALA|ARENILLAS|HUAQUILLAS|PASAJE|PIÑAS|PORTOVELO|SANTA ROSA|ZARUMA|EL GUABO|ESMERALDAS|ATACAMES|QUININDE|ROSA ZARATE|SAN LORENZO|MUISNE|PUERTO AYORA|SANTA CRUZ|SAN CRISTOBAL|GUAYAQUIL|DAULE|DURAN|EL EMPALME|EL TRIUNFO|MILAGRO|NARANJAL|NARANJITO|PLAYAS|SAMBORONDON|YAGUACHI|BALZAR|PEDRO CARBO|LA PUNTILLA|BUCAY|IBARRA|ATUNTAQUI|ANTONIO ANTE|COTACACHI|OTAVALO|PIMAMPIRO|URCUQUI|LOJA|CATAMAYO|MACARA|CARIAMANGA|SARAGURO|CELICA|ALAMOR|BABAHOYO|BUENA FE|QUEVEDO|VENTANAS|VINCES|MOCACHE|MONTALVO|PORTOVIEJO|MANTA|CHONE|BAHIA DE CARAQUEZ|JIPIJAPA|MONTECRISTI|EL CARMEN|PEDERNALES|CALCETA|TOSAGUA|MACAS|SUCUA|GUALAQUIZA|MENDEZ|TENA|ARCHIDONA|COCA|EL COCA|FRANCISCO DE ORELLANA|JOYA DE LOS SACHAS|PUYO|SHELL|QUITO|CAYAMBE|MACHACHI|SANGOLQUI|RUMIÑAHUI|TABACUNDO|PEDRO VICENTE MALDONADO|SAN MIGUEL DE LOS BANCOS|PUERTO QUITO|LA LIBERTAD|SALINAS|SANTA ELENA|SANTO DOMINGO|LA CONCORDIA|NUEVA LOJA|LAGO AGRIO|SHUSHUFINDI|CASCALES|AMBATO|BAÑOS|CEVALLOS|PATATE|PELILEO|PILLARO|QUERO|TISALEO|ZAMORA|YANTZAZA|EL PANGUI|ZUMBA""".split("|")


def direccion_limpia(t):
    """'CALLE UNO Y DOS SN y SN' → 'CALLE UNO Y DOS'. OneView llena con SN o NO APLICA lo que no tiene."""
    t = " ".join(str(t or "").split())
    for _ in range(3):
        t = re.sub(r"(?i)\s+(?:y\s+)?(?:s/?n|no aplica|n/?a)\.?$", "", t)
    return re.sub(r"(?i)\s+s/?n(?=\s+y\s)", "", t).strip(" ,-")


def numero(sec):
    m = re.search(r"\d{3}-\d{3}-\d{9}$", sec or "")
    return m[0] if m else ""


def guardar(base, d):
    with base.cambio() as con:
        con.execute("INSERT OR REPLACE INTO rides(numero,cuando,datos) VALUES(?,?,?)", (d["numero"], dt.datetime.now().strftime("%Y-%m-%d %H:%M"), json.dumps(d, ensure_ascii=False)))


def misma_persona(a, b):
    """ANA EJEMPLO y ANA MARIA EJEMPLO PRUEBA sí; un nombre de local o de otra persona, no."""
    x, y = ({p for p in re.findall(r"[A-ZÑ]{3,}", reglas.busca(t).upper())} for t in (a, b))
    return not x or x <= y or bool(y) and y <= x


def ride(base, sec):
    f = base.q("SELECT datos FROM rides WHERE numero=?", numero(sec))
    return json.loads(f[0]["datos"]) if f else None


def telefono_util(t):
    """El celular o fijo de la factura, si está completo y no es de relleno (0999999999)."""
    n = re.sub(r"\D", "", str(t or ""))
    return n if re.fullmatch(r"09\d{8}|0[2-7]\d{7}", n) and len(set(n[2:])) > 2 else ""


def telefono(base, quien, nombre, tel, direccion=""):
    """Corrige el mal escrito, llena el vacío o agrega el que falta (primero va el de la factura). Devuelve cuántas filas cambió."""
    tel, n = telefono_util(tel), 0
    filas = crear_guia._filas_cliente(base, nombre) if tel else []
    if not filas:
        return 0
    from . import lugar
    suya = next((c for c in filas if direccion and c["direccion"] and lugar.iguales({"direccion": direccion, "ciudad": ""}, {"direccion": c["direccion"], "ciudad": ""})), next((c for c in filas if c["direccion"]), filas[0]))
    for c in filas:
        hay = str(c["telefono"] or "")
        buenos = {x for p in re.split(r"[•/;,|]|\s-\s|\sY\s", hay) for x in crear_guia.telefonos(p) if x}
        nuevo = tel if not buenos else f"{tel} • {hay}" if tel not in buenos and c["id"] == suya["id"] else hay
        if nuevo != hay and not any(tel in (h["despues"] or "") for h in base.q("SELECT despues FROM historial WHERE tabla='clientes' AND fila=? AND campo='telefono' AND accion='cambiar'", c["id"])):
            n += bool(base.cambiar(quien, "clientes", c["id"], "telefono", nuevo))
    return n


def direccion_nueva(base, quien, nombre, direccion, ciudad, tel="", ruc=""):
    """El mismo cliente pide que le envíen a otro lado: otra fila en CLIENTES UNIFICADOS. La anterior no se toca."""
    from . import lugar
    direccion, ciudad = " ".join(reglas.limpio(direccion).split()), reglas.limpio(ciudad)
    filas, va = crear_guia._filas_cliente(base, nombre), {"direccion": direccion, "ciudad": ciudad}
    if not filas or not direccion or not ciudad:
        return 0
    igual = lambda f: bool(f["direccion"]) and (lugar.iguales(va, {"direccion": f["direccion"], "ciudad": f["ciudad"] or ""}) or reglas.clave(f["direccion"]) == reglas.clave(direccion))
    if any(igual(f) for f in filas):
        return 0
    for h in base.q("SELECT antes FROM historial WHERE tabla='clientes' AND accion='borrar'"):          # alguien ya la quitó: no se insiste
        a = json.loads(h["antes"] or "null")
        if isinstance(a, dict) and reglas.clave(a.get("razon")) == reglas.clave(nombre) and a.get("direccion") and igual({"direccion": a["direccion"], "ciudad": a.get("ciudad")}):
            return 0
    if v := next((f for f in filas if not f["direccion"]), None):
        base.cambiar(quien, "clientes", v["id"], "direccion", direccion)
        if not v["ciudad"]:
            base.cambiar(quien, "clientes", v["id"], "ciudad", ciudad)
        return v["id"]
    dame = lambda k: next((f[k] for f in filas if f[k]), None)
    return base.crear(quien, "clientes", {"razon": filas[0]["razon"], "ruc": dame("ruc") or ruc or None, "direccion": direccion, "ciudad": ciudad, "telefono": tel or dame("telefono"), "correo": dame("correo"), "nombre": dame("nombre"), "apellido": dame("apellido")})


# ------------------------------------------------------------ observaciones del reporte
def pide_sin_factura(base, sec, obs=""):
    return any(_NOF.search(re.sub(r"[^a-z0-9ñ]+", " ", reglas.busca(t))) for t in [obs or "", *(n["texto"] for n in base.q("SELECT texto FROM notas WHERE secuencial=?", sec or ""))])


def observar(obs, otra=None, sin_factura=None):
    """Agrega la aclaración sin borrar lo que había. otra: 'NOMBRE, 099…', '' para quitarla o None para no tocarla."""
    l = [x.strip() for x in str(obs or "").split(" · ") if x.strip()]
    if otra is not None:
        l = [x for x in l if not x.startswith(OTRA)] + ([f"{OTRA}: {otra}"] if otra else [])
    if sin_factura is not None:
        l = [x for x in l if x != SINF] + ([SINF] if sin_factura else [])
    return " · ".join(l)


# ------------------------------------------------------------ devoluciones y clientes nuevos
def valor(base, items):
    """Lo que valen los productos que se devuelven, con IVA y hacia arriba. (None, qué falta) si alguno no está en su factura."""
    s = 0
    for i in items:
        r = ride(base, i["plena"])
        if not r:
            return None, ""
        cod = lambda x: str(x or "").strip().lstrip("0").upper()
        p = next((p for p in r.get("productos", []) if cod(i["codigo"]) and cod(p["codigo"]) == cod(i["codigo"])), None)
        c = reglas.numero(i["cantidad"])
        if not p or not p["cantidad"] or not c:
            return None, i["descripcion"]
        s += p["total"] / p["cantidad"] * c * ((r["total"] or 0) / r["subtotal"] if r.get("subtotal") else 1)
    return (math.ceil(round(s, 2)) if s else None), ""


def faltan(base, vistas=(), dias=30, tope=3):
    """Facturas recientes de clientes que no están en la hoja, o que están sin dirección, RUC o teléfono: hay que leerlas en OneView."""
    fichas = {}
    for c in base.q("SELECT razon, ruc, direccion, telefono FROM clientes WHERE razon IS NOT NULL"):
        f = fichas.setdefault(reglas.clave(c["razon"]), set())
        f |= {k for k in ("ruc", "direccion") if c[k]} | ({"telefono"} if any(crear_guia.telefonos(c["telefono"])) else set())
    ya, r, puestos = {x["numero"] for x in base.q("SELECT numero FROM rides")}, [], set()
    for f in base.q("SELECT secuencial, cliente, fecha FROM facturas WHERE fecha>=? ORDER BY id DESC", (dt.date.today() - dt.timedelta(days=dias)).isoformat()):
        k, n = reglas.clave(f["cliente"]), numero(f["secuencial"])
        if k and n and n not in ya and n not in vistas and k not in puestos and "CONSUMIDOR FINAL" not in k and "ANULAD" not in k and len(fichas.get(k, ())) < 3:
            puestos.add(k)
            r.append({"sec": f["secuencial"], "fecha": f["fecha"] or ""})
            if len(r) == tope:
                break
    return r
