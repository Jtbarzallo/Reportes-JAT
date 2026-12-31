"""Pruebas duras del Navegador JAT en Windows, con páginas y datos inventados.
Solo para GitHub Actions: cambia el archivo hosts de la máquina de prueba para imitar OneView, LAAR y otra página ajena."""
import base64, io, json, os, re, ssl, subprocess, sys, tempfile, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
if not os.environ.get("GITHUB_ACTIONS"): sys.exit("Solo en GitHub Actions")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXE = os.path.abspath(sys.argv[1]); T = tempfile.mkdtemp()
os.environ.update(REPORTE_JAT_DATOS=T + r"\r", REPORTE_JAT_DOCS=T + r"\rd", NAVEGADOR_JAT_DATOS=T + r"\n", NAVEGADOR_JAT_DOCS=T + r"\nd",
                  NAVEGADOR_JAT_PRUEBA="--remote-debugging-port=9333 --ignore-certificate-errors", NAVEGADOR_JAT_VIGIA="3600", NAVEGADOR_JAT_CHAT="2")
import websocket
from pywinauto import Desktop
from reporte_jat import servidor

bien = mal = 0
def ok(n, c, extra=""):
    global bien, mal
    bien += bool(c); mal += not c
    print("bien " if c else "FALLA", n, "" if c else extra, flush=True)
def espera(f, s=20):
    fin = time.time() + s
    while time.time() < fin:
        try:
            x = f()
            if x: return x
        except Exception as e: espera.ultimo = repr(e)
        time.sleep(.3)
    return None
def foto(n):
    n = str(n)
    from PIL import ImageGrab
    b = io.BytesIO(); ImageGrab.grab().convert("RGB").save(b, "JPEG", quality=72); t = base64.b64encode(b.getvalue()).decode()
    for i in range(0, len(t), 2000): print(f"IMG{n}:" + t[i:i + 2000])

# ---------------------------------------------------------- páginas imitadas
P = "FAC-000-001-101-000099"
EXTRA = []; LOGIN = []; PEDIDO = []
FILAS = "".join(f"<tr><td>{n}</td><td><a>{P}{n}</a></td><td>{time.strftime('%Y-%m-%d')}</td><td>{c}</td><td>AGENTE A.</td><td>CR</td><td></td><td>10.00</td><td>0.00</td><td>10.00</td><td>1.50</td><td>11.50</td><td>0.00</td><td>11.50</td><td>Detalles <a href=# onclick=\"return imp({n})\">Imprimir</a></td></tr>"
                for n, c in ((620, "CLIENTE UNO"), (621, "CLIENTE DOS"), (623, 'CLIENTE "TRES" & \'HIJOS\' ÑANDÚ')))
ONE = "<title>OneView</title><script>function imp(n){setTimeout(function(){var w=window.open('','_blank');setTimeout(function(){w.document.write('<title>Fac '+n+'</title><h1>FACTURA DE PRUEBA '+n+'</h1><p>Teclado de prueba, una unidad, valor 11.50</p>');w.document.close()},600)},500);return false}</script><h1>OneView de prueba</h1><button id=p onclick=\"var w=window.open('','_blank');w.document.write('<title>Recibo</title><h1>RECIBO 1</h1>')\">Imprimir</button> <a id=m href=https://malo.test/>ajena</a> <a id=s href=/sale>sale</a> <button id=v onclick=\"window.open('https://malo.test/v')\">v</button>" \
      "<table border=1><tr><th>No.<th>Secuencial<th>Fecha de comprobante<th>Razón social<th>Agente<th>Evento<th>Secuencial recibo<th>Base imponible<th>Descuento<th>Subtotal<th>Impuesto<th>Total<th>Cancelado<th>Saldo<th></tr>" + FILAS + "</table>"
C = lambda t: f"<p><label>{t}</label> <input></p>"
LAAR = "<title>LAAR</title><h1>Crear Guías (prueba)</h1><p><label>Tipo de Servicio</label> <select><option><option>CARGA</select></p><p><label>Ciudad</label> <select><option><option>CUENCA - AZUAY<option>QUITO - PICHINCHA</select></p>" + \
       "".join(map(C, ["Nombre", "Cédula o Ruc", "Calle Principal", "Número de Calle", "Calle Secundaria", "Teléfono", "Celular", "Correo", "Referencia", "Comentario", "Cantidad", "Peso Kg", "Contenido"])) + \
       "".join(f"<label><input type=radio name=t>{t}</label>" for t in ("Grande", "Mediano", "Pequeño", "Mixto")) + \
       "<button id=g onclick=\"document.body.insertAdjacentHTML('beforeend','<pre>LC56000777\\nDESTINO: CLIENTE UNO\\nPIEZAS</pre>')\">GUIA</button>"
_m = lambda q, t, cita="": f'<div class="copyable-text" data-pre-plain-text="[14:09, 16/12/2026] {q}: ">' + (f'<div class="quoted-mention"><span class="selectable-text">{cita}</span></div>' if cita else "") + f'<span class="selectable-text copyable-text"><span>{t}</span></span></div><span>14:09</span>'
WA = "<title>WhatsApp</title><h1>WhatsApp de prueba</h1><div id=side><div id=bus contenteditable=true>viejo</div><button id=chip role=tab aria-selected=false>TECNODIGI 1</button><div role=listitem><span title=\"Chat Ventas\">Chat Ventas</span><span title=\"Buscar en TECNODIGI\">x</span></div><div role=listitem><span title=\"Bodega Prueba\">Bodega Prueba</span><div>5:23 p. m.</div><span>Ana: factura 99621</span></div></div><div id=caja contenteditable=true>no tocar</div><button id=ch onclick=\"document.getElementById('main').hidden=0;document.getElementById('main').innerHTML=document.getElementById('t').innerHTML\">Chat Ventas</button><div id=main hidden></div><template id=t><header><span dir=auto>Chat Ventas</span></header>" + \
     _m("Ana Ventas", "Buenos días") + _m("Ana Ventas", "Factura 99620<br>Dirección: Av. Loja 3-45, Cuenca<br>3 bultos") + _m("Luis", "<b>99621</b> solo factura &lt;img src=x onerror=alert(1)&gt;") + _m("Luis", "son 2 cajas", "Pedro: factura 99623") + "</template>"
class W(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        h = (self.headers.get("Host") or "").split(":")[0]
        if "oneview" in h and "ListaFacturas.do" in self.path or "Ride.do" in self.path:
            PEDIDO.append(self.path); b = b"%PDF-1.4 prueba" if "Ride.do" in self.path else f"<!doctype html><h3>Lista de Facturas</h3><table><tr><td>{P}620</td><td><a title='Ride' href='Ride.do?x=1#!ajax=true'>Ride</a></td></tr></table>".encode()
            self.send_response(200); self.send_header("Content-Type", "application/pdf" if "Ride.do" in self.path else "text/html"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b); return
        if self.path == "/sale":
            self.send_response(302); self.send_header("Location", "https://malo.test/robado"); self.send_header("Content-Length", "0"); self.end_headers(); return
        t = ("<title>OneView</title><form>Usuario <input> Clave <input type=password></form>" if LOGIN else ONE.replace("</table>", "".join(EXTRA) + "</table>")) if "oneview" in h else ONE if "oneview" in h else WA if "whatsapp" in h else LAAR if "laar" in h else "<title>MALO</title>MALO"
        b = ("<!doctype html><meta charset=utf-8>" + t).encode(); self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
with open(r"C:\Windows\System32\drivers\etc\hosts", "a") as f: f.write("\n127.0.0.1 oneview.lavictoria.ec fenix.laarcourier.com servicli.servientrega.com.ec malo.test 1drv.ms web.whatsapp.com\n")
from cryptography import x509; from cryptography.x509.oid import NameOID; from cryptography.hazmat.primitives import hashes, serialization as se; from cryptography.hazmat.primitives.asymmetric import ec
import datetime as dt
k = ec.generate_private_key(ec.SECP256R1()); nm = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "prueba")]); z = dt.datetime.now(dt.timezone.utc)
ce = x509.CertificateBuilder().subject_name(nm).issuer_name(nm).public_key(k.public_key()).serial_number(1).not_valid_before(z - dt.timedelta(1)).not_valid_after(z + dt.timedelta(30)).sign(k, hashes.SHA256())
with open(T + r"\c.pem", "wb") as f: f.write(k.private_bytes(se.Encoding.PEM, se.PrivateFormat.PKCS8, se.NoEncryption()) + ce.public_bytes(se.Encoding.PEM))
s1 = ThreadingHTTPServer(("127.0.0.1", 8080), W); s2 = ThreadingHTTPServer(("127.0.0.1", 443), W)
cx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); cx.load_cert_chain(T + r"\c.pem"); s2.socket = cx.wrap_socket(s2.socket, server_side=True)
for s in (s1, s2): threading.Thread(target=s.serve_forever, daemon=True).start()
app = servidor.App(); srv = servidor.crear(app); threading.Thread(target=srv.serve_forever, daemon=True).start()

def clic(t):
    b = boton(t); espera(lambda: b.exists() and b.is_enabled()); b.click_input()
def escribe(casilla, t):
    c = ventana().child_window(title=casilla, control_type="Edit"); espera(c.exists); c.set_edit_text(t)

# ------------------------------------------------- mirar dentro de las páginas
class Pag:
    def __init__(self, d): self.d = d; self.ws = websocket.create_connection(d["webSocketDebuggerUrl"], timeout=45, suppress_origin=True); self.n = 0
    def evaluate(self, js, *arg):
        if arg or re.match(r"(async )?\w+ =>", js): js = f"({js})({', '.join(map(json.dumps, arg))})"
        self.n += 1; self.ws.send(json.dumps({"id": self.n, "method": "Runtime.evaluate", "params": {"expression": js, "awaitPromise": True, "returnByValue": True, "userGesture": True}}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("id") == self.n: break
        if "error" in m or "exceptionDetails" in m["result"]: raise RuntimeError(json.dumps(m)[:600])
        return m["result"]["result"].get("value")
    def inner_text(self, q): return self.evaluate("q => document.querySelector(q)?.innerText || ''", q)
    def hay(self, q): return self.evaluate("q => !!document.querySelector(q)", q)
    def click(self, q):
        js = "q => { const e = q.startsWith('text=') ? [...document.querySelectorAll('button,a')].find(x => x.textContent.trim() === q.slice(5)) : document.querySelector(q); if (e) setTimeout(() => e.click()); return !!e; }"
        if not espera(lambda: self.evaluate(js, q)): raise RuntimeError("no encuentro " + q)
conocidas = {}
def paginas():
    l = [x for x in json.load(urllib.request.urlopen("http://127.0.0.1:9333/json/list", timeout=5)) if x["type"] in ("page", "webview")]
    for x in l:
        if x["id"] not in conocidas: conocidas[x["id"]] = Pag(x)
        conocidas[x["id"]].url, conocidas[x["id"]].titulo = x["url"], x["title"]
    return [conocidas[x["id"]] for x in l]
def pag(x): return next((p for p in paginas() if p.url.split("://")[-1].startswith(x)), None)

# ------------------------------------------------------------------ ventana
def ventana(): return Desktop(backend="uia").window(title="Navegador JAT", control_type="Window", top_level_only=True)
def boton(t, **k): return ventana().child_window(title=t, control_type="Button", **k)
def toca(t): espera(lambda: boton(t).exists() and boton(t).is_enabled()); boton(t).invoke()
def texto(t): return espera(lambda: ventana().child_window(title=t, control_type="Text").exists(), 10)

def todo():
    global srv, nav
    t0 = time.time(); nav = subprocess.Popen([EXE])
    if True:
        rep = espera(lambda: pag("127.0.0.1:8770"), 60); ok("abre", rep)
        if not rep: foto(0); print(espera.ultimo, nav.poll()); return
        ok("aparece Reporte JAT", espera(lambda: rep.evaluate("!!document.querySelector('main')"))); print(f"Reporte visible en {time.time() - t0:.1f} s")
        ok("Reporte sabe que está en el Navegador", "NavegadorJAT/" in rep.evaluate("navigator.userAgent"))
        rep.evaluate("location.hash='#oneview'"); ok("no pide arrastrar favoritos", espera(lambda: "botón amarillo" in rep.inner_text("main")) and "arrastra" not in rep.inner_text("main"))
        ok("solo carga lo que se usa", len(paginas()) == 1, [p.url for p in paginas()])
        rep.click("text=Abrir OneView"); one = espera(lambda: pag("oneview.lav")); ok("Abrir OneView va a su pestaña", one and espera(lambda: len(paginas()) == 2), [p.url for p in paginas()])
        espera(lambda: one.hay("#p")); ok("la otra página no ve la marca", "NavegadorJAT" not in one.evaluate("navigator.userAgent")); time.sleep(1); foto(1)
        toca("JAT Facturas: pasar al Reporte")
        ok("JAT Facturas registra", espera(lambda: len(app.base.q("SELECT 1 FROM facturas")) == 3), app.base.q("SELECT secuencial, cliente FROM facturas"))
        ok("nombres raros llegan iguales", [f["cliente"] for f in app.base.q("SELECT cliente FROM facturas ORDER BY secuencial")][-1] == 'CLIENTE "TRES" & \'HIJOS\' ÑANDÚ')
        ok("muestra lo registrado en la misma pestaña", espera(lambda: "Se registraron 3" in rep.inner_text("main")) and len(paginas()) == 2); ok("avisa el salto", "99622" in rep.inner_text("main")); time.sleep(1); foto(2)
        toca("OneView"); toca("JAT Facturas: pasar al Reporte"); ok("repetir no duplica", espera(lambda: "No había facturas nuevas" in rep.inner_text("main")) and len(app.base.q("SELECT 1 FROM facturas")) == 3)
        # ventana de impresión de OneView
        toca("OneView"); one.click("#p"); rec = espera(lambda: next((p for p in paginas() if p.titulo == "Recibo"), None)); ok("la ventana de Imprimir se abre y se llena", rec and "RECIBO 1" in rec.inner_text("body"))
        ok("con su botón para cerrar", espera(lambda: boton("Cerrar Ventana").exists())); rec.evaluate("window.close()"); ok("y se cierra sola", espera(lambda: len(paginas()) == 2)); ok("vuelve a OneView", espera(lambda: boton("JAT Facturas: pasar al Reporte").exists()))
        # fila por imprimir: desde Reporte, y tocando Imprimir en OneView
        est = lambda n: next(iter(app.base.q("SELECT estado FROM impresas WHERE secuencial=?", f"{P}{n}")), {}).get("estado")
        toca("Reporte JAT"); rep.evaluate("location.hash='#pendientes'"); espera(lambda: rep.evaluate("!!document.querySelector('.pen-ini, #revision')"))
        boton_ = lambda t: rep.evaluate("t => { const b = [...document.querySelectorAll('main button')].find(b => b.textContent.startsWith(t)); if (b) setTimeout(() => b.click()); return !!b; }", t); nume = lambda: rep.inner_text(".pen-num")
        boton_("Seguir sin esperar"); espera(lambda: rep.evaluate("!!document.querySelector('.pen-ini')")); time.sleep(1); foto(19); boton_("Imprimir facturas"); ok("Pendientes muestra una de tres", espera(lambda: "1 de 3" in rep.inner_text(".pen-cuenta")) and nume() == "99620", rep.inner_text("main")); boton_("Escoger otra"); espera(lambda: rep.evaluate("!!document.querySelector('#ficha .pen')")); rep.evaluate("document.querySelectorAll('#ficha .pen')[1].click()"); ok("escoge otra", espera(lambda: nume() == "99621"), nume()); time.sleep(1)
        boton_("Imprimir"); ok("Imprimir desde Pendientes", texto("Factura 99621: ¿salió bien el papel?") and espera(lambda: est(621) == "abierta"), est(621)); time.sleep(3); toca("No salió")
        ok("vuelve a Pendientes", espera(lambda: est(621) is None) and espera(lambda: rep.evaluate("location.hash") == "#pendientes" and nume() == "99621"), rep.evaluate("location.hash"))
        rep.evaluate("location.hash='#imprimir'"); ok("las nuevas entran en la fila", espera(lambda: rep.evaluate("document.querySelectorAll('.imp').length") == 3), rep.inner_text("main")); foto(20)
        rep.evaluate(f"[...document.querySelectorAll('.imp[data-sec=\"{P}620\"] button')].find(b=>b.textContent==='Imprimir').click()")
        rec = espera(lambda: next((p for p in paginas() if p.titulo == "Fac 620"), None)); ok("Imprimir desde la fila abre la factura", rec, [p.titulo for p in paginas()]); ok("queda como abierta, no como impresa", espera(lambda: est(620) == "abierta"), est(620))
        ok("pregunta si salió el papel", texto("Factura 99620: ¿salió bien el papel?")); time.sleep(4); foto(21)
        toca("Sí, ya está impresa"); ok("queda impresa y vuelve a la fila", espera(lambda: est(620) == "impresa") and espera(lambda: rep.evaluate("document.querySelectorAll('.imp').length") == 2), est(620)); ok("la ventana se cierra", espera(lambda: len(paginas()) == 2))
        toca("OneView"); one.evaluate("[...document.querySelectorAll('tr')].find(t=>t.textContent.includes('99621')).querySelector('a[onclick]').click()"); ok("tocada en OneView también cuenta", texto("Factura 99621: ¿salió bien el papel?") and espera(lambda: est(621) == "abierta"))
        time.sleep(3); toca("No salió"); ok("no salió: sigue en la fila", espera(lambda: est(621) is None)); ok("sigue en OneView", espera(lambda: boton("JAT Facturas: pasar al Reporte").exists()))
        one.evaluate("[...document.querySelectorAll('tr')].find(t=>t.textContent.includes('99620')).querySelector('a[onclick]').click()"); ok("avisa si ya se imprimió", espera(lambda: ventana().child_window(title_re="OJO: ya la imprimiste.*", control_type="Text").exists())); foto(22); time.sleep(3); toca("Cerrar Fac 620" if boton("Cerrar Fac 620").exists() else "Cerrar Factura 99620"); ok("y no pierde que ya salió", est(620) == "impresa")
        one.evaluate("document.querySelectorAll('tr').forEach(t=>{if(t.textContent.includes('99623'))t.remove()})"); toca("Reporte JAT"); rep.evaluate(f"[...document.querySelectorAll('.imp[data-sec=\"{P}623\"] button')].find(b=>b.textContent==='Imprimir').click()")
        ok("si no está a la vista, guía a la persona", espera(lambda: ventana().child_window(title_re="Abre la lista Facturación.*99623.*", control_type="Text").exists())); foto(23)
        toca("Recargar"); time.sleep(2); toca("Ya está a la vista"); ok("y sigue desde ahí", texto("Factura 99623: ¿salió bien el papel?")); time.sleep(3); toca("Sí, ya está impresa"); ok("fila de una", espera(lambda: est(623) == "impresa") and espera(lambda: rep.evaluate("document.querySelectorAll('.imp').length") == 1)); toca("OneView")
        # WhatsApp: busca el número y lee solo el chat abierto, únicamente si está en la lista TECNODIGI
        toca("Reporte JAT"); rep.evaluate("location.hash='#imprimir'"); espera(lambda: rep.hay("#estado")); rep.evaluate(f"chrome.webview.postMessage('whatsapp:{P}620')")
        notas = lambda: len(app.base.q("SELECT 1 FROM notas")); wa = espera(lambda: pag("web.whatsapp.com")); ok("busca el número en WhatsApp", espera(lambda: wa.inner_text("#bus").strip() == "99620"), wa and wa.inner_text("#bus")); ok("nunca escribe en el chat", wa.inner_text("#caja") == "no tocar"); wa.click("#ch"); time.sleep(6); foto(31)
        ok("sin elegir TECNODIGI no lee nada", notas() == 0 and not app.base.ajuste("wa_chats"), app.wa); wa.evaluate("document.querySelector('#chip').setAttribute('aria-selected','true')")
        ok("avisa el chat que falta leer", espera(lambda: app.notas.por_leer() == ["Bodega Prueba"], 20), app.notas.lista)
        ok("chat de TECNODIGI: lo lee solo", espera(lambda: notas() == 3, 30), (app.wa, app.base.q("SELECT secuencial, texto FROM notas"))); ok("aprende los nombres de la lista", app.base.ajuste("wa_chats") == ["Chat Ventas", "Bodega Prueba"], app.base.ajuste("wa_chats"))
        wa.evaluate("document.querySelector('#main header span').textContent='Familia';document.querySelector('#main .selectable-text').textContent='Factura 99623 con 9 bultos'"); time.sleep(7); ok("otro chat se descarta", notas() == 3 and app.wa["estado"] == "otro", app.wa)
        ok("y lo dice arriba", "WhatsApp: leído" in rep.inner_text("#estado"), rep.inner_text("#estado")); wa.evaluate("document.querySelector('#chip').setAttribute('aria-selected','false')"); toca("Reporte JAT"); rep.evaluate("location.hash='#pendientes'"); time.sleep(1); foto(30); rep.evaluate("location.hash='#imprimir'"); toca("OneView")
        # la guía en PDF se ve adentro, sin descargarla ni abrir otra ventana
        from pypdf import PdfWriter
        w_ = PdfWriter(); w_.add_blank_page(400, 500); gp_ = T + r"\748000001.pdf"; w_.write(gp_); app.guias._lista = [(gp_, 1.0, 1)]; app.guias._dest[gp_] = ((1.0, 1), {}, {"guias": ["748000001"], "peso": None, "bultos": None})
        i_ = app.base.q("SELECT d.id FROM despachos d JOIN facturas f ON f.id=d.factura_id WHERE f.cliente='CLIENTE UNO'")[0]["id"]; app.base.cambiar("J", "despachos", i_, "guia", "748000001"); n_ = len(paginas()); toca("Reporte JAT")
        rep.evaluate(f"void verGuia({{tabla:'despachos',id:{i_},guia:'748000001',secuencial:'{P}620'}})"); ok("se ve la guía", espera(lambda: rep.hay("#visor iframe"))); time.sleep(4); foto(50); ok("sin ventanas nuevas ni bloqueo", len([p for p in paginas() if not p.url.startswith(("blob:", "chrome-extension:", "edge:"))]) == n_ and not ventana().child_window(title="Esta página no es de Reporte JAT", control_type="Text").exists(), [p.url for p in paginas()])
        rep.click("text=Cerrar"); ok("se cierra", espera(lambda: not rep.hay("#visor"))); app.base.cambiar("J", "despachos", i_, "guia", None); app.guias._lista = []
        # guía Tecnodigi: en la guía de remisión el botón cambia, y sin nada preparado lo explica sin tocar la hoja
        toca("OneView"); ov_ = pag("oneview.lav"); u_ = ov_.url; ov_.evaluate("void setTimeout(() => { location.href = '/OneView/Inventario/GuiaRemision.do?x=1' })"); GT = "JAT Guía: llenar la guía Tecnodigi"
        ok("botón de la guía Tecnodigi", espera(lambda: boton(GT).exists())); toca(GT); ov_ = espera(lambda: pag("oneview.lav")); ok("explica qué falta", espera(lambda: "Primero, en Reporte JAT" in ov_.inner_text("#jat-barra"))); foto(51)
        ov_.evaluate(f"void setTimeout(() => {{ location.href = {u_!r} }})"); ok("al volver, el de facturas", espera(lambda: boton("JAT Facturas: pasar al Reporte").exists()))
        # vigía: lee la lista sola, sin duplicar, y avisa si se cerró la sesión
        toca("Reporte JAT"); EXTRA.append(FILAS.split("</tr>")[0].replace("620", "624").replace("CLIENTE UNO", "CLIENTE VIGIA") + "</tr>"); rep.evaluate("chrome.webview.postMessage('vigia:ahora')")
        ok("trae sola la factura nueva", espera(lambda: len(app.base.q("SELECT 1 FROM facturas WHERE cliente='CLIENTE VIGIA'")) == 1, 60) and len(app.base.q("SELECT 1 FROM facturas")) == 4, app.base.q("SELECT secuencial FROM facturas"))
        ok("y lo dice arriba", espera(lambda: "lee sola cada" in rep.inner_text("#estado")), rep.inner_text("#estado")); time.sleep(1); foto(40)
        rep.evaluate("chrome.webview.postMessage('vigia:ahora')"); time.sleep(12); ok("otra vez no duplica", len(app.base.q("SELECT 1 FROM facturas")) == 4)
        LOGIN.append(1); rep.evaluate("chrome.webview.postMessage('vigia:ahora')"); ok("sesión cerrada: avisa", espera(lambda: "entra otra vez" in rep.inner_text("#estado"), 60), rep.inner_text("#estado")); foto(41); LOGIN.clear()
        toca("OneView"); one = espera(lambda: pag("oneview.lav")); one.evaluate("location.reload()"); time.sleep(2); one.evaluate("document.body.insertAdjacentHTML('beforeend','<input id=x>');document.getElementById('x').value='a medio escribir'")
        toca("Reporte JAT"); rep.evaluate("chrome.webview.postMessage('vigia:ahora')"); ok("no le cambia la página si escribe", espera(lambda: "medio escribir" in rep.inner_text("#estado"), 30) and one.evaluate("document.getElementById('x')?.value") == "a medio escribir")
        espera(lambda: rep.evaluate("!E.ride?.va"), 60); PEDIDO.clear(); antes = one.evaluate("location.href"); rep.evaluate("(E.ride||={no:{}}).no={};window.__r=0;(f=>{jatRide=async r=>{window.__r=r;await f(r)}})(jatRide);traerRides([{sec:'%s620',fecha:'2026-12-01'}],true,'solo')" % P)
        ok("busca la factura en OneView y trae el Ride", espera(lambda: rep.evaluate("!!window.__r"), 60) and rep.evaluate("atob(__r.facturas[0].pdf)") == "%PDF-1.4 prueba" and rep.evaluate("__r.estado") == "bien", (rep.evaluate("JSON.stringify(window.__r)"), PEDIDO)); ok("sin mover la página de OneView", one.evaluate("location.href") == antes)
        toca("OneView"); one.evaluate("location.reload()"); time.sleep(2)
        # páginas ajenas
        for q, n in (("#m", "enlace"), ("#s", "redirección"), ("#v", "ventana")):
            one.evaluate(f"document.querySelector('{q}').click()"); ok(f"bloquea página ajena por {n}", texto("Esta página no es de Reporte JAT") and not pag("malo"), [p.url for p in paginas()])
            if q == "#m": foto(3)
            toca("Volver"); ok("y OneView sigue ahí", espera(lambda: one.hay("#p")))
        # pedidos de WhatsApp
        clic("WhatsApp"); wa = espera(lambda: pag("web.whatsapp.com")); espera(lambda: wa.hay("#ch")); wa.click("#ch"); time.sleep(1); foto(8); toca("JAT WhatsApp: leer facturas")
        ok("lee el chat y lo muestra en Reporte", espera(lambda: rep.evaluate("document.querySelectorAll('.msj-fac').length") == 3), rep.inner_text("main")); time.sleep(1); foto("88")
        ok("no guardó nada todavía", not app.base.q("SELECT 1 FROM historial WHERE accion='whatsapp'")); ok("el texto no se ejecuta", not rep.hay(".msj img"))
        rep.evaluate("document.querySelector('.msj-barra .oro').click()"); L = lambda c: next(x for x in app.base.reporte() if x["cliente"].startswith(c))
        ok("guarda dirección y bultos", espera(lambda: L("CLIENTE UNO")["bultos"] == "3") and "Av. Loja 3-45" in L("CLIENTE UNO")["direccion_f"], L("CLIENTE UNO")); ok("solo factura", L("CLIENTE DOS")["transporte_f"] == "SOLO DOCUMENTO"); ok("respuesta citando la factura", L('CLIENTE "TRES"')["bultos"] == "2")
        ok("no queda pendiente", espera(lambda: "No queda nada pendiente" in rep.inner_text("main")), rep.inner_text("main"))
        # guía en LAAR, de principio a fin
        d = app.base.q("SELECT d.id FROM despachos d JOIN facturas f ON f.id=d.factura_id WHERE f.cliente='CLIENTE UNO'")[0]["id"]
        datos = dict(id=d, tabla="despachos", nombre="CLIENTE UNO", ruc="0100000001", ciudad="CUENCA", calle="CALLE UNO", numero="1-23", secundaria="CALLE DOS", telefono="072000000", celular="0990000000", correo="a@b.c", contenido="INSTRUMENTOS MUSICALES", tamano="Mixto", comentario=P + "620", peso="32.5", bultos="3", transporte="LAAR COURIER")
        rep.evaluate("async d => { const p = await pedir('guia/preparar', d); pasosGuia(p.id, 'despachos', d.nombre, d.transporte, p.pdf); }", datos)
        toca("Reporte JAT"); ok("los pasos dicen botón amarillo", "botón amarillo JAT Guía" in rep.inner_text("#ficha") and "arrastra" not in rep.inner_text("#ficha"))
        rep.click("text=Abrir LAAR"); la = espera(lambda: pag("fenix.laar")); espera(lambda: la.hay("#g")); ok("LAAR en su pestaña", len(paginas()) == 4)
        toca("JAT Guía: llenar la guía"); lleno = espera(lambda: "Todo lleno" in la.inner_text("#jat-barra"), 40)
        ok("JAT Guía llena LAAR", lleno, la.inner_text("body")[-300:]); ok("con los datos correctos", la.evaluate("[...document.querySelectorAll('p input')].map(x=>x.value)")[10:13] == ["3", "32.50", "INSTRUMENTOS MUSICALES"], la.evaluate("[...document.querySelectorAll('p input')].map(x=>x.value)"))
        ok("el puente se cerró solo", espera(lambda: len(paginas()) == 4, 35), [p.url for p in paginas()]); foto(4)
        ok("nunca tocó GUIA", "LC56" not in la.inner_text("body")); la.click("#g"); la.click("text=Guardar en el Reporte")
        ok("el número pasa al Reporte", espera(lambda: app.base.linea(d)["guia_f"] == "LC56000777"))
        # el Reporte no se deja mandar por una página cualquiera
        ok("OneView no puede escribir en Reporte", one.evaluate("fetch('http://127.0.0.1:8770/api/crear',{method:'POST',headers:{'X-JAT':'1'},body:'{}'}).then(()=>1,()=>0)") == 0)
        # letra grande, y se recuerda
        toca("LAAR"); toca("Letra más grande"); toca("Letra más grande"); a = espera(lambda: json.load(open(T + r"\n\ajustes.json", encoding="utf-8"))["zoom"].get("LAAR") == 120); ok("recuerda el tamaño de letra", a)
        ok("ajustes con respaldo", os.path.exists(T + r"\nd\Navegador JAT (respaldo).json"))
        # enlace del Excel: solo acepta Microsoft, y se guarda
        guardado = lambda: json.load(open(T + r"\n\ajustes.json", encoding="utf-8"))
        clic("Excel en línea"); escribe("Enlace", "https://malo.test/x"); clic("Guardar"); ok("no acepta un enlace que no es de Excel", espera(lambda: boton("OK").exists()) and not guardado()["excel"]); clic("OK")
        clic("Excel en línea"); escribe("Enlace", "https://1drv.ms/x/prueba"); clic("Guardar"); ok("guarda el enlace del Excel", espera(lambda: guardado()["excel"] == "https://1drv.ms/x/prueba")); ok("y lo abre", espera(lambda: pag("1drv.ms")))
        # permitir una página y quitarla
        toca("OneView"); one.click("#m"); texto("Esta página no es de Reporte JAT"); clic("Permitir esta página"); espera(lambda: boton("Agregar").exists()); foto(6); clic("Agregar")
        ok("página permitida abre con su botón", espera(lambda: pag("malo.test")) and boton("malo.test").exists() and guardado()["extras"][0]["nombre"] == "malo.test")
        clic("Menú"); time.sleep(1); foto(7); Desktop(backend="uia").window(title="Páginas permitidas", control_type="MenuItem", top_level_only=False).click_input(); espera(lambda: boton("Quitar").exists()); clic("Quitar")
        ok("y se puede quitar", espera(lambda: not guardado()["extras"] and not pag("malo.test")))
        toca("LAAR")
        # abrirlo otra vez no hace otro
        t = time.time(); ok("segunda copia se cierra y trae la primera", subprocess.run([EXE], timeout=20).returncode == 0 and nav.poll() is None); ok("queda en Reporte JAT", espera(lambda: not boton("JAT Guía: llenar la guía").exists()))
        # Reporte apagado y encendido
        srv.shutdown(); srv.server_close(); toca("Recargar"); ok("dice que está apagado", texto("Reporte JAT está apagado")); foto(5)
        srv = servidor.crear(app); threading.Thread(target=srv.serve_forever, daemon=True).start(); ok("al encenderse vuelve solo", espera(lambda: not ventana().child_window(title="Reporte JAT está apagado", control_type="Text").exists() and rep.hay("main"), 25))
        ventana().close(); ok("se cierra bien", espera(lambda: nav.poll() == 0, 20), nav.poll())
try: todo()
except Exception:
    import traceback
    ok("sin cortes", False, traceback.format_exc()); foto(9)
    try: print(urllib.request.urlopen("http://127.0.0.1:9333/json/list", timeout=3).read().decode()[:1500])
    except Exception as e: print(e)
    if nav.poll() is None: nav.kill()
e = T + r"\n\errores.log"; ok("sin errores anotados", not os.path.exists(e), open(e, encoding="utf-8").read()[:3000] if os.path.exists(e) else "")
# si no puede arrancar, avisa con su código para que Reporte JAT abra el navegador de siempre
open(T + r"\f", "w").close(); ok("si falla, lo dice", subprocess.run([EXE], env=os.environ | {"NAVEGADOR_JAT_DATOS": T + r"\f\x"}, timeout=40).returncode != 0)
print(f"{bien} pruebas bien, {mal} mal"); sys.stdout.flush(); os._exit(bool(mal))
