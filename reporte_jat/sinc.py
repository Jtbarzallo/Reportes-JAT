"""El programa y el Excel en línea van juntos, y el Excel sigue siendo de Jorge: conserva fórmulas, colores, hojas y enlace.

  - Lo que se escribe o cambia en el Excel entra al programa. Si los dos cambian lo mismo, manda el Excel.
  - Del programa al Excel solo sale lo que falta: casillas vacías o en 0 del Reporte y de Ventas online, y las ventas online que no estén.
    Nunca se cambia una casilla que ya tiene un dato.
Borrar una fila en el Excel no la borra del programa. Si de golpe falta mucho, se detiene y pregunta.
"""
import contextlib, datetime as dt, glob, gzip, json, os, re, shutil, threading, time, zipfile

from . import excel, libro, reglas
from .datos import Invalido
from .guias import documentos, sin_numero
from .modulos import DESPACHO, FACTURA, SECCIONES

QUIEN = "Excel en línea"
QUIETO = 60          # segundos sin movimiento en el archivo antes de tocarlo
CADA = 300           # como mucho una escritura cada 5 minutos: si no, estorba a quien lo tiene abierto
COPIAS = 15          # copias del Excel, una por día
COLS = {"facturas": [c.id for c in FACTURA if c.id != "secuencial"], "despachos": [c.id for c in DESPACHO]} | {k: [c.id for c in s["campos"]] for k, s in SECCIONES.items()}
CLAVE = {"facturas": ("secuencial",), "despachos": ("secuencial",), "clientes": ("ruc", "razon"), "series": ("serie",), "online": ("serie",), "servicio": ("guia",)}


class Alto(Exception):
    pass


class Movido(Exception):
    pass


def _clave(t, d):
    return "|".join(reglas.clave(d.get(k)) for k in CLAVE[t])


class Sincronizador:
    def __init__(self, base, datos, docs):
        self.base, self.docs = base, docs
        self.archivo = os.path.join(datos, "excel_en_linea.json.gz")
        self.candado = threading.RLock()
        self.error, self.espera, self.escrito, self._firma, self._desde = "", "", 0, None, 0
        self.ve, self.retener, self._quedan = {}, set, False      # ve: lo que se ve en el Excel, {tabla: {id: (fila, {campo: valor})}}
        self.huecos, self._version = None, None          # huecos: {tabla: {id: (fila, {campo: columna})}}
        self.e = {}
        with contextlib.suppress(OSError, ValueError, EOFError):
            with gzip.open(self.archivo, "rt", encoding="utf-8") as f:
                self.e = json.load(f)
        if self.ruta and self.e and self.e.get("modo") != 2:             # hasta la v1.18.0 reemplazaba el Excel entero: se vuelve a conectar
            self.desconectar()

    @property
    def ruta(self):
        return self.base.ajuste("excel_linea")

    def _guardar(self):
        with gzip.open(self.archivo + ".tmp", "wt", encoding="utf-8", compresslevel=3) as f:
            json.dump(self.e, f, ensure_ascii=False)
        os.replace(self.archivo + ".tmp", self.archivo)

    @staticmethod
    def _sello(ruta):
        s = os.stat(ruta)
        return [s.st_mtime_ns, s.st_size]

    def estado(self):
        return {"ruta": self.ruta, "cuando": self.e.get("cuando", 0), "error": self.error, "espera": self.espera, "alto": self.e.get("alto", ""), "rechazadas": sum(v >= 3 for v in (self.e.get("puestas") or {}).values())}

    def _leer(self, ruta):
        try:
            return excel.leer(ruta)[0]
        except (KeyError, IndexError, ValueError, zipfile.BadZipFile):
            raise Invalido("No pude leer el Excel en línea. Puede que OneDrive lo esté bajando; vuelvo a intentar solo")

    def _copiar(self, ruta):
        """Una copia del Excel por día, antes de tocarlo."""
        d = os.path.join(self.docs, "Excel original")
        os.makedirs(d, exist_ok=True)
        c = os.path.join(d, f"{dt.date.today()} {os.path.basename(ruta)}")
        if not os.path.exists(c):
            shutil.copyfile(ruta, c)
            for v in sorted(glob.glob(os.path.join(glob.escape(d), "20??-??-?? *.xlsx")), key=os.path.basename)[:-COPIAS]:
                if re.match(r"\d{4}-\d\d-\d\d (?!\d{6} )", os.path.basename(v)):          # las guardadas al conectar no se borran
                    os.remove(v)

    # ------------------------------------------------------------ conectar
    def _revisar_actual(self, d):
        """Que no se conecte una copia vieja: se perderían de vista las facturas nuevas."""
        if d.get("del_programa"):
            raise Invalido("Ese Excel es una copia que hizo este programa, no el que llenan en línea. Elige el otro")
        num = lambda l: {int(s[-9:]) for s in l if re.fullmatch(r"FAC-000-001-101-\d{9}", s or "")}
        suyas, mias = num(f["secuencial"] for f in d["facturas"]), num(f["secuencial"] for f in self.base.q("SELECT secuencial FROM facturas"))
        faltan = mias - suyas
        if suyas and mias and (len(faltan) > 30 or max(mias) - max(suyas) > 30):
            raise Invalido(f"Ese Excel no es el actual: llega hasta la factura {max(suyas)} y el programa ya tiene la {max(mias)}. No cambié nada. Elige el que llenan todos los días")
        hueco = max(((b - a, a, b) for a, b in zip(sorted(suyas), sorted(suyas)[1:])), default=(0, 0, 0))
        if hueco[0] > 100:
            raise Invalido(f"A ese Excel le faltan las facturas de la {hueco[1] + 1} a la {hueco[2] - 1}. No es el actual. No cambié nada")

    def conectar(self, quien, ruta, avance=lambda t, p: None):
        """Se trae todo lo del Excel. En el Excel no se cambia nada al conectar."""
        with self.candado:
            sello = self._sello(ruta)
            datos, raros = excel.leer(ruta, avance)
            self._revisar_actual(datos)
            avance("Guardando una copia de tu Excel…", 90)
            d = os.path.join(self.docs, "Excel original")
            os.makedirs(d, exist_ok=True)
            copia = os.path.join(d, f"{dt.datetime.now():%Y-%m-%d %H%M%S} {os.path.basename(ruta)}")
            shutil.copyfile(ruta, copia)
            en = {f["secuencial"] for f in datos["facturas"]}
            solo = [(f, self.base.q("SELECT * FROM despachos WHERE factura_id=? ORDER BY id", f["id"])) for f in self.base.q("SELECT * FROM facturas") if f["secuencial"] not in en]
            r = excel.guardar(self.base, quien, datos, raros, avance)
            with self.base.cambio() as con:                  # lo que llegó de OneView y todavía no está en el Excel no se pierde
                for f, l in solo:
                    i = self.base.insertar(con, "facturas", f)
                    for x in l or [{}]:
                        self.base.insertar(con, "despachos", x | {"factura_id": i})
                self.base._reporte = None
            self.e = {"modo": 2, "conectado": time.time(), "puestas": {}}
            q, foto = self.base.q, {}
            ids = {f["secuencial"]: f["id"] for f in q("SELECT id, secuencial FROM facturas")}
            foto["facturas"] = [ids[f["secuencial"]] for f in datos["facturas"]]
            for t in ("despachos", *SECCIONES):
                foto[t] = [x["id"] for x in q(f"SELECT id FROM {t} ORDER BY id LIMIT ?", len(datos[t]))]
            self._recordar(datos, foto, sello)
            self.base.poner_ajuste("excel_linea", ruta)
            self.error = self.espera = ""
            return r | {"copia": copia}

    def desconectar(self):
        with self.candado:
            self.base.poner_ajuste("excel_linea", None)
            self.e, self.error, self.espera, self.huecos = {}, "", "", None
            with contextlib.suppress(OSError):
                os.remove(self.archivo)

    def _recordar(self, datos, ids, sello):
        """La foto de cómo está el Excel (para saber qué cambia después) y las casillas que se ven vacías."""
        self.e["foto"] = {t: [[i, d["_fila"] if "_fila" in d else n, _clave(t, d), [d.get(c) for c in COLS[t]]] for n, (i, d) in enumerate(zip(ids[t], datos[t]))] for t in COLS}
        self.huecos = {t: {i: (d["_fila"], d["_huecos"]) for i, d in zip(ids[t], datos[t]) if i} for t in ("despachos", "online")}
        self.ve = {t: {i: (d["_fila"], d.get("_ve") or d) for i, d in zip(ids[t], datos[t]) if i} for t in ("despachos", "online")}
        self._cols, self._cols_rep = datos["cols_online"], datos["cols_rep"]
        self._ultima = max((d["_fila"] for d in datos["online"]), default=1)
        self._docs = {k for d in datos["online"] for k in documentos(d["serie"] or "")} | {reglas.clave(d["serie"]) for d in datos["online"]}
        for k, v in list(self.e["puestas"].items()):         # llegó al Excel: si después alguien la borra, se respeta
            t, i, c = k.split(":")
            if v > 0 and int(i) in self.huecos[t] and c not in self.huecos[t][int(i)][1]:
                self.e["puestas"][k] = -1
        self.e.update(sello=sello, cuando=time.time())
        self._guardar()

    # ------------------------------------------------------ Excel → programa
    def _entrar(self, ruta, sello):
        datos, b = self._leer(ruta), self.base
        foto, ids, cambios, nuevas = self.e.get("foto") or {}, {}, [], []
        faltan = vacias = 0
        for t, cols in COLS.items():
            antes = {}
            for f in foto.get(t, []):
                antes.setdefault((f[2], json.dumps(f[3])), []).append(f)
            ids[t], sueltas = [None] * len(datos[t]), []
            for n, d in enumerate(datos[t]):                  # filas iguales a la última vez, aunque hayan ordenado la hoja
                l = antes.get((_clave(t, d), json.dumps([d.get(c) for c in cols])))
                if l:
                    ids[t][n] = l.pop(0)[0]
                else:
                    sueltas.append(n)
            quedan = [f for l in antes.values() for f in l]
            por_clave, por_fila = {}, {f[1]: f for f in quedan}
            for f in quedan:
                por_clave.setdefault(f[2], []).append(f)
            usadas, resto = set(), []
            for n in sueltas:                                 # filas cambiadas: primero por su número o nombre, después por su lugar
                f = next((f for f in por_clave.get(_clave(t, datos[t][n]), []) if id(f) not in usadas), None)
                resto.append(n) if f is None else (usadas.add(id(f)), self._comparar(t, f, datos[t][n], cambios, ids[t], n))
            for n in resto:
                f = por_fila.get(datos[t][n].get("_fila")) if t in SECCIONES else None
                if f is not None and id(f) not in usadas:
                    usadas.add(id(f)); self._comparar(t, f, datos[t][n], cambios, ids[t], n)
                else:
                    nuevas.append((t, n, datos[t][n]))
            faltan += sum(id(f) not in usadas for f in quedan)
        vacias = sum(x[3] is None for x in cambios)
        if not self.e.get("aceptar") and (vacias > 100 or faltan > 50 or len(cambios) > 3000):
            raise Alto(f"En el Excel en línea faltan {faltan} filas, hay {vacias} datos borrados y {len(cambios)} cambios de golpe. No toqué nada")
        if len(cambios) + len(nuevas) > 30:
            b.respaldar("antes-de-unir-el-excel", obligar=True)
        with b.cambio():
            for t, i, c, v in cambios:
                self._cambiar(t, i, c, v)
            for t, n, d in nuevas:
                ids[t][n] = self._nueva(t, d, set(filter(None, ids[t])))
            for f in b.q("SELECT id FROM facturas WHERE id NOT IN (SELECT factura_id FROM despachos)"):
                b.crear(QUIEN, "despachos", {"factura_id": f["id"]})
        self.e.pop("aceptar", None)
        self._recordar(datos, ids, sello)
        return len(cambios) + len(nuevas)

    @staticmethod
    def _comparar(t, f, d, cambios, ids, n):
        ids[n] = f[0]
        if f[0]:
            for c, v in zip(COLS[t], f[3]):
                x = d.get(c)
                if x != v and not (t != "facturas" and excel.vacia(x) and excel.vacia(v)):          # de vacía a 0 no es un cambio
                    cambios.append((t, f[0], c, x))

    def _cambiar(self, t, i, c, v):
        try:
            self.base.cambiar(QUIEN, t, i, c, v)
        except Invalido as e:                                 # nada se descarta en silencio: queda en el historial
            with self.base.cambio() as con:
                self.base._hist(con, QUIEN, t, i, "choque", str(e)[:200], c, v, None)

    def _nueva(self, t, d, ocupados):
        """Una fila nueva del Excel. Si el programa ya la tenía (llegó de OneView), es la misma."""
        b, k = self.base, _clave(t, d)
        if t == "facturas":
            l = b.q("SELECT * FROM facturas WHERE secuencial=?", d["secuencial"])
        elif t == "despachos":
            l = b.q("SELECT d.* FROM despachos d JOIN facturas f ON f.id=d.factura_id WHERE f.secuencial=? ORDER BY d.id", d["secuencial"])
        elif t == "online":
            doc = set(documentos(d["serie"] or ""))
            l = [f for f in b.q("SELECT * FROM online WHERE serie IS NOT NULL") if _clave(t, f) == k or doc and doc == set(documentos(f["serie"]))] if d["serie"] else []
        elif t == "servicio" or not k.strip("|"):
            l = []
        else:
            l = [f for f in b.q(f"SELECT * FROM {t} WHERE {CLAVE[t][-1]}=?", d[CLAVE[t][-1]]) if _clave(t, f) == k and (t != "clientes" or reglas.clave(f["direccion"]) == reglas.clave(d["direccion"]))]
        f = next((f for f in l if f["id"] not in ocupados), None)
        if f:
            for c in COLS[t]:
                if d.get(c) is not None and d[c] != f[c] and (excel.vacia(f[c]) or not excel.vacia(d[c])) and (t != "facturas" or f[c] is None):
                    self._cambiar(t, f["id"], c, d[c])
            return f["id"]
        try:
            if t == "despachos":
                d = d | {"factura_id": b.q("SELECT id FROM facturas WHERE secuencial=?", d["secuencial"])[0]["id"]}
            return b.crear(QUIEN, t, d, exigir=False)
        except Invalido as e:
            with b.cambio() as con:
                b._hist(con, QUIEN, t, 0, "choque", f"Fila {d.get('_fila', '')} ({e})"[:200], None, " | ".join(str(d[c]) for c in COLS[t] if d.get(c) is not None))

    # ------------------------------------------------------ programa → Excel
    def obligar(self, t, i, campos):
        """La persona pidió corregir estas casillas aunque en el Excel ya tengan un dato."""
        with self.candado:
            if self.ruta:
                self.e.setdefault("obligar", {}).update({f"{t}:{i}:{c}": 0 for c in campos})
                self._version = None
                self._guardar()

    def _por_poner(self):
        """Casillas vacías del Excel para las que el programa ya tiene el dato: {(hoja, fila, columna): (valor, marca)}"""
        r, puestas, espera = {}, self.e["puestas"], self.retener()        # espera: lo de WhatsApp que la guía todavía puede corregir
        self._quedan = bool(espera)
        reporte = {x["id"]: x for x in self.base.reporte()}
        desde = (dt.date.today() - dt.timedelta(days=60)).isoformat()
        for t, hoja in (("despachos", excel.REP), ("online", SECCIONES["online"]["hoja"])):
            filas = reporte if t == "despachos" else {x["id"]: x for x in self.base.q("SELECT * FROM online")}
            tipo = {c.id: c.tipo for c in (DESPACHO if t == "despachos" else SECCIONES["online"]["campos"])}
            for i, (n, huecos) in self.huecos[t].items():
                x = filas.get(i)
                if not x or t == "despachos" and (x["anulada"] or (x["fecha"] or x["fecha_guia"] or "") < desde):
                    continue
                for c, col in huecos.items():
                    k = f"{t}:{i}:{c}"
                    if (t, i, c) in espera or t == "despachos" and c != "observaciones" and reglas.es_solo_documento(x["observaciones"]):
                        continue
                    if c in ("otros", "alertas", "vendido", "segmento", "serie") or excel.vacia(x[c]) or c == "guia" and sin_numero(x[c]) or not 0 <= puestas.get(k, 0) < 3:
                        continue
                    if c == "transporte" and t == "despachos" and not reglas.courier_de_guia(x["guia"]):
                        continue
                    r[hoja, n, col] = (self._valor(x[c], tipo[c], c), k)
            for k, veces in list(self.e.get("obligar", {}).items()):
                t_, i, c = k.split(":")
                if t_ != t:
                    continue
                x, (n, v), col = filas.get(int(i)), self.ve[t].get(int(i)) or (0, {}), (self._cols_rep if t == "despachos" else self._cols).get(c)
                if not x or not n or not col or excel.vacia(x[c]) or veces >= 3 or reglas.clave(v.get(c)) == reglas.clave(x[c]) or tipo[c] == "numero" and reglas.numero(v.get(c)) == x[c]:
                    del self.e["obligar"][k]
                else:
                    r[hoja, n, col] = (self._valor(x[c], tipo[c], c), k)
        # ventas online que el programa tiene y la hoja no
        n = self._ultima
        nuevas = self.base.q("SELECT * FROM online WHERE serie LIKE '%FAC%' AND cliente IS NOT NULL AND fecha>=? ORDER BY fecha, id", (dt.date.fromtimestamp(self.e["conectado"]) - dt.timedelta(days=15)).isoformat())
        cols = self._cols
        for x in nuevas:
            doc, k = documentos(x["serie"]), f"online:{x['id']}:nueva"
            if x["id"] in self.huecos["online"] or not doc or set(doc) & self._docs or reglas.clave(x["serie"]) in self._docs or not 0 <= puestas.get(k, 0) < 3:
                continue
            n += 1
            for c in SECCIONES["online"]["campos"]:
                if c.id in cols and x[c.id] not in (None, "") and ("online", x["id"], c.id) not in espera:
                    r[SECCIONES["online"]["hoja"], n, cols[c.id]] = (self._valor(x[c.id], c.tipo, c.id), k)
        return r

    @staticmethod
    def _valor(v, tipo, c):
        if tipo == "fecha":
            return (dt.date.fromisoformat(v) - dt.date(1899, 12, 30)).days       # como guarda Excel las fechas
        return int(v) if c == "guia" and re.fullmatch(r"[1-9]\d{4,14}", str(v)) else v

    def _escribir(self, ruta, poner):
        sello = self._sello(ruta)
        if sello != self.e["sello"]:
            raise Movido
        nombre = {h.strip().lower(): h for h in libro.hojas(ruta)}
        cambios = {}
        for (h, f, c), (v, _) in poner.items():
            cambios.setdefault(nombre[h.lower()], {})[f, c] = v
        datos, _ = libro.poner(ruta, cambios)
        self._copiar(ruta)
        resguardo = os.path.join(self.docs, "Excel original", "~por escribir.xlsx")
        with open(resguardo, "wb") as f:
            f.write(datos)
        with open(ruta, "r+b") as f:                          # por dentro del mismo archivo: el enlace no cambia
            if self._sello(ruta) != sello:
                raise Movido
            self.e["escribiendo"] = True
            for k in {k for _, k in poner.values()}:
                d = self.e["obligar"] if k in self.e.get("obligar", {}) else self.e["puestas"]
                d[k] = d.get(k, 0) + 1
            self._guardar()
            f.write(datos); f.truncate(); f.flush(); os.fsync(f.fileno())
        os.remove(resguardo)
        self.escrito = self.e["escrito"] = time.time()
        self.e["escribiendo"] = False
        self._firma, self._desde = self._sello(ruta), 0
        self._guardar()

    def _terminar(self, ruta):
        """Se apagó la PC a media escritura: se pone lo que iba, completo."""
        r = os.path.join(self.docs, "Excel original", "~por escribir.xlsx")
        if self.e.get("escribiendo"):
            if os.path.exists(r) and zipfile.is_zipfile(r) and not zipfile.is_zipfile(ruta):
                shutil.copyfile(r, ruta)
            self.e["escribiendo"] = False
            self._guardar()

    def _otra_copia(self, ruta):
        """Si alguien lo tenía abierto, OneDrive a veces no acepta lo escrito y crea otra copia con el nombre de la PC. Entonces no se insiste."""
        base, ext = os.path.splitext(ruta)
        pc = os.environ.get("COMPUTERNAME", "")
        return bool(pc and self.e.get("escrito")) and any(os.path.getmtime(c) > self.e["escrito"] - 5 for c in glob.glob(glob.escape(f"{base}-{pc}") + "*" + ext))

    # --------------------------------------------------------------- ciclo
    def _probar(self, f):
        """Hace f y convierte lo que salga mal en un aviso claro."""
        try:
            r = f()
            self.error = ""
            return r
        except Alto as e:
            self.e["alto"] = self.error = str(e)
            self._guardar()
        except Invalido as e:
            self.error = str(e)
        except libro.NoSePuede:
            self.error = "No pude escribir en el Excel sin riesgo. No cambié nada"
        except FileNotFoundError:
            self.error = "No encuentro el Excel en línea. ¿Lo movieron o le cambiaron el nombre?"
        except PermissionError:
            self.error = "El Excel está abierto en esta computadora. Ciérralo y sigo solo"
        except Movido:
            self.espera = "Alguien acaba de escribir en el Excel. Sigo en un momento"
        except OSError:
            self.error = "No pude usar la carpeta de OneDrive. Sigo intentando"
        return False

    def _al_dia(self, ruta):
        """Trae lo nuevo del Excel si cambió."""
        self._terminar(ruta)
        sello = self._sello(ruta)
        if sello == self.e.get("sello") and self.huecos is not None:
            return 0
        n = self._entrar(ruta, sello)
        self._version = None
        return n + 1

    def leer(self):
        """Trae ya lo nuevo del Excel, sin escribir en él. Devuelve el problema, o vacío si el programa quedó al día."""
        with self.candado:
            if not self.ruta or self.e.get("alto"):
                return self.e.get("alto", "")
            self._probar(lambda: self._al_dia(self.ruta))
            return self.error

    def ciclo(self, ya=False):
        """Se llama a cada rato. Devuelve True si hubo movimiento."""
        with self.candado:
            ruta = self.ruta
            if not ruta or self.e.get("alto"):
                return False

            def hacer():
                sello = self._sello(ruta)
                if sello != self._firma:
                    self._firma, self._desde = sello, time.time()
                quieto = ya or time.time() - self._desde >= QUIETO
                if (sello != self.e.get("sello") or self.huecos is None) and not quieto:
                    return False
                n = self._al_dia(ruta)
                if self._version == self.base.version:
                    return bool(n)
                poner = self._por_poner()
                if not poner:
                    self._version, self.espera = None if self._quedan else self.base.version, ""
                    return bool(n)
                if self._otra_copia(ruta):
                    raise Invalido(f"Hay {len(poner)} datos por poner en el Excel, pero OneDrive no los aceptó porque estaba abierto e hizo otra copia. Cierra la pestaña del Excel en línea y borra la copia que dice “{os.environ.get('COMPUTERNAME')}”")
                if not ya and (not quieto or time.time() - self.escrito < CADA):
                    self.espera = f"Faltan {len(poner)} datos por poner en el Excel. Espero a que nadie esté escribiendo"
                    return bool(n)
                self._escribir(ruta, poner)
                self.espera = ""
                self._al_dia(ruta)
                return True
            return self._probar(hacer)

    def resolver(self, usar_excel):
        with self.candado:
            if not self.e.get("alto"):
                return
            self.e["alto"] = ""
            self.base.respaldar("antes-de-unir-el-excel", obligar=True)
            if usar_excel:
                self.e["aceptar"] = True
                self._probar(lambda: self._al_dia(self.ruta))
            else:                                             # se queda lo del programa: desde aquí solo cuenta lo que cambie después
                sello, datos = self._sello(self.ruta), self._leer(self.ruta)
                ids = {t: [] for t in COLS}
                for t in COLS:
                    hay = {}
                    for f in self.e["foto"][t]:
                        hay.setdefault(f[2], []).append(f[0])
                    ids[t] = [(hay.get(_clave(t, d)) or [None]).pop(0) if hay.get(_clave(t, d)) else None for d in datos[t]]
                self.e["puestas"] = {}
                self._recordar(datos, ids, sello)


def buscar_excel(carpetas, segundos=4):
    """Archivos que parecen el reporte dentro de OneDrive, el más nuevo primero: [(cuándo, ruta)]"""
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
                if a.lower().endswith(".xlsx") and "reporte" in a.lower() and "factura" in a.lower() and not a.startswith("~"):
                    with contextlib.suppress(OSError):
                        r.append((os.path.getmtime(os.path.join(d, a)), os.path.join(d, a)))
    return sorted(r, reverse=True)[:8]
