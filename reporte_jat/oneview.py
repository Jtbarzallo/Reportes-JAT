"""Recibe la tabla de facturas de OneView (botón JAT o copiar y pegar) y la ordena sin duplicar."""
import re

from . import fichas, reglas
from .datos import Invalido
from .modulos import DESPACHO, FACTURA

PRINCIPAL = "FAC-000-001-101-"          # las demás series van a Ventas online
SEC = re.compile(r"^[A-Z]{2,4}-\d{3}(-\d{3})+-\d{4,}$")
SUELTO = re.compile(r"(?<![A-Z])[A-Z]{2,4}-\d{3}(?:-\d{3}){1,2}-\d{6,}(?!\d)")      # el número en medio de otro texto
DINERO = ("base", "descuento", "subtotal", "impuesto", "total", "cancelado", "saldo")
_OTROS = {"numero": "no", "no": "no", "n": "no", "nro": "no", "fecha": "fecha", "fecha comprobante": "fecha", "cliente": "cliente",
          "razon social cliente": "cliente", "vendedor": "agente", "iva": "impuesto", "no comprobante": "no", "no identificacion": "ruc", "identificacion": "ruc", "ruc": "ruc"}
EVENTO = {"A CREDITO": "CR", "A CRÉDITO": "CR", "CREDITO": "CR", "A CONTADO": "CO", "CONTADO": "CO"}
_CIERRA = {"editar", "eliminar", "detalles", "imprimir", "ride"}


def _titulo(v):
    return re.sub(r"[^a-z ]", "", reglas.busca(v)).strip()


_CAB = {_titulo(c.titulo): c.id for c in FACTURA} | _OTROS


def filas_de_texto(t):
    return [[x.strip() for x in l.split("\t")] for l in t.replace("\r", "").split("\n") if l.strip()]


def _plano(v):
    """Guiones raros, espacios invisibles y números partidos en dos líneas."""
    v = re.sub(r"[\u200b-\u200f\u2060\ufeff\u00ad]", "", reglas.limpio(v))
    v = re.sub(r"[\u2010-\u2015\u2212]", "-", v)
    return re.sub(r"(?<=\d)\s*-\s+(?=\d{3})|(?<=\d)\s+-\s*(?=\d{3})", "-", v)


_EV = r"A\s+CR[EÉ]DITO|A\s+CONTADO|ANULAD[OA]|CR|CO"
_FIN = re.compile(rf"\s+(?:(?:S[IÍ]|NO)\s+)?(?:RECIBIDA|DEVUELTA|AUTORIZADO|NO AUTORIZADO|EDITAR|DETALLES|{_EV})(?=\s|$)", re.I)


def _a_la_fuerza(texto):
    """Cuando las columnas llegan mezcladas: se busca cada factura y se entiende lo que la rodea."""
    t = _plano(texto)
    hits, salida = list(SUELTO.finditer(t.upper())), []
    for n, m in enumerate(hits):
        cola = t[m.end():hits[n + 1].start() if n + 1 < len(hits) else len(t)]
        if n + 1 < len(hits):
            cola = re.sub(r"\s\d{6,10}\s*$", "", cola)             # ese es el No. de la siguiente
        d = {c.id: None for c in FACTURA} | {"secuencial": m[0], "ruc": None}
        if a := re.search(r"(?<!\d)(\d{6,10})\s*$", t[:m.start()]):
            d["no"] = a[1]
        f = re.match(r"\D{0,40}?(\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d{2}-\d{2})(?:\s+\d{1,2}:\d{2}(?::\d{2})?(?:\s*[ap]\.?\s?m\.?)?)?", cola, re.I)
        if f:
            d["fecha"], cola = reglas.fecha(f[0].strip()), cola[f.end():]
        if x := re.match(r"\s*(\d{13}|\d{10})(?!\d)", cola):
            d["ruc"], cola = x[1], cola[x.end():]
        plata = re.search(r"((?:\s+-?\$?[\d.,]*\d[.,]\d{2}){7})(?!\S)", " " + cola)
        if plata:
            for k, v in zip(DINERO, plata[1].split()):
                d[k] = reglas.numero(v)
            cola = (" " + cola)[:plata.start()]
        e = _FIN.search(cola)
        nombre = (cola[:e.start()] if e else cola).strip()
        if ev := re.search(rf"(?:^|\s)({_EV})(?=\s|$)", cola[e.start():] if e else "", re.I):
            x = " ".join(ev[1].upper().split())
            d["evento"] = EVENTO.get(x, x)
        if ag := re.search(r"\s([A-ZÑÁÉÍÓÚ]{3,}\s[A-ZÑ]\.)$", nombre):          # BACUILIMA F.
            d["agente"], nombre = " ".join(ag[1].split()), nombre[:ag.start()]
        d["cliente"] = " ".join(re.split(r"\s{2,}|\n", nombre.strip())[0].split())[:200] or None
        salida.append(d)
    return salida


def entender(filas):
    """Primero con las columnas separadas; lo que no se entienda así, a la fuerza."""
    buenas, incompletas = _por_columnas(filas)
    tengo, extra = {d["secuencial"] for d in buenas}, {}
    sueltas = [f for f in filas if isinstance(f, list)]
    if sum(len(SUELTO.findall(_plano("  ".join(map(str, f))).upper())) for f in sueltas) or incompletas:
        for d in _a_la_fuerza("\n".join("  ".join(reglas.limpio(x) for x in f) for f in sueltas)):
            s = d["secuencial"]
            if s not in tengo and (s not in extra or not extra[s]["cliente"]):
                extra[s] = d
    sirven = [d for d in extra.values() if d["cliente"] and d["fecha"] and re.search(r"[A-Za-zÑñ]{2}", d["cliente"])]
    return buenas + sirven, len(extra) - len(sirven)


def muestra(filas):
    """Lo que llegó, para poder ver por qué no se entendió."""
    f = [[reglas.limpio(x)[:80] for x in y[:20]] for y in filas if isinstance(y, list) and any(reglas.limpio(x) for x in y)]
    con = [y for y in f if re.search(r"\d{3}-\d{3}", " ".join(y))]
    return {"total": len(f), "filas": (con or f)[:5]}


def _por_columnas(filas):
    """Filas sueltas de la página → facturas. Se guía por los títulos; sin títulos, por el orden del reporte."""
    if not isinstance(filas, list) or len(filas) > 20000:
        raise Invalido("No se entendió lo que llegó de OneView")
    mapa, salida, vistos, incompletas = None, [], set(), 0
    ids = [c.id for c in FACTURA]
    tipos = {c.id: c for c in FACTURA}
    for f in filas:
        if not isinstance(f, list):
            continue
        f = [_plano(x)[:300] for x in f[:60]]
        # casilla con el número y algo más (un enlace, un icono): se queda solo el número
        f = [h[0] if len(x) < 60 and len(h := SUELTO.findall(x.upper())) == 1 and not SEC.match(x.upper()) else x for x in f]
        tit = [_CAB.get(_titulo(x)) for x in f]
        if "secuencial" in tit and len([x for x in tit if x]) >= 3:
            mapa = {}
            for i, x in enumerate(tit):
                if x:
                    mapa.setdefault(x, i)
            continue
        donde = [i for i, x in enumerate(f) if SEC.match(x.upper())]
        if not donde:
            continue
        i = mapa["secuencial"] if mapa and mapa["secuencial"] in donde else donde[0]
        # si la fila trae una casilla de más al inicio (casilla para marcar, icono), se corre igual que el secuencial
        corre = i - mapa["secuencial"] if mapa else i - 1
        usar = mapa or {x: n for n, x in enumerate(ids)}
        d = {}
        for k in ids:
            p = usar.get(k)
            v = f[p + corre] if p is not None and 0 <= p + corre < len(f) else ""
            t = tipos[k].tipo
            d[k] = reglas.numero(v) if t == "numero" else reglas.fecha(v) if t == "fecha" else (" ".join(v.split()) or None)
        d["secuencial"] = f[i].upper()
        d["evento"] = EVENTO.get((d["evento"] or "").upper(), d["evento"])
        if (d["evento"] or "").lower() in _CIERRA:
            d["evento"] = None
        q = usar.get("ruc")
        ruc = re.sub(r"\D", "", f[q + corre]) if q is not None and q + corre < len(f) else ""
        d["ruc"] = ruc if len(ruc) in (10, 13) else None
        if d["secuencial"] in vistos:
            continue
        vistos.add(d["secuencial"])
        if not d["cliente"] or not d["fecha"] or SEC.match((d["cliente"] or "").upper()) or reglas.numero(d["cliente"]) is not None:
            incompletas += 1
            continue
        salida.append(d)
    return salida, incompletas


def comparar(base, filas):
    facturas, incompletas = entender(filas)
    r = {"nuevas": [], "online": [], "cambiadas": [], "iguales": 0, "otras": [], "incompletas": incompletas}
    hay = {f["secuencial"]: f for f in base.q("SELECT * FROM facturas")}
    online = {reglas.clave(f["serie"]) for f in base.q("SELECT serie FROM online")}
    for d in facturas:
        s = d["secuencial"]
        if s.startswith(PRINCIPAL):
            v = hay.get(s)
            if not v:
                r["nuevas"].append(d)
                continue
            # el nombre no se toca: puede tener la sucursal agregada a mano
            c = {k: [v[k], d[k]] for k in (*DINERO, "evento") if d[k] is not None and d[k] != v[k]}
            c |= {k: [None, d[k]] for k in ("no", "fecha", "cliente", "agente", "recibo") if d[k] and not v[k]}
            if c:
                r["cambiadas"].append({"id": v["id"], "secuencial": s, "cliente": v["cliente"] or d["cliente"], "cambios": c})
            else:
                r["iguales"] += 1
        elif s.startswith("FAC-"):
            if s in online:
                r["iguales"] += 1
            else:
                r["online"].append(d)
        else:
            r["otras"].append(s)
    if not facturas:
        r["muestra"] = muestra(filas)
    r["nuevas"].sort(key=lambda d: d["secuencial"])
    numeros = sorted(int(d["secuencial"][-9:]) for d in r["nuevas"])
    # clientes a los que les falta el RUC (o perdieron el cero inicial) y OneView sí lo trae
    tienen = {}
    for c in base.q("SELECT razon, ruc FROM clientes WHERE razon IS NOT NULL"):
        tienen.setdefault(reglas.clave(c["razon"]), []).append(c["ruc"] or "")
    r["clientes"] = [list(x) for x in sorted({(d["cliente"], d["ruc"]) for d in facturas if d["ruc"]})
                     if any(not y or (len(y) < len(x[1]) and y.lstrip("0") == x[1].lstrip("0")) for y in tienen.get(reglas.clave(x[0]), [""]))]
    ultimo = max((int(s[-9:]) for s in hay if s.startswith(PRINCIPAL)), default=None)
    r["faltan"] = []
    if numeros and ultimo:             # avisa si se saltó alguna factura
        tengo = set(numeros) | {int(s[-9:]) for s in hay if s.startswith(PRINCIPAL)}
        r["faltan"] = [PRINCIPAL + f"{n:09d}" for n in range(ultimo + 1, numeros[-1]) if n not in tengo][:30]
    return r


def guardar(base, quien, filas):
    with base.candado:
        r = comparar(base, filas)
        r["ids"], r["ids_online"] = [], []
        r["rucs"] = sum(datos_cliente(base, quien, n, ruc) for n, ruc in r["clientes"])
        if not (r["nuevas"] or r["online"] or r["cambiadas"]):
            return r
        with base.cambio() as con:
            for d in r["nuevas"]:
                i = base.insertar(con, "facturas", d)
                base.insertar(con, "despachos", {"factura_id": i})
                r["ids"].append(i)
                base._hist(con, quien, "facturas", i, "oneview", f'{d["secuencial"]} · {d["cliente"]}')
            for d in r["online"]:
                i = base.insertar(con, "online", {"fecha": d["fecha"], "serie": d["secuencial"], "cliente": d["cliente"], "valor": d["total"]})
                r["ids_online"].append(i)
                base._hist(con, quien, "online", i, "oneview", d["secuencial"])
            for d in r["cambiadas"]:
                f = base.q("SELECT * FROM facturas WHERE id=?", d["id"])[0]
                for k, (a, n) in d["cambios"].items():
                    f[k] = n
                    con.execute(f'UPDATE facturas SET "{k}"=?, busca=? WHERE id=?', (n, base._busca("facturas", f), d["id"]))
                    base._hist(con, quien, "facturas", d["id"], "oneview", f'{d["secuencial"]} · {d["cliente"]}', k, a, n)
            base._reporte = None
        return r


def quitar(base, quien, facturas, online):
    """Deshace lo recién pegado. Las que ya tienen algo llenado en el reporte no se tocan."""
    n = 0
    with base.candado, base.cambio() as con:
        for i in facturas:
            f = base.q("SELECT * FROM facturas WHERE id=?", i)
            llenas = any(d[c.id] for d in base.q("SELECT * FROM despachos WHERE factura_id=?", i) for c in DESPACHO)
            if f and not llenas:
                con.execute("DELETE FROM facturas WHERE id=?", (i,))
                base._hist(con, quien, "facturas", i, "borrar", f'{f[0]["secuencial"]} · {f[0]["cliente"]}', antes=f[0])
                n += 1
        for i in online:
            f = base.q("SELECT * FROM online WHERE id=?", i)
            if f and not f[0]["guia"]:
                con.execute("DELETE FROM online WHERE id=?", (i,))
                base._hist(con, quien, "online", i, "borrar", f[0]["serie"], antes=f[0])
                n += 1
        base._reporte = None
    return n


# ------------------------------------------------------------ datos del cliente
def datos_cliente(base, quien, nombre, ruc=None, direccion=None, ciudad=None, telefono=None, correo=None):
    """Completa lo que falta del cliente; nunca cambia lo que ya está escrito. Si es nuevo, lo crea."""
    k, hecho = reglas.clave(nombre), 0
    if not k:
        return 0
    filas = [c for c in base.q("SELECT * FROM clientes WHERE razon IS NOT NULL") if reglas.clave(c["razon"]) == k]
    if not filas:
        base.crear(quien, "clientes", {"razon": nombre, "ruc": ruc, "direccion": direccion, "direccion_factura": direccion,
                                       "ciudad": ciudad, "telefono": telefono, "correo": correo})
        return 1
    for c in filas:
        # Excel le quita el cero inicial a los RUC: 702222333001 es 0702222333001
        if ruc and (not c["ruc"] or (c["ruc"] != ruc and c["ruc"].lstrip("0") == ruc.lstrip("0") and len(c["ruc"]) < len(ruc))):
            hecho |= base.cambiar(quien, "clientes", c["id"], "ruc", ruc)
        for campo, v in (("correo", correo), ("direccion_factura", direccion)):
            if v and not c[campo]:
                hecho |= base.cambiar(quien, "clientes", c["id"], campo, v)
    if direccion and not any(c["direccion"] for c in filas):      # la de envío solo se llena si no había ninguna
        for campo, v in (("direccion", direccion), ("ciudad", ciudad), ("telefono", telefono)):
            if v and not filas[0][campo]:
                hecho |= base.cambiar(quien, "clientes", filas[0]["id"], campo, v)
    return int(hecho)


def leer_ride(datos):
    """Factura autorizada (PDF del botón Ride) → datos. None si no es una factura."""
    import io
    from pypdf import PdfReader
    try:
        t = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(datos)).pages[:10])
    except Exception:
        return None
    n = re.search(r"No\.\s*(\d{3}-\d{3}-\d{9})\b", t)
    if not n or "FACTURA" not in t:
        return None
    uno = lambda p: (m[1].strip() if (m := re.search(p, t)) else None)
    info = t[t.find("Información\n"):] if "Información\n" in t else ""
    info = info[:info.find("\nConcepto")] if "\nConcepto" in info else info[:600]
    dire = (m[1] if (m := re.search(r"Dirección\s*(.+?)\s*Teléfono:", info, re.S)) else "").replace("\n", " ")
    dire = " ".join(dire.split())
    tel = [x for x in re.findall(r"(?m)^\s*(0\d{8,9})\s*$", info)]          # en el PDF el teléfono sale cortado: solo si está completo
    cor = re.search(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", info)
    plata = lambda p: reglas.numero(uno(p + r"\s*([\d.,]+)"))
    d = {"numero": n[1], "ruc": uno(r"Identificación\s*(\d{10,13})"), "cliente": uno(r"Nombres y\s*(.+)"), "fecha": reglas.fecha(uno(r"Fecha Emisión\s*(\S+)")),
         "direccion": dire or None, "telefono": tel[0] if tel else None, "correo": cor[0] if cor else None,
         # código, cantidad y valor de cada producto (sin IVA y con su descuento)
         "productos": [{"codigo": m[2], "cantidad": float(m[1]), "total": reglas.numero(m[3])} for m in re.finditer(r"(?m)^\s*(\d+\.\d\d) (\S+) \2 ([\d.,]+)\s*$", t)],
         "subtotal": plata("Total sin Impuestos"), "descuento": plata("Total Descuento"), "total": plata("Valor Total")}
    return d


def separar_ciudad(dire, ciudades):
    """'CALLE Y CALLE QUITO - PICHINCHA' → ('CALLE Y CALLE', 'QUITO')"""
    if not dire:
        return None, None
    sin = re.sub(r"\s+-\s+[A-ZÑÁÉÍÓÚ ]+$", "", dire.upper())
    for c in sorted(ciudades, key=len, reverse=True):
        if c and sin.endswith(" " + c):
            return dire[:len(sin) - len(c)].strip(" -,"), c
    return dire, None


def guardar_ride(base, quien, datos):
    """Guarda los datos del cliente y completa los valores vacíos de la factura."""
    d = leer_ride(datos)
    if not d or not d["cliente"]:
        return {"estado": "no_es", "numero": None}
    with base.candado:
        f = base.q("SELECT * FROM facturas WHERE secuencial=?", "FAC-000-" + d["numero"]) or base.q("SELECT * FROM facturas WHERE secuencial=?", "FAC-" + d["numero"])
        online = [] if f else base.q("SELECT * FROM online WHERE serie IN (?,?)", "FAC-000-" + d["numero"], "FAC-" + d["numero"])
        ciudades = {reglas.clave(c["ciudad"]) for c in base.q("SELECT DISTINCT ciudad FROM clientes") if len(c["ciudad"] or "") > 2} | set(fichas.CANTONES)
        dire, ciu = separar_ciudad(d["direccion"], ciudades)
        dire = fichas.direccion_limpia(dire)
        fichas.guardar(base, d)
        if not f and not online:                  # una factura vieja: igual sirve para el celular del cliente
            fichas.telefono(base, quien, d["cliente"], d["telefono"], dire)
            return {"estado": "sin_factura", "numero": d["numero"]}
        nombre = (f or online)[0]["cliente"] or d["cliente"]
        relleno = "CONSUMIDOR FINAL" in reglas.clave(nombre) or set(d["ruc"] or "") == {"9"}
        n = 0 if relleno else datos_cliente(base, quien, nombre, d["ruc"], dire, ciu, fichas.telefono_util(d["telefono"]), d["correo"]) + fichas.telefono(base, quien, nombre, d["telefono"], dire)
        if f:
            imp = round(d["total"] - d["subtotal"], 2) if d["total"] is not None and d["subtotal"] is not None else None
            for k, v in (("subtotal", d["subtotal"]), ("descuento", d["descuento"]), ("impuesto", imp), ("total", d["total"]), ("cliente", d["cliente"]), ("fecha", d["fecha"])):
                if v is not None and f[0][k] is None:
                    n |= base.cambiar(quien, "facturas", f[0]["id"], k, v)
        else:
            # la dirección de la factura no: la venta online va a la que llega por WhatsApp o correo (queda en la ficha del cliente)
            for k, v in (("cedula", d["ruc"]), ("correo", d["correo"]), ("telefono", d["telefono"]), ("valor", d["total"])):
                if v is not None and online[0][k] in (None, ""):
                    n |= base.cambiar(quien, "online", online[0]["id"], k, v)
    return {"estado": "guardada" if n else "igual", "numero": d["numero"], "cliente": nombre}
