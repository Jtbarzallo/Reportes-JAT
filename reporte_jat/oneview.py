"""Recibe la tabla de facturas de OneView (botón JAT o copiar y pegar) y la ordena sin duplicar."""
import re

from . import reglas
from .datos import Invalido
from .modulos import FACTURA

PRINCIPAL = "FAC-000-001-101-"          # las demás series van a Ventas online
SEC = re.compile(r"^[A-Z]{2,4}-\d{3}(-\d{3})+-\d{4,}$")
DINERO = ("base", "descuento", "subtotal", "impuesto", "total", "cancelado", "saldo")
_OTROS = {"numero": "no", "no": "no", "n": "no", "nro": "no", "fecha": "fecha", "fecha comprobante": "fecha", "cliente": "cliente",
          "razon social cliente": "cliente", "vendedor": "agente", "iva": "impuesto"}


def _titulo(v):
    return re.sub(r"[^a-z ]", "", reglas.busca(v)).strip()


_CAB = {_titulo(c.titulo): c.id for c in FACTURA} | _OTROS


def filas_de_texto(t):
    return [[x.strip() for x in l.split("\t")] for l in t.replace("\r", "").split("\n") if l.strip()]


def entender(filas):
    """Filas sueltas de la página → facturas. Se guía por los títulos; sin títulos, por el orden del reporte."""
    if not isinstance(filas, list) or len(filas) > 20000:
        raise Invalido("No se entendió lo que llegó de OneView")
    mapa, salida, vistos, incompletas = None, [], set(), 0
    ids = [c.id for c in FACTURA]
    tipos = {c.id: c for c in FACTURA}
    for f in filas:
        if not isinstance(f, list):
            continue
        f = [reglas.limpio(x)[:300] for x in f[:60]]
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
    r["nuevas"].sort(key=lambda d: d["secuencial"])
    numeros = sorted(int(d["secuencial"][-9:]) for d in r["nuevas"])
    ultimo = max((int(s[-9:]) for s in hay if s.startswith(PRINCIPAL)), default=None)
    r["faltan"] = []
    if numeros and ultimo:             # avisa si se saltó alguna factura
        tengo = set(numeros) | {int(s[-9:]) for s in hay if s.startswith(PRINCIPAL)}
        r["faltan"] = [PRINCIPAL + f"{n:09d}" for n in range(ultimo + 1, numeros[-1]) if n not in tengo][:30]
    return r


def guardar(base, quien, filas):
    with base.candado:
        r = comparar(base, filas)
        if not (r["nuevas"] or r["online"] or r["cambiadas"]):
            return r
        with base.cambio() as con:
            for d in r["nuevas"]:
                i = base.insertar(con, "facturas", d)
                base.insertar(con, "despachos", {"factura_id": i})
                base._hist(con, quien, "facturas", i, "oneview", f'{d["secuencial"]} · {d["cliente"]}')
            for d in r["online"]:
                i = base.insertar(con, "online", {"fecha": d["fecha"], "serie": d["secuencial"], "cliente": d["cliente"], "valor": d["total"]})
                base._hist(con, quien, "online", i, "oneview", d["secuencial"])
            for d in r["cambiadas"]:
                f = base.q("SELECT * FROM facturas WHERE id=?", d["id"])[0]
                for k, (a, n) in d["cambios"].items():
                    f[k] = n
                    con.execute(f'UPDATE facturas SET "{k}"=?, busca=? WHERE id=?', (n, base._busca("facturas", f), d["id"]))
                    base._hist(con, quien, "facturas", d["id"], "oneview", f'{d["secuencial"]} · {d["cliente"]}', k, a, n)
            base._reporte = None
        return r
