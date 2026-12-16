"""Prepara los datos para crear la guía en la página del transporte y recibe el número que ella genera.

El programa nunca genera la guía: llena las casillas y la persona revisa y toca GUIA.
"""
import re

from . import reglas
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
    """(fijo o primero, celular). Excel quita el cero inicial: 991757044 es 0991757044."""
    sal = []
    for x in re.split(r"[•/;,|]|\s-\s|\sY\s", str(t or "")):
        n = re.sub(r"\D", "", x)
        n = n[3:] if n.startswith("593") and len(n) > 10 else n
        n = "0" + n if len(n) in (8, 9) and n[0] != "0" else n
        sal += [n[i:i + 10] for i in range(0, len(n), 10)] if len(n) == 20 else [n] if 7 <= len(n) <= 10 else []
    cel = next((x for x in sal if x.startswith("09")), "")
    fijo = next((x for x in sal if not x.startswith("09")), "")
    return fijo or cel or "", cel or fijo or ""


def ruc_completo(t):
    n = re.sub(r"\D", "", str(t or ""))
    return n.zfill(13) if len(n) == 12 else n.zfill(10) if len(n) == 9 else n if len(n) in (10, 13) else ""


def _cliente(c, direccion="", ciudad=""):
    a, n, b, ref = partir_direccion(direccion or c.get("direccion") or "")
    tel, cel = telefonos(c.get("telefono"))
    return {"nombre": c.get("razon") or "", "ruc": ruc_completo(c.get("ruc")), "ciudad": ciudad or c.get("ciudad") or "",
            "calle": a, "numero": n, "secundaria": b, "referencia": ref[:100], "telefono": tel, "celular": cel, "correo": c.get("correo") or ""}


def datos(base, id):
    r = base.linea(id)
    if not r:
        raise Invalido("Esa factura ya no existe")
    k, dirk = reglas.clave(r["cliente"]), reglas.clave(r["direccion_f"])
    filas = [c for c in base.q("SELECT * FROM clientes WHERE busca LIKE ?", f"%{(k.split() or [''])[0]}%") if reglas.clave(c["razon"]) == k]
    filas.sort(key=lambda c: reglas.clave(c["direccion"]) != dirk)
    c = dict(filas[0]) if filas else {}
    for x in filas[1:]:
        for campo in ("ruc", "telefono", "correo"):
            c[campo] = c[campo] or x[campo]
    d = _cliente(c | {"razon": r["cliente"]}, r["direccion_f"], r["ciudad_f"])
    m = re.match(r"\s*(\d+)", str(r["bultos_f"] or ""))
    obs = reglas.limpio(r["observaciones"] or "")
    return d | {"id": id, "secuencial": r["secuencial"], "peso": r["peso_f"], "bultos": int(m[1]) if m and 0 < int(m[1]) < 1000 else None, "guia": r["guia_f"],
                "contenido": "INSTRUMENTOS MUSICALES", "tamano": "", "comentario": r["secuencial"], "observaciones": obs, "avisos": r["avisos"],
                "transporte": r["transporte"] or "", "laar_siempre": any(x in k for x in reglas.SIEMPRE_LAAR)}


def buscar_clientes(base, texto):
    p = reglas.busca(texto).split()
    if not p or len("".join(p)) < 3:
        return []
    f = base.q("SELECT * FROM clientes WHERE razon IS NOT NULL AND " + " AND ".join("instr(busca,?)>0" for _ in p) + " ORDER BY direccion IS NULL, razon LIMIT 8", *p)
    return [_cliente(c) | {"entera": c["direccion"] or ""} for c in f]


def preparar(base, quien, d):
    """Guarda peso y bultos en el reporte y deja los datos listos para la página del transporte."""
    id = int(d["id"])
    r = base.linea(id)
    if not r:
        raise Invalido("Esa factura ya no existe")
    if r["guia"]:
        raise Invalido(f"Esta factura ya tiene la guía {r['guia']}")
    x = {k: " ".join(reglas.limpio(d.get(k) or "").split())[:100] for k in CAMPOS} | {"referencia": reglas.limpio(d.get("referencia") or "")[:100]}
    x["numero"] = x["numero"][:20]
    peso = reglas.numero(d.get("peso"))
    if not peso or not 0 < peso <= 20000:
        raise Invalido("Falta el peso")
    b = str(d.get("bultos") or "").strip()
    if not b.isdigit() or not 0 < int(b) < 1000:
        raise Invalido("Falta cuántos bultos son")
    falta = [t for k, t in EXIGE.items() if not x[k]]
    if falta:
        raise Invalido("Falta llenar: " + ", ".join(falta))
    if x["tamano"] not in TAMANOS:
        raise Invalido("Elige el tamaño")
    tr = reglas.transporte_limpio(d.get("transporte") or "") or reglas.transporte("", "", r["cliente"], peso)
    if tr != reglas.LAAR:
        raise Invalido("Por ahora el programa llena la página de LAAR")
    with base.candado:
        base.cambiar(quien, "despachos", id, "peso", peso)
        base.cambiar(quien, "despachos", id, "bultos", f"{int(b)}/{int(b)}")
        if base.linea(id)["transporte_f"] != tr:
            base.cambiar(quien, "despachos", id, "transporte", tr)
        # lo que faltaba del cliente queda guardado para la próxima
        k = reglas.clave(r["cliente"])
        if k and reglas.clave(x["nombre"]) == k:
            entera = x["calle"] + (" " + x["numero"] if x["numero"] else "") + (" Y " + x["secundaria"] if x["secundaria"] else "")
            tel = " • ".join(dict.fromkeys((x["celular"], x["telefono"])))
            nuevo = {"ruc": x["ruc"], "telefono": tel, "correo": x["correo"]}
            filas = [c for c in base.q("SELECT * FROM clientes WHERE razon IS NOT NULL") if reglas.clave(c["razon"]) == k]
            if not filas:
                base.crear(quien, "clientes", {"razon": r["cliente"], "direccion": entera, "ciudad": x["ciudad"], **nuevo})
            else:
                c = next((c for c in filas if c["direccion"]), filas[0])
                if not c["direccion"]:
                    nuevo |= {"direccion": entera, "ciudad": x["ciudad"]}
                for campo, v in nuevo.items():
                    if v and not c[campo]:
                        base.cambiar(quien, "clientes", c["id"], campo, v)
    return x | {"id": id, "secuencial": r["secuencial"], "peso": f"{peso:.2f}", "bultos": int(b), "servicio": "CARGA"}


def creada(base, quien, pendiente, guia, destino):
    """El número que salió en la etiqueta pasa al reporte, si la etiqueta es de este cliente."""
    guia = re.sub(r"\s", "", str(guia)).upper()
    if not re.fullmatch(r"LC\d{7,9}", guia):
        raise Invalido("No reconozco ese número de guía")
    if not pendiente:
        raise Invalido("No hay una guía preparada. Empieza con Crear guía en el Reporte")
    a, b = reglas.clave(destino), reglas.clave(pendiente["nombre"])
    if not a or not (b.startswith(a) or a.startswith(b)):
        raise Invalido(f"La etiqueta es de {destino}, pero la factura preparada es de {pendiente['nombre']}. No guardé nada")
    with base.candado:
        r = base.linea(pendiente["id"])
        if not r:
            raise Invalido("Esa factura ya no existe")
        if r["guia"] and r["guia"] != guia:
            raise Invalido(f"La factura ya tiene la guía {r['guia']}. No la cambié")
        otra = base.q("SELECT f.secuencial FROM despachos d JOIN facturas f ON f.id=d.factura_id WHERE d.guia=? AND d.id<>?", guia, r["id"])
        if otra:
            raise Invalido(f"La guía {guia} ya está en {otra[0]['secuencial']}. No la repetí")
        base.cambiar(quien, "despachos", r["id"], "guia", guia)
    return {"guia": guia, "secuencial": r["secuencial"], "cliente": r["cliente"]}
