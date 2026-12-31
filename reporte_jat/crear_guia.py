"""Prepara los datos para crear la guía en la página del transporte y recibe el número que ella genera.

El programa nunca genera la guía: llena las casillas y la persona revisa y toca GUIA.
"""
import datetime as dt, math, re

from . import fichas, impresion, reglas
from .datos import Invalido

CAMPOS = ("nombre", "ruc", "ciudad", "calle", "numero", "secundaria", "telefono", "celular", "correo", "contenido", "tamano", "comentario")
EXIGE = {"nombre": "Nombre", "ciudad": "Ciudad", "calle": "Calle principal", "secundaria": "Calle secundaria", "telefono": "Teléfono", "celular": "Celular", "contenido": "Contenido"}
TAMANOS = ("Grande", "Mediano", "Pequeño", "Mixto")


def partir_direccion(t):
    """(calle principal, número, calle secundaria, referencia) como las pide LAAR."""
    t = " ".join(reglas.limpio(t).split())
    t, _, ref = t.partition(" - ") if re.search(r"\bY\b|\bENTRE\b|\d", t.partition(" - ")[0], re.I) else (t, "", "")
    num = r"(?:[A-Z]{0,2}\d[\w-]*|S/?N)"
    m = (re.fullmatch(rf"(.+?)\s+(?:N[°ºo.]\s*)?({num})\s*,?\s+(?:Y|E|ENTRE)\s+(.+)", t, re.I)
         or re.fullmatch(r"(.+?)()\s*,?\s+(?:Y|ENTRE)\s+(.+)", t, re.I) or re.fullmatch(rf"(.+?)\s+({num})()", t, re.I))
    a, n, b = m.groups() if m else (t, "", "")
    return a.strip(" ,"), n[:20], b.strip(" ,"), ref.strip()


def telefonos(t):
    """(fijo o primero, celular). Excel quita el cero inicial: 991112223 es 0991112223."""
    sal = []
    for x in re.split(r"[•/;,|]|\s-\s|\sY\s", str(t or "")):
        n = re.sub(r"\D", "", x)
        n = n[3:] if n.startswith("593") and len(n) > 10 else n
        n = "0" + n if len(n) in (8, 9) and n[0] != "0" else n
        sal += [n[i:i + 10] for i in range(0, len(n), 10)] if len(n) == 20 else [n] if 7 <= len(n) <= 10 else []
    cel = next((x for x in sal if x.startswith("09")), "")
    fijo = next((x for x in sal if not x.startswith("09")), "")
    return fijo or cel or "", cel or fijo or ""


def telefono_malo(t):
    """El celular al que le sobran números (por ejemplo 09912345670). No se adivina cuál sobra: se muestra tal cual para que la persona lo revise."""
    return next((n for x in re.split(r"[•/;,|]|\s-\s|\sY\s", str(t or "")) if re.fullmatch(r"09\d{9,10}", n := re.sub(r"\D", "", x))), "") if not any(telefonos(t)) else ""


def ruc_completo(t):
    p = re.sub(r"[\s.-]", "", str(t or "")).upper()
    n = re.sub(r"\D", "", p)
    if len(n) not in (10, 13) and re.fullmatch(r"(?=.*[A-Z])(?=.*\d)[A-Z0-9]{5,15}", p):          # pasaporte; "C.I. 0102030405" es cédula
        return p
    return n.zfill(13) if len(n) == 12 else n.zfill(10) if len(n) == 9 else n if len(n) in (10, 13) else ""


def identificaciones(n):
    """Con qué números puede estar registrado en Servientrega: la cédula primero y su RUC después. Una empresa solo tiene RUC."""
    if re.fullmatch(r"\d{2}[0-5]\d{7}(001)?", n or ""):
        return [n[:10], n[:10] + "001"]
    return [n] if n else []


def _cliente(c, direccion="", ciudad=""):
    a, n, b, ref = partir_direccion(direccion or c.get("direccion") or "")
    tel, cel = telefonos(c.get("telefono"))
    return {"nombre": c.get("razon") or "", "ruc": ruc_completo(c.get("ruc")), "ciudad": ciudad or c.get("ciudad") or "",
            "calle": a, "numero": n, "secundaria": b, "referencia": ref[:100], "telefono": tel, "celular": cel, "correo": c.get("correo") or ""}


def linea(base, tabla, id):
    """Una factura del reporte o una fila de Ventas online (ahí están también los egresos), con los mismos nombres."""
    if tabla == "online":
        if not id:
            return {"documento": "", "cliente": "", "guia": None, "transporte": "", "peso": None, "bultos": None, "direccion": "", "ciudad": "", "total": None, "extra": {}, "avisos": [], "observaciones": ""}
        f = base.q("SELECT * FROM online WHERE id=?", id)
        if not f:
            raise Invalido("Esa fila ya no existe")
        f = f[0]
        return {"documento": f["serie"] or "", "cliente": f["cliente"] or "", "guia": f["guia"], "transporte": f["transporte"] or "", "peso": f["peso"], "bultos": f["bultos"], "direccion": f["direccion"] or "",
                "ciudad": f["ciudad"] or "", "total": f["valor"], "extra": {"ruc": f["cedula"], "telefono": f["telefono"], "correo": f["correo"]}, "avisos": [f["alertas"]] if f["alertas"] else [], "observaciones": f["observaciones"] or ""}
    if tabla == "devoluciones":
        from . import devoluciones
        return devoluciones.linea(base, id)
    if tabla != "despachos":
        raise Invalido("Esa sección no lleva guías")
    r = base.linea(id)
    if not r:
        raise Invalido("Esa factura ya no existe")
    return {"documento": r["secuencial"], "cliente": r["cliente"], "guia": r["guia_f"], "transporte": r["transporte"] or "", "peso": r["peso_f"], "bultos": r["bultos_f"], "direccion": r["direccion_f"] or "",
            "ciudad": r["ciudad_f"] or "", "total": r["total"], "extra": {}, "avisos": r["avisos"], "observaciones": r["observaciones"] or ""}


def _filas_cliente(base, nombre):
    k = reglas.clave(nombre)
    return [c for c in base.q("SELECT * FROM clientes WHERE razon IS NOT NULL") if reglas.clave(c["razon"]) == k] if k else []


def datos(base, id, tabla="despachos"):
    r = linea(base, tabla, id)
    k, dirk = reglas.clave(r["cliente"]), reglas.clave(r["direccion"])
    filas = _filas_cliente(base, r["cliente"])
    filas.sort(key=lambda c: reglas.clave(c["direccion"]) != dirk)
    c = dict(filas[0]) if filas else {}
    for campo in ("ruc", "telefono", "correo"):
        c[campo] = r["extra"].get(campo) or next((x[campo] for x in filas if x[campo]), None)
    c["ruc"] = next((n for n in map(ruc_completo, [r["extra"].get("ruc"), *(x["ruc"] for x in filas)]) if n), None)
    d = _cliente(c | {"razon": r["cliente"]}, r["direccion"], r["ciudad"])
    m = re.match(r"\s*(\d+)", str(r["bultos"] or ""))
    return d | {"id": id, "tabla": tabla, "documento": r["documento"], "peso": r["peso"], "bultos": int(m[1]) if m and 0 < int(m[1]) < 1000 else None, "guia": r["guia"],
                "contenido": "INSTRUMENTOS MUSICALES", "valor": math.ceil(r["total"]) if r["total"] else None, "comentario": r["documento"], "observaciones": reglas.limpio(r["observaciones"]),
                "cliente": r["cliente"] or "", "sin_factura": tabla != "devoluciones" and fichas.pide_sin_factura(base, r["documento"], r["observaciones"]),
                "avisos": r["avisos"], "transporte": r["transporte"], "laar_siempre": any(x in k for x in reglas.SIEMPRE_LAAR)}


def partir_nombre(t):
    """(razón social, nombres, apellidos). “EMPRESA - Persona” separa a quien recibe."""
    razon, _, persona = (x.strip() for x in t.partition(" - "))
    p, grupos = (persona or razon).split(), []
    for x in p:                                   # DE LA CRUZ es un solo apellido
        if grupos and grupos[-1].split()[-1].upper() in ("DE", "DEL", "LA", "LAS", "LOS", "SAN", "SANTA"):
            grupos[-1] += " " + x
        else:
            grupos.append(x)
    n = len(grupos)
    corte = 1 if n <= 3 else 2
    return razon or persona, " ".join(grupos[:corte]), " ".join(grupos[corte:]) or " ".join(grupos[:corte])


def nombre_pdf(documento, cliente):
    """Como Jorge guarda los PDF: FAC-000-001-101-000099628 MARIO ANDRES PRUEBA EJEMPLO"""
    return " ".join(re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", f"{documento} {cliente}").split()).rstrip(". ")[:180]


def buscar_clientes(base, texto):
    # la cédula encuentra también al que está con RUC, o sin el cero inicial como lo deja Excel
    p = [(t[:10].removeprefix("0") if re.fullmatch(r"\d{10}|\d{13}", t) else t) for t in reglas.busca(texto).split()]
    if not p or len("".join(p)) < 3:
        return []
    f = base.q("SELECT * FROM clientes WHERE razon IS NOT NULL AND " + " AND ".join("instr(busca,?)>0" for _ in p) + " ORDER BY direccion IS NULL, razon LIMIT 8", *p)
    return [_cliente(c) | {"entera": c["direccion"] or ""} for c in f]


def preparar(base, quien, d):
    """Guarda peso y bultos en su fila y deja los datos listos para la página del transporte."""
    tabla, id = str(d.get("tabla") or "despachos"), int(d.get("id") or 0)
    r = linea(base, tabla, id)
    if r["guia"]:
        raise Invalido(f"Ya tiene la guía {r['guia']}")
    x = {k: " ".join(reglas.limpio(d.get(k) or "").split())[:100] for k in CAMPOS} | {"referencia": " ".join(reglas.limpio(d.get("referencia") or "").split())[:100]}
    x["numero"] = x["numero"][:20]
    doc = r["documento"] or " ".join(reglas.limpio(d.get("documento") or "").split())[:80]
    if not doc:
        raise Invalido("Falta el documento, por ejemplo EGR-001-001-101-000025097")
    peso = reglas.numero(d.get("peso"))
    if not peso or not 0 < peso <= 20000:
        raise Invalido("Falta el peso")
    b = str(d.get("bultos") or "").strip()
    if not b.isdigit() or not 0 < int(b) < 1000:
        raise Invalido("Falta cuántos bultos son")
    tr = reglas.transporte_limpio(d.get("transporte") or "") or reglas.transporte("", "", r["cliente"] or x["nombre"], peso)
    if tr not in (reglas.LAAR, reglas.SERVI):
        raise Invalido("Elige LAAR o Servientrega")
    servi = tr == reglas.SERVI
    falta = [t for k, t in EXIGE.items() if not x[k] and not (servi and k in ("secundaria", "telefono") or k == "secundaria" and d.get("rapida"))]
    if falta:
        raise Invalido("Falta llenar: " + ", ".join(falta))
    if servi:
        if not x["ruc"]:
            raise Invalido("Falta la cédula o RUC. Servientrega registra y busca a los clientes con ese número, no con el nombre")
        n = ruc_completo(x["ruc"])
        if not n:
            raise Invalido("Revisa la cédula o RUC: la cédula tiene 10 números y el RUC 13")
        x["ruc"] = n
    valor = reglas.numero(d.get("valor"))
    if servi and not (valor and valor > 0):
        raise Invalido("Falta el valor de la mercancía")
    if not servi and x["tamano"] not in TAMANOS:
        raise Invalido("Elige el tamaño")
    entera = x["calle"] + (" " + x["numero"] if x["numero"] else "") + (" Y " + x["secundaria"] if x["secundaria"] else "")
    tels = list(dict.fromkeys(t for t in (x["celular"], x["telefono"]) if t))
    completa = " ".join((entera + (" - " + x["referencia"] if x["referencia"] else "")).split())
    otra = tabla == "despachos" and str(d.get("otra") or "") == "1"          # el cliente pidió mandarlo a otra persona
    if tabla == "despachos" and not d.get("nueva"):                         # cambió la dirección en la hoja de la guía
        from . import lugar
        d = d | {"nueva": otra or bool(r["direccion"]) and not lugar.iguales({"direccion": completa, "ciudad": x["ciudad"]}, {"direccion": r["direccion"], "ciudad": r["ciudad"]})}
    with base.candado:
        if not id:
            if base.q("SELECT 1 FROM online WHERE serie=? COLLATE NOCASE", doc):
                raise Invalido(f"{doc} ya está en Ventas online. Ábrelo ahí y toca Crear guía")
            if base.q("SELECT 1 FROM facturas WHERE secuencial=? COLLATE NOCASE", doc):
                raise Invalido(f"{doc} está en el Reporte. Crea la guía desde ahí")
            id = base.crear(quien, "online", {"fecha": dt.date.today().isoformat(), "serie": doc, "cliente": x["nombre"]})
            r["cliente"] = x["nombre"]
        if tabla == "devoluciones":
            from . import devoluciones
            devoluciones.preparada(base, id, x, peso, int(b), tr)
        else:
            base.cambiar(quien, tabla, id, "peso", peso)
            base.cambiar(quien, tabla, id, "bultos", f"{int(b)}/{int(b)}")
        if tabla == "devoluciones":
            pass
        elif tabla == "online":
            f = base.q("SELECT * FROM online WHERE id=?", id)[0]
            for campo, v in (("transporte", tr), ("cedula", x["ruc"]), ("direccion", entera), ("telefono", " • ".join(tels)), ("correo", x["correo"]), ("ciudad", x["ciudad"])):
                if v and (campo == "transporte" or not f[campo] or d.get("nueva") and campo in ("direccion", "telefono", "ciudad")):
                    base.cambiar(quien, "online", id, campo, v)
        elif base.linea(id)["transporte_f"] != tr:
            base.cambiar(quien, tabla, id, "transporte", tr)
        if tabla == "despachos" and d.get("nueva"):              # va a otra dirección que la del Excel: queda escrita en su fila
            base.cambiar(quien, tabla, id, "direccion", completa)
            base.cambiar(quien, tabla, id, "ciudad", x["ciudad"])
        if tabla == "despachos" and not otra and (str(d.get("otra") or "") == "0" or fichas.misma_persona(x["nombre"], r["cliente"])):
            fichas.direccion_nueva(base, quien, r["cliente"], completa, x["ciudad"], " • ".join(tels), x["ruc"])
        if tabla in ("despachos", "online"):
            o = fichas.observar(r["observaciones"], ", ".join([x["nombre"], *tels[:1]]) if otra else "" if "otra" in d else None, bool(d["sin_factura"]) if "sin_factura" in d else None)
            if o != reglas.limpio(r["observaciones"]) and (otra or "sin_factura" in d):
                base.cambiar(quien, tabla, id, "observaciones", o)
        # lo que faltaba del cliente queda guardado para la próxima
        if not otra and x["nombre"] and reglas.clave(x["nombre"]) == reglas.clave(r["cliente"]):
            nuevo, filas = {"ruc": x["ruc"], "telefono": " • ".join(tels), "correo": x["correo"]}, _filas_cliente(base, r["cliente"])
            if not filas:
                base.crear(quien, "clientes", {"razon": r["cliente"], "direccion": entera, "ciudad": x["ciudad"], **nuevo})
            else:
                c = next((c for c in filas if c["direccion"]), filas[0])
                if not c["direccion"]:
                    nuevo |= {"direccion": entera, "ciudad": x["ciudad"]}
                for campo, v in nuevo.items():
                    if v and (not c[campo] or campo == "ruc" and ruc_completo(v) and not ruc_completo(c[campo]) or campo == "telefono" and any(telefonos(v)) and telefono_malo(c[campo])):
                        base.cambiar(quien, "clientes", c["id"], campo, v)
    razon, nombres, apellidos = partir_nombre(x["nombre"])
    x["secundaria"] = x["secundaria"] or ("" if servi else "S/N")            # LAAR exige la calle secundaria
    return x | {"sin_factura": bool(d.get("sin_factura")), "id": id, "tabla": tabla, "documento": doc, "cliente": r["cliente"], "peso": f"{peso:.2f}", "bultos": int(b), "transporte": tr, "servicio": "CARGA", "producto": "MERCANCIA INDUSTRIAL",
                "valor": str(math.ceil(valor)) if valor else "", "ids": identificaciones(x["ruc"]), "razon": razon, "nombres": nombres, "apellidos": apellidos, "direccion": " ".join((entera + " " + x["referencia"]).split()), "tel1": tels[0], "tel2": tels[1] if len(tels) > 1 else ""}


def creada(base, quien, pendientes, guia, destino="", documento=""):
    """El número que dio el transporte pasa a su fila, comprobando que sea de esta persona (LAAR) o documento (Servientrega)."""
    guia = re.sub(r"\s", "", str(guia)).upper()
    if not pendientes:
        raise Invalido("No hay una guía preparada. Empieza con Crear guía en el Reporte")
    if re.fullmatch(r"LC\d{7,9}", guia):
        p = pendientes[-1]
        a, b = reglas.clave(destino), reglas.clave(p["nombre"])
        if not a or not (b.startswith(a) or a.startswith(b)):
            raise Invalido(f"La etiqueta es de {destino}, pero la preparada es de {p['nombre']}. No guardé nada")
    elif re.fullmatch(r"\d{9}", guia):
        p = next((p for p in reversed(pendientes) if p["documento"] == documento), None)
        if not p:
            raise Invalido(f"No encuentro la guía preparada de {documento or 'ese documento'}. No guardé nada")
    else:
        raise Invalido("No reconozco ese número de guía")
    if (reglas.courier_de_guia(guia) or p["transporte"]) != p["transporte"]:
        raise Invalido(f"Se preparó para {p['transporte']}. No guardé nada")
    with base.candado:
        tabla, id = p["tabla"], p["id"]
        propia = base.q(f"SELECT guia FROM {tabla} WHERE id=?", id)
        if not propia:
            raise Invalido("Esa fila ya no existe")
        if propia[0]["guia"] and propia[0]["guia"] != guia:
            raise Invalido(f"{p['documento']} ya tiene la guía {propia[0]['guia']}. No la cambié")
        otra = base.q("SELECT f.secuencial s FROM despachos d JOIN facturas f ON f.id=d.factura_id WHERE d.guia=? AND NOT (?='despachos' AND d.id=?) "
                      "UNION ALL SELECT serie FROM online WHERE guia=? AND NOT (?='online' AND id=?) UNION ALL SELECT 'la devolución de '||cliente FROM devoluciones WHERE guia=? AND NOT (?='devoluciones' AND id=?)", guia, tabla, id, guia, tabla, id, guia, tabla, id)
        if otra:
            raise Invalido(f"La guía {guia} ya está en {otra[0]['s']}. No la repetí")
        if p["documento"].startswith("FAC"):
            impresion.sigue(base, p["documento"], quien)
        if tabla == "devoluciones":
            from . import devoluciones
            devoluciones.anotar(base, id, guia=guia, etiqueta=None)
        else:
            base.cambiar(quien, tabla, id, "guia", guia)
    return {"guia": guia, "secuencial": p["documento"], "cliente": p["cliente"], "pdf": nombre_pdf(p["documento"], p["cliente"])}
