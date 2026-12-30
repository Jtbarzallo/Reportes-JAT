"""Traer el Excel de Jorge y volver a sacarlo igual."""
import datetime as dt, json, re

import openpyxl
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import reglas
from .modulos import FACTURA, PROPIAS, SECCIONES
from .datos import Invalido

REP, FAC = "reporte de facturacion", "tabla facturas"


def _dato(c, v):
    if c.tipo == "numero":
        n = reglas.numero(v)
        return n if n is None else round(n, 4)
    if c.tipo == "fecha":
        return reglas.fecha(v)
    t = reglas.limpio(v)
    if isinstance(v, (dt.datetime, dt.date)):
        t = v.strftime("%Y-%m-%d")
    if c.id == "transporte":
        t = reglas.transporte_limpio(t)
    return (t if c.tipo == "largo" else " ".join(t.split())) or None


def _es_formula(v):
    return (isinstance(v, str) and v.startswith("=")) or hasattr(v, "ref")


def _columnas(cab, titulos, hoja, opcionales=()):
    """Posición de cada columna por su título: si alguien inserta una, los datos no se corren."""
    cab, r = [reglas.clave(x) for x in cab], []
    for t in titulos:
        k = reglas.clave(t)
        p = cab.index(k) if k in cab else next((i for i, x in enumerate(cab) if x and len(x) > 6 and k.startswith(x)), None)
        if p is None and t not in opcionales:
            raise Invalido(f"En la hoja “{hoja}” falta la columna “{t}”. Alguien la borró o le cambió el título")
        r.append(p)
    return r


def vacia(v):
    """Lo que se ve en la casilla no es un dato: nada, 0 o un error de fórmula."""
    t = reglas.limpio(v)
    return t in ("", "0") or t.startswith("#")


def leer(ruta, avance=lambda t, p: None):
    """Lee el Excel completo sin tocarlo. Devuelve los datos y una lista de lo que no se entendió.
    Cada despacho y cada fila de las hojas sencillas lleva “_fila” y “_huecos”: {campo: columna} de las casillas que se ven vacías."""
    abiertos = []
    try:
        return _leer(ruta, avance, abiertos)
    finally:                      # aunque algo salga mal, el archivo queda libre: en Windows nadie más podría guardarlo
        for w in abiertos:
            w.close()


def _leer(ruta, avance, abiertos):
    try:
        val = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    except Exception:
        raise Invalido("No se pudo abrir. Elige el archivo .xlsx del reporte de facturación")
    abiertos.append(val)
    hojas = {h.strip().lower(): h for h in val.sheetnames}
    if FAC not in hojas or REP not in hojas:
        raise Invalido("Este Excel no tiene las hojas “tabla facturas” y “reporte de facturacion”")
    datos, raros = {}, []

    avance("Leyendo facturas…", 5)
    facturas, orden = {}, []
    it = val[hojas[FAC]].iter_rows(values_only=True)
    pos = _columnas(next(it, ()), [c.titulo for c in FACTURA], FAC, [c.titulo for c in FACTURA if c.id not in ("secuencial", "cliente", "fecha")])
    for n, f in enumerate(it, 2):
        f = tuple(f[p] if p is not None and p < len(f) else None for p in pos)
        d = {c.id: _dato(c, v) for c, v in zip(FACTURA, f)}
        if not d["secuencial"]:
            continue
        if f[2] and not d["fecha"] and reglas.limpio(f[2]):
            raros.append(f"{FAC} fila {n}: fecha “{reglas.limpio(f[2])}”")
        if d["secuencial"] in facturas:
            raros.append(f"{FAC} fila {n}: {d['secuencial']} está repetida; quedó la primera")
            continue
        facturas[d["secuencial"]] = d
        orden.append(d["secuencial"])
    datos["facturas"] = [facturas[s] for s in orden]

    avance("Leyendo el reporte (es la hoja más pesada)…", 15)
    form = openpyxl.load_workbook(ruta, read_only=True)
    abiertos.append(form)
    a, b = val[hojas[REP]].iter_rows(values_only=True), form[hojas[REP]].iter_rows(values_only=True)
    pos = _columnas(next(a, ()), COLUMNAS_REP, REP, ("SERIES YAMAHA", "ALERTAS", "DIRECCIONES MULTIPLES", "KG", "Saldo", "VENDIDO HASTA LA FECHA"))
    next(b, None)
    despachos, siempre = [], set()
    for n, (v, fo) in enumerate(zip(a, b), 2):
        v, fo = ([x[p] if p is not None and p < len(x) else None for p in pos] for x in (v, fo))
        if isinstance(fo[9], str) and fo[9].startswith("="):       # IF(ISNUMBER(SEARCH("CLIENTE",C2)),"LAAR COURIER"…
            siempre.update(reglas.clave(x) for x in re.findall(r'SEARCH\("([^"]+)",\s*\$?C\$?\d+\)\),\s*"LAAR COURIER"', fo[9]))
        sec = reglas.limpio(v[1])
        if n % 1000 == 0:
            avance("Leyendo el reporte (es la hoja más pesada)…", min(55, 15 + n // 170))
        if not sec or sec == "0":
            continue
        if sec not in facturas:
            raros.append(f"{REP} fila {n}: {sec} no está en “tabla facturas”")
            continue
        # fórmula = lo calcula el programa; valor = alguien lo escribió a mano y se respeta
        mano = lambda i: None if _es_formula(fo[i]) else v[i]
        peso = reglas.numero(v[11]) if not (_es_formula(fo[11]) and "SOLO" in str(fo[11])) else None
        if peso is None and mano(11) not in (None, "") and re.search(r"\w", str(mano(11))):
            raros.append(f"{REP} fila {n}: peso “{reglas.limpio(mano(11))}”")
        fecha = reglas.fecha(v[0])
        if not fecha and reglas.limpio(v[0]):
            raros.append(f"{REP} fila {n}: fecha “{reglas.limpio(v[0])}”")
        una = lambda x: " ".join(reglas.limpio(x).split()) or None
        obs = reglas.limpio(v[5]) or None
        despachos.append({"secuencial": sec, "fecha_guia": fecha, "observaciones": obs,
                          "direccion": reglas.limpio(mano(7)) or None, "ciudad": una(mano(8)),
                          "transporte": reglas.transporte_limpio(mano(9)) or None, "guia": una(mano(10)), "peso": peso,
                          "bultos": una(mano(13)), "vendido": una(v[15]), "_fila": n,
                          # el transporte con fórmula se calcula solo al poner el peso: no se pisa
                          "_ve": {k: v[i] for k, i in _HUECOS.items()}, "_huecos": {k: pos[i] + 1 for k, i in _HUECOS.items() if vacia(v[i]) and not (k == "transporte" and _es_formula(fo[i]))}})
    datos["cols_online"], datos["cols_rep"] = {}, {k: pos[i] + 1 for k, i in _HUECOS.items()}
    datos["despachos"], datos["siempre_laar"] = despachos, sorted(siempre)

    for i, (k, s) in enumerate(SECCIONES.items()):
        avance(f"Leyendo {s['titulo'].lower()}…", 60 + i * 8)
        datos[k] = []
        if s["hoja"].lower() not in hojas:
            raros.append(f"No está la hoja “{s['hoja']}”")
            continue
        filas = val[hojas[s["hoja"].lower()]].iter_rows(values_only=True)
        cab = [reglas.clave(x) for x in next(filas, ())]
        pos = [(c, cab.index(reglas.clave(c.titulo)) if reglas.clave(c.titulo) in cab else None) for c in s["campos"]]
        if k == "online":
            datos["cols_online"] = {c.id: p + 1 for c, p in pos if p is not None}
        for c, p in pos:
            if p is None and c.id not in PROPIAS:
                raros.append(f"{s['hoja']}: no encontré la columna “{c.titulo}”")
        for n, f in enumerate(filas, 2):
            d, sobra = {}, []
            for c, p in pos:
                v = f[p] if p is not None and p < len(f) else None
                d[c.id] = _dato(c, v)
                if d[c.id] is None and c.tipo in ("fecha", "numero") and re.search(r"\w\w", reglas.limpio(v)):
                    sobra.append(f"{c.titulo}: {reglas.limpio(v)[:200]}")       # no se pierde: va a "datos sin ubicar"
                    raros.append(f"{s['hoja']} fila {n}: {c.titulo} “{reglas.limpio(v)[:40]}”")
            if sobra:
                d["otros"] = "\n".join(([d["otros"]] if d.get("otros") else []) + sobra)
            # filas vacías o con solo “KG” / numeración suelta no son datos
            if any(d[c.id] is not None for c, _ in pos):
                d |= {"_fila": n, "_huecos": {c.id: p + 1 for c, p in pos if p is not None and vacia(f[p] if p < len(f) else None)}}
                datos[k].append(d)
    if ID in [reglas.limpio(x) for x in next(val[hojas[REP]].iter_rows(max_row=1, values_only=True), ())]:
        datos["del_programa"] = True
    return datos, raros


COLUMNAS_REP = ["Fecha de comprobante", "Secuencial", "Razón social", "SERIES YAMAHA", "ALERTAS", "OBSERVACIONES", "DIRECCIONES MULTIPLES",
                "DIRECCION", "CIUDAD", "TRANSPORTE", "GUIA", "PESO", "KG", "BULTOS", "Saldo", "VENDIDO HASTA LA FECHA"]
_HUECOS = {"fecha_guia": 0, "observaciones": 5, "direccion": 7, "ciudad": 8, "transporte": 9, "guia": 10, "peso": 11, "bultos": 13}


def guardar(base, quien, datos, raros, avance=lambda t, p: None):
    """Reemplaza todo por lo del Excel. Antes hace un respaldo; si algo falla, queda como estaba."""
    avance("Haciendo un respaldo antes de cambiar nada…", 92)
    if base.q("SELECT 1 FROM facturas LIMIT 1"):
        base.respaldar("antes-de-traer-excel", obligar=True)
    avance("Guardando…", 95)
    cuenta = {}
    with base.cambio() as con:
        for t in ("despachos", "facturas", *SECCIONES):
            con.execute(f"DELETE FROM {t}")
        ids = {d["secuencial"]: base.insertar(con, "facturas", d) for d in datos["facturas"]}
        con_linea = set()
        for d in datos["despachos"]:
            base.insertar(con, "despachos", d | {"factura_id": ids[d["secuencial"]]})
            con_linea.add(d["secuencial"])
        for s in ids.keys() - con_linea:
            base.insertar(con, "despachos", {"factura_id": ids[s]})
        for t in SECCIONES:
            for d in datos[t]:
                base.insertar(con, t, d)
        if datos.get("siempre_laar"):
            con.execute("INSERT OR REPLACE INTO ajustes VALUES('siempre_laar',?)", (json.dumps(datos["siempre_laar"]),))
        for t in ("facturas", *SECCIONES):
            cuenta[t] = len(datos[t])
        base._hist(con, quien, "facturas", 0, "importar", f"Excel: {cuenta['facturas']} facturas")
        base._reporte = None
    return {"cuenta": cuenta, "raros": raros[:200], "total_raros": len(raros)}


# ------------------------------------------------------------------ sacar Excel
ID = "ID JAT"          # la llevaban los Excel que escribía el programa hasta la v1.18.0
_COLOR = {reglas.LAAR: "D5DEEA", reglas.SERVI: "BFEBCD", reglas.TECNO: "BFD8FB", reglas.SOLO: "FFF6D6"}
_COLOR = {k: PatternFill("solid", fgColor=v) for k, v in _COLOR.items()}
_CAB = PatternFill("solid", fgColor="0B2545")


def _valor(v, tipo):
    if v is None or v == "":
        return None
    if tipo == "fecha":
        try:
            return dt.datetime.strptime(v, "%Y-%m-%d")
        except ValueError:
            return v
    return v


def _entero(v):
    return int(v) if v and re.fullmatch(r"[1-9]\d{0,14}", v) else v


_MALOS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def exportar(base, ruta):
    w = openpyxl.Workbook(write_only=True)

    def hoja(nombre, cab, anchos, filas):
        h = w.create_sheet(nombre)
        h.freeze_panes = "A2"
        for i, x in enumerate(anchos, 1):
            h.column_dimensions[get_column_letter(i)].width = x
        t = []
        for c in cab:
            k = WriteOnlyCell(h, c)
            k.font, k.fill, k.alignment = Font(bold=True, color="FFFFFF"), _CAB, Alignment(wrap_text=True, vertical="center")
            t.append(k)
        h.append(t)
        ajusta = Alignment(wrap_text=True, vertical="top")
        n = 1
        for f in filas:
            r = []
            for v in f:
                if isinstance(v, str):
                    v = _MALOS.sub("", v)[:32000]
                    if v[:1] == "=":          # lo escrito es texto, nunca una fórmula
                        k = WriteOnlyCell(h, v); k.data_type = "s"; r.append(k); continue
                    if v in _COLOR:
                        k = WriteOnlyCell(h, v); k.fill = _COLOR[v]; r.append(k); continue
                    if "\n" in v:
                        k = WriteOnlyCell(h, v); k.alignment = ajusta; r.append(k); continue
                elif isinstance(v, dt.datetime):
                    k = WriteOnlyCell(h, v); k.number_format = "dd/mm/yyyy"; r.append(k); continue
                r.append(v)
            h.append(r)
            n += 1
        h.auto_filter.ref = f"A1:{get_column_letter(len(cab))}{n}"

    hoja(FAC, [c.titulo for c in FACTURA], [12, 29, 14, 42, 16, 9, 12] + [12] * 7,
         ([int(f["no"]) if (f["no"] or "").isdigit() else f["no"]] + [_valor(f[c.id], c.tipo) for c in FACTURA[1:]]
          for f in base.q("SELECT * FROM facturas ORDER BY secuencial")))
    hoja(REP, COLUMNAS_REP,
         [13, 29, 40, 26, 42, 42, 50, 50, 18, 20, 26, 8, 5, 18, 11, 14],
         ([_valor(r["fecha_guia"], "fecha"), r["secuencial"], r["cliente"], reglas.series_excel(r), reglas.alertas_excel(r),
           r["observaciones"], reglas.lugares_excel(r), r["direccion_f"], r["ciudad_f"], r["transporte_f"], _entero(r["guia_f"]),
           r["peso_f"], "KG", _entero(r["bultos_f"]), r["saldo"], r["vendido"]]
          for r in sorted(base.reporte(), key=lambda r: (r["secuencial"], r["id"]))))
    for k, s in SECCIONES.items():
        hoja(s["hoja"], [c.titulo for c in s["campos"]], [max(12, (c.ancho or 120) // 8) for c in s["campos"]],
             ([_valor(f[c.id], c.tipo) for c in s["campos"]] for f in base.q(f"SELECT * FROM {k} ORDER BY id")))
    w.save(ruta)
