"""Escribe casillas sueltas dentro de un .xlsx sin tocar lo demás: fórmulas, colores, hojas y filtros quedan como están.

openpyxl no sirve para esto: al guardar pierde partes que no conoce. Aquí se cambia solo el texto de esas casillas.
"""
import io, re, zipfile
from xml.parsers import expat
from xml.sax.saxutils import escape, unescape

from openpyxl.formula.translate import Translator
from openpyxl.utils import column_index_from_string as num, get_column_letter as letra

_CELDA = re.compile(r'<c\b[^>]*?r="([A-Z]+)\d+"[^>]*?(?:/>|>.*?</c>)', re.S)
_MALOS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


class NoSePuede(Exception):
    pass


def _partes(z):
    """{nombre de la hoja: archivo}"""
    rel = {}
    for t in re.findall(r"<Relationship\b[^>]*>", z.read("xl/_rels/workbook.xml.rels").decode()):
        a = dict(re.findall(r'(\w+)="([^"]*)"', t))
        rel[a["Id"]] = a["Target"][1:] if a["Target"].startswith("/") else "xl/" + a["Target"]
    r = {}
    for t in re.findall(r"<sheet\b[^>]*>", z.read("xl/workbook.xml").decode()):
        a = dict(re.findall(r'([\w:]+)="([^"]*)"', t))
        r[unescape(a["name"], {"&quot;": '"', "&apos;": "'"})] = rel[a["r:id"]]
    return r


def hojas(ruta):
    with zipfile.ZipFile(ruta) as z:
        return list(_partes(z))


def _celda(ref, estilo, v):
    s = f' s="{estilo}"' if estilo else ""
    if isinstance(v, (int, float)):
        return f'<c r="{ref}"{s}><v>{v!r}</v></c>'
    return f'<c r="{ref}"{s} t="inlineStr"><is><t xml:space="preserve">{escape(_MALOS.sub("", str(v))[:32000])}</t></is></c>'


def _heredar(x, celda, col, fila):
    """La casilla es la primera de una fórmula compartida: la siguiente pasa a ser la dueña, para que las de abajo sigan calculando."""
    f = re.search(r"<f\b([^>]*)>(.*?)</f>", celda, re.S)
    if not f:
        return x
    a = dict(re.findall(r'(\w+)="([^"]*)"', f[1]))
    ref = a.get("ref", "")
    if a.get("t") == "array" and ":" in ref:
        raise NoSePuede
    if a.get("t") != "shared" or ":" not in ref:
        return x
    ini, fin = ref.split(":")
    if re.sub(r"\d", "", ini) != re.sub(r"\d", "", fin):          # de varias columnas: no se arriesga
        raise NoSePuede
    n = re.search(rf'<c\b[^>]*?r="{col}(\d+)"[^>]*><f\b(?=[^>]*\bsi="{a["si"]}")[^>]*/>', x[x.index(celda) + len(celda):])
    if not n:
        return x
    nueva = escape(Translator("=" + unescape(f[2]), f"{col}{fila}").translate_formula(f"{col}{n[1]}")[1:])
    duena = re.sub(r"<f\b[^>]*/>", lambda _: f'<f t="shared" ref="{col}{n[1]}:{fin}" si="{a["si"]}">{nueva}</f>', n[0])
    return x.replace(n[0], duena, 1)


def poner(ruta, cambios):
    """cambios: {hoja: {(fila, columna desde 1): texto o número}}. Devuelve (el archivo nuevo en memoria, las casillas que sí se pusieron)."""
    hechas, sal = set(), io.BytesIO()
    with zipfile.ZipFile(ruta) as z:
        partes, nuevos = _partes(z), {}
        for hoja, casillas in cambios.items():
            x = z.read(partes[hoja]).decode("utf-8")
            for (fila, c), v in sorted(casillas.items()):
                col = letra(c)
                i = re.search(rf'<row\b[^>]*?\br="{fila}"[^>]*>', x)
                if i and i[0].endswith("/>"):
                    x = x[:i.start()] + i[0][:-2] + "></row>" + x[i.end():]
                    i = re.search(rf'<row\b[^>]*?\br="{fila}"[^>]*>', x)
                if not i:                                          # fila nueva, en su lugar
                    sig = next((m for m in re.finditer(r'<row\b[^>]*?\br="(\d+)"', x) if int(m[1]) > fila), None)
                    if "<sheetData/>" in x:
                        raise NoSePuede
                    p = sig.start() if sig else x.index("</sheetData>")
                    x = x[:p] + f'<row r="{fila}"></row>' + x[p:]
                    i = re.search(rf'<row r="{fila}">', x)
                a, b = i.end(), x.index("</row>", i.end())
                donde, vieja = b, None
                for m in _CELDA.finditer(x, a, b):
                    if num(m[1]) >= c:
                        donde, vieja = m.start(), m if num(m[1]) == c else None
                        break
                if vieja:
                    try:
                        x = _heredar(x, vieja[0], col, fila)
                    except NoSePuede:
                        continue
                    est = re.search(r'\bs="(\d+)"', vieja[0][:vieja[0].index(">")])
                    x = x[:vieja.start()] + _celda(f"{col}{fila}", est and est[1], v) + x[vieja.end():]
                else:                                              # con el estilo de la casilla de arriba
                    est = re.search(rf'<c\b[^>]*?r="{col}{fila - 1}"[^>]*?\bs="(\d+)"', x)
                    x = x[:donde] + _celda(f"{col}{fila}", est and est[1], v) + x[donde:]
                hechas.add((hoja, fila, c))
            alto, ancho = max(f for f, _ in casillas), max(c for _, c in casillas)
            def dim(m):                                            # sin esto, las filas agregadas al final no se leen
                return f'{m[1]}:{letra(max(num(m[2]), ancho))}{max(int(m[3]), alto)}"'
            x = re.sub(r'(<dimension ref="[A-Z]+\d+):([A-Z]+)(\d+)"', dim, x, count=1)
            expat.ParserCreate().Parse(x.encode("utf-8"), True)        # si algo quedó mal armado, no se escribe
            nuevos[partes[hoja]] = x.encode("utf-8")
        # la lista de orden de cálculo ya no corresponde: Excel la vuelve a hacer y recalcula al abrir
        cadena = next((n for n in z.namelist() if n.lower().endswith("calcchain.xml")), None)
        if cadena:
            for n in ("[Content_Types].xml", "xl/_rels/workbook.xml.rels"):
                nuevos[n] = re.sub(r"<(?:Override|Relationship)\b[^>]*calcChain[^>]*/>", "", z.read(n).decode(), flags=re.I).encode()
        w = z.read("xl/workbook.xml").decode()
        if "fullCalcOnLoad" not in w:
            nuevos["xl/workbook.xml"] = (re.sub(r"<calcPr\b", '<calcPr fullCalcOnLoad="1"', w, count=1) if "<calcPr" in w else w).encode()
        with zipfile.ZipFile(sal, "w", zipfile.ZIP_DEFLATED) as s:
            for i in z.infolist():
                if i.filename != cadena:
                    s.writestr(i, nuevos.get(i.filename) or z.read(i.filename), zipfile.ZIP_DEFLATED)
    return sal.getvalue(), hechas
