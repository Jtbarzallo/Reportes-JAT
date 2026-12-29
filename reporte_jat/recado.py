"""Datos de envío que llegan escritos por WhatsApp o correo: nombre, cédula, teléfono, correo, dirección y ciudad.

Primero lo que tiene título (“Dirección: …”). Lo que no, se reconoce por su forma. Lo dudoso se deja vacío para que se vea.
"""
import re

from . import crear_guia, reglas
from .mensajes import _CALLE, _liso

_T = {"nombre": r"nombres?(?: completos?| y apellidos?| del? (?:cliente|destinatario|quien recibe))*|apellidos y nombres|cliente|destinatari[oa]|recibe|quien recibe|persona que recibe|atencion|a nombre de|contacto|razon social",
      "ruc": r"cedula(?: ?/ ?ruc| o ruc| de identidad| de ciudadania)?|c\.? ?i\.?|c\.? ?c\.?|ruc(?: ?/ ?cedula| o cedula)?|identificacion|nro\.? de cedula|numero de cedula|documento",
      "telefono": r"(?:numero de |nro\.? de |n\.? de )?(?:telefonos?|telf?\.?|celular(?:es)?|cel\.?|movil|whatsapp|fono|contacto telefonico)(?: de contacto)?|numero de contacto",
      "correo": r"correo(?: electronico)?|e-?mail|mail", "direccion": r"direccion(?: exacta| completa| domiciliaria| de (?:envio|entrega|domicilio))?|dir\.?|domicilio|lugar de entrega|calles?(?: principal(?:es)?)?",
      "secundaria": r"calle secundaria|interseccion|transversal", "ciudad": r"ciudad(?: ?/ ?canton| de (?:envio|entrega|destino))?|canton|destino", "sector": r"sector|barrio|ciudadela|urbanizacion|parroquia",
      "referencia": r"referencias?|ref\.?|punto de referencia", "": r"provincia|pais|codigo postal|producto|pedido|orden|observaciones?|notas?|metodo de pago|total|fecha|horario|factura|cantidad|valor"}
_SALUDO = re.compile(r"\b(?:buen|buenos|buenas|hola|dias|tardes|noches|gracias|favor|porfa|enviar|envio|envia|datos|factura|pedido|guitarra|mandar|estimad[oa]s?|saludos|compra|online|pago|transferencia|listo|ok|cliente|para|servientrega|laar|tramaco|bultos?|kilos?)\b")


def _titulo(linea):
    """'Dirección: X' → ('direccion', 'X'). Solo cuenta con dos puntos, igual, raya o tabulador; o la línea entera."""
    b = _liso(linea)
    m = re.match(r"[\s•·\-–>#\d.)]*", b)
    mejor = None
    for x in _T:                                   # el título más largo: “calle secundaria” antes que “calle”
        n = re.compile(_T[x]).match(b, m.end())
        s = n and re.match(r"\s*(?:[:=\t]|[-–]\s)\s*|\s*$", linea[n.end():])
        if s and (not mejor or n.end() > mejor[1]):
            mejor = (x, n.end(), n.end() + s.end())
    return (mejor[0], linea[mejor[2]:].strip(" *_\t")) if mejor else None


def cedula_valida(n):
    if not re.fullmatch(r"(?:0[1-9]|1\d|2[0-4]|30)[0-5]\d{7}(?:001)?", n):
        return False
    s = sum(x if i % 2 else (2 * x - 9 if 2 * x > 9 else 2 * x) for i, x in enumerate(map(int, n[:9])))
    return -s % 10 == int(n[9])


def leer(texto, ciudades):
    """ciudades: en minúsculas y sin tildes, la más larga primero (Lector.ciudades)."""
    texto = re.sub(r"[\u200e\u200f\u2060]", "", str(texto or "").replace("\r\n", "\n").replace("\r", "\n"))
    texto = re.sub(r"^«[^»]*»\n", "", texto)[:6000]
    d, sueltas, espera = {}, [], None
    for l in (x.strip() for x in re.split(r"\n|\t(?=\S)|\s\|\s", texto)):
        if not l:
            continue
        if t := _titulo(l):
            k, v = t
            espera = k if not v else None                # el dato puede venir en la línea de abajo
            if k and v:
                d.setdefault(k, v)
        elif espera is not None:
            if espera:
                d.setdefault(espera, l)
            espera = None
        else:
            sueltas.append(l)
    todo = "\n".join(sueltas)
    if m := re.search(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", d.get("correo", "") or texto):
        d["correo"] = m[0].lower()
    else:
        d.pop("correo", None)
    # números sin título: 09… es celular, salvo que haya dos y solo uno sea cédula válida
    nums = [re.sub(r"\D", "", x) for x in re.findall(r"(?<![\d-])\+?\d(?:[ .-]?\d){6,13}(?![\d-])", todo)]
    nums = ["0" + n[3:] if n.startswith("593") and len(n) == 12 else n for n in nums]
    ruc = crear_guia.ruc_completo(d.get("ruc"))
    if not ruc:
        posibles = [n for n in nums if cedula_valida(n)]
        claras = [n for n in posibles if not n.startswith("09")] or (posibles if len(posibles) == 1 and (d.get("telefono") or any(n.startswith("09") and len(n) == 10 and n not in posibles for n in nums)) else [])
        ruc = claras[0] if len(set(claras)) == 1 else ""
    tel = d.get("telefono") or " • ".join(n for n in dict.fromkeys(nums) if n != ruc and re.fullmatch(r"09\d{8}|0[2-7]\d{7}", n))
    tel = re.sub(r"\+?593[ -]?(?=\d)", "0", tel).replace("00", "0", 1) if "593" in tel else tel
    f, c = crear_guia.telefonos(re.sub(r"(?<=\d)[ .-](?=\d)", "", tel))
    # dirección
    lista = []
    if d.get("direccion"):
        lista.append(d["direccion"] + (" Y " + d["secundaria"] if d.get("secundaria") and not re.search(r"(?i)\by\b", d["direccion"]) else ""))
    else:
        for l in sueltas:
            b = _liso(l)
            sin = re.sub(r"\+?\d[\d .-]{6,}\d", " ", b)
            if "@" not in l and _CALLE.search(sin) and re.search(r"\b(?:av|avenida|calle|cdla|ciudadela|sector|barrio|urb|urbanizacion|km|via|mz|manzana|villa|edificio|edif|esquina|junto|frente|diagonal|conjunto)\b|[a-z]{4,} (?:n?\d+[\w-]* )?y [a-z]{4,}", sin) and not re.search(r"\b(?:guitarra|bultos?|kilos?|kg|modelo)\b", sin):
                lista.append(re.sub(r"(?i)^.*?\b(?:enviar|entregar|despachar|mandar)\s+(?:a la direcci[oó]n|a|en|al)\s*:?\s*", "", l))
    # ciudad: la del título, o la última que se nombre en la dirección o sola en una línea
    esta = lambda t: next((x for x in ciudades if f" {x} " in " " + re.sub(r"[^a-z0-9ñ]+", " ", _liso(t)) + " "), "")
    ciudad = d.get("ciudad", "")
    ciudad = esta(ciudad) or ciudad if ciudad else next((x for l in sueltas if (x := esta(l)) and len(re.sub(r"[^a-z]", "", _liso(l))) <= len(x) + 22 and l not in lista), "")
    entera = ", ".join(x.strip(" ,.;") for x in lista[:2])
    if not ciudad and entera:                                      # “Loja y Sucre, Cuenca”: vale la del final
        for x in ciudades:
            if m := re.search(rf"[,.;\-–]\s*{re.escape(x)}\s*(?:[,.\-–]\s*[a-zñ ]{{3,20}})?\s*[.,]?$", _liso(entera)):
                ciudad, entera = x, entera[:m.start()].strip(" ,.;-")
                break
    if d.get("sector") and entera and reglas.busca(d["sector"]) not in reglas.busca(entera):
        entera += ", " + d["sector"]
    if d.get("referencia") and entera:
        entera += " - " + d["referencia"]
    nombre = d.get("nombre", "")
    if not nombre and (entera or ruc or c):
        for l in sueltas:
            b = re.sub(r"[^a-zñ ]", "", _liso(l)).split()
            if 2 <= len(b) <= 6 and not re.search(r"[\d@:?¿!]", l) and not _SALUDO.search(_liso(l)) and l not in lista and not esta(l):
                nombre = l
                break
    l = lambda t: " ".join(reglas.limpio(re.sub(r"[*_~`]", "", t or "")).split()).strip(" ,.;-")
    return {"nombre": l(nombre)[:100].upper(), "ruc": ruc, "telefono": " • ".join(dict.fromkeys(x for x in (c, f) if x)), "correo": d.get("correo", ""), "direccion": l(entera)[:250], "ciudad": l(ciudad).upper()[:60]}
