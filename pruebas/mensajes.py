"""Pruebas duras del lector de WhatsApp. Mensajes, clientes y facturas inventados."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["REPORTE_JAT_DATOS"] = tempfile.mkdtemp()
from reporte_jat import mensajes
from reporte_jat.datos import Base, Invalido
bien = mal = 0
def ok(n, c, extra=""):
    global bien, mal
    bien += bool(c); mal += not c
    if not c: print("FALLA:", n, extra)
d = tempfile.mkdtemp(); b = Base(os.path.join(d, "a.db"), os.path.join(d, "r"))
P = "FAC-000-001-101-0000"
for ruc, r, dr, c in (("1", "MUSICA UNO", "AV. BOLIVAR 12-34 Y JUNIN", "MACHALA"), ("1", "MUSICA UNO", "CALLE SUCRE 5-67 Y ROCAFUERTE", "LOJA"), ("2", "SONIDO DOS", "GRAN COLOMBIA 7-89", "CUENCA"), ("3", "BANDA TRES", "AV. AMAZONAS N34", "QUITO"),
                      ("4", "RITMO CUATRO", "9 DE OCTUBRE 100", "GUAYAQUIL"), ("5", "X", "CALLE 1", "SANTA ROSA")):
    b.crear("J", "clientes", {"ruc": ruc * 10, "razon": r, "direccion": dr, "ciudad": c})
with b.cambio() as con:
    for n, c in ((31625, "MUSICA UNO"), (31626, "SONIDO DOS"), (31627, "BANDA TRES"), (31628, "RITMO CUATRO"), (31629, "SONIDO DOS"), (31630, "MUSICA UNO"), (31631, "SONIDO DOS"), (31632, "BANDA TRES"), (31633, "RITMO CUATRO")):
        i = b.insertar(con, "facturas", {"secuencial": f"{P}{n}", "cliente": c, "fecha": "2026-12-16"}); b.insertar(con, "despachos", {"factura_id": i})
    i = b.insertar(con, "facturas", {"secuencial": "FAC-000-012-101-000031630", "cliente": "OTRA SERIE"}); b.insertar(con, "despachos", {"factura_id": i})
b._reporte = None
b.crear("J", "online", {"serie": "FAC-000-012-101-000003896", "cliente": "ANA WEB"})
def leer(*t):
    return mensajes.leer(b, {"mensajes": [x if isinstance(x, dict) else {"quien": "Ventas", "cuando": "", "texto": x} for x in t]})
def ve(*t):
    """{número: {campo: valor}}"""
    return {int(f["secuencial"][-9:]): {c["campo"]: c["valor"] for c in f["cambios"]} for m in leer(*t)["mensajes"] for f in m["facturas"]}
SF = {"observaciones": "SOLO FACTURA"}
CASOS = {
 "Factura 31631 3 bultos": {31631: {"bultos": "3"}},
 "fac #31631 son 3 cajas, 12,5 kg": {31631: {"bultos": "3", "peso": "12.5"}},
 "FAC-000-001-101-000031631 solo factura": {31631: SF},
 "001-101-31631 SOLO FAC": {31631: SF},
 "La 31631 va solo la factura": {31631: SF},
 "31631 sólo factura": {31631: SF},
 "De la 31631 enviar únicamente documentos": {31631: SF},
 "31631 factura solamente": {31631: SF},
 "31631 un solo bulto": {31631: {"bultos": "1"}},
 "31631 bultos: 4": {31631: {"bultos": "4"}},
 "31631 en dos cartones": {31631: {"bultos": "2"}},
 "31631 5bultos": {31631: {"bultos": "5"}},
 "La 31630 va a Loja, 2 bultos": {31630: {"direccion": "CALLE SUCRE 5-67 Y ROCAFUERTE", "ciudad": "LOJA", "bultos": "2"}},
 "Factura 31632\nDirección: Av. Colón E4-56 y 9 de Octubre, Quito\n1 bulto": {31632: {"direccion": "Av. Colón E4-56 y 9 de Octubre, Quito", "bultos": "1"}},
 "Factura 31632\nDirección:\nAv. Colón E4-56\n2 bultos": {31632: {"direccion": "Av. Colón E4-56", "bultos": "2"}},
 "31632 enviar a la calle Los Pinos 45 sector norte 3 bultos por favor": {31632: {"direccion": "calle Los Pinos 45 sector norte", "bultos": "3"}},
 "31631 enviar a Guayaquil": {31631: {"ciudad": "GUAYAQUIL"}},
 "31630 solo factura, 31631 2 bultos, 31632 a Guayaquil 4 bultos": {31630: SF, 31631: {"bultos": "2"}, 31632: {"ciudad": "GUAYAQUIL", "bultos": "4"}},
 "31630 3 bultos\n31631 solo factura\n31632 2 bultos": {31630: {"bultos": "3"}, 31631: SF, 31632: {"bultos": "2"}},
 "3 bultos de la 31630, 2 bultos de la 31631": {31630: {"bultos": "3"}, 31631: {"bultos": "2"}},
 "Solo factura la 31630": {31630: SF},
 "Solo factura:\n31630\n31631\n31632": {31630: SF, 31631: SF, 31632: SF},
 "Facturas 31631 y 31632 van a Guayaquil": {31631: {"ciudad": "GUAYAQUIL"}, 31632: {"ciudad": "GUAYAQUIL"}},
 "31631/32/33 solo factura": {31631: SF, 31632: SF, 31633: SF},
 "31626 al 31629 solo factura": {31626: SF, 31627: SF, 31628: SF, 31629: SF},
 "Para Guayaquil:\n31631 2 bultos\n31632 3 bultos": {31631: {"ciudad": "GUAYAQUIL", "bultos": "2"}, 31632: {"ciudad": "GUAYAQUIL", "bultos": "3"}},
 "31631 retira el cliente": {31631: {"observaciones": "RETIRA EL CLIENTE"}},
 "31631 no despachar, falta el pago": {31631: {"observaciones": "NO DESPACHAR TODAVÍA"}},
 "31631 urgente 2 bultos": {31631: {"observaciones": "URGENTE", "bultos": "2"}},
 "FAC-000-012-101-000003896 a Cuenca, 1 caja": {3896: {"ciudad": "CUENCA", "bultos": "1"}},
 "Solo factura 31631, factura 31632 2 bultos": {31631: SF, 31632: {"bultos": "2"}},
 "SOLO FACTURA 31631": {31631: SF}, "solo fac. 31631 y 31632": {31631: SF, 31632: SF},
 "*31631*\n_3 bultos_": {31631: {"bultos": "3"}}, "Buenas, la 31631 por favor enviar a Av. Loja 3-45, Cuenca. Son 2 bultos, gracias": {31631: {"direccion": "Av. Loja 3-45, Cuenca", "bultos": "2"}},
 # lo que NO debe confundirse
 "hola buenos días": {}, "": {}, "llámame al 0991234567": {}, "te deposité $31631": {}, "el pago es 31631.50": {}, "son 25000 pesos": {}, "31999 3 bultos": {},
 "31631 tel 0991234567": {31631: {}}, "31631 total 450.00": {31631: {}}, "31631 ya tiene factura?": {31631: {}},
 "gracias, 3 bultos": {}, "guía 748000001 de la 31631": {31631: {}},
 "31631 va la factura con 2 bultos": {31631: {"bultos": "2"}},
 "31631 2 bultos y la factura 31632 1 bulto": {31631: {"bultos": "2"}, 31632: {"bultos": "1"}},
}
for t, q in CASOS.items():
    r = ve(t); ok(repr(t), r == q, r)
def uno(*t): return leer(*t)["mensajes"][0]["facturas"][0]
ok("factura que no está, la dice", leer("factura 99999 solo factura")["mensajes"][0]["no_estan"] == ["factura 99999"])
ok("número repetido en otra serie no se marca solo", not any(c["marcar"] for c in uno("31630 3 bultos")["cambios"]) and any("mismo número" in x for x in uno("31630 3 bultos")["ojo"]))
ok("uno claro sí se marca", all(c["marcar"] for c in uno("31631 3 bultos")["cambios"]))
r = leer("31631 y 31632 van en 2 bultos")["mensajes"][0]["facturas"]; ok("bultos de dos juntas: avisa y no marca", all(not f["cambios"][0]["marcar"] and "juntas" in f["ojo"][0] for f in r), r)
ok("mensaje siguiente de la misma persona", ve("31631, 31632", "van a Guayaquil") == {31631: {"ciudad": "GUAYAQUIL"}, 31632: {"ciudad": "GUAYAQUIL"}})
ok("de otra persona no se mezcla", ve({"quien": "A", "texto": "31631"}, {"quien": "B", "texto": "van a Guayaquil"}) == {31631: {}})
ok("si ya estaba completo no se mezcla", ve("31631 2 bultos", "van a Guayaquil") == {31631: {"bultos": "2"}})
ok("responde citando la factura", ve({"quien": "A", "texto": "son 3 bultos", "cita": "Bodega: factura 31631"}) == {31631: {"bultos": "3"}})
ok("cita que no suma", ve({"quien": "A", "texto": "ok", "cita": "factura 31631 3 bultos"}) == {})
r = leer("31632 2 bultos", "31632 perdón, son 4 bultos")["mensajes"]; ok("manda el mensaje más nuevo", [(m["facturas"][0]["cambios"][0]["valor"], m["facturas"][0]["cambios"][0]["marcar"]) for m in r] == [("4", True), ("2", False)], r)
ok("ciudad que no conoce, avisa", any("ciudad" in x for x in uno("31632 dirección: Calle Los Pinos 3")["ojo"]))
# lo copiado de WhatsApp
t = "[14:09, 15/12/2026] Bodega - Ventas: 31631 3 bultos\n[2:10 p. m., 15/12/2026] Ana: Factura 31632\nsolo factura\n[14:11, 15/12/2026] +593 99 000 0000: ok"
s = mensajes.separar(t); ok("separa lo copiado", [(x["quien"], x["texto"]) for x in s] == [("Bodega - Ventas", "31631 3 bultos"), ("Ana", "Factura 31632\nsolo factura"), ("+593 99 000 0000", "ok")], s)
r = mensajes.leer(b, {"texto": t}); ok("y lo lee, lo nuevo primero", [m["quien"] for m in r["mensajes"]] == ["Ana", "Bodega - Ventas"], r)
# guardar
f = uno("31631 solo factura, va a Guayaquil"); c = [x | {"id": f["id"], "tabla": f["tabla"], "secuencial": f["secuencial"]} for x in f["cambios"]]
g = mensajes.guardar(b, "J", c); l = b.linea(f["id"]); ok("guarda", g["guardados"] == 2 and l["transporte_f"] == "SOLO DOCUMENTO" and l["bultos_f"] == "SOLO DOCUMENTO" and l["ciudad_f"] == "GUAYAQUIL", (g, l))
ok("leer otra vez no repite", leer("31631 solo factura, va a Guayaquil") == {"mensajes": [], "iguales": 1, "leidos": 1})
ok("si otro cambió, no pisa", mensajes.guardar(b, "J", [{"id": f["id"], "tabla": "despachos", "campo": "ciudad", "valor": "QUITO", "antes": None, "secuencial": "x"}])["mal"] and b.linea(f["id"])["ciudad"] == "GUAYAQUIL")
b.cambiar("J", "despachos", f["id"], "observaciones", "OJO FRÁGIL"); x = uno("31631 solo factura"); ok("observación se suma, no se borra", x["cambios"][0]["valor"] == "OJO FRÁGIL · SOLO FACTURA")
b.cambiar("J", "despachos", f["id"], "bultos", "5"); x = uno("31631 3 bultos")["cambios"][0]; ok("lo ya escrito no se marca solo", not x["marcar"] and x["habia"] == "5")
b.cambiar("J", "despachos", f["id"], "guia", "748000001"); x = uno("31631 3 bultos"); ok("con guía avisa", "Ya tiene la guía" in x["ojo"][0])
h = b.q("SELECT id FROM historial WHERE accion='whatsapp' ORDER BY id DESC LIMIT 1")[0]["id"]; b.cambiar("J", "despachos", f["id"], "observaciones", "SOLO FACTURA")
hc = b.q("SELECT id FROM historial WHERE accion='whatsapp' AND campo='ciudad'")[0]["id"]; b.deshacer("J", hc); ok("se deshace en Historial", b.linea(f["id"])["ciudad"] is None)
try: mensajes.guardar(b, "J", [{"id": 1, "tabla": "despachos", "campo": "guia", "valor": "x"}]); ok("no deja tocar la guía", False)
except Invalido: ok("no deja tocar la guía", True)
# calles con nombre de ciudad: la ciudad equivocada mandaría la mercadería a otro lado
from reporte_jat import mensajes as ms_
class _B: ajuste = lambda s, *a: None; reporte = lambda s: []; q = lambda s, t, *a: [{"ciudad": c} for c in ("Quito", "Loja", "Cuenca", "Machala")] if "ciudad" in t else []
D_ = lambda t: ms_.Lector(_B()).datos(t).get("ciudad")
for t, c in (("Dirección: Av. Quito 100 y Loja\nCiudad: Ambato", "AMBATO"), ("Dirección: Av. Quito 100 y Loja", None), ("Dirección: Av. Quito 100 y Loja, Cuenca", "CUENCA"), ("Dirección: Sucre 1-2, Loja y Bolívar", None), ("Dirección: Bolívar 1-2 y Sucre - Machala", "MACHALA"),
             ("enviar a Loja", "LOJA"), ("Para Machala\nDirección: Av. Quito 5", "MACHALA"), ("Dirección: Calle Loja 5-6 y Sucre\nCiudad: *Quito*", "QUITO"), ("Ciudad: Cuenca, 3 bultos", "CUENCA")): ok("ciudad de " + repr(t), D_(t) == c, D_(t))
for raro in ("😀" * 3000, "31631 " * 2000, "/" * 5000, "31631/32" * 900, "(" * 4000 + "31631", "İ 31631 3 bultos ſ", "a " * 2400, "dir " * 1200, "31626 al 31629 " * 300):
    t0 = time.time(); leer(raro); ok("raro no lo traba", time.time() - t0 < 2, (raro[:20], time.time() - t0))
t0 = time.time(); leer(*["31631 3 bultos, va a Guayaquil"] * 300); ok("300 mensajes rápido", time.time() - t0 < 3, time.time() - t0)
ok("letras raras", ve("İ 31632 3 bultos ſ") == {31632: {"bultos": "3"}})
b.cerrar(); print(f"{bien} pruebas de mensajes bien, {mal} mal"); sys.exit(bool(mal))
