"""A dónde va una factura: compara por dentro lo que dice el Excel con las guías PDF anteriores del cliente, para no preguntarlo.

Manda lo escrito en la propia factura; después, la última guía; al final, la ficha del cliente.
"""
import re

from . import crear_guia, reglas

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


def elegir(base, guias, id):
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
    for o in ops:
        o["campos"] = crear_guia._cliente(c, o["direccion"], o["ciudad"])
        o["nueva"] = reglas.clave(o["direccion"]) != reglas.clave(r["direccion_f"])
    pregunta = ""
    if not r["direccion"] and ops:
        nota = reglas.busca(" ".join([r["observaciones"] or "", *(x["texto"] for x in base.q("SELECT texto FROM notas WHERE secuencial=?", r["secuencial"]))])).upper()
        n, mia = _pal(nota), _pal(ops[0]["direccion"] + " " + ops[0]["ciudad"])
        if any(_pal(o["ciudad"]) - mia & n and _pal(o["ciudad"]) - mia <= n or len((_pal(o["direccion"]) - mia) & n) >= 2 for o in ops[1:]) or OTRA.search(nota):
            pregunta = "La nota habla de una dirección. ¿A cuál va?"
        elif len(ops) > 1 and not pdf:
            pregunta = "Tiene varias direcciones y no encontré guías anteriores. ¿A cuál va?"
    vacio = crear_guia._cliente(c, "", r["ciudad_f"] or "")
    return d | (ops[0]["campos"] if ops else vacio) | {"lugar": {"pregunta": pregunta, "opciones": ops[:5]}}
