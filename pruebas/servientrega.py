"""Servientrega imitada: solo encuentra por el código (cédula o RUC), nunca por razón social ni nombre. Datos inventados.
Necesita playwright. Se corre a mano: python pruebas/servientrega.py [carpeta para imágenes]"""
import json, os, sys, tempfile, threading
os.environ["REPORTE_JAT_DATOS"] = tempfile.mkdtemp(); os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(); os.environ.setdefault("REPORTE_JAT_PUERTO", "8791")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from playwright.sync_api import sync_playwright
from reporte_jat import servidor

mal = bien = 0
def ok(n, c, extra=""):
    global mal, bien
    if c: bien += 1
    else: mal += 1; print("MAL:", n, extra)

BASE = """<!doctype html><meta charset=utf-8><style>body{font:13px Arial;padding-top:120px}td{background:#eee;padding:4px}</style><script>
const $=i=>document.getElementById(i), G=()=>JSON.parse(sessionStorage.gente||'[]'), S=JSON.parse(sessionStorage.s||'{}'), va=()=>{sessionStorage.s=JSON.stringify(S);location.reload()};
</script>"""
GUIA = BASE + """<h3>Información del destinatario</h3><a href="Destinatarios.aspx">Nuevo Destinatario</a> <a href="javascript:buscar()">Buscar Destinatario</a><div id=lista></div>
<table><tr><td>Id destinatario:<td><input disabled><td>Cod. destinatario cliente:<td><input id=cod></tr><tr><td>Apellidos:<td><input id=ape><td>Nombres:<td><input id=nom></tr><tr><td>Razón social:<td><input id=raz></tr>
<tr><td>Dirección 1:<td><input id=dir disabled><td>Ciudad/Sector destinatario:<td><input id=ciu disabled></tr></table>
<table><tr><td>* Producto:<td><select id=pro onchange="S.pro=this.selectedIndex;va()"><option>--SELECCIONE--<option>DOCUMENTO UNITARIO<option>MERCANCIA INDUSTRIAL</select><td>* Contenido:<td><select id=con><option>--SELECCIONE--</select></tr>
<tr><td>* N. piezas:<td><input id=pie><td>* V. mercancía:<td><input id=val></tr><tr><td>Peso físico:<td><input id=pes></tr></table><button type=button onclick="S.msg='Número de Guía asignado: 748581999';va()">Guardar</button><div id=msg></div><script>
function buscar(){S.b=[cod.value,raz.value+nom.value+ape.value];S.p=null;va()} function sel(i){S.p=i;S.b=null;va()}
if(S.b){cod.value=S.b[0];lista.innerHTML=S.b[1]?'SIN RESULTADOS':G().map((x,i)=>x.cod===S.b[0]?`<a href="javascript:sel(${i})">Select</a> ${x.raz}`:'').join('')||'SIN RESULTADOS'}
if(S.p!=null){const x=G()[S.p];for(const k of ['cod','ape','nom','raz','dir','ciu'])$(k).value=x[k]}
if(S.viejo){raz.value=S.viejo} if(S.pro){pro.selectedIndex=S.pro;con.add(new Option('INSTRUMENTOS MUSICALES'))} msg.textContent=S.msg||''</script>"""
DEST = BASE + """<h2>Mantenimiento de Datos de Destinatarios</h2><table><tr><td>Filtro a Aplicar:<td><input type=radio name=f id=r1><label for=r1>Código</label><input type=radio name=f id=r2 checked><label for=r2>Razón social</label></tr>
<tr><td>Dato a Buscar:<td><input id=dato><td><a href="javascript:bus()">Buscar Destinatario</a></tr></table><div id=lista></div>
<table><tr><td>Código destinatario cliente:<td><input id=cod></tr><tr><td>* Razón social destinatario:<td><input id=raz></tr><tr><td>* Nombres:<td><input id=nom><td>* Apellidos:<td><input id=ape></tr><tr><td>* Dirección 1 destinatario:<td><input id=dir></tr>
<tr><td>Correo:<td><input></tr><tr><td>* Teléfono 1:<td><input><td>Teléfono 2:<td><input></tr><tr><td>* Ciudad:<td><select id=ciu><option>--SELECCIONE--<option>LOJA(LOJA)<option>QUITO(PICHINCHA)</select></tr></table><button type=button onclick="gua()">Guardar</button><script>
function bus(){lista.textContent=r1.checked&&G().some(x=>x.cod===dato.value)?'Select '+dato.value:'SIN RESULTADOS '+dato.value+(r1.checked?' C':' R')}
function gua(){const g=G();g.push({cod:cod.value,raz:raz.value,nom:nom.value,ape:ape.value,dir:dir.value,ciu:ciu.value});sessionStorage.gente=JSON.stringify(g);lista.textContent='GUARDADO'}</script>"""

app = servidor.App(); srv = servidor.crear(app); threading.Thread(target=srv.serve_forever, daemon=True).start()
U = f"http://127.0.0.1:{os.environ['REPORTE_JAT_PUERTO']}"; W = "https://servicli.servientrega.com.ec/Formularios/"; fotos = sys.argv[1] if len(sys.argv) > 1 else None
with sync_playwright() as p:
    b = p.chromium.launch(); c = b.new_context(viewport={"width": 1400, "height": 800}); er = []
    c.route(W + "**", lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=DEST if "Destinatarios" in r.request.url else GUIA))
    g = c.new_page(); g.on("pageerror", lambda e: er.append(str(e))); l = c.new_page(); l.on("pageerror", lambda e: er.append(str(e)))
    foto = lambda q, n: fotos and q.screenshot(path=os.path.join(fotos, n + ".png"))
    I = lambda k: g.get_by_label(k, exact=True).first
    def preparar(n, nombre, ruc):
        g.goto(U + "/#online"); g.reload(); g.click("text=Crear guía de egreso u otro"); g.wait_for_selector("#guia-tr")
        for k, v in (("Documento", f"EGR-{n}"), ("Peso total en kg", "8"), ("Bultos", "2"), ("Valor de la mercancía ($)", "100"), ("Nombre", nombre), ("Ciudad", "LOJA"), ("Calle principal", "AV UNO"), ("Celular", "0991112223"), ("Cédula o RUC", ruc)): I(k).fill(v)
    def mandar(): g.click("text=Crear guía en Servientrega"); g.wait_for_timeout(500)
    def fav(espera=1300):
        l.evaluate("u=>{let a=document.createElement('a');a.id='fav';a.textContent='fav';a.href=u;document.getElementById('fav')?.remove();document.body.append(a)}", F); l.click("#fav", force=True); l.wait_for_timeout(espera)
    bar = lambda: l.inner_text("#jat-barra"); toca = lambda t: (l.click(f"#jat-barra button:text-is('{t}')"), l.wait_for_timeout(1500))
    def limpia(gente): l.goto(W + "ImprimirGuiaA4.aspx"); l.evaluate("x=>{sessionStorage.clear();sessionStorage.gente=JSON.stringify(x)}", gente); l.reload()

    preparar(1, "ANA LUISA PRUEBA UNO", ""); foto(g, "sin_cedula"); ok("sin cédula se marca en rojo", "falta" in I("Cédula o RUC").get_attribute("class")); mandar()
    ok("y no deja seguir", "cédula" in g.inner_text("body") and not app.base.q("SELECT 1 FROM online"))
    I("Cédula o RUC").fill("0702222333001"); ok("con número se quita el rojo", "falta" not in I("Cédula o RUC").get_attribute("class")); mandar(); g.wait_for_selector("text=Guía preparada"); F = g.evaluate("favoritoGuia()")

    # cliente que no existe: buscar por cédula, por RUC, y registrarlo
    limpia([]); fav(); foto(l, "buscar"); ok("ofrece cédula, RUC y registrar", all(t in bar() for t in ("cédula 0702222333", "Buscar por cédula", "Buscar por RUC", "Registrar nuevo")), bar())
    l.fill("#raz", "ANA"); l.fill("#nom", "ANA"); toca("Buscar por cédula"); ok("busca solo por cédula, sin el nombre", l.evaluate("S.b") == ["0702222333", ""], l.evaluate("S.b"))
    fav(); toca("Buscar por RUC"); ok("busca por RUC", l.evaluate("S.b") == ["0702222333001", ""]); fav(); toca("Registrar nuevo"); ok("abre Nuevo Destinatario", "Destinatarios" in l.url)
    fav(); toca("Buscar por cédula"); ok("allá busca por código, no por razón social", l.inner_text("#lista") == "SIN RESULTADOS 0702222333 C", l.inner_text("#lista"))
    fav(); toca("Registrar nuevo"); l.wait_for_timeout(2500); foto(l, "registrar"); v = {k: l.input_value("#" + k) for k in ("cod", "raz", "nom", "ape", "dir", "ciu")}
    ok("registra con la cédula", v == {"cod": "0702222333", "raz": "ANA LUISA PRUEBA UNO", "nom": "ANA LUISA", "ape": "PRUEBA UNO", "dir": "AV UNO", "ciu": "LOJA(LOJA)"} and "Destinatario lleno" in bar(), (v, bar()))
    l.click("text=Guardar >> nth=0"); l.goto(W + "ImprimirGuiaA4.aspx"); fav(); toca("Buscar por cédula"); l.click("text=Select"); l.wait_for_timeout(500)
    fav(2500); fav(5000); foto(l, "envio"); ok("llena el envío", [l.input_value("#" + k) for k in ("pie", "val", "pes", "con")] == ["2", "100", "8.00", "INSTRUMENTOS MUSICALES"], bar())
    l.click("button:text-is('Guardar')"); l.wait_for_timeout(500); fav(2500); ok("el número vuelve", app.base.q("SELECT guia FROM online WHERE serie='EGR-1'")[0]["guia"] == "748581999", bar())

    # el que ya estaba registrado con RUC; y otro con el mismo nombre y distinta cédula
    P = {"raz": "LUIS ANDRES PRUEBA DOS", "nom": "LUIS ANDRES", "ape": "PRUEBA DOS", "dir": "X", "ciu": "LOJA"}
    preparar(2, P["raz"], "0703333444"); mandar(); g.wait_for_selector("text=Guía preparada")
    limpia([P | {"cod": "0703333444001"}, P | {"cod": "0109999888"}, P | {"cod": "77"}]); fav(); toca("Buscar por RUC"); l.click("text=Select"); l.wait_for_timeout(400); fav(2500); ok("con RUC también es él", "mismo destino" not in (bar() if l.query_selector("#jat-barra") else ""))
    for i, pide in ((1, True), (2, False)):
        l.evaluate(f"sel({i})"); l.wait_for_timeout(500); fav(700); t = bar() if l.query_selector("#jat-barra") else ""; ok("mismo nombre, otra cédula: pregunta" if pide else "código propio del transporte: no molesta", ("mismo destino" in t) == pide, t); l.wait_for_timeout(2500)
    preparar(3, "EMPRESA PRUEBA SA", "0190123456001"); mandar(); g.wait_for_selector("text=Guía preparada"); limpia([]); fav(); ok("una empresa solo tiene RUC", "Buscar por RUC" in bar() and "cédula" not in bar(), bar())
    ok("sin errores en las páginas", not er, er); b.close()
print(f"{bien} pruebas de Servientrega bien, {mal} mal"); os._exit(mal > 0)
