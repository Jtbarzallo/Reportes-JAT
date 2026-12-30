"""Fila de facturas por imprimir: qué falta, qué ya salió en papel, cuándo y quién.

Estados: abierta (se abrió en OneView, falta confirmar el papel), falta (ya se le hizo la guía aquí, pero no se ha impreso), impresa, no (no hace falta) y antes (ya estaba al estrenar la fila).
La que no tiene estado está pendiente.
"""
import datetime as dt

from . import reglas
from .datos import Invalido, ahora

ESTADOS = ("abierta", "impresa", "no", "pendiente")
DIAS = 7


def _estrenar(base):
    """La primera vez no se llena con miles de facturas viejas: quedan en la fila solo las de esta semana que siguen sin guía."""
    d = base.ajuste("imprimir_desde")
    if d:
        return d
    with base.candado:
        lineas = base.reporte()
        if not lineas:
            return None
        desde = (dt.date.today() - dt.timedelta(days=DIAS)).isoformat()
        siguen = {r["secuencial"] for r in lineas if r["sin_guia"] and (r["fecha"] or "") >= desde}
        with base.cambio() as con:
            con.executemany("INSERT OR IGNORE INTO impresas VALUES(?,'antes',?,'')", [(f["secuencial"], ahora()) for f in base.q("SELECT secuencial FROM facturas") if f["secuencial"] not in siguen])
        base.poner_ajuste("imprimir_desde", desde)
    return desde


def fila(base):
    desde = _estrenar(base)
    if not desde:
        return []
    f = base.q("SELECT f.secuencial, f.cliente, f.fecha, f.evento, i.estado, i.cuando, i.quien, (SELECT id FROM despachos WHERE factura_id=f.id ORDER BY id LIMIT 1) AS id,"
               " (SELECT observaciones FROM despachos WHERE factura_id=f.id ORDER BY id LIMIT 1) AS nota FROM facturas f LEFT JOIN impresas i ON i.secuencial=f.secuencial"
               " WHERE (i.estado IS NULL OR i.estado IN ('abierta','falta')) AND (f.fecha IS NULL OR f.fecha>=?) AND f.secuencial IS NOT NULL ORDER BY f.secuencial", desde)
    return [x | {"nota": reglas.limpio(x["nota"] or "")[:200]} for x in f if "ANULAD" not in (x["evento"] or "").upper()]


def hechas(base):
    return base.q("SELECT i.*, f.cliente FROM impresas i JOIN facturas f ON f.secuencial=i.secuencial WHERE i.estado IN ('impresa','no') ORDER BY i.cuando DESC, i.secuencial DESC LIMIT 100")


def de(base, sec):
    r = base.q("SELECT * FROM impresas WHERE secuencial=?", sec)
    return r[0] if r else None


def sigue(base, sec, quien):
    """Se le hace la guía sin haberla impreso: que no se dé por salida. Lo que ya tenga estado no se toca."""
    with base.cambio() as con:
        con.execute("INSERT OR IGNORE INTO impresas VALUES(?,'falta',?,?)", (sec, ahora(), quien))


def marcar(base, quien, secuenciales, estado):
    if estado not in ESTADOS:
        raise Invalido("No entiendo qué hacer con esas facturas")
    secs, n, antes = list(dict.fromkeys(str(s).strip().upper() for s in secuenciales))[:500], 0, None
    _estrenar(base)
    with base.candado:
        hay = [s for s in secs if base.q("SELECT 1 FROM facturas WHERE secuencial=? UNION ALL SELECT 1 FROM online WHERE serie=?", s, s)]
        if not hay:
            raise Invalido("Esa factura no está en Tabla facturas. Tráela primero de OneView")
        ya = {s: de(base, s) for s in hay}
        with base.cambio() as con:
            for s in hay:
                if estado == "abierta" and ya[s] and ya[s]["estado"] == "impresa":
                    antes = ya[s]                     # abrirla otra vez no borra que ya salió: se avisa
                    continue
                if estado == "pendiente":
                    con.execute("DELETE FROM impresas WHERE secuencial=?", (s,))
                    if any(r["guia"] for r in base.q("SELECT d.guia FROM despachos d JOIN facturas f ON f.id=d.factura_id WHERE f.secuencial=? UNION ALL SELECT guia FROM online WHERE serie=?", s, s)):
                        sigue(base, s, quien)
                else:
                    con.execute("INSERT OR REPLACE INTO impresas VALUES(?,?,?,?)", (s, estado, ahora(), quien))
                n += 1
    return {"hechas": n, "antes": antes}
