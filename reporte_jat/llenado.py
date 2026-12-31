"""Formulario de facturas a las que les faltan datos, con las notas de WhatsApp que hablan de cada una.

Las notas salen del historial de Alertas JAT (solo se lee) y de los chats que la persona lee con JAT WhatsApp.
Se guardan solo los mensajes que se pueden unir a una factura; los demás no.
"""
import collections, contextlib, datetime as dt, hashlib, json, os, re, time

from . import mensajes, reglas
from .datos import Conflicto, Invalido
from .reglas import LAAR, SERVI, TECNO, busca, clave

DIAS = 45
CAMPOS = ("observaciones", "direccion", "ciudad", "peso", "bultos", "guia")
MOTIVOS = {"factura": "Nombra esta factura", "sigue": "Viene enseguida del mensaje de esta factura", "ruc": "Tiene la cédula o RUC del cliente", "nombre": "Tiene el nombre del cliente"}
_SOBRA = {"cia", "ltda", "sas", "rep", "legal", "los", "las", "del", "hijos", "casa", "musical"}


def falta(r):
    """Qué datos le faltan a esta línea. Vacío: está completa, o solo espera la guía."""
    if r["anulada"] or reglas.es_solo_documento(r["observaciones"]):
        return []
    t = reglas.courier_de_guia(r["guia"])
    if r["guia"] and not t and not re.fullmatch(r"\s*\d{1,5}\s*", r["guia"]):
        return []                                         # RETIRO DIRECTO DE BODEGA, CUENCA…: no lleva más datos
    f = [] if r["peso"] or t == TECNO else ["peso"]       # 0 kg es una casilla sin llenar
    if (r["bultos"] or "0").strip() == "0":
        f.append("bultos")
    if not r["guia"] and not r["direccion_f"]:
        f.append("dirección")
    return f


def pendientes(base):
    desde = (dt.date.today() - dt.timedelta(days=DIAS)).isoformat()
    n = {x["secuencial"]: x["n"] for x in base.q("SELECT secuencial, count(*) n FROM notas GROUP BY secuencial")}
    filas, solo_guia = [], 0
    for r in base.reporte():
        if (r["fecha"] or r["fecha_guia"] or "") < desde:
            continue
        if f := falta(r):
            filas.append({"id": r["id"], "secuencial": r["secuencial"], "cliente": r["cliente"], "fecha": r["fecha"], "falta": f, "notas": n.get(r["secuencial"], 0)})
        elif r["sin_guia"]:
            solo_guia += 1
    return sorted(filas, key=lambda x: (x["secuencial"], x["id"])), solo_guia


def frecuentes(base):
    """Las observaciones de SOLO FACTURA que más se usan, para tocarlas en vez de escribirlas."""
    c = collections.Counter(" ".join(r["observaciones"].upper().split()) for r in base.reporte()[-1500:] if reglas.es_solo_documento(r["observaciones"]) and len(r["observaciones"]) < 45)
    return [k for k, n in c.most_common(8) if n > 2]


def cuando(t):
    """“14:09, 16/12/2026” o “2026-12-16 14:09:10” → 2026-12-16 14:09, para poder ordenar."""
    t = str(t or "")
    if m := re.search(r"(\d{4}-\d\d-\d\d)(?:[ T](\d\d:\d\d))?", t):
        return m[1] + " " + (m[2] or "00:00")
    f = re.search(r"(\d{1,2})/(\d{1,2})/(\d{2,4})", t)
    h = re.search(r"(\d{1,2}):(\d\d)\s*(?::\d\d)?\s*([ap])?", t, re.I)
    if not f:
        return ""
    try:
        d = dt.date(int(f[3]) + (2000 if len(f[3]) == 2 else 0), int(f[2]), int(f[1]))
    except ValueError:
        return ""
    hh = int(h[1]) % 24 if h else 0
    if h and h[3]:
        hh = hh % 12 + (12 if h[3].lower() == "p" else 0)
    return f"{d} {hh:02d}:{h[2] if h else '00'}"


def _minutos(a, b):
    try:
        return abs((dt.datetime.fromisoformat(a) - dt.datetime.fromisoformat(b)).total_seconds()) / 60
    except ValueError:
        return 9e9


MIOS = "TECNODIGI"          # la lista de WhatsApp donde están las indicaciones de las facturas. Lo de otros chats se descarta


class Notas:
    def __init__(self, base, ruta=None):
        self.base = base
        self.ruta = ruta or os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "AlertasJAT", "historial.jsonl")
        self._visto, self._lector, self.lista = None, (None, None), {}

    def lector(self):
        v = self.base.version
        if self._lector[0] != v:
            self._lector = (v, mensajes.Lector(self.base))
        return self._lector[1]

    # ------------------------------------------------- chats de la lista TECNODIGI
    def chats(self):
        return {busca(x) for x in self.base.ajuste("wa_chats", [])} - {busca(x) for x in self.base.ajuste("wa_no", [])}

    def quitar_chat(self, chat, quitar=True):
        """La persona dice que ese chat de TECNODIGI no es de facturas: no se lee ni se avisa. Se puede volver a poner."""
        l = [x for x in self.base.ajuste("wa_no", []) if busca(x) != busca(chat)]
        self.base.poner_ajuste("wa_no", (l + [reglas.limpio(chat)[:80]] if quitar else l)[-200:])

    def _mirar_lista(self, filas):
        """Recuerda el último mensaje de cada chat de TECNODIGI, para saber cuáles cambiaron desde que el programa los leyó."""
        mios = self.chats()
        for x in filas[:300]:
            if isinstance(x, dict) and (n := reglas.limpio(x.get("nombre"))[:80]) and busca(n) in mios:
                h_ = reglas.limpio(x.get("hora"))[:20]
                dia = "hoy" if re.match(r"\d{1,2}:\d\d", h_) else "ayer" if busca(h_) in ("ayer", "yesterday") else ""
                self.lista[busca(n)] = {"nombre": n, "texto": reglas.limpio(x.get("texto"))[:120], "hora": h_ if dia == "hoy" else "", "dia": dia, "mio": bool(x.get("mio")), "visto": time.time()}

    def por_leer(self):
        """Chats de TECNODIGI con un mensaje de hoy o de ayer que el programa no ha leído. Si lo último lo escribió Jorge, ya lo vio."""
        ya, mios, r = self.base.ajuste("wa_filas", {}), self.chats(), []
        for k, x in self.lista.items():
            t, h_ = ya.get(k, ("", "-"))
            igual = k in ya and t == x["texto"] and (h_ == x["hora"] or not h_ or not x["hora"])      # la hora se vuelve “Ayer”: no es un mensaje nuevo
            if k in mios and x["dia"] and not x["mio"] and not igual and time.time() - x["visto"] < 600 and not re.match(r"(video)?llamada", busca(x["texto"])):
                r.append(x["nombre"])
        return r

    def chat_abierto(self, d):
        """Lo manda el Navegador JAT: el chat que la persona tiene abierto. Solo se lee si está en la lista TECNODIGI."""
        vistos = [n for x in list(d.get("nombres") or [])[:300] if (n := reglas.limpio(x)[:80])]
        hay = self.chats()
        if nuevos := [x for x in dict.fromkeys(vistos) if busca(x) not in hay]:
            self.base.poner_ajuste("wa_chats", (self.base.ajuste("wa_chats", []) + nuevos)[-500:])
            hay = self.chats()
        self._mirar_lista(list(d.get("filas") or []))
        titulos = [reglas.limpio(x)[:80] for x in list(d.get("titulos") or [])[:3]]
        chat = next((x for x in titulos if x and busca(x) in hay), "")
        if not chat:
            return {"estado": "sin-lista" if not hay else "otro" if titulos else "sin-chat", "chat": "", "nuevas": 0}
        m = [x | {"chat": chat} for x in list(d.get("mensajes") or [])[-200:] if isinstance(x, dict)]
        n = self.anotar(m, "WhatsApp")
        if m:
            if (x := self.lista.get(busca(chat))) and (ya := self.base.ajuste("wa_filas", {})).get(busca(chat)) != [x["texto"], x["hora"]]:
                self.base.poner_ajuste("wa_filas", ya | {busca(chat): [x["texto"], x["hora"]]})
            self.base.poner_ajuste("wa_leido", dt.datetime.now().strftime("%Y-%m-%d %H:%M"))
        return {"estado": "bien", "chat": chat, "nuevas": n}

    # ------------------------------------------------------------- Alertas JAT
    def alertas(self):
        """Cuándo guardó su último mensaje Alertas JAT. None si no está en esta PC."""
        with contextlib.suppress(OSError):
            return dt.datetime.fromtimestamp(os.path.getmtime(self.ruta)).strftime("%Y-%m-%d %H:%M")
        return None

    def actualizar(self):
        """Vuelve a mirar el historial si llegó un mensaje o si hay facturas nuevas."""
        try:
            s = os.stat(self.ruta)
        except OSError:
            return 0
        mios = self.chats()
        visto = (s.st_mtime, s.st_size, len(mios), *self.base.q("SELECT count(*) n, max(id) m, (SELECT max(id) FROM online) o FROM facturas")[0].values())
        if visto == self._visto:
            return 0
        chats = {}
        desde = (dt.date.today() - dt.timedelta(days=DIAS)).isoformat()
        with open(self.ruta, encoding="utf-8", errors="replace") as f:
            for l in f:
                with contextlib.suppress(ValueError, KeyError, TypeError):
                    m = json.loads(l)
                    t = str(m["texto"])
                    if str(m["hora"]) < desde or t.startswith("Download completed") or busca(str(m["chat"])) not in mios:
                        continue
                    t = re.sub(r"\n?✉[^\n]*no le[ií]dos?[^\n]*", "", t)
                    q = re.match(r"([^\n]{1,60}?)\u200e: ?", t)              # en los grupos, quien escribe va adelante
                    quien, t = (q[1], t[q.end():]) if q else (str(m["chat"]), t)
                    chats.setdefault(str(m["chat"]), []).append({"cuando": str(m["hora"]), "quien": quien.strip(), "chat": str(m["chat"]), "texto": t.replace("\u200e", "").strip()})
        n = sum(self.anotar(sorted(c, key=lambda m: m["cuando"]), "Alertas JAT") for c in chats.values())
        self._visto = visto
        return n

    # ------------------------------------------------------------------- unir
    def _clientes(self):
        """Facturas recientes con las palabras de su nombre y su cédula, para los mensajes que no dicen el número."""
        ruc = {}
        for c in self.base.q("SELECT razon, ruc FROM clientes WHERE razon IS NOT NULL AND ruc IS NOT NULL"):
            ruc.setdefault(clave(c["razon"]), re.sub(r"\D", "", c["ruc"]))
        desde, r = (dt.date.today() - dt.timedelta(days=DIAS)).isoformat(), []
        for f in self.base.reporte():
            if (f["fecha"] or "") >= desde and not f["anulada"]:
                pal = {p for p in re.findall(r"[a-zñ]{3,}", busca(f["cliente"])) if p not in _SOBRA}
                r.append((f["secuencial"], f["fecha"], pal, ruc.get(clave(f["cliente"]), "").lstrip("0")[:9]))
        for f in self.base.q("SELECT serie, fecha, cliente, cedula FROM online WHERE serie LIKE 'FAC-%' AND fecha>=?", desde):
            r.append((f["serie"], f["fecha"], {p for p in re.findall(r"[a-zñ]{3,}", busca(f["cliente"] or "")) if p not in _SOBRA}, re.sub(r"\D", "", f["cedula"] or "").lstrip("0")[:9]))
        return r

    def anotar(self, lista, origen):
        """Guarda los mensajes de un chat que se pueden unir a una factura. Devuelve cuántos son nuevos."""
        lec, clientes, ult, filas = self.lector(), None, None, []
        for m in lista[-2000:]:
            t = reglas.limpio(m.get("texto"))[:3000]
            if not t:
                continue
            w, quien = cuando(m.get("cuando")), reglas.limpio(m.get("quien"))[:80]
            cita = reglas.limpio(m.get("cita"))[:500]
            secs = list(dict.fromkeys(x[2] for x in lec.refs(t) if x[2]))
            # la factura todavía no entra desde OneView: se guarda con su número y aparece cuando llegue
            secs += [s for s in dict.fromkeys(re.findall(r"FAC-000-001-101-\d{9}(?!\d)", re.sub(r"(?<=-)\s+", "", t.upper()))) if s not in secs]
            motivo = "factura"
            if not secs and cita and (secs := list(dict.fromkeys(x[2] for x in lec.refs(cita) if x[2]))):
                t = "«" + cita[:200] + "»\n" + t
            if secs:
                ult = (quien, w, secs)
            elif ult and ult[0] == quien and w and _minutos(ult[1], w) <= 10 and lec.datos(t):
                secs, motivo = ult[2], "sigue"
            elif w:
                clientes = self._clientes() if clientes is None else clientes
                nums = {x.lstrip("0")[:9] for x in re.findall(r"(?<!\d)\d{10}(?:\d{3})?(?!\d)", t)}
                pal, dia = set(re.findall(r"[a-zñ]{3,}", busca(t))), dt.date.fromisoformat(w[:10])
                for s, f, p, ruc in clientes:
                    if not -10 <= (dt.date.fromisoformat(f) - dia).days <= 10:
                        continue
                    if ruc and len(ruc) >= 8 and ruc in nums:
                        secs.append(s); motivo = "ruc"
                    elif len(p) >= 2 and len(p & pal) >= min(3, len(p)) and (len(p) >= 3 or lec.datos(t)):
                        secs.append(s); motivo = "nombre" if motivo != "ruc" else motivo
                secs = list(dict.fromkeys(secs))[:6]
            if len(secs) > 40:
                continue                                  # un listado de todo el mes no es una nota
            filas += [(s, w, quien, reglas.limpio(m.get("chat"))[:80], t, origen, motivo, hashlib.sha1((s + "|" + clave(t)).encode()).hexdigest()) for s in secs]
        hay = {x["clave"] for x in self.base.q("SELECT clave FROM notas")} if filas else set()
        nuevas = list({f[-1]: f for f in filas if f[-1] not in hay}.values())
        if nuevas:
            with self.base.cambio() as con:
                con.executemany("INSERT OR IGNORE INTO notas(secuencial,cuando,quien,chat,texto,origen,motivo,clave) VALUES(?,?,?,?,?,?,?,?)", nuevas)
        return len(nuevas)

    # ------------------------------------------------------------------ ficha
    def ficha(self, id):
        r = self.base.linea(id)
        if not r:
            raise Invalido("Esa factura ya no existe")
        lec, sec, sug, notas = self.lector(), r["secuencial"], {}, []
        for n in self.base.q("SELECT id, cuando, quien, chat, texto, origen, motivo FROM notas WHERE secuencial=? ORDER BY cuando DESC, id DESC LIMIT 30", sec):
            t = n["texto"]
            if sec not in [x[2] for x in lec.refs(t)]:
                t = sec + "\n" + t
            propias = {}
            for x in lec.leer([{"texto": t, "quien": n["quien"], "cuando": n["cuando"]}])["mensajes"]:
                for f in x["facturas"]:
                    if f["secuencial"] == sec and f["tabla"] == "despachos":
                        propias |= {c["campo"]: c["valor"] for c in f["cambios"]}
                        seguro = n["motivo"] in ("factura", "sigue") and all(c["marcar"] for c in f["cambios"])
                        for c in f["cambios"]:
                            if c["campo"] not in sug:               # manda el mensaje más nuevo
                                sug[c["campo"]] = {"valor": c["valor"], "seguro": seguro and r[c["campo"]] in (None, "")}
            notas.append(n | {"motivo": MOTIVOS.get(n["motivo"], ""), "datos": propias})
        return {"linea": {k: v for k, v in r.items() if k not in ("_b", "busca")}, "falta": falta(r), "notas": notas, "sugerido": sug}

    def dice(self, sec):
        """Lo que WhatsApp dice de esta factura, juntando sus mensajes: manda el más nuevo. Solo los que la nombran."""
        if not (l := self.base.q("SELECT cuando, quien, texto FROM notas WHERE secuencial=? AND (motivo IN ('factura','sigue') OR origen='Pegado') ORDER BY cuando DESC, id DESC LIMIT 15", sec)):
            return {}
        lec, r, solo = self.lector(), {}, None
        for n in l:
            t = n["texto"] if sec in [x[2] for x in lec.refs(n["texto"])] else sec + "\n" + n["texto"]
            for g in lec.pedazos(t):
                s = {x[2] for x in g["refs"]}
                if sec not in s or g.get("heredado") or not (d := g["d"]):
                    continue
                if solo is None and ("bultos" in d or "destino" in d or "SOLO FACTURA" in d.get("notas", ())):
                    solo = "SOLO FACTURA" in d.get("notas", ())
                x = {"ciudad": d.get("ciudad"), "direccion": d.get("destino") if d.get("etiqueta") else None}
                if len(s) == 1:                               # con varias facturas no se sabe de cuál son
                    x |= {"bultos": d.get("bultos"), "peso": d.get("peso")}
                for k, v in x.items():
                    if v:
                        r.setdefault(k, v)
                r.setdefault("texto", n["texto"]); r.setdefault("quien", n["quien"])
        return r | {"solo": bool(solo)} if r else {}

    def llenar_solo(self, dias=15):
        """Reporte: lo que WhatsApp dice con claridad entra en las casillas vacías de facturas sin guía. Lo borrado o corregido no se repite."""
        from .lugar import WHATS_SOLO
        puso = {(h["fila"], h["campo"]) for h in self.base.q("SELECT fila, campo FROM historial WHERE tabla='despachos' AND quien=?", WHATS_SOLO)}
        con = {x["secuencial"] for x in self.base.q("SELECT DISTINCT secuencial FROM notas WHERE motivo IN ('factura','sigue')")}
        desde, l = (dt.date.today() - dt.timedelta(days=dias)).isoformat(), []
        for r in self.base.reporte():
            if r["secuencial"] not in con or r["guia"] or r["anulada"] or (r["fecha"] or "") < desde:
                continue
            for k, s in self.ficha(r["id"])["sugerido"].items():
                if s["seguro"] and (r["id"], k) not in puso:
                    l.append((r["id"], k, f"{s['valor']}/{s['valor']}" if k == "bultos" else s["valor"], r[k]))
        if l:
            with self.base.cambio():
                for i, k, v, antes in l:
                    with contextlib.suppress(Conflicto, Invalido):
                        self.base.cambiar(WHATS_SOLO, "despachos", i, k, v, antes)
        return len(l)

    def guardar(self, quien, id, campos, antes):
        """Guarda lo que la persona escribió. Si alguien cambió algo mientras tanto, no guarda nada y lo dice."""
        b = self.base
        with b.candado:
            r = b.linea(id)
            if not r:
                raise Invalido("Esa factura ya no existe")
            nuevo = {}
            for k, v in campos.items():
                if k not in CAMPOS:
                    raise Invalido("Ese dato no se llena aquí")
                v = reglas.limpio(v if v is not None else "")
                if k == "bultos" and re.fullmatch(r"\d{1,3}", v) and int(v):
                    v = f"{int(v)}/{int(v)}"
                if k in ("direccion", "ciudad") and not r[k] and busca(v) == busca(r[k + "_f"]):
                    continue                              # es la del cliente: se sigue calculando sola
                if k == "peso":
                    p = reglas.numero(v) if v else None
                    if v and (p is None or not 0 < p <= 20000):
                        raise Invalido("Revisa el peso. Escribe por ejemplo 12.5")
                    if p == r["peso"]:
                        continue
                elif v == reglas.limpio(r[k] or ""):
                    continue
                if (antes.get(k) or None) != (r[k] or None):
                    raise Conflicto(r[k])
                nuevo[k] = v
            for k, v in nuevo.items():
                b.cambiar(quien, "despachos", id, k, v)
        return {"guardados": len(nuevo), "falta": falta(b.linea(id))}
