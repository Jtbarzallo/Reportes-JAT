"use strict";
const $ = (s, r = document) => r.querySelector(s);
const E = {yo: null, info: null, vista: "reporte", desde: 0, version: 0, rep: {filtro: "todas", texto: "", transporte: "", de: "", a: ""}, sec: {}, filas: []};
const DINERO = new Intl.NumberFormat("es-EC", {style: "currency", currency: "USD"});
const NUM = new Intl.NumberFormat("en-US", {maximumFractionDigits: 2});

// Arma elementos con texto seguro: lo que viene de los datos nunca se interpreta como código.
function h(et, at = {}, ...hijos) {
  const [t, ...cl] = et.split("."), e = document.createElement(t);
  if (cl.length) e.className = cl.join(" ");
  for (const [k, v] of Object.entries(at || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k in e && k !== "list" && typeof v !== "string") e[k] = v;
    else if (k === "value") e.value = v;
    else e.setAttribute(k, v === true ? "" : v);
  }
  e.append(...hijos.flat(9).filter(x => x != null && x !== false && x !== ""));
  return e;
}
// Cambia el contenido de un lugar de la pantalla, saltando lo que no va.
const llenar = (e, ...x) => e.replaceChildren(...x.flat(9).filter(y => y != null && y !== false && y !== ""));
const fecha = f => /^\d{4}-\d\d-\d\d/.test(f || "") ? f.slice(8, 10) + "/" + f.slice(5, 7) + "/" + f.slice(0, 4) : (f || "");
const dinero = v => v == null ? "—" : DINERO.format(v);
const num = v => v == null ? "" : String(v).replace(/\.0+$/, "");
const muestra = (c, v) => v == null || v === "" ? "" : c.tipo === "fecha" ? fecha(v) : c.tipo === "numero" ? NUM.format(v) : String(v);

function avisar(t, tipo = "") {
  const d = h("div", {}, t); if (tipo) d.className = tipo;
  if (tipo === "bien") document.querySelectorAll("#avisos .bien").forEach(x => x.remove());      // uno a la vez
  $("#avisos").append(d); setTimeout(() => d.remove(), tipo === "mal" ? 8000 : 3000);
}

async function pedir(ruta, cuerpo, crudo) {
  let r;
  try {
    r = await fetch("/api/" + ruta, {method: cuerpo !== undefined ? "POST" : "GET", credentials: "same-origin",
      headers: {"X-JAT": "1"}, body: cuerpo === undefined ? undefined : crudo ? cuerpo : JSON.stringify(cuerpo)});
  } catch { throw Object.assign(new Error("No hay conexión con Reporte JAT. Revisa que esté encendido en la computadora principal"), {red: 1}); }
  if (r.ok && !r.headers.get("Content-Type").includes("json")) return r.blob();
  const d = await r.json();
  if (r.status === 401 && ruta !== "entrar") { pintarEntrar(); throw Object.assign(new Error(d.error), {callado: 1}); }
  if (!r.ok) throw Object.assign(new Error(d.error || "Algo falló"), {codigo: r.status, datos: d});
  return d;
}
const fallo = e => { if (!e.callado) avisar(e.message, "mal"); if (!(e.codigo || e.red || e.callado)) console.error(e); };
const hacer = f => async (...a) => { try { return await f(...a); } catch (e) { fallo(e); } };
const ocupado = (f) => hacer(async ev => { const b = ev.currentTarget; b.disabled = true; try { await f(ev); } finally { b.disabled = false; } });

// ------------------------------------------------------------------ marco
const VISTAS = () => ({pendientes: "Pendientes", facturas: "Tabla facturas", reporte: "Reporte de facturación", ...(E.yo.solo_ver ? {} : {llenar: "Llenar datos"}), imprimir: "Por imprimir", guias: "Guías PDF", ...(E.yo.solo_ver ? {} : {whatsapp: "WhatsApp"}), ...Object.fromEntries(Object.entries(E.info.secciones).map(([k, s]) => [k, s.titulo])), historial: "Historial",
  ...(E.yo.jefe ? {ajustes: "Ajustes"} : {}), oneview: "Traer de OneView"});

function olas() {
  const d = h("span"); d.innerHTML = '<svg width="58" height="24" aria-hidden="true" fill="none" stroke="#16A34A" stroke-width="3" stroke-linecap="round"><path d="M3 8c4-6 10 6 14 0s10 6 14 0 10 6 14 0"/><path opacity=".55" d="M3 18c4-6 10 6 14 0s10 6 14 0 10 6 14 0"/></svg>';
  return d;
}
const pie = () => h("footer", {}, olas(), h("b", {}, h("i", {}, "Jan"), "Oceans"), h("span", {}, "JAT – Jorge Andrés Toledo · Cuenca, Ecuador · diciembre 2026" + (E.info ? " · versión " + E.info.version : "")));

// Barra lateral por grupos. Los números de cada pestaña se ponen al vuelo (pintarRevisar).
const GRUPOS = () => [
  ["Todos los días", ["pendientes"]],
  ["Facturación", ["facturas", "reporte", "llenar", "imprimir", "online"]],
  ["Despacho y guías", ["guias", "@Servientrega", "@LAAR", "series"]],
  ["Comunicación y clientes", ["whatsapp", "clientes"]],
  ["Gestión y soporte", ["servicio", "historial", "ajustes", "@Excel en línea"]]];
const PAGINAS = {"@Servientrega": "https://servicli.servientrega.com.ec/", "@LAAR": "https://laarcourier.com/", "@Excel en línea": ""};
const guardado = (k, v) => { try { if (v === undefined) return JSON.parse(localStorage.getItem(k) || "null"); localStorage.setItem(k, JSON.stringify(v)); } catch { return null; } };
function abrirPagina(n) {
  const t = n.slice(1);
  if (EN_NAVEGADOR && window.chrome?.webview) return window.chrome.webview.postMessage("pestana:" + t);
  if (t === "Excel en línea") return E.yo.jefe ? ir("ajustes") : avisar("El enlace del Excel en línea lo tiene Jorge");
  window.open(PAGINAS[n], "_blank");
}
function marco() {
  const V = VISTAS(), cerrados = guardado("jat-grupos") || {};
  const enlace = k => k[0] === "@" ? h("a", {href: "#", onclick: e => { e.preventDefault(); abrirPagina(k); }}, h("span", {}, k.slice(1)), h("small", {}, "↗"))
    : V[k] && h("a", {href: "#" + k, "data-v": k, onclick: e => { e.preventDefault(); ir(k); }, class: E.vista === k ? "aqui" : null, "aria-current": E.vista === k ? "page" : null}, h("span", {}, V[k]), h("small.cuenta"));
  const grupo = ([t, ks]) => { const l = ks.map(enlace).filter(Boolean); if (!l.length) return null;
    const d = h("details", {open: !cerrados[t] || ks.includes(E.vista), ontoggle: () => { cerrados[t] = !d.open; guardado("jat-grupos", cerrados); }}, h("summary", {}, t), l); return d; };
  const lado = h("nav.lado", {"aria-label": "Secciones"}, h("div.marca", {}, olas(), h("div", {}, h("b", {}, h("i", {}, "Jan"), "Oceans"), h("span", {}, "Reporte JAT"))),
    h("div.grupos", {}, GRUPOS().map(grupo)),
    h("div.acciones", {}, !E.yo.solo_ver && h("button.b.oro", {onclick: () => ir("oneview")}, "Traer facturas de OneView"), h("button.b", {onclick: ocupado(sacarExcel)}, "Sacar Excel"),
      E.yo.jefe && h("button.b", {id: "act", onclick: hacer(fichaActualizar)}, "Actualizaciones")));
  const simple = E.vista === "pendientes" && !E.mas;       // la pantalla de todos los días va sola; el resto aparece con Más opciones
  llenar($("#app"), h("div.todo" + (simple ? ".simple" : ""), {}, !simple && lado, h("div.der", {}, h("header", {}, simple ? h("div.marca", {}, olas(), h("b", {}, h("i", {}, "Jan"), "Oceans"), h("span", {}, "Reporte JAT")) : E.vista !== "pendientes" && h("button.b.oro", {onclick: () => { E.mas = 0; ir("pendientes"); }}, "◀ Pendientes"),
    simple ? h("div", {style: "flex:1"}) : h("div.estado", {id: "estado", role: "status"}), simple && E.yo.jefe && h("button.b.chico", {id: "act", onclick: hacer(fichaActualizar)}, "Actualizaciones"),
    E.vista === "pendientes" && h("button.b", {"aria-expanded": String(!!E.mas), onclick: () => { E.mas = !E.mas; hacer(mostrar)(); }}, E.mas ? "Ocultar opciones" : "☰ Más opciones"),
    h("div.yo", {}, h("b", {}, E.yo.nombre), E.yo.solo_ver ? " (solo ver)" : null, !E.yo.jefe && h("button.b.chico", {onclick: hacer(async () => { await pedir("salir", {}); location.reload(); })}, "Salir"))), h("main"), pie())));
  pintarAct(); pintarRevisar(); pintarEstado();
}
// Barra de arriba: cómo está cada cosa, con su hora. Verde: al día; ámbar: mirar; gris: sin conectar.
const hora = t => { if (!t) return ""; const d = typeof t === "number" ? new Date(t * 1000) : new Date(t.replace(" ", "T")), hoy = new Date().toDateString() === d.toDateString();
  return (hoy ? "" : d.toLocaleDateString("es-EC", {day: "2-digit", month: "2-digit"}) + " ") + d.toLocaleTimeString("es-EC", {hour: "2-digit", minute: "2-digit"}); };
function pintarEstado() {
  pintarRevision();
  const e = E.estado, c = $("#estado"); if (!c || !e) return;
  const luz = (color, t, titulo, ir_) => h(ir_ ? "button.luz" : "span.luz", {title: titulo || null, onclick: ir_ || null}, h("i", {style: "background:" + color}), t);
  const x = e.excel, viejo = t => t && Date.now() - new Date(String(t).replace(" ", "T")).getTime() > 3 * 3600e3;
  const v = e.vigia || {}, falta = v.cuando ? Math.max(0, Math.round(v.cuando + v.proximo - Date.now() / 1000)) : 0, reloj = falta ? ` · próxima en ${Math.floor(falta / 60)}:${String(falta % 60).padStart(2, "0")}` : "";
  const VG = {bien: ["#059669", "lee sola cada " + Math.round((v.proximo || 300) / 60) + " min"], login: ["#DC2626", "se cerró la sesión: entra otra vez"], "sin-lista": ["#D97706", "abre la lista de facturas y toca JAT Facturas una vez"],
    "sin-facturas": ["#D97706", "no encontré la lista; ábrela y toca JAT Facturas"], ocupado: ["#D97706", "tienes algo a medio escribir: espero"], revisar: ["#D97706", "hay facturas para revisar en Traer facturas"], apagado: ["#94A3B8", "lectura sola apagada"]}[v.estado];
  llenar(c, VG ? luz(VG[0], "OneView: " + VG[1] + (v.estado === "bien" || v.estado === "ocupado" ? reloj : ""), (e.oneview ? "Última factura traída: " + hora(e.oneview) : "") + (EN_NAVEGADOR ? "\nToca para leer ahora" : ""),
      EN_NAVEGADOR && window.chrome?.webview ? (() => { window.chrome.webview.postMessage(v.estado === "login" ? "pestana:OneView" : "vigia:ahora"); avisar(v.estado === "login" ? "Entra a OneView con tu clave" : "Leyendo OneView…"); }) : null)
    : luz(viejo(e.oneview) ? "#D97706" : "#059669", "OneView: " + (e.oneview ? "última traída " + hora(e.oneview) : "sin traer todavía"), "Cuándo entró la última factura de OneView", !E.yo.solo_ver && (() => ir("oneview"))),
    luz(!x.conectado ? "#94A3B8" : x.error ? "#DC2626" : x.espera ? "#D97706" : "#059669", "Excel en línea: " + (!x.conectado ? "sin conectar" : x.error ? "con un problema" : x.espera ? "esperando para subir" : "al día" + (x.cuando ? " " + hora(x.cuando) : "")), x.error || null, E.yo.jefe && (() => ir("ajustes"))),
    luz(E.porRevisar ? "#D97706" : "#059669", "Guías PDF: " + (E.porRevisar ? E.porRevisar + " por revisar" : "al día") + (e.guias ? " · " + hora(e.guias) : ""), e.guias_auto ? "Se revisan solas cada 2 minutos" : "La revisión sola está apagada", () => ir("guias")),
    e.alertas && luz(viejo(e.alertas) ? "#D97706" : "#059669", "WhatsApp: " + hora(e.alertas), "Último mensaje que guardó Alertas JAT", !E.yo.solo_ver && (() => ir("llenar"))));
}
// ---------------------------------------------------------- actualizaciones
function pintarAct() {
  const b = $("#act"), n = E.act?.estado === "hay"; if (!b) return;
  b.textContent = n ? "Actualizar a la " + E.act.version : "Actualizaciones"; b.classList.toggle("nueva", n);
}
async function mirarAct() { if (E.yo?.jefe && !document.hidden) try { E.act = await pedir("actualizacion"); pintarAct(); } catch { } }
setInterval(mirarAct, 60000);
async function fichaActualizar() {
  const caja = h("div", {id: "act-caja"}), navViejo = /NavegadorJAT\/([\d.]+)/.exec(navigator.userAgent)?.[1];
  const poner = (t, tipo, ...mas) => llenar(caja, h("div.aviso-caja" + tipo, {style: "font-size:1.25rem"}, t), ...mas);
  const bBuscar = t => h("button.b", {style: "margin-top:16px", onclick: hacer(buscar)}, t);
  const bInstalar = t => h("button.b.oro", {style: "font-size:1.25rem;padding:14px 24px;margin-top:16px", onclick: hacer(instalar)}, t);
  const ver = a => {
    E.act = a; pintarAct();
    if (a.estado === "hay") poner("Hay una versión nueva: " + a.version, "", bInstalar("Actualizar ahora"), h("p", {}, "Se hace un respaldo, se cierra y se abre solo. Tarda cerca de un minuto. Mientras tanto tus compañeros no pueden entrar."), a.novedades && [h("h3", {}, "Qué trae"), h("div", {style: "white-space:pre-line"}, a.novedades.replace(/\*\*/g, ""))]);
    else if (a.estado === "aldia") poner("Ya tienes la última versión.", ".verde", navViejo && navViejo !== a.actual && h("p", {}, h("b", {}, "Cierra el Navegador JAT y ábrelo otra vez"), " para que también quede actualizado."), bBuscar("Buscar otra vez"));
    else if (a.estado === "mal") poner(a.error, ".rojo", a.version ? bInstalar("Intentar otra vez") : bBuscar("Intentar otra vez"));
    else if (a.estado === "bajando") poner(`Descargando la versión ${a.version}: ${a.avance} %`, "", h("progress", {max: 100, value: a.avance, style: "width:100%;height:26px;margin-top:14px"}), h("p", {}, "No apagues la computadora."));
    else if (a.estado === "cerrando") poner(`Instalando la versión ${a.version}…`, "", h("p", {}, "El programa se cierra y se abre solo. Esta página vuelve cuando termine."));
    else poner("Buscando…", "");
  };
  async function buscar() { poner("Buscando…", ""); ver(await pedir("actualizacion/buscar", {})); }
  async function instalar() { ver(await pedir("actualizacion/instalar", {})); seguir(); }
  async function seguir() {
    const antes = E.info.version, fin = Date.now() + 6 * 60000; let ultimo;
    while (Date.now() < fin) {
      await new Promise(s => setTimeout(s, 1000));
      try { const a = await pedir("actualizacion"); if (a.actual !== antes) return location.reload(); ultimo = a.estado; if (caja.isConnected) ver(a); if (a.estado === "mal") return; }
      catch (e) { if (!e.red) throw e; if (caja.isConnected && ultimo !== "red") { ultimo = "red"; ver({estado: "cerrando", version: E.act?.version || ""}); } }
    }
    if (caja.isConnected) poner("Está tardando mucho. Abre Reporte JAT desde su icono del Escritorio.", ".rojo");
  }
  abrir(cabeza("Actualizaciones", "Tienes la versión " + E.info.version), caja);
  const a = await pedir("actualizacion"); if (a.estado === "bajando" || a.estado === "cerrando") { ver(a); return seguir(); }
  await buscar();
}
async function sacarExcel() {
  avisar("Preparando el Excel…");
  const b = await pedir("excel"), a = h("a", {href: URL.createObjectURL(b), download: "REPORTE DE FACTURACION " + new Date().toLocaleDateString("sv") + ".xlsx"});
  a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 60000); avisar("Excel listo en tu carpeta Descargas", "bien");
}
const ir = v => { if (location.hash === "#" + v) mostrar(); else location.hash = v; };
async function mostrar() {
  if (!E.yo) return;
  if (location.hash === "#guia" && window.opener) return puenteLaar();
  cerrarFicha(true);
  const v = location.hash.slice(1) || "pendientes";
  E.vista = VISTAS()[v] ? v : "pendientes"; E.alFin = false; E.desde = v === "reporte" || v === "series" ? "fin" : 0;
  marco();
  if (E.info.vacio && (E.vista === "pendientes" || E.vista === "reporte" || E.vista === "facturas")) return pintarVacio();
  await ({pendientes: pintarPendientes, facturas: pintarFacturas, reporte: pintarReporte, llenar: pintarLlenar, imprimir: pintarImprimir, guias: pintarGuias, whatsapp: pintarWhatsApp, historial: pintarHistorial, ajustes: pintarAjustes, oneview: pintarOneView}[E.vista] || pintarSeccion)();
}
addEventListener("hashchange", hacer(mostrar));

function pintarEntrar() {
  E.yo = null; cerrarFicha(true);
  const n = h("input.campo", {autocomplete: "username", required: true}), c = h("input.campo", {type: "password", autocomplete: "current-password", required: true});
  llenar($("#app"), h("form.entrar", {onsubmit: hacer(async e => { e.preventDefault(); await pedir("entrar", {nombre: n.value, clave: c.value}); await arrancar(); })},
    h("h1", {}, "Reporte JAT"), h("div", {}, "Entra con el nombre y la clave que te dio Jorge."), h("label", {}, "Nombre", n), h("label", {}, "Clave", c), h("button.b.oro", {}, "Entrar")), pie());
  n.focus();
}

// --------------------------------------------------------------- reporte
const sello = t => t ? h("span.sello." + (t === "LAAR COURIER" ? "t-laar" : t === "SERVIENTREGA" ? "t-servi" : t === "TECNODIGI CIA LTDA" ? "t-tecno" : t === "SOLO DOCUMENTO" ? "t-solo" : "t-otro"), {}, t) : "";

async function pintarReporte() {
  const f = E.rep, m = $("main"), espera = (g => (...a) => { clearTimeout(E.t); E.t = setTimeout(() => g(...a), 250); })(hacer(() => { E.desde = "fin"; return cargarReporte(); }));
  const poner = k => e => { f[k] = e.target.value; espera(); };
  llenar(m, 
    h("div.fila", {}, h("input.campo.buscar", {type: "search", value: f.texto, placeholder: "Buscar factura, cliente, guía, ciudad, serie…", "aria-label": "Buscar", oninput: poner("texto")}),
      h("select.campo", {"aria-label": "Transporte", onchange: poner("transporte")}, h("option", {value: ""}, "Todos los transportes"), E.info.transportes.map(t => h("option", {value: t, selected: t === f.transporte}, t))),
      h("label", {}, "Desde ", h("input.campo", {type: "date", value: f.de, onchange: poner("de")})), h("label", {}, "Hasta ", h("input.campo", {type: "date", value: f.a, onchange: poner("a")}))),
    h("div.fila", {}, h("div.chips", {id: "chips"}), !E.yo.solo_ver && h("button.b.oro", {style: "margin-left:auto", onclick: () => { E.cotejar = 1; ir("guias"); }}, "Buscar guías en OneDrive"), !E.yo.solo_ver && h("button.b", {onclick: () => ir("imprimir")}, "Imprimir pendientes" + (E.porImprimir ? ` (${E.porImprimir})` : "")), h("button.b", {style: E.yo.solo_ver ? "margin-left:auto" : null, onclick: ocupado(imprimirReporte)}, "Imprimir reporte")), h("div.caja", {id: "caja"}), h("div.pie", {id: "pie"}));
  await cargarReporte();
}
const FILTROS = {todas: "Todas", sin_guia: "Sin guía", alertas: "Sin guía y con alerta", hoy: "De hoy", revisar: "Guía de otro transporte"};

async function cargarReporte() {
  const f = E.rep, turno = E.turno = (E.turno || 0) + 1;
  const d = await pedir("reporte?" + new URLSearchParams({...f, filtro: f.filtro === "todas" ? "" : f.filtro, orden: "excel", desde: E.desde}));
  if (turno !== E.turno || E.vista !== "reporte" || !$("#caja")) return;
  const alFinal = E.desde === "fin" && !E.quieto; E.desde = d.desde; E.alFin = d.desde + d.filas.length >= d.total; E.version = d.version; E.filas = d.filas;
  llenar($("#chips"), ...Object.entries(FILTROS).map(([k, t]) => h("button.chip" + (k === "revisar" && d.cuenta[k] ? ".ojo" : ""), {"aria-pressed": String(f.filtro === k), onclick: hacer(() => { f.filtro = k; E.desde = "fin"; return cargarReporte(); })}, `${t}: ${d.cuenta[k]}`)));
  rejilla($("#caja"), COL_REPORTE, d.filas, "despachos", alFinal, "No hay facturas con esa búsqueda");
  paginas(d.total, `${NUM.format(d.total)} facturas · ${NUM.format(d.kilos)} kg`, cargarReporte);
}
// Las mismas columnas de la hoja “reporte de facturacion”.
const punto = (t, c) => h("span.punto", {}, h("i", {style: "background:" + c}), t);
const COL_REPORTE = [
  {id: "fecha_guia", t: "Fecha de comprobante", w: 122, fijo: 1, e: 1, ver: r => r.fecha_guia ? h("b", {}, fecha(r.fecha_guia)) : h("span", {title: "Fecha de la factura. Al poner la guía cambia sola"}, fecha(r.fecha))},
  {id: "sec", t: "Secuencial", w: 262, fijo: 1, ver: r => h("button.lazo.sec", {tabIndex: -1, title: "Abrir la ficha", onclick: () => abrirLinea(r.id)}, r.secuencial)},
  {id: "cliente", t: "Razón social", w: 230, fijo: 1, ver: r => h("b", {}, r.cliente || "SIN NOMBRE")},
  {id: "series", t: "SERIES YAMAHA", w: 250, e: 1, abre: (r, t) => fichaSeries(r.id, t, null, r), pega: (r, t) => ponerSeries(r.id, {serie: t}), c: "rojo", ver: r => r.series.map(s => punto(`${s.teclado || ""}: ${s.serie || ""}`, {"PSR-E583": "#1D6FD8", "PSR-E483": "#12A150"}[s.teclado] || "#0B2545"))},
  {id: "avisos", t: "ALERTAS", w: 210, ver: r => [r.avisos.map(a => h("span.avi", {}, a)), r.no_coincide && h("span.avi", {}, "La guía parece de " + r.no_coincide)]},
  {id: "observaciones", t: "OBSERVACIONES", w: 270, e: 1, largo: 1, c: "cielo", ver: r => r.observaciones || ""},
  {id: "lugares", t: "DIRECCIONES MÚLTIPLES", w: 300, ver: r => r.lugares.map((l, i) => punto(`${l.direccion} — Ciudad: ${l.ciudad}`, ["#1D6FD8", "#12A150", "#E07B00", "#7A3DB8"][i % 4]))},
  {id: "direccion", t: "DIRECCIÓN", w: 290, e: 1, largo: 1, c: "verdoso", ver: r => r.direccion_f || ""},
  {id: "ciudad", t: "CIUDAD", w: 150, e: 1, c: "verdoso", ver: r => h("b", {}, r.ciudad_f || "")},
  {id: "transporte", t: "TRANSPORTE", w: 160, e: 1, ver: r => h("b", {}, r.transporte_f || ""), cl: r => "tr " + ({"LAAR COURIER": "x-laar", SERVIENTREGA: "x-servi", "TECNODIGI CIA LTDA": "x-tecno", "SOLO DOCUMENTO": "x-solo"}[r.transporte_f] || (r.transporte_f ? "x-otro" : ""))},
  {id: "guia", t: "GUÍA", w: 270, e: 1, ver: r => r.guia_f ? h("b", {}, r.guia_f) : r.evento !== "ANULADO" && !E.yo.solo_ver && h("button.b.chico.crear", {tabIndex: -1, onclick: () => fichaGuia(r.id)}, "Crear guía")},
  {id: "peso", t: "PESO", w: 82, e: 1, n: 1, c: "azulado", ver: r => h("b", {}, num(r.peso_f))},
  {id: "kg", t: "KG", w: 46, c: "azulado", ver: () => "KG"},
  {id: "bultos", t: "BULTOS", w: 130, e: 1, ver: r => h("b", {}, r.bultos_f || "")},
  {id: "saldo", t: "Saldo", w: 110, n: 1, ver: r => r.saldo == null ? "" : NUM2.format(r.saldo)},
  {id: "vendido", t: "VENDIDO HASTA LA FECHA", w: 160, e: 1, ver: r => r.vendido || ""},
];
const NUM2 = new Intl.NumberFormat("en-US", {minimumFractionDigits: 2, maximumFractionDigits: 2});      // 1,437.73, como en tu Excel y en OneView

// ---------------------------------------------- hoja que se maneja como Excel
// Flechas, Enter y Tab se mueven; escribir reemplaza; F2 o doble clic corrige; Supr borra; Ctrl+C, Ctrl+V y Ctrl+Z.
const G = {f: 0, c: 0, deshacer: []};
function rejilla(caja, cols, filas, tabla, alFinal, vacio) {
  const antes = G.tabla === tabla && G.filas?.[G.f]?.id, col = G.col, arriba = caja.scrollTop, lado = caja.scrollLeft, dentro = caja.contains(document.activeElement);
  Object.assign(G, {caja, cols, filas, tabla});
  if (!filas.length) { llenar(caja, h("div.vacio", {}, vacio)); return; }
  let x = 0;
  for (const c of cols) if (c.fijo) { c.x = x; x += c.w; }
  const t = h("table.hoja", {role: "grid", style: `width:${cols.reduce((a, c) => a + c.w, 0)}px`}, h("colgroup", {}, cols.map(c => h("col", {style: `width:${c.w}px`}))),
    h("thead", {}, h("tr", {}, cols.map(c => h("th" + (c.fijo ? ".fijo" : "") + (c.c ? ".h-" + c.c : ""), {style: c.fijo ? `left:${c.x}px` : null}, c.t)))), h("tbody", {}, filas.map((r, i) => filaHoja(r, i))));
  llenar(caja, t); caja.style.scrollPaddingLeft = x + "px"; caja.style.scrollPaddingTop = t.tHead.offsetHeight + "px"; ajustar();
  caja.scrollTop = alFinal ? caja.scrollHeight : arriba; caja.scrollLeft = lado;
  const k = filas.findIndex(r => r.id === antes);
  if (dentro && k >= 0) elegir(k, Math.max(0, cols.findIndex(c => c.id === col)), true);
}
// La hoja ocupa justo lo que queda de pantalla: la última fila siempre se ve.
function ajustar() {
  const c = $("#caja"); if (!c?.querySelector(".hoja") || innerWidth <= 760) return;
  c.style.maxHeight = Math.max(260, innerHeight - (c.getBoundingClientRect().top + scrollY) - 70) + "px";
}
addEventListener("resize", ajustar);
function filaHoja(r, i) {
  return h("tr" + (r.anulada || r.evento === "ANULADO" ? ".anulada" : "") + ((G.tabla === "series" ? E.nuevasS?.has(r.id) : E.nuevas?.has(r.factura_id ?? r.id)) ? ".nueva" : ""), {}, G.cols.map((c, j) =>
    h("td", {class: [c.fijo && "fijo", c.c && "c-" + c.c, c.n && "n", c.e && !E.yo.solo_ver && "escribe", c.cl?.(r)].filter(Boolean).join(" ") || null, style: c.fijo ? `left:${c.x}px` : null, tabIndex: -1, "data-f": i, "data-c": j}, c.ver(r))));
}
const casa = (f, c) => G.caja.querySelector(`td[data-f="${f}"][data-c="${c}"]`);
function elegir(f, c, quieto) {
  f = Math.max(0, Math.min(G.filas.length - 1, f)); c = Math.max(0, Math.min(G.cols.length - 1, c));
  G.f = f; G.c = c; G.col = G.cols[c].id;
  const td = casa(f, c); if (!td) return;
  td.focus({preventScroll: true}); if (!quieto) td.scrollIntoView({block: "nearest", inline: G.cols[c].fijo ? "nearest" : "nearest"});
}
const puedo = c => c.e && !E.yo.solo_ver;
const textoDe = (r, c) => c.id === "fecha_guia" || c.id === "fecha" || c.d ? fecha(r[c.id]) : c.id === "sec" ? r.secuencial : c.n ? num(r[c.id]) : c.e ? r[c.id] ?? "" : r[c.id + "_f"] ?? (typeof r[c.id] === "object" ? "" : r[c.id] ?? "");
const visible = (r, c) => textoDe(r, c) || (r[c.id + "_f"] != null ? num(r[c.id + "_f"]) : "");

async function escribir(f, c, valor, sinPila) {
  const r = G.filas[f], col = G.cols[c], tabla = G.tabla, antes = r[col.id] ?? null;
  if (col.pega) return String(valor).trim() ? !!(await col.pega(r, String(valor))) : true;
  if (String(valor).trim() === String(textoDe(r, col)).trim()) return true;
  if (r.nueva) return escribirNueva(f, r, col, String(valor).trim());
  const pintar = cl => { if (G.filas[f] !== r) return; const tr = casa(f, 0)?.closest("tr"), foco = document.activeElement?.closest?.("td"), n = filaHoja(r, f); if (!tr) return;
    [...tr.cells].forEach((td, j) => { if (td.querySelector(".editor")) return; td.className = n.cells[j].className; td.replaceChildren(...n.cells[j].childNodes); });
    if (cl) { const td = tr.cells[c]; td.classList.add(cl); setTimeout(() => td.classList.remove(cl), 1600); } if (foco && tr.contains(foco)) foco.focus({preventScroll: true}); };
  try {
    const d = await pedir("cambiar", {tabla, id: r.id, campo: col.id, valor, antes});
    Object.assign(r, d.fila); if (!sinPila) G.deshacer.push({tabla, id: r.id, col: col.id, antes, despues: r[col.id] ?? null});
    pintar("bien"); return true;
  } catch (e) {
    if (e.codigo === 409) { r[col.id] = e.datos.actual; avisar("Otra persona lo cambió. Ahora dice: " + (e.datos.actual ?? "vacío"), "mal"); } else fallo(e);
    pintar("mal"); return false;
  }
}
function editar(letra) {
  const td = casa(G.f, G.c), col = G.cols[G.c], r = G.filas[G.f], f = G.f, c = G.c; if (!td) return;
  if (!puedo(col)) { avisar(E.yo.solo_ver ? "Tu usuario es solo para ver" : col.id === "cliente" || G.tabla === "facturas" ? "Esta casilla viene de OneView" : "Esta casilla se calcula sola"); return; }
  if (col.abre) return col.abre(r, letra);
  const a = h("textarea.editor", {rows: 1, "aria-label": col.t}); a.value = letra ?? textoDe(r, col); let listo = false;
  const crecer = () => { a.style.height = "auto"; a.style.height = Math.max(td.clientHeight, a.scrollHeight) + "px"; };
  const acabar = (guardar, df, dc) => { if (listo) return; listo = true; const v = a.value; td.replaceChildren(...[col.ver(r)].flat(9).filter(x => x != null && x !== false)); if (guardar) escribir(f, c, v); if (df != null) elegir(f + df, c + dc); };
  a.onkeydown = e => {
    e.stopPropagation();
    if (e.key === "Enter" && !e.altKey) { e.preventDefault(); acabar(true, e.shiftKey ? -1 : 1, 0); }
    else if (e.key === "Enter") { e.preventDefault(); a.setRangeText("\n", a.selectionStart, a.selectionEnd, "end"); crecer(); }
    else if (e.key === "Tab") { e.preventDefault(); acabar(true, 0, e.shiftKey ? -1 : 1); }
    else if (e.key === "Escape") { e.preventDefault(); acabar(false, 0, 0); }
    else if (letra != null && /^Arrow(Up|Down)$/.test(e.key)) { e.preventDefault(); acabar(true, e.key === "ArrowDown" ? 1 : -1, 0); }
  };
  a.oninput = crecer; a.onblur = () => acabar(true); a.onpaste = e => e.stopPropagation(); a.oncopy = e => e.stopPropagation();
  td.replaceChildren(a); crecer(); a.focus(); a.setSelectionRange(a.value.length, a.value.length);
}
const enHoja = () => document.activeElement?.closest?.("td[data-f]") && G.caja?.contains(document.activeElement);
addEventListener("mousedown", e => { const td = e.target.closest?.("td[data-f]"); if (td && !e.target.closest("button,.editor")) { e.preventDefault(); document.activeElement?.blur(); elegir(+td.dataset.f, +td.dataset.c, true); } });
addEventListener("dblclick", e => { if (e.target.closest?.("td[data-f]") && !e.target.closest("button,.editor")) editar(); });
addEventListener("keydown", hacer(async e => {
  if (!enHoja() || document.activeElement.tagName !== "TD") return;
  const p = {ArrowDown: [1, 0], ArrowUp: [-1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1], Enter: [1, 0], PageDown: [8, 0], PageUp: [-8, 0]}[e.key];
  if (e.key === "Tab") { e.preventDefault(); elegir(G.f, G.c + (e.shiftKey ? -1 : 1)); }
  else if (e.ctrlKey || e.metaKey) { if (e.key.toLowerCase() === "z") { e.preventDefault(); await deshacerHoja(); } else if (e.key === "End") elegir(G.filas.length - 1, G.c); else if (e.key === "Home") elegir(0, G.c); }
  else if (p) { e.preventDefault(); elegir(G.f + p[0], G.c + p[1]); }
  else if (e.key === "F2") { e.preventDefault(); editar(); }
  else if (e.key === "Delete" || e.key === "Backspace") { e.preventDefault(); if (G.cols[G.c].abre) editar(); else if (puedo(G.cols[G.c])) await escribir(G.f, G.c, ""); }
  else if (e.key.length === 1 && !e.altKey) { e.preventDefault(); editar(e.key); }
}));
async function deshacerHoja() {
  const u = G.deshacer.pop(); if (!u) return avisar("No hay nada que deshacer");
  await pedir("cambiar", {tabla: u.tabla, id: u.id, campo: u.col, valor: u.antes, antes: u.despues}); avisar("Deshecho", "bien"); await recargar();
}
addEventListener("copy", e => { if (enHoja() && document.activeElement.tagName === "TD") { e.preventDefault(); e.clipboardData.setData("text/plain", visible(G.filas[G.f], G.cols[G.c])); } });

// Pegar: si son facturas de OneView se registran; si son datos, se llenan las casillas desde la elegida.
function delPortapapeles(e) {
  const html = e.clipboardData.getData("text/html");
  if (html) {
    const f = [...new DOMParser().parseFromString(html, "text/html").querySelectorAll("tr")].filter(r => !r.querySelector("tr")).map(r => [...r.cells].map(c => { c.querySelectorAll("br").forEach(b => b.replaceWith("\n")); return c.textContent.trim(); }));
    if (f.length) return f;
  }
  return e.clipboardData.getData("text/plain").replace(/\r/g, "").replace(/\n$/, "").split("\n").map(l => l.split("\t"));
}
const sonFacturas = f => f.some(l => l.length > 3 || l.join(" ").length > 60) && /[A-Z]{2,4}-\d{3}-\d{3}/.test(f.flat().join(" "));
addEventListener("paste", hacer(async e => {
  if (!E.yo || E.yo.solo_ver || /INPUT|TEXTAREA/.test(document.activeElement?.tagName) || !$("#ficha").hidden || !["reporte", "facturas", "series"].includes(E.vista)) return;
  e.preventDefault();
  const f = delPortapapeles(e);
  if (E.vista === "series" && (!enHoja() || G.filas[G.f]?.nueva)) return pegarSeries(f);
  if (E.vista === "reporte" && enHoja() && G.cols[G.c].pega && !sonFacturas(f)) return escribir(G.f, G.c, f.flat().join("\n"));
  if (E.vista !== "series" && sonFacturas(f) || E.vista === "facturas") return registrar({filas: f});
  if (!enHoja()) return avisar("Primero toca la casilla donde quieres pegar");
  const f0 = G.f, c0 = G.c; let n = 0, no = 0;
  for (let i = 0; i < f.length && f0 + i < G.filas.length; i++) for (let j = 0; j < f[i].length && c0 + j < G.cols.length; j++) {
    if (!puedo(G.cols[c0 + j])) { no++; continue; }
    if (await escribir(f0 + i, c0 + j, f[i][j])) n++; else no++;
  }
  avisar(`${n} casillas pegadas` + (no ? `. ${no} no se llenaron porque se calculan solas o no eran válidas` : ""), n ? "bien" : "mal");
}));

// --------------------------------------------------------- tabla facturas
const COL_FACTURAS = [
  {id: "no", t: "No.", w: 110, fijo: 1, n: 1, c: "cielo", ver: r => r.no || ""}, {id: "sec", t: "Secuencial", w: 272, fijo: 1, ver: r => h("b", {}, r.secuencial)},
  {id: "fecha", t: "Fecha de comprobante", w: 125, n: 1, ver: r => fecha(r.fecha)}, {id: "cliente", t: "Razón social", w: 360, e: 1, c: "amarillo", ver: r => h("b", {}, r.cliente || "")},
  {id: "impresa", t: "Impresa", w: 150, ver: r => r.impresa ? h("b", {style: "color:var(--verde)"}, "✓ " + cuandoCorto(r.impresa)) : ""}, {id: "agente", t: "Agente", w: 150, ver: r => r.agente || ""}, {id: "evento", t: "Evento", w: 100, ver: r => r.evento || ""}, {id: "recibo", t: "Secuencial recibo", w: 120, ver: r => r.recibo || ""},
  ...[["base", "Base imponible"], ["descuento", "Descuento"], ["subtotal", "Subtotal"], ["impuesto", "Impuesto"], ["total", "Total"], ["cancelado", "Cancelado"], ["saldo", "Saldo"]].map(([id, t]) => ({id, t, w: 112, n: 1, ver: r => r[id] == null ? "" : NUM2.format(r[id])})),
];
async function pintarFacturas() {
  const f = E.tf ||= {texto: ""}, b = h("input.campo.buscar", {type: "search", value: f.texto, placeholder: "Buscar factura o cliente…", "aria-label": "Buscar", oninput: e => { f.texto = e.target.value; clearTimeout(E.t); E.t = setTimeout(hacer(() => { E.desde = "fin"; return cargarFacturas(); }), 250); }});
  E.desde = "fin";
  llenar($("main"), h("div", {id: "recien"}), h("div.fila", {}, b, !E.yo.solo_ver && h("span", {style: "font-weight:700"}, "Copia las filas en OneView y presiona Ctrl + V aquí")), h("div", {id: "saltos"}), h("div.caja", {id: "caja", tabIndex: -1}), h("div.pie", {id: "pie"}));
  if (E.recien) llenar($("#recien"), resumenRecien(E.recien));
  await cargarFacturas();
}
async function cargarFacturas() {
  const turno = E.turno = (E.turno || 0) + 1, d = await pedir("facturas?" + new URLSearchParams({...E.tf, desde: E.desde}));
  if (turno !== E.turno || E.vista !== "facturas" || !$("#caja")) return;
  const alFinal = E.desde === "fin" && !E.quieto; E.desde = d.desde; E.alFin = d.desde + d.filas.length >= d.total; E.version = d.version;
  const corto = s => s.slice(-9).replace(/^0+/, "");
  llenar($("#saltos"), d.ultima && h("div.aviso-caja" + (d.recientes ? ".rojo" : ".verde"), {style: "margin:0 0 12px"}, "Última factura: " + d.ultima + (d.recientes ? `. Faltan ${d.recientes}: ` + d.saltos.slice(0, d.recientes).map(corto).join(", ") : ". Sin saltos en las últimas 300"),
    d.saltos.length > d.recientes && h("details", {style: "font-weight:500", ontoggle: ajustar}, h("summary", {style: "padding-top:6px"}, `Saltos antiguos: ${d.saltos.length - d.recientes}`), d.saltos.slice(d.recientes, 400).map(corto).join(", "))));
  rejilla($("#caja"), COL_FACTURAS, d.filas, "facturas", alFinal, "Todavía no hay facturas. Copia las filas en OneView y presiona Ctrl + V");
  paginas(d.total, NUM.format(d.total) + " facturas", cargarFacturas);
}
// Registra de una vez, como pegar en Excel. Solo se detiene si no se entiende lo que llegó.
async function registrar(cuerpo) {
  const d = await pedir("oneview/guardar", cuerpo);
  if (d.muestra || d.incompletas) return revisarOneView(cuerpo);
  E.info.vacio = false; E.recien = d; E.nuevas = new Set(d.ids); E.tf = {texto: ""};
  avisar(d.nuevas.length ? `${d.nuevas.length} facturas registradas` : "No había facturas nuevas", "bien"); ir("facturas");
}
function resumenRecien(d) {
  const n = d.nuevas.length, o = d.online.length;
  return h("div.aviso-caja.verde", {style: "margin:0 0 12px"}, h("div", {style: "font-size:1.15rem"}, n ? `Se registraron ${n} facturas nuevas. Ya están en el Reporte para llenar la guía.` : "No había facturas nuevas."),
    h("div", {style: "font-weight:600"}, [d.iguales && `${d.iguales} ya estaban`, d.cambiadas.length && `${d.cambiadas.length} se actualizaron`, o && `${o} fueron a Ventas online`, d.rucs && `${d.rucs} clientes completados`].filter(Boolean).join(" · ")),
    h("div.fila", {style: "margin:10px 0 0"}, n > 0 && h("button.b.oro", {onclick: () => { E.rep = {filtro: "todas", texto: "", transporte: "", de: "", a: ""}; ir("reporte"); }}, "Ir al Reporte a llenar"),
      n + o > 0 && h("button.b", {onclick: ocupado(async () => { if (!confirm(`¿Quitar las ${n + o} que acabas de traer?`)) return; const q = await pedir("oneview/quitar", {facturas: d.ids, online: d.ids_online}); E.recien = null; E.nuevas = null; avisar(`${q.quitadas} quitadas`, "bien"); await pintarFacturas(); })}, "Deshacer"),
      h("button.b", {onclick: () => { E.recien = null; llenar($("#recien")); ajustar(); }}, "Entendido")));
}
// ------------------------------------------------- formulario: llenar datos
// Una factura a la vez, con sus notas de WhatsApp al lado. Lo que viene de una nota se ve en amarillo hasta guardarlo.
const refrescarLlenar = async () => { if (!E.llenar?.tocado && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) await pintarLlenar(); };
async function pintarLlenar(id) {
  const L = E.llenar ||= {}, d = await pedir("llenar"); if (E.vista !== "llenar") return;
  E.version = d.version; E.porLlenar = d.filas.length; pintarRevisar(); if (typeof id === "number") L.id = id;
  const m = $("main"), fs = d.filas;
  if (!fs.length) { L.tocado = false; return llenar(m, h("h2", {}, "No falta llenar ninguna factura"), h("div.aviso-caja.verde", {style: "max-width:940px"}, d.solo_guia ? `${d.solo_guia} solo esperan el número de guía.` : "Todo está completo.")); }
  let k = fs.findIndex(x => x.id === L.id); if (k < 0) k = Math.min(L.k || 0, fs.length - 1);
  const una = fs[k]; L.k = k; L.id = una.id;
  const f = await pedir("llenar/ficha?id=" + una.id); if (E.vista !== "llenar" || L.id !== una.id) return;
  L.tocado = false;
  const r = f.linea, sug = f.sugerido, I = {}, orden = [];
  const ir_ = n => hacer(async () => { if (L.tocado && !confirm("No guardaste lo que escribiste en esta factura. ¿Salir sin guardar?")) return; await pintarLlenar(fs[(n + fs.length) % fs.length].id); });
  const poner = (c, v) => { I[c].value = v; I[c].classList.remove("de-nota"); L.tocado = true; calcular(); };
  const hoy = {peso: r.peso ? num(r.peso) : "", bultos: r.bultos && r.bultos !== "0" ? r.bultos : "", direccion: r.direccion_f || "", ciudad: r.ciudad_f || "", observaciones: r.observaciones || "", guia: /^\d{1,5}$/.test((r.guia || "").trim()) ? "" : r.guia || ""};
  const campo = (c, t, at = {}) => {
    const s = sug[c], usa = s?.seguro && s.valor !== hoy[c], e = h((at.largo ? "textarea" : "input") + ".campo" + (usa ? ".de-nota" : ""), {value: usa ? s.valor : hoy[c], rows: at.largo ? 2 : null, "aria-label": t, autocomplete: "off", inputMode: at.modo || null, placeholder: at.guia || null,
      oninput: () => { L.tocado = true; e.classList.remove("de-nota"); calcular(); }, onkeydown: ev => { if (ev.key !== "Enter" || ev.shiftKey) return; ev.preventDefault(); const n = orden[orden.indexOf(e) + 1]; n ? n.focus() : boton.click(); }});
    I[c] = e; orden.push(e); if (usa) L.deNota = true;
    return h("label" + (at.ancho ? ".ancho" : ""), {}, t, e, usa && h("span.ayuda", {}, "De WhatsApp: revisa que esté bien"), s && !usa && s.valor !== hoy[c] && h("button.b.chico", {type: "button", style: "margin-top:6px", onclick: () => poner(c, s.valor)}, "WhatsApp dice: " + s.valor));
  };
  const tr = h("div", {style: "font-weight:700;font-size:1.15rem;margin:4px 0 12px"}), boton = h("button.b.oro", {style: "font-size:1.25rem;padding:14px 26px"}, "Guardar y seguir");
  const calcular = () => {
    const p = parseFloat(I.peso.value.replace(",", ".")), o = I.observaciones.value.toUpperCase(), solo = /SOLO (FAC|DOC)/.test(o);
    tr.textContent = solo ? "Solo factura: no lleva guía, peso ni bultos" : r.transporte ? "Va por " + r.transporte : I.guia.value.trim() ? "" : p > 0 ? (p > LIMITE ? "Va por LAAR (más de 10.4 kg)" : "Va por SERVIENTREGA (hasta 10.4 kg)") : "Escribe el peso para saber el transporte";
  };
  const guardar = luego => async ev => {
    ev?.preventDefault?.(); const campos = Object.fromEntries(Object.entries(I).map(([c, e]) => [c, e.value.trim()]).filter(([c, v]) => v !== hoy[c])), antes = Object.fromEntries(Object.keys(campos).map(c => [c, r[c]]));
    let q; try { q = await pedir("llenar/guardar", {id: r.id, campos, antes}); } catch (e) { if (e.codigo === 409) { avisar("Otra persona cambió esta factura mientras la llenabas. Te muestro cómo quedó", "mal"); return pintarLlenar(); } throw e; }
    L.tocado = false;
    if (luego) { avisar("Guardado", "bien"); await pintarLlenar(); return luego(); }
    if (!q.guardados) avisar("No escribiste nada en esta factura: sigue pendiente"); else if (q.falta.length) avisar("Guardado. Todavía falta: " + q.falta.join(" y "), "bien"); else avisar("Factura " + cortoSec(r.secuencial) + " completa", "bien");
    await pintarLlenar(fs.length > 1 ? fs[(k + 1) % fs.length].id : undefined); $("#llenar-form input")?.focus();
  };
  const rapido = (t, fn) => h("button.b.chico", {type: "button", onclick: fn}, t);
  const soloFac = t => { const o = I.observaciones.value.trim(); poner("observaciones", /SOLO (FAC|DOC)/i.test(o) || !o ? t : t + " · " + o); };
  const form = h("form", {id: "llenar-form", onsubmit: hacer(guardar())},
    h("div.dos", {}, campo("peso", "Peso total en kg", {modo: "decimal"}), campo("bultos", "Bultos", {modo: "numeric"})), tr,
    h("div.dos", {}, campo("direccion", "Dirección", {largo: 1, ancho: 1}), campo("ciudad", "Ciudad"), campo("guia", "Número de guía", {guia: "Si ya la tienes"}), campo("observaciones", "Observaciones", {largo: 1, ancho: 1})),
    r.lugares.length > 1 && h("div", {style: "margin:8px 0"}, h("b", {}, "Direcciones de este cliente:"), r.lugares.map(l => h("div.lugar", {style: "margin-top:6px"}, h("div", {}, l.direccion + "\n" + l.ciudad), rapido("Usar", () => { poner("direccion", l.direccion); poner("ciudad", l.ciudad); })))),
    h("div.fila", {style: "margin-top:16px"}, boton, h("button.b.lleno", {type: "button", onclick: ocupado(guardar(() => fichaGuia(r.id)))}, "Guardar y crear guía"), h("button.b", {type: "button", onclick: ir_(k + 1)}, "Saltar"), rapido("Agregar series", () => fichaSeries(r.id))),
    h("div", {style: "margin:12px 0"}, h("b", {}, "No lleva guía:"), h("div.fila", {style: "margin-top:6px;gap:8px"}, rapido("Retira en bodega", () => poner("guia", "RETIRO DIRECTO DE BODEGA")), (d.frecuentes.length ? d.frecuentes : ["SOLO FACTURA"]).map(t => rapido(t, () => soloFac(t))))));
  const buscar = hacer(async () => {
    E.buscaWA = r.id; const n = cortoSec(r.secuencial);
    if (EN_NAVEGADOR && window.chrome?.webview) return window.chrome.webview.postMessage("whatsapp:" + r.secuencial);
    try { await navigator.clipboard.writeText(n); } catch { } window.open(WHATSAPP_WEB, "_blank"); avisar("Número copiado: pégalo en el buscador de WhatsApp", "bien");
  });
  const notas = h("section.notas", {}, h("h3", {style: "margin-top:0"}, f.notas.length ? `Notas de WhatsApp: ${f.notas.length}` : "Sin notas de WhatsApp todavía"),
    f.notas.map(n => h("div.nota", {}, h("div", {}, h("b", {}, n.quien || "Mensaje"), n.chat && n.chat !== n.quien ? " en " + n.chat : "", n.cuando ? " · " + cuandoCorto(n.cuando) : ""), h("div.msj-texto", {}, n.texto), h("div", {style: "font-size:.9rem;font-weight:600"}, n.motivo),
      Object.keys(n.datos).length > 0 && h("div.fila", {style: "gap:8px;margin:8px 0 0"}, Object.entries(n.datos).map(([c, v]) => rapido(`Usar ${DATO[c].toLowerCase()}: ${v}`, () => poner(c, v)))),
      h("div", {style: "margin-top:8px"}, rapido("Pasar a observaciones", () => { const t = n.texto.split("\n").filter(x => !/FAC-\d{3}-\d{3}/.test(x) && x.trim()).join(" ").trim() || n.texto, o = I.observaciones.value.trim(); poner("observaciones", o ? o + " · " + t : t); })))),
    h("button.b.oro", {type: "button", onclick: buscar}, "Buscar en WhatsApp"), h("div", {style: "margin-top:8px"}, "Abre el chat donde hablan de esta factura y toca ", h("b", {}, "JAT WhatsApp"), ". La nota aparece aquí."),
    E.yo.jefe && h("div", {style: "margin-top:12px;font-weight:600"}, d.alertas ? `Alertas JAT guardó su último mensaje el ${cuandoCorto(d.alertas)}. Si está cerrado, ábrelo para que las notas lleguen solas.` : "Con Alertas JAT abierto en esta computadora, las notas llegan solas."));
  llenar(m, h("div.fila", {}, h("h2", {style: "margin:0"}, `Factura ${k + 1} de ${fs.length}`), h("button.b.chico", {onclick: ir_(k - 1)}, "◀ Anterior"), h("button.b.chico", {onclick: ir_(k + 1)}, "Siguiente ▶"),
      h("select.campo", {"aria-label": "Ir a una factura", onchange: e => { const n = +e.target.value; e.target.value = k; ir_(n)(); }}, fs.map((x, i) => h("option", {value: i, selected: i === k}, `${cortoSec(x.secuencial)} ${x.cliente || ""}${x.notas ? " · con nota" : ""}`))), d.solo_guia > 0 && h("span", {style: "font-weight:600"}, d.solo_guia === 1 ? "Otra solo espera la guía" : `Otras ${d.solo_guia} solo esperan la guía`)),
    h("div.llenar", {}, h("div.paso", {style: "margin:0;max-width:none"}, h("div.num-fac", {}, cortoSec(r.secuencial)), h("div", {style: "font-size:1.35rem;font-weight:800"}, r.cliente || "SIN NOMBRE"), h("div", {style: "font-weight:600;margin-bottom:10px"}, fecha(r.fecha) + " · Falta: " + f.falta.join(" y ")),
      r.avisos.length > 0 && h("div.aviso-caja", {style: "margin:0 0 12px"}, r.avisos.join("\n")), form), notas));
  calcular();
}
// --------------------------------------------------- Pendientes: la pantalla de todos los días
// Una lista con lo que falta y una factura a la vez. Todo lo demás está en Más opciones.
function problemas() {
  const e = E.estado || {}, v = e.vigia || {}, l = [...(e.revision?.problemas || [])], one = (texto, boton, hace) => l.push({texto, boton, hace}), nav = EN_NAVEGADOR && window.chrome?.webview;
  const abrirOne = () => nav ? nav.postMessage("pestana:OneView") : window.open(ONEVIEW_WEB, "_blank");
  if (v.estado === "login") one("OneView cerró la sesión: pueden faltar facturas nuevas. Entra otra vez con tu clave", "Abrir OneView", abrirOne);
  else if (v.estado === "sin-lista" || v.estado === "sin-facturas") one("No encuentro la lista de facturas de OneView. Ábrela y toca JAT Facturas una vez", "Abrir OneView", abrirOne);
  else if (v.estado === "revisar") one("Llegaron facturas de OneView que no entendí", "Verlas", () => ir("oneview"));
  else if (v.estado !== "bien" && v.estado !== "ocupado") one("OneView no se está leyendo solo" + (v.estado === "apagado" ? ": está apagado en el Menú del Navegador JAT" : nav ? " todavía" : ". Abre el Navegador JAT") + (e.oneview ? ". Última factura traída: " + hora(e.oneview) : ""), "Abrir OneView", abrirOne);
  const va = {excel: ["Conectar Excel", "ajustes"], guias: ["Ver Guías PDF", "guias"]};
  return l.map(p => ({...p, boton: p.boton || va[p.que]?.[0], hace: p.hace || va[p.que] && (() => ir(va[p.que][1])), jefe: p.que === "excel"}));
}
const revisarYa = async () => { E.estado.revision = {...E.estado.revision, estado: "trabajando", avance: {}}; pintarRevision(); window.chrome?.webview?.postMessage("vigia:ahora"); await pedir("pendientes/revisar", {}); };
function pintarRevision() {
  const c = $("#revision"), r = E.estado?.revision; if (!c || !r) return;
  if (r.cuando && E.pend?.espera) return void hacer(pintarPendientes)();      // terminó la primera revisión: ya se puede decir qué falta
  const trabaja = r.estado === "trabajando" || !r.cuando, mal = trabaja && !r.cuando ? [] : problemas(), a = r.avance || {};
  const boton = !trabaja && !E.yo.solo_ver && h("button.b.chico", {onclick: ocupado(revisarYa)}, "Revisar ahora");
  const clave = JSON.stringify([trabaja, trabaja && a.hechas, r.cuando, mal.map(m => m.texto)]); if (c.dataset.k === clave) return; c.dataset.k = clave;
  c.className = "revision" + (trabaja ? "" : mal.length ? " mal" : " bien");
  llenar(c, h("div.fila", {style: "margin:0"}, h("b", {}, trabaja ? "Revisando OneDrive…" + (a.total ? ` guía ${a.hechas || 0} de ${a.total}` : "") : mal.length ? `Ojo: la lista puede estar incompleta. Revisado a las ${hora(r.cuando)}` : `✓ Revisado con OneView y OneDrive a las ${hora(r.cuando)}`), boton),
    ((una, l) => [l.slice(0, 1).map(una), l.length > 1 && h("details", {}, h("summary", {}, `Ver ${l.length - 1} más`), l.slice(1).map(una))])(m => h("div.fila", {style: "margin:8px 0 0"}, h("span", {}, "• " + m.texto), m.boton && (!m.jefe || E.yo.jefe) && h("button.b.chico", {onclick: m.hace}, m.boton)), mal));
}
async function pintarPendientes(id) {
  const P = E.pend ||= {borrador: {}}, d = await pedir("pendientes"); if (E.vista !== "pendientes") return;
  E.version = d.version; E.estado = d.estado; const m = $("main"), rev = h("div", {id: "revision", role: "status"}), puede = !E.yo.solo_ver;
  P.espera = !d.estado.revision.cuando && !P.sinEsperar;
  if (P.espera) {
    llenar(m, rev, h("div.una", {}, h("h2", {}, "Un momento: estoy comparando con OneDrive"), h("p", {style: "font-size:1.15rem"}, "Leo el Excel en línea y las guías ya hechas antes de decirte qué falta. La primera vez del día puede tardar."), h("button.b", {onclick: () => { P.sinEsperar = 1; hacer(pintarPendientes)(); }}, "Seguir sin esperar")));
    return pintarRevision();
  }
  const nuevas = d.filas.filter(f => !f.antigua), viejas = d.filas.filter(f => f.antigua), todas = [...nuevas, ...viejas];
  if (typeof id === "number") { P.id = id; P.viejas = viejas.some(f => f.id === id); }
  const fs = P.viejas && viejas.length ? viejas : nuevas; if (fs === nuevas) P.viejas = false;
  // al terminar una sale de la lista y en su lugar queda la siguiente
  let k = fs.findIndex(f => f.id === P.id); if (k < 0) k = Math.min(P.k || 0, Math.max(0, fs.length - 1)); P.k = k; P.id = fs[k]?.id;
  const f = fs[k], verViejas = viejas.length > 0 && h("button.b", {onclick: hacer(() => pintarPendientes(viejas[0].id))}, `Ver ${viejas.length} de hace más de una semana`);
  if (!f) { llenar(m, rev, h("div.una.fin", {}, h("div.pen-listo", {}, "✓"), h("h2", {}, "¡Listo! No te falta ninguna factura"), h("p", {style: "font-size:1.15rem"}, "Cuando llegue una nueva de OneView aparece aquí sola."), verViejas)); return pintarRevision(); }
  const mueve = n => hacer(() => pintarPendientes(fs[(k + n + fs.length) % fs.length].id));
  const que = x => x.abierta ? "¿Salió el papel?" : x.pdf ? "Guía por confirmar" : x.imprimir ? "Imprimir" : "Hacer guía";
  const verTodas = () => abrir(cabeza("Escoge una factura", `${todas.length} pendientes`), todas.map(x => h("button.pen", {"data-sec": x.secuencial, onclick: () => { cerrarFicha(); hacer(pintarPendientes)(x.id); }}, h("span.pen-n", {}, cortoSec(x.secuencial)), h("span.pen-c", {}, h("b", {}, x.cliente || "SIN NOMBRE"), h("small", {}, (x.online ? "VENTA ONLINE · " : "") + fecha(x.fecha))), h("span.pen-q", {}, que(x)))));
  const cuerpo = h("div", {id: "paso"}), tarjeta = h("section.una", {"aria-label": "Factura", "data-sec": f.secuencial}, h("div.pen-cuenta", {}, (P.viejas ? "Antigua " : "Factura ") + `${k + 1} de ${fs.length}`, f.online && h("span.pen-online", {}, "VENTA ONLINE")), h("div.pen-num", {}, cortoSec(f.secuencial)), h("div.pen-cli", {}, f.cliente || "SIN NOMBRE"), f.nota && h("div.aviso-caja", {style: "margin-bottom:12px"}, f.nota),
    f.notas > 0 && puede && !f.online && h("button.b.chico", {style: "margin-bottom:12px", onclick: () => { (E.llenar ||= {}).id = f.id; ir("llenar"); }}, f.notas === 1 ? "Ver la nota de WhatsApp" : `Ver ${f.notas} notas de WhatsApp`), cuerpo);
  const g = puede && f.guia && !f.imprimir && !f.pdf ? await pedir("guia/rapida?" + new URLSearchParams({id: f.id})) : null; if (E.vista !== "pendientes" || P.id !== f.id) return;
  llenar(cuerpo, !puede ? h("b", {style: "font-size:1.3rem"}, que(f)) : f.abierta ? pasoPapel(f) : f.pdf ? pasoPdf(f) : f.imprimir ? pasoPapel(f) : pasoGuia(f, g));
  llenar(m, rev, tarjeta, h("div.pen-pie", {}, fs.length > 1 && h("button.b", {onclick: mueve(-1)}, "◀ Anterior"), todas.length > 1 && h("button.b", {onclick: verTodas}, `Ver todas (${todas.length})`), fs.length > 1 && h("button.b", {onclick: mueve(1)}, "Siguiente ▶"), P.viejas && h("button.b", {onclick: () => { P.viejas = false; P.k = 0; P.id = 0; hacer(pintarPendientes)(); }}, "Volver a las de esta semana")));
  pintarRevision();
}
const grande = (cl, t, fn) => h("button.b.gran" + cl, {type: "button", onclick: ocupado(fn)}, t);
function pasoPapel(f) {
  const marcar = (e, t) => () => marcarImpresion([f.secuencial], e, t + ": " + cortoSec(f.secuencial));
  if (f.abierta) return [h("h3.pen-p", {}, "¿Salió bien el papel?"), grande(".lleno", "Sí, ya está", marcar("impresa", "Impresa")), grande("", "No, imprimir otra vez", () => imprimirFactura(f.secuencial))];
  return [grande(".oro", "Imprimir factura", () => imprimirFactura(f.secuencial)), h("div.pen-menos", {}, h("button.b.chico", {onclick: ocupado(marcar("impresa", "Impresa"))}, "Ya la imprimí"), h("button.b.chico", {onclick: ocupado(marcar("no", "Quitada"))}, "No hace falta"))];
}
function pasoPdf(f) {
  const x = f.pdf;
  return [h("h3.pen-p", {}, "Encontré esta guía ya hecha. ¿Es de esta factura?"), h("div.aviso-caja", {style: "font-size:1.15rem"}, h("b", {}, `${x.guia} · ${fecha(x.fecha)}` + (x.peso ? ` · ${x.peso} kg` : "")), h("div", {}, x.archivo), x.ojo && h("div", {}, "Ojo: " + x.ojo)),
    grande(".lleno", "Sí, es de esta", async () => { const r = await pedir("guias/poner", {guias: [x]}); avisar(r.hechas ? "Guía puesta: " + x.guia : "Alguien ya escribió otra guía", r.hechas ? "bien" : "mal"); await pintarPendientes(); }),
    grande("", "No, falta hacerla", async () => { await pedir("pendientes/no-es", {id: f.id, guia: x.guia}); await pintarPendientes(); })];
}
// Solo peso y bultos. La dirección ya viene comparada del Excel y de las guías anteriores; se pregunta únicamente lo que no está en ningún lado.
function pasoGuia(f, g) {
  const b = E.pend.borrador[f.id] ||= {peso: g.peso || "", bultos: g.bultos || "", tamano: "", extra: {}}, L = g.lugar, p = () => parseFloat(String(b.peso).replace(",", "."));
  if (L.pregunta && b.lugar == null) return [h("h3.pen-p", {}, L.pregunta), L.opciones.map((o, n) => h("button.b.gran.pen-dir", {type: "button", onclick: hacer(() => { b.lugar = n; return pintarPendientes(); })}, `${o.direccion}, ${o.ciudad}`, h("small", {}, o.origen))), h("div.pen-menos", {}, h("button.b.chico", {type: "button", onclick: () => f.online ? llenar($("#paso"), pedirMensaje(f, L, b)) : fichaGuia(f.id)}, "Va a otra dirección"))];
  if (L.pedir && !b.factura) return pedirMensaje(f, L, b);
  const tabla = f.online ? "online" : "despachos", id = Math.abs(f.id), o = b.factura ? L.factura : L.opciones[b.lugar || 0], d = {...g, ...(o?.campos || {})}, tr = h("div.pen-tr"), tam = h("div"), faltan = h("div.pen-falta");
  const cual = () => g.transporte || (g.laar_siempre ? "LAAR COURIER" : !(p() > 0) ? "" : p() > LIMITE ? "LAAR COURIER" : "SERVIENTREGA");
  const campo = (de, c, t, modo) => h("label", {}, t, h("input.campo", {value: de[c] || "", inputMode: modo, autocomplete: "off", "aria-label": t, oninput: e => { de[c] = e.target.value; pinta(); }}));
  let antes = "";
  const pinta = () => {
    const t = cual(), s = t === "SERVIENTREGA", pide = [["calle", "Dirección"], ["ciudad", "Ciudad"], ["celular", "Celular", "tel"], s && ["ruc", "Cédula o RUC", "numeric"], s && ["valor", "Valor de la mercancía ($)", "decimal"]].filter(x => x && !d[x[0]]);
    tr.textContent = s ? "Va por SERVIENTREGA" : t === "LAAR COURIER" ? "Va por LAAR" : t ? "Va por " + t : ""; tr.hidden = !t; tr.className = "pen-tr" + (s ? " servi" : t ? " laar" : "");
    llenar(tam, t === "LAAR COURIER" && h("div.pen-tam", {role: "group", "aria-label": "Tamaño"}, ["Grande", "Mediano", "Pequeño", "Mixto"].map(x => h("button.chip", {type: "button", "aria-pressed": String(b.tamano === x), onclick: () => { b.tamano = x; pinta(); }}, x))));
    if (antes !== (antes = (t && "si") + pide.map(x => x[0]))) llenar(faltan, t && pide.length > 0 && [h("b", {}, f.online ? "Esto no vino en el mensaje:" : "Esto no está en el Excel ni en las guías:"), h("div.dos.pen-peso", {}, pide.map(x => campo(b.extra, ...x)))]);
  };
  const guardar = (campos, dicho) => ocupado(async () => { if (f.online) for (const c in campos) await pedir("cambiar", {tabla, id, campo: c, valor: campos[c], antes: f.crudo[c]}); else await pedir("llenar/guardar", {id: f.id, campos, antes: Object.fromEntries(Object.keys(campos).map(c => [c, f.crudo[c]]))}); avisar(dicho, "bien"); await pintarPendientes(); });
  const pon = (t, c) => { avisar(t, "mal"); form.querySelector(`[aria-label="${c}"]`)?.focus(); };
  const hacerla = hacer(async e => {
    e.preventDefault(); const t = cual();
    if (!(p() > 0)) return pon("Escribe el peso en kilos", "Peso (kg)");
    if (!/^\d{1,3}$/.test(String(b.bultos).trim()) || !+b.bultos) return pon("Escribe cuántos bultos son", "Bultos");
    if (t === "LAAR COURIER" && !b.tamano) return pon("Toca el tamaño de la caja", "Tamaño");
    const todo = {...d, ...Object.fromEntries(Object.entries(b.extra).filter(x => x[1].trim()))}; if (!todo.telefono) todo.telefono = todo.celular;
    if (!(t in PAGINA_GUIA)) return fichaGuia(id, tabla, {...todo, peso: b.peso, bultos: b.bultos, aviso: "Revisa por qué transporte va"});
    const r = await pedir("guia/preparar", {...todo, peso: b.peso, bultos: b.bultos, tamano: b.tamano, id, tabla, transporte: t, rapida: 1, nueva: o?.nueva ? 1 : 0}); pasosGuia(r.id, tabla, todo.nombre, t, r.pdf);
  });
  const form = h("form", {onsubmit: hacerla}, o && h("div.pen-casa", {}, h("div", {}, h("b", {}, [o.direccion, o.ciudad].filter(Boolean).join(", ")), f.online && h("div.pen-quien", {}, [d.nombre, d.celular, d.ruc && "Cédula " + d.ruc].filter(Boolean).join(" · ")), h("small", {}, "✓ " + o.origen)), h("button.b.chico", {type: "button", onclick: () => f.online ? (b.factura = 0, llenar($("#paso"), pedirMensaje(f, L, b))) : L.opciones.length > 1 ? (L.pregunta = "¿A cuál va?", b.lugar = null, llenar($("#paso"), pasoGuia(f, g))) : fichaGuia(f.id, "despachos", {...d, peso: b.peso, bultos: b.bultos, tamano: b.tamano})}, "Cambiar")),
    h("div.dos.pen-peso", {}, campo(b, "peso", "Peso (kg)", "decimal"), campo(b, "bultos", "Bultos", "numeric")), tr, tam, faltan, h("button.b.gran.lleno", {}, "Hacer guía"));
  pinta();
  return [form, h("details.pen-menos", {}, h("summary", {}, "No lleva guía"), h("div.fila", {}, h("button.b.chico", {onclick: guardar({observaciones: ["SOLO FACTURA", f.nota].filter(Boolean).join(" · ")}, "Solo factura: ya no pide guía")}, "Solo va la factura"), h("button.b.chico", {onclick: guardar({guia: "RETIRO DIRECTO DE BODEGA"}, "Retiro en bodega: ya no pide guía")}, "Retiran en bodega")))];
}
// Venta online: la dirección llega por WhatsApp o correo. Se pega el mensaje tal cual y el programa saca los datos.
function pedirMensaje(f, L, b) {
  const t = h("textarea.campo.pen-msj", {"aria-label": "Mensaje con la dirección", placeholder: "O pégalo aquí con Ctrl + V", oninput: () => { bu.hidden = !t.value.trim(); }, onpaste: () => setTimeout(hacer(usar), 50)});
  const usar = async () => { if (!t.value.trim()) { avisar("Primero copia el mensaje y pégalo en el cuadro", "mal"); return t.focus(); } await pedir("pendientes/mensaje", {id: f.id, texto: t.value}); b.lugar = null; b.factura = 0; b.extra = {}; await pintarPendientes(); };
  const bu = grande("", "Usar este mensaje", usar); bu.hidden = true;
  const portapapeles = async () => { try { t.value = await navigator.clipboard.readText(); } catch { avisar("Toca el cuadro y pega con Ctrl + V"); return t.focus(); } await usar(); };
  return [h("h3.pen-p", {}, "¿A dónde va? Copia el mensaje de WhatsApp o el correo y pégalo aquí"), grande(".oro", "Pegar el mensaje", portapapeles), t, bu,
    h("div.pen-menos", {}, h("button.b.chico", {type: "button", onclick: () => fichaGuia(Math.abs(f.id), "online")}, "Escribirla a mano"), L.factura && h("button.b.chico", {type: "button", onclick: hacer(() => { b.factura = 1; return pintarPendientes(); })}, `Va a la de la factura: ${[L.factura.direccion, L.factura.ciudad].filter(Boolean).join(", ")}`))];
}
// --------------------------------------------------- fila por imprimir
const cuandoCorto = t => fecha(t).slice(0, 5) + " " + t.slice(11, 16), cortoSec = s => s.slice(-9).replace(/^0+/, "");
async function marcarImpresion(l, estado, dicho) {
  const r = await pedir("imprimir/marcar", {facturas: l, estado}); l.forEach(s => E.marcas?.delete(s));
  if (dicho) avisar(dicho, "bien"); if (E.vista === "imprimir") await pintarImprimir(); else if (E.vista === "pendientes") await pintarPendientes(); return r;
}
// En el Navegador JAT toca Imprimir en OneView por ti. En otro navegador copia el número y abre OneView.
async function imprimirFactura(sec) {
  if (EN_NAVEGADOR && window.chrome?.webview) return window.chrome.webview.postMessage("imprimir:" + sec);
  window.open(ONEVIEW_WEB, "_blank"); try { await navigator.clipboard.writeText(sec); } catch { }
  await marcarImpresion([sec], "abierta", "Número copiado: pégalo en OneView y toca Imprimir");
}
// Las llama el Navegador JAT.
window.jatAbierta = hacer(async sec => {
  const r = await marcarImpresion([sec], "abierta");
  if (r.antes) window.chrome?.webview?.postMessage("ya-impresa:" + cuandoCorto(r.antes.cuando) + (r.antes.quien ? " por " + r.antes.quien : ""));
});
window.jatImpresa = hacer(async (sec, si, irAFila) => {
  if (si) await marcarImpresion([sec], "impresa", "Impresa: " + cortoSec(sec)); else await marcarImpresion([sec], "pendiente", "Sigue en la fila: " + cortoSec(sec));
  if (irAFila && E.vista !== "imprimir" && E.vista !== "pendientes") ir("pendientes");
});
async function pintarImprimir() {
  const d = await pedir("imprimir"); if (E.vista !== "imprimir") return;
  const puede = !E.yo.solo_ver, M = E.marcas ||= new Set(), hay = new Set(d.filas.map(r => r.secuencial)); [...M].forEach(s => hay.has(s) || M.delete(s));
  E.version = d.version; E.porImprimir = d.filas.length; pintarRevisar();
  const sig = d.filas.find(r => r.estado !== "abierta"), hoy = new Date().toLocaleDateString("sv"), deHoy = d.hechas.filter(x => x.estado === "impresa" && x.cuando.startsWith(hoy)).length;
  const barra = h("div.fila", {style: "margin:14px 0"}), pintarBarra = () => llenar(barra, h("button.b.chico", {onclick: () => { if (M.size === hay.size) M.clear(); else hay.forEach(s => M.add(s)); pintarImprimir(); }}, M.size === hay.size ? "Desmarcar todas" : "Marcar todas"),
    M.size > 0 && h("button.b.lleno", {onclick: ocupado(() => marcarImpresion([...M], "impresa", "Marcadas como impresas"))}, `Ya imprimí las marcadas (${M.size})`),
    M.size > 0 && h("button.b.chico", {onclick: ocupado(() => marcarImpresion([...M], "no", "Quitadas de la fila"))}, "No hace falta imprimirlas"));
  const una = r => h("div.lugar.imp" + (r.estado === "abierta" ? ".abierta" : ""), {"data-sec": r.secuencial},
    puede && h("input", {type: "checkbox", checked: M.has(r.secuencial), "aria-label": "Marcar " + r.secuencial, style: "width:26px;height:26px;flex:none", onchange: e => { e.target.checked ? M.add(r.secuencial) : M.delete(r.secuencial); pintarBarra(); }}),
    h("b.num", {}, cortoSec(r.secuencial)), h("div", {}, h("b", {}, r.cliente || "SIN NOMBRE"), "\n" + fecha(r.fecha) + (r.nota ? " · " + r.nota : ""), r.estado === "abierta" && h("b", {style: "display:block;margin-top:4px"}, `La abriste el ${cuandoCorto(r.cuando)}. ¿Salió el papel?`)),
    puede && (r.estado === "abierta" ? [h("button.b.lleno", {onclick: ocupado(() => marcarImpresion([r.secuencial], "impresa", "Impresa: " + cortoSec(r.secuencial)))}, "Sí, ya está"), h("button.b", {onclick: ocupado(() => imprimirFactura(r.secuencial))}, "Imprimir otra vez")]
      : [h("button.b.oro", {onclick: ocupado(() => imprimirFactura(r.secuencial))}, "Imprimir"), h("button.b", {onclick: ocupado(() => marcarImpresion([r.secuencial], "impresa", "Impresa: " + cortoSec(r.secuencial)))}, "Ya la imprimí")]));
  pintarBarra();
  llenar($("main"), h("h2", {}, d.filas.length ? `Faltan ${d.filas.length} por imprimir` : "No falta ninguna por imprimir"), h("div", {style: "font-weight:600"}, `Impresas hoy: ${deHoy}. Las facturas nuevas entran solas en esta fila.`),
    puede && sig && h("button.b.oro", {style: "font-size:1.3rem;padding:16px 26px;margin-top:14px", onclick: ocupado(() => imprimirFactura(sig.secuencial))}, `Imprimir la siguiente: ${cortoSec(sig.secuencial)} ${sig.cliente || ""}`),
    puede && d.filas.length > 0 && barra, d.filas.map(una),
    d.hechas.length > 0 && [h("h3", {}, "Ya impresas"), h("div.caja", {style: "min-height:0;max-height:480px"}, h("table", {}, h("thead", {}, h("tr", {}, ["Factura", "Cliente", "Cuándo", "Quién", ""].map(t => h("th", {}, t)))),
      h("tbody", {}, d.hechas.map(x => h("tr", {}, h("td", {}, h("b", {}, cortoSec(x.secuencial))), h("td", {}, h("b", {}, x.cliente || "")), h("td", {style: "white-space:nowrap"}, x.estado === "no" ? "No hacía falta" : "✓ " + cuandoCorto(x.cuando)), h("td", {}, x.quien), h("td", {}, puede && h("button.b.chico", {onclick: ocupado(() => marcarImpresion([x.secuencial], "pendiente", "De vuelta en la fila"))}, "Volver a la fila")))))))]);
}
// Papel: letra fina y muchas líneas por hoja. El tamaño lo decide la impresora; el navegador muestra la vista previa.
async function imprimirReporte() {
  const f = E.rep, d = await pedir("reporte?" + new URLSearchParams({...f, filtro: f.filtro === "todas" ? "" : f.filtro, papel: 1}));
  if (!d.filas.length) return avisar("No hay facturas para imprimir", "mal");
  const que = [FILTROS[f.filtro], f.transporte, f.de && "desde " + fecha(f.de), f.a && "hasta " + fecha(f.a), f.texto && `búsqueda “${f.texto}”`].filter(Boolean).join(" · ");
  const p = h("div", {id: "papel"}, h("h1", {}, "Reporte de facturación"), h("p", {}, `${que} · ${NUM.format(d.total)} facturas · ${NUM.format(d.kilos)} kg · impreso el ${new Date().toLocaleString("es-EC", {dateStyle: "short", timeStyle: "short"})}`),
    h("table", {}, h("thead", {}, h("tr", {}, ["Guía del", "Factura", "Cliente", "Ciudad", "Transporte", "Guía", "Kg", "Bultos"].map(t => h("th", {}, t)))),
      h("tbody", {}, d.filas.map(r => h("tr", {}, [fecha(r.fecha_guia), r.secuencial, r.cliente, r.ciudad_f, r.transporte_f, r.guia_f, num(r.peso_f), r.bultos_f].map(v => h("td", {}, v || "")))))));
  $("#papel")?.remove(); document.body.append(p);
  addEventListener("afterprint", () => p.remove(), {once: true});
  print();
}
function paginas(total, texto, cargar) {
  const mover = n => hacer(async () => { E.desde = Math.max(0, E.desde + n); await cargar(); $("#caja").scrollTop = 0; });
  llenar($("#pie"), h("span", {}, texto), total > 100 && h("span", {}, `Viendo ${E.desde + 1} a ${Math.min(total, E.desde + 100)}`),
    E.desde > 0 && h("button.b.chico", {onclick: mover(-100)}, "◀ Anteriores"), E.desde + 100 < total && h("button.b.chico", {onclick: mover(100)}, "Siguientes ▶"));
}

// ----------------------------------------------------------------- ficha
function cerrarFicha(callado) {
  const a = $("#ficha"); if (a.hidden) return;
  if (a.contains(document.activeElement)) document.activeElement.blur();
  a.hidden = $("#velo").hidden = true; a.replaceChildren();
  if (!callado) setTimeout(hacer(async () => { await recargar(); if (document.activeElement === document.body && G.caja?.isConnected && casa(G.f, G.c)) elegir(G.f, G.c); }), 150);
}
$("#velo").onclick = () => cerrarFicha();
addEventListener("keydown", e => { if (e.key === "Escape" && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) cerrarFicha(); });
const recargar = async () => { E.quieto = !!E.alFin; if (E.alFin) E.desde = "fin"; try { await recargar_(); } finally { E.quieto = false; } };
const recargar_ = () => E.vista === "pendientes" ? (E.info.vacio ? null : pintarPendientes()) : E.vista === "facturas" ? cargarFacturas() : E.vista === "reporte" ? (E.info.vacio ? null : cargarReporte()) : E.vista === "imprimir" ? pintarImprimir() : E.vista === "llenar" ? refrescarLlenar() : E.info.secciones[E.vista] ? cargarSeccion() : null;
function abrir(...x) { const a = $("#ficha"), y = a.hidden ? 0 : a.scrollTop; llenar(a, x); a.hidden = $("#velo").hidden = false; a.scrollTop = y; }
const cabeza = (t, s) => h("div.cab", {}, h("div", {}, s && h("span.sec", {}, s), h("strong", {}, t)), h("button.b", {onclick: () => cerrarFicha()}, "Cerrar"));

// Una casilla que se guarda sola al salir de ella.
function casilla(tabla, f, c, at = {}) {
  const largo = c.tipo === "largo";
  const i = h(largo ? "textarea.campo" : "input.campo", {type: largo ? null : c.tipo === "fecha" ? "date" : "text", value: c.tipo === "numero" ? num(f[c.id]) : f[c.id] ?? "", disabled: !!E.yo.solo_ver, placeholder: at.auto || "", list: at.lista,
    onkeydown: e => { if (e.key === "Enter" && !largo) e.target.blur(); },
    onchange: async e => {
      try {
        const d = await pedir("cambiar", {tabla, id: at.id || f.id, campo: c.id, valor: e.target.value, antes: f[c.id]});
        f[c.id] = d.fila[c.id]; avisar("Guardado", "bien"); if (at.luego) await at.luego(); else e.target.value = c.tipo === "numero" ? num(f[c.id]) : f[c.id] ?? "";
      } catch (er) { fallo(er); if (er.codigo === 409) { f[c.id] = er.datos.actual; e.target.value = er.datos.actual ?? ""; } }
    }});
  return h("label" + (largo ? ".ancho" : ""), {}, at.titulo || c.titulo, i, at.ayuda && h("span.ayuda", {}, at.ayuda));
}

const abrirLinea = hacer(async id => {
  const [r, hi] = await Promise.all([pedir("linea?id=" + id), pedir("historial?tabla=despachos&fila=" + id)]);
  const D = Object.fromEntries(E.info.despacho.map(c => [c.id, c])), luego = () => abrirLinea(id), puede = !E.yo.solo_ver;
  const k = (c, a = {}) => casilla("despachos", r, D[c], {luego, ...a});
  const usar = hacer(async l => {
    for (const [c, v] of [["direccion", l.direccion], ["ciudad", l.ciudad]]) await pedir("cambiar", {tabla: "despachos", id, campo: c, valor: v, antes: r[c]});
    avisar("Dirección cambiada", "bien"); await luego();
  });
  const C = {tipo: "texto", id: "cliente", titulo: "Nombre del cliente"};
  abrir(cabeza(r.cliente || "SIN NOMBRE", r.secuencial + (r.guias > 1 ? ` · ${r.guias} guías` : "")),
    r.avisos.length > 0 && h("div.aviso-caja", {}, r.avisos.join("\n")),
    r.no_coincide && h("div.aviso-caja.rojo", {}, `La guía ${r.guia} parece de ${r.no_coincide}, pero dice ${r.transporte_f}.`, puede && h("div", {style: "margin-top:8px"}, h("button.b.chico", {onclick: ocupado(async () => { await pedir("cambiar", {tabla: "despachos", id, campo: "transporte", valor: r.no_coincide, antes: r.transporte}); await luego(); })}, "Cambiar a " + r.no_coincide))),
    h("h3", {}, "Envío"), puede && !r.guia_f && h("button.b.oro", {style: "margin-bottom:12px", onclick: () => fichaGuia(id)}, "Crear guía"),
    h("div.dos", {}, k("guia"), k("fecha_guia", {ayuda: "Se pone sola al escribir la guía"}), k("peso"), k("bultos"),
      k("transporte", {auto: r.transporte_auto, lista: "transportes", ayuda: r.transporte ? "Escrito a mano. Bórralo para que se calcule solo" : "Se calcula solo según el peso y la guía"}),
      k("ciudad", {auto: r.ciudad_f}), k("direccion", {auto: r.direccion_f, ayuda: r.direccion ? "Escrita a mano. Bórrala para usar la del cliente" : "Es la del cliente. Escribe aquí solo si esta factura va a otra"}),
      k("observaciones", {ayuda: "Si escribes SOLO FACTURA o SOLO DOCUMENTO, no pide guía"}), k("vendido")),
    h("datalist", {id: "transportes"}, E.info.transportes.map(t => h("option", {value: t}))),
    r.lugares.length > 1 && [h("h3", {}, "Direcciones de este cliente"), r.lugares.map(l => {
      const usa = l.direccion === r.direccion_f && l.ciudad === r.ciudad_f;
      return h("div.lugar" + (usa ? ".usa" : ""), {}, h("div", {}, l.direccion + "\n" + l.ciudad), usa ? h("b", {}, "En uso") : puede && h("button.b.chico", {onclick: () => usar(l)}, "Usar esta"));
    })],
    h("h3", {}, "Series Yamaha"),
    r.series.map(s => h("div.lugar", {}, h("div", {}, `${s.teclado || ""}: ${s.serie || ""}`), puede && h("button.b.chico.rojo", {onclick: ocupado(async () => { if (confirm(`¿Quitar la serie ${s.serie} de esta factura? Quedará libre otra vez.`)) { await pedir("serie/quitar", {id: s.id}); await luego(); } })}, "Quitar"))),
    puede && h("button.b.oro", {onclick: () => fichaSeries(id)}, "Agregar series"),
    h("h3", {}, "Factura"),
    h("div.datos", {}, [["Fecha", fecha(r.fecha)], ["Agente", r.agente], ["Evento", r.evento], ["Subtotal", dinero(r.subtotal)], ["Impuesto", dinero(r.impuesto)], ["Total", dinero(r.total)], ["Cancelado", dinero(r.cancelado)], ["Saldo", dinero(r.saldo)], ["No.", r.no]].map(([t, v]) => h("div", {}, h("span", {}, t), h("b", {}, v || "—")))),
    h("div.dos", {}, h("div.ancho", {}, casilla("facturas", r, C, {id: r.factura_id, luego, ayuda: "De este nombre salen la dirección y las alertas"}))),
    puede && h("div.fila", {style: "margin-top:20px"}, h("button.b", {onclick: ocupado(async () => { const d = await pedir("otra_guia", {id}); avisar("Línea agregada para la otra guía", "bien"); await abrirLinea(d.id); })}, "Agregar otra guía a esta factura"),
      r.guias > 1 && h("button.b.rojo", {onclick: ocupado(async () => { if (confirm("¿Borrar esta línea? Se puede recuperar en Historial.")) { await pedir("borrar", {tabla: "despachos", id}); cerrarFicha(); } })}, "Borrar esta línea")),
    h("h3", {}, "Cambios"), hi.filas.length ? hi.filas.map(x => lineaHistorial(x, luego)) : h("div", {}, "Todavía no hay cambios."));
});

// ------------------------------------------------------- crear guía en LAAR
// Dentro del Navegador JAT los dos favoritos son botones de arriba: no hay nada que arrastrar.
const EN_NAVEGADOR = /NavegadorJAT/.test(navigator.userAgent);
const LAAR_WEB = "https://fenix.laarcourier.com", SERVI_WEB = "https://servicli.servientrega.com.ec", LIMITE = 10.4;
const PAGINA_GUIA = {"LAAR COURIER": ["LAAR", LAAR_WEB + "/Operaciones/View/Guias/Crear_Guias.aspx"], SERVIENTREGA: ["Servientrega", SERVI_WEB + "/Formularios/ImprimirGuiaA4.aspx"]};
const fichaGuia = hacer(async (id, tabla = "despachos", previo = {}) => {
  const d = {...await pedir("guia/datos?" + new URLSearchParams({id: id || 0, tabla})), ...previo};
  if (d.guia) { return avisar("Ya tiene la guía " + d.guia); }
  const i = {}, falta = {nombre: 1, ciudad: 1, calle: 1, secundaria: 1, telefono: 1, celular: 1, contenido: 1, peso: 1, bultos: 1, valor: 1, documento: 1};
  const pone = (k, t, at = {}) => { i[k] = h("input.campo", {value: d[k] ?? "", "aria-label": t, autocomplete: "off", ...at, oninput: () => { marcar(); if (k === "peso") medir(); if (k === "bultos") tam(); }}); return h("label" + (at.ancho ? ".ancho" : ""), {}, t + (falta[k] ? " *" : ""), i[k]); };
  const marcar = () => Object.keys(falta).forEach(k => i[k]?.classList.toggle("falta", !i[k].value.trim()));
  let actual = ""; const cajaTam = h("div", {});
  const tr = h("div", {id: "guia-tr", style: "font-size:1.3rem;font-weight:700;border-radius:8px;padding:10px 14px;margin:12px 0"}), pie = h("div", {});
  const cedula = h("div.aviso-caja", {hidden: true, style: "margin-bottom:10px"}, "Servientrega registra y busca al cliente por su cédula o RUC. Revisa que esté bien.");
  const cual = h("select.campo", {"aria-label": "Transporte", onchange: () => medir()}, [["", "Según el peso"], ["LAAR COURIER", "LAAR"], ["SERVIENTREGA", "Servientrega"]].map(([v, t]) => h("option", {value: v, selected: v === d.transporte}, t)));
  const peso = () => parseFloat(i.peso.value.replace(",", "."));
  function medir() {
    const p = peso(), t = cual.value || (d.laar_siempre ? "LAAR COURIER" : !(p > 0) ? "" : p > LIMITE ? "LAAR COURIER" : "SERVIENTREGA");
    tr.textContent = !t ? "Escribe el peso para saber el transporte" : (t === "SERVIENTREGA" ? "Va por SERVIENTREGA" : "Va por LAAR") + (cual.value ? "" : d.laar_siempre ? " (siempre para este cliente)" : p > LIMITE ? " (más de 10.4 kg)" : " (hasta 10.4 kg)");
    tr.style.cssText += t === "SERVIENTREGA" ? ";background:#00803C;color:#fff" : t ? ";background:#FFD400;color:#000" : ";background:#EEF2F7;color:#000";
    const s = t === "SERVIENTREGA"; actual = t; cajaTam.hidden = s; i.valor.parentNode.hidden = !s;
    if (s) falta.ruc = 1; else delete falta.ruc;          // Servientrega solo sirve con cédula o RUC
    i.ruc?.classList.toggle("falta", s && !i.ruc.value.trim()); cedula.hidden = !s;
    for (const k of ["secundaria", "telefono"]) { if (s) delete falta[k]; else falta[k] = 1; i[k]?.classList.toggle("falta", !s && !i[k].value.trim()); }
    llenar(pie, h("button.b.oro", {style: "font-size:1.2rem;padding:14px 24px"}, "Crear guía en " + (s ? "Servientrega" : "LAAR")));
  }
  let tocado = !!d.tamano;
  const radios = ["Grande", "Mediano", "Pequeño", "Mixto"].map(t => h("label", {style: "display:inline-flex;gap:8px;align-items:center;font-size:1.1rem;font-weight:700;margin-right:20px"}, h("input", {type: "radio", name: "tam", value: t, checked: d.tamano === t, style: "width:22px;height:22px", onchange: () => { tocado = true; }}), t));
  const tam = () => { if (!tocado && +i.bultos.value > 1) radios[3].firstChild.checked = true; else if (!tocado) radios[3].firstChild.checked = false; };
  const lista = h("div", {}), poner = c => { for (const k of ["nombre", "ruc", "ciudad", "calle", "numero", "secundaria", "referencia", "telefono", "celular", "correo"]) i[k].value = c[k] || ""; llenar(lista); marcar(); };
  const otro = h("input.campo", {placeholder: "Otro destinatario: escribe la cédula o el nombre", "aria-label": "Buscar destinatario", style: "width:100%;margin-bottom:10px", autocomplete: "off", oninput: () => { clearTimeout(E.tg); E.tg = setTimeout(hacer(async () => {
    const q = otro.value.trim(), f = q.length > 2 ? (await pedir("guia/clientes?" + new URLSearchParams({texto: q}))).filas : [];
    llenar(lista, f.map(c => h("div.lugar", {}, h("div", {}, h("b", {}, c.nombre), `\n${c.entera} · ${c.ciudad}`), h("button.b.chico", {type: "button", onclick: () => { otro.value = ""; poner(c); }}, "Usar")))); }), 200); }, onkeydown: e => { if (e.key === "Enter") e.preventDefault(); }});
  const mandar = hacer(async e => {
    e.preventDefault(); marcar();
    const x = {id, tabla, transporte: actual, tamano: radios.find(l => l.firstChild.checked)?.firstChild.value || ""};
    for (const k in i) x[k] = i[k].value;
    const p = await pedir("guia/preparar", x); pasosGuia(p.id, tabla, x.nombre, actual, p.pdf);
  });
  abrir(cabeza(d.nombre || (id ? "SIN NOMBRE" : "Guía de egreso u otro"), "Crear guía" + (d.documento ? " · " + d.documento : "")), d.aviso && h("div.aviso-caja.rojo", {}, d.aviso), d.avisos.length > 0 && h("div.aviso-caja", {}, d.avisos.join("\n")), d.observaciones && h("div.aviso-caja", {}, d.observaciones),
    h("form", {onsubmit: mandar}, !d.documento && h("div.dos", {}, pone("documento", "Documento", {ancho: 1, placeholder: "EGR-001-001-101-000025097"})), h("div.dos", {}, pone("peso", "Peso total en kg", {inputMode: "decimal", style: "font-size:1.35rem;font-weight:700"}), pone("bultos", "Bultos", {inputMode: "numeric", style: "font-size:1.35rem;font-weight:700"})), tr,
      (cajaTam.append(h("h3", {}, "Tamaño"), h("div", {}, radios)), cajaTam), h("div.dos", {style: "margin-top:12px"}, pone("valor", "Valor de la mercancía ($)", {inputMode: "decimal"}), pone("contenido", "Contenido"), h("label", {}, "Transporte", cual)), h("div", {style: "margin:16px 0"}, pie),
      h("h3", {}, "Destinatario"), cedula, otro, lista, h("div.dos", {}, pone("nombre", "Nombre", {ancho: 1}), pone("ruc", "Cédula o RUC"), pone("ciudad", "Ciudad"), pone("calle", "Calle principal", {maxLength: 100}), pone("numero", "Número de calle", {maxLength: 20}), pone("secundaria", "Calle secundaria", {maxLength: 100}), pone("referencia", "Referencia", {maxLength: 100}),
        pone("telefono", "Teléfono"), pone("celular", "Celular"), pone("correo", "Correo"), pone("comentario", "Comentario", {maxLength: 100}))));
  marcar(); medir(); tam(); (i.documento || (i.peso.value ? i.bultos.value ? i.contenido : i.bultos : i.peso)).focus();
});
async function copiarTexto(t) { try { await navigator.clipboard.writeText(t); avisar("Copiado: " + t, "bien"); } catch { prompt("Copia este nombre con Ctrl + C", t); } }
function pasosGuia(id, tabla, nombre, transporte, pdf) {
  const s = transporte === "SERVIENTREGA", [web, dir] = PAGINA_GUIA[transporte], n = h("input.campo", {placeholder: s ? "740000001" : "LC50000001", "aria-label": "Número de guía", style: "flex:1"});
  abrir(cabeza(nombre, "Guía preparada"), h("div.aviso-caja.verde", {}, "El peso y los bultos ya están guardados."),
    h("h3", {}, "1. Abre " + web), h("button.b.oro", {onclick: () => window.open(dir, "_blank")}, "Abrir " + web),
    h("h3", {}, EN_NAVEGADOR ? "2. Toca el botón amarillo JAT Guía, arriba" : "2. Toca el favorito JAT Guía"), h("div", {}, s ? "Primero busca al destinatario por su cédula. Si no está, te ayuda a registrarlo. Cuando esté puesto, toca JAT Guía otra vez y llena el envío. Revisa y toca Guardar tú mismo." : "Se llenan las casillas. Revisa y toca GUIA tú mismo."),
    h("h3", {}, "3. Cuando salga el número"), h("div", {}, "Toca Guardar en el Reporte, en la barra amarilla. Si no ves la barra, toca JAT Guía otra vez."),
    h("h3", {}, "4. Nombre para guardar el PDF"), h("div.lugar", {}, h("b", {}, pdf), h("button.b.chico", {onclick: () => copiarTexto(pdf)}, "Copiar nombre")),
    !EN_NAVEGADOR && h("div.aviso-caja", {style: "margin-top:22px"}, "Solo la primera vez: arrastra este botón a los favoritos del navegador donde haces las guías. Si ya tenías uno de antes, bórralo: este sirve para LAAR y Servientrega.", h("div", {style: "margin-top:10px"}, h("a.b.oro", {href: favoritoGuia(), onclick: e => { e.preventDefault(); avisar("Arrástralo a la barra de favoritos, no lo toques aquí"); }}, "JAT Guía"))),
    h("h3", {}, "¿No se guardó sola? Escribe el número"), h("form.fila", {onsubmit: hacer(async e => { e.preventDefault(); const r = await pedir("cambiar", {tabla, id, campo: "guia", valor: n.value, antes: null}); avisar("Guía guardada: " + r.fila.guia, "bien"); cerrarFicha(); })}, n, h("button.b", {}, "Guardar")));
  // al llegar el número desde la otra página, este panel lo muestra solo
  clearInterval(E.espera); E.espera = setInterval(async () => {
    if (!n.isConnected) return clearInterval(E.espera);
    try { const r = await pedir("guia/datos?" + new URLSearchParams({id, tabla})); if (r.guia && n.isConnected) { clearInterval(E.espera); avisar("Guía guardada: " + r.guia, "bien"); cerrarFicha(); } } catch { }
  }, 3000);
}
function favoritoGuia() {
  const codigo = async function (O) {
    var esp = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); };
    var lim = function (t) { return (t || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toUpperCase().replace(/[^A-Z0-9]+/g, " ").trim(); };
    var docs = function () { var s = []; (function ver(d) { s.push(d); d.querySelectorAll("iframe,frame").forEach(function (f) { try { if (f.contentDocument) { ver(f.contentDocument); } } catch (e) { } }); })(document); return s; };
    var barra = function (t, mal, b, f, b2, f2, b3, f3) {
      var v = document.getElementById("jat-barra"); if (v) { v.remove(); }
      v = document.createElement("div"); v.id = "jat-barra";
      v.style.cssText = "position:fixed;left:0;right:0;top:0;z-index:2147483647;padding:14px 20px;font:700 20px Arial;white-space:pre-line;box-shadow:0 3px 14px #0008;color:" + (mal ? "#fff;background:#B3121D" : "#000;background:#FFD400");
      v.textContent = t;
      var bot = function (x, g) { var k = document.createElement("button"); k.type = "button"; k.textContent = x; k.style.cssText = "margin-left:18px;font:700 19px Arial;padding:9px 18px;background:#0B2545;color:#fff;border:0;border-radius:8px;cursor:pointer"; k.onclick = g; v.appendChild(k); };
      if (b) { bot(b, f); } if (b2) { bot(b2, f2); } if (b3) { bot(b3, f3); } bot("Cerrar", function () { v.remove(); });
      document.body.appendChild(v);
    };
    var puente = function (m) {
      return new Promise(function (si, no) {
        var w = window.open(O + "/#guia", "jatpuente" + Date.now(), "width=460,height=260");
        if (!w) { no(Error("El navegador bloqueó la ventana. Permite las ventanas emergentes de esta página y vuelve a tocar JAT Guía.")); return; }
        var t = setTimeout(function () { removeEventListener("message", oye); no(Error("Reporte JAT no contestó. Revisa que esté abierto en esta computadora.")); }, 20000);
        function oye(e) {
          if (e.source !== w || e.origin !== O) { return; }
          if (e.data === "jat-listo") { w.postMessage({jatPide: m}, O); return; }
          if (e.data && e.data.jatDa) { clearTimeout(t); removeEventListener("message", oye); if (e.data.jatDa.error) { no(Error(e.data.jatDa.error)); } else { si(e.data.jatDa); } }
        }
        addEventListener("message", oye);
      });
    };
    var etiqueta = function () {
      var r = null;
      docs().forEach(function (d) { var m = /\b(LC\d{7,9})\b[\s\S]{0,400}?DESTINO\s*:?\s*([^\n]+)/i.exec(d.body ? d.body.innerText : ""); if (m && !r) { r = {guia: m[1].toUpperCase(), destino: m[2].trim()}; } });
      return r;
    };
    var guardar = async function (x) {
      try { var r = await puente(x); window.__jatHecha = x.guia; try { sessionStorage.removeItem("jat-guia"); } catch (e) { } barra("Guía " + r.guia + " guardada: " + r.secuencial + ".\nAhora guarda el PDF con este nombre e imprímelo: " + r.pdf, 0, "Copiar nombre del PDF", function () { navigator.clipboard.writeText(r.pdf).then(function () { barra("Nombre copiado. Pégalo con Ctrl + V al guardar el PDF:\n" + r.pdf); }, function () { window.prompt("Copia con Ctrl + C", r.pdf); }); }); }
      catch (e) { barra(e.message, 1, "Intentar otra vez", function () { guardar(x); }); }
    };
    var vigilar = function () {
      clearInterval(window.__jatMira);
      window.__jatMira = setInterval(function () { var x = etiqueta(); if (x && x.guia !== window.__jatHecha) { clearInterval(window.__jatMira); barra("Salió la guía " + x.guia, 0, "Guardar en el Reporte", function () { guardar(x); }); } }, 1000);
    };
    var enServi = /servientrega/.test(location.hostname), ya = enServi ? null : etiqueta();
    if (ya && ya.guia !== window.__jatHecha) { await guardar(ya); return; }
    var sirve = function (c) { return !/^(hidden|radio|checkbox|button|submit|image|file)$/.test(c.type) && !/select2-search/.test(c.className); };
    var rotulo = null;
    var casilla = function (t) {
      var hay = null, k = lim(t); rotulo = null;
      docs().forEach(function (d) {
        if (hay || !d.body) { return; }
        var l = [].filter.call(d.body.querySelectorAll("label,span,div,td,th,p,b,strong,h5,h6"), function (x) { return x.textContent.length < 60 && lim(x.textContent) === k && !x.querySelector("input,select,textarea") && x.getClientRects().length && !x.closest("#jat-barra,.select2,.modal:not(.in):not(.show)"); });
        if (!l.length) { return; }
        var x = l[l.length - 1]; rotulo = x;
        hay = [].find.call(d.body.querySelectorAll("input,select,textarea"), function (c) { return sirve(c) && (x.compareDocumentPosition(c) & 4); }) || null;
      });
      return hay;
    };
    var escribe = function (c, v) {
      var w = c.ownerDocument.defaultView, p = c.tagName === "SELECT" ? w.HTMLSelectElement : c.tagName === "TEXTAREA" ? w.HTMLTextAreaElement : w.HTMLInputElement;
      Object.getOwnPropertyDescriptor(p.prototype, "value").set.call(c, v);
      ["input", "change"].forEach(function (n) { c.dispatchEvent(new w.Event(n, {bubbles: true})); });
    };
    var parecida = function (lista, v) {
      var k = lim(v), f = lista.map(function (o) { var p = (o.text || "").split(/\s+[-–]\s+|\s*\(/); return {o: o, c: lim(p[0]), t: lim(o.text)}; }).filter(function (x) { return x.c; });
      var r = f.filter(function (x) { return x.t === k; });
      if (!r.length) { r = f.filter(function (x) { return x.c === k; }); }
      if (!r.length) { r = f.filter(function (x) { return (k + " ").indexOf(x.c + " ") === 0; }).sort(function (a, b) { return b.c.length - a.c.length; }); r = r.filter(function (x) { return x.c === r[0].c; }); }
      return r.length === 1 ? r[0].o : null;
    };
    var elegir = async function (t, v) {
      var c = casilla(t); if (!c) { return false; }
      if (c.tagName !== "SELECT") { escribe(c, v); return true; }
      var o = parecida([].slice.call(c.options), v);
      if (o) { if (c.value !== o.value) { escribe(c, o.value); } return true; }
      var caja = c.parentNode.querySelector(".select2-selection"), d = c.ownerDocument, w = d.defaultView;
      if (!caja) { return false; }
      caja.dispatchEvent(new w.MouseEvent("mousedown", {bubbles: true})); await esp(250);
      var q = [].slice.call(d.querySelectorAll(".select2-container--open .select2-search__field")).pop(); if (!q) { return false; }
      escribe(q, v.split(/\s+[-–]\s+/)[0]); q.dispatchEvent(new w.KeyboardEvent("keyup", {bubbles: true}));
      for (var n = 0; n < 16; n++) {
        await esp(300);
        var r = [].slice.call(d.querySelectorAll(".select2-container--open .select2-results__option")).filter(function (x) { return !/loading|message/.test(x.className); }).map(function (x) { return {e: x, text: x.textContent}; });
        var p = parecida(r, v);
        if (p) { p.e.dispatchEvent(new w.MouseEvent("mouseup", {bubbles: true})); await esp(200); return true; }
      }
      return false;
    };
    var espera = async function (t, s) { for (var n = 0; n < s * 5; n++) { if (casilla(t)) { return true; } await esp(200); } return false; };
    var valorDe = function (t) { var c = casilla(t), td = rotulo && rotulo.closest("td"), s = td && td.nextElementSibling; if (s) { var i = s.querySelector("input,select,textarea"); return ((i ? i.value : s.textContent) || "").trim(); } return c ? c.value.trim() : ""; };
    var pon = async function (campos, mal) {
      for (var n = 0; n < campos.length; n++) { var c = casilla(campos[n][0]), v = campos[n][1]; if (v && c && !c.disabled && !c.readOnly && c.value !== v) { escribe(c, v); await esp(60); } }
      await esp(700);
      campos.forEach(function (x) { var c = casilla(x[0]); if (x[1] && (!c || (lim(c.value) !== lim(x[1]) && parseFloat(c.value.replace(/,/g, "")) !== parseFloat(x[1])))) { mal.push(x[0]); } });
    };
    var tocar = function (t) { var e = null; docs().forEach(function (d) { e = e || [].find.call(d.querySelectorAll("a,button,input[type=submit],input[type=button]"), function (x) { return lim(x.textContent || x.value) === lim(t) && x.getClientRects().length && !x.closest("#jat-barra"); }); }); if (e) { e.click(); } return !!e; };
    var servi = async function () {
      var leer = function () { try { return JSON.parse(sessionStorage.getItem("jat-guia") || "null"); } catch (e) { return null; } };
      var asignado = function () { var r = ""; docs().forEach(function (d) { var m = /Gu[ií]a\s+asignado\s*:?\s*(\d{9})\b/i.exec(d.body ? d.body.innerText : ""); if (m) { r = m[1]; } }); return r; };
      var enGuia = !!casilla("N. piezas"), enDest = !!casilla("Razón social destinatario");
      if (!enGuia && !enDest) { alert("JAT: abre primero la página de guías de Servientrega (la de Información del destinatario) y vuelve a tocar JAT Guía."); return; }
      var x = asignado(), s = leer();
      if (enGuia && x && s && s.documento && x !== s.visto) { await guardar({guia: x, documento: s.documento}); return; }
      var D = await puente({datos: 1}), mal = [];
      if (D.transporte !== "SERVIENTREGA") { barra("La guía preparada de " + D.nombre + " va por " + D.transporte + ", no por Servientrega.", 1); return; }
      /* Servientrega registra y busca por cédula o RUC: con la razón social o el nombre no encuentra. */
      var ids = D.ids && D.ids.length ? D.ids : D.ruc ? [D.ruc] : [];
      if (!ids.length) { barra("Falta la cédula o RUC de " + D.nombre + ". Servientrega no lo encuentra por el nombre.\nVuelve a Reporte JAT, toca Crear guía, escribe la cédula y prepárala otra vez.", 1); return; }
      var es = function (n) { return /^\d{10}$/.test(n) ? "cédula" : /^\d{13}$/.test(n) ? "RUC" : "pasaporte"; }, quien = D.razon + ", " + es(ids[0]) + " " + ids[0];
      if (enDest) {
        var buscaEn = function (n) { return async function () {
          var r = casilla("Dato a Buscar"); if (!r) { barra("No encuentro la casilla Dato a Buscar. Escribe tú " + n + " y toca Buscar Destinatario.", 1); return; }
          var f = [].find.call(r.ownerDocument.querySelectorAll("input[type=radio]"), function (y) { var l = y.labels && y.labels[0]; return lim(l ? l.textContent : y.nextSibling && y.nextSibling.textContent) === "CODIGO"; });
          if (f && !f.checked) { f.click(); await esp(900); r = casilla("Dato a Buscar"); }
          escribe(r, n); barra("Buscando " + es(n) + " " + n + ". Si sale en la lista, toca Select.\nSi no sale, toca JAT Guía otra vez."); if (!tocar("Buscar Destinatario")) { barra("Toca tú mismo Buscar Destinatario.", 1); }
        }; };
        barra(quien + ".\nPrimero búscalo. Si no sale en la lista, regístralo.", 0, "Buscar por " + es(ids[0]), buscaEn(ids[0]), ids[1] && "Buscar por RUC", ids[1] && buscaEn(ids[1]), "Registrar nuevo", async function () {
          barra("Llenando el destinatario…"); mal = [];
          if (!(await elegir("Ciudad", D.ciudad))) { mal.push("Ciudad (" + D.ciudad + ")"); }
          await esp(500);
          await pon([["Código destinatario cliente", ids[0]], ["Razón social destinatario", D.razon], ["Nombres", D.nombres], ["Apellidos", D.apellidos], ["Dirección 1 destinatario", D.direccion], ["Correo", D.correo], ["Teléfono 1", D.tel1], ["Teléfono 2", D.tel2]], mal);
          barra(mal.length ? "Revisa o llena a mano: " + mal.join(", ") + ".\nSi las casillas están bloqueadas, toca Nuevo y prueba otra vez. Después toca Guardar." : "Destinatario lleno con la " + es(ids[0]) + " " + ids[0] + ". Revisa nombres y apellidos, y toca Guardar.", mal.length > 0);
        });
        return;
      }
      if (!valorDe("Dirección 1")) {
        var buscaAqui = function (n) { return async function () {
          /* solo el número: si queda escrito un nombre, la página no encuentra nada */
          ["Razón social", "Nombres", "Apellidos"].forEach(function (t) { var c = casilla(t); if (c && !c.disabled && !c.readOnly && c.value) { escribe(c, ""); } });
          var c = casilla("Cod. destinatario cliente"); if (!c) { barra("No encuentro la casilla Cod. destinatario cliente. Escribe tú " + n + " y toca Buscar Destinatario.", 1); return; }
          escribe(c, n); barra("Buscando " + es(n) + " " + n + ". Toca Select y después JAT Guía.\nSi no sale, toca JAT Guía para buscar por RUC o registrarlo.");
          await esp(150); if (!tocar("Buscar Destinatario")) { barra("Toca tú mismo Buscar Destinatario.", 1); }
        }; };
        barra("Falta el destinatario: " + quien + ".\nBúscalo y tócale Select. Si no sale, regístralo. Después toca JAT Guía otra vez.", 0, "Buscar por " + es(ids[0]), buscaAqui(ids[0]), ids[1] && "Buscar por RUC", ids[1] && buscaAqui(ids[1]), "Registrar nuevo", function () { if (!tocar("Nuevo Destinatario")) { barra("Toca tú mismo Nuevo Destinatario y allá JAT Guía.", 1); } });
        return;
      }
      var puesto = lim([valorDe("Razón social"), valorDe("Nombres"), valorDe("Apellidos")].join(" ")), cod = valorDe("Cod. destinatario cliente"), pal = lim(D.nombre).split(" ").filter(function (p) { return p.length > 2; });
      var iguales = pal.filter(function (p) { return (" " + puesto + " ").indexOf(" " + p + " ") >= 0; }).length, seguro = iguales >= Math.min(2, pal.length) && pal.length > 0;
      var llenarEnvio = async function () {
        barra("Llenando el envío… Si la página se recarga, toca JAT Guía otra vez."); mal = [];
        try { sessionStorage.setItem("jat-guia", JSON.stringify({documento: D.documento, visto: asignado()})); } catch (e) { }
        if (!(await elegir("Producto", D.producto))) { mal.push("Producto"); }
        var ok = false; for (var n = 0; n < 12 && !ok; n++) { await esp(n ? 500 : 900); var c = casilla("Contenido"); ok = !!c && c.tagName === "SELECT" && !!parecida([].slice.call(c.options), D.contenido) && (await elegir("Contenido", D.contenido)); }
        if (!ok) { mal.push("Contenido"); }
        await esp(500);
        await pon([["N. piezas", String(D.bultos)], ["V. mercancía", D.valor], ["Peso físico", D.peso]], mal);
        var p = casilla("Producto"); if (p && p.tagName === "SELECT" && lim((p.options[p.selectedIndex] || {}).text) !== lim(D.producto) && mal.indexOf("Producto") < 0) { mal.push("Producto"); }
        var lugar = valorDe("Ciudad/Sector destinatario") + ", " + valorDe("Dirección 1");
        barra(mal.length ? "Revisa o llena a mano: " + mal.join(", ") + ".\nLo demás está puesto. Después toca Guardar." : D.documento + ": " + D.bultos + " bultos, " + D.peso + " kg, a " + lugar + ".\nRevisa y toca Guardar.", mal.length > 0);
        clearInterval(window.__jatMira);
        window.__jatMira = setInterval(function () { var y = asignado(), t = leer(); if (y && t && y !== t.visto) { clearInterval(window.__jatMira); barra("Salió la guía " + y, 0, "Guardar en el Reporte", function () { guardar({guia: y, documento: t.documento}); }); } }, 1000);
      };
      var suyo = ids.indexOf(cod) >= 0, ajeno = !suyo && /^(\d{10}|\d{13})$/.test(cod);   /* mismo nombre con otra cédula es otra persona */
      if ((seguro && !ajeno) || (suyo && iguales > 0)) { await llenarEnvio(); return; }
      barra("Aquí está puesto " + [valorDe("Razón social"), valorDe("Nombres"), valorDe("Apellidos")].join(" ") + (cod ? " (" + cod + ")" : "") + ", en " + valorDe("Ciudad/Sector destinatario") + ".\nLa guía preparada es de " + D.nombre + " (" + ids[0] + "). ¿Es el mismo destino?", 1, "Sí, llenar el envío", llenarEnvio);
    };
    if (enServi) { try { await servi(); } catch (e) { barra(e.message, 1); } return; }
    if (!casilla("Calle Principal")) { alert("JAT: abre primero Crear Guías en LAAR y vuelve a tocar JAT Guía."); return; }
    try {
      var D = await puente({datos: 1}), mal = [];
      if (D.transporte !== "LAAR COURIER") { barra("La guía preparada de " + D.nombre + " va por " + D.transporte + ", no por LAAR.", 1); return; }
      barra("Llenando la guía de " + D.nombre + "…");
      if (!casilla("Cantidad")) { if (!(await elegir("Tipo de Servicio", D.servicio)) || !(await espera("Cantidad", 10))) { mal.push("Tipo de Servicio"); } }
      var campos = [["Nombre", D.nombre], ["Cédula o Ruc", D.ruc], ["Calle Principal", D.calle], ["Número de Calle", D.numero], ["Calle Secundaria", D.secundaria], ["Teléfono", D.telefono], ["Celular", D.celular], ["Correo", D.correo], ["Referencia", D.referencia], ["Comentario", D.comentario], ["Cantidad", String(D.bultos)], ["Peso Kg", D.peso], ["Contenido", D.contenido]];
      var pasar = async function () { for (var n = 0; n < campos.length; n++) { var c = casilla(campos[n][0]); if (c && campos[n][1] && c.value !== campos[n][1]) { escribe(c, campos[n][1]); await esp(60); } } };
      if (!(await elegir("Ciudad", D.ciudad))) { mal.push("Ciudad (" + D.ciudad + ")"); }
      await pasar();
      var h = casilla("Entrega con restricción de horario"); if (h && h.tagName === "SELECT" && !lim((h.options[h.selectedIndex] || {}).text)) { await elegir("Entrega con restricción de horario", "NO"); }
      var puesto = false;
      docs().forEach(function (d) { d.querySelectorAll("input[type=radio]").forEach(function (x) { var l = x.labels && x.labels[0], t = lim(l ? l.textContent : "") || lim(x.nextSibling && x.nextSibling.textContent) || lim(x.nextElementSibling && x.nextElementSibling.textContent) || lim(x.parentNode.textContent); if (!puesto && t === lim(D.tamano)) { x.click(); puesto = true; } }); });
      if (!puesto) { mal.push("Tamaño"); }
      await esp(1200); await pasar(); await esp(300);
      campos.forEach(function (x) { var c = casilla(x[0]); if (x[1] && (!c || (lim(c.value) !== lim(x[1]) && parseFloat(c.value) !== parseFloat(x[1])))) { mal.push(x[0]); } });
      barra(mal.length ? "Revisa o llena a mano: " + mal.join(", ") + ".\nLo demás está puesto. Después toca GUIA." : "Todo lleno para " + D.nombre + ": " + D.bultos + " bultos, " + D.peso + " kg.\nRevisa y toca GUIA.", mal.length > 0);
      vigilar();
    } catch (e) { barra(e.message, 1); }
  };
  return "javascript:" + encodeURIComponent("void (" + codigo.toString().replace(/\s*\n\s*/g, "") + ")(" + JSON.stringify(location.origin) + ")");
}
// Ventanita que une al transporte con el programa: solo contesta a las páginas de LAAR y Servientrega.
async function puenteLaar() {
  llenar($("#app"), h("div.vacio", {}, h("h2", {}, "Reporte JAT"), "Pasando los datos…"));
  const webs = [LAAR_WEB, SERVI_WEB]; let hecho = false;
  addEventListener("message", async e => {
    if (e.source !== window.opener || !webs.includes(e.origin) || !e.data?.jatPide || hecho) return;
    hecho = true; const da = x => window.opener.postMessage({jatDa: x}, e.origin); const m = e.data.jatPide;
    try { da(m.guia ? await pedir("guia/creada", {guia: m.guia, destino: m.destino, documento: m.documento}) : await pedir("guia/pendiente")); } catch (x) { da({error: x.message}); }
    setTimeout(() => window.close(), 300);
  });
  webs.forEach(w => window.opener.postMessage("jat-listo", w));
}

// ------------------------------------------------------ series de teclados
// Panel para poner series a una factura: basta lo que se anota en el papel (YHZZ99032) o escanear.
function dijo(p) { avisar(p.map(x => `${x.teclado || ""}: ${x.serie}`).join("\n"), "bien"); }
async function ponerSeries(id, datos) {
  const d = await pedir("serie/poner", {id, ...datos});
  const i = G.tabla === "despachos" ? G.filas?.findIndex(r => r.id === id) : -1;
  if (i >= 0) Object.assign(G.filas[i], d.fila);
  if (d.puestas.length && $("#ficha").hidden) dijo(d.puestas);
  if (d.varias.length || d.ocupadas.length || d.faltan.length || !$("#ficha").hidden) await fichaSeries(id, $("#serie-caja")?.value || "", d, d.fila); else await recargar();
  return true;
}
const fichaSeries = hacer(async (id, letra = "", pend, dada) => {
  // Con la fila en mano se abre al instante: la pistola escribe más rápido que cualquier consulta.
  const r = dada || await pedir("linea?id=" + id), puede = !E.yo.solo_ver, otra = d => hacer(() => ponerSeries(id, d));
  let turno = 0, filas = [];
  const lista = h("div", {}), mirar = hacer(async () => {
    const t = caja.value.trim(), n = ++turno;
    const d = t.length > 2 && !/\s/.test(t) ? await pedir("serie/buscar?" + new URLSearchParams({texto: t})) : {filas: []};
    if (n !== turno) return; filas = d.filas;
    llenar(lista, filas.map(s => h("div.lugar", {}, h("div", {}, h("b", {style: "font-size:1.15rem"}, s.serie), `\n${s.teclado || ""}` + (s.factura || s.cliente ? ` · ya salió en ${s.factura || ""} ${s.cliente || ""}` : " · libre")),
      !(s.factura || s.cliente) && h("button.b.oro", {type: "button", onclick: otra({serie_id: s.id})}, "Agregar"))));
  });
  const caja = h("input.campo", {id: "serie-caja", value: letra, placeholder: "Por ejemplo: YHZZ99032", "aria-label": "Serie", autocomplete: "off", style: "flex:1;font-size:1.3rem;font-weight:700", oninput: () => { clearTimeout(E.ts); E.ts = setTimeout(mirar, 120); },
    onpaste: e => { const t = e.clipboardData.getData("text/plain").trim(); if (/[\n\t]/.test(t)) { e.preventDefault(); otra({serie: t})(); } }});
  const tec = {};
  abrir(cabeza(r.cliente || "SIN NOMBRE", r.secuencial),
    puede && [h("h3", {}, "Agregar"), h("form.fila", {onsubmit: e => { e.preventDefault(); const t = caja.value.trim(); if (!t) return; caja.value = ""; turno++; clearTimeout(E.ts); llenar(lista); otra({serie: t})(); }}, caja, h("button.b.oro", {}, "Agregar")),
      h("div.ayuda", {}, "Escribe la serie como la anotas en la factura, o escanéala. Presiona Enter y sigue con la otra."), lista],
    h("h3", {}, "Series de esta factura: " + r.series.length),
    r.series.map(s => h("div.lugar.usa", {}, h("div", {}, h("b", {style: "font-size:1.15rem"}, s.serie || ""), "\n" + (s.teclado || "")), puede && h("button.b.chico.rojo", {onclick: ocupado(async () => { await pedir("serie/quitar", {id: s.id}); avisar(`${s.serie} quedó libre otra vez`); await fichaSeries(id); })}, "Quitar"))),
    pend?.varias.map(v => [h("div.aviso-caja", {}, `Hay ${v.opciones.length} series que terminan en ${v.serie}. Elige la correcta:`), v.opciones.map(s => h("div.lugar", {}, h("div", {}, h("b", {}, s.serie), "\n" + (s.teclado || "")), h("button.b.oro", {onclick: otra({serie_id: s.id})}, "Agregar")))]),
    pend?.ocupadas.map(o => h("div.aviso-caja.rojo", {}, `La serie ${o.completa} (${o.teclado || ""}) ya salió en ${o.factura || "otra entrega"}${o.cliente ? ", " + o.cliente : ""}${o.envio ? ", el " + fecha(o.envio) : ""}.`, h("div", {style: "margin-top:8px"}, h("button.b.chico", {onclick: otra({serie_id: o.id, mover: true})}, "Pasarla a esta factura")))),
    pend?.faltan.map(s => h("form.aviso-caja.rojo", {onsubmit: e => { e.preventDefault(); if (tec[s]?.value.trim()) otra({serie: s, teclado: tec[s].value})(); }}, `La serie ${s} no está registrada. Revisa si está bien escrita. Si es un teclado nuevo, escribe el modelo:`,
      h("div.fila", {style: "margin-top:8px"}, tec[s] = h("input.campo", {placeholder: "Por ejemplo: PSR-E483", "aria-label": "Modelo del teclado"}), h("button.b", {}, "Registrar y agregar")))));
  caja.focus(); caja.setSelectionRange(99, 99); if (letra) mirar();
});

// La hoja SERIES YAMAHA, con sus columnas y una fila vacía al final para ingresar teclados.
const COL_SERIES = [
  {id: "eljuri", t: "JUAN ELJURI FACTURA No", w: 190}, {id: "ingreso", t: "FECHA INGRESO", w: 125, d: 1}, {id: "teclado", t: "TECLADO", w: 160}, {id: "serie", t: "SERIE ALFABÉTICA", w: 215},
  {id: "numero", t: "SERIE NUMÉRICA", w: 105}, {id: "envio", t: "FECHA DE ENVÍO", w: 125, d: 1}, {id: "factura", t: "FACTURA", w: 265}, {id: "numero_factura", t: "NÚMERO SERIE FACTURA", w: 120},
  {id: "cliente", t: "NOMBRE CLIENTE", w: 320}, {id: "bodega", t: "BODEGA QUE TRANSFIERE", w: 180},
].map(c => ({...c, e: 1, ver: r => r.nueva && !r[c.id] && c.id === "serie" ? h("span", {style: "color:#555"}, "Escanea aquí") : c.id === "serie" || c.id === "teclado" ? h("b", {}, r[c.id] || "") : c.d ? fecha(r[c.id]) : r[c.id] || ""}));
const hoyISO = () => new Date().toLocaleDateString("sv");
async function pintarSeries() {
  const f = E.sec.series ||= {texto: "", filtro: ""}; E.filaNueva ||= {nueva: 1, ingreso: hoyISO()}; E.desde = "fin";
  const b = h("input.campo.buscar", {type: "search", value: f.texto, placeholder: "Buscar serie, teclado, factura o cliente…", "aria-label": "Buscar", oninput: e => { f.texto = e.target.value; clearTimeout(E.t); E.t = setTimeout(hacer(() => { E.desde = "fin"; return cargarSeries(); }), 250); }});
  llenar($("main"), h("div.fila", {}, b, h("button.chip", {id: "libres", "aria-pressed": String(!!f.filtro), onclick: hacer(e => { f.filtro = f.filtro ? "" : "libres"; e.target.setAttribute("aria-pressed", String(!!f.filtro)); E.desde = "fin"; return cargarSeries(); })}, "Solo sin factura"),
    !E.yo.solo_ver && h("button.b.oro", {onclick: hacer(async () => { f.texto = f.filtro = b.value = ""; $("#libres").setAttribute("aria-pressed", "false"); E.desde = "fin"; await cargarSeries(); elegir(G.filas.length - 1, E.filaNueva.teclado ? 3 : 2); })}, "Ingresar teclados nuevos")),
    !E.yo.solo_ver && h("div.ayuda", {style: "margin:0 0 10px;font-weight:600"}, "Para ingresar: en la última fila escribe el TECLADO y escanea las series una tras otra, o pega las filas con Ctrl + V. Para entregar: escribe el número de factura (99628) en FACTURA."),
    h("div.caja", {id: "caja", tabIndex: -1}), h("div.pie", {id: "pie"}));
  await cargarSeries();
}
async function cargarSeries() {
  const f = E.sec.series, turno = E.turno = (E.turno || 0) + 1, d = await pedir("lista?" + new URLSearchParams({tabla: "series", ...f, orden: "excel", desde: E.desde}));
  if (turno !== E.turno || E.vista !== "series" || !$("#caja")) return;
  if ($("#caja .editor")) return;              // no interrumpir a quien escribe; se refresca después
  const alFinal = E.desde === "fin" && !E.quieto; E.desde = d.desde; E.version = d.version; E.alFin = d.desde + d.filas.length >= d.total;
  if (E.alFin && !f.texto && !f.filtro && !E.yo.solo_ver) d.filas.push(E.filaNueva);
  rejilla($("#caja"), COL_SERIES, d.filas, "series", alFinal, "No hay series con esa búsqueda");
  paginas(d.total, NUM.format(d.total) + " series", cargarSeries);
}
// La fila vacía: al tener teclado y serie se registra y queda lista para la siguiente, con el mismo teclado.
async function escribirNueva(f, r, col, v) {
  r[col.id] = (col.id === "teclado" ? v.toUpperCase() : v) || null;
  const lista = r.teclado && r.serie, dato = {...r};
  if (lista) { r.serie = null; r.factura = r.cliente = r.envio = r.numero_factura = r.bodega = null; r.numero = /^\d+$/.test(r.numero || "") ? String(+r.numero + 1) : r.numero; }
  const tr = casa(f, 0)?.closest("tr"), n = filaHoja(r, f); if (tr) [...tr.cells].forEach((td, j) => td.replaceChildren(...n.cells[j].childNodes));
  if (!lista) { if (r.serie) avisar("Falta el TECLADO. Escríbelo en esta fila", "mal"); return true; }
  return guardarSeries([dato]);
}
async function guardarSeries(filas) {
  const d = await pedir("serie/crear", {filas});
  E.nuevasS = new Set([...(E.nuevasS || []), ...d.ids]);
  if (d.ids.length) avisar(d.ids.length === 1 ? `Registrada: ${filas[0].teclado} ${filas[0].serie}` : `${d.ids.length} series registradas`, "bien");
  if (d.repetidas.length) avisar(d.repetidas.slice(0, 5).join("\n") + (d.repetidas.length > 5 ? `\ny ${d.repetidas.length - 5} más` : ""), "mal");
  if (d.mal.length) avisar(d.mal.slice(0, 5).join("\n"), "mal");
  if (d.teclados_nuevos.length) avisar("Teclado nuevo: " + d.teclados_nuevos.join(", ") + ". Revisa que esté bien escrito");
  if (E.vista === "series") { E.desde = "fin"; await cargarSeries(); }
  return d.ids.length > 0;
}
async function pegarSeries(f) {
  f = f.filter(l => l.some(x => x.trim()) && !l.some(x => /^SERIE ALFAB/i.test(x.trim())));
  const ancho = Math.max(0, ...f.map(l => l.length)), c0 = ancho >= 8 ? 0 : enHoja() ? G.c : ancho === 1 ? 3 : 0;
  const filas = f.map((l, i) => { const x = {...E.filaNueva}; delete x.nueva; if (ancho === 1 && /^\d+$/.test(x.numero || "")) x.numero = String(+x.numero + i); l.forEach((v, j) => { if (COL_SERIES[c0 + j] && v.trim()) x[COL_SERIES[c0 + j].id] = v.trim(); }); return x; });
  if (!filas.some(x => x.serie)) { if (filas.length === 1) { Object.assign(E.filaNueva, filas[0]); return cargarSeries(); } return avisar("No encontré la columna de series. Toca la primera casilla de la última fila y pega otra vez", "mal"); }
  if (filas.some(x => x.serie && !x.teclado)) return avisar("Primero escribe el TECLADO en la última fila y vuelve a pegar las series", "mal");
  return guardarSeries(filas.filter(x => x.serie));
}

// ------------------------------------------------------------- secciones
async function pintarSeccion() {
  if (E.vista === "series") return pintarSeries();
  const v = E.vista, s = E.info.secciones[v], f = E.sec[v] ||= {texto: "", filtro: ""};
  const b = h("input.campo.buscar", {type: "search", value: f.texto, placeholder: "Buscar en " + s.titulo + "…", "aria-label": "Buscar",
    oninput: e => { f.texto = e.target.value; clearTimeout(E.t); E.t = setTimeout(hacer(() => { E.desde = 0; return cargarSeccion(); }), 250); }});
  llenar($("main"), h("div.fila", {}, b, v === "series" && h("button.chip", {"aria-pressed": String(f.filtro === "libres"), onclick: hacer(e => { f.filtro = f.filtro ? "" : "libres"; e.target.setAttribute("aria-pressed", String(!!f.filtro)); E.desde = 0; return cargarSeccion(); })}, "Solo sin factura"),
    !E.yo.solo_ver && h("button.b.oro", {onclick: () => fichaNueva(v)}, "Agregar " + s.uno), v === "online" && !E.yo.solo_ver && h("button.b.oro", {onclick: () => fichaGuia(0, "online")}, "Crear guía de egreso u otro")), h("div.caja", {id: "caja"}), h("div.pie", {id: "pie"}));
  await cargarSeccion();
}
async function cargarSeccion() {
  if (E.vista === "series") return cargarSeries();
  const v = E.vista, s = E.info.secciones[v], f = E.sec[v], cs = s.campos.filter(c => c.lista), turno = E.turno = (E.turno || 0) + 1;
  const d = await pedir("lista?" + new URLSearchParams({tabla: v, ...f, desde: E.desde}));
  if (turno !== E.turno || E.vista !== v || !$("#caja")) return;
  E.version = d.version;
  const fuerte = s.clave, arriba = $("#caja").scrollTop;
  llenar($("#caja"), d.filas.length ? h("table", {}, h("thead", {}, h("tr", {}, cs.map(c => h("th", {style: `min-width:${c.ancho}px`}, c.titulo === "FAC-001-101-00000" ? "FACTURA" : c.titulo)))),
    h("tbody", {}, d.filas.map(r => h("tr.clic", {tabIndex: 0, onkeydown: e => { if (e.key === "Enter") fichaSeccion(v, r); }, onclick: () => fichaSeccion(v, r)}, cs.map(c => h("td" + (c.tipo === "numero" ? ".n" : ""), {style: c.id === fuerte ? "font-weight:700" : null}, c.id === "transporte" ? sello(r[c.id]) : muestra(c, r[c.id]))))))) : h("div.vacio", {}, "No hay nada con esa búsqueda"));
  $("#caja").scrollTop = arriba;
  paginas(d.total, NUM.format(d.total) + " registros", cargarSeccion);
}
const tituloCampo = c => c.titulo === "FAC-001-101-00000" ? "FACTURA" : c.titulo;
const fichaSeccion = hacer(async (v, r) => {
  const s = E.info.secciones[v], hi = await pedir(`historial?tabla=${v}&fila=${r.id}`);
  abrir(cabeza(r[s.clave] || s.titulo, s.titulo), v === "online" && !r.guia && !E.yo.solo_ver && h("button.b.oro", {style: "margin-bottom:12px", onclick: () => fichaGuia(r.id, "online")}, "Crear guía"), h("div.dos", {}, s.campos.filter(c => c.id !== "otros" || r.otros).map(c => casilla(v, r, c, {titulo: tituloCampo(c)}))),
    !E.yo.solo_ver && h("div.fila", {style: "margin-top:20px"}, h("button.b.rojo", {onclick: ocupado(async () => { if (confirm("¿Borrar este registro? Se puede recuperar en Historial.")) { await pedir("borrar", {tabla: v, id: r.id}); avisar("Borrado. Se recupera en Historial"); cerrarFicha(); } })}, "Borrar")),
    h("h3", {}, "Cambios"), hi.filas.length ? hi.filas.map(x => lineaHistorial(x, () => cerrarFicha())) : h("div", {}, "Todavía no hay cambios."));
});
function fichaNueva(v) {
  const s = E.info.secciones[v], d = {}, campos = s.campos.filter(c => c.id !== "otros");
  if (campos.some(c => c.id === "fecha")) d.fecha = new Date().toLocaleDateString("sv");
  abrir(cabeza("Agregar " + s.uno, s.titulo), h("form", {onsubmit: hacer(async e => { e.preventDefault(); await pedir("crear", {tabla: v, datos: d}); avisar("Guardado", "bien"); cerrarFicha(); })},
    h("div.dos", {}, campos.map(c => h("label" + (c.tipo === "largo" ? ".ancho" : ""), {}, tituloCampo(c) + (s.exige.includes(c.id) ? " (obligatorio)" : ""),
      h(c.tipo === "largo" ? "textarea.campo" : "input.campo", {type: c.tipo === "largo" ? null : c.tipo === "fecha" ? "date" : "text", value: d[c.id] || "", required: s.exige.includes(c.id), oninput: e => { d[c.id] = e.target.value; }})))),
    h("div.fila", {style: "margin-top:20px"}, h("button.b.oro", {}, "Guardar"))));
  $("#ficha input,#ficha textarea").focus();
}

// ------------------------------------------------------------- historial
const DICE = {crear: "agregó", borrar: "borró", importar: "trajo el Excel", oneview: "trajo de OneView", deshacer: "deshizo", choque: "trajo algo que no se pudo unir"};
function lineaHistorial(x, luego) {
  const va = v => v == null || v === "" ? "vacío" : /^\d{4}-\d\d-\d\d$/.test(v) ? fecha(v) : String(v);
  if (x.accion === "choque") return h("div.his", {}, h("div", {}, h("b", {}, "Revisar"), " · ", fecha(x.cuando) + " " + x.cuando.slice(11, 16)), h("div", {}, x.nombre),
    h("div.aviso-caja", {}, x.campo ? ["En el Excel decía ", h("b", {}, va(x.antes)), " en " + (x.titulo || x.campo) + ". Quedó lo del programa: ", h("b", {}, va(x.despues))] : ["Decía: ", h("b", {}, va(x.antes))]));
  return h("div.his", {}, h("div", {}, h("b", {}, x.quien), " ", x.campo ? (x.accion === "deshacer" ? "deshizo: " : x.accion === "whatsapp" ? "puso desde WhatsApp: " : x.accion === "oneview" ? "actualizó de OneView: " : "cambió ") + (x.titulo || x.campo) : DICE[x.accion] || x.accion, " · ", fecha(x.cuando) + " " + x.cuando.slice(11, 16)),
    h("div", {}, x.nombre), x.campo && h("div", {style: "white-space:pre-line"}, "De ", h("b", {}, va(x.antes)), " a ", h("b", {}, va(x.despues))),
    x.deshecho ? h("b", {}, "Ya se deshizo") : !E.yo.solo_ver && ["cambiar", "borrar", "whatsapp"].includes(x.accion) && h("button.lazo", {onclick: ocupado(async () => { await pedir("deshacer", {id: x.id}); avisar("Listo, quedó como antes", "bien"); await luego(); })}, x.accion === "borrar" ? "Recuperar" : "Deshacer este cambio"));
}
async function pintarHistorial() {
  const d = await pedir("historial?desde=" + E.desde);
  if (E.vista !== "historial") return;
  const ver = n => hacer(() => { E.desde += n; return pintarHistorial(); });
  llenar($("main"), h("h2", {}, "Todo lo que se ha cambiado"), d.filas.length ? h("div", {}, d.filas.map(x => lineaHistorial(x, pintarHistorial))) : h("div.vacio", {}, "Todavía no hay cambios"),
    h("div.pie", {}, E.desde > 0 && h("button.b.chico", {onclick: ver(-100)}, "◀ Más nuevos"), d.filas.length === 100 && h("button.b.chico", {onclick: ver(100)}, "Más antiguos ▶")));
}

// -------------------------------------------------------------- guías PDF
const DIAS = {0: "Solo las facturas sin guía", 15: "Revisar todo: últimos 15 días", 45: "Revisar todo: últimos 45 días", 180: "Revisar todo: 6 meses", 400: "Revisar todo: un año"};
async function pintarGuias(cotejarYa) {
  if (E.cotejar) { cotejarYa = true; E.cotejar = 0; }        // recién llegaron facturas de OneView
  const d = await pedir("guias"), m = $("main");
  if (E.vista !== "guias") return;
  if (!d.carpeta) return elegirCarpeta(m);
  const dias = h("select.campo", {"aria-label": "Cuánto revisar"}, Object.entries(DIAS).map(([k, t]) => h("option", {value: k, selected: +k === (d.resultado?.dias ?? 0)}, t)));
  const cotejar = async () => { await pedir("guias/cotejar", {dias: +dias.value}); await seguirGuias(); };
  const x = d.resultado;
  E.porRevisar = x ? x.poner.length + x.distintas.length : 0; pintarRevisar();
  llenar(m, h("h2", {}, "Guías PDF"), E.yo.jefe && h("label", {style: "display:block;font-weight:700;margin-bottom:12px"}, h("input", {type: "checkbox", checked: d.auto, style: "width:22px;height:22px;vertical-align:middle;margin-right:8px", onchange: hacer(async e => { await pedir("guias/auto", {si: e.target.checked}); avisar("Guardado", "bien"); })}), "Registrar solas las guías seguras (revisa la carpeta cada 2 minutos)"), h("div.fila", {}, dias, !E.yo.solo_ver && h("button.b.oro", {onclick: ocupado(cotejar)}, "Cotejar ahora"), E.yo.jefe && h("button.b.chico", {onclick: () => elegirCarpeta(m)}, "Cambiar carpeta")),
    h("div", {}, "Carpeta: ", h("b", {style: "overflow-wrap:anywhere"}, d.carpeta)), d.estado === "error" && h("div.aviso-caja.rojo", {}, d.error), x && resultadoGuias(x), d.solas.length > 0 && [h("h3", {}, "Registradas solas"), h("div", {style: "margin-bottom:8px"}, "Si una está mal, se deshace en Historial y no se vuelve a poner sola."), h("div.caja", {style: "min-height:0;max-height:420px"}, h("table", {}, h("thead", {}, h("tr", {}, ["Cuándo", "Factura", "Guía"].map(c => h("th", {}, c)))), h("tbody", {}, d.solas.map(s => h("tr", {}, h("td", {style: "white-space:nowrap"}, fecha(s.cuando) + " " + s.cuando.slice(11, 16)), h("td", {}, h("b", {}, s.nombre || "")), h("td", {}, h("b", {}, s.guia)))))))]);
  if (d.estado === "trabajando") await seguirGuias();
  else if (cotejarYa === true) await cotejar();
}
function pintarRevisar() {
  const pon = (v, n, ojo) => { const a = document.querySelector(`.lado a[data-v="${v}"] .cuenta`); if (a) { a.textContent = n ? NUM.format(n) : ""; a.classList.toggle("ojo", !!(ojo && n)); } };
  pon("facturas", E.estado?.facturas); pon("llenar", E.porLlenar, 1); pon("imprimir", E.porImprimir, 1); pon("guias", E.porRevisar, 1); pintarEstado();
}
async function seguirGuias() {
  const t = h("b", {}, "Leyendo las guías…"), p = h("i", {style: "width:2%"});
  llenar($("main"), h("div.paso", {}, h("h2", {}, "Cotejando guías"), t, h("div.progreso", {}, p), h("div", {}, "La primera vez tarda más. Los PDF solo se leen, no se modifican.")));
  while (E.vista === "guias") {
    await new Promise(r => setTimeout(r, 500));
    const d = await pedir("guias");
    if (d.estado !== "trabajando") return pintarGuias();
    if (d.total) { t.textContent = `Guía ${d.hechas} de ${d.total}`; p.style.width = 100 * d.hechas / d.total + "%"; }
  }
}
function resultadoGuias(x) {
  const puede = !E.yo.solo_ver, marcas = new Map(x.poner.map(i => [i, !i.ojo]));
  const factura = i => [h("span.sec", {}, i.secuencial), h("b.nom", {}, i.cliente || "")];
  const tabla = (cab, filas) => h("div.caja", {style: "min-height:0;max-height:420px"}, h("table", {}, h("thead", {}, h("tr", {}, cab.map(c => h("th", {}, c)))), h("tbody", {}, filas)));
  const ver = i => i.tabla === "online" ? "" : h("button.b.chico", {onclick: () => abrirLinea(i.id)}, "Abrir factura");
  const parte = (t, ayuda, l, cuerpo) => l.length > 0 && [h("h3", {}, `${t}: ${l.length}`), h("div", {style: "margin-bottom:8px"}, ayuda), cuerpo()];
  return [h("div.datos", {style: "margin:16px 0;max-width:900px"}, [["PDF en la carpeta", x.archivos], ["PDF leídos", x.pdf], ["Listas para poner", x.poner.length], ["No se pudo leer el número", x.ilegibles.length], ...(x.dias ? [["Ya coinciden", x.coinciden], ["Guía distinta", x.distintas.length]] : [["Sin guía y sin PDF", x.no_hay.length]])].map(([a, b]) => h("div", {}, h("span", {}, a), h("b", {}, b)))),
    !x.poner.length && !x.distintas.length && !x.ilegibles.length && !x.sin_pdf.length && !x.sin_factura.length && !x.no_hay.length && !x.pesos.length && h("div.aviso-caja.verde", {}, "Todo coincide."),
    parte("Listas para poner", "Hay un PDF con lo que les falta: guía, peso o bultos. Lo que ya escribiste no se cambia. Desmarca la que no quieras.", x.poner, () => [tabla(["", "Factura", "Guía", "Peso", "Bultos", "Fecha", "Archivo"], x.poner.map(i => h("tr", {}, h("td", {}, h("input", {type: "checkbox", checked: !i.ojo, disabled: !puede, style: "width:24px;height:24px", "aria-label": "Poner " + i.guia, onchange: e => marcas.set(i, e.target.checked)})), h("td", {}, factura(i), i.juntas && h("span", {style: "display:block;font-weight:700"}, `Una guía para ${i.juntas} facturas`), i.ojo && h("span.avi", {}, "Revisa: " + i.ojo)), h("td", {style: "white-space:nowrap"}, h("b", {}, i.guia)), h("td", {style: "white-space:nowrap"}, i.peso ? num(i.peso) + " kg" : ""), h("td", {}, i.bultos || ""), h("td", {style: "white-space:nowrap"}, fecha(i.fecha)), h("td", {}, i.archivo)))),
      puede && h("p", {}, h("button.b.oro", {onclick: ocupado(async () => {
        const l = x.poner.filter(i => marcas.get(i)); if (!l.length) throw Object.assign(new Error("No hay ninguna marcada"), {codigo: 400});
        const r = await pedir("guias/poner", {guias: l}); avisar(`${r.hechas} facturas completadas` + (r.saltadas.length ? `. ${r.saltadas.length} ya tenían otra guía y no se tocaron` : ""), "bien"); await pintarGuias(true);
      })}, "Poner las marcadas"))]),
    parte("La guía del PDF es distinta", "El programa tiene otro número y el del PDF no está en ninguna factura. Abre la factura para corregirla o agregar otra guía.", x.distintas, () => tabla(["Factura", "En el programa", "En el PDF", "Archivo", ""], x.distintas.map(i => h("tr", {}, h("td", {}, factura(i)), h("td", {}, h("b", {}, i.tiene.join(", "))), h("td", {style: "white-space:nowrap"}, h("b", {}, i.guia)), h("td", {}, i.archivo), h("td", {}, ver(i)))))),
    parte("No se pudo leer el número", "Abre el PDF y escribe la guía a mano.", x.ilegibles, () => tabla(["Factura", "Archivo", "Qué pasó", ""], x.ilegibles.map(i => h("tr", {}, h("td", {}, factura(i)), h("td", {}, i.archivo), h("td", {}, i.otro || i.guias.join(", ") || "Ninguno"), h("td", {}, i.tabla === "online" ? "" : h("button.b.chico", {onclick: () => { E.rep = {filtro: "todas", texto: i.secuencial, transporte: "", de: "", a: ""}; ir("reporte"); }}, "Buscar factura")))))),
    parte("Guía sin PDF en la carpeta", "El programa tiene la guía, pero no encontré su PDF.", x.sin_pdf, () => tabla(["Factura", "Guía", ""], x.sin_pdf.map(i => h("tr", {}, h("td", {}, factura(i)), h("td", {style: "white-space:nowrap"}, h("b", {}, i.guia)), h("td", {}, ver(i)))))),
    parte("Peso muy distinto", "Tu peso no se cambió. Revisa cuál es el correcto.", x.pesos, () => tabla(["Factura", "Guía", "Tú escribiste", "El PDF dice", ""], x.pesos.map(i => h("tr", {}, h("td", {}, factura(i)), h("td", {}, i.guia), h("td", {}, h("b", {}, num(i.tuyo) + " kg")), h("td", {}, h("b", {}, num(i.peso) + " kg")), h("td", {}, ver(i)))))),
    parte("Sin guía y sin PDF en la carpeta", "No hay ningún archivo con el número de estas facturas. Puede que se entregaran sin guía, que el PDF esté en la carpeta de otro año o que tenga otro nombre.", x.no_hay, () => tabla(["Factura", "Fecha", "Observaciones", ""], x.no_hay.slice(0, 300).map(i => h("tr", {}, h("td", {}, factura(i)), h("td", {style: "white-space:nowrap"}, fecha(i.fecha)), h("td", {}, i.nota), h("td", {}, ver(i)))))),
    parte("PDF sin factura", "No encontré a qué factura pertenecen por el nombre del archivo.", x.sin_factura, () => tabla(["Archivo"], x.sin_factura.map(i => h("tr", {}, h("td", {}, i.archivo))))),
    x.egresos > 0 && h("p", {}, `${x.egresos} archivos empiezan con EGR y no se revisaron.`)];
}
function elegirCarpeta(m) {
  if (!E.yo.jefe) return llenar(m, h("div.vacio", {}, "La carpeta de las guías se elige en la computadora principal."));
  const usar = c => ocupado(async () => { await pedir("guias/carpeta", {carpeta: c()}); await pintarGuias(true); }), l = h("div", {}, "Buscando en tu OneDrive…"), i = h("input.campo", {style: "flex:1 1 420px", "aria-label": "Carpeta"});
  llenar(m, h("div.paso", {}, h("h2", {}, "¿En qué carpeta están las guías PDF?"), h("p", {}, "Elige la carpeta principal; también se revisan las que tenga adentro."), l, h("details", {}, h("summary", {style: "font-weight:700;padding:8px 0"}, "Está en otro lugar"), h("div.fila", {}, i, h("button.b", {onclick: usar(() => i.value)}, "Usar")))));
  pedir("guias/buscar").then(d => llenar(l, d.carpetas.length ? d.carpetas.map(c => h("div.lugar", {}, h("div", {}, c), h("button.b.chico.oro", {onclick: usar(() => c)}, "Usar esta"))) : "No la encontré sola. Escribe abajo dónde está.")).catch(fallo);
}

// --------------------------------------------------------------- OneView
const ONEVIEW_WEB = "http://oneview.lavictoria.ec:8080/OneView/";
function favorito() {
  const codigo = function (O) {
    var F = [], ver = function (d) {
      d.querySelectorAll("tr").forEach(function (r) {
        var c = [].slice.call(r.cells);
        if (c.length > 3 && !r.querySelector("tr")) F.push(c.map(function (x) { var i = x.querySelector("input:not([type=hidden]):not([type=checkbox]),select"); return ((x.innerText || "").trim() || (i && i.value) || "").slice(0, 300); }));
      });
      d.querySelectorAll("iframe,frame").forEach(function (f) { try { ver(f.contentDocument); } catch (e) { } });
    };
    ver(document);
    if (!F.some(function (f) { return f.some(function (x) { return /^[A-Z]{2,4}-\d{3}-\d{3}/.test(x); }); })) { alert("JAT: aquí no veo facturas. Abre primero la lista de facturas de OneView."); return; }
    if (window.__jatNav) { window.__jatNav(F); return; }
    var w = window.open(O + "/#oneview", "_blank");
    if (!w) { alert("JAT: el navegador bloqueó la ventana. Permite las ventanas emergentes de OneView."); return; }
    addEventListener("message", function m(e) { if (e.source === w && e.data === "jat-listo") { w.postMessage({jat: F}, O); removeEventListener("message", m); } });
  };
  return "javascript:(" + codigo.toString().replace(/\s*\n\s*/g, "") + ")(" + JSON.stringify(location.origin) + ")";
}
// -------------------------------------------------------------- WhatsApp
// Lee el chat que la persona tiene abierto: lo que seleccionó, o los últimos mensajes a la vista. No escribe ni envía nada.
function lectorWhatsApp() {
  const leer = function () {
    var todos = [].slice.call(document.querySelectorAll("[data-pre-plain-text]")), s = getSelection();
    var marcados = s && !s.isCollapsed ? todos.filter(function (n) { return s.containsNode(n, true); }) : [];
    if (!todos.length) { alert("Primero abre el chat donde te mandaron las facturas."); return null; }
    return (marcados.length ? marcados : todos.slice(-80)).map(function (n) {
      var m = /^\s*\[([^\]]+)\]\s*([\s\S]*?):?\s*$/.exec(n.getAttribute("data-pre-plain-text")) || [];
      var q = n.querySelector(".quoted-mention"), t = [].slice.call(n.querySelectorAll(".selectable-text")).filter(function (x) { return !x.parentElement.closest(".selectable-text") && !x.classList.contains("quoted-mention") && !x.closest(".quoted-mention") && !x.querySelector(".quoted-mention"); });
      return {cuando: m[1] || "", quien: m[2] || "", cita: q ? q.innerText : "", texto: t.length ? t[t.length - 1].innerText : q ? n.innerText.replace(q.innerText, "") : n.innerText};
    }).filter(function (x) { return x.texto.trim(); });
  };
  return "(" + leer + ")()";
}
const WHATSAPP_WEB = "https://web.whatsapp.com/";
window.jatMensajes = hacer(async mensajes => {
  if (!E.yo) throw Object.assign(new Error("Primero entra con tu nombre y clave, y vuelve a tocar JAT WhatsApp"), {red: 1});
  if (E.yo.solo_ver) throw Object.assign(new Error("Tu usuario es solo para ver"), {red: 1});
  if (E.buscaWA) {                                  // se pidió desde el formulario: se vuelve a la misma factura
    const n = (await pedir("mensajes/leer", {mensajes})).notas; E.llenar.id = E.buscaWA; E.buscaWA = null;
    avisar(n ? (n === 1 ? "1 nota nueva" : n + " notas nuevas") : "En ese chat no hay notas nuevas de facturas", n ? "bien" : ""); return E.vista === "llenar" ? pintarLlenar() : ir("llenar");
  }
  E.msj = {mensajes}; ir("whatsapp");
});
const DATO = {observaciones: "Observaciones", direccion: "Dirección", ciudad: "Ciudad", bultos: "Bultos", peso: "Peso (kg)"};
async function pintarWhatsApp() {
  if (E.yo.solo_ver) return ir("reporte");
  if (E.msj) return revisarMensajes();
  const t = h("textarea.campo", {style: "width:100%;min-height:150px", placeholder: "Pega aquí los mensajes", "aria-label": "Mensajes de WhatsApp"});
  llenar($("main"), h("h2", {}, "Leer pedidos de WhatsApp"),
    h("div.aviso-caja", {style: "max-width:940px;margin:0 0 16px"}, "Busca en los mensajes el número de factura y qué hacer con ella: dirección, ciudad, bultos, peso, solo factura. Tú revisas antes de guardar."),
    EN_NAVEGADOR && h("div.paso", {}, h("h3", {style: "margin-top:0"}, "Con el botón JAT (recomendado)"),
      h("ol", {}, h("li", {}, "Abre el chat en la pestaña WhatsApp."), h("li", {}, "Toca el botón amarillo ", h("b", {}, "JAT WhatsApp"), ", arriba. Lee los últimos mensajes del chat."), h("li", {}, "Si solo quieres algunos, márcalos antes con el ratón.")),
      h("p", {}, h("button.b.oro", {onclick: () => window.open(WHATSAPP_WEB, "_blank")}, "Abrir WhatsApp"))),
    h("div.paso", {}, h("h3", {style: "margin-top:0"}, "Copiando y pegando"), h("div", {}, "Sirve también con el programa WhatsApp de la computadora."), t,
      h("p", {}, h("button.b.lleno", {onclick: ocupado(() => { if (!t.value.trim()) throw Object.assign(new Error("Primero pega los mensajes"), {red: 1}); E.msj = {texto: t.value}; return revisarMensajes(); })}, "Leer"))));
}
async function revisarMensajes(guardado) {
  const d = await pedir("mensajes/leer", E.msj), lista = [];
  if (E.vista !== "whatsapp") return;
  const boton = h("button.b.oro", {style: "font-size:1.15rem", onclick: ocupado(async () => {
    const c = lista.filter(x => x.si.checked).map(x => ({id: x.f.id, tabla: x.f.tabla, secuencial: x.f.secuencial, campo: x.c.campo, antes: x.c.antes, valor: x.v.value}));
    const r = await pedir("mensajes/guardar", {cambios: c});
    r.mal.forEach(x => avisar(`${x.secuencial.slice(-5)} ${DATO[x.campo]}: ${x.error}`, "mal"));
    if (r.guardados) avisar(r.guardados === 1 ? "1 dato guardado" : r.guardados + " datos guardados", "bien");
    await revisarMensajes(r.guardados);
  })});
  const contar = () => { const n = lista.filter(x => x.si.checked).length; boton.textContent = n ? `Guardar lo marcado (${n})` : "Marca lo que quieres guardar"; boton.disabled = !n; };
  const cambio = (f, c) => {
    const si = h("input", {type: "checkbox", checked: c.marcar, "aria-label": "Guardar " + DATO[c.campo], onchange: contar}), largo = c.campo === "direccion" || c.campo === "observaciones";
    const v = h(largo ? "textarea.campo" : "input.campo", {value: c.valor, rows: largo ? 2 : null, "aria-label": DATO[c.campo] + " " + f.secuencial.slice(-5), oninput: () => { si.checked = true; contar(); }});
    lista.push({f, c, si, v});
    return h("div.msj-dato", {}, h("label", {}, si, h("b", {}, DATO[c.campo])), h("div", {}, v, c.habia && h("div", {}, "Ahora dice: ", h("b", {}, c.habia))));
  };
  const factura = f => h("div.msj-fac", {}, h("div", {}, f.tabla === "despachos" ? h("button.lazo", {onclick: () => abrirLinea(f.id)}, f.secuencial) : h("b", {}, f.secuencial + " (venta online)"), " ", h("b", {}, f.cliente)),
    f.ojo.map(x => h("span.avi", {}, x)), f.cambios.length ? f.cambios.map(c => cambio(f, c)) : h("div", {}, f.ojo.length ? "" : "Nada que poner: ya está igual o el mensaje no dice qué hacer."));
  const suelto = m => {                // dice qué hacer, pero no de qué factura
    const n = h("input.campo", {inputMode: "numeric", placeholder: "Número", "aria-label": "Número de factura", style: "width:150px"});
    return h("form.fila", {style: "margin:10px 0 0", onsubmit: hacer(async e => { e.preventDefault(); if (!/^\d{3,9}$/.test(n.value.trim())) return avisar("Escribe el número de la factura", "mal");
      E.msj = {mensajes: d.mensajes.slice().reverse().map(x => x.texto === m.texto && x.quien === m.quien ? {...x, texto: "factura " + n.value.trim() + "\n" + x.texto} : x)}; await revisarMensajes(); })},
      h("b", {}, "No dice de qué factura es:"), n, h("button.b", {}, "Buscar"));
  };
  llenar($("main"), h("h2", {}, "Pedidos de WhatsApp"),
    h("div.fila.msj-barra", {}, boton, h("button.b", {onclick: () => { E.msj = null; pintarWhatsApp(); }}, "Leer otros"), h("button.b", {onclick: () => ir("reporte")}, "Ir al Reporte")),
    guardado > 0 && h("div.aviso-caja.verde", {style: "margin:0 0 14px;max-width:1000px"}, "Guardado en el Reporte. Si algo quedó mal, en Historial se deshace."),
    h("p", {}, `${d.leidos} mensajes leídos. ` + (d.iguales ? `${d.iguales} ya estaban en el Reporte. ` : "") + (d.mensajes.length ? "" : d.iguales ? "No queda nada pendiente." : "Ninguno nombra una factura que esté en el Reporte. Si es nueva, primero tráela de OneView.")),
    d.mensajes.map(m => h("div.msj", {}, (m.quien || m.cuando) && h("div", {}, h("b", {}, m.quien), " ", m.cuando), h("div.msj-texto", {}, m.texto),
      m.no_estan.length > 0 && h("span.avi", {}, "No está en el Reporte: " + m.no_estan.join(", ") + ". Tráela primero de OneView."), m.facturas.map(factura), !m.facturas.length && !m.no_estan.length && suelto(m))));
  contar();
}
// El Navegador JAT entrega aquí las filas que leyó en OneView.
// La llama el Navegador JAT cada 5 minutos. Solo avisa si llegó algo nuevo.
window.jatVigia = async (info, filas) => {
  if (!E.yo || E.yo.solo_ver) return;
  try {
    const r = await pedir("oneview/vigia", {...info, filas: filas || null});
    if (r.nuevas.length) { E.porImprimir = r.imprimir; avisar(`${r.nuevas.length === 1 ? "Llegó 1 factura nueva" : "Llegaron " + r.nuevas.length + " facturas nuevas"} de OneView (${r.nuevas.map(cortoSec).join(", ")}).\nPor imprimir: ${r.imprimir}`, "bien"); }
    if (E.vista === "facturas" || E.vista === "reporte" || E.vista === "imprimir" || E.vista === "pendientes" && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) await recargar();
  } catch (e) { if (!e.red) fallo(e); }
};
window.jatRegistrar = hacer(async filas => {
  const no = t => { throw Object.assign(new Error(t), {codigo: 400}); };
  if (!E.yo) no("Primero entra con tu nombre y clave, y vuelve a tocar JAT Facturas");
  if (E.yo.solo_ver) no("Tu usuario es solo para ver");
  await registrar({filas});
});
async function pintarOneView() {
  if (E.yo.solo_ver) return ir("reporte");
  const m = $("main");
  if (E.recibido) { const x = E.recibido; E.recibido = null; return registrar(x); }
  const t = h("textarea.campo", {style: "width:100%;min-height:130px", placeholder: "Pega aquí la tabla copiada de OneView o de Excel", "aria-label": "Tabla de OneView",
    onpaste: e => {          // la tabla copiada trae sus columnas exactas: se usan esas y no el texto plano
      const html = e.clipboardData?.getData("text/html"); if (!html) return;
      const filas = [...new DOMParser().parseFromString(html, "text/html").querySelectorAll("tr")].filter(r => !r.querySelector("tr")).map(r => [...r.cells].map(c => c.textContent.replace(/\s+/g, " ").trim()));
      if (filas.some(f => f.length > 3)) { e.preventDefault(); t.value = filas.map(f => f.join("\t")).join("\n"); }
    }});
  llenar(m, h("h2", {}, "Traer facturas de OneView"),
    EN_NAVEGADOR ? h("div.paso", {}, h("h3", {style: "margin-top:0"}, "Con el botón JAT (recomendado)"),
      h("ol", {}, h("li", {}, "Abre en OneView la lista de facturas, como todos los días."), h("li", {}, "Toca el botón amarillo ", h("b", {}, "JAT Facturas"), ", arriba."), h("li", {}, "Listo: se registran solas en Tabla facturas y te avisa si hay saltos.")),
      h("p", {}, h("button.b.oro", {onclick: () => window.open(ONEVIEW_WEB, "_blank")}, "Abrir OneView")),
      h("div", {}, "Lee las facturas que se ven en la página. Si la lista tiene varias páginas, repite en cada una: no se duplica nada."))
    : h("div.paso", {}, h("h3", {style: "margin-top:0"}, "Con el botón JAT (recomendado)"), h("div", {}, "Solo la primera vez: arrastra este botón a la barra de favoritos de tu navegador. Si no ves la barra, presiona Ctrl + Shift + B."),
      h("p", {}, h("a.favorito", {href: favorito(), onclick: e => { e.preventDefault(); avisar("No lo toques aquí: arrástralo a la barra de favoritos"); }}, "JAT Facturas")),
      h("ol", {}, h("li", {}, "Abre en OneView la lista de facturas, como todos los días."), h("li", {}, "Toca ", h("b", {}, "JAT Facturas"), " en la barra de favoritos."), h("li", {}, "Listo: se registran solas en Tabla facturas y te avisa si hay saltos.")),
      h("div", {}, "Lee las facturas que se ven en la página. Si la lista tiene varias páginas, repite en cada una: no se duplica nada.")),
    h("div.paso", {}, h("h3", {style: "margin-top:0"}, "Con las facturas en PDF"), h("div", {}, "Elige una o varias facturas PDF (botón Ride de OneView). Se guardan el RUC, la dirección y el correo del cliente."), subirFacturas()),
    h("div.paso", {}, h("h3", {style: "margin-top:0"}, "Copiando y pegando"), t, h("p", {}, h("button.b.lleno", {onclick: ocupado(() => { if (!t.value.trim()) throw Object.assign(new Error("Primero pega la tabla"), {red: 1}); return registrar({texto: t.value}); })}, "Registrar"))));
}
const base64 = f => new Promise((ok, mal) => { const l = new FileReader(); l.onload = () => ok(l.result.split(",")[1] || ""); l.onerror = () => mal(new Error("No se pudo leer " + f.name)); l.readAsDataURL(f); });
function subirFacturas() {
  const r = h("div"), i = h("input", {type: "file", accept: ".pdf", multiple: true, hidden: true, onchange: hacer(async () => {
    const c = {guardada: [], igual: [], sin_factura: [], no_es: []}, l = [...i.files];
    for (const [n, f] of l.entries()) { llenar(r, h("b", {}, `Leyendo ${n + 1} de ${l.length}…`)); const d = await pedir("factura/pdf", {pdf: await base64(f)}); c[d.estado].push(d.numero || f.name); }
    i.value = "";
    llenar(r, h("div.aviso-caja.verde", {}, `${c.guardada.length} con datos nuevos, ${c.igual.length} ya estaban completas`), c.sin_factura.length > 0 && h("div.aviso-caja", {}, "Primero trae estas facturas, porque no están en el programa: " + c.sin_factura.join(", ")), c.no_es.length > 0 && h("div.aviso-caja.rojo", {}, "No son facturas o son una foto: " + c.no_es.join(", ")));
  })});
  return h("div", {}, h("p", {}, h("button.b.lleno", {onclick: () => i.click()}, "Elegir facturas PDF")), i, r);
}
async function revisarOneView(cuerpo) {
  const d = await pedir("oneview/comparar", cuerpo), n = d.nuevas.length + d.online.length + d.cambiadas.length + d.clientes.length, m = $("main");
  const tabla = (t, l) => l.length > 0 && [h("h3", {}, `${t}: ${l.length}`), h("div.caja", {style: "min-height:0;max-height:340px"}, h("table", {}, h("thead", {}, h("tr", {}, ["Factura", "Fecha", "Cliente", "Agente", "Total"].map(x => h("th", {}, x)))),
    h("tbody", {}, l.map(f => h("tr", {}, h("td", {}, h("span.sec", {}, f.secuencial)), h("td", {}, fecha(f.fecha)), h("td", {}, h("b", {}, f.cliente)), h("td", {}, f.agente || ""), h("td.n", {}, dinero(f.total)))))))];
  const nombre = Object.fromEntries(E.info.factura.map(c => [c.id, c.titulo]));
  llenar(m, h("h2", {}, n ? "Revisa y guarda" : d.muestra ? "No se pudieron leer las facturas" : "No hay nada nuevo"),
    !n && d.iguales > 0 && h("div.aviso-caja.verde", {}, `Las ${d.iguales} facturas de esa página ya estaban guardadas.`),
    d.muestra && [h("div.aviso-caja.rojo", {}, d.muestra.total ? "Llegaron datos, pero no encontré números de factura. No se guardó nada." : "No llegó nada. Abre la lista de facturas de OneView y vuelve a intentar."),
      d.muestra.total > 0 && [h("p", {}, `Esto fue lo que llegó (${d.muestra.total} filas). Mándale una captura de esta pantalla a Claude:`), d.muestra.filas.map(f => h("div.his", {}, f.join(" | ")))]],
    d.faltan.length > 0 && h("div.aviso-caja", {}, "Faltan facturas en medio. Puede que estén en otra página de OneView:\n" + d.faltan.join("\n")),
    d.incompletas > 0 && h("div.aviso-caja.rojo", {}, `${d.incompletas} filas llegaron sin cliente o sin fecha y no se van a guardar. Revisa que la lista de OneView muestre esas columnas.`),
    tabla("Facturas nuevas", d.nuevas), tabla("Van a Ventas online", d.online),
    d.cambiadas.length > 0 && [h("h3", {}, "Cambiaron en OneView: " + d.cambiadas.length), d.cambiadas.slice(0, 100).map(c => h("div.his", {}, h("b", {}, c.secuencial + " · " + (c.cliente || "")), Object.entries(c.cambios).map(([k, [a, b]]) => h("div", {}, `${nombre[k]}: de `, h("b", {}, a ?? "vacío"), " a ", h("b", {}, b)))))],
    d.clientes.length > 0 && [h("h3", {}, "Clientes que se completan con su RUC: " + d.clientes.length), h("details", {}, h("summary", {style: "font-weight:700;padding:6px 0"}, "Ver la lista"), d.clientes.map(([n, c]) => h("div.his", {}, h("b", {}, n), " · " + c)))],
    d.otras.length > 0 && h("p", {}, "No son facturas y no se guardan: " + d.otras.slice(0, 10).join(", ")),
    h("div.fila", {style: "margin-top:20px"}, n > 0 && h("button.b.oro", {onclick: ocupado(async () => { const r = await pedir("oneview/guardar", cuerpo); E.info.vacio = false; E.recien = r; E.nuevas = new Set(r.ids); ir("facturas"); })}, "Guardar"),
      h("button.b", {onclick: hacer(pintarOneView)}, n ? "No guardar" : "Volver")));
}
addEventListener("message", hacer(async e => {
  if (!e.data || !Array.isArray(e.data.jat) || e.source !== window.opener || E.llego) return;
  E.llego = 1; E.recibido = {filas: e.data.jat};
  if (E.yo && E.vista === "oneview") await pintarOneView();
}));
if (location.hash === "#oneview" && window.opener) { const t = setInterval(() => { if (E.llego) clearInterval(t); else try { window.opener.postMessage("jat-listo", "*"); } catch { clearInterval(t); } }, 400); setTimeout(() => clearInterval(t), 60000); }

// ----------------------------------------------------------- Excel, ajustes
async function seguirTarea(titulo, empezar) {
  const m = $("main"), t = h("b", {}, "Empezando…"), p = h("i", {style: "width:1%"});
  llenar(m, h("div.paso", {}, h("h2", {}, titulo), t, h("div.progreso", {}, p), h("div", {}, "Tarda más o menos un minuto. No cierres el programa.")));
  try { await empezar(); } catch (e) { await mostrar(); throw e; }
  for (;;) {
    await new Promise(r => setTimeout(r, 700));
    const d = await pedir("tarea");
    if (d.estado === "trabajando") { t.textContent = d.texto; p.style.width = d.avance + "%"; continue; }
    if (d.estado === "error") { await mostrar(); throw Object.assign(new Error(d.error), {codigo: 400}); }
    const r = d.resultado, c = r.cuenta;
    E.info = await pedir("yo");
    llenar(m, h("div.paso", {}, h("h2", {}, "Tu Excel ya está en el programa"), h("div.datos", {}, [["Facturas", c.facturas], ...Object.entries(E.info.secciones).map(([k, s]) => [s.titulo, c[k]])].map(([a, b]) => h("div", {}, h("span", {}, a), h("b", {}, NUM.format(b))))),
      r.total_raros > 0 && [h("h3", {}, `Datos que estaban en la columna equivocada: ${r.total_raros}`), h("div", {}, "No se perdieron. Están en la ficha de cada uno, en “Datos sin ubicar”."), h("details", {}, h("summary", {style: "font-weight:700;padding:8px 0"}, "Ver la lista"), r.raros.map(x => h("div.his", {}, x)))],
      h("p", {}, h("button.b.oro", {onclick: () => ir("reporte")}, "Ver el reporte"))));
    return;
  }
}
function traerExcel(boton) {
  const i = h("input", {type: "file", accept: ".xlsx", hidden: true, onchange: hacer(async () => {
    if (!i.files[0]) return;
    if (!E.info.vacio && !confirm("Esto REEMPLAZA todo lo que hay en el programa por lo que dice el Excel.\n\nAntes se guarda un respaldo. ¿Continuar?")) { i.value = ""; return; }
    await seguirTarea("Trayendo tu Excel", () => pedir("excel/importar", i.files[0], true));
  })});
  return [h("button.b" + (boton || ""), {onclick: () => i.click()}, "Elegir mi Excel"), i];
}
function pintarVacio() {
  llenar($("main"), h("div.paso", {}, h("h2", {}, "Empieza trayendo tu Excel"), E.yo.jefe ? [h("div", {}, "Elige tu archivo REPORTE DE FACTURACION. El programa copia las facturas, guías, clientes, series, ventas online y servicio técnico. Tu archivo no se modifica."), h("p", {}, traerExcel(".oro"))] : h("div", {}, "Jorge todavía no ha cargado los datos.")));
}
function enLinea(v) {
  const mandar = (ruta, c, t) => ocupado(async () => { await pedir("linea/" + ruta, c); avisar(t, "bien"); await pintarAjustes(); });
  const conectar = ruta => hacer(async () => {
    if (!ruta) throw Object.assign(new Error("Escribe o elige el archivo"), {codigo: 400});
    if (!confirm("El programa tomará todo lo que hay en ese Excel y desde hoy irán juntos.\n\nAntes se guarda una copia completa de tu Excel original. ¿Conectar?")) return;
    await seguirTarea("Conectando tu Excel", () => pedir("linea/conectar", {ruta}));
  });
  if (v.ruta) return h("div.paso", {}, h("h2", {}, "Excel en línea conectado"), h("b", {style: "overflow-wrap:anywhere"}, v.ruta),
    h("p", {}, "Lo que se escribe en el programa pasa al Excel, y lo que se escribe en el Excel pasa al programa. El enlace es el mismo de siempre."),
    v.alto ? [h("div.aviso-caja.rojo", {}, "Detenido para proteger tus datos.\n" + v.alto), h("div.fila", {style: "margin-top:10px"},
      h("button.b.oro", {onclick: mandar("resolver", {usar_excel: false}, "Listo, quedó lo del programa")}, "Dejar lo del programa"),
      h("button.b", {onclick: ev => { if (confirm("Los datos borrados o cambiados en el Excel también cambiarán en el programa. Antes se guarda un respaldo. ¿Continuar?")) mandar("resolver", {usar_excel: true}, "Listo, quedó lo del Excel")(ev); }}, "Aceptar lo del Excel"))]
    : v.error ? h("div.aviso-caja.rojo", {}, v.error) : v.espera && h("div.aviso-caja", {}, v.espera),
    v.cuando > 0 && h("p", {}, "Última vez que quedaron iguales: ", h("b", {}, new Date(v.cuando * 1000).toLocaleString("es-EC", {dateStyle: "long", timeStyle: "short"}))),
    h("div.fila", {}, !v.alto && h("button.b.lleno", {onclick: mandar("ya", {}, "Programa y Excel al día")}, "Igualar ahora"),
      h("button.b", {onclick: ev => { if (confirm("¿Desconectar? El Excel se queda como está y ya no se actualizará.")) mandar("desconectar", {}, "Desconectado")(ev); }}, "Desconectar")));
  if (!v.onedrive.length) return h("div.paso", {}, h("h2", {}, "Excel en línea"), h("div", {}, "No encontré OneDrive en esta computadora. Abre OneDrive, entra con tu cuenta y vuelve a encender Reporte JAT."));
  const c = h("input.campo", {style: "flex:1 1 420px", "aria-label": "Ruta del Excel"}), l = h("div", {}, "Buscando tu Excel en OneDrive…");
  pedir("linea/buscar").then(d => llenar(l, d.archivos.length ? d.archivos.map(x => h("div.lugar", {}, h("div", {}, x), h("button.b.chico.oro", {onclick: conectar(x)}, "Conectar este"))) : "No lo encontré solo. Escribe abajo dónde está.")).catch(fallo);
  return h("div.paso", {}, h("h2", {}, "Excel en línea"), h("p", {}, "Conecta el Excel que ya compartes por OneDrive. El enlace no cambia y los dos se mantienen iguales."), l,
    h("details", {}, h("summary", {style: "font-weight:700;padding:8px 0"}, "Está en otro lugar"), h("div.fila", {}, c, h("button.b", {onclick: () => conectar(c.value)()}, "Conectar"))));
}
async function pintarAjustes() {
  const a = await pedir("ajustes"), n = h("input.campo", {value: a.mi_nombre}), u = h("input.campo", {required: true, autocomplete: "off"}), c = h("input.campo", {required: true, minLength: 4, autocomplete: "new-password"}), s = h("input", {type: "checkbox", style: "width:22px;height:22px;vertical-align:middle"});
  if (E.vista !== "ajustes") return;
  llenar($("main"), 
    h("div.paso", {}, h("h2", {}, "Compañeros"), h("div", {}, "Entran desde su computadora, en la misma red, a esta dirección:"), h("p", {}, h("b", {style: "font-size:1.4rem;color:var(--azul2);user-select:all"}, a.direccion)),
      a.usuarios.map(x => h("div.lugar", {}, h("div", {}, x.nombre + (x.solo_ver ? " (solo ver)" : " (puede llenar)")), h("button.b.chico.rojo", {onclick: ocupado(async () => { if (confirm(`¿Quitar a ${x.nombre}? Ya no podrá entrar.`)) { await pedir("usuario/quitar", {id: x.id}); await pintarAjustes(); } })}, "Quitar"))),
      h("form.fila", {onsubmit: hacer(async e => { e.preventDefault(); await pedir("usuario", {nombre: u.value, clave: c.value, solo_ver: s.checked}); avisar("Guardado. Dale su nombre y su clave", "bien"); await pintarAjustes(); })}, h("label", {}, "Nombre ", u), h("label", {}, "Clave ", c), h("label", {}, s, " Solo ver"), h("button.b.oro", {}, "Agregar compañero")),
      h("div", {}, "Si alguien olvida su clave, escribe el mismo nombre con una clave nueva.")),
    enLinea(a.linea),
    h("div.paso", {}, h("h2", {}, "Tu nombre"), h("form.fila", {onsubmit: hacer(async e => { e.preventDefault(); await pedir("ajustes", {mi_nombre: n.value}); E.yo.nombre = n.value; avisar("Guardado", "bien"); await mostrar(); })}, n, h("button.b", {}, "Guardar"), h("span", {}, "Así aparece en el historial."))),
    h("div.paso", {}, h("h2", {}, "Respaldos"), h("div", {}, "Se hacen solos. Están en: ", h("b", {}, a.carpeta)), h("p", {}, h("button.b.lleno", {onclick: ocupado(async () => { await pedir("respaldar", {}); avisar("Respaldo hecho", "bien"); await pintarAjustes(); })}, "Respaldar ahora")),
      a.respaldos.map(r => h("div.lugar", {}, h("div", {}, new Date(r.cuando * 1000).toLocaleString("es-EC", {dateStyle: "long", timeStyle: "short"}) + (r.nombre.includes("antes-de") ? "\n" + r.nombre.replace(/.*\d_|\.db/g, "").replaceAll("-", " ") : "")),
        h("button.b.chico", {onclick: ocupado(async () => { if (confirm("¿Volver a este respaldo? Lo que se cambió después se quita, pero antes se guarda un respaldo de lo actual.")) { await pedir("restaurar", {nombre: r.nombre}); avisar("Listo, los datos volvieron a ese momento", "bien"); await arrancar(); } })}, "Volver a este")))),
    h("div.paso", {}, h("h2", {}, "Traer el Excel otra vez"), h("div", {}, "Úsalo solo si seguiste llenando el Excel. Reemplaza todo lo del programa; antes hace un respaldo."), !a.linea.ruta && h("p", {}, traerExcel()), a.linea.ruta && h("p", {}, h("b", {}, "No hace falta: tu Excel en línea ya está conectado."))));
}

// ---------------------------------------------------------------- inicio
async function arrancar() {
  const d = await pedir("yo"); E.info = d; E.yo = d.yo; E.porImprimir = d.imprimir; E.porLlenar = d.llenar; E.estado = d.estado;
  if (d.recuperada) avisar("La base estaba dañada y se recuperó del respaldo " + d.recuperada, "mal");
  await mostrar(); mirarAct();
}
// Trae lo que cambien los demás, sin interrumpir a quien está escribiendo.
setInterval(async () => {
  if (!E.yo || document.hidden || !$("#ficha").hidden || E.info.vacio || !(E.vista === "reporte" || E.vista === "facturas" || E.vista === "imprimir" || E.vista === "llenar" || E.vista === "pendientes" || E.info.secciones[E.vista])) return;
  const quieto = E.vista === "pendientes" && /INPUT|TEXTAREA/.test(document.activeElement.tagName);      // está escribiendo el peso
  if ($("#caja")?.contains(document.activeElement) && /INPUT|TEXTAREA/.test(document.activeElement.tagName)) return;
  try {
    const d = await pedir("pulso");
    if (JSON.stringify(d.estado) !== JSON.stringify(E.estado) || d.guias !== E.porRevisar || d.imprimir !== E.porImprimir || d.llenar !== E.porLlenar) { E.estado = d.estado; E.porLlenar = d.llenar; E.porRevisar = d.guias; E.porImprimir = d.imprimir; pintarRevisar(); }
    if (E.cortado) { E.cortado = 0; avisar("Conexión recuperada", "bien"); }
    if (d.version !== E.version && !quieto) await recargar();
  } catch (e) { if (e.red && !E.cortado) { E.cortado = 1; fallo(e); } }
}, 4000);
setInterval(() => { if (!document.hidden && E.estado?.vigia?.cuando) pintarEstado(); }, 1000);
hacer(arrancar)();
