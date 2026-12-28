"""Doble vía entre el programa y el Excel compartido en OneDrive, conservando el mismo enlace.

Cómo no se pierde nada: se guarda una foto de lo último que quedó igual en los dos lados.
  - Cambió solo en el Excel        → entra al programa.
  - Cambió solo en el programa     → sale al Excel.
  - Cambió en los dos, distinto    → queda lo del programa y lo del Excel se anota en el historial.
Borrar una fila en el Excel no la borra del programa. Si de golpe falta mucho, se detiene y pregunta.
"""
import contextlib, datetime as dt, glob, gzip, json, os, shutil, tempfile, threading, time

import openpyxl

from . import excel, reglas
from .datos import Conflicto, Invalido, valor
from .modulos import DESPACHO, FACTURA, SECCIONES, TABLAS

QUIEN = "Excel en línea"
QUIETO = 60          # segundos sin movimiento en el archivo antes de tocarlo
CADA = 60            # como mucho una escritura por minuto
_D = {c.id: c for c in DESPACHO}
_CLI = next(c for c in FACTURA if c.id == "cliente")
REPORTE = [("Fecha de comprobante", _D["fecha_guia"]), ("Razón social", _CLI), ("OBSERVACIONES", _D["observaciones"]), ("DIRECCION", _D["direccion"]),
           ("CIUDAD", _D["ciudad"]), ("TRANSPORTE", _D["transporte"]), ("GUIA", _D["guia"]), ("PESO", _D["peso"]), ("BULTOS", _D["bultos"]),
           ("VENDIDO HASTA LA FECHA", _D["vendido"])]
HOJAS = {"facturas": (excel.FAC, [(c.titulo, c) for c in FACTURA if c.id != "secuencial"]), "despachos": (excel.REP, REPORTE)} | \
        {k: (s["hoja"], [(c.titulo, c) for c in s["campos"]]) for k, s in SECCIONES.items()}


def _leer_celda(c, v):
    """Valor limpio; si hay algo escrito que no se entiende devuelve ["?", texto] para no confundirlo con vacío."""
    d = excel._dato(c, v)
    if d is None and reglas.limpio(v):
        return ["?", reglas.limpio(v)[:200]]
    return round(d, 4) if isinstance(d, float) else d


COLS = {t: [c.id for _, c in cols] for t, (_, cols) in HOJAS.items()}


def leer_hojas(ruta, antes=None):
    """{tabla: [(número de fila, id, secuencial, [valores])]}"""
    try:
        w = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    except PermissionError:
        raise
    except Exception:
        raise Invalido("No pude leer el Excel en línea. Puede que OneDrive lo esté bajando; vuelvo a intentar solo")
    try:
        hojas, r = {reglas.clave(h): h for h in w.sheetnames}, {}
        for t, (h, cols) in HOJAS.items():
            if reglas.clave(h) not in hojas:
                raise Invalido(f"En el Excel en línea falta la hoja “{h}”. Alguien la borró o le cambió el nombre")
            filas = w[hojas[reglas.clave(h)]].iter_rows(values_only=True)
            cab = [reglas.clave(x) for x in next(filas, ())]
            # columna que el programa tiene y el Excel aún no, porque se escribió con una versión anterior
            nueva = {c.id for _, c in cols} - set((antes or COLS)[t])
            falta = [x for x, c in cols if reglas.clave(x) not in cab and c.id not in nueva] + ([excel.ID] if excel.ID not in cab else [])
            if t in ("facturas", "despachos") and "SECUENCIAL" not in cab:
                falta.append("Secuencial")
            if falta:
                raise Invalido(f"En la hoja “{h}” falta la columna “{falta[0]}”. Alguien la borró o le cambió el título")
            pos, pid = [(c, cab.index(reglas.clave(x)) if reglas.clave(x) in cab else None) for x, c in cols], cab.index(excel.ID)
            ps = cab.index("SECUENCIAL") if t in ("facturas", "despachos") else None
            lista, vistos = [], set()
            for n, f in enumerate(filas, 2):
                g = lambda p: f[p] if p is not None and p < len(f) else None
                vals = [_leer_celda(c, g(p)) for c, p in pos]
                i, sec = reglas.numero(g(pid)), " ".join(reglas.limpio(g(ps)).upper().split())
                i = int(i) if i and i == int(i) else None
                if i in vistos:               # fila copiada y pegada: la copia es una fila nueva
                    i = None
                if i is None and all(v is None for v in vals) and not sec:
                    continue
                if i:
                    vistos.add(i)
                lista.append((n, i, sec, vals))
            r[t] = lista
        return r
    finally:
        w.close()


class Sincronizador:
    def __init__(self, base, datos, docs):
        self.base, self.docs = base, docs
        self.archivo = os.path.join(datos, "excel_en_linea.json.gz")
        self.candado = threading.RLock()
        self.error, self.espera, self.escrito, self._firma, self._desde = "", "", 0, None, 0
        self.version = self._leido = None
        self.e = {}
        with contextlib.suppress(OSError, ValueError, EOFError):
            with gzip.open(self.archivo, "rt", encoding="utf-8") as f:
                self.e = json.load(f)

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
        return {"ruta": self.ruta, "cuando": self.e.get("cuando", 0), "error": self.error, "espera": self.espera,
                "alto": self.e.get("alto", ""), "ultimo": self.e.get("ultimo", "")}

    # ------------------------------------------------------------ conectar
    def conectar(self, quien, ruta, avance=lambda t, p: None):
        """El Excel manda el primer día: se copia el original, se trae todo y desde ahí van juntos."""
        with self.candado:
            avance("Guardando una copia de tu Excel original…", 2)
            d = os.path.join(self.docs, "Excel original")
            os.makedirs(d, exist_ok=True)
            copia = os.path.join(d, f"{dt.datetime.now():%Y-%m-%d %H%M%S} {os.path.basename(ruta)}")
            shutil.copyfile(ruta, copia)
            sello = self._sello(ruta)
            datos, raros = excel.leer(copia, avance)
            r = excel.guardar(self.base, quien, datos, raros, avance)
            avance("Conectando con el enlace…", 97)
            self.e = {"conectado": time.time(), "copias": {}}
            self._escribir(ruta, sello)
            self.base.poner_ajuste("excel_linea", ruta)
            self.version = self.base.version
            self.error = self.espera = ""
            return r | {"copia": copia}

    def desconectar(self):
        with self.candado:
            self.base.poner_ajuste("excel_linea", None)
            self.e, self.error, self.espera = {}, "", ""
            with contextlib.suppress(OSError):
                os.remove(self.archivo)

    # --------------------------------------------------------------- ciclo
    def ciclo(self, ya=False):
        """Se llama a cada rato. Devuelve True si hubo movimiento."""
        with self.candado:
            ruta = self.ruta
            if not ruta or (self.e.get("alto") and not ya):
                return False
            try:
                sello = self._sello(ruta)
                if sello != self._firma:
                    self._firma, self._desde = sello, time.time()
                cambio = sello != self.e.get("sello")
                sale = self.version != self.base.version
                copias = self._copias(ruta)
                if self.e.get("escribiendo"):          # se apagó la PC a media escritura: se escribe de nuevo
                    self._escribir(ruta, sello)
                    return True
                if not (cambio or sale or copias):
                    self.espera = ""
                    return False
                if not ya and (time.time() - self._desde < QUIETO or time.time() - self.escrito < CADA):
                    self.espera = "Hay cambios. Espero un minuto sin movimiento para no estorbar a quien esté escribiendo"
                    return False
                viejas = self.e.get("cols") or COLS
                if viejas != COLS:
                    self._adaptar(viejas)
                    self.version = None
                hechos = 0
                if cambio:
                    prev = self.e.get("prev") if time.time() - self.e.get("cuando", 0) < 600 else None
                    hechos += self._entrar(leer_hojas(ruta, viejas), prev)
                for c, firma in copias:
                    with contextlib.suppress(Invalido):     # una copia de otra cosa no es asunto nuestro
                        hechos += self._entrar(leer_hojas(c, viejas), self.e.get("prev") or {}, copia=True)
                    self.e["copias"][os.path.basename(c)] = firma
                if hechos or self.version != self.base.version:
                    self._escribir(ruta, sello)
                else:
                    self.e["sello"] = sello
                    self._guardar()
                self.error = self.espera = ""
                return True
            except Alto as e:
                self.e["alto"] = str(e)
                self._guardar()
            except Invalido as e:
                self.error = str(e)
            except FileNotFoundError:
                self.error = "No encuentro el Excel en línea. ¿Lo movieron o le cambiaron el nombre?"
            except PermissionError:
                self.error = "El Excel está abierto en esta computadora. Ciérralo y sigo solo"
            except Movido:
                self.espera = "Alguien acaba de escribir en el Excel. Sigo en un momento"
            except OSError:
                self.error = "No pude usar la carpeta de OneDrive. Sigo intentando"
            return False

    def leer(self):
        """Trae ya lo nuevo del Excel, sin esperar el minuto de calma y sin escribir en él: eso lo hace ciclo() después.
        Devuelve el problema, o vacío si el programa quedó al día."""
        with self.candado:
            ruta = self.ruta
            if not ruta or self.e.get("alto"):
                return self.e.get("alto", "")
            try:
                sello = self._sello(ruta)
                if sello not in (self.e.get("sello"), self._leido) and not self.e.get("escribiendo") and (self.e.get("cols") or COLS) == COLS:
                    self._entrar(leer_hojas(ruta), self.e.get("prev") if time.time() - self.e.get("cuando", 0) < 600 else None)
                    self._leido = sello
                return ""
            except Alto as e:
                self.e["alto"] = str(e)
                self._guardar()
                return str(e)
            except Invalido as e:
                return str(e)
            except FileNotFoundError:
                return "No encuentro el Excel en línea. ¿Lo movieron o le cambiaron el nombre?"
            except OSError:
                return "No pude leer el Excel en línea. Si está abierto en esta computadora, ciérralo"

    def _adaptar(self, viejas):
        """La foto se reordena a las columnas de esta versión."""
        for k in ("foto", "prev"):
            for t, filas in (self.e.get(k) or {}).items():
                de = {c: i for i, c in enumerate(viejas.get(t, []))}
                for i, v in filas.items():
                    filas[i] = [v[de[c]] if c in de else None for c in COLS[t]]

    def _copias(self, ruta):
        """Si dos guardan a la vez, OneDrive crea otra copia con el nombre de la PC: también se lee."""
        base, ext = os.path.splitext(ruta)
        r = []
        for c in glob.glob(glob.escape(base) + "-*" + ext):
            s = self._sello(c)
            if s[0] / 1e9 > self.e.get("conectado", 0) and self.e.setdefault("copias", {}).get(os.path.basename(c)) != s and time.time() - s[0] / 1e9 > 20:
                r.append((c, s))
        return r

    # ------------------------------------------------------ Excel → programa
    def _actual(self, t):
        """Lo que el programa mostraría hoy en el Excel: {id: {columna: valor}}"""
        cols = HOJAS[t][1]
        if t == "despachos":
            f = {"direccion": "direccion_f", "ciudad": "ciudad_f", "transporte": "transporte_f", "guia": "guia_f", "peso": "peso_f", "bultos": "bultos_f"}
            return {r["id"]: ([_leer_celda(c, r[f.get(c.id, c.id)]) for _, c in cols], r) for r in self.base.reporte()}
        return {r["id"]: ([_leer_celda(c, r[c.id]) for _, c in cols], r) for r in self.base.q(f"SELECT * FROM {t}")}

    def _entrar(self, hojas, prev, copia=False):
        foto, b = self.e.get("foto") or {}, self.base
        cambios, nuevas = [], []
        vacias = faltan = 0
        for t, (nombre, cols) in HOJAS.items():
            act, vieja, ant = self._actual(t), foto.get(t, {}), (prev or {}).get(t, {})
            for n, i, sec, vals in hojas[t]:
                if i is None:
                    nuevas.append((t, n, sec, vals))
                    continue
                v0 = vieja.get(str(i))
                if i not in act:
                    if v0 is None and not copia:       # un número de fila inventado: se trata como fila nueva
                        nuevas.append((t, n, sec, vals))
                    continue                            # la borraron en el programa: desaparece del Excel
                hoy, fila = act[i]
                for k, (_, c) in enumerate(cols):
                    x = vals[k]
                    if x == hoy[k]:
                        continue
                    if v0 is None:                      # sin foto: solo se llena lo que falta en el programa
                        if hoy[k] is None:
                            cambios.append((t, i, fila, c, x, hoy[k], False))
                        continue
                    if x == v0[k]:
                        continue
                    if prev is not None and str(i) in ant and x == ant[str(i)][k]:
                        # parece una versión atrasada del archivo: manda el programa, y queda anotado
                        if not copia:
                            cambios.append((t, i, fila, c, x, hoy[k], True))
                        continue
                    vacias += x is None
                    cambios.append((t, i, fila, c, x, hoy[k], hoy[k] != v0[k]))
            faltan += len(vieja.keys() & {str(i) for i in act}) - len(vieja.keys() & {str(x[1]) for x in hojas[t]})
        if not copia and not self.e.get("aceptar") and (vacias > 100 or faltan > 50 or len(cambios) > 3000):
            raise Alto(f"En el Excel en línea faltan {faltan} filas, hay {vacias} datos borrados y {len(cambios)} cambios de golpe. No toqué nada")
        self.e.pop("aceptar", None)
        if len(cambios) + len(nuevas) > 30:
            b.respaldar("antes-de-unir-el-excel", obligar=True)
        hechos = int(faltan > 0 and not copia)      # filas borradas en el Excel: se vuelven a poner
        for t, i, fila, c, x, hoy, choca in cambios:
            tabla, ident = ("facturas", fila["factura_id"]) if t == "despachos" and c.id == "cliente" else (t, i)
            if choca or isinstance(x, list):
                self._anotar(t, i, fila, c, x[1] if isinstance(x, list) else x, hoy)
                hechos += 1
                continue
            try:
                hechos += bool(b.cambiar(QUIEN, tabla, ident, c.id, x))
            except Invalido:
                self._anotar(t, i, fila, c, x, hoy)
                hechos += 1
        for t, n, sec, vals in nuevas:
            hechos += self._nueva(t, n, sec, vals, copia)
        return hechos

    def _anotar(self, t, i, fila, c, del_excel, queda):
        """Nada se descarta en silencio: queda en el historial."""
        with self.base.cambio() as con:
            nombre = f'{fila["secuencial"]} · {fila["cliente"] or ""}' if t in ("facturas", "despachos") else str(fila.get(SECCIONES[t]["clave"]) or "")
            self.base._hist(con, QUIEN, t, i, "choque", nombre, c.id, del_excel, queda)

    def _nueva(self, t, n, sec, vals, copia):
        b, cols = self.base, [c for _, c in HOJAS[t][1]]
        sello = json.dumps([t, sec, vals], ensure_ascii=False)
        hechas = self.e.setdefault("nuevas", [])
        if sello in hechas:                  # ya entró, pero el Excel todavía no se pudo escribir
            return 0
        d = {c.id: (None if isinstance(v, list) else v) for c, v in zip(cols, vals)}
        raro = [f"{c.titulo}: {v[1]}" for c, v in zip(cols, vals) if isinstance(v, list)]
        try:
            if t in ("facturas", "despachos"):
                if not sec:
                    raise Invalido("sin número de factura")
                f = b.q("SELECT id FROM facturas WHERE secuencial=?", sec)
                if t == "facturas":
                    if f:
                        raise Invalido("factura repetida")
                    i = b.crear(QUIEN, "facturas", d | {"secuencial": sec})
                    b.crear(QUIEN, "despachos", {"factura_id": i})
                else:
                    if copia and any(r["secuencial"] == sec and r["guia_f"] == (d["guia"] or "") for r in b.reporte()):
                        return 0
                    i = f[0]["id"] if f else b.crear(QUIEN, "facturas", {"secuencial": sec, "cliente": d["cliente"]})
                    libre = [r for r in b.reporte() if r["factura_id"] == i and not any(r[c.id] for c in DESPACHO)]
                    j = libre[0]["id"] if libre else b.crear(QUIEN, "despachos", {"factura_id": i})
                    calc = {"direccion": "direccion_f", "ciudad": "ciudad_f", "transporte": "transporte_f"}
                    for c in (*[x for x in DESPACHO if x.id not in calc], *[_D[x] for x in calc]):
                        if d[c.id] is not None and d[c.id] != b.linea(j)[calc.get(c.id, c.id)]:
                            b.cambiar(QUIEN, "despachos", j, c.id, d[c.id])
            else:
                if copia and b.q(f"SELECT 1 FROM {t} WHERE busca=? LIMIT 1", b._busca(t, d)):
                    return 0
                if raro and "otros" in d:
                    d["otros"] = "\n".join(filter(None, [d["otros"], *raro])); raro = []
                b.crear(QUIEN, t, d, exigir=False)
            if raro:
                raise Invalido("; ".join(raro))
        except Invalido as e:
            with b.cambio() as con:
                b._hist(con, QUIEN, t, 0, "choque", f"Fila {n} de “{HOJAS[t][0]}” ({e})", None, " | ".join(str(v[1] if isinstance(v, list) else v) for v in [sec or None, *vals] if v is not None))
        hechas.append(sello)
        self._guardar()
        return 1

    # ------------------------------------------------------ programa → Excel
    def _escribir(self, ruta, sello):
        v = self.base.version
        fd, tmp = tempfile.mkstemp(suffix=".xlsx"); os.close(fd)
        try:
            excel.exportar(self.base, tmp, ids=True)
            foto = {t: {str(i): vals for _, i, _, vals in l} for t, l in leer_hojas(tmp).items()}
            with open(tmp, "rb") as f:
                datos = f.read()
            with open(ruta, "r+b") as f:               # por dentro del mismo archivo: el enlace no cambia
                if self._sello(ruta) != sello:
                    raise Movido
                self.e.update(cols=COLS, escribiendo=True, prev=self.e.get("foto"), foto=foto)
                self._guardar()
                f.write(datos); f.truncate(); f.flush(); os.fsync(f.fileno())
        finally:
            os.remove(tmp)
        self.escrito = time.time()
        self.version = v
        self.e.update(escribiendo=False, sello=self._sello(ruta), cuando=time.time(), nuevas=[])
        self._firma = self.e["sello"]
        self._guardar()

    def resolver(self, usar_excel):
        with self.candado:
            if not self.e.get("alto"):
                return
            self.base.respaldar("antes-de-unir-el-excel", obligar=True)
            d = os.path.join(self.docs, "Excel original"); os.makedirs(d, exist_ok=True)
            shutil.copyfile(self.ruta, os.path.join(d, f"{dt.datetime.now():%Y-%m-%d %H%M%S} detenido {os.path.basename(self.ruta)}"))
            if usar_excel:
                self.e["aceptar"] = True
                self.e["alto"] = ""
                self.ciclo(ya=True)
            else:
                self._escribir(self.ruta, self._sello(self.ruta))
                self.e["alto"] = ""
                self._guardar()


class Alto(Exception):
    pass


class Movido(Exception):
    pass


def buscar_excel(carpetas, segundos=4):
    """Archivos que parecen el reporte dentro de OneDrive."""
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
    return [x for _, x in sorted(r, reverse=True)[:8]]
