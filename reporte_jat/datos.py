"""Base de datos (SQLite), historial, usuarios y respaldos."""
import contextlib, datetime as dt, glob, hashlib, hmac, json, os, secrets, shutil, sqlite3, threading

from . import reglas
from .modulos import SECCIONES, TABLAS

TIPO_SQL = {"numero": "REAL"}


class Conflicto(Exception):
    def __init__(self, actual):
        self.actual = actual


class Invalido(Exception):
    pass


def ahora():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def valor(campo, v):
    """Revisa y limpia lo que escribe una persona según el tipo de la columna."""
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    if campo.tipo == "numero":
        n = reglas.numero(v)
        if n is None:
            raise Invalido(f"“{reglas.limpio(v)}” no es un número. Escribe por ejemplo 12.5")
        if campo.id == "peso" and not 0 <= n <= 20000:
            raise Invalido("Revisa el peso: debe estar entre 0 y 20000 kg")
        return round(n, 4)
    if campo.tipo == "fecha":
        f = reglas.fecha(v)
        if not f:
            raise Invalido(f"No entiendo la fecha “{reglas.limpio(v)}”. Escribe día/mes/año")
        return f
    t = reglas.limpio(v)[:5000]
    if campo.id == "transporte":
        return reglas.transporte_limpio(t)
    return t if campo.tipo == "largo" else " ".join(t.split())


class Base:
    def __init__(self, ruta, carpeta_respaldos):
        self.ruta, self.respaldos = ruta, carpeta_respaldos
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        self.recuperada = None
        if not self._sana(ruta):
            if os.path.exists(ruta):
                os.replace(ruta, ruta + dt.datetime.now().strftime(".danada_%Y%m%d%H%M%S"))
            for x in ("-wal", "-shm"):
                with contextlib.suppress(OSError):
                    os.remove(ruta + x)
            for r in self.lista_respaldos():
                if self._sana(r["ruta"]):
                    shutil.copyfile(r["ruta"], ruta)
                    self.recuperada = r["nombre"]
                    break
        self.candado = threading.RLock()
        self.con = None
        self._abrir()

    @staticmethod
    def _sana(ruta):
        if not os.path.exists(ruta):
            return False
        try:
            c = sqlite3.connect(ruta)
            try:
                return c.execute("PRAGMA quick_check").fetchone()[0] == "ok" and \
                    bool(c.execute("SELECT 1 FROM sqlite_master WHERE name='facturas'").fetchone())
            finally:
                c.close()
        except sqlite3.Error:
            return False

    def _abrir(self):
        self.con = sqlite3.connect(self.ruta, check_same_thread=False, isolation_level=None)
        self.con.row_factory = sqlite3.Row
        x = self.con.execute
        x("PRAGMA journal_mode=WAL"); x("PRAGMA synchronous=FULL"); x("PRAGMA foreign_keys=ON")
        for t, campos in TABLAS.items():
            extra = ", factura_id INTEGER REFERENCES facturas(id) ON DELETE CASCADE" if t == "despachos" else ""
            x(f"CREATE TABLE IF NOT EXISTS {t}(id INTEGER PRIMARY KEY AUTOINCREMENT, busca TEXT DEFAULT ''{extra})")
            hay = {r["name"] for r in x(f"PRAGMA table_info({t})")}
            for c in campos:          # una columna nueva en modulos.py se crea sola, sin perder datos
                if c.id not in hay:
                    x(f'ALTER TABLE {t} ADD COLUMN "{c.id}" {TIPO_SQL.get(c.tipo, "TEXT")}')
        x("CREATE UNIQUE INDEX IF NOT EXISTS u_sec ON facturas(secuencial)")
        x("CREATE INDEX IF NOT EXISTS i_des ON despachos(factura_id)")
        x("CREATE INDEX IF NOT EXISTS i_ser ON series(factura)")
        x("CREATE INDEX IF NOT EXISTS i_ser2 ON series(serie)")
        x("CREATE TABLE IF NOT EXISTS historial(id INTEGER PRIMARY KEY AUTOINCREMENT, cuando TEXT, quien TEXT, tabla TEXT,"
          " fila INTEGER, accion TEXT, campo TEXT, antes TEXT, despues TEXT, nombre TEXT, deshecho INTEGER DEFAULT 0)")
        x("CREATE INDEX IF NOT EXISTS i_his ON historial(tabla, fila)")
        x("CREATE TABLE IF NOT EXISTS usuarios(id INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT UNIQUE COLLATE NOCASE,"
          " sal TEXT, clave TEXT, solo_ver INTEGER DEFAULT 0)")
        x("CREATE TABLE IF NOT EXISTS sesiones(token TEXT PRIMARY KEY, usuario INTEGER REFERENCES usuarios(id) ON DELETE CASCADE, cuando TEXT)")
        x("CREATE TABLE IF NOT EXISTS ajustes(clave TEXT PRIMARY KEY, valor TEXT)")
        x("CREATE TABLE IF NOT EXISTS notas(id INTEGER PRIMARY KEY AUTOINCREMENT, secuencial TEXT, cuando TEXT, quien TEXT, chat TEXT, texto TEXT, origen TEXT, motivo TEXT, clave TEXT UNIQUE)")
        x("CREATE INDEX IF NOT EXISTS i_notas ON notas(secuencial)")
        x("CREATE TABLE IF NOT EXISTS rides(numero TEXT PRIMARY KEY, cuando TEXT, datos TEXT)")
        x("CREATE TABLE IF NOT EXISTS impresas(secuencial TEXT PRIMARY KEY, estado TEXT, cuando TEXT, quien TEXT)")
        x("CREATE TABLE IF NOT EXISTS devoluciones(id INTEGER PRIMARY KEY AUTOINCREMENT, clave TEXT UNIQUE, cliente TEXT, datos TEXT, peso REAL, bultos INTEGER, transporte TEXT, guia TEXT, grm TEXT, final TEXT, carta TEXT, hecha TEXT, cuando TEXT, quien TEXT)")
        if "etiqueta" not in {r["name"] for r in x("PRAGMA table_info(devoluciones)")}:
            x("ALTER TABLE devoluciones ADD COLUMN etiqueta TEXT")
        self.version = secrets.randbelow(10**9)
        self.sucio = False
        self._reporte, self._pendientes = None, set()

    @contextlib.contextmanager
    def cambio(self):
        """Todo o nada: si algo falla a la mitad, no queda ningún dato a medias. Uno dentro de otro es el mismo: se guarda al final, de una vez."""
        with self.candado:
            if self.con.in_transaction:
                yield self.con
                return
            self.con.execute("BEGIN IMMEDIATE")
            try:
                yield self.con
                self.con.execute("COMMIT")
            except BaseException:
                self.con.execute("ROLLBACK")
                self._reporte = None
                raise
            self.version += 1
            self.sucio = True

    def q(self, sql, *a):
        with self.candado:
            return [dict(r) for r in self.con.execute(sql, a)]

    # ---------------------------------------------------------------- ajustes
    def ajuste(self, k, defecto=None):
        r = self.q("SELECT valor FROM ajustes WHERE clave=?", k)
        return json.loads(r[0]["valor"]) if r else defecto

    def poner_ajuste(self, k, v):
        with self.cambio() as c:
            c.execute("INSERT OR REPLACE INTO ajustes VALUES(?,?)", (k, json.dumps(v)))

    # ---------------------------------------------------------------- reporte
    _SQL = ("SELECT d.*, f.no, f.secuencial, f.fecha, f.cliente, f.agente, f.evento, f.recibo, f.base, f.descuento, f.subtotal,"
            " f.impuesto, f.total, f.cancelado, f.saldo FROM despachos d JOIN facturas f ON f.id=d.factura_id ")

    def _linea(self, d):
        r = reglas.componer(d, self._clientes, self._series)
        r["_b"] = reglas.busca(" ".join(str(r[k] or "") for k in ("secuencial", "cliente", "guia_f", "transporte_f", "ciudad_f",
                  "direccion_f", "observaciones", "agente")) + " " + " ".join(s["serie"] or "" for s in r["series"]))
        return r

    def reporte(self):
        """Todas las líneas ya calculadas. Solo se recalcula lo que cambió."""
        with self.candado:
            if self._reporte is None:
                reglas.SIEMPRE_LAAR[:] = self.ajuste("siempre_laar", [])
                self._clientes = reglas.Clientes(self.q("SELECT ruc, razon, direccion, ciudad FROM clientes ORDER BY id"))
                self._series = {}
                for s in self.q("SELECT id, teclado, serie, factura FROM series WHERE factura IN (SELECT secuencial FROM facturas) ORDER BY id"):
                    self._series.setdefault(s["factura"], []).append(s)
                filas = [self._linea(d) for d in self.q(self._SQL + "ORDER BY f.secuencial, d.id")]
                self._reporte, self._pendientes = {r["id"]: r for r in filas}, set()
            for i in list(self._pendientes):
                d = self.q(self._SQL + "WHERE d.id=?", i)
                if d:
                    self._reporte[i] = self._linea(d[0])
                else:
                    self._reporte.pop(i, None)
            self._pendientes.clear()
            return list(self._reporte.values())

    def linea(self, id):
        self.reporte()
        return self._reporte.get(id)

    def _avisar_reporte(self, tabla, fila):
        if tabla == "despachos" and fila:
            if self._reporte is not None and fila not in self._reporte:
                self._reporte = None
            self._pendientes.add(fila)
        elif tabla in ("facturas", "clientes", "series", "despachos"):
            self._reporte = None

    # ------------------------------------------------------- escribir filas
    def _campo(self, tabla, id):
        for c in TABLAS[tabla]:
            if c.id == id:
                return c
        raise Invalido("Esa columna no existe")

    def _nombre(self, tabla, f):
        if tabla == "despachos":
            r = self.q("SELECT secuencial, cliente FROM facturas WHERE id=?", f["factura_id"])
            return f'{r[0]["secuencial"]} · {r[0]["cliente"] or ""}' if r else ""
        if tabla == "facturas":
            return f'{f["secuencial"]} · {f["cliente"] or ""}'
        return str(f.get(SECCIONES[tabla]["clave"]) or "")

    def _busca(self, tabla, f):
        return reglas.busca(" ".join(str(f.get(c.id)) for c in TABLAS[tabla] if f.get(c.id) not in (None, "")))

    def insertar(self, con, tabla, datos, id=None):
        """Sin historial; para importar de a miles."""
        cols = [c.id for c in TABLAS[tabla] if datos.get(c.id) is not None]
        vals = [datos[c] for c in cols] + [self._busca(tabla, datos)]
        cols.append("busca")
        if tabla == "despachos":
            cols.append("factura_id"); vals.append(datos["factura_id"])
        if id:
            cols.append("id"); vals.append(id)
        return con.execute(f"INSERT INTO {tabla}({','.join(chr(34)+c+chr(34) for c in cols)}) VALUES({','.join('?'*len(cols))})", vals).lastrowid

    def _hist(self, con, quien, tabla, fila, accion, nombre, campo=None, antes=None, despues=None):
        con.execute("INSERT INTO historial(cuando,quien,tabla,fila,accion,campo,antes,despues,nombre) VALUES(?,?,?,?,?,?,?,?,?)",
                    (ahora(), quien, tabla, fila, accion, campo, json.dumps(antes, ensure_ascii=False),
                     json.dumps(despues, ensure_ascii=False), nombre))

    def crear(self, quien, tabla, datos, exigir=True):
        limpio = {c.id: valor(c, datos.get(c.id)) for c in TABLAS[tabla]}
        for k in SECCIONES.get(tabla, {}).get("exige", []):
            if exigir and not limpio.get(k):
                raise Invalido(f"Falta llenar: {self._campo(tabla, k).titulo}")
        with self.cambio() as con:
            if tabla == "despachos":
                limpio["factura_id"] = datos["factura_id"]
            if tabla == "series" and limpio["serie"]:
                self._serie_repetida(con, limpio["serie"], None)
            i = self.insertar(con, tabla, limpio)
            self._hist(con, quien, tabla, i, "crear", self._nombre(tabla, limpio))
            self._avisar_reporte(tabla, None if tabla != "despachos" else i)
        return i

    def _serie_repetida(self, con, serie, id):
        if not any(x.isdigit() for x in serie or ""):              # las antiguas (YBUO 3214) comparten letras y se distinguen por el número
            return
        r = con.execute("SELECT factura FROM series WHERE serie=? COLLATE NOCASE AND id<>?", (serie, id or 0)).fetchone()
        if r:
            raise Invalido(f"La serie {serie} ya está registrada" + (f" en {r[0]}" if r[0] else ""))

    def cambiar(self, quien, tabla, id, campo, nuevo, antes=..., motivo="cambiar"):
        c = self._campo(tabla, campo)
        v = valor(c, nuevo)
        with self.candado:
            fila = self.q(f"SELECT * FROM {tabla} WHERE id=?", id)
            if not fila:
                raise Invalido("Esa fila ya no existe: alguien la borró")
            f = fila[0]
            if antes is not ... and (antes or None) != (f[campo] or None) and v != f[campo]:
                raise Conflicto(f[campo])          # otra persona lo cambió mientras tanto
            if v == f[campo]:
                return False
            if not v and campo in SECCIONES.get(tabla, {}).get("exige", []):
                raise Invalido(f"{c.titulo} no puede quedar vacío")
            with self.cambio() as con:
                if tabla == "series" and campo == "serie":
                    self._serie_repetida(con, v, id)
                viejo, f[campo] = f[campo], v
                con.execute(f'UPDATE {tabla} SET "{campo}"=?, busca=? WHERE id=?', (v, self._busca(tabla, f), id))
                self._hist(con, quien, tabla, id, motivo, self._nombre(tabla, f), campo, viejo, v)
                # la fecha del reporte es la de la guía: se pone sola al escribir la guía
                if tabla == "despachos" and campo == "guia" and v and not f["fecha_guia"]:
                    hoy = dt.date.today().isoformat()
                    con.execute("UPDATE despachos SET fecha_guia=? WHERE id=?", (hoy, id))
                    self._hist(con, quien, tabla, id, motivo, self._nombre(tabla, f), "fecha_guia", None, hoy)
                self._avisar_reporte(tabla, id)
        return True

    def borrar(self, quien, tabla, id):
        with self.cambio() as con:
            f = self.q(f"SELECT * FROM {tabla} WHERE id=?", id)
            if not f:
                return
            if tabla == "despachos" and con.execute("SELECT COUNT(*) FROM despachos WHERE factura_id=?", (f[0]["factura_id"],)).fetchone()[0] < 2:
                raise Invalido("Es la única línea de esta factura. Si la factura se anuló, escribe ANULADO en Observaciones")
            con.execute(f"DELETE FROM {tabla} WHERE id=?", (id,))
            self._hist(con, quien, tabla, id, "borrar", self._nombre(tabla, f[0]), antes=f[0])
            self._avisar_reporte(tabla, id)

    def deshacer(self, quien, hid):
        h = self.q("SELECT * FROM historial WHERE id=?", hid)
        if not h or h[0]["deshecho"]:
            raise Invalido("Ese cambio ya se deshizo")
        h = h[0]
        antes, despues = json.loads(h["antes"] or "null"), json.loads(h["despues"] or "null")
        if h["accion"] in ("cambiar", "whatsapp"):
            try:
                self.cambiar(quien, h["tabla"], h["fila"], h["campo"], antes, antes=despues, motivo="deshacer")
            except Conflicto as e:
                raise Invalido(f"Ese dato se volvió a cambiar después (ahora dice “{e.actual or 'vacío'}”). Corrígelo a mano")
        elif h["accion"] == "borrar":
            with self.cambio() as con:
                if con.execute(f"SELECT 1 FROM {h['tabla']} WHERE id=?", (h["fila"],)).fetchone():
                    raise Invalido("Esa fila ya existe")
                if h["tabla"] == "facturas" and con.execute("SELECT 1 FROM facturas WHERE secuencial=?", (antes["secuencial"],)).fetchone():
                    raise Invalido("Esa factura ya está otra vez en la tabla")
                self.insertar(con, h["tabla"], antes, id=h["fila"])
                if h["tabla"] == "facturas":
                    self.insertar(con, "despachos", {"factura_id": h["fila"]})
                self._hist(con, quien, h["tabla"], h["fila"], "deshacer", h["nombre"])
                self._reporte = None
        else:
            raise Invalido("Este tipo de cambio no se deshace desde aquí")
        with self.cambio() as con:
            con.execute("UPDATE historial SET deshecho=1 WHERE id=?", (hid,))

    # ------------------------------------------------------------- listas
    def lista(self, tabla, texto="", desde=0, cuantas=100, filtro="", excel=False):
        donde, a = [], []
        for p in reglas.busca(texto).split():
            donde.append("instr(busca, ?) > 0"); a.append(p)
        if tabla == "series" and filtro == "libres":
            donde.append("(factura IS NULL OR factura='')")
        w = " WHERE " + " AND ".join(donde) if donde else ""
        total = self.q(f"SELECT COUNT(*) n FROM {tabla}{w}", *a)[0]["n"]
        if desde < 0:                         # la última página
            desde = max(0, total - cuantas)
        return total, self.q(f"SELECT * FROM {tabla}{w} ORDER BY {'id' if excel else SECCIONES[tabla]['orden']} LIMIT ? OFFSET ?", *a, cuantas, desde)

    # ------------------------------------------------------------ usuarios
    @staticmethod
    def _hash(clave, sal):
        return hashlib.scrypt(clave.encode(), salt=bytes.fromhex(sal), n=2**14, r=8, p=1).hex()

    def poner_usuario(self, nombre, clave, solo_ver):
        nombre = " ".join(reglas.limpio(nombre).split())[:40]
        if not nombre:
            raise Invalido("Escribe el nombre")
        if len(clave or "") < 4:
            raise Invalido("La clave debe tener por lo menos 4 letras o números")
        sal = secrets.token_hex(16)
        with self.cambio() as c:
            v = c.execute("SELECT id FROM usuarios WHERE nombre=?", (nombre,)).fetchone()
            if v:
                c.execute("UPDATE usuarios SET sal=?, clave=?, solo_ver=? WHERE id=?", (sal, self._hash(clave, sal), int(solo_ver), v[0]))
                c.execute("DELETE FROM sesiones WHERE usuario=?", (v[0],))
            else:
                c.execute("INSERT INTO usuarios(nombre,sal,clave,solo_ver) VALUES(?,?,?,?)", (nombre, sal, self._hash(clave, sal), int(solo_ver)))

    def entrar(self, nombre, clave):
        u = self.q("SELECT * FROM usuarios WHERE nombre=?", " ".join((nombre or "").split()))
        sal = u[0]["sal"] if u else "00" * 16
        bien = hmac.compare_digest(self._hash(clave or "", sal), u[0]["clave"] if u else "")
        if not bien:
            return None
        t = secrets.token_urlsafe(32)
        with self.cambio() as c:
            c.execute("INSERT INTO sesiones VALUES(?,?,?)", (hashlib.sha256(t.encode()).hexdigest(), u[0]["id"], ahora()))
        return t

    def sesion(self, token):
        r = self.q("SELECT u.id, u.nombre, u.solo_ver FROM sesiones s JOIN usuarios u ON u.id=s.usuario WHERE s.token=?",
                   hashlib.sha256((token or "").encode()).hexdigest())
        return r[0] if r else None

    # ----------------------------------------------------------- respaldos
    def lista_respaldos(self):
        r = []
        for f in glob.glob(os.path.join(glob.escape(self.respaldos), "*.db")):
            with contextlib.suppress(OSError):
                r.append({"nombre": os.path.basename(f), "ruta": f, "cuando": os.path.getmtime(f), "peso": os.path.getsize(f)})
        return sorted(r, key=lambda x: -x["cuando"])

    def respaldar(self, motivo="", obligar=False):
        """Copia del día (o copia aparte con motivo). Guarda 60 días y, de cada mes, la última."""
        if not (self.sucio or obligar):
            return None
        os.makedirs(self.respaldos, exist_ok=True)
        hoy = dt.datetime.now()
        n = f"respaldo_{hoy:%Y-%m-%d}" + (f"_{hoy:%H%M%S}_{motivo}" if motivo else "") + ".db"
        destino, tmp = os.path.join(self.respaldos, n), os.path.join(self.respaldos, n + ".tmp")
        with self.candado:
            c = sqlite3.connect(tmp)
            try:
                self.con.backup(c)
                c.execute("PRAGMA journal_mode=DELETE")
            finally:
                c.close()
            self.sucio = False
        os.replace(tmp, destino)
        limite, meses = (hoy - dt.timedelta(days=60)).strftime("%Y-%m-%d"), set()
        for r in sorted(self.lista_respaldos(), key=lambda x: x["nombre"], reverse=True):
            dia = r["nombre"][9:19]
            if dia < limite and dia[:7] in meses:
                with contextlib.suppress(OSError):
                    os.remove(r["ruta"])
            meses.add(dia[:7])
        return destino

    def restaurar(self, nombre):
        r = next((x for x in self.lista_respaldos() if x["nombre"] == nombre), None)
        if not r or not self._sana(r["ruta"]):
            raise Invalido("Ese respaldo no se puede leer")
        with self.candado:
            # se lee primero: el respaldo previo podría borrar por antigüedad el que se eligió
            copia = self.ruta + ".volver"
            shutil.copyfile(r["ruta"], copia)
            self.respaldar("antes-de-restaurar", obligar=True)
            c = sqlite3.connect(copia)
            try:
                c.backup(self.con)
            finally:
                c.close()
            os.remove(copia)
            self.con.close()
            self._abrir()
            self.sucio = True

    def cerrar(self):
        with contextlib.suppress(Exception):
            self.respaldar()
        with self.candado:
            self.con.close()
