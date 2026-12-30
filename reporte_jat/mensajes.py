"""Lee mensajes de WhatsApp y propone qué poner en cada factura. Solo propone: guarda lo que la persona marca."""
import re
from . import reglas
from .datos import Conflicto, Invalido
from .reglas import busca, clave

MAXIMO = 300
_COPIADO = re.compile(r"^[\u200e\u200f\s]*\[([^\]\n]{6,40})\][ \u00a0]([^:\n]{1,80}): ?", re.M)
# FAC-000-001-101-000031630 · 001-101-31630
_LARGA = re.compile(r"(?<![\w-])(?:[A-Z]{2,4}-)?(?:\d{3}-)?(\d{3}-\d{3})-(\d{3,9})(?![\d-])", re.I)
# factura 31630 · fac. #31630 · fact 31630
_DICHA = re.compile(r"(?<![a-z])(?:facturas?|facts?|facs?|fc)\b\.?[ \t]*(?:n[o°º]\.?|nro\.?|num\.?|n[uú]mero|#)?[ \t]*[:#]?[ \t]*(\d{3,9})(?![\d.,]*\d)", re.I)
_SUELTA = re.compile(r"(?<![\w.,/$-])#?(\d{4,9})(?![\w-]|[.,]\d)")
_UNE = re.compile(r"^(?:[\s,;/&+#*•·.:()-]|\by\b|\be\b|\bfacturas?\b|\bfact?\b|\bn[o°º]\b|\bla\b|\blas\b|\bcon\b)*$", re.I)
_RANGO = re.compile(r"^\s*(?:al|a la|hasta(?: la)?)\s*$", re.I)
_N = {"un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12}
_COSA = r"(?:bultos?|btos?|cajas?|cartones|carton|paquetes?|piezas?|pzs?)"
_BULTOS = re.compile(rf"(?<![\d.,/-])(\d{{1,3}}|{'|'.join(_N)})\s+(?:solo\s+)?{_COSA}\b|(?<![\d.,/-])(\d{{1,3}}){_COSA}\b|\bbultos?\s*[:=]?\s*(\d{{1,3}})\b(?!\s*(?:kg|kilo))")
_PESO = re.compile(r"(?<![\d.,])(\d{1,4}(?:[.,]\d{1,2})?)\s*(?:kg|kgs|kilos?|kilogramos?)\b")
_SOLO = re.compile(r"\b(?:solo|solamente|unicamente|nada mas|solo va|solo van)\s+(?:(?:va|van|enviar|envia|envie|mandar|la|las|el|los|es)\s+)*(?:facturas?|fac|fact|documentos?|doc)\b|\b(?:facturas?|fac|documentos?)\s+(?:solamente|unicamente|nada mas|sola|solo)\b|\bsin mercaderia\b")
_NOTAS = ((re.compile(r"\bno\s+(?:la\s+|lo\s+|se\s+)?(?:enviar|envie|envien|envies|despachar|despache|despachen|mandar|mande|manden)\b|\b(?:retener|detener|en espera)\b"), "NO DESPACHAR TODAVÍA"),
          (re.compile(r"\bretira(?:n|r)?\b|\bviene(?:n)? a (?:ver|retirar|llevar)\b|\bretiro en (?:bodega|oficina|local)\b"), "RETIRA EL CLIENTE"),
          (re.compile(r"\burgentes?\b|\blo mas pronto\b"), "URGENTE"))
_DIR = re.compile(r"(?:\bdireccion(?:\s+de\s+(?:envio|entrega))?\b|\bdir\b)\s*[:.\-]*\s*", re.I)
_VA = re.compile(r"\b(?:enviar|envia|envie|enviarlas?|enviarlos?|mandar|mandarlas?|mande|despachar|despacha|despachan|despache|entregar|entrega|entregan|va|van|envio|destino|ir)\s*(?:a la direccion|para la|para el|para|a la|al|a|en la|en el|en|hacia|:)\s*:?\s*", re.I)
_CORTE = re.compile(rf"[,;.\s-]*\b(?:(?:(?:son|van|va|lleva|llevan|con|en|es)\s+)?(?:\d{{1,3}}|{'|'.join(_N)})\s*{_COSA}\b|bultos?\b|\d+(?:[.,]\d+)?\s*(?:kg|kilos?)\b|peso\b|solo\s+(?:la\s+)?fac|solo\s+doc|urgente\b|por favor\b|porfa|gracias\b|tel(?:efono)?\b|cel(?:ular)?\b|contacto\b|atencion\b|ci\b|ruc\b|cedula\b)", re.I)
_CALLE = re.compile(r"\b(?:av|avenida|calle|cdla|ciudadela|sector|barrio|urb|urbanizacion|km|via|mz|manzana|villa|solar|edificio|edif|local|piso|esquina|y)\b|\d")


def _liso(t):
    """Sin tildes ni mayúsculas, pero letra por letra: las posiciones son las mismas que en el original."""
    t = re.sub(r"[*_~`]", " ", t)             # negritas y cursivas de WhatsApp
    return "".join((busca(c) or " ") if len(busca(c) or " ") == 1 else " " for c in t)


def separar(texto):
    """Lo copiado de WhatsApp → [{"cuando", "quien", "texto"}]. Sin encabezados, todo es un solo mensaje."""
    texto = str(texto or "").replace("\r\n", "\n").replace("\r", "\n")
    m = list(_COPIADO.finditer(texto))
    if not m:
        return [{"cuando": "", "quien": "", "texto": texto.strip()}] if texto.strip() else []
    r = [{"cuando": "", "quien": "", "texto": texto[:m[0].start()].strip()}] if texto[:m[0].start()].strip() else []
    for i, x in enumerate(m):
        t = texto[x.end():m[i + 1].start() if i + 1 < len(m) else len(texto)].strip()
        if t:
            r.append({"cuando": x[1].strip(), "quien": x[2].strip(), "texto": t})
    return r


class Lector:
    def __init__(self, base):
        self.base = base
        self.lineas = {}
        for r in base.reporte():
            self.lineas.setdefault(r["secuencial"], []).append(r)
        self.online = {}
        for f in base.q("SELECT * FROM online WHERE serie IS NOT NULL ORDER BY id"):
            self.online[f["serie"]] = f
        self.por_numero = {}
        for s in (*self.lineas, *self.online):
            if (n := s[-9:]).isdigit():
                self.por_numero.setdefault(int(n), []).append(s)
        princ = sorted(int(s[-9:]) for s in self.lineas if s.startswith("FAC-000-001-101-") and s[-9:].isdigit())
        self.ultima = princ[-1] if princ else 0
        self.ciudades = sorted({c for f in base.q("SELECT DISTINCT ciudad FROM clientes WHERE ciudad IS NOT NULL") if len(c := busca(f["ciudad"])) > 3 and not re.search(r"\d", c)}, key=len, reverse=True)

    # ------------------------------------------------------------ facturas
    def _numero(self, n, serie=None, segura=False):
        """(secuencial, hay otras con el mismo número). None si no está."""
        c = self.por_numero.get(int(n), [])
        if serie:
            c = [s for s in c if s[-17:-10] == serie]
        if not c:
            return None, False
        if not segura and not (len(str(int(n))) >= 4 and 0 <= self.ultima - int(n) <= 4000 and any(s in self.lineas for s in c)):
            return None, False                      # un número suelto solo vale si es de una factura reciente
        c = sorted(c, key=lambda s: not s.startswith("FAC-000-001-101-"))
        return c[0], len(c) > 1

    def refs(self, t):
        """[(desde, hasta, secuencial o None, cómo estaba escrito, dudosa)] en el orden del mensaje."""
        r, ocupado = [], []
        libre = lambda a, b: all(b <= x or a >= y for x, y in ocupado)
        for pat, serie in ((_LARGA, 1), (_DICHA, 0), (_SUELTA, 0)):
            for m in pat.finditer(t):
                if not libre(*m.span()):
                    continue
                n = m[2] if serie else m[1]
                s, duda = self._numero(n, m[1] if serie else None, pat is not _SUELTA)
                if s is None and pat is _SUELTA:
                    continue
                r.append((m.start() if serie else m.start(1), m.end(), s, m[0].strip(), duda)); ocupado.append(m.span())
        r.sort()
        # 31630/31/32 → 31630, 31631, 31632   ·   31630 al 31633
        extra = []
        for i, (a, b, s, e, _) in enumerate(r):
            if not s:
                continue
            num, p = str(int(s[-9:])), b
            while (m := re.match(r"\s*[/\-]\s*(\d{2,3})(?![\d/]*\d{4}|[\d.,]*\d|\s*(?:kg|bult|caj))", t[p:])) and len(m[1]) < len(num):
                q = num[:-len(m[1])] + m[1]
                x = self._numero(q, s[-17:-10], True)
                if not x[0] or not 0 < int(q) - int(num) < 60:
                    break
                extra.append((p, p + m.end(), x[0], q, False)); p += m.end(); num = q
            if i + 1 < len(r) and r[i + 1][2] and _RANGO.match(t[b:r[i + 1][0]]) and 0 < int(r[i + 1][2][-9:]) - int(s[-9:]) <= 40 and r[i + 1][2][:-9] == s[:-9]:
                for k in range(int(s[-9:]) + 1, int(r[i + 1][2][-9:])):
                    if x := self._numero(k, s[-17:-10], True)[0]:
                        extra.append((b, r[i + 1][0], x, str(k), False))
        return sorted(r + extra, key=lambda x: (x[0], x[1]))

    # --------------------------------------------------------------- datos
    def datos(self, t):
        """Lo que dice un pedazo de mensaje: bultos, peso, solo factura, notas, dirección y ciudad."""
        b, r = _liso(t), {}
        if m := _BULTOS.search(b):
            n = next(x for x in m.groups() if x)
            if 0 < (k := _N.get(n) or int(n)) <= 300:
                r["bultos"] = str(k)
        if m := _PESO.search(b):
            if 0 < (k := reglas.numero(m[1]) or 0) <= 3000:
                r["peso"] = k
        notas = ["SOLO FACTURA"] if _SOLO.search(b) and "bultos" not in r else []
        notas += [n for p, n in _NOTAS if p.search(b)]
        if notas:
            r["notas"] = notas
        m, etiqueta = _DIR.search(b), True
        if not m:
            etiqueta = False
            m = next((x for x in _VA.finditer(b) if not re.match(r"\s*(?:facturas?|solo|\d{1,3}\s*(?:kg|bult|caj)|credito|nombre de)\b", b[x.end():])), None)
        if m:
            d = t[m.end():m.end() + 400]
            if etiqueta:                                  # la dirección puede seguir en la línea de abajo
                l = [x.strip() for x in d.split("\n")]
                d = l[0] if l[0] else next((x for x in l if x), "")
            else:
                d = d.split("\n")[0]
            if c := _CORTE.search(_liso(d)):
                d = d[:c.start()]
            d = re.sub(r"\s+", " ", d).strip(" ,;:.-*_")
            if d and len(d) > 2:
                r["destino"] = d[:250]; r["etiqueta"] = etiqueta
        if m := re.search(r"^[^\w\n]*(?:ciudad|cant[oó]n)(?:\s+de\s+(?:env[ií]o|entrega|destino))?[\s*_]*[:=]\s*([^\n]{3,60})", t, re.I | re.M):      # lo dice con su título: esa vale
            x = re.sub(r"\s+", " ", _CORTE.split(m[1])[0]).strip(" ,;:.-*_").upper()
            w = " " + re.sub(r"[^a-z0-9ñ ]", " ", _liso(x)) + " "
            r["ciudad"] = next((c.upper() for c in self.ciudades if f" {c} " in w), x)
            return r
        # “Av. Quito 100 y Loja”: calles con nombre de ciudad. En una dirección solo vale la ciudad del final o la que va tras una coma
        if r.get("destino") and _CALLE.search(_liso(r["destino"])):
            d = _liso(r["destino"])
            c = max(((x.start(), c) for c in self.ciudades for x in re.finditer(rf"(?:[,;(\-–]\s*|\ben\s+){re.escape(c)}\b(?!\s+y\b)", d)), default=(0, None))[1] or next((c for c in self.ciudades if re.search(rf"(?<!\by )(?<!calle )(?<!av )(?<!av\. )(?<!avenida )\b{re.escape(c)}\W*$", d)), None)
            if not c and (m := re.search(r"\b(?:para|a|hacia|ciudad(?: de)?)\s+(" + "|".join(map(re.escape, self.ciudades)) + r")\b", b)) if self.ciudades else False:
                c = m[1]
            if c:
                r["ciudad"] = c.upper()
            return r
        w = " " + re.sub(r"[^a-z0-9ñ ]", " ", _liso(r.get("destino") or t)) + " "
        c = next((c for c in self.ciudades if f" {c} " in w), None) or next((c for c in self.ciudades if f" {c} " in " " + re.sub(r"[^a-z0-9ñ ]", " ", b) + " "), None)
        if c and ("destino" in r or re.search(rf"\b(?:a|para|en|hacia|ciudad|de|sucursal|local)\b[\s:]+(?:la )?(?:de )?{re.escape(c)}\b", b)):
            r["ciudad"] = c.upper()
        return r

    def pedazos(self, t):
        """Reparte el mensaje: a cada grupo de facturas, el texto que le toca."""
        refs = self.refs(t)
        if not refs:
            return []
        grupos = []
        for x in refs:
            if grupos and (x[0] < grupos[-1]["b"] or _UNE.match(t[grupos[-1]["b"]:x[0]]) or _RANGO.match(t[grupos[-1]["b"]:x[0]])):
                grupos[-1]["refs"].append(x); grupos[-1]["b"] = max(grupos[-1]["b"], x[1])
            else:
                grupos.append({"refs": [x], "a": x[0], "b": x[1]})
        if len(grupos) == 1:
            limpio, u = _tapar(t, refs), refs[-1]
            x, y = self.datos(limpio[:refs[0][0]]), self.datos(limpio[u[1]:])
            if len(refs) > 1 and "SOLO FACTURA" in x.get("notas", ()) and "bultos" in y:      # “solo factura 1, factura 2 con 3 bultos”
                return [{"refs": refs[:-1], "a": refs[0][0], "b": refs[-2][1], "d": x}, {"refs": [u], "a": u[0], "b": u[1], "d": y}]
            grupos[0]["d"] = self.datos(limpio); return grupos
        limpio = _tapar(t, refs)
        antes, cola = limpio[:grupos[0]["a"]], limpio[grupos[-1]["b"]:]
        # “3 bultos de la 31630, 2 bultos de la 31631”: el dato va antes de cada factura
        al_reves = bool(self.datos(antes)) and not self.datos(cola) and all(self.datos(limpio[x["b"]:y["a"]]) for x, y in zip(grupos, grupos[1:])) and "\n" not in antes.strip()
        for i, g in enumerate(grupos):
            if al_reves:
                g["d"] = self.datos(limpio[grupos[i - 1]["b"] if i else 0:g["a"]])
            else:
                g["d"] = self.datos(limpio[g["b"]:grupos[i + 1]["a"] if i + 1 < len(grupos) else len(limpio)])
        if not al_reves and (general := self.datos(antes)):         # “Para Machala:” arriba vale para todas
            for g in grupos:
                if "destino" in g["d"] or "ciudad" in g["d"]:
                    general_ = {k: v for k, v in general.items() if k not in ("destino", "ciudad", "etiqueta")}
                else:
                    general_ = general
                g["d"] = general_ | g["d"]
                if "bultos" in g["d"] and "SOLO FACTURA" in g["d"].get("notas", ()):      # una cosa o la otra
                    g["d"]["notas"] = [n for n in g["d"]["notas"] if n != "SOLO FACTURA"]
        for i in range(len(grupos) - 2, -1, -1):                    # una factura sin nada toma lo de la siguiente
            if not grupos[i]["d"]:
                grupos[i]["d"] = dict(grupos[i + 1]["d"]); grupos[i]["heredado"] = True
        return grupos

    # ---------------------------------------------------------- propuestas
    def _lugar(self, fila, d):
        """Si lo escrito apunta a una dirección que el cliente ya tiene, usa esa completa."""
        lugares = fila.get("lugares") or []
        texto = busca(d.get("destino", "") + " " + d.get("ciudad", ""))
        if not texto or not lugares:
            return None
        pal = {p for p in re.findall(r"[a-z0-9ñ]+", texto) if len(p) > 2 and p not in ("calle", "para", "las", "los", "del", "por", "local", "ciudad", "sector", "direccion")}
        punt = [(sum(1 for p in pal if p in re.findall(r"[a-z0-9ñ]+", busca(l["direccion"] + " " + l["ciudad"]))), l) for l in lugares]
        mejor = max(p for p, _ in punt) if pal else 0
        c = [l for p, l in punt if p == mejor]
        return c[0] if mejor and len(c) == 1 and (mejor >= min(2, len(pal))) else None

    def proponer(self, sec, d, msj, juntas, duda, heredado):
        filas = self.lineas.get(sec)
        tabla = "despachos" if filas else "online"
        f = next((x for x in filas if x["sin_guia"]), filas[0]) if filas else self.online[sec]
        obs = "observaciones"
        r = {"id": f["id"], "tabla": tabla, "secuencial": sec, "cliente": f["cliente"] or "", "guia": f["guia"] or "", "cambios": [], "ojo": []}
        destino, ciudad, dir_ = d.get("destino", ""), d.get("ciudad", ""), ""
        if l := self._lugar(f, d):
            dir_, ciudad = l["direccion"], l["ciudad"] or ciudad
        elif destino and busca(destino) != busca(ciudad) and (d.get("etiqueta") or _CALLE.search(_liso(destino))):
            dir_ = destino
        elif destino and busca(destino) != busca(ciudad):
            r["ojo"].append(f"Dice “{destino}”. No sé si es una dirección: escríbela si hace falta")
        elif ciudad and len(f.get("lugares") or []) > 1:
            r["ojo"].append("El cliente tiene varias direcciones: revisa cuál es")
        if dir_ and not ciudad:
            r["ojo"].append("No reconozco la ciudad en esa dirección: revísala")
        nuevo = {"direccion": dir_, "ciudad": ciudad, "bultos": d.get("bultos", ""), "peso": d.get("peso")}
        for k, v in nuevo.items():
            if v in (None, ""):
                continue
            hoy = f[k] if k in ("bultos", "peso") or tabla == "online" else f[k + "_f"]
            igual = hoy == v if k == "peso" else busca(hoy) == busca(v) or k == "bultos" and re.fullmatch(rf"{v}/{v}", str(hoy or "").strip())
            if not igual:
                # lo escrito a mano no se marca solo; la dirección calculada del cliente sí se puede cambiar
                escrito = f[k] not in (None, "")
                r["cambios"].append({"campo": k, "valor": reglas.limpio(v), "antes": f[k], "habia": reglas.limpio(hoy), "marcar": not escrito and not f["guia"]})
        if notas := [n for n in d.get("notas", []) if busca(n) not in busca(f[obs]) and not (n == "SOLO FACTURA" and reglas.es_solo_documento(f[obs]))]:
            r["cambios"].append({"campo": obs, "valor": " · ".join(([f[obs]] if f[obs] else []) + notas), "antes": f[obs], "habia": f[obs] or "", "marcar": not f["guia"]})
        if f["guia"]:
            r["ojo"].append(f"Ya tiene la guía {f['guia']}")
        if filas and filas[0]["anulada"]:
            r["ojo"].append("Está anulada")
        if filas and len(filas) > 1:
            r["ojo"].append("Tiene varias guías: revisa en cuál va")
        if duda:
            r["ojo"].append("Hay otra factura con el mismo número: confirma el cliente")
        if juntas > 1 and (d.get("bultos") or d.get("peso")):
            r["ojo"].append(f"El mensaje nombra {juntas} facturas juntas: revisa si los bultos y el peso son de cada una o de todas")
        if heredado:
            r["ojo"].append("El mensaje no dice nada junto a esta factura: tomé lo de la siguiente")
        if r["ojo"] and (duda or heredado or juntas > 1 or filas and (len(filas) > 1 or filas[0]["anulada"])):
            for c in r["cambios"]:
                if duda or heredado or c["campo"] in ("bultos", "peso") or filas and (len(filas) > 1 or filas[0]["anulada"]):
                    c["marcar"] = False
        return r

    def leer(self, mensajes):
        salida, ult = [], None
        for m_ in mensajes[-MAXIMO:]:
            t = reglas.limpio(m_.get("texto"))[:5000]
            m = {"cuando": reglas.limpio(m_.get("cuando"))[:40], "quien": reglas.limpio(m_.get("quien"))[:80], "texto": t}
            g, cita = self.pedazos(t), reglas.limpio(m_.get("cita"))[:2000]
            if not g and cita and (x := [x[3] if x[2] is None else x[2] for x in self.refs(cita)][:40]) and self.datos(t):
                g = self.pedazos("\n".join(x) + "\n" + t)          # respondió citando el mensaje de la factura
                m["texto"] = "«" + cita[:200] + "»\n" + t
            if not g:
                # “31630, 31631” y enseguida, la misma persona: “van a Machala, 3 bultos”
                d = self.datos(t)
                if d and ult and ult["abierto"] and ult["m"]["quien"] == m["quien"]:
                    ult["m"]["texto"] += "\n" + t
                    for x in ult["grupos"]:
                        if not x["d"]:
                            x["d"] = d
                    ult["abierto"] = any(not x["d"] for x in ult["grupos"])
                elif d or re.search(r"(?i)\bfactura|\bguia\b|\bbulto", t):
                    salida.append({"m": m, "grupos": [], "abierto": False, "d": d}); ult = None
                else:
                    ult = None
                continue
            ult = {"m": m, "grupos": g, "abierto": any(not x["d"] for x in g)}
            salida.append(ult)
        r, iguales = [], 0
        for s in salida:
            fs, no, vistos = [], [], set()
            for g in s["grupos"]:
                n = len({x[2] for x in g["refs"] if x[2]})
                for _, _, sec, e, duda in g["refs"]:
                    if not sec:
                        no.append(e); continue
                    if sec in vistos:
                        continue
                    vistos.add(sec)
                    fs.append(self.proponer(sec, g["d"], s["m"], n, duda, g.get("heredado")))
            if fs and not no and all(not f["cambios"] for f in fs) and any(g["d"] for g in s["grupos"]):
                iguales += 1; continue                        # todo eso ya está en el reporte
            r.append(s["m"] | {"facturas": fs, "no_estan": no})
        r, puesto = r[::-1], set()
        for x in r:                                           # lo más nuevo manda
            for f in x["facturas"]:
                viejo = [c for c in f["cambios"] if (f["tabla"], f["id"], c["campo"]) in puesto]
                for c in viejo:
                    c["marcar"] = False
                if viejo:
                    f["ojo"].append("Hay un mensaje más nuevo sobre esta factura")
                puesto |= {(f["tabla"], f["id"], c["campo"]) for c in f["cambios"]}
        return {"mensajes": r, "iguales": iguales, "leidos": len(mensajes[-MAXIMO:])}


def _tapar(t, refs):
    """Quita los números de factura para no confundirlos con bultos, peso o dirección."""
    t = list(t)
    for a, b, *_ in refs:
        for i in range(a, b):
            if t[i] != "\n":
                t[i] = " "
    return "".join(t)


def leer(base, d):
    m = d["mensajes"] if "mensajes" in d else separar(str(d.get("texto") or "")[:400000])
    if not isinstance(m, list) or not all(isinstance(x, dict) for x in m):
        raise ValueError
    return Lector(base).leer(m)


_CAMPOS = ("observaciones", "direccion", "ciudad", "bultos", "peso")


def guardar(base, quien, cambios):
    """Guarda lo marcado. Si alguien cambió un dato mientras tanto, ese no se toca y se avisa."""
    bien, mal = 0, []
    for c in cambios[:2000]:
        if c["tabla"] not in ("despachos", "online") or c["campo"] not in _CAMPOS:
            raise Invalido("Ese dato no se llena desde WhatsApp")
        try:
            bien += bool(base.cambiar(quien, c["tabla"], int(c["id"]), c["campo"], c["valor"], antes=c.get("antes"), motivo="whatsapp"))
        except Conflicto as e:
            mal.append({"secuencial": str(c.get("secuencial") or ""), "campo": c["campo"], "error": f"otra persona puso “{e.actual}”"})
        except Invalido as e:
            mal.append({"secuencial": str(c.get("secuencial") or ""), "campo": c["campo"], "error": str(e)})
    return {"guardados": bien, "mal": mal}
