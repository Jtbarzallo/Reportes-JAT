"""Pantalla Pendientes: qué le falta a cada factura (imprimirla, hacerle la guía o las dos cosas).

Sale de la fila por imprimir y del Reporte, después de leer el Excel en línea y los PDF de guías de OneDrive (App.revisar).
"""
import datetime as dt

from . import impresion, reglas
from .guias import sin_numero

DIAS = 45           # las guías más viejas que esto no se piden aquí: están en el Reporte
RECIENTE = 7        # lo anterior se muestra aparte, para que no tape lo de hoy


def lista(base, cotejo):
    """cotejo: resultado de los PDF. Un PDF dudoso se muestra en su factura para que la persona decida."""
    hoy = dt.date.today()
    desde, reciente = (hoy - dt.timedelta(days=DIAS)).isoformat(), (hoy - dt.timedelta(days=RECIENTE)).isoformat()
    papel = {f["secuencial"]: f for f in impresion.fila(base)}
    pdf = {i["id"]: i for i in (cotejo or {}).get("poner", []) if i["tabla"] == "despachos" and not i.get("completa")}
    notas = {x["secuencial"]: x["n"] for x in base.q("SELECT secuencial, count(*) n FROM notas GROUP BY secuencial")}
    filas, visto = [], set()
    for r in sorted(base.reporte(), key=lambda r: (r["secuencial"] or "", r["id"])):
        if r["anulada"]:
            continue
        s, dia = r["secuencial"], r["fecha"] or r["fecha_guia"] or ""
        p = papel.get(s) if s not in visto else None         # con dos guías, la factura se imprime una sola vez
        guia = dia >= desde and (r["sin_guia"] or bool(r["guia"]) and sin_numero(r["guia"]))
        if not p and not guia:
            continue
        visto.add(s)
        filas.append({"id": r["id"], "secuencial": s, "cliente": r["cliente"], "fecha": dia, "ciudad": r["ciudad_f"], "imprimir": bool(p), "guia": guia,
                      "abierta": p["cuando"] if p and p["estado"] == "abierta" else None, "tiene": "" if guia else r["guia_f"], "antigua": dia < reciente,
                      "nota": reglas.limpio(r["observaciones"] or ""), "crudo": {"observaciones": r["observaciones"], "guia": r["guia"]}, "notas": notas.get(s, 0), "pdf": pdf.get(r["id"]) if guia else None})
    return filas
