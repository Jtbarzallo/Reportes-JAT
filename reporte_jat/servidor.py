"""Servidor local: la PC de Jorge guarda los datos y los demás entran con el navegador."""
import contextlib, datetime as dt, json, os, re, tempfile, threading, time, traceback
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import excel, oneview, reglas, sistema
from .datos import Base, Conflicto, Invalido
from .guias import Guias, buscar_carpetas
from .sinc import Sincronizador, buscar_excel
from .modulos import DESPACHO, FACTURA, SECCIONES, TABLAS

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
ARCHIVOS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"), "/estilo.css": ("estilo.css", "text/css")}
LOCALES = ("127.0.0.1", "::1", "::ffff:127.0.0.1")
EXCEL_RESPALDO = "REPORTE DE FACTURACION (ultimo respaldo).xlsx"


class SinPermiso(Exception):
    pass


class App:
    def __init__(self, datos=None, docs=None):
        self.datos, self.docs = datos or sistema.carpeta_datos(), docs or sistema.documentos()
        self.base = Base(os.path.join(self.datos, "reporte.db"), os.path.join(self.docs, "Respaldos"))
        self.tarea = {"estado": "nada"}
        self.fallos, self.excel_hecho = {}, 0
        self.candado_tarea = threading.Lock()
        self.vivo = True
        self.guias = Guias(self.base, self.datos)
        self.sinc = Sincronizador(self.base, self.datos, self.docs)

    # ------------------------------------------------------------ respaldos
    def respaldo_completo(self, obligar=False):
        """Copia de la base + un Excel que se abre sin el programa."""
        if not (self.base.sucio or obligar):
            return False
        self.base.respaldar(obligar=True)
        if obligar or time.time() - self.excel_hecho > 3 * 3600:
            if self.base.q("SELECT 1 FROM facturas LIMIT 1"):
                tmp = os.path.join(self.docs, "~excel.tmp")
                excel.exportar(self.base, tmp)
                try:
                    os.replace(tmp, os.path.join(self.docs, EXCEL_RESPALDO))
                    self.excel_hecho = time.time()
                except PermissionError:          # lo tiene abierto en Excel: se intenta en la próxima
                    os.remove(tmp)
        return True

    # ------------------------------------------ Excel en línea, doble vía
    def conectar(self, quien, ruta):
        try:
            r = self.sinc.conectar(quien, ruta, lambda t, p: self.tarea.update(texto=t, avance=p))
            self.respaldo_completo(obligar=True)
            self.tarea = {"estado": "listo", "resultado": r}
        except Invalido as e:
            self.tarea = {"estado": "error", "error": str(e)}
        except PermissionError:
            self.tarea = {"estado": "error", "error": "El Excel está abierto en esta computadora. Ciérralo y vuelve a intentar"}
        except Exception:
            sistema.anotar_error(traceback.format_exc())
            self.tarea = {"estado": "error", "error": "No se pudo conectar. Tu Excel original está guardado en Documentos › Reporte JAT › Excel original"}

    def vigilar(self):
        n = 0
        while self.vivo:
            time.sleep(5)
            n += 1
            try:
                self.sinc.ciclo()
            except Exception:
                sistema.anotar_error(traceback.format_exc())
            if n % 60 == 0:
                try:
                    self.respaldo_completo()
                except Exception:
                    sistema.anotar_error(traceback.format_exc())

    # --------------------------------------------------------- traer Excel
    def importar(self, quien, ruta):
        def avance(t, p):
            self.tarea.update(texto=t, avance=p)
        try:
            d, raros = excel.leer(ruta, avance)
            r = excel.guardar(self.base, quien, d, raros, avance)
            avance("Haciendo el respaldo…", 98)
            self.respaldo_completo(obligar=True)
            self.tarea = {"estado": "listo", "resultado": r}
        except Invalido as e:
            self.tarea = {"estado": "error", "error": str(e)}
        except Exception:
            sistema.anotar_error(traceback.format_exc())
            self.tarea = {"estado": "error", "error": "Algo falló al leer el Excel. Tus datos anteriores quedaron como estaban"}
        finally:
            with contextlib.suppress(OSError):
                os.remove(ruta)

    # ------------------------------------------------------------- reporte
    def reporte(self, p):
        filas = self.base.reporte()
        pal = reglas.busca(p.get("texto", "")).split()
        tr, a, b = p.get("transporte", ""), p.get("de", ""), p.get("a", "")
        if pal:
            filas = [r for r in filas if all(x in r["_b"] for x in pal)]
        if tr:
            filas = [r for r in filas if r["transporte_f"] == tr]
        if a or b:
            filas = [r for r in filas if (r["fecha_guia"] or r["fecha"]) and a <= (r["fecha_guia"] or r["fecha"]) <= (b or "9")]
        hoy = dt.date.today().isoformat()
        prueba = {"sin_guia": lambda r: r["sin_guia"], "hoy": lambda r: hoy in (r["fecha_guia"], r["fecha"]),
                  "alertas": lambda r: r["sin_guia"] and (r["avisos"] or r["observaciones"]), "revisar": lambda r: r["no_coincide"]}
        cuenta = {k: sum(1 for r in filas if f(r)) for k, f in prueba.items()} | {"todas": len(filas)}
        if p.get("filtro") in prueba:
            filas = [r for r in filas if prueba[p["filtro"]](r)]
        filas.sort(key=lambda r: (r["secuencial"], -r["id"]), reverse=True)
        n, cuantas = (0 if p.get("desde") == "fin" else int(p.get("desde", 0))), 100
        if p.get("orden") == "excel":        # como en la hoja: la más nueva abajo, y se abre por el final
            filas.reverse()
            if p.get("desde") == "fin":
                n = max(0, len(filas) - cuantas)
        if p.get("papel"):
            if len(filas) > 2000:
                raise Invalido(f"Son {len(filas)} facturas, demasiadas para imprimir. Elige fechas o un filtro primero")
            n, cuantas = 0, 2000
            filas.sort(key=lambda r: (r["secuencial"], r["id"]))      # en papel, de la más antigua a la más nueva
        return {"total": len(filas), "desde": n, "cuenta": cuenta, "kilos": round(sum(r["peso_f"] or 0 for r in filas), 1),
                "filas": [self.publica(r) for r in filas[n:n + cuantas]], "version": self.base.version}

    @staticmethod
    def publica(r):
        return {k: v for k, v in r.items() if k not in ("_b", "busca")}

    def facturas(self, p):
        """La hoja “tabla facturas”, en orden, con los saltos de numeración."""
        pal = reglas.busca(p.get("texto", "")).split()
        todas = self.base.q("SELECT * FROM facturas ORDER BY secuencial")
        num = sorted(int(f["secuencial"][-9:]) for f in todas if f["secuencial"].startswith(oneview.PRINCIPAL) and f["secuencial"][-9:].isdigit())
        hay = set(num)
        saltos = [n for n in range(num[0], num[-1]) if n not in hay] if num and num[-1] - num[0] < 200000 else []
        filas = [f for f in todas if all(x in f["busca"] for x in pal)] if pal else todas
        n = max(0, len(filas) - 100) if p.get("desde", "fin") == "fin" else int(p["desde"])
        return {"total": len(filas), "desde": n, "filas": [{k: v for k, v in f.items() if k != "busca"} for f in filas[n:n + 100]],
                "ultima": oneview.PRINCIPAL + f"{num[-1]:09d}" if num else "", "saltos": [oneview.PRINCIPAL + f"{x:09d}" for x in saltos[::-1]],
                "recientes": sum(1 for x in saltos if x > num[-1] - 300), "version": self.base.version}

    def transportes(self):
        c = {}
        for r in self.base.reporte():
            if r["transporte_f"]:
                c[r["transporte_f"]] = c.get(r["transporte_f"], 0) + 1
        return sorted(c, key=lambda k: -c[k])

    def poner_serie(self, quien, despacho, serie):
        """Enlaza un teclado con la factura: escribe factura, cliente y fecha de envío en Series Yamaha."""
        b, serie = self.base, " ".join(reglas.limpio(serie).split())
        with b.candado:
            r = b.linea(despacho)
            if not r:
                raise Invalido("Esa factura ya no existe")
            s = b.q("SELECT * FROM series WHERE serie=? COLLATE NOCASE ORDER BY id DESC", serie)
            if not s:
                raise Invalido(f"La serie {serie} no está en Series Yamaha. Regístrala ahí primero")
            libre = [x for x in s if not x["factura"]]
            if not libre:
                raise Invalido("Esa serie ya está en esta factura" if s[0]["factura"] == r["secuencial"] else f"Esa serie ya salió en {s[0]['factura']}")
            s = libre[0]
            b.cambiar(quien, "series", s["id"], "factura", r["secuencial"])
            b.cambiar(quien, "series", s["id"], "cliente", r["cliente"])
            b.cambiar(quien, "series", s["id"], "envio", r["fecha_guia"] or dt.date.today().isoformat())

    def quitar_serie(self, quien, id):
        with self.base.candado:
            for c in ("factura", "cliente", "envio"):
                self.base.cambiar(quien, "series", id, c, None)


class Pedido(BaseHTTPRequestHandler):
    server_version, sys_version, protocol_version = "ReporteJAT", "", "HTTP/1.1"
    timeout = 60

    def log_message(self, *a):
        pass

    # ---------------------------------------------------------- respuestas
    def _enviar(self, codigo, cuerpo, tipo="application/json", extra=()):
        if not isinstance(cuerpo, bytes):
            cuerpo = json.dumps(cuerpo, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", tipo + ("; charset=utf-8" if tipo.startswith(("text", "application/json")) else ""))
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(cuerpo)

    def _quien(self):
        """La PC del programa entra directo; las demás, con nombre y clave."""
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        if self.client_address[0] in LOCALES and host in ("127.0.0.1", "localhost"):
            return {"nombre": self.app.base.ajuste("mi_nombre", "Jorge"), "jefe": True, "solo_ver": 0}
        c = SimpleCookie(self.headers.get("Cookie") or "").get("jat")
        u = self.app.base.sesion(c.value) if c else None
        return u | {"jefe": False} if u else None

    @property
    def app(self):
        return self.server.app

    def do_GET(self):
        self._atender("GET")

    def do_POST(self):
        self._atender("POST")

    def _atender(self, metodo):
        self._leido = False
        try:
            u = urlsplit(self.path)
            if metodo == "GET" and u.path in ARCHIVOS:
                n, t = ARCHIVOS[u.path]
                with open(os.path.join(WEB, n), "rb") as f:
                    return self._enviar(200, f.read(), t)
            # solo nuestras pantallas mandan este encabezado: otra página abierta en el navegador no puede tocar los datos
            if not u.path.startswith("/api/") or self.headers.get("X-JAT") != "1":
                return self._enviar(404, {"error": "No existe"})
            self._api(metodo, u.path[5:], {k: v[0] for k, v in parse_qs(u.query).items()})
        except Conflicto as e:
            self._enviar(409, {"error": "Otra persona cambió este dato mientras lo tenías abierto", "actual": e.actual})
        except Invalido as e:
            self._enviar(400, {"error": str(e)})
        except SinPermiso as e:
            self._enviar(403, {"error": str(e)})
        except (BrokenPipeError, ConnectionError, TimeoutError):
            self.close_connection = True
        except (ValueError, KeyError, TypeError, AttributeError):
            sistema.anotar_error(traceback.format_exc())
            self._enviar(400, {"error": "El pedido llegó incompleto. Intenta otra vez"})
        except Exception:
            sistema.anotar_error(traceback.format_exc())
            self._enviar(500, {"error": "Algo falló y quedó anotado. No se guardó nada a medias"})
        finally:
            if metodo == "POST" and not self._leido:
                self.close_connection = True

    def _json(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 20_000_000:
            raise Invalido("Es demasiado grande")
        self._leido = True
        d = json.loads(self.rfile.read(n) or b"{}")
        if not isinstance(d, dict):
            raise ValueError
        return d

    # ----------------------------------------------------------------- api
    def _api(self, metodo, ruta, p):
        app, b = self.app, self.app.base
        if metodo == "POST" and ruta == "entrar":
            return self._entrar(self._json())
        yo = self._quien()
        if not yo:
            return self._enviar(401, {"error": "Entra con tu nombre y clave"})
        quien = yo["nombre"]

        def jefe():
            if not yo["jefe"]:
                raise SinPermiso("Esto solo se hace en la computadora principal")

        if metodo == "GET":
            if ruta == "yo":
                return self._enviar(200, {"yo": yo, "version": sistema.VERSION, "vacio": not b.q("SELECT 1 FROM facturas LIMIT 1"),
                    "secciones": {k: {"titulo": s["titulo"], "uno": s["uno"], "exige": s["exige"], "clave": s["clave"], "campos": [c.publico() for c in s["campos"]]} for k, s in SECCIONES.items()},
                    "factura": [c.publico() for c in FACTURA], "despacho": [c.publico() for c in DESPACHO],
                    "transportes": app.transportes(), "recuperada": b.recuperada if yo["jefe"] else None})
            if ruta == "pulso":
                return self._enviar(200, {"version": b.version})
            if ruta == "reporte":
                return self._enviar(200, app.reporte(p))
            if ruta == "facturas":
                return self._enviar(200, app.facturas(p))
            if ruta == "linea":
                r = b.linea(int(p["id"]))
                if not r:
                    raise Invalido("Esa línea ya no existe")
                return self._enviar(200, app.publica(r) | {"guias": sum(1 for x in b.reporte() if x["factura_id"] == r["factura_id"])})
            if ruta == "lista" and p.get("tabla") in SECCIONES:
                t, f = b.lista(p["tabla"], p.get("texto", ""), int(p.get("desde", 0)), 100, p.get("filtro", ""))
                return self._enviar(200, {"total": t, "filas": f, "version": b.version})
            if ruta == "historial":
                w, a = "", []
                if p.get("tabla") in TABLAS and p.get("fila"):
                    w, a = "WHERE tabla=? AND fila=?", [p["tabla"], int(p["fila"])]
                f = b.q(f"SELECT * FROM historial {w} ORDER BY id DESC LIMIT 100 OFFSET ?", *a, int(p.get("desde", 0)))
                tit = {(t, c.id): c.titulo for t, cs in TABLAS.items() for c in cs}
                for h in f:
                    h["titulo"] = tit.get((h["tabla"], h["campo"]), "")
                    h["antes"], h["despues"] = json.loads(h["antes"] or "null"), json.loads(h["despues"] or "null")
                    if h["accion"] == "borrar":
                        h["antes"] = None
                return self._enviar(200, {"filas": f})
            if ruta == "excel":
                fd, tmp = tempfile.mkstemp(suffix=".xlsx"); os.close(fd)
                try:
                    excel.exportar(b, tmp)
                    with open(tmp, "rb") as f:
                        return self._enviar(200, f.read(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                finally:
                    os.remove(tmp)
            if ruta == "tarea":
                jefe(); return self._enviar(200, app.tarea)
            if ruta == "guias":
                return self._enviar(200, {"carpeta": b.ajuste("carpeta_guias"), **app.guias.estado, "resultado": app.guias.resultado})
            if ruta == "guias/buscar":
                jefe(); return self._enviar(200, {"carpetas": buscar_carpetas(sistema.carpetas_onedrive())})
            if ruta == "linea/buscar":
                jefe(); return self._enviar(200, {"archivos": buscar_excel(sistema.carpetas_onedrive())})
            if ruta == "ajustes":
                jefe()
                return self._enviar(200, {"mi_nombre": quien, "direccion": sistema.mi_direccion(), "carpeta": app.docs,
                    "linea": app.sinc.estado() | {"onedrive": sistema.carpetas_onedrive()},
                    "usuarios": b.q("SELECT id, nombre, solo_ver FROM usuarios ORDER BY nombre"),
                    "respaldos": [{k: r[k] for k in ("nombre", "cuando", "peso")} for r in b.lista_respaldos()[:40]]})
            return self._enviar(404, {"error": "No existe"})

        if ruta == "excel/importar":
            jefe()
            return self._importar(quien)
        d = self._json()
        if ruta == "salir":
            c = SimpleCookie(self.headers.get("Cookie") or "").get("jat")
            if c:
                import hashlib
                with b.cambio() as con:
                    con.execute("DELETE FROM sesiones WHERE token=?", (hashlib.sha256(c.value.encode()).hexdigest(),))
            return self._enviar(200, {"ok": 1}, extra=[("Set-Cookie", "jat=; Max-Age=0; Path=/; HttpOnly; SameSite=Lax")])
        if yo["solo_ver"]:
            raise SinPermiso("Tu usuario es solo para ver. Pide permiso para llenar")
        if ruta == "oneview/comparar":
            return self._enviar(200, oneview.comparar(b, d["filas"] if "filas" in d else oneview.filas_de_texto(str(d["texto"]))))
        if ruta == "oneview/guardar":
            return self._enviar(200, oneview.guardar(b, quien, d["filas"] if "filas" in d else oneview.filas_de_texto(str(d["texto"]))))
        if ruta == "oneview/quitar":
            return self._enviar(200, {"quitadas": oneview.quitar(b, quien, [int(x) for x in d["facturas"]], [int(x) for x in d["online"]])})
        if ruta == "cambiar":
            t = d["tabla"]
            if t == "facturas" and d["campo"] not in ("cliente", "agente", "evento", "saldo", "fecha"):
                raise Invalido("Ese dato viene de OneView")
            if t not in TABLAS:
                raise Invalido("Esa sección no existe")
            b.cambiar(quien, t, int(d["id"]), d["campo"], d.get("valor"), antes=d.get("antes"))
            f = b.linea(int(d["id"])) if t == "despachos" else b.q(f"SELECT * FROM {t} WHERE id=?", int(d["id"]))[0]
            return self._enviar(200, {"fila": app.publica(f), "version": b.version})
        if ruta == "crear" and d.get("tabla") in SECCIONES:
            return self._enviar(200, {"id": b.crear(quien, d["tabla"], dict(d["datos"]))})
        if ruta == "otra_guia":
            r = b.linea(int(d["id"]))
            if not r:
                raise Invalido("Esa línea ya no existe")
            return self._enviar(200, {"id": b.crear(quien, "despachos", {k: r[k] for k in ("factura_id", "direccion", "ciudad", "observaciones")})})
        if ruta == "borrar" and d.get("tabla") in (*SECCIONES, "despachos"):
            b.borrar(quien, d["tabla"], int(d["id"])); return self._enviar(200, {"ok": 1})
        if ruta == "deshacer":
            b.deshacer(quien, int(d["id"])); return self._enviar(200, {"ok": 1})
        if ruta == "factura/pdf":
            import base64, binascii
            try:
                x = base64.b64decode(str(d["pdf"]), validate=True)
            except binascii.Error:
                raise Invalido("El PDF no llegó completo")
            return self._enviar(200, oneview.guardar_ride(b, quien, x))
        if ruta == "guias/cotejar":
            app.guias.empezar(min(max(int(d.get("dias", 0)), 0), 800)); return self._enviar(200, {"ok": 1})
        if ruta == "guias/poner":
            return self._enviar(200, app.guias.poner(quien, list(d["guias"])))
        if ruta == "serie/poner":
            app.poner_serie(quien, int(d["id"]), d["serie"]); return self._enviar(200, {"ok": 1})
        if ruta == "serie/quitar":
            app.quitar_serie(quien, int(d["id"])); return self._enviar(200, {"ok": 1})
        jefe()
        if ruta == "ajustes":
            n = " ".join(str(d["mi_nombre"]).split())[:40]
            if not n:
                raise Invalido("Escribe tu nombre")
            b.poner_ajuste("mi_nombre", n); return self._enviar(200, {"ok": 1})
        if ruta == "usuario":
            b.poner_usuario(d.get("nombre"), d.get("clave"), bool(d.get("solo_ver"))); return self._enviar(200, {"ok": 1})
        if ruta == "usuario/quitar":
            with b.cambio() as con:
                con.execute("DELETE FROM usuarios WHERE id=?", (int(d["id"]),))
            return self._enviar(200, {"ok": 1})
        if ruta == "guias/carpeta":
            c = os.path.abspath(str(d["carpeta"]).strip().strip('"'))
            if not str(d["carpeta"]).strip() or not os.path.isdir(c):
                raise Invalido("No encuentro esa carpeta")
            b.poner_ajuste("carpeta_guias", c); return self._enviar(200, {"ok": 1})
        if ruta == "linea/conectar":
            x = os.path.abspath(str(d["ruta"]).strip().strip('"'))
            if not any(os.path.normcase(x).startswith(os.path.normcase(os.path.join(os.path.abspath(c), ""))) for c in sistema.carpetas_onedrive()):
                raise Invalido("Ese archivo no está dentro de tu OneDrive")
            if not x.lower().endswith(".xlsx") or not os.path.isfile(x):
                raise Invalido("No encuentro ese Excel")
            with app.candado_tarea:
                if app.tarea["estado"] == "trabajando":
                    raise Invalido("Espera a que termine lo que se está trayendo")
                app.tarea = {"estado": "trabajando", "texto": "Empezando…", "avance": 1}
            threading.Thread(target=app.conectar, args=(quien, x), daemon=True).start()
            return self._enviar(200, {"ok": 1})
        if ruta == "linea/ya":
            app.sinc.ciclo(ya=True)
            if app.sinc.error:
                raise Invalido(app.sinc.error)
            return self._enviar(200, {"ok": 1})
        if ruta == "linea/resolver":
            app.sinc.resolver(bool(d["usar_excel"])); return self._enviar(200, {"ok": 1})
        if ruta == "linea/desconectar":
            app.sinc.desconectar(); return self._enviar(200, {"ok": 1})
        if ruta == "respaldar":
            app.respaldo_completo(obligar=True); return self._enviar(200, {"ok": 1})
        if ruta == "restaurar":
            b.restaurar(d["nombre"]); return self._enviar(200, {"ok": 1})
        return self._enviar(404, {"error": "No existe"})

    def _entrar(self, d):
        ip, t = self.client_address[0], time.time()
        f = [x for x in self.app.fallos.get(ip, []) if t - x < 300]
        if len(f) >= 8:
            raise SinPermiso("Muchos intentos. Espera 5 minutos")
        tok = self.app.base.entrar(str(d.get("nombre", "")), str(d.get("clave", "")))
        if not tok:
            self.app.fallos[ip] = f + [t]
            return self._enviar(401, {"error": "El nombre o la clave no son correctos"})
        self.app.fallos.pop(ip, None)
        self._enviar(200, {"ok": 1}, extra=[("Set-Cookie", f"jat={tok}; Max-Age=15552000; Path=/; HttpOnly; SameSite=Lax")])

    def _importar(self, quien):
        n = int(self.headers.get("Content-Length") or 0)
        if not 0 < n <= 300_000_000:
            raise Invalido("El archivo está vacío o es demasiado grande")
        with self.app.candado_tarea:
            if self.app.tarea["estado"] == "trabajando":
                raise Invalido("Ya se está trayendo un Excel")
            self.app.tarea = {"estado": "trabajando", "texto": "Recibiendo el archivo…", "avance": 1}
        try:
            fd, tmp = tempfile.mkstemp(suffix=".xlsx")
            with os.fdopen(fd, "wb") as f:
                falta = n
                while falta:
                    x = self.rfile.read(min(falta, 1 << 20))
                    if not x:
                        raise ConnectionError
                    f.write(x); falta -= len(x)
        except BaseException:
            self.app.tarea = {"estado": "error", "error": "El archivo no llegó completo. Intenta otra vez"}
            raise
        self._leido = True
        threading.Thread(target=self.app.importar, args=(quien, tmp), daemon=True).start()
        self._enviar(200, {"ok": 1})


class Servidor(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = not sistema.WIN      # en Windows, reusar permitiría dos copias a la vez

    def handle_error(self, request, client_address):
        pass


def crear(app, puerto=None, host="0.0.0.0"):
    s = Servidor((host, sistema.PUERTO if puerto is None else puerto), Pedido)
    s.app = app
    return s
