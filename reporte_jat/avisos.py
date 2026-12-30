"""Lo que no cuadra entre WhatsApp, las guías hechas y el Excel en línea, solo de los dos últimos días con facturas.

Si todo coincide no dice nada. “Está bien así” guarda la huella del aviso: solo vuelve si cambia algo.
"""
import datetime as dt, hashlib, re

from . import reglas
from .datos import Invalido
from .guias import GUIA
from .lugar import GUIA_SOLA, _pal, iguales

NOMBRE = {"direccion": "la dirección", "ciudad": "la ciudad", "bultos": "los bultos", "peso": "el peso"}


def _bultos(v):
    m = re.match(r"\s*(\d{1,3})\b", str(v or ""))
    return int(m[1]) if m and int(m[1]) else None


def _lejos(a, b):
    """El peso de la guía viene redondeado: solo cuenta una diferencia grande."""
    a, b = reglas.numero(a), reglas.numero(b)
    return bool(a and b) and abs(a - b) > max(2, .15 * max(a, b))


def _otra(a, b):
    return bool(_pal(a) and _pal(b)) and not _pal(a) & _pal(b)


def filas(base, ve):
    """Facturas y ventas online de los dos últimos días en que hubo. ve: lo que se ve en el Excel, {tabla: {id: (fila, {campo: valor})}}"""
    hoy, tope = dt.date.today().isoformat(), (dt.date.today() - dt.timedelta(days=5)).isoformat()          # con feriado y fin de semana, hasta 5 días atrás
    l = [("despachos", r, r["secuencial"], r["fecha"] or r["fecha_guia"] or "", {k: r[k + "_f"] for k in NOMBRE}, r["anulada"]) for r in base.reporte()]
    l += [("online", f, f["serie"], f["fecha"] or "", {k: f[k] for k in NOMBRE}, "ANULAD" in f"{f['transporte']} {f['guia']} {f['observaciones']}".upper())
          for f in base.q("SELECT * FROM online WHERE serie LIKE '%FAC%' AND fecha>=?", (dt.date.today() - dt.timedelta(days=30)).isoformat())]
    dias = sorted({x[3] for x in l if x[3] and tope <= x[3] <= hoy})[-2:]
    for t, r, sec, dia, mio, anulada in l:
        if dia in dias and not anulada:
            yield t, r, sec, dia, mio | {k: v for k, v in (ve.get(t, {}).get(r["id"]) or (0, {}))[1].items() if k in NOMBRE and str(v or "").strip() not in ("", "0")}


def revisar(base, guias, notas, ve):
    dame, hoy, no, r = guias.buscador(), dt.date.today().isoformat(), set(base.ajuste("avisos_ok", [])), []
    for t, f, sec, dia, x in filas(base, ve):
        w, g = notas.dice(sec), dame(sec, f["guia"], f["cliente"]) or {}
        guia, dice, mal = (f["guia"] or "").upper().strip(), [], []
        va = lambda: ", ".join(p for p in (g.get("direccion"), (g.get("ciudad") or "").upper()) if p)
        # WhatsApp contra la guía
        if g and w.get("ciudad") and _otra(w["ciudad"], g["ciudad"]):
            dice.append(f"WhatsApp dice {w['ciudad']} y la guía va a {g['ciudad'].upper()}")
        elif g and w.get("direccion") and not iguales({"direccion": w["direccion"], "ciudad": ""}, {"direccion": g["direccion"], "ciudad": ""}):
            dice.append(f"WhatsApp dice “{w['direccion']}” y la guía va a “{va()}”")
        if g and w.get("bultos") and _bultos(g["bultos"]) and int(w["bultos"]) != _bultos(g["bultos"]):
            dice.append(f"WhatsApp dice {w['bultos']} bultos y la guía {_bultos(g['bultos'])}")
        if g and _lejos(w.get("peso"), g["peso"]):
            dice.append(f"WhatsApp dice {w['peso']:g} kg y la guía {g['peso']:g} kg")
        if w.get("solo") and GUIA.fullmatch(guia):
            dice.append(f"WhatsApp dice solo factura, pero tiene la guía {guia}")
        falta = not guia and not reglas.es_solo_documento(f["observaciones"]) if t == "online" else f["sin_guia"]
        pide = not w.get("solo") and (w.get("bultos") or w.get("direccion"))
        if pide and falta and dia < hoy:
            dice.append("WhatsApp pide enviarla y todavía no tiene guía")
        elif pide and w.get("bultos") and reglas.es_solo_documento(f["observaciones"]):
            dice.append(f"El Excel dice solo factura, pero WhatsApp pide enviar {w['bultos']} bultos")
        # el Excel contra la guía: es lo que se consulta después
        if g:
            mal = [k for k in ("ciudad",) if _otra(x[k], g[k])]
            if g["direccion"] and x["direccion"] and not iguales({"direccion": x["direccion"], "ciudad": ""}, {"direccion": g["direccion"], "ciudad": ""}):
                mal.append("direccion")
            mal += [k for k in ("bultos",) if _bultos(x[k]) and _bultos(g[k]) and _bultos(x[k]) != _bultos(g[k])] + [k for k in ("peso",) if _lejos(x[k], g[k])]
            if mal and {"ciudad", "direccion"} & set(mal):          # van juntas: no se deja media dirección
                mal = ["direccion", "ciudad", *(k for k in mal if k in ("bultos", "peso"))]
                dice.append(f"El Excel dice “{x['direccion'] or ''}, {x['ciudad'] or ''}” y la guía va a “{va()}”")
            for k in mal:
                if k in ("bultos", "peso"):
                    dice.append(f"El Excel dice {reglas.limpio(x[k])} en {NOMBRE[k]} y la guía {g[k] if k == 'bultos' else format(g[k], 'g')}")
        if not dice:
            continue
        huella = hashlib.sha1(f"{t}{f['id']}{dice}".encode()).hexdigest()[:16]
        if huella not in no:
            r.append({"tabla": t, "id": f["id"], "secuencial": sec, "cliente": f["cliente"], "fecha": dia, "dice": dice, "huella": huella, "falta_guia": bool(falta),
                      "corregir": {k: (g[k].upper() if k == "ciudad" else g[k]) for k in mal if g.get(k)}, "nota": w.get("texto", "")[:600], "quien": w.get("quien", "")})
    return sorted(r, key=lambda x: (x["fecha"], x["secuencial"] or ""), reverse=True)


def aceptar(base, huella):
    with base.candado:
        base.poner_ajuste("avisos_ok", (base.ajuste("avisos_ok", []) + [str(huella)[:16]])[-500:])


def corregir(base, sinc, quien, aviso):
    """La persona dijo que vale la guía: se escribe en el programa y también encima de lo que tenía el Excel."""
    if not aviso or not aviso["corregir"]:
        raise Invalido("Ese aviso ya cambió. Mira la lista otra vez")
    with base.cambio():
        for k, v in aviso["corregir"].items():
            base.cambiar(quien, aviso["tabla"], aviso["id"], k, v)
    sinc.obligar(aviso["tabla"], aviso["id"], aviso["corregir"])
