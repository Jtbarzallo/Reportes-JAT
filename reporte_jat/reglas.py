"""Las reglas del Excel, en un solo lugar. No dependen de la base de datos ni de la pantalla."""
import datetime as dt, re, unicodedata

LIMITE_KG = 10.4
SIEMPRE_LAAR = []          # clientes que siempre van por LAAR: se aprenden de la fórmula del Excel, no se escriben aquí
LAAR, SERVI, TECNO, SOLO = "LAAR COURIER", "SERVIENTREGA", "TECNODIGI CIA LTDA", "SOLO DOCUMENTO"
ALERTA_RUC = "ALERTA: MISMO RUC CON DIFERENTE DIRECCIÓN O CIUDAD"
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def limpio(v):
    """Texto sin espacios raros, tabuladores ni saltos al inicio o al final."""
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).replace("\xa0", " ").replace("\r\n", "\n").strip()


def clave(v):
    """Para comparar nombres: mayúsculas y un solo espacio entre palabras."""
    return " ".join(limpio(v).upper().split())


def busca(v):
    """Para el buscador: sin tildes ni mayúsculas."""
    s = unicodedata.normalize("NFD", limpio(v).lower())
    return " ".join("".join(c for c in s if unicodedata.category(c) != "Mn").split())


def numero(v):
    """'1,407.06', '12,5', '$ 30' → número. Si no es un número, None."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v) if v == v and abs(v) != float("inf") else None
    s = re.sub(r"(?i)[\s$]|kgs?\.?$", "", limpio(v))
    if not s:
        return None
    if "," in s and "." in s:
        s = s.replace(",", "") if s.rfind(".") > s.rfind(",") else s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", "") if re.fullmatch(r"-?[1-9]\d{0,2}(,\d{3})+", s) else s.replace(",", ".")
    return float(s) if re.fullmatch(r"-?(\d+\.?\d*|\.\d+)", s) else None


def fecha(v):
    """Cualquier forma de fecha del Excel u OneView → 'AAAA-MM-DD'. Si no se entiende, None."""
    if isinstance(v, (dt.datetime, dt.date)):
        return v.strftime("%Y-%m-%d") if v.year > 1990 else None
    s = limpio(v).lower()
    try:
        if m := re.match(r"(\d{1,2})[-/]([a-z]{3})[a-z]*\.?[-/](\d{4})", s):       # 15-Dec-2026, 08/Jan/2026
            abr = {"jan": 1, "apr": 4, "aug": 8, "dec": 12, "set": 9} | {x[:3]: i for i, x in enumerate(MESES, 1)}
            return dt.date(int(m[3]), abr[m[2]], int(m[1])).isoformat() if m[2] in abr else None
        if m := re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", s):
            return dt.date(*map(int, m.groups())).isoformat()
        if m := re.match(r"(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4}|\d{2})\b", s):
            d, mes, a = map(int, m.groups())
            if re.search(r"\d:\d\d.*[ap]\.?m", s) and d <= 12 or mes > 12:      # "7/24/2026 5:00:00 AM": mes primero
                d, mes = mes, d
            return dt.date(a + 2000 if a < 100 else a, mes, d).isoformat()
        if m := re.search(r"(\d{1,2}) de ([a-zñ]+) (?:de|del) (\d{4})", s):
            nombre = m[2].replace("setiembre", "septiembre")
            return dt.date(int(m[3]), MESES.index(nombre) + 1, int(m[1])).isoformat()
    except ValueError:
        pass
    return None


_TRANSPORTES = {"LAAR": LAAR, "LAAR COURRIER": LAAR, "TECNODIGI": TECNO, "DOCUMNETO ANULADO": "DOCUMENTO ANULADO",
                "ANULADA": "DOCUMENTO ANULADO", "ANULADO": "DOCUMENTO ANULADO"}


def transporte_limpio(v):
    k = clave(v)
    return _TRANSPORTES.get(k, k)


def es_solo_documento(obs):
    o = (obs or "").upper()
    return "SOLO FAC" in o or "SOLO DOC" in o


def transporte(obs, guia, cliente, peso):
    """Mismo orden de la fórmula de la columna TRANSPORTE."""
    if es_solo_documento(obs):
        return SOLO
    if (guia or "").upper().startswith("GRM-"):
        return TECNO
    if any(x in clave(cliente) for x in SIEMPRE_LAAR):
        return LAAR
    if peso is None:
        return ""
    return LAAR if peso > LIMITE_KG else SERVI


def courier_de_guia(guia):
    """A quién pertenece la guía según su forma: LC… es de LAAR y 9 números es de Servientrega."""
    g = (guia or "").upper().strip()
    if re.fullmatch(r"LC\d{6,}", g):
        return LAAR
    if re.fullmatch(r"7\d{8}", g):
        return SERVI
    if g.startswith("GRM-"):
        return TECNO
    return ""


class Clientes:
    """Índice de clientes para buscar dirección, ciudad y alertas al instante."""

    def __init__(self, filas):
        self.por_nombre, self.por_ruc, self.por_razon = {}, {}, {}
        for f in filas:
            k = clave(f["razon"])
            if k and (k not in self.por_nombre or (f["direccion"] and not self.por_nombre[k]["direccion"])):
                self.por_nombre[k] = f          # si el nombre está repetido, sirve el primero que tenga dirección
            lugar = (limpio(f["direccion"]), limpio(f["ciudad"]))
            if lugar[0]:
                if k:
                    self.por_razon.setdefault(k, {})[clave(lugar[0])] = 1
                if f["ruc"]:
                    self.por_ruc.setdefault(f["ruc"], {}).setdefault((clave(lugar[0]), clave(lugar[1])), lugar)

    def ficha(self, nombre):
        """(dirección, ciudad, todas las direcciones del RUC, alertas)"""
        k = clave(nombre)
        f = self.por_nombre.get(k)
        if not f:
            return "", "", [], []
        ruc = f["ruc"] or ""
        lugares = [{"direccion": d, "ciudad": c} for d, c in self.por_ruc.get(ruc, {}).values()] if ruc else []
        alertas = []
        if (n := len(self.por_razon.get(k, ()))) > 1:
            alertas.append(f"CLIENTE CON {n} DIRECCIONES")
        if len(ruc) >= 10 and len(lugares) > 1:
            alertas.append(ALERTA_RUC)
        return f["direccion"] or "", f["ciudad"] or "", lugares, alertas


def componer(d, clientes, series):
    """Una línea del reporte: lo escrito a mano manda; lo vacío se calcula."""
    dir_, ciu, lugares, avisos = clientes.ficha(d["cliente"])
    obs, solo = d["observaciones"] or "", es_solo_documento(d["observaciones"])
    r = dict(d)
    r["direccion_f"] = d["direccion"] or dir_
    r["ciudad_f"] = d["ciudad"] or ciu
    r["guia_f"] = d["guia"] or (SOLO if solo else "")
    r["peso_f"] = d["peso"] if d["peso"] is not None else (0.0 if solo else None)
    r["bultos_f"] = d["bultos"] or (SOLO if solo else "")
    auto = transporte(obs, d["guia"], d["cliente"], d["peso"])
    r["transporte_auto"], r["transporte_f"] = auto, d["transporte"] or auto
    r["lugares"], r["avisos"] = lugares, avisos
    r["series"] = series.get(d["secuencial"], [])
    real = courier_de_guia(d["guia"])
    r["no_coincide"] = real if real and r["transporte_f"] in (LAAR, SERVI, TECNO) and real != r["transporte_f"] else ""
    r["anulada"] = "ANULAD" in f'{d["evento"]} {d["transporte"]} {d["guia"]} {obs[:40]}'.upper()
    r["sin_guia"] = not r["guia_f"] and not r["anulada"]
    return r


def alertas_excel(r):
    """Columna ALERTAS tal como se lee en el Excel."""
    return "\n".join("● " + x for x in ([r["observaciones"]] if r["observaciones"] else []) + r["avisos"])


def series_excel(r):
    color = {"PSR-E583": "🔵 ", "PSR-E483": "🟢 "}
    return "\n".join(f'{color.get(s["teclado"], "● ")}{s["teclado"]}: {s["serie"]}' for s in r["series"])


def lugares_excel(r):
    return "\n\n".join("🔵🟢🟠🟣"[i % 4] + f' {x["direccion"]} — Ciudad: {x["ciudad"]}' for i, x in enumerate(r["lugares"]))
