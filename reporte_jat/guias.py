"""Coteja las guías PDF de la carpeta de OneDrive con las facturas. Solo lee los PDF: nunca los mueve, cambia ni borra."""
import contextlib, datetime as dt, json, logging, os, re, threading, time

from . import reglas
from .datos import Invalido

logging.getLogger("pypdf").setLevel(logging.CRITICAL)
SEC = re.compile(r"FAC-?(\d{3})-?(\d{3})-?(?:(\d{3})-?)?(\d{9})(?!\d)")
GUIA = re.compile(r"(?<![A-Z0-9])LC\d{6,12}(?!\d)|(?<![\d-])7\d{8}(?![\d-])")
COMUNES = {"GUIA", "SERVIENTREGA", "LAAR", "FACTURA", "CIA", "LTDA", "PARA", "DESPACHO"}


def palabras(t):
    return {p for p in re.findall(r"[A-ZÑ]{4,}", reglas.busca(t).upper())} - COMUNES


def leer_pdf(ruta):
    """{guias, fechas, peso, bultos, facturas, palabras} según cómo escribe cada transporte."""
    from pypdf import PdfReader
    v, hojas = {"guias": [], "fechas": [], "peso": None, "bultos": None, "facturas": [], "palabras": []}, []
    try:
        for p in PdfReader(ruta).pages[:30]:
            hojas.append((p.extract_text() or "").upper())
    except OSError:
        raise
    except Exception:
        return v
    t = "\n".join(hojas)
    v["guias"] = sorted(set(GUIA.findall(t)))
    v["facturas"] = sorted({"FAC-" + "-".join(x for x in m if x) for m in SEC.findall(t)})
    v["palabras"] = sorted(palabras(t))
    v["fechas"] = sorted({f for x in re.findall(r"\b\d{1,2}/\d{1,2}/\d{4}(?:\s+\d{1,2}:\d\d:\d\d\s*[AP]M)?|\b\d{1,2}-[A-Z]{3}-\d{4}\b|\b\d{4}-\d{2}-\d{2}\b", t) if (f := reglas.fecha(x))})
    if any(g.startswith("LC") for g in v["guias"]):
        # LAAR: una hoja por pieza y el peso es de CADA pieza (10.83 kg × 3 = 32.5 kg)
        n = [int(x) for x in re.findall(r"\b\d{1,3}/(\d{1,3})\b(?!/)", re.sub(r"\d+/\d+/\d{4}", "", t))]
        p = [float(x) for x in re.findall(r"PESO:\s*(\d+(?:\.\d+)?)\s*KG", t)]
        if p and n and len(set(n)) == 1:
            v["bultos"] = f"{n[0]}/{n[0]}"
            v["peso"] = round(p[0] * n[0] if len(set(p)) == 1 else sum(p) if len(p) == n[0] else 0, 1) or None
    elif v["guias"]:
        p = re.search(r"PESO \(KG\):\s*(\d+(?:[.,]\d+)?)", t)
        v["peso"] = reglas.numero(p[1]) if p else None
        n = re.search(r"PIEZAS:\s*(\d{1,3})\b", t)
        v["bultos"] = f"{n[1]}/{n[1]}" if n and n[1] != "0" else None
    return v


class Guias:
    def __init__(self, base, datos):
        self.base, self.archivo = base, os.path.join(datos, "guias_leidas_2.json")
        self.candado = threading.Lock()
        self.estado, self.resultado = {"estado": "nada"}, None
        self.leidas = {}
        with contextlib.suppress(OSError, ValueError):
            with open(self.archivo, encoding="utf-8") as f:
                self.leidas = json.load(f)

    def empezar(self, dias=45):
        """En segundo plano, para no congelar la pantalla."""
        c = self.base.ajuste("carpeta_guias")
        if not c:
            raise Invalido("Primero elige la carpeta de las guías")
        if not os.path.isdir(c):
            raise Invalido("No encuentro la carpeta de las guías. ¿La movieron o OneDrive está cerrado?")
        if not self.candado.acquire(blocking=False):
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

    def _factura(self, nombre, por_sec, por_num, online):
        """A qué factura pertenece, por el nombre del archivo. (tipo, fila) o None"""
        n = nombre.upper()
        if m := SEC.search(n):
            s = "FAC-" + "-".join(x for x in m.groups() if x)
            return ("despachos", por_sec[s]) if s in por_sec else ("online", online[s]) if s in online else None
        pal = palabras(nombre)
        for x in re.findall(r"(?<![\dA-Z])\d{4,9}(?!\d)", n):
            if x[0] == "7" and len(x) == 9:
                continue                                  # eso es un número de guía
            for r in por_num.get(int(x), []):
                # un número corto puede ser casualidad: el nombre del cliente tiene que coincidir
                if len(x) == 9 or pal & palabras(r[0]["cliente"] or ""):
                    return "despachos", r
        return None

    def cotejar(self, carpeta, dias=45):
        desde, archivos = time.time() - dias * 86400, []
        for d, _, fs in os.walk(carpeta):
            for a in fs:
                if a.lower().endswith(".pdf"):
                    with contextlib.suppress(OSError):
                        s = os.stat(os.path.join(d, a))
                        if max(s.st_mtime, s.st_ctime if os.name == "nt" else 0) >= desde:
                            archivos.append((os.path.join(d, a), s.st_mtime, s.st_size))
        self.estado["total"] = len(archivos)
        por_sec, por_num = {}, {}
        for r in self.base.reporte():
            por_sec.setdefault(r["secuencial"], []).append(r)
        for s, l in por_sec.items():
            if s[-9:].isdigit():
                por_num.setdefault(int(s[-9:]), []).append(l)
        online = {}
        for r in self.base.q("SELECT id, serie AS secuencial, cliente, guia, fecha, peso, bultos FROM online"):
            online.setdefault(reglas.clave(r["secuencial"]), []).append(r)
        x = {k: [] for k in ("poner", "distintas", "ilegibles", "sin_factura", "sin_pdf")} | {"coinciden": 0, "egresos": 0, "pdf": len(archivos), "dias": dias}
        con_pdf, vistas, nuevas = set(), set(), {}
        for n, (ruta, mt, tam) in enumerate(sorted(archivos, key=lambda a: -a[1]), 1):
            self.estado["hechas"] = n
            nombre = os.path.basename(ruta)
            item = {"archivo": nombre}
            if nombre.upper().startswith("EGR"):
                x["egresos"] += 1
                continue
            f = self._factura(nombre, por_sec, por_num, online)
            sello = [mt, tam]
            v = self.leidas.get(ruta)
            if not v or v[0] != sello:
                try:
                    v = [sello, leer_pdf(ruta)]
                except OSError:                # OneDrive no la pudo bajar ahora: se intenta en la próxima
                    v = None
            if v:
                nuevas[ruta] = v
            g_ = v[1] if v else {}
            dentro = [s for s in g_.get("facturas", []) if s in por_sec or s in online]
            if not f and len(dentro) == 1:           # el nombre no ayuda, pero LAAR escribe la factura dentro
                f = ("despachos", por_sec[dentro[0]]) if dentro[0] in por_sec else ("online", online[dentro[0]])
            if not f:
                x["sin_factura"].append(item)
                continue
            tabla, filas = f
            con_pdf.add(filas[0]["secuencial"])
            # ¿el PDF es de verdad de este cliente? Un archivo mal nombrado pondría la guía en otra factura
            suyas = palabras(filas[0]["cliente"] or "")
            if dentro and filas[0]["secuencial"] not in dentro:
                item["ojo"] = f"Adentro dice {dentro[0]}"
            elif not dentro and suyas and g_.get("palabras") and not suyas & set(g_["palabras"]):
                item["ojo"] = "El destinatario tiene otro nombre"
            item |= {"peso": g_.get("peso"), "bultos": g_.get("bultos")}
            guias = g_.get("guias") or GUIA.findall(nombre.upper())
            item |= {"tabla": tabla, "secuencial": filas[0]["secuencial"], "cliente": filas[0]["cliente"]}
            tiene = {(r["guia"] or "").upper(): r for r in filas}
            ya = next((g for g in guias if g in tiene), None)
            if ya:
                x["coinciden"] += 1
                r = tiene[ya]
                falta = {k: item[k] for k in ("peso", "bultos") if item[k] and r[k] in (None, "")}
                if falta and (r["id"], tabla) not in vistas:
                    vistas.add((r["id"], tabla))
                    x["poner"].append({k: v_ for k, v_ in item.items() if k not in ("peso", "bultos")} | falta | {"guia": ya, "id": r["id"], "fecha": r["fecha_guia"] if tabla == "despachos" else r["fecha"], "completa": True})
                continue
            if len(guias) != 1:
                x["ilegibles"].append(item | {"guias": guias, "tiene": [g for g in tiene if g]})
                continue
            g = guias[0]
            if (filas[0]["secuencial"], g) in vistas:
                continue
            vistas.add((filas[0]["secuencial"], g))
            # la fecha de la guía: la del documento si es cercana a la del archivo; si no, la del archivo
            dia = dt.date.fromtimestamp(mt)
            cerca = [q for q in g_["fechas"] if abs((dt.date.fromisoformat(q) - dia).days) <= 10] if v else []
            item |= {"guia": g, "fecha": cerca[-1] if cerca else dia.isoformat()}
            libre = next((r for r in filas if not r["guia"] and not r.get("guia_f") and not r.get("anulada")), None)
            if libre and not any(p.get("id") == libre["id"] and p["tabla"] == tabla for p in x["poner"]):
                x["poner"].append(item | {"id": libre["id"]})
            else:
                x["distintas"].append(item | {"id": filas[0]["id"], "tiene": [q for q in tiene if q] or [filas[0].get("guia_f") or "otra guía por poner"]})
        limite = dt.date.fromtimestamp(desde).isoformat()
        for s, l in por_sec.items():
            for r in l:
                if s not in con_pdf and (r["fecha_guia"] or "") >= limite and GUIA.fullmatch((r["guia"] or "").upper()):
                    x["sin_pdf"].append({"secuencial": s, "cliente": r["cliente"], "guia": r["guia"], "id": r["id"]})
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
            if t not in ("despachos", "online") or not GUIA.fullmatch(str(i["guia"])):
                raise Invalido("Esa guía no es válida")
            campo = "fecha_guia" if t == "despachos" else "fecha"
            with self.base.candado:
                f = self.base.q(f"SELECT guia, peso, bultos, {campo} AS fecha FROM {t} WHERE id=?", int(i["id"]))
                if not f or (f[0]["guia"] or i["guia"]).upper() != i["guia"]:
                    saltadas.append(i.get("secuencial", ""))
                    continue
                if not f[0]["fecha"] and i.get("fecha"):
                    self.base.cambiar(quien, t, int(i["id"]), campo, i["fecha"])
                if not f[0]["guia"]:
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
                    r.append(os.path.join(d, s)); sub.remove(s)
    return r[:10]
