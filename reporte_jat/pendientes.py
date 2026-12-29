"""Pantalla Pendientes: qué le falta a cada factura (imprimirla, hacerle la guía o las dos cosas).

Sale de la fila por imprimir y del Reporte, después de leer el Excel en línea y los PDF de guías de OneDrive (App.revisar).
"""
import datetime as dt, json

from . import impresion, reglas
from .guias import GRM, GUIA, documentos, facturas_en, sin_numero

DIAS = 45           # las guías más viejas que esto no se piden aquí: están en el Reporte
RECIENTE = 7        # lo anterior se muestra aparte, para que no tape lo de hoy


def lista(base, guias):
    """Un PDF dudoso se muestra en su factura para que la persona decida. Lo que ya tiene guía de transporte no se pide: ya salió."""
    cotejo, no_es = guias.resultado, set(json.loads(base.ajuste("guias_no") or "[]"))
    puestas = {(r["guia"] or "").upper() for t in ("despachos", "online") for r in base.q(f"SELECT guia FROM {t} WHERE guia IS NOT NULL")}

    def hecha(r, dia):
        """Una guía de este cliente, posterior a la factura y sin dueño: el archivo no dice de qué factura es."""
        for p in guias.destinos(r["cliente"]):
            if p["guia"] not in puestas and dia and p["fecha"] >= dia and not facturas_en(p["archivo"]) and not documentos(p["archivo"]):
                return {"tabla": "despachos", "id": r["id"], "secuencial": r["secuencial"], "ojo": f"va a {p['direccion']}, {p['ciudad']}. El archivo no dice el número de factura"} | {k: p[k] for k in ("guia", "fecha", "archivo", "peso", "bultos")}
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
        if p and p["estado"] != "abierta" and not guia and (GUIA.search((r["guia"] or "").upper()) or GRM.search((r["guia"] or "").upper())):
            p = None                     # sigue en Más opciones › Por imprimir
        if not p and not guia:
            continue
        visto.add(s)
        x = guia and (pdf.get(r["id"]) or hecha(r, dia)) or None
        if x and f"{r['id']}:{x['guia']}" in no_es:
            x = None
        filas.append({"id": r["id"], "secuencial": s, "cliente": r["cliente"], "fecha": dia, "ciudad": r["ciudad_f"], "imprimir": bool(p), "guia": guia,
                      "abierta": p["cuando"] if p and p["estado"] == "abierta" else None, "antigua": dia < reciente,
                      "nota": reglas.limpio(r["observaciones"] or ""), "crudo": {"observaciones": r["observaciones"], "guia": r["guia"]}, "notas": notas.get(s, 0), "pdf": x})
    return filas
