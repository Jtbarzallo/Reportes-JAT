"""Devolver mercadería a un cliente: guía del transporte, número de la guía Tecnodigi (GRM) y carta de constancia.

Lee el Excel DEVOLUCIONES CLIENTES; nunca escribe en él. Lo hecho aquí se guarda en la tabla devoluciones de la base, que ya tiene respaldo.
Los productos que un cliente mandó en la misma guía, el mismo día, son un solo envío.
"""
import base64, datetime as dt, hashlib, json, os, re, threading, time, warnings, zipfile

from . import crear_guia, etiqueta, fichas, lugar, reglas
from .datos import Invalido, ahora

DIAS = 120                                         # más viejas sin documento: ya se resolvieron de otra manera
COLUMNAS = {"fecha ingreso": "ingreso", "factura": "factura", "fecha factura": "fecha_factura", "no. identificacion": "ruc", "remite - cliente": "cliente", "guias transporte": "guia_ingreso", "codigo de barras": "codigo",
            "descripcion": "descripcion", "cantidad": "cantidad", "observaciones estado del producto": "estado", "revisado por": "revisado", "falla que reporta el cliente": "falla", "solucion sugerida": "solucion",
            "documento solucion": "documento", "bodega": "bodega"}
EXIGE = {"factura": "FACTURA", "cliente": "REMITE - CLIENTE", "descripcion": "DESCRIPCION", "solucion": "SOLUCION SUGERIDA"}
ENVIO = ("ingreso", "factura", "fecha_factura", "ruc", "cliente", "guia_ingreso")      # en casillas combinadas, solo la primera fila las trae
VUELVE = re.compile(r"\bCAMBIO\b|REEMPLAZO|(?:RETORNAR|DEVOLUCION|DEVOLVER) A(?:L)? CLIENTE")
NO_VUELVE = re.compile(r"\bNCC\b|ENVIAD[OA] DESDE|YA FUE REALIZADO|\bANULA")
GUIA = re.compile(r"(?<![A-Z0-9])LC\d{6,12}(?!\d)|(?<![\d-])7\d{8}(?![\d-])")
FINAL = "TECNODIGI realiza la reposición del artículo detallado por GARANTÍA."
FIJOS = {"cc": "ING. JOAQUIN ULLOA", "firma": "Juan Pablo Castillo", "cargo": "Jefe de Bodega"}


def _dia(v):
    return reglas.fecha(v) or ""


def _entero(v):
    """1.00 → 1; el código de barras puede venir como número."""
    t = reglas.limpio(v)
    return t.split(".")[0] if re.fullmatch(r"\d+\.0+", t) else t


def leer(ruta):
    """Filas del Excel, con los títulos como guía: si mueven una columna sigue sirviendo."""
    import openpyxl
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            w = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
        except PermissionError:
            raise Invalido("El Excel de devoluciones está ocupado. Intenta otra vez en un momento")
        except (OSError, KeyError, ValueError, zipfile.BadZipFile):
            raise Invalido("No pude abrir el Excel de devoluciones. Revisa que sea un .xlsx y que OneDrive lo haya bajado")
        try:
            for h in w.worksheets:
                filas, mapa, antes = [], None, {}
                for n, f in enumerate(h.iter_rows(max_col=40, values_only=True), 1):
                    if mapa is None:
                        m = {}
                        for i, x in enumerate(f):
                            c = COLUMNAS.get(reglas.busca(x))
                            if c:
                                m.setdefault(c, i)
                        if set(EXIGE) <= set(m):
                            mapa = m
                        elif n >= 10:
                            break
                        continue
                    d = {c: f[i] if i < len(f) else None for c, i in mapa.items()}
                    if not reglas.limpio(d["descripcion"]) and not reglas.limpio(d.get("codigo")):
                        antes = {}
                        continue
                    if not reglas.limpio(d["cliente"]) and not reglas.limpio(d["factura"]) and antes:
                        d |= {c: antes.get(c) for c in ENVIO if not reglas.limpio(d.get(c))}
                    antes = d
                    if not reglas.limpio(d["cliente"]):
                        continue
                    filas.append({"fila": n, "ingreso": _dia(d.get("ingreso")), "factura": reglas.clave(d["factura"]), "fecha_factura": _dia(d.get("fecha_factura")), "ruc": _entero(d.get("ruc")), "cliente": reglas.clave(d["cliente"]),
                                  "guia_ingreso": reglas.clave(d.get("guia_ingreso")), "codigo": _entero(d.get("codigo")), "descripcion": reglas.clave(d["descripcion"]), "cantidad": _entero(d.get("cantidad")) or "1",
                                  **{c: " ".join(reglas.limpio(d.get(c)).split()) for c in ("estado", "revisado", "falla", "solucion", "documento", "bodega")}})
                    filas[-1]["revisado"] = re.sub(r"\s+\d{4}-\d{1,2}-\d{1,2}.*$", "", filas[-1]["revisado"])
                if mapa:
                    return filas
        finally:
            w.close()
    raise Invalido("Ese Excel no es el de devoluciones: no encontré las columnas " + ", ".join(EXIGE.values()))


def juntar(filas):
    r = {}
    for f in filas:
        k = hashlib.sha1("|".join((f["cliente"], f["guia_ingreso"], f["ingreso"] or f["factura"])).encode()).hexdigest()[:16]
        r.setdefault(k, {"clave": k, "cliente": f["cliente"], "ingreso": f["ingreso"], "guia_ingreso": f["guia_ingreso"], "ruc": "", "items": []})
        r[k]["ruc"] = r[k]["ruc"] or f["ruc"]
        r[k]["items"].append(f)
    return r


def falta(f):
    """La solución dice que algo vuelve al cliente y todavía no hay guía de salida escrita."""
    s = reglas.busca(f["solucion"]).upper()
    return bool(VUELVE.search(s)) and not NO_VUELVE.search(s) and not GUIA.search((f["documento"] + " " + f["bodega"]).upper()) and not re.search(r"\b(?:REP|EGR|ING|DEV)-\d", f["documento"].upper())


def factura_plena(t):
    """FAC-001-101-000031325 y FAC-00-001-101-000031325 → FAC-000-001-101-000031325"""
    m = re.search(r"(\d{3})-(\d{3})-(\d{8,9})(?!\d)", t or "")
    return f"FAC-000-{m[1]}-{m[2]}-{int(m[3]):09d}" if m else ""


def buscar_excel(carpetas, segundos=4):
    fin, r = time.time() + segundos, []
    for c in carpetas:
        hondo = c.rstrip("\\/").count(os.sep)
        for d, sub, arch in os.walk(c):
            if time.time() > fin:
                break
            if d.count(os.sep) - hondo >= 5:
                sub.clear()
            sub[:] = [s for s in sub if not s.startswith((".", "$", "~"))]
            for a in arch:
                n = a.lower()
                if n.endswith(".xlsx") and "devoluc" in n and "client" in n and not a.startswith("~"):
                    try:
                        r.append((os.path.getmtime(os.path.join(d, a)), os.path.join(d, a)))
                    except OSError:
                        pass
    return [x for _, x in sorted(r, reverse=True)[:8]]


class Devoluciones:
    def __init__(self, base, datos):
        self.base, self.copia = base, os.path.join(datos, "devoluciones.xlsx")
        self.candado, self._visto, self._grupos = threading.Lock(), None, {}

    # ----------------------------------------------------------- el Excel
    @property
    def ruta(self):
        return self.base.ajuste("devoluciones_excel") or ""

    def elegir(self, ruta):
        leer(ruta)                                  # si no sirve, no se guarda
        self.base.poner_ajuste("devoluciones_excel", ruta)
        self._visto = None

    def subir(self, contenido):
        nuevo = self.copia + ".nuevo.xlsx"
        with open(nuevo, "wb") as f:
            f.write(contenido)
        try:
            leer(nuevo)
            os.replace(nuevo, self.copia)
        finally:
            if os.path.exists(nuevo):
                os.remove(nuevo)
        self.base.poner_ajuste("devoluciones_excel", self.copia)
        self._visto = None

    def grupos(self):
        r = self.ruta
        if not r:
            return {}
        with self.candado:
            try:
                s = os.stat(r)
            except OSError:
                raise Invalido("No encuentro el Excel de devoluciones. ¿Lo movieron o OneDrive está cerrado?")
            sello = (r, s.st_mtime_ns, s.st_size)
            if sello != self._visto:
                self._grupos, self._visto = juntar(leer(r)), sello
            return self._grupos

    # ----------------------------------------------------------- listas
    @staticmethod
    def _corto(g, fila=None, faltan=None):
        it = [x for x in g["items"] if falta(x)] if faltan else g["items"]
        return {"clave": g["clave"], "cliente": g["cliente"], "ingreso": g["ingreso"], "productos": [x["descripcion"] for x in it][:4], "cuantos": len(it),
                "facturas": sorted({x["factura"] for x in it if x["factura"]}), "soluciones": sorted({x["solucion"] for x in it if x["solucion"]}),
                "empezada": bool(fila and (fila["guia"] or fila["grm"] or fila["carta"])), "hecha": bool(fila and fila["hecha"])}

    def _hechas(self):
        return {f["clave"]: f for f in self.base.q("SELECT * FROM devoluciones")}

    def pendientes(self):
        g, h = self.grupos(), self._hechas()
        desde = (dt.date.today() - dt.timedelta(days=DIAS)).isoformat()
        sal = [self._corto(x, h.get(k), True) for k, x in g.items() if x["ingreso"] >= desde and not (h.get(k) or {}).get("hecha") and any(map(falta, x["items"]))]
        ya = {x["clave"] for x in sal}
        # una empezada no se pierde aunque en el Excel ya la hayan llenado o movido
        sal += [self._corto(g.get(k) or json.loads(f["datos"]), f) for k, f in h.items() if k not in ya and not f["hecha"] and (f["guia"] or f["grm"] or f["carta"])]
        return sorted(sal, key=lambda x: (not x["empezada"], x["ingreso"]), reverse=False)

    def buscar(self, texto, tope=12):
        p = reglas.busca(texto).split()
        if len("".join(p)) < 3:
            return []
        h, r = self._hechas(), []
        for k, g in self.grupos().items():
            t = reglas.busca(" ".join([g["cliente"], g["ruc"], g["guia_ingreso"], *(f"{x['factura']} {x['codigo']} {x['descripcion']} {x['documento']}" for x in g["items"])]))
            if all(x in t for x in p):
                r.append(self._corto(g, h.get(k)))
        return sorted(r, key=lambda x: x["ingreso"], reverse=True)[:tope]

    # ----------------------------------------------------------- una
    def fila(self, id):
        f = self.base.q("SELECT * FROM devoluciones WHERE id=?", int(id))
        if not f:
            raise Invalido("Esa devolución ya no existe")
        return f[0] | {"datos": json.loads(f[0]["datos"])}

    def abrir(self, quien, clave):
        g, f = self.grupos().get(clave), self.base.q("SELECT id, datos, guia, grm FROM devoluciones WHERE clave=?", clave)
        if not g and not f:
            raise Invalido("Esa devolución ya no está en el Excel")
        if not f:
            van = [x["fila"] for x in g["items"] if falta(x)] or [x["fila"] for x in g["items"]]
            d = g | {"items": [x | {"va": x["fila"] in van} for x in g["items"]]}
            with self.base.cambio() as con:
                con.execute("INSERT OR IGNORE INTO devoluciones(clave,cliente,datos,cuando,quien) VALUES(?,?,?,?,?)", (clave, g["cliente"], json.dumps(d, ensure_ascii=False), ahora(), quien))
            f = self.base.q("SELECT id FROM devoluciones WHERE clave=?", clave)
        elif g and not (f[0]["guia"] or f[0]["grm"]):          # todavía no sale nada: vale lo último que diga el Excel
            va = {(x["factura"], x["codigo"], x["descripcion"]): x["va"] for x in json.loads(f[0]["datos"])["items"]}
            d = g | {"items": [x | {"va": va.get((x["factura"], x["codigo"], x["descripcion"]), True)} for x in g["items"]]}
            d["destino"] = json.loads(f[0]["datos"]).get("destino")
            self._poner(f[0]["id"], datos=json.dumps(d, ensure_ascii=False))
        return f[0]["id"]

    def _poner(self, id, **c):
        with self.base.cambio() as con:
            con.execute(f"UPDATE devoluciones SET {','.join(k + '=?' for k in c)} WHERE id=?", (*c.values(), int(id)))

    def ficha(self, id, guias=None, lector=None):
        f = self.fila(id)
        d, van = f["datos"], [x for x in f["datos"]["items"] if x["va"]]
        fijos = FIJOS | self.base.ajuste("devoluciones_fijos", {})
        r = {k: f[k] for k in ("id", "clave", "cliente", "peso", "bultos", "transporte", "guia", "grm", "carta", "hecha")} | {"items": d["items"], "usado": d.get("destino"), "grm_fijos": self.base.ajuste("grm_fijos", {}), "ruc": d["ruc"], "ingreso": d["ingreso"], "guia_ingreso": d["guia_ingreso"],
             "etiqueta": self.etiqueta(f, documento(van), guias), "final": f["final"] or FINAL, "fijos": fijos, "documento": documento(van), "pdf": crear_guia.nombre_pdf(documento(van), f["cliente"]), "para_excel": para_excel(f)}
        r["destino"], plenas = self.destino(f["cliente"], d["ruc"], van, guias, lector), {}
        for x in van:
            if n := factura_plena(x["factura"]):
                plenas.setdefault(n, x["fecha_factura"] or "")
        leidas = {n: v for n in plenas if (v := fichas.ride(self.base, n))}
        r["valor"], r["sin_valor"] = fichas.valor(self.base, [x | {"plena": factura_plena(x["factura"])} for x in van])
        r["buscar"] = [{"sec": n, "fecha": c} for n, c in plenas.items() if n not in leidas]
        if tel := next((t for v in sorted(leidas.values(), key=lambda v: v["fecha"] or "", reverse=True) if (t := fichas.telefono_util(v["telefono"]))), ""):
            r["destino"]["celular_dudoso"] = None
            for c in [r["destino"]["vacio"], *(o["campos"] for o in r["destino"]["opciones"] if reglas.clave(o["campos"]["nombre"]) == reglas.clave(f["cliente"]))]:
                c["telefono"], c["celular"] = c["telefono"] or tel, tel
        return r

    def etiqueta(self, f, doc, guias):
        """La imagen de la etiqueta. Se saca una vez del PDF de OneDrive y queda guardada con la devolución."""
        if f["etiqueta"] or not f["guia"] or not guias:
            return f["etiqueta"] or ""
        r = guias.pdf(doc, f["guia"])
        try:
            i = etiqueta.de_pdf(open(r, "rb").read(), f["guia"])[0] if r else None
        except OSError:                             # OneDrive todavía no lo baja: se prueba la próxima vez
            i = None
        if i:
            self._poner(f["id"], etiqueta="data:image/png;base64," + base64.b64encode(i).decode())
        return "data:image/png;base64," + base64.b64encode(i).decode() if i else ""

    def poner_etiqueta(self, id, contenido):
        f, t, i = self.fila(id), etiqueta.imagen(contenido), contenido
        if not f["guia"]:
            raise Invalido("Primero guarda el número de la guía")
        if contenido[:5] == b"%PDF-":
            i, otra = etiqueta.de_pdf(contenido, f["guia"])
            if otra:
                raise Invalido(f"Ese PDF no es de la guía {f['guia']}")
            t = "png"
        if not t or not i:
            raise Invalido("No pude leer ese archivo. Elige el PDF de la guía o una foto de la etiqueta")
        if len(i) > 4_000_000:
            raise Invalido("Esa foto pesa demasiado")
        self._poner(id, etiqueta=f"data:image/{t};base64," + base64.b64encode(i).decode())

    def destino(self, cliente, ruc, van, guias, lector):
        """A dónde va: la dirección de su factura, comparada con el Excel y las guías anteriores, como en Hacer guías."""
        b, x = self.base, None
        for s in dict.fromkeys(factura_plena(i["factura"]) for i in van):
            if not s:
                continue
            l = b.q("SELECT d.id FROM despachos d JOIN facturas f ON f.id=d.factura_id WHERE f.secuencial=? ORDER BY d.id LIMIT 1", s)
            o = None if l else b.q("SELECT id FROM online WHERE serie=? LIMIT 1", s)
            x = lugar.elegir(b, guias, l[0]["id"], notas=False) if l and guias else lugar.online(b, lector, o[0]["id"]) if o and lector else None
            if x and (x["lugar"]["opciones"] or x["lugar"].get("factura")):
                break
        ops = []
        if x:
            ops = [{"direccion": o["direccion"], "ciudad": o["ciudad"], "origen": o["origen"], "campos": o["campos"]} for o in [*x["lugar"]["opciones"], x["lugar"].get("factura")] if o]
        if not ops:
            for c in crear_guia._filas_cliente(b, cliente):
                if c["direccion"]:
                    ops.append({"direccion": c["direccion"], "ciudad": c["ciudad"] or "", "origen": "De la ficha del cliente", "campos": crear_guia._cliente(c)})
        n = crear_guia.ruc_completo(ruc)
        for o in ops:
            o["campos"] = o["campos"] | {"nombre": o["campos"]["nombre"] or cliente, "ruc": o["campos"]["ruc"] or n}
        vacio, cel = crear_guia._cliente({"razon": cliente, "ruc": n}), {}
        if not ops or any(not o["campos"]["celular"] for o in ops):
            cel = lugar.celular(b, guias, cliente)
            for c in [vacio, *(o["campos"] for o in ops if reglas.clave(o["campos"]["nombre"]) == reglas.clave(cliente))]:
                if "bueno" in cel and not c["celular"]:
                    c["telefono"], c["celular"] = crear_guia.telefonos(cel["bueno"])
        return {"celular_dudoso": cel if "dudoso" in cel else None, "opciones": ops[:5], "vacio": vacio, "varias": len(ops) > 1 and bool(x and x["lugar"]["pregunta"])}

    def guardar(self, id, campos):
        f, c = self.fila(id), {}
        if "van" in campos:
            van = {int(x) for x in campos["van"]}
            if not van & {x["fila"] for x in f["datos"]["items"]}:
                raise Invalido("Deja marcado al menos un producto")
            if f["guia"] and van != {x["fila"] for x in f["datos"]["items"] if x["va"]}:
                raise Invalido("La guía ya está hecha con estos productos")
            c["datos"] = json.dumps(f["datos"] | {"items": [x | {"va": x["fila"] in van} for x in f["datos"]["items"]]}, ensure_ascii=False)
        if "grm" in campos:
            c["grm"] = grm(campos["grm"])
            if c["grm"] and (o := self.base.q("SELECT cliente FROM devoluciones WHERE grm=? AND id<>?", c["grm"], f["id"])):
                raise Invalido(f"{c['grm']} ya está en la devolución de {o[0]['cliente']}")
        if "guia" in campos:
            g = re.sub(r"\s", "", str(campos["guia"] or "")).upper()
            if g and not re.fullmatch(r"LC\d{7,9}|7\d{8}", g):
                raise Invalido("Revisa el número: Servientrega tiene 9 cifras y empieza con 7; LAAR empieza con LC")
            if g and g in re.findall(GUIA, f["datos"]["guia_ingreso"]):
                raise Invalido("Ese es el número de la guía con la que llegó. Escribe el de la guía nueva")
            if g and (o := self.repetida(g, f["id"])):
                raise Invalido(f"La guía {g} ya está en {o}")
            c["guia"] = g or None
            if g != (f["guia"] or ""):
                c["etiqueta"] = None
            if g:
                c["transporte"] = reglas.courier_de_guia(g) or f["transporte"]
        if "final" in campos:
            c["final"] = " ".join(str(campos["final"]).split())[:400] or None
        if "carta" in campos:
            c["carta"] = ahora()
        if "hecha" in campos:
            c["hecha"] = ahora() if campos["hecha"] else None
        if c:
            self._poner(id, **c)
        return c

    def aprender(self, transporte, x):
        """Lo que no cambia de una guía Tecnodigi a otra, según el transporte."""
        if transporte not in (reglas.SERVI, reglas.LAAR):
            raise Invalido("No sé de qué transporte es esa guía")
        t = lambda k, n: " ".join(str(x.get(k) or "").split())[:n]
        y = {"transportista": t("transportista", 150), "busca": t("busca", 60), "placa": t("placa", 20).upper(), "motivo": t("motivo", 200), "dias": int(x["dias"])}
        if not y["placa"] or not 0 <= y["dias"] <= 60:
            raise Invalido("Falta la placa o la fecha de fin")
        self.base.poner_ajuste("grm_fijos", self.base.ajuste("grm_fijos", {}) | {transporte: y})

    def repetida(self, g, id=0):
        r = self.base.q("SELECT f.secuencial s FROM despachos d JOIN facturas f ON f.id=d.factura_id WHERE d.guia=? UNION ALL SELECT serie FROM online WHERE guia=? UNION ALL SELECT 'la devolución de '||cliente FROM devoluciones WHERE guia=? AND id<>?", g, g, g, int(id))
        return r[0]["s"] if r else ""


def documento(van):
    """Como nombra Jorge estos PDF: DEVOLUCION DE MERCADERIA FAC-000-001-101-000031650"""
    s = list(dict.fromkeys(factura_plena(x["factura"]) or x["factura"] for x in van if re.search(r"\d", x["factura"])))
    return ("DEVOLUCION DE MERCADERIA " + " ".join([*s[:1], *("Y " + x.split("-")[-1].lstrip("0") for x in s[1:4])])).strip()


def grm(t):
    t = re.sub(r"\s", "", str(t or "")).upper()
    if not t:
        return None
    m = re.fullmatch(r"(?:GRM-?)?(?:000-)?(?:(\d{3})-(\d{3})-)?(\d{1,9})", t)
    if not m or not int(m[3]):
        raise Invalido("Revisa el número de la guía Tecnodigi. Ejemplo: GRM-000-001-101-000020309, o solo 20309")
    return f"GRM-000-{m[1] or '001'}-{m[2] or '101'}-{int(m[3]):09d}"


def para_excel(f):
    """El texto que Jorge escribe en DOCUMENTO SOLUCION."""
    if not f["guia"]:
        return ""
    return " ".join(x for x in ("CARTA DE CONSTANCIA", f["grm"], f"GUIA {f['transporte'] or 'SERVIENTREGA'}: {f['guia']}") if x)


# ------------------------------------------------------------ para crear_guia
def linea(base, id):
    f = base.q("SELECT * FROM devoluciones WHERE id=?", id)
    if not f:
        raise Invalido("Esa devolución ya no existe")
    f, d = f[0], json.loads(f[0]["datos"])
    return {"documento": documento([x for x in d["items"] if x["va"]]), "cliente": f["cliente"], "guia": f["guia"], "transporte": f["transporte"] or "", "peso": f["peso"], "bultos": f["bultos"], "direccion": "", "ciudad": "",
            "total": None, "extra": {"ruc": d["ruc"]}, "avisos": [], "observaciones": ""}


def preparada(base, id, x, peso, bultos, transporte):
    """Guarda a dónde se mandó de verdad: la carta tiene que decir lo mismo que la guía."""
    d = json.loads(base.q("SELECT datos FROM devoluciones WHERE id=?", id)[0]["datos"])
    d["destino"] = {k: x[k] for k in ("nombre", "ruc", "ciudad", "calle", "numero", "secundaria", "referencia", "telefono", "celular")}
    anotar(base, id, datos=json.dumps(d, ensure_ascii=False), peso=peso, bultos=bultos, transporte=transporte)


def anotar(base, id, **c):
    with base.cambio() as con:
        con.execute(f"UPDATE devoluciones SET {','.join(k + '=?' for k in c)} WHERE id=?", (*c.values(), id))
