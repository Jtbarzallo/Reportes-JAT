"""A dónde va una factura: compara por dentro lo que dice el Excel con las guías PDF anteriores del cliente, para no preguntarlo.

Manda lo escrito en la propia factura; después, la última guía; al final, la ficha del cliente.
"""
import datetime as dt, hashlib, json, re

from . import crear_guia, fichas, recado, reglas
from .datos import Conflicto, Invalido

VACIAS = {"CALLE", "ENTRE", "FRENTE", "JUNTO", "ESQUINA", "AVENIDA", "SECTOR", "CASA", "LOCAL", "DEL", "LAS", "LOS", "POR", "CDLA", "CIUDADELA"}
OTRA = re.compile(r"\bDIRECCI[OÓ]N\b|\bENVIAR (?:A|AL|EN)\b|\bENTREGAR (?:A|AL|EN)\b|\bDESTINO\b|\bDESPACHAR (?:A|AL|EN)\b")


def _pal(t):
    return {p for p in re.findall(r"[A-ZÑ]{3,}|\d+", reglas.busca(t or "").upper())} - VACIAS


def iguales(a, b):
    """La misma dirección escrita de dos maneras. Las guías la cortan, así que se mide contra la más corta."""
    x, y = _pal(a["direccion"]), _pal(b["direccion"])
    if not x or not y or a["ciudad"] and b["ciudad"] and not _pal(a["ciudad"]) & _pal(b["ciudad"]):
        return False
    parte = lambda p, q: any(p == z or min(len(p), len(z)) >= 4 and (p.startswith(z) or z.startswith(p)) for z in q)
    corta, larga = sorted((x, y), key=len)
    return sum(parte(p, larga) for p in corta) >= max(1, len(corta) * .6)


def celular(base, guias, cliente):
    """Busca el celular en la ficha, en Ventas online y en más guías anteriores. {"bueno": …} o {"dudoso": …} con su origen; {} si no está."""
    k, malo, donde = reglas.clave(cliente), "", []
    hojas = [("el Excel", c["telefono"]) for c in crear_guia._filas_cliente(base, cliente)]
    hojas += [("Ventas online", c["telefono"]) for c in base.q("SELECT cliente, telefono FROM online WHERE telefono IS NOT NULL ORDER BY id DESC") if k and reglas.clave(c["cliente"]) == k]
    for origen, t in [*hojas, *((f"la guía {p['guia']}", p["telefono"]) for p in (guias.destinos(cliente, 15) if guias else []))]:
        if any(crear_guia.telefonos(t)):
            return {"bueno": t, "origen": origen}
        if m := crear_guia.telefono_malo(t):
            malo = malo or m
            if m == malo and origen not in donde:
                donde.append(origen)
    return {"dudoso": malo, "origen": " y ".join(donde[:2])} if malo else {}


def elegir(base, guias, id, lector=None, notas=True):
    """{campos para la guía, de dónde salió, pregunta, opciones}. pregunta solo si de verdad no se puede saber."""
    r, d = base.linea(id), crear_guia.datos(base, id)
    filas = crear_guia._filas_cliente(base, r["cliente"])
    pdf = guias.destinos(r["cliente"])
    ops = []

    def suma(direccion, ciudad, origen):
        n = {"direccion": " ".join(reglas.limpio(direccion or "").split()), "ciudad": reglas.limpio(ciudad or ""), "origen": origen}
        if n["direccion"] and not any(iguales(n, o) for o in ops):
            ops.append(n)
        return n
    ficha = [{"direccion": x["direccion"], "ciudad": x["ciudad"]} for x in [*filas, *r["lugares"]] if x["direccion"]]
    if r["direccion"]:
        suma(r["direccion"], r["ciudad_f"], "Escrita en esta factura")
    pide = []                         # lo que el cliente pidió por WhatsApp para esta factura
    for n in base.q("SELECT * FROM notas WHERE secuencial=? AND (origen='Pegado' OR motivo IN ('factura','sigue','ruc')) ORDER BY cuando DESC, id DESC LIMIT 10", r["secuencial"]) if lector and notas else []:
        x = recado.leer(n["texto"], lector.ciudades)
        if x["direccion"] and x["ciudad"] and len({q[2] for q in lector.refs(n["texto"]) if q[2]}) <= 1 and not any(iguales(x, y) for y in pide):
            pide.append(x); suma(x["direccion"], x["ciudad"], "De WhatsApp" + (f" de {n['quien']}" if n["quien"] and n["origen"] != "Pegado" else ""))
    for p in pdf:
        # si es la misma del Excel se usa la del Excel: la guía viene cortada
        en = next((f for f in ficha if iguales({"direccion": f["direccion"], "ciudad": f["ciudad"] or ""}, p)), None)
        suma(en["direccion"] if en else p["direccion"], en and en["ciudad"] or p["ciudad"], f"{'Coincide con el Excel y la' if en else 'De la'} guía {p['guia']}")
    for f in ficha:
        suma(f["direccion"], f["ciudad"], "Del Excel")
    c = {"razon": r["cliente"], "ruc": d["ruc"], "correo": d["correo"], "telefono": " • ".join(t for t in dict.fromkeys((d["telefono"], d["celular"])) if t)}
    for p in pdf:                     # lo que al Excel le falta y la guía sí trae
        c["ruc"] = c["ruc"] or crear_guia.ruc_completo(p["ruc"])
        c["telefono"] = c["telefono"] or (p["telefono"] if any(crear_guia.telefonos(p["telefono"])) else "")
    cel = {} if c["telefono"] else celular(base, guias, r["cliente"])
    c["telefono"] = c["telefono"] or cel.get("bueno", "")
    for o in ops:
        o["campos"] = crear_guia._cliente(c, o["direccion"], o["ciudad"])
        if x := next((x for x in pide if x["nombre"] and iguales(x, o) and not fichas.misma_persona(x["nombre"], r["cliente"])), None):
            o["campos"], o["otra"] = _persona(x, d | {"nombre": r["cliente"]}), x["nombre"]
        o["nueva"] = reglas.clave(o["direccion"]) != reglas.clave(r["direccion_f"])
    pregunta = ""
    if not r["direccion"] and ops:
        nota = reglas.busca(" ".join([r["observaciones"] or "", *(x["texto"] for x in base.q("SELECT texto FROM notas WHERE secuencial=?", r["secuencial"]))])).upper()
        n, mia = _pal(nota), _pal(ops[0]["direccion"] + " " + ops[0]["ciudad"])
        if len(ops) > 1 and ops[0]["origen"].startswith("De WhatsApp"):
            pregunta = "En WhatsApp pidieron otra dirección. ¿A cuál va?"
        elif any(_pal(o["ciudad"]) - mia & n and _pal(o["ciudad"]) - mia <= n or len((_pal(o["direccion"]) - mia) & n) >= 2 for o in ops[1:]) or OTRA.search(nota):
            pregunta = "La nota habla de una dirección. ¿A cuál va?"
        elif len(ops) > 1 and not pdf:
            pregunta = "Tiene varias direcciones y no encontré guías anteriores. ¿A cuál va?"
    vacio = crear_guia._cliente(c, "", r["ciudad_f"] or "")
    return d | (ops[0]["campos"] if ops else vacio) | {"celular_dudoso": cel if "dudoso" in cel else None, "lugar": {"pregunta": pregunta, "opciones": ops[:5]}}


def _persona(x, d):
    """Los datos del mensaje. Lo que falte se toma de la factura solo si recibe la misma persona: la cédula de otro no sirve."""
    a, b = _pal(x["nombre"]), _pal(d["nombre"])
    misma = not a or a <= b or b and b <= a
    tel = " • ".join(t for t in dict.fromkeys((d["celular"], d["telefono"])) if t)
    return crear_guia._cliente({"razon": d["nombre"] if misma else x["nombre"], "ruc": x["ruc"] or (d["ruc"] if misma else ""), "correo": x["correo"] or (d["correo"] if misma else ""),
                                "telefono": x["telefono"] or (tel if misma else "")}, x["direccion"], x["ciudad"])


def online(base, lector, id):
    """Venta online: la dirección llega por WhatsApp o correo. La de la factura no se usa sola; se ofrece."""
    d, f = crear_guia.datos(base, id, "online"), base.q("SELECT * FROM online WHERE id=?", id)[0]
    ops, varias, pegada = [], False, False
    for n in base.q("SELECT * FROM notas WHERE secuencial=? ORDER BY cuando DESC, id DESC LIMIT 30", f["serie"]):
        x = recado.leer(n["texto"], lector.ciudades)
        if not x["direccion"] or any(iguales(x, o) for o in ops):
            continue
        if not ops:
            pegada = n["origen"] == "Pegado"
            varias = len({r[2] for r in lector.refs(n["texto"]) if r[2]}) > 1
        quien = f" de {n['quien']}" if n["quien"] and n["origen"] != "Pegado" else ""
        ops.append({"direccion": x["direccion"], "ciudad": x["ciudad"], "origen": ("Del mensaje que pegaste" if n["origen"] == "Pegado" else "De WhatsApp" + quien) + f" · {n['cuando'][8:10]}/{n['cuando'][5:7]} {n['cuando'][11:16]}" if n["cuando"] else "", "campos": _persona(x, d), "nueva": True,
                    "firme": n["origen"] == "Pegado" or n["motivo"] in ("factura", "sigue", "ruc") or bool(x["nombre"]) and reglas.clave(x["nombre"]) == reglas.clave(f["cliente"])})
    pregunta = "" if pegada or not ops else "El mensaje nombra varias facturas. ¿Esta va aquí?" if varias else "Hay mensajes con direcciones distintas. ¿A cuál va?" if len(ops) > 1 else ""
    ficha = next((c for c in crear_guia._filas_cliente(base, f["cliente"]) if c["direccion"]), {})
    fd, fc = (f["direccion"], f["ciudad"]) if f["direccion"] else (ficha.get("direccion"), ficha.get("ciudad"))
    if fd and any(iguales({"direccion": fd, "ciudad": fc or ""}, o) for o in ops):
        fd = None
    fac = {"direccion": fd, "ciudad": fc or "", "origen": "La de la factura", "campos": {k: d[k] for k in crear_guia._cliente({})}, "nueva": False} if fd else None
    return d | {"lugar": {"pregunta": pregunta, "opciones": ops[:5], "pedir": not ops, "factura": fac}}


def pegar(base, quien, lector, id, texto):
    """Guarda como nota el mensaje pegado y devuelve lo que se entendió. Sin dirección no se guarda nada."""
    f, t = base.q("SELECT serie FROM online WHERE id=?", id), reglas.limpio(texto)[:3000]
    if not f:
        raise Invalido("Esa venta ya no existe")
    x = recado.leer(t, lector.ciudades)
    if not x["direccion"]:
        raise Invalido("No encontré la dirección en ese mensaje. Copia el mensaje completo, o toca Escribirla a mano")
    with base.cambio() as con:
        con.execute("INSERT OR REPLACE INTO notas(secuencial,cuando,quien,chat,texto,origen,motivo,clave) VALUES(?,?,?,?,?,?,?,?)",
                    (f[0]["serie"], dt.datetime.now().strftime("%Y-%m-%d %H:%M"), quien, "", t, "Pegado", "factura", hashlib.sha1((f[0]["serie"] + "|" + reglas.clave(t)).encode()).hexdigest()))
    return x


GUIA_SOLA, WHATS_SOLO = "Guía PDF (solo)", "WhatsApp (solo)"


def de_whatsapp(base):
    """{(tabla, id, campo): valor} que entró solo desde WhatsApp."""
    return {(h["tabla"], h["fila"], h["campo"]): json.loads(h["despues"] or "null") for h in base.q("SELECT tabla, fila, campo, despues FROM historial WHERE quien=? AND accion='cambiar' ORDER BY id", WHATS_SOLO)}


def completar(base, guias, lector):
    """Llena la hoja Ventas online con lo que dicen la guía ya hecha y los mensajes. Devuelve (casillas llenadas, si terminó).

    Solo casillas vacías. La dirección se cambia nada más si es la de la factura o la que puso este mismo programa: la guía dice a dónde fue de verdad.
    Si alguien borra o corrige lo que se llenó solo, no se vuelve a llenar."""
    puso = {}
    for h in base.q("SELECT quien, fila, campo, despues FROM historial WHERE tabla='online' AND quien IN (?,?) AND accion='cambiar' ORDER BY id", GUIA_SOLA, WHATS_SOLO):
        puso[h["quien"], h["fila"], h["campo"]] = json.loads(h["despues"])
    con_nota = {x["secuencial"] for x in base.q("SELECT DISTINCT secuencial FROM notas")}
    fichas = {}
    for c in base.q("SELECT razon, direccion, ciudad FROM clientes WHERE razon IS NOT NULL AND direccion IS NOT NULL"):
        fichas.setdefault(reglas.clave(c["razon"]), []).append({"direccion": c["direccion"], "ciudad": c["ciudad"] or ""})
    dame, cambios, todo = guias.buscador(), [], True

    def pon(f, quien, campos):
        suya = {"direccion": f["direccion"] or "", "ciudad": f["ciudad"] or ""}
        deja = lambda k: (quien, f["id"], k) not in puso
        libre = lambda k: deja(k) and (f[k] in (None, "", "0", 0) or quien == GUIA_SOLA and puso.get((WHATS_SOLO, f["id"], k)) == f[k])
        cambia = libre("direccion") or deja("direccion") and any(iguales(suya, x) for x in fichas.get(reglas.clave(f["cliente"]), []))
        for k, v in campos.items():
            if v in (None, "") or v == f[k]:
                continue
            if k == "direccion":
                va = cambia and not iguales(suya, {"direccion": v, "ciudad": campos.get("ciudad") or ""})
            elif k == "ciudad":
                va = libre(k) or bool(f["direccion"]) and cambia and deja(k) and not iguales(suya, {"direccion": campos.get("direccion") or "", "ciudad": v})
            else:
                va = libre(k)
            if va:
                cambios.append((quien, f["id"], k, v, f[k]))
    for f in base.q("SELECT * FROM online WHERE serie IS NOT NULL AND (fecha IS NULL OR fecha>=?) ORDER BY id DESC", (dt.date.today() - dt.timedelta(days=365)).isoformat()):
        if "ANULAD" in f"{f['transporte']} {f['guia']} {f['observaciones']}".upper():
            continue
        if f["guia"] and not f["transporte"] and (t := reglas.courier_de_guia(f["guia"])):
            pon(f, GUIA_SOLA, {"transporte": t})
        g = dame(f["serie"], f["guia"], f["cliente"]) if f["guia"] else {}
        if f["guia"] and g is not None:
            guias.vistas.add(("online", f["id"]))
        if g is None:
            todo = False
        elif g:
            a, b = _pal(g["nombre"]), _pal(f["cliente"])
            pon(f, GUIA_SOLA, {"direccion": g["direccion"], "ciudad": g["ciudad"].upper(), "telefono": " • ".join(t for t in dict.fromkeys(reversed(crear_guia.telefonos(g["telefono"]))) if t), "peso": g["peso"], "bultos": g["bultos"],
                               "cedula": crear_guia.ruc_completo(g["ruc"]) if not b or a <= b or b <= a else "", "cliente": g["nombre"].upper()})
        elif f["serie"] in con_nota:
            x = online(base, lector, f["id"])
            L, c = x["lugar"], {}
            if L["opciones"] and not L["pregunta"] and L["opciones"][0]["firme"]:
                o, p = L["opciones"][0], L["opciones"][0]["campos"]
                c = {"direccion": o["direccion"], "ciudad": o["ciudad"], "telefono": " • ".join(t for t in dict.fromkeys((p["celular"], p["telefono"])) if t), "correo": p["correo"], "cedula": p["ruc"] if p["nombre"] == x["nombre"] else ""}
            for m in base.q("SELECT texto FROM notas WHERE secuencial=? AND (motivo IN ('factura','sigue','ruc') OR origen='Pegado') ORDER BY cuando DESC, id DESC LIMIT 10", f["serie"]):
                if len({r[2] for r in lector.refs(m["texto"]) if r[2]}) <= 1:        # con varias facturas no se sabe de cuál son los bultos
                    q = lector.datos(re.sub(r"FAC[-\d ]+", " ", m["texto"]))
                    c.setdefault("peso", q.get("peso"))
                    c.setdefault("bultos", f"{q['bultos']}/{q['bultos']}" if q.get("bultos") else None)
            pon(f, WHATS_SOLO, c)
    # se escribe al final y por grupos: guardar una por una es lento en Windows, y así nadie espera mientras se leen los PDF
    n = 0
    for i in range(0, len(cambios), 200):
        with base.cambio():
            for quien, id, k, v, antes in cambios[i:i + 200]:
                try:
                    n += bool(base.cambiar(quien, "online", id, k, v, antes))
                except (Conflicto, Invalido):         # alguien la está escribiendo ahora
                    continue
    return n, todo


def completar_reporte(base, guias, huecos, dias=60):
    """Reporte de facturación: a las facturas con guía ya hecha les pone lo que falta, leído de su PDF. Devuelve si terminó.

    huecos: {id: campos que en el Excel se ven vacíos o en 0}. Lo escrito manda; lo que alguien borró o corrigió no se vuelve a poner."""
    puso = {(h["fila"], h["campo"]) for h in base.q("SELECT fila, campo FROM historial WHERE tabla='despachos' AND quien=?", GUIA_SOLA)}
    wa = de_whatsapp(base)                        # lo que puso WhatsApp cede ante la guía: la guía dice a dónde fue de verdad
    suyo = lambda r, k: wa.get(("despachos", r["id"], k), wa) == r[k]
    desde, dame, cambios, todo = (dt.date.today() - dt.timedelta(days=dias)).isoformat(), guias.buscador(), [], True
    for r in base.reporte():
        if (r["fecha"] or r["fecha_guia"] or "") < desde or not reglas.courier_de_guia(r["guia"]) or r["anulada"] or reglas.es_solo_documento(r["observaciones"]):
            continue
        ve = huecos.get(r["id"], ())
        falta = [k for k in ("direccion", "ciudad", "peso", "bultos") if (r["id"], k) not in puso and (suyo(r, k) or r[k] in (None, "", "0", 0)) and (suyo(r, k) or k in ve or not r[k + "_f"] or r[k + "_f"] == "0")]
        if not falta:
            continue
        g = dame(r["secuencial"], r["guia"], r["cliente"])
        if g is None:
            todo = False
            continue
        guias.vistas.add(("despachos", r["id"]))
        cambios += [(r["id"], k, g[k].upper() if k == "ciudad" else g[k], r[k]) for k in falta if g.get(k)]
    if cambios:
        with base.cambio():
            for i, k, v, antes in cambios:
                try:
                    base.cambiar(GUIA_SOLA, "despachos", i, k, v, antes)
                except (Conflicto, Invalido):
                    continue
    return todo
