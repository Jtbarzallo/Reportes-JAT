"""Coteja las guías PDF de la carpeta de OneDrive con las facturas. Solo lee los PDF: nunca los mueve, cambia ni borra."""
import collections, contextlib, datetime as dt, json, logging, os, re, threading, time

from . import reglas
from .datos import Invalido

logging.getLogger("pypdf").setLevel(logging.CRITICAL)
SEC = re.compile(r"(?:FAC-?)?(?:(\d{3})-)?(\d{3})-(\d{3})-?(0\d{6,8})(?!\d)")
AJENOS = re.compile(r"(?<![A-Z])(?!FAC)[A-Z]{3}[- ]?(?:\d{3}-){2,3}\d+")      # EGR-001-001-101-000023392 no es la factura 23392
GUIA = re.compile(r"(?<![A-Z0-9])LC\d{6,12}(?!\d)|(?<![\d-])7\d{8}(?![\d-])")
GRM = re.compile(r"(?<![A-Z0-9])GRM-\d{3}-\d{3}-\d{3}-\d{9}(?!\d)")
COMUNES = {"GUIA", "SERVIENTREGA", "LAAR", "FACTURA", "CIA", "LTDA", "PARA", "DESPACHO"}


DOC = re.compile(r"(?<![A-Z])(FAC|EGR|GRM)?[- ]*((?:\d{1,4}-){2,3})(\d{4,11})(?!\d)")
APARTE = re.compile(r"DEVOLUCI|DEVUELT|AJUSTE|REPOSICI|SERVICIO TECNICO|CONSTANCIA")
AUTO = "Cotejo automático"


def documentos(t):
    """Facturas y egresos de Ventas online, como los escriben: VENTAS ONLINE FAC-012-101-000003775, EGR-001-001-101-24892, FAC-00-011-101-000040449."""
    return list(dict.fromkeys((m[1] or "FAC", *[int(x) for x in m[2].strip("-").split("-")][-2:], int(m[3])) for m in DOC.finditer(reglas.busca(t).upper()) if int(m[3])))


def plano(t):
    """Como queda un texto en el nombre de un archivo: sin signos, para comparar."""
    return " ".join(re.findall(r"[A-Z0-9]+", reglas.busca(t).upper()))


def sin_numero(g):
    """Vacía, o un 0 puesto solo para llenar la casilla."""
    return not g or bool(re.fullmatch(r"\s*\d{1,5}\s*", str(g)))


def llave(sec):
    """FAC-000-001-101-000031621, FAC-001-001-101-000031621 y 001-101-31621 son la misma factura."""
    m = SEC.fullmatch((sec or "").strip().upper())
    # con 8 cifras falta un cero; con 7 pudo cortarse el final del número, así que no se adivina
    return (m[2], m[3], int(m[4])) if m and len(m[4]) >= 8 else None


def facturas_en(t):
    return [m[0] for m in SEC.finditer(AJENOS.sub(" ", t.upper()))]


def palabras(t):
    return {p for p in re.findall(r"[A-ZÑ]{4,}", reglas.busca(t).upper())} - COMUNES


def leer_pdf(ruta):
    """{guias, fechas, peso, bultos, facturas, palabras} según cómo escribe cada transporte."""
    from pypdf import PdfReader
    v, hojas = {"guias": [], "fechas": [], "peso": None, "bultos": None, "facturas": [], "palabras": [], "otro": ""}, []
    try:
        for p in PdfReader(ruta).pages[:30]:
            hojas.append((p.extract_text() or "").upper())
    except OSError:
        raise
    except Exception:
        return v
    t = "\n".join(hojas)
    v["guias"] = sorted(set(GUIA.findall(t)))
    if not v["guias"] and (g := sorted(set(GRM.findall(t)))):          # guía de remisión: la lleva Tecnodigi
        v["guias"] = g[:1]
        v["facturas"] = sorted(set(facturas_en(t)))
    else:
        v["facturas"] = sorted({x for x in facturas_en(t) if x.startswith("FAC")})
    if not v["guias"] and "CLAVE DE ACCESO" in t and "FACTURA" in t:
        v["otro"] = "Es una factura, no una guía"
    elif not t.strip():
        v["otro"] = "Es una foto"
    v["palabras"] = sorted(palabras(t))
    v["fechas"] = sorted({f for x in re.findall(r"\b\d{1,2}/\d{1,2}/\d{4}(?:\s+\d{1,2}:\d\d:\d\d\s*[AP]M)?|\b\d{1,2}[-/][A-Z]{3}[-/]\d{4}\b|\b\d{4}-\d{2}-\d{2}\b", t) if (f := reglas.fecha(x))})
    if any(g.startswith("LC") for g in v["guias"]):
        # LAAR: una hoja por pieza y el peso es de CADA pieza (10.83 kg × 3 = 32.5 kg)
        n = [int(x) for x in re.findall(r"\b\d{1,3}/(\d{1,3})\b(?!/)", re.sub(r"\d+/\d+/\d{4}", "", t))]
        p = [float(x) for x in re.findall(r"PESO:\s*(\d+(?:\.\d+)?)\s*KG", t)]
        if p and n and len(set(n)) == 1:
            v["bultos"] = f"{n[0]}/{n[0]}"
            v["peso"] = round(p[0] * n[0] if len(set(p)) == 1 else sum(p) if len(p) == n[0] else 0, 1) or None
    elif m := re.search(r"P\.F\.\|P\.VER\|PIEZAS\s*(\d+(?:[.,]\d+)?)\s*\|[^|]*\|\s*\d+/(\d{1,3})", t):
        # etiqueta antigua de Servientrega: peso total | peso volumen | pieza 1/n
        v["peso"], v["bultos"] = reglas.numero(m[1]), f"{m[2]}/{m[2]}"
    elif m := re.search(r"PESO\s*KG\s*(\d+(?:[.,]\d+)?)\s*\n", t):
        # etiqueta de Servientrega desde diciembre de 2026: "CL CIUDAD", piezas, …, "Peso Kg 9.00"
        v["peso"] = reglas.numero(m[1]) or None
        n = re.match(r"\s*CL [^\n]+\n\s*(\d{1,3})\s*\n", t)
        v["bultos"] = f"{n[1]}/{n[1]}" if n and n[1] != "0" else None
    elif v["guias"]:
        p = re.search(r"PESO \(KG\):\s*(\d+(?:[.,]\d+)?)", t)
        v["peso"] = reglas.numero(p[1]) if p else None
        n = re.search(r"PIEZAS:\s*(\d{1,3})\b", t)
        v["bultos"] = f"{n[1]}/{n[1]}" if n and n[1] != "0" else None
    return v


def destinatario(t):
    """A quién y a dónde fue la guía, en los cuatro formatos: tres de Servientrega y LAAR. {} si no se entiende."""
    ruc = ""
    if m := re.search(r"Nombre: *(\S[^\n]*)\n(?:[^\n]*\n)?? *Dir\.: *(.*?)\n *Tel[ée]fono: *([^\n]*)", t, re.S):
        c = re.search(r"DESTINATARIO\s*Destino:\s*([^\n]*?)\s*(?:Palet|\n)", t)
        nombre, dir_, tel, ciudad = m[1], m[2], m[3], c[1] if c else ""
        ruc = (re.search(r"CI / RUC: *([\w-]+)", t) or ["", ""])[1]
    elif m := re.search(r"DESTINATARIO\s*Nombre ([^\n]+)\nDirecci[óo]n\s*(.*?)\n *Destino ([^\n/]*)[^\n]*?Tel[ée]fonos? *([^\n]*)", t, re.S):
        nombre, dir_, ciudad, tel = m[1], m[2], m[3], m[4]
    elif m := re.match(r"\s*CL [^\n]+\n\s*\d+\s*\n[^\n]*\n([^\n]*)\n\s*\*\d{9}\*.*?Peso\s*Kg\s*[\d.,]+\s*\n([^\n]+)\n[^\n]*\n(.*?)\n\|[^\n]*\d:\d\d", t, re.S):
        nombre, tel, dir_ = m[2], re.sub(r"(?<=\d{7})-|-(?=-|$)", "/", m[1]), re.sub(r"(?m)^\s*REIMPRESO\s*$", "", m[3])
        ciudad = [x for x in t.split("\n") if x.strip()][-1]
    elif m := re.search(r"DESTINO: *([^\n]+)\n(.*?)\n?([^\n]*?) *TEL: *([\d /-]*)", t, re.S):
        nombre, tel, ciudad = m[1], m[4], m[3].strip()
        dir_ = "\n".join(x for x in m[2].split("\n") if not DOC.search(reglas.busca(x).upper()))         # la línea del comentario lleva la factura
        # LAAR pega la parroquia y el cantón: "EL EMPALMEQuevedo", "CUENCACuenca"
        ciudad = (re.match(r"([A-ZÁÉÍÓÚÑ. ]{3,}?)(?=[A-ZÁÉÍÓÚÑ][a-záéíóúñ])", ciudad) or [0, ciudad])[1]
    else:
        return {}
    l = lambda x: " ".join(str(x or "").split()).strip(" ,/-")
    if "TECNODIGI" in nombre.upper() or not l(dir_):              # nos la mandaron a nosotros
        return {}
    return {"nombre": l(nombre), "direccion": l(dir_), "ciudad": l(ciudad), "telefono": l(tel), "ruc": l(ruc)}


def _nom(t):
    return set(re.findall(r"[A-ZÑ]{3,}", reglas.busca(t or "").upper())) - {"CIA", "LTDA", "DEL", "LOS", "LAS"}


class Guias:
    def __init__(self, base, datos):
        self.vistas = set()                    # filas cuya guía ya se leyó: (tabla, id)
        self.base, self.archivo = base, os.path.join(datos, "guias_leidas_4.json")
        self.candado = threading.Lock()
        self.estado, self.resultado = {"estado": "nada"}, None
        self._vista, self._lista, self._dest, self._indice = None, [], {}, (None, {})
        self.leidas = {}
        with contextlib.suppress(OSError, ValueError):
            with open(self.archivo, encoding="utf-8") as f:
                # las que quedaron sin peso ni bultos se leen otra vez: puede ser un formato que antes no se entendía
                self.leidas = {k: v for k, v in json.load(f).items() if v[1].get("peso") or v[1].get("bultos") or not v[1].get("guias")}

    def empezar(self, dias=0):
        """En segundo plano, para no congelar la pantalla."""
        c = self.base.ajuste("carpeta_guias")
        if not c:
            raise Invalido("Primero elige la carpeta de las guías")
        if not os.path.isdir(c):
            raise Invalido("No encuentro la carpeta de las guías. ¿La movieron o OneDrive está cerrado?")
        if self.estado["estado"] == "trabajando" or not self.candado.acquire(timeout=120):      # espera al cotejo automático
            return
        self.estado = {"estado": "trabajando", "hechas": 0, "total": 0}
        threading.Thread(target=self._trabajar, args=(c, dias), daemon=True).start()

    def _trabajar(self, carpeta, dias):
        try:
            self.resultado = self.cotejar(carpeta, dias)
            self.estado = {"estado": "listo"}
        except Exception as e:
            self.estado = {"estado": "error", "error": "No pude leer la carpeta de las guías"}
            from . import sistema
            sistema.anotar_error(f"guías: {e!r}")
        finally:
            self.candado.release()

    def automatico(self, mirar=False, avance=None):
        """Registra sola las guías seguras. Las dudosas quedan en la pantalla Guías PDF para que alguien las mire.
        mirar: lo pide la pantalla Pendientes; lee aunque el registro solo esté apagado, pero entonces no escribe nada."""
        c, solas = self.base.ajuste("carpeta_guias"), self.base.ajuste("guias_auto") != "0"
        if not c or not os.path.isdir(c) or not (solas or mirar) or not self.candado.acquire(timeout=120 if mirar else 0):
            return 0
        try:
            archivos = self._lista = self._archivos(c)
            vista = (self.base.version, len(archivos), max((a[1] for a in archivos), default=0))
            if vista == self._vista:
                return 0
            x = self.cotejar(c, 0, archivos, {} if avance is None else avance)
            # si alguien deshizo una puesta sola, no se vuelve a poner
            ya = {(h["tabla"], h["fila"], h["campo"]) for h in self.base.q("SELECT tabla, fila, campo FROM historial WHERE quien=?", AUTO)}
            seguras = [i for i in x["poner"] if solas and i.get("segura") and not any((i["tabla"], i["id"], k) in ya for k in (("peso", "bultos") if i.get("completa") else ("guia",)))]
            n = self.poner(AUTO, seguras)["hechas"] if seguras else 0
            if n:
                x["poner"] = [i for i in x["poner"] if i not in seguras]
            x["cuando"] = time.time()
            self.resultado = x
            self._vista = (self.base.version, *vista[1:])
            return n
        finally:
            self.candado.release()

    def _abrir(self, ruta, mt, tam):
        """(sello, destinatario, datos) de un PDF, leído una sola vez."""
        v = self._dest.get(ruta)
        if not v or v[0] != (mt, tam):
            try:
                from pypdf import PdfReader
                v = ((mt, tam), destinatario(PdfReader(ruta).pages[0].extract_text() or ""), leer_pdf(ruta))
            except Exception:              # dañado o sin bajar de la nube: se intenta en la próxima
                return None
            self._dest[ruta] = v
        return v

    def buscador(self, tope=60):
        """Función que da los datos de una guía ya puesta en una fila: {} si no hay PDF, None si hoy ya se abrieron bastantes."""
        doc, num, abiertos = {}, {}, [0]
        for a in self._lista:
            n = os.path.basename(a[0])
            for k in documentos(n):
                doc.setdefault(k, []).append(a)
            for g in {*GUIA.findall(n.upper()), *(self.leidas.get(a[0]) or [0, {}])[1].get("guias", [])}:
                num.setdefault(g, []).append(a)

        def dame(serie, guia, cliente):
            g = (guia or "").upper().strip()
            if not GUIA.fullmatch(g):
                return {}
            for a in dict.fromkeys([*num.get(g, []), *(a for k in documentos(serie or "") for a in doc.get(k, []))]):
                if a[0] not in self._dest:
                    if abiertos[0] >= tope:
                        return None
                    abiertos[0] += 1
                v = self._abrir(*a)
                if v and v[1] and v[2]["guias"] == [g]:
                    return v[1] | {"peso": v[2]["peso"], "bultos": v[2]["bultos"]}
            return next((x for x in self.destinos(cliente) if x["guia"] == g), {})
        return dame

    def pdf(self, serie, guia):
        """La ruta del PDF de esa guía. Tiene que decir el mismo número adentro; si no se pudo leer, basta que esté en el nombre."""
        g = (guia or "").upper().strip()
        if not GUIA.fullmatch(g):
            return None
        suyos = set(documentos(serie or ""))
        l = [a for a in self._lista if g in GUIA.findall(os.path.basename(a[0]).upper()) or g in (self.leidas.get(a[0]) or [0, {}])[1].get("guias", []) or suyos and suyos & set(documentos(os.path.basename(a[0])))]
        for a in sorted(l, key=lambda a: -a[1])[:12]:
            v = self._abrir(*a)
            if g in v[2]["guias"] if v else g in os.path.basename(a[0]).upper():
                return a[0]
        return None

    def _por_nombre(self, suyas):
        """Los PDF cuyo nombre lleva todas esas palabras. El índice se arma una vez por lista: hay miles de archivos y miles de clientes."""
        if self._indice[0] is not self._lista:
            i = {}
            for a in self._lista:
                for p in _nom(os.path.basename(a[0])):
                    i.setdefault(p, set()).add(a)
            self._indice = (self._lista, i)
        l = sorted((self._indice[1].get(p, set()) for p in suyas), key=len)
        return set.intersection(*l) if l else set()

    def destinos(self, cliente, tope=5):
        """A dónde fueron las últimas guías de este cliente, la más nueva primero. Busca por el nombre del archivo y comprueba el de adentro."""
        nom = _nom
        suyas = nom(cliente)
        if not suyas or len(suyas) == 1 and len(min(suyas)) < 5:
            return []
        # adentro tiene que ser el mismo nombre: ROSA EJEMPLO no es ROSA AMALIA EJEMPLO. Lo que va tras / o - es la tienda o quien recibe
        mismo = lambda t: suyas in (nom(t), nom(t.split("/")[0]), nom(t.split(" - ")[0]))
        # las devoluciones y ajustes al final: a veces van a otro lado
        l = sorted(self._por_nombre(suyas), key=lambda a: (bool(APARTE.search(plano(os.path.basename(a[0])))), -a[1]))[:tope]
        r = []
        for ruta, mt, tam in l:
            if not (v := self._abrir(ruta, mt, tam)):
                continue
            d, p = v[1], v[2]
            if d and mismo(d["nombre"]) and len(p["guias"]) == 1:
                dia = dt.date.fromtimestamp(mt)
                fecha = min(p["fechas"], key=lambda q: abs((dt.date.fromisoformat(q) - dia).days)) if p["fechas"] else dia.isoformat()
                r.append(d | {"guia": p["guias"][0], "fecha": fecha, "archivo": os.path.basename(ruta), "peso": p["peso"], "bultos": p["bultos"]})
        return sorted(r, key=lambda x: (not APARTE.search(plano(x["archivo"])), x["fecha"]), reverse=True)

    def por_revisar(self):
        x = self.resultado
        return len(x["poner"]) + len(x["distintas"]) if x else 0

    @staticmethod
    def _archivos(carpeta, desde=0):
        archivos = []
        for d, _, fs in os.walk(carpeta):
            for a in fs:
                if a.lower().endswith(".pdf"):
                    with contextlib.suppress(OSError):
                        s = os.stat(os.path.join(d, a))
                        if s.st_mtime >= desde:
                            archivos.append((os.path.join(d, a), s.st_mtime, s.st_size))
        return archivos

    def _facturas(self, nombre, por_sec, por_num):
        """Todas las facturas que nombra el archivo: una guía puede llevar dos o más."""
        r = self._principales(nombre, por_sec, por_num)
        if r:
            return r
        vistos = set()                          # Ventas online: por número de factura o egreso, o por el texto completo
        txt = plano(os.path.splitext(nombre)[0])
        for k in documentos(nombre) + [("TXT", txt)]:
            if k in por_sec and not (ids := {f["id"] for f in por_sec[k][1]}) <= vistos:
                vistos |= ids; r.append(k)
        return r

    def _principales(self, nombre, por_sec, por_num):
        n, r = nombre.upper(), []
        nombradas = facturas_en(n)
        for m in nombradas:
            if (k := llave(m)) in por_sec and k not in r:
                r.append(k)
        if r or nombradas:
            return r
        n, pal = AJENOS.sub(" ", n), palabras(nombre)
        for x in re.findall(r"(?<![\dA-Z])\d{4,9}(?!\d)", n):
            if x[0] == "7" and len(x) == 9:
                continue                                  # eso es un número de guía
            for k in por_num.get(int(x), []):
                # un número suelto puede ser casualidad: el nombre del cliente tiene que coincidir
                if pal & palabras(por_sec[k][1][0]["cliente"] or ""):
                    return [k]
        return []

    def cotejar(self, carpeta, dias=0, archivos=None, estado=None):
        """dias=0: busca solo las facturas SIN guía, en toda la carpeta. Con días: revisa todo lo reciente."""
        desde, estado = (time.time() - dias * 86400 if dias else 0), self.estado if estado is None else estado
        if archivos is None:
            archivos = self._archivos(carpeta, desde)
        por_sec, por_num = {}, {}
        for r in self.base.reporte():
            if k := llave(r["secuencial"]):
                por_sec.setdefault(k, ("despachos", []))[1].append(r)
        for r in self.base.q("SELECT id, serie AS secuencial, cliente, guia, fecha, peso, bultos FROM online"):
            for k in documentos(r["secuencial"] or "") or [("TXT", plano(f"{r['secuencial'] or ''} {r['cliente'] or ''}"))]:
                por_sec.setdefault(k, ("online", []))[1].append(r)
        for k, (t, _) in por_sec.items():
            if t == "despachos":
                por_num.setdefault(k[2], []).append(k)
        vacia = lambda t, r: (r["sin_guia"] or bool(r["guia"]) and sin_numero(r["guia"]) and not r["anulada"]) if t == "despachos" else sin_numero(r["guia"])
        registradas = {}
        for k, (t, l) in por_sec.items():
            for r in l:
                for g in GUIA.findall((r["guia"] or "").upper()) + GRM.findall((r["guia"] or "").upper()):
                    registradas.setdefault(g, {})[(t, r["id"])] = r["secuencial"]
        # palabras que salen en casi todas las guías (quien envía): no sirven para reconocer al cliente
        cuenta = collections.Counter(p for _, v in self.leidas.values() for p in v.get("palabras", []))
        comunes = {p for p, n in cuenta.items() if len(self.leidas) >= 30 and n > len(self.leidas) * .4}
        reciente = time.time() - 45 * 86400
        faltan = {k for k, (t, l) in por_sec.items() if any(vacia(t, r) for r in l)}
        x = {k: [] for k in ("poner", "distintas", "ilegibles", "sin_factura", "sin_pdf", "no_hay", "pesos")} | {"coinciden": 0, "egresos": 0, "dias": dias, "archivos": len(archivos)}
        trabajo = []
        for ruta, mt, tam in sorted(archivos, key=lambda a: -a[1]):
            nombre = os.path.basename(ruta)
            ks = self._facturas(nombre, por_sec, por_num)
            if not ks and "EGR" in nombre.upper() and "FAC" not in nombre.upper():
                x["egresos"] += 1
            elif dias or faltan & set(ks) or mt >= reciente and (v := self.leidas.get(ruta)) and v[0] == [mt, tam] and any(g not in registradas for g in v[1].get("guias", [])):      # los PDF de facturas completas ni se abren: OneDrive no los baja
                trabajo.append((ruta, mt, tam, ks))
        estado["total"] = x["pdf"] = len(trabajo)
        con_pdf, vistas, usadas, nuevas = set(), set(), set(), {}
        for n, (ruta, mt, tam, ks) in enumerate(trabajo, 1):
            estado["hechas"] = n
            nombre, sello = os.path.basename(ruta), [mt, tam]
            v = self.leidas.get(ruta)
            if not v or v[0] != sello:
                try:
                    v = [sello, leer_pdf(ruta)]
                except OSError:                # OneDrive no la pudo bajar ahora: se intenta en la próxima
                    v = None
            if v:
                nuevas[ruta] = v
            g_ = v[1] if v else {}
            dentro = list(dict.fromkeys(k for s in g_.get("facturas", []) for k in [llave(s), *documentos(s)] if k in por_sec))
            if not ks and len(dentro) == 1:          # el nombre no ayuda, pero LAAR escribe la factura dentro
                ks = dentro
            if not ks:
                x["sin_factura"].append({"archivo": nombre})
                continue
            guias = g_.get("guias") or GUIA.findall(nombre.upper())
            con_pdf |= set(ks)
            for k in ks:
                tabla, filas = por_sec[k]
                if not dias and k not in faltan and not (guias and guias[0] not in registradas):
                    continue
                item = {"archivo": nombre, "tabla": tabla, "secuencial": filas[0]["secuencial"], "cliente": filas[0]["cliente"]}
                # ¿el PDF es de verdad de este cliente? Un archivo mal nombrado pondría la guía en otra factura
                suyas = palabras(filas[0]["cliente"] or "")
                if dentro and not set(dentro) & set(ks):
                    item["ojo"] = "Adentro dice " + por_sec[dentro[0]][1][0]["secuencial"]
                elif not dentro and suyas and g_.get("palabras") and not suyas & set(g_["palabras"]):
                    item["ojo"] = "El destinatario tiene otro nombre"
                elif tabla == "despachos" and APARTE.search(plano(nombre)):
                    item["ojo"] = "El archivo habla de una devolución, ajuste o servicio técnico"
                if len(ks) > 1:
                    item["juntas"] = len(ks)
                item |= {"peso": g_.get("peso"), "bultos": g_.get("bultos")}
                propias = suyas - comunes
                # segura: el archivo nombra la factura y adentro está la misma factura o el nombre del cliente
                segura = lambda k, i, p=propias: "ojo" not in i and bool(g_.get("guias")) and (k in dentro or bool(p) and len(p & set(g_["palabras"])) >= min(2, len(p)) or k[0] == "EGR" and not p)
                tiene = {(r["guia"] or "").upper(): r for r in filas}
                ya = next((g for g in guias if g in tiene), None)
                if ya:
                    x["coinciden"] += 1
                    r = tiene[ya]
                    if item["peso"] and r["peso"] and abs(item["peso"] - r["peso"]) > 1.01:
                        x["pesos"].append(item | {"id": r["id"], "guia": ya, "tuyo": r["peso"]})
                    falta = {c: item[c] for c in ("peso", "bultos") if item[c] and r[c] in (None, "")}
                    if falta and (r["id"], tabla) not in vistas:
                        vistas.add((r["id"], tabla))
                        x["poner"].append({c: v_ for c, v_ in item.items() if c not in ("peso", "bultos")} | falta | {"guia": ya, "id": r["id"], "segura": segura(k, item), "fecha": r["fecha_guia"] if tabla == "despachos" else r["fecha"], "completa": True})
                    continue
                if len(guias) != 1:
                    x["ilegibles"].append(item | {"guias": guias, "otro": g_.get("otro", ""), "tiene": [g for g in tiene if g]})
                    continue
                g = guias[0]
                if (k, g) in vistas:
                    continue
                vistas.add((k, g))
                # la fecha de la guía: la del documento si es cercana a la del archivo; si no, la del archivo
                dia = dt.date.fromtimestamp(mt)
                fs = g_.get("fechas") or []
                item |= {"guia": g, "fecha": min(fs, key=lambda q: abs((dt.date.fromisoformat(q) - dia).days)) if fs else dia.isoformat()}
                libre = next((r for r in filas if vacia(tabla, r) and (tabla, r["id"]) not in usadas), None)
                otra = next((s for (t, i), s in registradas.get(g, {}).items() if all(i != q["id"] or t != por_sec[j][0] for j in ks for q in por_sec[j][1])), None)
                if otra and "ojo" not in item:
                    item["ojo"] = f"Esa guía ya está en {otra}"
                if libre:
                    usadas.add((tabla, libre["id"]))
                    item["segura"] = segura(k, item)
                    x["poner"].append(item | {"id": libre["id"]})
                else:
                    x["distintas"].append(item | {"id": filas[0]["id"], "tiene": [q for q in tiene if q] or [filas[0].get("guia_f") or "otra guía por poner"]})
        limite = dt.date.fromtimestamp(desde).isoformat() if dias else ""
        for k, (tabla, l) in por_sec.items():
            if tabla != "despachos" or k in con_pdf:
                continue
            for r in l:
                i = {"secuencial": r["secuencial"], "cliente": r["cliente"], "guia": r["guia"], "id": r["id"], "fecha": r["fecha"], "nota": (r["observaciones"] or "")[:200]}
                if dias and (r["fecha_guia"] or "") >= limite and GUIA.fullmatch((r["guia"] or "").upper()):
                    x["sin_pdf"].append(i)
                elif not dias and r["sin_guia"]:
                    x["no_hay"].append(i)
        x["no_hay"].sort(key=lambda i: i["secuencial"], reverse=True)
        self.leidas = {k: v for k, v in self.leidas.items() if os.path.exists(k)} | nuevas
        with open(self.archivo + ".tmp", "w", encoding="utf-8") as f:
            json.dump(self.leidas, f, ensure_ascii=False)
        os.replace(self.archivo + ".tmp", self.archivo)
        return x

    def poner(self, quien, items):
        """Escribe las guías aceptadas. Si alguien ya escribió otra mientras tanto, esa no se toca."""
        hechas, saltadas = 0, []
        for i in items:
            t = i["tabla"]
            if t not in ("despachos", "online") or not (GUIA.fullmatch(str(i["guia"])) or GRM.fullmatch(str(i["guia"]))):
                raise Invalido("Esa guía no es válida")
            campo = "fecha_guia" if t == "despachos" else "fecha"
            with self.base.candado:
                f = self.base.q(f"SELECT guia, peso, bultos, {campo} AS fecha FROM {t} WHERE id=?", int(i["id"]))
                if not f or not sin_numero(f[0]["guia"]) and f[0]["guia"].upper() != i["guia"]:
                    saltadas.append(i.get("secuencial", ""))
                    continue
                if not f[0]["fecha"] and i.get("fecha"):
                    self.base.cambiar(quien, t, int(i["id"]), campo, i["fecha"])
                if sin_numero(f[0]["guia"]):
                    self.base.cambiar(quien, t, int(i["id"]), "guia", i["guia"])
                for k in ("peso", "bultos"):              # tu peso de báscula manda; el del PDF solo llena vacíos
                    if i.get(k) and f[0][k] in (None, ""):
                        self.base.cambiar(quien, t, int(i["id"]), k, i[k])
                hechas += 1
        return {"hechas": hechas, "saltadas": saltadas}


def buscar_carpetas(raices, segundos=4):
    fin, r = time.time() + segundos, []
    for c in raices:
        hondo = c.rstrip("\\/").count(os.sep)
        for d, sub, _ in os.walk(c):
            if time.time() > fin:
                break
            if d.count(os.sep) - hondo >= 4:
                sub.clear()
            for s in list(sub):
                if re.search(r"\bguias?\b", reglas.busca(s)):
                    g = os.path.join(d, s)
                    with contextlib.suppress(OSError):      # primero la carpeta de este año, si existe
                        r += [os.path.join(g, h) for h in sorted(os.listdir(g), reverse=True) if str(dt.date.today().year) in h and os.path.isdir(os.path.join(g, h))]
                    r.append(g); sub.remove(s)
    return r[:10]
