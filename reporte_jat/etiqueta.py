"""La etiqueta de la guía como imagen, para pegarla en la carta de constancia. El recorte es el de HAT OCÉANO v1.5."""
import struct, zlib

RECORTE = (.520, .006, .983, .239)          # izquierda, arriba, derecha, abajo: la primera etiqueta de la hoja de Servientrega


def lector():
    try:
        import pypdfium2
        return pypdfium2
    except Exception:
        return None


def _png(ancho, alto, paso, datos):
    filas = b"".join(b"\0" + datos[i * paso:i * paso + ancho * 3] for i in range(alto))
    t = lambda n, d: struct.pack(">I", len(d)) + n + d + struct.pack(">I", zlib.crc32(n + d))
    return b"\x89PNG\r\n\x1a\n" + t(b"IHDR", struct.pack(">IIBBBBB", ancho, alto, 8, 2, 0, 0, 0)) + t(b"IDAT", zlib.compress(filas, 9)) + t(b"IEND", b"")


def de_pdf(contenido, guia):
    """(imagen PNG, False) o (None, True) si el PDF dice otro número. (None, False) si no se pudo leer."""
    p = lector()
    if not p:
        return None, False
    try:
        doc = p.PdfDocument(contenido)
        try:
            hojas = [doc[i] for i in range(min(len(doc), 10))]
            textos = [h.get_textpage().get_text_range() for h in hojas]
            n = next((i for i, t in enumerate(textos) if guia in t.replace(" ", "")), None)
            if n is None and any(t.strip() for t in textos):
                return None, True
            h = hojas[n or 0]
            w, a = h.get_size()
            x0, y0, x1, y1 = RECORTE
            dentro = h.get_textpage().get_text_bounded(w * x0, a * (1 - y1), w * x1, a * (1 - y0)).replace(" ", "")
            corte = (w * x0, a * (1 - y1), w * (1 - x1), a * y0) if guia in dentro else (0, 0, 0, 0)       # si no es esa hoja, va entera
            b = h.render(scale=2.4 if any(corte) else 1.6, crop=corte, rev_byteorder=True, force_bitmap_format=p.raw.FPDFBitmap_BGR)
            return _png(b.width, b.height, b.stride, bytes(b.buffer)), False
        finally:
            doc.close()
    except Exception:
        return None, False


def imagen(contenido):
    """Una foto o captura de la etiqueta, tal cual."""
    return "png" if contenido[:8] == b"\x89PNG\r\n\x1a\n" else "jpeg" if contenido[:3] == b"\xff\xd8\xff" else ""
