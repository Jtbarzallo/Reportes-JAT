"""Servidor local: la PC de Jorge guarda los datos y los demás entran con el navegador."""
import contextlib, datetime as dt, json, os, re, tempfile, threading, time, traceback
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import avisos, crear_guia, devoluciones, etiqueta, excel, fichas, impresion, llenado, mensajes, oneview, reglas, sistema, pendientes, lugar
from .datos import Base, Conflicto, Invalido
from .guias import AUTO, Guias, buscar_carpetas
from .sinc import Sincronizador, buscar_excel
from .modulos import DESPACHO, FACTURA, SECCIONES, TABLAS

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
ARCHIVOS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"), "/estilo.css": ("estilo.css", "text/css"), "/tecnodigi.png": ("tecnodigi.png", "image/png"), "/firma.png": ("firma.png", "image/png")}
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
        self.por_crear = {}                    # guía preparada por cada persona, hasta que el transporte da el número
        self.candado_tarea = threading.Lock()
        self.vivo, self.cotejar_ya = True, False
        self.vigia, self.rides_no = {}, set()
        self.revision, self.candado_rev = {"estado": "nada", "cuando": 0, "problemas": []}, threading.Lock()
        self._por_imprimir, self._por_llenar, self._estado = (None, 0), (None, 0), (None, {})
        self.notas = llenado.Notas(self.base)
        self.act = {"estado": "nada"}          # actualizaciones: nada, buscando, aldia, hay, bajando, cerrando o mal
        self._hallada, self._act_visto, self.debe_cerrar = None, 0, False
        self.candado_act = threading.Lock()
        self.guias = Guias(self.base, self.datos)
        self.sinc = Sincronizador(self.base, self.datos, self.docs)
        self.sinc.retener = self.retenidas
        self.avisos, self.wa = [], {}
        self.devoluciones = devoluciones.Devoluciones(self.base, self.datos)

    def por_imprimir(self):
        """Cuántas faltan. Se recuerda mientras nada cambie: la pantalla lo pregunta cada 4 segundos."""
        v = self.base.version
        if self._por_imprimir[0] != v:
            n = len(impresion.fila(self.base))
            self._por_imprimir = (self.base.version, n)
        return self._por_imprimir[1]

    def estado(self):
        """Lo que la barra de arriba muestra: solo datos reales, nada inventado."""
        v = self.base.version
        if self._estado[0] != v:
            b = self.base
            un = lambda sql: (b.q(sql) or [{"x": None}])[0]["x"]
            self._estado = (v, {"facturas": un("SELECT count(*) x FROM facturas"), "oneview": un("SELECT max(cuando) x FROM historial WHERE accion='oneview'")})
        g, s = self.guias.resultado, self.sinc.estado()
        vg = self.vigia if time.time() - self.vigia.get("cuando", 0) < 3 * self.vigia.get("proximo", 300) + 60 else {}      # si el navegador se cerró, no se muestra
        return self._estado[1] | {"revision": self.revision, "vigia": vg, "guias": g and g.get("cuando"), "guias_auto": self.base.ajuste("guias_auto") != "0", "alertas": self.notas.alertas(), "avisos": len(self.avisos),
                                  "wa": {"leido": self.base.ajuste("wa_leido"), "faltan": self.notas.por_leer(), "quitados": self.base.ajuste("wa_no", [])} | (self.wa if time.time() - self.wa.get("cuando", 0) < 180 else {}), "excel": {"conectado": bool(s["ruta"]), "cuando": s["cuando"], "error": s["error"], "espera": bool(s["espera"])}}

    def por_llenar(self):
        v = self.base.version
        if self._por_llenar[0] != v:
            self._por_llenar = (v, len(llenado.pendientes(self.base)[0]))
        return self._por_llenar[1]

    def buscar_notas(self):
        """Lo nuevo de Alertas JAT. Solo lee su historial; un mensaje raro no puede detener el programa."""
        try:
            return self.notas.actualizar()
        except Exception:
            sistema.anotar_error("notas: " + traceback.format_exc())
            return 0

    def revisar(self, avance=None):
        """Lee el Excel en línea y los PDF de OneDrive, y dice con qué no pudo. Hasta terminar no se dice qué facturas faltan."""
        b, mal = self.base, []
        t = self.sinc.leer()
        if not self.sinc.ruta:
            mal.append({"que": "excel", "texto": "Falta conectar el Excel que llenan todos los días: sin él no sé qué ya está hecho"})
        elif t:
            mal.append({"que": "excel", "texto": "Excel en línea: " + t})
        c = b.ajuste("carpeta_guias")
        if not c:
            mal.append({"que": "guias", "texto": "Falta elegir la carpeta de OneDrive con los PDF de las guías"})
        elif not os.path.isdir(c):
            mal.append({"que": "guias", "texto": "No encuentro la carpeta de las guías. ¿La movieron o OneDrive está cerrado?"})
        else:
            self.guias.automatico(True, avance)
            for f in pendientes.lista(b, self.guias)[:200]:          # deja leídas las direcciones: la pantalla no espera
                f["guia"] and self.guias.destinos(f["cliente"])
            self.llenar_reporte()
        try:
            self.notas.llenar_solo()
        except Exception:                                     # un mensaje raro no detiene lo demás
            sistema.anotar_error("llenar con WhatsApp: " + traceback.format_exc())
        self.llenar_online()                                  # aunque no haya carpeta de guías, WhatsApp sí sirve
        self.avisos = avisos.revisar(b, self.guias, self.notas, self.sinc.ve)
        if n := self.sinc.estado()["rechazadas"]:
            mal.append({"que": "excel", "texto": f"{n} datos no entraron en el Excel en línea aunque los puse tres veces. Mira si alguien lo tiene abierto"})
        if sistema.onedrive_apagado():
            mal.insert(0, {"que": "onedrive", "texto": "OneDrive está cerrado en la computadora principal: lo nuevo de la nube no ha bajado. Ábrelo y revisa otra vez"})
        return mal

    def retenidas(self):
        """Lo que puso WhatsApp no sube al Excel hasta leer la guía, que puede corregirlo, o hasta los dos días. Las observaciones suben ya."""
        r, wa = set(), lugar.de_whatsapp(self.base)
        if not wa:
            return r
        nuevo = (dt.date.today() - dt.timedelta(days=1)).isoformat()
        en = {"despachos": {x["id"]: x for x in self.base.reporte()}, "online": {x["id"]: x for x in self.base.q("SELECT * FROM online WHERE fecha>=?", (dt.date.today() - dt.timedelta(days=60)).isoformat())}}
        for (t, i, c), v in wa.items():
            x = en[t].get(i)
            if x and c != "observaciones" and x[c] == v and (x["fecha"] or "9") >= nuevo and not (x["guia"] and (t, i) in self.guias.vistas):
                r.add((t, i, c))
        return r

    def buscar(self, texto, tope=20):
        """El buscador del Inicio: Reporte y Ventas online, la más nueva primero, con lo que se ve en el Excel."""
        pal = reglas.busca(texto).split()[:8]
        if len("".join(pal)) < 2:
            return {"total": 0, "filas": []}
        r = []
        for x in self.base.reporte():
            if all(p in x["_b"] for p in pal):
                r.append({"id": x["id"], "tabla": "despachos", "secuencial": x["secuencial"], "cliente": x["cliente"], "fecha": x["fecha"] or x["fecha_guia"], "observaciones": x["observaciones"], "anulada": bool(x["anulada"])} | {k: x[k + "_f"] for k in ("direccion", "ciudad", "transporte", "guia", "peso", "bultos")})
        for x in self.base.q("SELECT * FROM online"):
            if all(p in x["busca"] for p in pal):
                r.append({"tabla": "online", "secuencial": x["serie"], "anulada": False} | {k: x[k] for k in ("id", "cliente", "fecha", "observaciones", "direccion", "ciudad", "transporte", "guia", "peso", "bultos")})
        r.sort(key=lambda x: (x["fecha"] or "", x["secuencial"] or ""), reverse=True)
        n = pal[0] if len(pal) == 1 and pal[0].isdigit() else ""
        if n:                                                 # el número exacto de factura, primero
            r.sort(key=lambda x: (re.search(r"(\d+)\D*$", x["secuencial"] or "") or [0, ""])[1].lstrip("0") != n.lstrip("0"))
        for x in r[:tope]:
            for k, v in (self.sinc.ve.get(x["tabla"], {}).get(x["id"]) or (0, {}))[1].items():
                if k in ("direccion", "ciudad", "guia", "peso", "bultos") and not excel.vacia(v):
                    x[k] = v if isinstance(v, (int, float)) else reglas.limpio(v)
        return {"total": len(r), "filas": r[:tope]}

    def llenar_reporte(self):
        """A lo que tiene guía hecha se le pone la dirección, ciudad, peso y bultos que falten, leídos de la guía."""
        h = {i: set(c) for i, (_, c) in (self.sinc.huecos or {}).get("despachos", {}).items()}
        v = (self.base.version, len(self.guias._lista), max((a[1] for a in self.guias._lista), default=0), self.sinc.e.get("cuando"))
        if v != getattr(self, "_reporte_visto", None):
            todo = lugar.completar_reporte(self.base, self.guias, h)
            self._reporte_visto = (self.base.version, *v[1:]) if todo else None

    def llenar_online(self):
        """La hoja Ventas online se llena sola. Si no cambió nada desde la última vez, no hace nada."""
        v = (self.base.version, len(self.guias._lista), max((a[1] for a in self.guias._lista), default=0))
        if v != getattr(self, "_online_visto", None):
            n, todo = lugar.completar(self.base, self.guias, self.notas.lector())
            self._online_visto = (self.base.version, *v[1:]) if todo else None

    def cotejar_solo(self):
        """Cada 2 minutos, y al abrir Pendientes. Una revisión a la vez."""
        if not self.candado_rev.acquire(blocking=False):
            return
        avance = {}
        try:
            self.revision = self.revision | {"estado": "trabajando", "avance": avance}
            mal = self.revisar(avance)
        except Exception:
            sistema.anotar_error("cotejo automático: " + traceback.format_exc())
            mal = [{"que": "guias", "texto": "No pude terminar de revisar OneDrive. Sigo intentando"}]
        finally:
            self.candado_rev.release()
        self.revision = {"estado": "listo", "cuando": time.time(), "problemas": mal}

    # ------------------------------------------------------- actualizaciones
    def buscar_act(self, obligar=False):
        """Mira si hay versión nueva. Sola, una vez cada 6 horas; con el botón, siempre."""
        with self.candado_act:
            if self.act["estado"] in ("bajando", "cerrando") or not obligar and time.time() - self._act_visto < 6 * 3600:
                return self.act
            self._act_visto = time.time()
            try:
                x = self._hallada = sistema.buscar_version()
                self.act = {"estado": "hay", "version": x["version"], "novedades": x["novedades"]} if x else {"estado": "aldia"}
            except Exception as e:
                sistema.anotar_error(f"buscar versión: {e!r}")
                self._act_visto = time.time() - 5.5 * 3600          # sin internet: vuelve a mirar en media hora
                self.act = {"estado": "mal", "error": "No pude revisar si hay una versión nueva. Mira si hay internet e intenta otra vez"}
            return self.act

    def actualizar(self):
        """Baja la versión nueva y pide cerrar el programa; al cerrarse se reemplaza y se abre solo."""
        with self.candado_act:
            if self.act["estado"] in ("bajando", "cerrando"):
                return self.act
            if not self._hallada:
                raise Invalido("No hay una versión nueva")
            if self.tarea["estado"] == "trabajando":
                raise Invalido("Espera a que termine lo que se está trayendo")
            x, self.act = self._hallada, {"estado": "bajando", "version": self._hallada["version"], "avance": 0}

        def bajar():
            try:
                sistema.instalar_version(x, lambda p: self.act.update(avance=p))
                self.act = {"estado": "cerrando", "version": x["version"]}
                time.sleep(2.5)                  # para que la pantalla alcance a saberlo
                self.debe_cerrar = True
            except Exception as e:
                sistema.anotar_error(f"actualizar: {e!r}")
                self.act = {"estado": "mal", "version": x["version"], "novedades": x["novedades"], "error": "No se pudo descargar. Tu programa sigue igual. Intenta otra vez"}
        threading.Thread(target=bajar, daemon=True).start()
        return self.act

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
            self.tarea = {"estado": "error", "error": "No se pudo conectar. Tu Excel no se cambió"}

    def vigilar(self):
        n = 0
        while self.vivo:
            time.sleep(5)
            n += 1
            try:
                self.sinc.ciclo()
            except Exception:
                sistema.anotar_error(traceback.format_exc())
            if n % 4 == 1:
                self.buscar_notas()
            if n % 24 == 2 or self.cotejar_ya:          # cada 2 minutos, y al llegar facturas nuevas
                self.cotejar_ya = False
                threading.Thread(target=self.cotejar_solo, daemon=True).start()
            if n % 12 == 1:
                threading.Thread(target=self.buscar_act, daemon=True).start()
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
        papel = {x["secuencial"]: x for x in self.base.q("SELECT * FROM impresas WHERE estado='impresa'")}
        return {"total": len(filas), "desde": n, "filas": [{k: v for k, v in f.items() if k != "busca"} | {"impresa": (papel.get(f["secuencial"]) or {}).get("cuando")} for f in filas[n:n + 100]],
                "ultima": oneview.PRINCIPAL + f"{num[-1]:09d}" if num else "", "saltos": [oneview.PRINCIPAL + f"{x:09d}" for x in saltos[::-1]],
                "recientes": sum(1 for x in saltos if x > num[-1] - 300), "version": self.base.version}

    def transportes(self):
        c = {}
        for r in self.base.reporte():
            if r["transporte_f"]:
                c[r["transporte_f"]] = c.get(r["transporte_f"], 0) + 1
        return sorted(c, key=lambda k: -c[k])

    # ---------------------------------------------------- series de teclados
    @staticmethod
    def _serie(t):
        """Como se lee en el papel: sin guiones al inicio, sin espacios y con el cero tachado como cero."""
        return re.sub(r"\s+", "", re.sub("[ØøΦφɸ¢]", "0", reglas.limpio(t))).strip("-–—•.,;:'\"").upper()

    def buscar_serie(self, texto, cuantas=12):
        """La serie completa o su final (en la factura se anota YHZZ99032 y la serie es 21YHZZ99032). Primero las libres."""
        t = self._serie(texto)
        if len(t) < 3:
            return []
        formas = [t]
        m = re.fullmatch(r"(.*?[A-Z]{3})([0-9OIL]{5})", t)          # O por 0, I o L por 1 en la parte de números
        if m:
            formas.append(m[1] + m[2].translate(str.maketrans("OIL", "011")))
        for x in dict.fromkeys(formas):
            f = self.base.q("SELECT id, teclado, serie, numero, factura, cliente, envio, UPPER(REPLACE(serie,' ','')) s FROM series "
                            "WHERE serie IS NOT NULL AND (substr(UPPER(REPLACE(serie,' ','')), ?)=? OR UPPER(serie)||COALESCE(numero,'')=?) ORDER BY id DESC LIMIT 400", -len(x), x, x)
            if f:
                exacta = [y for y in f if y["s"] == x or (y["serie"] + (y["numero"] or "")).upper() == x and len(y["s"]) < 6]
                f = exacta or f
                f.sort(key=lambda y: bool(y["factura"] or y["cliente"]))
                return f[:cuantas]
        return []

    def _enlazar(self, quien, id, sec):
        """Escribe factura, cliente y fecha de envío, como en la hoja SERIES YAMAHA."""
        b = self.base
        f = b.q("SELECT f.cliente, (SELECT MAX(fecha_guia) FROM despachos WHERE factura_id=f.id) g FROM facturas f WHERE secuencial=?", sec)
        b.cambiar(quien, "series", id, "factura", sec)
        if f:
            b.cambiar(quien, "series", id, "cliente", f[0]["cliente"])
            b.cambiar(quien, "series", id, "envio", f[0]["g"] or dt.date.today().isoformat())

    def poner_serie(self, quien, despacho, texto, id=None, mover=False, teclado=None):
        """Una o varias series a la vez. Lo que no se puede poner solo, se devuelve para preguntar."""
        b, sal = self.base, {"puestas": [], "varias": [], "ocupadas": [], "faltan": []}
        with b.candado:
            r = b.linea(despacho)
            if not r:
                raise Invalido("Esa factura ya no existe")
            if id:
                f = b.q("SELECT id, teclado, serie, numero, factura, cliente, envio FROM series WHERE id=?", id)
                pedidas = [(x["serie"], [x]) for x in f]
                if not f:
                    raise Invalido("Esa serie ya no existe")
            else:
                t = reglas.limpio(texto)
                if not self._serie(t):
                    raise Invalido("Escribe la serie")
                junta = re.sub(r"\b21\s+(?=[A-Za-z])", "21", t)
                partes = [t] if len(re.findall(r"[^\s,;]+", junta)) == 1 or self.buscar_serie(t) else [x for x in re.split(r"[\s,;]+", junta) if len(self._serie(x)) >= 3]
                pedidas = [(self._serie(x), self.buscar_serie(x)) for x in dict.fromkeys(partes)]
            for s, f in pedidas:
                libres = [x for x in f if not x["factura"] and not x["cliente"]]
                if any(x["factura"] == r["secuencial"] for x in f) and not libres:
                    raise Invalido(f"La serie {s} ya está en esta factura") if len(pedidas) == 1 else Invalido(f"La serie {s} ya está en esta factura. Las demás sí se guardaron" if sal["puestas"] else f"La serie {s} ya está en esta factura")
                if len(libres) == 1 or id and (libres or mover):
                    x = (libres or f)[0]
                    self._enlazar(quien, x["id"], r["secuencial"]); sal["puestas"].append(x)
                elif len(libres) > 1:
                    sal["varias"].append({"serie": s, "opciones": libres})
                elif f:
                    sal["ocupadas"].append({"serie": s, **{k: f[0][k] for k in ("id", "teclado", "factura", "cliente", "envio")}, "completa": f[0]["serie"]})
                elif teclado:
                    n = b.crear(quien, "series", {"teclado": teclado.upper(), "serie": s, "ingreso": dt.date.today().isoformat()})
                    self._enlazar(quien, n, r["secuencial"]); sal["puestas"].append({"id": n, "teclado": teclado.upper(), "serie": s})
                else:
                    sal["faltan"].append(s)
        return sal

    def crear_series(self, quien, filas):
        """Ingreso de teclados nuevos, uno o cientos. Las repetidas se avisan y no se duplican."""
        b, ids, rep, mal = self.base, [], [], []
        with b.candado:
            conocidos = {x["teclado"] for x in b.q("SELECT DISTINCT teclado FROM series")}
            for n, d in enumerate(filas[:3000], 1):
                d = {k: d.get(k) for k in (c.id for c in TABLAS["series"])}
                d["serie"] = re.sub("[Øø]", "0", reglas.limpio(d["serie"] or "")).upper() or None
                d["teclado"] = reglas.limpio(d["teclado"] or "").upper() or None
                sec = None
                try:
                    if d["factura"]:
                        sec = d["factura"] = self.factura_completa(d["factura"])
                    i = b.crear(quien, "series", d)
                    if sec and not d["cliente"]:
                        self._enlazar(quien, i, sec)
                    ids.append(i)
                except Invalido as e:
                    (rep if "ya está registrada" in str(e) else mal).append(str(e) if "ya está registrada" in str(e) else f"Fila {n}: {e}")
            nuevos = sorted({x["teclado"] for x in b.q("SELECT DISTINCT teclado FROM series")} - conocidos - {None})
        return {"ids": ids, "repetidas": rep, "mal": mal, "teclados_nuevos": nuevos}

    def factura_completa(self, t):
        """99628 se guarda como FAC-000-001-101-000099628. Un egreso u otro texto queda igual."""
        t = " ".join(reglas.limpio(t).split())
        m = re.fullmatch(r"(?:FAC[- ]*)?(?:(?:000-)?001-101-)?0*([1-9]\d{3,5})", t, re.I)
        if m:
            sec = oneview.PRINCIPAL + m[1].zfill(9)
            if self.base.q("SELECT 1 FROM facturas WHERE secuencial=?", sec):
                return sec
            if t.isdigit():
                raise Invalido(f"La factura {t} no está en Tabla facturas. Pégala ahí primero")
        return t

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
                return self._enviar(200, {"yo": yo, "version": sistema.VERSION, "imprimir": app.por_imprimir(), "llenar": app.por_llenar(), "estado": app.estado(), "vacio": not b.q("SELECT 1 FROM facturas LIMIT 1"),
                    "secciones": {k: {"titulo": s["titulo"], "uno": s["uno"], "exige": s["exige"], "clave": s["clave"], "campos": [c.publico() for c in s["campos"]]} for k, s in SECCIONES.items()},
                    "factura": [c.publico() for c in FACTURA], "despacho": [c.publico() for c in DESPACHO],
                    "transportes": app.transportes(), "recuperada": b.recuperada if yo["jefe"] else None})
            if ruta == "pulso":
                return self._enviar(200, {"version": b.version, "guias": app.guias.por_revisar(), "imprimir": app.por_imprimir(), "llenar": app.por_llenar(), "estado": app.estado()})
            if ruta == "reporte":
                return self._enviar(200, app.reporte(p))
            if ruta == "llenar":
                f, solo = llenado.pendientes(b)
                return self._enviar(200, {"filas": f, "solo_guia": solo, "frecuentes": llenado.frecuentes(b), "alertas": app.notas.alertas(), "version": b.version})
            if ruta == "llenar/ficha":
                return self._enviar(200, app.notas.ficha(int(p["id"])))
            if ruta == "imprimir":
                return self._enviar(200, {"filas": impresion.fila(b), "hechas": impresion.hechas(b), "version": b.version})
            if ruta == "guia/pdf":
                t = "online" if p.get("tabla") == "online" else "despachos"
                x = b.q("SELECT serie, guia FROM online WHERE id=?", int(p["id"])) if t == "online" else b.q("SELECT f.secuencial AS serie, d.guia FROM despachos d JOIN facturas f ON f.id=d.factura_id WHERE d.id=?", int(p["id"]))
                r = x and app.guias.pdf(x[0]["serie"], x[0]["guia"])
                if not r:
                    raise Invalido("No encontré el PDF de esa guía en tu carpeta de OneDrive")
                try:
                    with open(r, "rb") as f:
                        return self._enviar(200, f.read(), "application/pdf")
                except OSError:
                    raise Invalido("OneDrive todavía no baja ese PDF. Intenta otra vez en un momento")
            if ruta == "buscar":
                return self._enviar(200, app.buscar(str(p.get("texto") or "")[:100]))
            if ruta == "pendientes":
                if not app.revision["cuando"]:              # recién encendido: que la revisión empiece ya
                    app.cotejar_ya = True
                return self._enviar(200, {"filas": pendientes.lista(b, app.guias), "avisos": app.avisos, "estado": app.estado(), "version": b.version})
            if ruta == "devoluciones":
                dv = app.devoluciones
                x = {"conectado": bool(dv.ruta), "archivo": os.path.basename(dv.ruta), "copia": dv.ruta == dv.copia, "filas": [], "error": "", "lector": bool(etiqueta.lector())}
                try:
                    x["filas"] = dv.buscar(p["texto"][:100]) if p.get("texto") else dv.pendientes()
                except Invalido as e:
                    x["error"] = str(e)
                return self._enviar(200, x)
            if ruta == "devoluciones/archivos":
                jefe()
                return self._enviar(200, {"archivos": devoluciones.buscar_excel(sistema.carpetas_onedrive())})
            if ruta == "facturas":
                return self._enviar(200, app.facturas(p))
            if ruta == "linea":
                r = b.linea(int(p["id"]))
                if not r:
                    raise Invalido("Esa línea ya no existe")
                return self._enviar(200, app.publica(r) | {"guias": sum(1 for x in b.reporte() if x["factura_id"] == r["factura_id"])})
            if ruta == "lista" and p.get("tabla") in SECCIONES:
                hoja, n = p.get("orden") == "excel", p.get("desde", "0")
                t, f = b.lista(p["tabla"], p.get("texto", ""), -1 if n == "fin" else int(n), 100, p.get("filtro", ""), hoja)
                return self._enviar(200, {"total": t, "desde": max(0, t - 100) if n == "fin" else int(n), "filas": f, "version": b.version})
            if ruta == "guia/datos":
                return self._enviar(200, crear_guia.datos(b, int(p.get("id") or 0), p.get("tabla", "despachos")))
            if ruta == "guia/rapida":
                i = int(p.get("id") or 0)
                return self._enviar(200, lugar.online(b, app.notas.lector(), -i) if i < 0 else lugar.elegir(b, app.guias, i, app.notas.lector()))
            if ruta == "oneview/fallo":
                try:
                    with open(os.path.join(app.datos, "OneView para Claude.html"), encoding="utf-8") as g:
                        return self._enviar(200, {"pagina": g.read()})
                except OSError:
                    raise Invalido("No hay ninguna página guardada")
            if ruta == "guia/clientes":
                return self._enviar(200, {"filas": crear_guia.buscar_clientes(b, p.get("texto", ""))})
            if ruta == "guia/pendiente":
                if quien not in app.por_crear:
                    raise Invalido("No hay una guía preparada. En el Reporte toca Crear guía")
                x = app.por_crear[quien][-1]
                ya = b.q(f"SELECT guia FROM {x['tabla']} WHERE id=?", x["id"])
                if ya and ya[0]["guia"]:
                    raise Invalido(f"{x['documento']} ya tiene la guía {ya[0]['guia']}. Prepara la siguiente en Reporte JAT con Crear guía")
                return self._enviar(200, x)
            if ruta == "serie/buscar":
                return self._enviar(200, {"filas": app.buscar_serie(p.get("texto", ""))})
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
            if ruta == "actualizacion":
                jefe(); return self._enviar(200, app.act | {"actual": sistema.VERSION})
            if ruta == "guias":
                return self._enviar(200, {"carpeta": b.ajuste("carpeta_guias"), **app.guias.estado, "resultado": app.guias.resultado, "auto": b.ajuste("guias_auto") != "0",
                    "solas": b.q("SELECT h.cuando, h.despues AS guia, h.nombre, h.tabla, h.fila FROM historial h WHERE h.quien=? AND h.campo='guia' AND NOT h.deshecho ORDER BY h.id DESC LIMIT 30", AUTO)})
            if ruta == "guias/buscar":
                jefe(); return self._enviar(200, {"carpetas": buscar_carpetas(sistema.carpetas_onedrive())})
            if ruta == "linea/buscar":
                jefe(); return self._enviar(200, {"archivos": [{"ruta": r, "cuando": t} for t, r in buscar_excel(sistema.carpetas_onedrive())]})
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
        if ruta == "devoluciones/subir":
            jefe()
            n = int(self.headers.get("Content-Length") or 0)
            if not 0 < n <= 60_000_000:
                raise Invalido("El archivo está vacío o es demasiado grande")
            x = self.rfile.read(n)
            self._leido = True
            if len(x) != n:
                raise Invalido("El archivo no llegó completo. Intenta otra vez")
            app.devoluciones.subir(x)
            return self._enviar(200, {"ok": 1})
        if ruta == "devoluciones/etiqueta":
            n = int(self.headers.get("Content-Length") or 0)
            if yo["solo_ver"]:
                raise SinPermiso("Tu usuario es solo para ver")
            if not 0 < n <= 20_000_000:
                raise Invalido("El archivo está vacío o es demasiado grande")
            x = self.rfile.read(n)
            self._leido = True
            app.devoluciones.poner_etiqueta(int(p["id"]), x)
            return self._enviar(200, {"ok": 1})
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
            app.cotejar_ya = True
            return self._enviar(200, oneview.guardar(b, quien, d["filas"] if "filas" in d else oneview.filas_de_texto(str(d["texto"]))))
        if ruta == "oneview/vigia":
            # lo manda el Navegador JAT cada 5 minutos, con la lista leída de OneView si pudo
            x = {"estado": str(d.get("estado") or "")[:20], "proximo": max(10, min(int(d.get("proximo") or 300), 3600)), "cuando": time.time()}
            r = None
            if d.get("filas"):
                r = oneview.guardar(b, "OneView automático", list(d["filas"])[:3000])
                if r.get("muestra") or r.get("incompletas"):
                    x["estado"], r = "revisar", None
                else:
                    x["nuevas"] = len(r["nuevas"]); app.cotejar_ya = True
            app.vigia = x | {"ultima_nueva": app.vigia.get("ultima_nueva")} | ({"ultima_nueva": time.time()} if x.get("nuevas") else {})
            return self._enviar(200, {"nuevas": [f["secuencial"] for f in r["nuevas"]] if r else [], "online": len(r["online"]) if r else 0, "imprimir": app.por_imprimir()})
        if ruta == "oneview/faltan":
            return self._enviar(200, {"facturas": fichas.faltan(b, app.rides_no)})
        if ruta == "oneview/ride":                       # lo trae solo el Navegador JAT; pide esa factura y tiene que ser esa
            import base64
            x, n = base64.b64decode(str(d["pdf"])), fichas.numero(str(d["sec"]))
            y = oneview.leer_ride(x)
            if not y or y["numero"] != n:
                app.rides_no.add(n); return self._enviar(200, {"estado": "no_es"})
            return self._enviar(200, oneview.guardar_ride(b, fichas.SOLO, x))
        if ruta == "oneview/fallo":                      # para corregir con datos: la página que no se entendió, sin la llave de sesión
            app.rides_no |= {fichas.numero(str(s)) for s in list(d.get("facturas") or [])[:20]} if d.get("estado") == "no-esta" else set()
            t = re.sub(r'(?i)(CSRFToken"?[^>]{0,40}value=")[^"]*', r"\1", str(d.get("pagina") or ""))[:400_000]
            with open(os.path.join(app.datos, "OneView para Claude.html"), "w", encoding="utf-8") as g:
                g.write(t + "\n<!-- JAT " + json.dumps({"estado": d.get("estado"), "pasos": d.get("pasos")}, ensure_ascii=False).replace("--", "- ") + " -->")
            return self._enviar(200, {"ok": 1})
        if ruta == "devoluciones/abrir":
            dv = app.devoluciones
            return self._enviar(200, dv.ficha(int(d["id"]) if d.get("id") else dv.abrir(quien, str(d["clave"])), app.guias, app.notas.lector()))
        if ruta == "devoluciones/guardar":
            app.devoluciones.guardar(int(d["id"]), dict(d["campos"]))
            return self._enviar(200, app.devoluciones.ficha(int(d["id"]), app.guias, app.notas.lector()))
        if ruta == "devoluciones/aprender":
            app.devoluciones.aprender(str(d.get("transporte")), dict(d["fijos"]))
            return self._enviar(200, {"ok": 1})
        if ruta == "devoluciones/fijos":
            b.poner_ajuste("devoluciones_fijos", {k: " ".join(str(d[k]).split())[:80] for k in devoluciones.FIJOS if str(d.get(k) or "").strip()})
            return self._enviar(200, {"ok": 1})
        if ruta == "pendientes/revisar":
            threading.Thread(target=app.cotejar_solo, daemon=True).start()
            return self._enviar(200, {"ok": 1})
        if ruta == "whatsapp/solo":
            x = app.notas.chat_abierto(d)
            app.wa = x | {"cuando": time.time()}
            app.cotejar_ya = app.cotejar_ya or bool(x["nuevas"])
            return self._enviar(200, x)
        if ruta == "whatsapp/no":
            app.notas.quitar_chat(str(d["chat"]), bool(d.get("quitar", True)))
            return self._enviar(200, {"ok": 1})
        if ruta in ("avisos/bien", "avisos/corregir"):
            a = next((x for x in app.avisos if x["huella"] == d.get("huella")), None)
            if ruta == "avisos/bien":
                avisos.aceptar(b, d["huella"])
            else:
                avisos.corregir(b, app.sinc, quien, a)
            app.avisos = [x for x in app.avisos if x is not a]
            return self._enviar(200, {"ok": 1})
        if ruta == "pendientes/mensaje":
            return self._enviar(200, lugar.pegar(b, quien, app.notas.lector(), abs(int(d["id"])), str(d.get("texto") or "")))
        if ruta == "pendientes/no-es":
            with b.candado:
                b.poner_ajuste("guias_no", json.dumps((json.loads(b.ajuste("guias_no") or "[]") + [f"{int(d['id'])}:{str(d['guia'])[:40]}"])[-500:]))
            return self._enviar(200, {"ok": 1})
        if ruta == "imprimir/marcar":
            return self._enviar(200, impresion.marcar(b, quien, list(d["facturas"]), d.get("estado")))
        if ruta == "mensajes/leer":
            x = mensajes.leer(b, d)
            # los que nombran una factura quedan como nota, para verlos al llenarla
            n = app.notas.anotar(d["mensajes"] if "mensajes" in d else mensajes.separar(str(d.get("texto") or "")[:400000]), "WhatsApp")
            return self._enviar(200, x | {"notas": n})
        if ruta == "llenar/guardar":
            return self._enviar(200, app.notas.guardar(quien, int(d["id"]), dict(d["campos"]), dict(d["antes"])))
        if ruta == "llenar/notas":
            return self._enviar(200, {"nuevas": app.buscar_notas()})
        if ruta == "mensajes/guardar":
            return self._enviar(200, mensajes.guardar(b, quien, list(d["cambios"])))
        if ruta == "oneview/quitar":
            return self._enviar(200, {"quitadas": oneview.quitar(b, quien, [int(x) for x in d["facturas"]], [int(x) for x in d["online"]])})
        if ruta == "cambiar":
            t = d["tabla"]
            if t == "facturas" and d["campo"] not in ("cliente", "agente", "evento", "saldo", "fecha"):
                raise Invalido("Ese dato viene de OneView")
            if t not in TABLAS:
                raise Invalido("Esa sección no existe")
            v = d.get("valor")
            if t == "series" and d["campo"] == "factura":
                with b.candado:
                    v = app.factura_completa(v) if str(v or "").strip() else None
                    if b.cambiar(quien, t, int(d["id"]), "factura", v, antes=d.get("antes")):
                        if v:
                            app._enlazar(quien, int(d["id"]), v)
                        else:
                            app.quitar_serie(quien, int(d["id"]))
            else:
                b.cambiar(quien, t, int(d["id"]), d["campo"], v, antes=d.get("antes"))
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
            x = app.poner_serie(quien, int(d["id"]), str(d.get("serie") or ""), int(d["serie_id"]) if d.get("serie_id") else None, bool(d.get("mover")), str(d.get("teclado") or "").strip())
            return self._enviar(200, x | {"fila": app.publica(b.linea(int(d["id"])))})
        if ruta == "guia/preparar":
            x = crear_guia.preparar(b, quien, d)
            if x["documento"].startswith("FAC"):
                impresion.sigue(b, x["documento"], quien)
            app.por_crear[quien] = [y for y in app.por_crear.get(quien, []) if y["documento"] != x["documento"]][-30:] + [x]
            return self._enviar(200, {"id": x["id"], "pdf": crear_guia.nombre_pdf(x["documento"], x["cliente"])})
        if ruta == "guia/creada":
            return self._enviar(200, crear_guia.creada(b, quien, app.por_crear.get(quien), d["guia"], str(d.get("destino") or ""), str(d.get("documento") or "")))
        if ruta == "serie/crear":
            return self._enviar(200, app.crear_series(quien, list(d["filas"])))
        if ruta == "serie/quitar":
            app.quitar_serie(quien, int(d["id"])); return self._enviar(200, {"ok": 1})
        jefe()
        if ruta == "ajustes":
            n = " ".join(str(d["mi_nombre"]).split())[:40]
            if not n:
                raise Invalido("Escribe tu nombre")
            b.poner_ajuste("mi_nombre", n); return self._enviar(200, {"ok": 1})
        if ruta == "actualizacion/buscar":
            return self._enviar(200, app.buscar_act(obligar=True) | {"actual": sistema.VERSION})
        if ruta == "actualizacion/instalar":
            return self._enviar(200, app.actualizar() | {"actual": sistema.VERSION})
        if ruta == "usuario":
            b.poner_usuario(d.get("nombre"), d.get("clave"), bool(d.get("solo_ver"))); return self._enviar(200, {"ok": 1})
        if ruta == "usuario/quitar":
            with b.cambio() as con:
                con.execute("DELETE FROM usuarios WHERE id=?", (int(d["id"]),))
            return self._enviar(200, {"ok": 1})
        if ruta == "devoluciones/excel":
            x = os.path.abspath(str(d["ruta"]).strip().strip('"'))
            if not x.lower().endswith(".xlsx") or not os.path.isfile(x):
                raise Invalido("No encuentro ese Excel")
            app.devoluciones.elegir(x); return self._enviar(200, {"ok": 1})
        if ruta == "guias/auto":
            b.poner_ajuste("guias_auto", "1" if d["si"] else "0"); app.cotejar_ya = bool(d["si"]); return self._enviar(200, {"ok": 1})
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
