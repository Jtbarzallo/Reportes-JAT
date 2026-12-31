"use strict";
const $ = (s, r = document) => r.querySelector(s);
const E = {yo: null, info: null, vista: "pendientes", desde: 0, version: 0, sec: {}, filas: []};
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
const VISTAS = () => ({pendientes: "Inicio", facturas: "Tabla facturas", imprimir: "Por imprimir", guias: "Guías PDF", devoluciones: "Devolver a cliente", ...(E.yo.solo_ver ? {} : {whatsapp: "WhatsApp"}), ...Object.fromEntries(Object.entries(E.info.secciones).map(([k, s]) => [k, s.titulo])), historial: "Historial",
  ...(E.yo.jefe ? {ajustes: "Ajustes"} : {}), oneview: "Traer de OneView"});

function olas() {
  const d = h("span"); d.innerHTML = '<svg width="58" height="24" aria-hidden="true" fill="none" stroke="#16A34A" stroke-width="3" stroke-linecap="round"><path d="M3 8c4-6 10 6 14 0s10 6 14 0 10 6 14 0"/><path opacity=".55" d="M3 18c4-6 10 6 14 0s10 6 14 0 10 6 14 0"/></svg>';
  return d;
}
const pie = () => h("footer", {}, olas(), h("b", {}, h("i", {}, "Jan"), "Oceans"), h("span", {}, "JAT – Jorge Andrés Toledo · Cuenca, Ecuador · diciembre 2026" + (E.info ? " · versión " + E.info.version : "")));

// Barra lateral por grupos. Los números de cada pestaña se ponen al vuelo (pintarRevisar).
const GRUPOS = () => [
  ["Todos los días", ["pendientes"]],
  ["Facturación", ["facturas", "imprimir", "online"]],
  ["Despacho y guías", ["guias", "devoluciones", "@Servientrega", "@LAAR", "series"]],
  ["Comunicación y clientes", ["whatsapp", "clientes"]],
  ["Gestión y soporte", ["servicio", "historial", "ajustes", "@Excel en línea"]]];
const PAGINAS = {"@WhatsApp": "https://web.whatsapp.com/", "@Servientrega": "https://servicli.servientrega.com.ec/", "@LAAR": "https://laarcourier.com/", "@Excel en línea": ""};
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
  const simple = ["pendientes", "online", "devoluciones"].includes(E.vista) && !E.mas;       // lo de todos los días va sin menú; el resto está en Otras cosas
  llenar($("#app"), h("div.todo" + (simple ? ".simple" : ""), {}, !simple && lado, h("div.der", {}, h("header", {}, simple ? h("div.marca", {}, olas(), h("b", {}, h("i", {}, "Jan"), "Oceans"), h("span", {}, "Reporte JAT")) : null, E.vista !== "pendientes" && h("button.b.oro", {onclick: () => { E.mas = 0; if (E.pend) E.pend.modo = null; ir("pendientes"); }}, "◀ Inicio"),
    simple ? h("div", {style: "flex:1"}) : h("div.estado", {id: "estado", role: "status"}), simple && E.yo.jefe && h("button.b.chico", {id: "act", onclick: hacer(fichaActualizar)}, "Actualizaciones"),
    E.vista === "pendientes" && h("button.b.chico", {"aria-expanded": String(!!E.mas), onclick: () => { E.mas = !E.mas; hacer(mostrar)(); }}, E.mas ? "Cerrar" : "Otras cosas"),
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
    luz(viejo(e.wa?.leido) || !e.wa?.leido ? "#D97706" : "#059669", "WhatsApp: " + (e.wa?.leido ? "leído " + hora(e.wa.leido) : "sin leer todavía"), "Solo se leen los chats de la lista TECNODIGI", () => abrirPagina("@WhatsApp")));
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
  E.vista = VISTAS()[v] ? v : "pendientes"; E.alFin = false; E.desde = v === "series" ? "fin" : 0;
  marco();
  if (E.info.vacio && (E.vista === "pendientes" || E.vista === "facturas")) return pintarVacio();
  await ({pendientes: pintarPendientes, facturas: pintarFacturas, imprimir: pintarImprimir, guias: pintarGuias, devoluciones: pintarDevoluciones, whatsapp: pintarWhatsApp, historial: pintarHistorial, ajustes: pintarAjustes, oneview: pintarOneView}[E.vista] || pintarSeccion)();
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
  if (!E.yo || E.yo.solo_ver || /INPUT|TEXTAREA/.test(document.activeElement?.tagName) || !$("#ficha").hidden || !["facturas", "series"].includes(E.vista)) return;
  e.preventDefault();
  const f = delPortapapeles(e);
  if (E.vista === "series" && (!enHoja() || G.filas[G.f]?.nueva)) return pegarSeries(f);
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
  return h("div.aviso-caja.verde", {style: "margin:0 0 12px"}, h("div", {style: "font-size:1.15rem"}, n ? `Se registraron ${n} facturas nuevas. Ya puedes imprimirlas y hacerles la guía.` : "No había facturas nuevas."),
    h("div", {style: "font-weight:600"}, [d.iguales && `${d.iguales} ya estaban`, d.cambiadas.length && `${d.cambiadas.length} se actualizaron`, o && `${o} fueron a Ventas online`, d.rucs && `${d.rucs} clientes completados`].filter(Boolean).join(" · ")),
    h("div.fila", {style: "margin:10px 0 0"}, n > 0 && h("button.b.oro", {onclick: () => ir("pendientes")}, "Ir al Inicio"),
      n + o > 0 && h("button.b", {onclick: ocupado(async () => { if (!confirm(`¿Quitar las ${n + o} que acabas de traer?`)) return; const q = await pedir("oneview/quitar", {facturas: d.ids, online: d.ids_online}); E.recien = null; E.nuevas = null; avisar(`${q.quitadas} quitadas`, "bien"); await pintarFacturas(); })}, "Deshacer"),
      h("button.b", {onclick: () => { E.recien = null; llenar($("#recien")); ajustar(); }}, "Entendido")));
}
// --------------------------------------------------- Pendientes: la pantalla de todos los días
// Una lista con lo que falta y una factura a la vez. Todo lo demás está en Otras cosas.
function problemas() {
  const e = E.estado || {}, v = e.vigia || {}, l = [...(e.revision?.problemas || [])], one = (texto, boton, hace) => l.push({texto, boton, hace}), nav = EN_NAVEGADOR && window.chrome?.webview;
  const abrirOne = () => nav ? nav.postMessage("pestana:OneView") : window.open(ONEVIEW_WEB, "_blank");
  if (v.estado === "login") one("OneView cerró la sesión: pueden faltar facturas nuevas. Entra otra vez con tu clave", "Abrir OneView", abrirOne);
  else if (v.estado === "sin-lista" || v.estado === "sin-facturas") one("No encuentro la lista de facturas de OneView. Ábrela y toca JAT Facturas una vez", "Abrir OneView", abrirOne);
  else if (v.estado === "revisar") one("Llegaron facturas de OneView que no entendí", "Verlas", () => ir("oneview"));
  else if (v.estado !== "bien" && v.estado !== "ocupado") one("OneView no se está leyendo solo" + (v.estado === "apagado" ? ": está apagado en el Menú del Navegador JAT" : nav ? " todavía" : ". Abre el Navegador JAT") + (e.oneview ? ". Última factura traída: " + hora(e.oneview) : ""), "Abrir OneView", abrirOne);
  const w = e.wa || {}, abreWA = () => abrirPagina("@WhatsApp");
  if (!w.leido || Date.now() - new Date(w.leido.replace(" ", "T")) > 24 * 3600e3) one((w.leido ? "WhatsApp no se lee desde el " + hora(w.leido) : "WhatsApp todavía no se ha leído") + ". En su pestaña toca TECNODIGI y abre el chat de las facturas", "Abrir WhatsApp", abreWA);
  const va = {excel: ["Conectar Excel", "ajustes"], guias: ["Ver Guías PDF", "guias"]};
  return l.map(p => ({...p, boton: p.boton || va[p.que]?.[0], hace: p.hace || va[p.que] && (() => ir(va[p.que][1])), jefe: p.que === "excel"}));
}
const revisarYa = async () => { E.estado.revision = {...E.estado.revision, estado: "trabajando", avance: {}}; pintarRevision(); window.chrome?.webview?.postMessage("vigia:ahora"); await pedir("pendientes/revisar", {}); };
function pintarRevision() {
  const c = $("#revision"), r = E.estado?.revision; if (!c || !r) return;
  if (r.cuando && E.pend?.espera) return void hacer(pintarPendientes)();      // terminó la primera revisión: ya se puede decir qué falta
  const trabaja = r.estado === "trabajando" || !r.cuando, mal = trabaja && !r.cuando ? [] : problemas(), a = r.avance || {};
  const clave = JSON.stringify([trabaja, trabaja && a.hechas, r.cuando, mal.map(m => m.texto)]); if (c.dataset.k === clave) return; const abierto = !!$("#revision details")?.open; c.dataset.k = clave;
  c.className = "revision" + (trabaja ? "" : mal.length ? " mal" : " bien"); const ya = !trabaja && !E.yo.solo_ver && h("button.b.chico", {onclick: ocupado(revisarYa)}, "Revisar ahora");
  llenar(c, trabaja ? h("b", {}, "Revisando OneDrive…" + (a.total ? ` guía ${a.hechas || 0} de ${a.total}` : "")) : h("details", {open: abierto}, h("summary", {}, h("i.punto"), mal.length ? "Falta arreglar algo. Toca aquí" : "Todo al día"),
    mal.map(m => h("div.fila", {style: "margin:10px 0 0"}, h("span", {}, m.texto), m.boton && (!m.jefe || E.yo.jefe) && h("button.b.chico", {onclick: m.hace}, m.boton))), h("div.fila", {style: "margin:10px 0 0"}, h("span", {}, `Revisado con OneView y OneDrive a las ${hora(r.cuando)}`), ya)));
}
// Inicio: tres botones con su número. Cada tarea se hace sola, una factura a la vez.
async function pintarPendientes(id) {
  const P = E.pend ||= {borrador: {}}, d = await pedir("pendientes"); if (E.vista !== "pendientes") return;
  E.version = d.version; E.estado = d.estado; const m = $("main"), puede = !E.yo.solo_ver, r = d.estado.revision, inicio = () => { P.modo = null; hacer(pintarPendientes)(); };
  P.espera = !r.cuando && !P.sinEsperar;
  if (P.espera) {
    llenar(m, h("div.una", {}, h("h2.pen-h", {}, "Un momento…"), h("p", {style: "font-size:1.3rem"}, "Estoy revisando OneDrive para decirte qué falta."), h("div", {id: "revision", role: "status"}), h("div.pen-pie", {}, h("button.b", {onclick: () => { P.sinEsperar = 1; hacer(pintarPendientes)(); }}, "Seguir sin esperar"))));
    return pintarRevision();
  }
  const de = {papel: d.filas.filter(f => f.imprimir), guia: d.filas.filter(f => f.guia)}, recientes = l => l.filter(f => !f.antigua);
  if (!P.modo) {
    const boton = (t, n, fn) => h("button.b.pen-ini", {type: "button", onclick: fn}, h("span", {}, t), n != null && h("span.pen-cant" + (n ? "" : ".cero"), {}, n || "✓")), abre = k => () => { P.modo = k; P.id = P.k = 0; P.viejas = false; hacer(pintarPendientes)(); };
    const quedo = $("#busca") && document.activeElement === $("#busca"); llenar(m, buscador(), avisosDe(d.avisos, puede), chatsDe(d.estado.wa?.faltan, puede), h("div.una", {}, h("h2.pen-h", {}, "¿Qué vas a hacer?"), boton("Imprimir facturas", recientes(de.papel).length, abre("papel")), boton("Hacer guías", recientes(de.guia).length, abre("guia")), boton("Devolver a cliente", null, () => { (E.dev ||= {}).id = 0; ir("devoluciones"); }), boton("Ver ventas online", null, () => ir("online"))), h("div", {id: "revision", role: "status"}));
    if (quedo) $("#busca").focus(); if (P.busca) hacer(buscarYa)(); return pintarRevision();
  }
  const papel = P.modo === "papel", todas = [...recientes(de[P.modo]), ...de[P.modo].filter(f => f.antigua)], nuevas = recientes(todas), viejas = todas.filter(f => f.antigua);
  if (typeof id === "number") { P.id = id; P.viejas = viejas.some(f => f.id === id); }
  const fs = P.viejas && viejas.length ? viejas : nuevas; if (fs === nuevas) P.viejas = false;
  // al terminar una sale de la lista y en su lugar queda la siguiente
  let k = fs.findIndex(f => f.id === P.id); if (k < 0) k = Math.min(P.k || 0, Math.max(0, fs.length - 1)); P.k = k; P.id = fs[k]?.id;
  const f = fs[k];
  if (!f) return llenar(m, h("div.una.fin", {}, h("div.pen-listo", {}, "✓"), h("h2.pen-h", {}, papel ? "¡Listo! Todo está impreso" : "¡Listo! No falta ninguna guía"), h("button.b.gran.lleno", {type: "button", onclick: inicio}, "Volver al inicio"), viejas.length > 0 && h("div.pen-pie", {}, h("button.b", {onclick: hacer(() => pintarPendientes(viejas[0].id))}, `Ver ${viejas.length} de hace más de una semana`))));
  const escoger = () => abrir(cabeza("Escoge una factura", `${todas.length} pendientes`), todas.map(x => h("button.pen", {"data-sec": x.secuencial, onclick: () => { cerrarFicha(); hacer(pintarPendientes)(x.id); }}, h("span.pen-n", {}, cortoSec(x.secuencial)), h("span.pen-c", {}, h("b", {}, x.cliente || "SIN NOMBRE"), h("small", {}, (x.online ? "VENTA ONLINE · " : "") + fecha(x.fecha))))));
  const g = puede && !papel && !f.pdf ? await pedir("guia/rapida?" + new URLSearchParams({id: f.id})) : null; if (E.vista !== "pendientes" || P.id !== f.id || !P.modo) return;
  const cuerpo = h("div", {id: "paso"});
  llenar(m, h("section.una", {"aria-label": "Factura", "data-sec": f.secuencial}, h("div.pen-cuenta", {}, papel ? "Imprimir facturas" : "Hacer guías", ` · ${k + 1} de ${fs.length}`, f.online && h("span.pen-online", {}, "VENTA ONLINE")), h("div.pen-num", {}, cortoSec(f.secuencial)), h("div.pen-cli", {}, f.cliente || "SIN NOMBRE"), f.nota && h("div.aviso-caja", {style: "margin-bottom:12px"}, f.nota), /NO ENVIAR FACTURA/.test(f.nota || "") && SIN_FACTURA(), cuerpo),
    h("div.pen-pie", {}, h("button.b", {onclick: inicio}, "◀ Volver al inicio"), todas.length > 1 && h("button.b", {onclick: escoger}, "Escoger otra")));
  llenar(cuerpo, !puede ? null : papel ? pasoPapel(f) : f.pdf ? pasoPdf(f) : pasoGuia(f, g));
}
// Buscador: en vez de repetir aquí la hoja del Reporte, que ya está en el Excel en línea.
function buscador() {
  const P = E.pend, q = h("input.campo", {id: "busca", type: "search", value: P.busca || "", autocomplete: "off", placeholder: "Número de factura, cliente, guía o ciudad", "aria-label": "Buscar factura", oninput: e => { P.busca = e.target.value; clearTimeout(E.t); E.t = setTimeout(hacer(buscarYa), 200); }});
  return h("div.una.busca", {}, h("label.pen-p", {for: "busca"}, "Buscar una factura"), q, h("div", {id: "hallado", role: "status"}));
}
async function buscarYa() {
  const P = E.pend, t = (P.busca || "").trim(), turno = P.turno = (P.turno || 0) + 1, d = t.length > 1 ? await pedir("buscar?" + new URLSearchParams({texto: t})) : null, c = $("#hallado");
  if (!c || turno !== P.turno) return;
  const dato = (n, v) => v != null && v !== "" && h("div", {}, h("span", {}, n), h("b", {}, String(v)));
  const una = f => h("article.hallada", {"data-sec": f.secuencial}, h("div.fila", {style: "margin:0"}, h("span.pen-n", {}, cortoSec(f.secuencial)), sello(f.transporte), f.tabla === "online" && h("span.pen-online", {style: "margin:0"}, "VENTA ONLINE"), f.anulada && h("b", {}, "ANULADA"), h("span", {style: "margin-left:auto;font-weight:700"}, fecha(f.fecha))),
    h("div.pen-cli", {}, f.cliente || "SIN NOMBRE"), h("div.datos", {}, dato("Guía", f.guia || "Sin guía"), dato("Peso", num(f.peso) && num(f.peso) + " kg"), dato("Bultos", f.bultos)), h("div.datos.ancha", {}, dato("Dirección", [f.direccion, f.ciudad].filter(Boolean).join(", ")), dato("Observaciones", f.observaciones)), /^(LC\d{6,12}|7\d{8})$/i.test(String(f.guia || "").trim()) && h("div.fila", {style: "margin:12px 0 0"}, h("button.b.lleno", {onclick: ocupado(() => verGuia(f))}, "Ver la guía")));
  llenar(c, !d ? null : !d.total ? h("p", {}, "No encontré ninguna. Prueba con otra parte del nombre o del número.") : [d.filas.slice(0, P.mas === t ? 20 : 3).map(una), d.total > 3 && (P.mas !== t ? h("button.b", {onclick: hacer(() => { P.mas = t; return buscarYa(); })}, `Ver más (hay ${d.total})`) : d.total > 20 && h("p", {}, `Hay ${d.total}. Escribe algo más para achicar la lista.`))]);
}
async function verGuia(f) {
  const r = await fetch("/api/guia/pdf?" + new URLSearchParams({tabla: f.tabla, id: f.id}), {headers: {"X-JAT": "1"}});
  if (!r.ok) return avisar((await r.json().catch(() => ({}))).error || "No pude abrir la guía", "mal");
  const u = URL.createObjectURL(await r.blob()), cerrar = () => { URL.revokeObjectURL(u); v.remove(); removeEventListener("keydown", tecla); }, tecla = e => e.key === "Escape" && cerrar();
  const v = h("div", {id: "visor", role: "dialog", "aria-label": "Guía " + f.guia}, h("div.fila", {}, h("b", {}, `Guía ${f.guia} · factura ${cortoSec(f.secuencial)}`), h("button.b.oro", {onclick: cerrar}, "Cerrar")), h("iframe", {src: u, title: "PDF de la guía " + f.guia}));
  document.body.append(v); addEventListener("keydown", tecla); v.querySelector("button").focus();
}
// Chats de TECNODIGI con algo nuevo que el programa no ha leído. Abrirlos le toca a la persona.
function chatsDe(l, puede) {
  if (!l?.length || !puede) return null;
  return h("div.una.chats", {}, h("h2.pen-p", {}, l.length === 1 ? "Falta leer 1 chat de TECNODIGI" : `Faltan leer ${l.length} chats de TECNODIGI`), h("p", {}, "Abre cada chat en WhatsApp un momento: el programa lo lee solo."),
    l.map(c => h("div.fila", {}, h("b", {}, c), h("button.b.chico", {onclick: ocupado(async () => { await pedir("whatsapp/no", {chat: c}); avisar("Ya no se avisa de “" + c + "”. Para volver a leerlo: Otras cosas › WhatsApp", "bien"); await pintarPendientes(); })}, "No es de facturas"))),
    h("button.b.lleno", {onclick: () => abrirPagina("@WhatsApp")}, "Abrir WhatsApp"));
}
// Solo sale si algo no cuadra en los dos últimos días.
function avisosDe(l, puede) {
  if (!l?.length) return null;
  const uno = a => h("article.hallada", {"data-sec": a.secuencial}, h("div.fila", {style: "margin:0"}, h("span.pen-n", {}, cortoSec(a.secuencial)), h("b", {style: "font-size:1.15rem"}, a.cliente || "SIN NOMBRE")), a.dice.map(t => h("p.dice", {}, t)),
    a.nota && h("details", {}, h("summary", {}, "Ver el mensaje de WhatsApp"), h("div.msj-texto", {}, (a.quien ? a.quien + ": " : "") + a.nota)),
    puede && h("div.fila", {style: "margin:10px 0 0"}, Object.keys(a.corregir).length > 0 && h("button.b.lleno", {onclick: ocupado(async () => { await pedir("avisos/corregir", {huella: a.huella}); avisar("Corregido. En un momento queda también en el Excel en línea", "bien"); await pintarPendientes(); })}, "Vale la guía: corregir el Excel"),
      a.falta_guia && h("button.b.lleno", {onclick: hacer(() => { E.pend.modo = "guia"; return pintarPendientes(a.tabla === "online" ? -a.id : a.id); })}, "Hacer la guía"),
      h("button.b", {onclick: ocupado(async () => { await pedir("avisos/bien", {huella: a.huella}); await pintarPendientes(); })}, "Está bien así")));
  return h("div.una.ojo", {}, h("h2.pen-h", {}, l.length === 1 ? "1 factura no cuadra" : `${l.length} facturas no cuadran`), l.slice(0, 3).map(uno), l.length > 3 && h("details", {}, h("summary", {}, `Ver ${l.length - 3} más`), l.slice(3).map(uno)));
}
const grande = (cl, t, fn) => h("button.b.gran" + cl, {type: "button", onclick: ocupado(fn)}, t);
const pasoPapel = f => [grande(".oro", f.abierta ? "Imprimir otra vez" : "Imprimir", () => imprimirFactura(f.secuencial)), grande("", "Ya está, siguiente", () => marcarImpresion([f.secuencial], "impresa", "Impresa: " + cortoSec(f.secuencial)))];
function pasoPdf(f) {
  const x = f.pdf;
  return [h("h3.pen-p", {}, "Encontré esta guía ya hecha. ¿Es de esta factura?"), h("div.aviso-caja", {style: "font-size:1.15rem"}, h("b", {}, `${x.guia} · ${fecha(x.fecha)}` + (x.peso ? ` · ${x.peso} kg` : "")), h("div", {}, x.archivo), x.ojo && h("div", {}, "Ojo: " + x.ojo)),
    grande(".lleno", "Sí, es de esta", async () => { const r = await pedir("guias/poner", {guias: [x]}); avisar(r.hechas ? "Guía puesta: " + x.guia : "Alguien ya escribió otra guía", r.hechas ? "bien" : "mal"); await pintarPendientes(); }),
    grande("", "No, falta hacerla", async () => { await pedir("pendientes/no-es", {id: f.id, guia: x.guia}); await pintarPendientes(); })];
}
// El Excel o una guía traen un celular con números de más: se pone tal cual y se avisa, sin adivinar cuál sobra.
const ojoCelular = (q, v) => q && v === q.dudoso && h("div.aviso-caja", {}, `Revisa el celular: así está en ${q.origen}, con ${q.dudoso.length} números. Un celular tiene 10. Corrígelo, o déjalo así para seguir.`);
// ¿Quién recibe? Si el nombre no es el del cliente se pregunta: a otra persona se anota en Observaciones y no entra a la ficha del cliente.
const palabrasDe = t => new Set((t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toUpperCase().match(/[A-Z]{3,}/g) || []);
const mismaPersona = (a, b) => { const x = palabrasDe(a), y = palabrasDe(b); return !x.size || !y.size || [...x].every(p => y.has(p)) || [...y].every(p => x.has(p)); };
function quienRecibe(cliente, nombre, b) {
  const c = h("div.aviso-caja", {}), una = (v, t) => h("button.chip", {type: "button", "aria-pressed": String(b.otra === v), onclick: () => { b.otra = v; pinta(); }}, t);
  const pinta = () => { c.hidden = mismaPersona(nombre(), cliente); if (!c.hidden) llenar(c, h("b", {}, `¿Quién es ${nombre().trim()}?`), h("div.pen-tam", {role: "group", "aria-label": "Quién recibe"}, una("1", "Otra persona, por pedido del cliente"), una("0", "El mismo cliente o su local")), b.otra === "1" && h("small", {}, "Se anota en Observaciones. La dirección no se guarda en la ficha del cliente.")); };
  pinta(); return {caja: c, pinta, falta: () => !c.hidden && !b.otra, valor: () => c.hidden ? "0" : b.otra};
}
const cajaSinFactura = b => h("label.sinfac", {}, h("input", {type: "checkbox", checked: !!b.sinf, onchange: e => { b.sinf = e.target.checked; }}), "No enviar factura (el cliente lo pidió)");
const SIN_FACTURA = () => h("div.aviso-caja.rojo", {style: "font-size:1.6rem;font-weight:800;text-align:center"}, "NO ENVIAR FACTURA");
// Solo peso y bultos. La dirección ya viene comparada del Excel y de las guías anteriores; se pregunta únicamente lo que no está en ningún lado.
function pasoGuia(f, g) {
  const b = E.pend.borrador[f.id] ||= {peso: g.peso || "", bultos: g.bultos || "", tamano: "", extra: {}, sinf: g.sin_factura}, L = g.lugar, p = () => parseFloat(String(b.peso).replace(",", "."));
  if (L.pregunta && b.lugar == null) return [h("h3.pen-p", {}, L.pregunta), L.opciones.map((o, n) => h("button.b.gran.pen-dir", {type: "button", onclick: hacer(() => { b.lugar = n; return pintarPendientes(); })}, `${o.direccion}, ${o.ciudad}`, h("small", {}, o.origen))), h("div.pen-menos", {}, h("button.b.chico", {type: "button", onclick: () => f.online ? llenar($("#paso"), pedirMensaje(f, L, b)) : fichaGuia(f.id)}, "Va a otra dirección"))];
  if (L.pedir && !b.factura) return pedirMensaje(f, L, b);
  const tabla = f.online ? "online" : "despachos", id = Math.abs(f.id), o = b.factura ? L.factura : L.opciones[b.lugar || 0], d = {...g, ...(o?.campos || {})}, bo = h("button.b.gran.lleno"), tam = h("div"), faltan = h("div.pen-falta");
  const q = !d.celular && !f.online && g.celular_dudoso, ojo = h("div"); if (q) b.extra.celular ??= q.dudoso;
  if (o?.otra) b.otra ||= "1"; const quien = f.online ? null : quienRecibe(g.cliente, () => d.nombre || "", b);
  const cual = () => g.transporte || (g.laar_siempre ? "LAAR COURIER" : !(p() > 0) ? "" : p() > LIMITE ? "LAAR COURIER" : "SERVIENTREGA");
  const campo = (de, c, t, modo) => h("label", {}, t, h("input.campo", {value: de[c] || "", inputMode: modo, autocomplete: "off", "aria-label": t, oninput: e => { de[c] = e.target.value; pinta(); }}));
  let antes = "";
  const pinta = () => {
    const t = cual(), s = t === "SERVIENTREGA", pide = [["calle", "Dirección"], ["ciudad", "Ciudad"], ["celular", "Celular", "tel"], s && ["ruc", "Cédula o RUC", "numeric"], s && ["valor", "Valor de la mercancía ($)", "decimal"]].filter(x => x && !d[x[0]]);
    bo.textContent = "Hacer guía" + (t ? " por " + (t === "LAAR COURIER" ? "LAAR" : t) : "");
    llenar(tam, t === "LAAR COURIER" && h("div.pen-tam", {role: "group", "aria-label": "Tamaño"}, ["Grande", "Mediano", "Pequeño", "Mixto"].map(x => h("button.chip", {type: "button", "aria-pressed": String(b.tamano === x), onclick: () => { b.tamano = x; pinta(); }}, x))));
    llenar(ojo, t && ojoCelular(q, b.extra.celular));
    if (antes !== (antes = (t && "si") + pide.map(x => x[0]))) llenar(faltan, t && pide.length > 0 && [h("b", {}, f.online ? "Esto no vino en el mensaje:" : "Esto no está en el Excel ni en las guías:"), h("div.dos.pen-peso", {}, pide.map(x => campo(b.extra, ...x)))]);
  };
  const guardar = (campos, dicho) => ocupado(async () => { if (f.online) for (const c in campos) await pedir("cambiar", {tabla, id, campo: c, valor: campos[c], antes: f.crudo[c]}); else await pedir("llenar/guardar", {id: f.id, campos, antes: Object.fromEntries(Object.keys(campos).map(c => [c, f.crudo[c]]))}); avisar(dicho, "bien"); await pintarPendientes(); });
  const pon = (t, c) => { avisar(t, "mal"); form.querySelector(`[aria-label="${c}"]`)?.focus(); };
  const hacerla = hacer(async e => {
    e.preventDefault(); const t = cual();
    if (!(p() > 0)) return pon("Escribe el peso en kilos", "Peso (kg)");
    if (!/^\d{1,3}$/.test(String(b.bultos).trim()) || !+b.bultos) return pon("Escribe cuántos bultos son", "Bultos");
    if (t === "LAAR COURIER" && !b.tamano) return pon("Toca el tamaño de la caja", "Tamaño");
    if (quien?.falta()) { avisar("Toca quién recibe", "mal"); return quien.caja.scrollIntoView({block: "center"}); }
    const todo = {...d, otra: quien?.valor(), sin_factura: b.sinf ? 1 : "", ...Object.fromEntries(Object.entries(b.extra).filter(x => x[1].trim()))}; if (!todo.telefono) todo.telefono = todo.celular;
    if (!(t in PAGINA_GUIA)) return fichaGuia(id, tabla, {...todo, peso: b.peso, bultos: b.bultos, aviso: "Revisa por qué transporte va"});
    const r = await pedir("guia/preparar", {...todo, peso: b.peso, bultos: b.bultos, tamano: b.tamano, id, tabla, transporte: t, rapida: 1, nueva: o?.nueva ? 1 : 0}); pasosGuia(r.id, tabla, todo.nombre, t, r.pdf, b.sinf);
  });
  const form = h("form", {onsubmit: hacerla}, o && h("div.pen-casa", {}, h("div", {}, h("b", {}, [o.direccion, o.ciudad].filter(Boolean).join(", ")), f.online && h("div.pen-quien", {}, [d.nombre, d.celular, d.ruc && "Cédula " + d.ruc].filter(Boolean).join(" · ")))),
    h("div.dos.pen-peso", {}, campo(b, "peso", "Peso (kg)", "decimal"), campo(b, "bultos", "Bultos", "numeric")), tam, faltan, ojo, quien?.caja, cajaSinFactura(b), bo);
  const cambiar = () => f.online ? (b.factura = 0, llenar($("#paso"), pedirMensaje(f, L, b))) : L.opciones.length > 1 ? (L.pregunta = "¿A cuál va?", b.lugar = null, llenar($("#paso"), pasoGuia(f, g))) : fichaGuia(f.id, "despachos", {...d, peso: b.peso, bultos: b.bultos, tamano: b.tamano});
  pinta();
  return [form, h("details.pen-menos", {}, h("summary", {}, "La dirección está mal o no lleva guía"), o && h("p", {}, "Dirección: " + o.origen), h("div.fila", {}, o && h("button.b.chico", {type: "button", onclick: cambiar}, "Cambiar la dirección"), h("button.b.chico", {onclick: guardar({observaciones: ["SOLO FACTURA", f.nota].filter(Boolean).join(" · ")}, "Solo factura: ya no pide guía")}, "Solo va la factura"), h("button.b.chico", {onclick: guardar({guia: "RETIRO DIRECTO DE BODEGA"}, "Retiro en bodega: ya no pide guía")}, "Retiran en bodega")))];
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
const recargar_ = () => E.vista === "pendientes" ? (E.info.vacio ? null : pintarPendientes()) : E.vista === "facturas" ? cargarFacturas() : E.vista === "imprimir" ? pintarImprimir() : E.vista === "devoluciones" ? pintarDevoluciones() : E.info.secciones[E.vista] ? cargarSeccion() : null;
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
  const bq = {sinf: d.sin_factura}, quien = quienRecibe(d.cliente, () => i.nombre?.value || "", bq);
  const marcar = () => quien.pinta() ?? Object.keys(falta).forEach(k => i[k]?.classList.toggle("falta", !i[k].value.trim()));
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
    if (tabla !== "devoluciones") x.sin_factura = bq.sinf ? 1 : "";
    if (tabla === "despachos") { if (quien.falta()) { avisar("Toca quién recibe", "mal"); return quien.caja.scrollIntoView({block: "center"}); } x.otra = quien.valor(); }
    const p = await pedir("guia/preparar", x); pasosGuia(p.id, tabla, x.nombre, actual, p.pdf, bq.sinf);
  });
  abrir(cabeza(d.nombre || (id ? "SIN NOMBRE" : "Guía de egreso u otro"), "Crear guía" + (d.documento ? " · " + d.documento : "")), d.aviso && h("div.aviso-caja.rojo", {}, d.aviso), d.avisos.length > 0 && h("div.aviso-caja", {}, d.avisos.join("\n")), d.observaciones && h("div.aviso-caja", {}, d.observaciones),
    h("form", {onsubmit: mandar}, !d.documento && h("div.dos", {}, pone("documento", "Documento", {ancho: 1, placeholder: "EGR-001-001-101-000025097"})), h("div.dos", {}, pone("peso", "Peso total en kg", {inputMode: "decimal", style: "font-size:1.35rem;font-weight:700"}), pone("bultos", "Bultos", {inputMode: "numeric", style: "font-size:1.35rem;font-weight:700"})), tr,
      (cajaTam.append(h("h3", {}, "Tamaño"), h("div", {}, radios)), cajaTam), h("div.dos", {style: "margin-top:12px"}, pone("valor", "Valor de la mercancía ($)", {inputMode: "decimal"}), pone("contenido", "Contenido"), h("label", {}, "Transporte", cual)), tabla !== "devoluciones" && cajaSinFactura(bq), h("div", {style: "margin:16px 0"}, pie),
      h("h3", {}, "Destinatario"), cedula, otro, lista, h("div.dos", {}, pone("nombre", "Nombre", {ancho: 1}), tabla === "despachos" && h("div.ancho", {}, quien.caja), pone("ruc", "Cédula o RUC"), pone("ciudad", "Ciudad"), pone("calle", "Calle principal", {maxLength: 100}), pone("numero", "Número de calle", {maxLength: 20}), pone("secundaria", "Calle secundaria", {maxLength: 100}), pone("referencia", "Referencia", {maxLength: 100}),
        pone("telefono", "Teléfono"), pone("celular", "Celular"), pone("correo", "Correo"), pone("comentario", "Comentario", {maxLength: 100}))));
  marcar(); medir(); tam(); (i.documento || (i.peso.value ? i.bultos.value ? i.contenido : i.bultos : i.peso)).focus();
});
async function copiarTexto(t) { try { await navigator.clipboard.writeText(t); avisar("Copiado: " + t, "bien"); } catch { prompt("Copia este nombre con Ctrl + C", t); } }
function pasosGuia(id, tabla, nombre, transporte, pdf, sinf) {
  const s = transporte === "SERVIENTREGA", [web, dir] = PAGINA_GUIA[transporte], n = h("input.campo", {placeholder: s ? "740000001" : "LC50000001", "aria-label": "Número de guía", style: "flex:1"});
  abrir(cabeza(nombre, "Guía preparada"), h("div.aviso-caja.verde", {}, "El peso y los bultos ya están guardados."), sinf && SIN_FACTURA(),
    h("h3", {}, "1. Abre " + web), h("button.b.oro", {onclick: () => window.open(dir, "_blank")}, "Abrir " + web),
    h("h3", {}, EN_NAVEGADOR ? "2. Toca el botón amarillo JAT Guía, arriba" : "2. Toca el favorito JAT Guía"), h("div", {}, s ? "Primero busca al destinatario por su cédula. Si no está, te ayuda a registrarlo. Cuando esté puesto, toca JAT Guía otra vez y llena el envío. Revisa y toca Guardar tú mismo." : "Se llenan las casillas. Revisa y toca GUIA tú mismo."),
    h("h3", {}, "3. Cuando salga el número"), h("div", {}, "Toca Guardar en el Reporte, en la barra amarilla. Si no ves la barra, toca JAT Guía otra vez."),
    h("h3", {}, "4. Nombre para guardar el PDF"), h("div.lugar", {}, h("b", {}, pdf), h("button.b.chico", {onclick: () => copiarTexto(pdf)}, "Copiar nombre")),
    !EN_NAVEGADOR && h("div.aviso-caja", {style: "margin-top:22px"}, "Solo la primera vez: arrastra este botón a los favoritos del navegador donde haces las guías. Si ya tenías uno de antes, bórralo: este sirve para LAAR y Servientrega.", h("div", {style: "margin-top:10px"}, h("a.b.oro", {href: favoritoGuia(), onclick: e => { e.preventDefault(); avisar("Arrástralo a la barra de favoritos, no lo toques aquí"); }}, "JAT Guía"))),
    h("h3", {}, "¿No se guardó sola? Escribe el número"), h("form.fila", {onsubmit: hacer(async e => { e.preventDefault(); const r = tabla === "devoluciones" ? await pedir("devoluciones/guardar", {id, campos: {guia: n.value}}) : (await pedir("cambiar", {tabla, id, campo: "guia", valor: n.value, antes: null})).fila; if (!r.guia) return avisar("Escribe el número de la guía", "mal"); avisar("Guía guardada: " + r.guia, "bien"); cerrarFicha(); })}, n, h("button.b", {}, "Guardar")));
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
// Botón JAT Guía en la guía de remisión de OneView: llena la hoja. Guardar siempre le toca a la persona.
// Placa, transportista, motivo y días de viaje se aprenden de la primera guía (uno por transporte), para no pedirlos en una pantalla aparte.
function llenaGRM() {
  const codigo = async function (O, D) {
    var esp = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); }, el = function (i) { return document.getElementById(i); };
    var lim = function (t) { return (t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toUpperCase().replace(/[^A-Z0-9]+/g, " ").trim(); };
    var barra = function (t, mal, botones) {
      var v = el("jat-barra"); if (v) { v.remove(); }
      v = document.createElement("div"); v.id = "jat-barra"; v.textContent = t;
      v.style.cssText = "position:fixed;left:0;right:0;top:0;z-index:2147483647;max-height:45vh;overflow:auto;padding:14px 20px;font:700 20px Arial;white-space:pre-line;box-shadow:0 3px 14px #0008;color:" + (mal ? "#fff;background:#B3121D" : "#000;background:#FFD400");
      (botones || []).concat([["Cerrar", function () { v.remove(); }]]).forEach(function (b) { var k = document.createElement("button"); k.type = "button"; k.textContent = b[0]; k.style.cssText = "margin:6px 0 0 14px;font:700 19px Arial;padding:9px 18px;background:#0B2545;color:#fff;border:0;border-radius:8px;cursor:pointer"; k.onclick = b[1]; v.appendChild(k); });
      document.body.appendChild(v);
    };
    if (!D) { barra("Primero, en Reporte JAT: Devolver a cliente, escoge el cliente y toca Hacer la guía Tecnodigi.", 1); return; }
    var puente = function (m) {
      return new Promise(function (si, no) {
        var w = window.open(O + "/#guia", "jatpuente" + Date.now(), "width=460,height=260"), t = setTimeout(function () { removeEventListener("message", oye); no(Error("Reporte JAT no contestó. Revisa que esté abierto.")); }, 20000);
        if (!w) { clearTimeout(t); no(Error("No se pudo hablar con Reporte JAT. Toca JAT Guía otra vez.")); return; }
        function oye(e) {
          if (e.source !== w || e.origin !== O) { return; }
          if (e.data === "jat-listo") { w.postMessage({jatPide: m}, O); return; }
          if (e.data && e.data.jatDa) { clearTimeout(t); removeEventListener("message", oye); if (e.data.jatDa.error) { no(Error(e.data.jatDa.error)); } else { si(e.data.jatDa); } }
        }
        addEventListener("message", oye);
      });
    };
    var escribe = function (c, v) {
      Object.getOwnPropertyDescriptor((c.tagName === "TEXTAREA" ? HTMLTextAreaElement : HTMLInputElement).prototype, "value").set.call(c, v);
      ["input", "change"].forEach(function (n) { c.dispatchEvent(new Event(n, {bubbles: true})); });
    };
    var opciones = function () { return [].filter.call(document.querySelectorAll("ul.ui-autocomplete li a"), function (a) { return a.getClientRects().length; }); };
    /* Que el nombre esté escrito no basta: OneView lo toma como escogido cuando guarda su código o muestra sus datos debajo. */
    var DE = {fld18b: {pide: "lln36b", guarda: ["fld17b", "fld53b"], cajas: ["dau2i_0", "dau4b_0", "dau7b_0"]}, fld29b: {pide: "lln40b", guarda: ["fld50b", "fld52b"], cajas: ["dau5b_0", "dau6b_0"]}};
    var escogido = function (id) {
      return DE[id].guarda.some(function (n) { return [].some.call(document.getElementsByName(n), function (c) { return c.value && c.value !== "0"; }); }) || DE[id].cajas.some(function (n) { return el(n) && el(n).innerText.trim(); });
    };
    var pasos = [];
    var confirmar = async function (id) {
      var formas = [
        function () { el(id).dispatchEvent(new Event("change", {bubbles: true})); },
        function () { window.jQuery(el(id)).trigger("change"); },
        function () { window.ajaxRequest("lpage4bFormBean", window.$H({isForm: true, pressedLink: "button:" + DE[id].pide, selectiveRefresh: true, sourcePage: "lpage4b"})); }];
      for (var n = 0; n <= formas.length; n++) {
        for (var v = 0; v < (n ? 16 : 4); v++) { if (escogido(id)) { pasos.push(id + " escogido con la forma " + n); await esp(500); return true; } await esp(250); }
        try { if (n < formas.length && el(id)) { formas[n](); } } catch (e) { pasos.push(id + " forma " + (n + 1) + ": " + e.message); }
      }
      pasos.push(id + " no quedó escogido"); return false;
    };
    /* Escribe en una casilla que busca, y toca la opción solo si es la correcta sin duda. */
    var buscar = async function (id, terminos, es) {
      for (var n = 0; n < terminos.length; n++) {
        var c = el(id), t = terminos[n], l = [], v = 0; if (!c || !t || t.length < 5) { continue; }
        c.focus(); Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(c, t);
        c.dispatchEvent(new Event("input", {bubbles: true})); c.dispatchEvent(new KeyboardEvent("keydown", {bubbles: true}));
        for (v = 0; v < 24 && !l.length; v++) { await esp(250); l = opciones(); }
        if (!l.length) { continue; }
        var r = l.filter(function (a) { return es(lim(a.textContent)); });
        if (r.length !== 1) { return "varias"; }
        var dice = r[0].textContent.trim();
        ["mouseover", "mousedown", "mouseup", "click"].forEach(function (x) { r[0].dispatchEvent(new MouseEvent(x, {bubbles: true, cancelable: true})); });
        return (await confirmar(id)) ? "si:" + dice : "suelto";
      }
      return "no";
    };
    var fecha = function (t) { var p = (t || "").split("/"); return p.length === 3 ? new Date(+p[2], p[1] - 1, +p[0]) : null; };
    var fin = function (dias) { var f = fecha(el("fld16b_locale").value); f.setDate(f.getDate() + dias); return [f.getDate(), f.getMonth() + 1, f.getFullYear()].map(function (x) { return String(x).padStart(2, "0"); }).join("/"); };
    var numero = function () {
      var m, r = "", q = /([A-Z]{3}-)?(?:000-)?(\d{3}-\d{3}-\d{9})(?!\d)/g, t = el("main-content").innerText;
      while ((m = q.exec(t))) { if (!m[1] || m[1] === "GRM-") { r = r || "GRM-000-" + m[2]; } }
      return r;
    };
    var lineas = D.productos.map(function (p) { return p.cantidad + " × " + p.descripcion + "  (" + p.codigo + ")"; }).join("\n");
    var guardarNumero = async function (g) { try { await puente({grm: g, id: D.id}); barra("Listo: " + g + " quedó guardada en Reporte JAT, en la devolución de " + D.cliente + ".", 0); } catch (e) { barra(e.message, 1, [["Intentar otra vez", function () { guardarNumero(g); }]]); } };
    var bajar = ["Bajar esta página para Claude", function () {
      var h = document.documentElement.cloneNode(true); h.querySelectorAll("#jat-barra,[name=CSRFToken]").forEach(function (x) { x.remove(); });
      document.querySelectorAll("input,textarea").forEach(function (x) { var y = x.id && h.querySelector("#" + CSS.escape(x.id)); if (y && x.type !== "hidden") { y.setAttribute("value", x.value); } });
      var W = window, q = W.jQuery, d = [pasos.join("\n"), W.WREvent && W.WREvent.observe, W.WREventUtils && W.WREventUtils.observe, W.ajaxRequest, q && q.wr && q.wr.wrAutocomplete && Object.keys(q.wr.wrAutocomplete.prototype).map(function (k) { return k + ": " + q.wr.wrAutocomplete.prototype[k]; }).join("\n").slice(0, 30000)].join("\n\n").replace(/--+>?/g, "- ");
      var a = document.createElement("a"); a.href = URL.createObjectURL(new Blob(["<!doctype html>" + h.outerHTML + "\n<!-- JAT\n" + d + "\n-->"], {type: "text/html"})); a.download = "Guia Tecnodigi.html"; a.click();
    }];
    /* La hoja de los productos sale después de Guardar y todavía no la conocemos: se ayuda a copiar y se deja mandar esa página. */
    var segunda = function () {
      var g = numero(), bs = D.productos.slice(0, 8).map(function (p, i) { return ["Copiar código " + (i + 1), function () { navigator.clipboard.writeText(p.codigo); }]; });
      if (g) { bs.unshift(["Guardar el número " + g, function () { guardarNumero(g); }]); }
      bs.push(bajar);
      barra("Productos de " + D.cliente + ":\n" + lineas, 0, bs);
    };
    var hayProductos = [5, 6, 7, 8].some(function (n) { var g = el("lpage4b_grid_" + n); return g && (g.innerText.trim() || g.querySelector("input:not([type=hidden]),select")); });
    if (hayProductos || numero() || !el("fld18b")) { segunda(); return; }
    barra("Llenando la guía de " + D.nombre + "…"); var mal = [], F = D.fijos || {}, pal = lim(D.nombre).split(" ").filter(function (p) { return p.length > 1; });
    try {
      var esSuyo = function (t) { var x = " " + t + " "; return D.ids.some(function (i) { return t.indexOf(i) >= 0; }) || (!/\d{10}/.test(t) && pal.length > 1 && pal.every(function (p) { return x.indexOf(" " + p + " ") >= 0; })); };
      var suelto = function (q) { mal.push("Buscar " + q + ": está escrito, pero OneView no lo tomó. Toca tú Buscar a su lado y escógelo"); };
      var puesto = lim([el("fld18b").value].concat(DE.fld18b.cajas.map(function (n) { return el(n) ? el(n).innerText : ""; })).join(" "));
      var suya = D.ids.some(function (i) { return puesto.indexOf(i) >= 0; }) || pal.every(function (p) { return (" " + puesto + " ").indexOf(" " + p + " ") >= 0; });      /* si la hoja traía otro cliente, se cambia */
      var r = escogido("fld18b") && suya ? "si:" : await buscar("fld18b", D.ids.concat([D.nombre, pal.slice(0, 2).join(" ")]), esSuyo);
      if (r === "no") { mal.push("Buscar destinatario: no lo encontré con " + D.ids[0] + " ni con su nombre. Si es nuevo, toca Nuevo ahí mismo"); }
      if (r === "varias") { mal.push("Buscar destinatario: escoge tú en la lista, hay varios parecidos"); }
      if (r === "suelto") { suelto("destinatario"); }
      if (F.transportista && !escogido("fld29b")) {
        r = await buscar("fld29b", [F.busca, F.transportista], function (t) { return t === lim(F.transportista); });
        if (r === "suelto") { suelto("transportista"); } else if (r.slice(0, 3) !== "si:") { mal.push("Buscar transportista: " + F.transportista); }
      }
      /* Al escoger, OneView refresca la hoja y puede borrar lo escrito: por eso lo demás va al final y se comprueba. */
      var campos = [["fld12b", F.motivo || "DEVOLUCION DE MERCADERIA", "Motivo del traslado"]];
      if (F.placa) { campos.push(["fld33b", F.placa, "Placa"]); } if (F.dias != null) { campos.push(["fld15b_locale", fin(F.dias), "Fecha de fin de transporte"]); }
      for (var v = 0; v < 3; v++) { campos.forEach(function (x) { var c = el(x[0]); if (c && c.value !== x[1]) { escribe(c, x[1]); } }); await esp(500); }
      campos.forEach(function (x) { var c = el(x[0]); if (!c || c.value !== x[1]) { mal.push(x[2]); } });
      if (r.slice(0, 3) === "si:") { ["fld18b", F.transportista && "fld29b"].forEach(function (k) { if (k && !escogido(k) && !mal.length) { suelto(k === "fld18b" ? "destinatario" : "transportista"); } }); }
    } catch (e) { mal.push("Algo falló: " + e.message); }
    var faltan = [!F.transportista && "transportista", !F.placa && "placa", F.dias == null && "fecha de fin de transporte"].filter(Boolean);
    /* Lo que la persona escoja en el transportista se anota aquí: al escogerlo, la casilla puede quedar vacía. */
    if (faltan.length && !window.__jatOye) {
      window.__jatOye = 1;
      document.addEventListener("input", function (e) { if (e.target.id === "fld29b") { window.__jatBusca = e.target.value; } }, true);
      document.addEventListener("mousedown", function (e) { var a = e.target.closest && e.target.closest("ul.ui-autocomplete a"); if (a && document.activeElement.id === "fld29b") { window.__jatTr = a.textContent.trim(); } }, true);
    }
    var recordar = async function () {
      var a = fecha(el("fld16b_locale").value), b = fecha(el("fld15b_locale").value), y = {transportista: F.transportista || window.__jatTr || el("fld29b").value.trim(), busca: F.busca || window.__jatBusca || "", placa: el("fld33b").value.trim(), motivo: el("fld12b").value.trim(), dias: a && b ? Math.round((b - a) / 864e5) : null};
      var no = [!y.placa && "placa", y.dias == null && "fecha de fin", y.dias < 0 && "una fecha de fin que no sea antes del inicio"].filter(Boolean);
      if (no.length) { barra("Todavía falta: " + no.join(", ") + ".", 1, [["Ya está, recordar", recordar]]); return; }
      if (y.transportista && !escogido("fld29b") && !(await confirmar("fld29b"))) { barra("El transportista está escrito, pero OneView no lo tomó. Toca Buscar a su lado, escógelo y prueba otra vez.", 1, [["Ya está, recordar", recordar], bajar]); return; }
      try { await puente({fijos: y, transporte: D.transporte}); D.fijos = F = y; barra((y.transportista ? "Aprendido. Desde la próxima guía se llena solo.\n" : "Aprendí la placa, el motivo y las fechas. El transportista no lo pude leer: escógelo tú cada vez.\n") + "Ahora revisa todo y toca Guardar. Después toca JAT Guía otra vez.", 0); } catch (e) { barra(e.message, 1, [["Intentar otra vez", recordar]]); }
    };
    if (faltan.length) { barra((mal.length ? "Revisa: " + mal.join("; ") + ".\n" : "") + "Solo esta primera vez, llena tú: " + faltan.join(", ") + ". Después toca el botón, y las próximas guías lo ponen solas.", mal.length > 0, [["Ya está, recordar", recordar]].concat(mal.length ? [bajar] : [])); return; }
    barra(mal.length ? "Revisa o llena a mano:\n" + mal.join("\n") + "\nLo demás está puesto. Después toca Guardar, y JAT Guía otra vez." : "Guía llena para " + D.nombre + ".\nRevisa todo y toca Guardar. Después toca JAT Guía otra vez.", mal.length > 0, mal.length ? [bajar] : []);
  };
  return "void (" + codigo.toString() + ")(" + JSON.stringify(location.origin) + "," + JSON.stringify(E.grm || null) + ")";
}
// Ventanita que une al transporte con el programa: solo contesta a las páginas de LAAR y Servientrega. OneView solo puede dejar el número de la guía Tecnodigi y lo aprendido.
async function puenteLaar() {
  llenar($("#app"), h("div.vacio", {}, h("h2", {}, "Reporte JAT"), "Pasando los datos…"));
  const webs = [LAAR_WEB, SERVI_WEB, ONEVIEW_SITIO]; let hecho = false;
  addEventListener("message", async e => {
    if (e.source !== window.opener || !webs.includes(e.origin) || !e.data?.jatPide || hecho) return;
    hecho = true; const da = x => window.opener.postMessage({jatDa: x}, e.origin); const m = e.data.jatPide;
    if (e.origin === ONEVIEW_SITIO) { try { if (m.grm) await pedir("devoluciones/guardar", {id: m.id, campos: {grm: m.grm}}); else if (m.fijos) await pedir("devoluciones/aprender", {fijos: m.fijos, transporte: m.transporte}); da({ok: 1}); } catch (x) { da({error: x.message}); } setTimeout(() => window.close(), 300); return; }
    try { da(m.guia ? await pedir("guia/creada", {guia: m.guia, destino: m.destino, documento: m.documento}) : await pedir("guia/pendiente")); } catch (x) { da({error: x.message}); }
    setTimeout(() => window.close(), 300);
  });
  webs.forEach(w => window.opener.postMessage("jat-listo", w));
}

// ------------------------------------------------------ devolver a un cliente
// Una devolución a la vez, en tres pasos: guía del transporte, guía Tecnodigi y carta. Los productos salen del Excel de devoluciones.
const solDe = f => f.soluciones.join(" · ");
async function pintarDevoluciones() {
  const D = E.dev ||= {}, m = $("main");
  if (D.id) return pintarDevolucion();
  const d = await pedir("devoluciones"); if (E.vista !== "devoluciones" || D.id) return;
  if (!d.conectado || d.error) return conectarDevoluciones(d.error);
  const una = f => h("button.pen", {onclick: ocupado(async () => { D.id = (await pedir("devoluciones/abrir", {clave: f.clave})).id; await pintarDevoluciones(); scrollTo(0, 0); })}, h("span.pen-c", {}, h("b", {}, f.cliente), h("small", {}, f.productos.join(" · ") + (f.cuantos > f.productos.length ? ` y ${f.cuantos - f.productos.length} más` : "")), h("small", {}, `Llegó el ${fecha(f.ingreso) || "(sin fecha)"} · ${solDe(f) || "sin solución escrita"}`)), f.hecha ? h("span.pen-q", {}, "Terminada") : f.empezada && h("span.pen-q.ojo", {}, "A medias"));
  const hallado = h("div", {role: "status"}), q = h("input.campo", {id: "busca", type: "search", autocomplete: "off", placeholder: "Cliente, factura o producto", "aria-label": "Buscar una devolución", oninput: () => { clearTimeout(E.t); E.t = setTimeout(hacer(async () => { const t = q.value.trim(), r = t.length > 2 ? await pedir("devoluciones?" + new URLSearchParams({texto: t})) : null; if (t === q.value.trim()) llenar(hallado, r && (r.filas.length ? r.filas.map(una) : h("p", {}, "No encontré ninguna."))); }), 250); }});
  llenar(m, h("div.una", {}, h("h2.pen-h", {}, d.filas.length ? "¿A quién le devuelves?" : "No hay cambios por devolver"), h("p", {}, d.filas.length ? "Estos tienen CAMBIO o REEMPLAZO en tu Excel y todavía no tienen guía de salida." : "Ningún CAMBIO o REEMPLAZO de tu Excel está sin guía de salida."), d.filas.map(una)),
    h("div.una.busca", {}, h("label.pen-p", {for: "busca"}, "Buscar otra (garantías, servicio técnico, anteriores)"), q, h("div", {style: "margin-top:12px"}, hallado)),
    h("div.pen-pie", {}, h("span", {}, "Excel: " + d.archivo + (d.copia ? " (copia: súbelo otra vez cuando cambie)" : "")), E.yo.jefe && h("button.b.chico", {onclick: () => conectarDevoluciones("")}, "Cambiar el Excel")));
}
function conectarDevoluciones(error) {
  const m = $("main"), listo = async () => { avisar("Excel de devoluciones conectado", "bien"); await pintarDevoluciones(); };
  if (!E.yo.jefe) return llenar(m, h("div.una", {}, h("h2.pen-h", {}, "Falta conectar el Excel"), h("p", {}, error || "El Excel de devoluciones se conecta en la computadora principal.")));
  const l = h("div", {}, "Buscando en tu OneDrive…"), i = h("input", {type: "file", accept: ".xlsx", hidden: true, onchange: hacer(async () => { if (i.files[0]) { avisar("Leyendo el Excel…"); await pedir("devoluciones/subir", i.files[0], true); await listo(); } })});
  llenar(m, h("div.una", {}, h("h2.pen-h", {}, "¿Cuál es tu Excel de devoluciones?"), error && h("div.aviso-caja.rojo", {}, error), h("p", {}, "El programa solo lo lee, para sacar el cliente, la factura y los productos. No le cambia nada."), l,
    h("p", {}, "¿No sale aquí? Elígelo tú. Se guarda una copia, y cuando el Excel cambie hay que subirlo otra vez."), h("button.b", {onclick: () => i.click()}, "Elegir el archivo"), i), h("div.pen-pie", {}, h("button.b", {onclick: () => ir("pendientes")}, "◀ Volver al inicio")));
  pedir("devoluciones/archivos").then(d => llenar(l, d.archivos.length ? d.archivos.map(x => h("div.lugar", {}, h("div", {style: "overflow-wrap:anywhere"}, h("b", {}, x.split(/[\\/]/).pop()), h("div", {}, x)), h("button.b.chico.oro", {onclick: ocupado(async () => { await pedir("devoluciones/excel", {ruta: x}); await listo(); })}, "Usar este"))) : h("b", {}, "No lo encontré en el OneDrive de esta computadora."))).catch(fallo);
}
async function pintarDevolucion() {
  const D = E.dev, d = await pedir("devoluciones/abrir", {id: D.id}); if (E.vista !== "devoluciones" || D.id !== d.id) return;
  const b = (D.borrador ||= {})[d.id] ||= {peso: d.peso || "", bultos: d.bultos || "", valor: null, tamano: "", tr: d.transporte || "SERVIENTREGA", lugar: d.destino.varias ? null : 0, extra: {}}, puede = !E.yo.solo_ver;
  if (puede && !d.guia && d.buscar.length) traerRides(d.buscar, true, "dev" + d.id);
  const guarda = async (campos, dicho) => { await pedir("devoluciones/guardar", {id: d.id, campos}); if (dicho) avisar(dicho, "bien"); await pintarDevolucion(); }, volver = () => { D.id = 0; hacer(pintarDevoluciones)(); };
  const paso = (n, t, listo, ...x) => h("section.una.dev", {class: "una dev" + (listo ? " hecho-paso" : ""), "aria-label": t}, h("h3.pen-p", {}, h("span.dev-n", {}, listo ? "✓" : n), t), ...x);
  const van = d.items.filter(x => x.va), puedeQuitar = puede && !d.guia && d.items.length > 1;
  const prod = d.items.map(x => { const t = h("span", {}, h("b", {}, `${x.cantidad} × ${x.descripcion}`), h("small", {}, [cortoSec(x.factura), x.falla || x.estado, x.solucion].filter(Boolean).join(" · ")));
    return puedeQuitar ? h("label.dev-prod", {}, h("input", {type: "checkbox", checked: x.va, onchange: hacer(async e => { try { await guarda({van: d.items.filter(y => y === x ? e.target.checked : y.va).map(y => y.fila)}); } catch (er) { e.target.checked = true; throw er; } })}), t) : x.va && h("div.dev-prod", {}, t); });
  llenar($("main"), h("section.una", {}, h("div.pen-cuenta", {}, "Devolver a cliente"), h("div.pen-cli", {}, d.cliente), puedeQuitar && h("p", {}, "Quita la marca a lo que no va en este envío."), prod),
    puede && paso(1, d.guia ? "Guía " + (d.transporte === "LAAR COURIER" ? "LAAR" : "Servientrega") : "Hacer la guía Servientrega", d.guia, d.guia ? guiaPuesta(d, guarda) : h("div", {id: "dev-guia"})),
    puede && paso(2, d.grm ? "Guía Tecnodigi" : "Hacer la guía Tecnodigi", d.grm, pasoGrm(d, b, guarda)),
    puede && paso(3, "Carta de constancia", d.carta, pasoCarta(d, b, guarda)),
    puede && d.guia && h("section.una", {}, h("h3.pen-p", {}, "Para tu Excel"), h("p", {}, "Cópialo y pégalo en la columna DOCUMENTO SOLUCION. Así la devolución deja de salir como pendiente."), h("div.lugar", {}, h("b", {}, d.para_excel), h("button.b.chico.oro", {onclick: () => copiarTexto(d.para_excel)}, "Copiar"))),
    puede && h("div.una.fin", {}, d.hecha ? [h("p", {}, "Esta devolución está terminada."), h("button.b", {onclick: ocupado(() => guarda({hecha: 0}))}, "Abrirla otra vez")] : grande(d.guia && d.grm && d.carta ? ".lleno" : "", "Terminé esta devolución", async () => { const f = [!d.guia && "la guía Servientrega", !d.grm && "la guía Tecnodigi", !d.carta && "la carta"].filter(Boolean); if (f.length && !confirm("Todavía falta " + f.join(", ") + ".\n\n¿Terminar de todas formas?")) return; await pedir("devoluciones/guardar", {id: d.id, campos: {hecha: 1}}); avisar("Devolución terminada", "bien"); volver(); })),
    h("div.pen-pie", {}, h("button.b", {onclick: volver}, "◀ Ver las demás")));
  if (puede && !d.guia) pasoGuiaDev(d, b);
}
const guiaPuesta = (d, guarda) => [h("div.pen-num", {style: "font-size:2.4rem"}, d.guia), h("button.b.chico", {onclick: ocupado(async () => { if (confirm("¿Quitar este número? La guía sigue existiendo en la página del transporte: si no va, anúlala ahí.")) await guarda({guia: ""}); })}, "El número está mal")];
const destinoDev = (d, b) => { if (d.guia && d.usado) return d.usado; const o = d.destino.opciones[b.lugar || 0]; return {...d.destino.vacio, ...(o?.campos || {}), ...Object.fromEntries(Object.entries(b.extra).filter(x => String(x[1]).trim()))}; };
// El valor de la factura se pone solo y cambia con los productos marcados; lo que escribe la persona no se toca.
const ponValor = (d, b) => { if (b.valor == null || b.valor === b.auto) b.valor = b.auto = d.valor ? String(d.valor) : ""; };
function pasoGuiaDev(d, b) {
  const c = $("#dev-guia"), ops = d.destino.opciones, otra = () => { pasoGuiaDev(d, b); };
  if (b.lugar == null && ops.length > 1) return llenar(c, h("p", {}, "¿A cuál dirección va?"), ops.map((o, n) => h("button.b.gran.pen-dir", {type: "button", onclick: () => { b.lugar = n; b.extra = {}; pintarDevolucion(); }}, `${o.direccion}, ${o.ciudad}`, h("small", {}, o.origen))));
  const caja = h("div", {id: "dev-one", role: "status"}); ponValor(d, b);
  llenar(caja, avisoRide(d));
  const o = ops[b.lugar || 0], base = {...d.destino.vacio, ...(o?.campos || {})}, p = () => parseFloat(String(b.peso).replace(",", ".")), nota = h("div"), tam = h("div");
  const campo = (de, k, t, modo, v) => h("label", {}, t, h("input.campo", {value: de[k] ?? v ?? "", inputMode: modo, autocomplete: "off", "aria-label": t, oninput: e => { de[k] = e.target.value; pinta(); }}));
  const q = !base.celular && d.destino.celular_dudoso, ojo = h("div"); if (q) b.extra.celular ??= q.dudoso;
  const TODOS = [["nombre", "Nombre"], ["ruc", "Cédula o RUC", "numeric"], ["calle", "Dirección"], ["ciudad", "Ciudad"], ["celular", "Celular", "tel"]], ver = b.editar || !o ? TODOS : TODOS.filter(x => !base[x[0]]);
  const pinta = () => {
    llenar(ojo, ojoCelular(q, b.extra.celular));
    llenar(nota, p() > LIMITE && b.tr === "SERVIENTREGA" && h("div.aviso-caja", {}, "Pesa más de 10,4 kg. Las facturas de ese peso van por LAAR. ", h("button.b.chico", {type: "button", onclick: () => { b.tr = "LAAR COURIER"; pinta(); }}, "Mandar por LAAR")), b.tr !== "SERVIENTREGA" && h("div.aviso-caja", {}, "Va por LAAR. ", h("button.b.chico", {type: "button", onclick: () => { b.tr = "SERVIENTREGA"; pinta(); }}, "Mandar por Servientrega")));
    llenar(tam, b.tr === "LAAR COURIER" && h("div.pen-tam", {role: "group", "aria-label": "Tamaño"}, ["Grande", "Mediano", "Pequeño", "Mixto"].map(x => h("button.chip", {type: "button", "aria-pressed": String(b.tamano === x), onclick: () => { b.tamano = x; pinta(); }}, x))));
    bo.textContent = "Hacer la guía en " + (b.tr === "LAAR COURIER" ? "LAAR" : "Servientrega");
  };
  const bo = h("button.b.gran.lleno"), form = h("form", {onsubmit: hacer(async e => {
    e.preventDefault(); const x = destinoDev(d, b), pon = (t, k) => { avisar(t, "mal"); form.querySelector(`[aria-label="${k}"]`)?.focus(); };
    if (!(p() > 0)) return pon("Escribe el peso en kilos", "Peso (kg)");
    if (!/^\d{1,3}$/.test(String(b.bultos).trim()) || !+b.bultos) return pon("Escribe cuántos bultos son", "Bultos");
    if (b.tr === "SERVIENTREGA" && !(parseFloat(String(b.valor).replace(",", ".")) > 0)) return pon("Escribe cuánto vale lo que mandas", "Valor ($)");
    if (b.tr === "LAAR COURIER" && !b.tamano) return pon("Toca el tamaño de la caja", "Tamaño");
    if ("calle" in b.extra) { x.numero = x.secundaria = x.referencia = ""; } if (!x.telefono || "celular" in b.extra) x.telefono = x.celular;
    const r = await pedir("guia/preparar", {...x, contenido: "INSTRUMENTOS MUSICALES", comentario: d.documento, peso: b.peso, bultos: b.bultos, valor: b.valor, tamano: b.tamano, id: d.id, tabla: "devoluciones", transporte: b.tr, rapida: 1}); pasosGuia(r.id, "devoluciones", x.nombre, b.tr, r.pdf);
  })}, o && !b.editar && h("div.pen-casa", {}, h("div", {}, h("b", {}, [o.direccion, o.ciudad].filter(Boolean).join(", ")), h("small", {}, [base.nombre, base.celular, base.ruc].filter(Boolean).join(" · ")), h("small", {}, o.origen)), h("button.b.chico", {type: "button", onclick: () => { if (ops.length > 1) b.lugar = null; else b.editar = 1; otra(); }}, "Cambiar")),
    !o && h("p", {}, "No encontré su dirección en el programa ni en guías anteriores. Escríbela:"), ver.length > 0 && h("div.dos", {style: "margin-bottom:14px"}, ver.map(([k, t, m]) => campo(b.extra, k, t, m, base[k] && (k === "calle" ? [base.calle, base.numero, base.secundaria && "Y " + base.secundaria].filter(Boolean).join(" ") : base[k])))), ojo,
    h("div.pen-peso.dev-tres", {}, campo(b, "peso", "Peso (kg)", "decimal"), campo(b, "bultos", "Bultos", "numeric"), campo(b, "valor", "Valor ($)", "decimal")), caja, nota, tam, bo);
  pinta(); llenar(c, form, o && !b.editar && ops.length > 1 && h("div.pen-menos", {}, h("button.b.chico", {onclick: () => { b.editar = 1; otra(); }}, "Escribir otra dirección")));
}
function pasoGrm(d, b, guarda) {
  if (d.grm) return [h("div.pen-num", {style: "font-size:1.7rem;overflow-wrap:anywhere"}, d.grm), h("button.b.chico", {onclick: ocupado(() => guarda({grm: ""}))}, "El número está mal")];
  const x = destinoDev(d, b), dir = [x.calle, x.numero, x.secundaria && "Y " + x.secundaria, x.referencia].filter(Boolean).join(" "), n = h("input.campo", {placeholder: "20309", inputMode: "numeric", autocomplete: "off", "aria-label": "Número de la guía Tecnodigi", style: "flex:1;font-size:1.4rem;font-weight:700"});
  const dato = (t, v) => v && h("div.dev-dato", {}, h("span", {}, t), h("b", {}, v), h("button.b.chico", {type: "button", onclick: () => copiarTexto(String(v))}, "Copiar"));
  const llenarla = () => {
    const nums = [String(x.ruc || d.ruc || "")].flatMap(r => /^\d{13}$/.test(r) && /^\d{2}[0-5]/.test(r) ? [r, r.slice(0, 10)] : [r]).filter(Boolean), tr = d.transporte || b.tr;
    if (!nums.length && !x.nombre) return avisar("Falta el nombre o la cédula del cliente", "mal");
    E.grm = {id: d.id, cliente: d.cliente, nombre: x.nombre || d.cliente, ids: nums, transporte: tr, fijos: d.grm_fijos[tr] || null, productos: d.items.filter(i => i.va).map(i => ({cantidad: i.cantidad, codigo: i.codigo, descripcion: i.descripcion}))};
    window.open(ONEVIEW_WEB + "Inventario/ListaGuiasRemision.do", "_blank"); clearInterval(E.esperaGrm);
    E.esperaGrm = setInterval(async () => { if (E.vista !== "devoluciones" || E.dev?.id !== d.id) return clearInterval(E.esperaGrm); try { const y = await pedir("devoluciones/abrir", {id: d.id}); if (y.grm || JSON.stringify(y.grm_fijos) !== JSON.stringify(d.grm_fijos)) { clearInterval(E.esperaGrm); if (y.grm) avisar("Guía Tecnodigi guardada: " + y.grm, "bien"); await pintarDevolucion(); } } catch { } }, 4000);
  };
  return [EN_NAVEGADOR ? h("p", {}, "Se abre OneView. Ahí toca ", h("b", {}, "Nuevo"), " y después el botón amarillo ", h("b", {}, "JAT Guía"), ", arriba. Se llena sola; tú revisas y guardas.") : h("p", {}, "Para que se llene sola, abre Reporte JAT en el Navegador JAT. Aquí puedes copiar los datos."), h("button.b.gran.lleno", {onclick: llenarla}, "Hacer la guía Tecnodigi"),
    h("details", {}, h("summary", {style: "font-weight:700;padding:12px 0;cursor:pointer"}, "Ver los datos para copiar"), dato("Destinatario", x.nombre), dato("Cédula o RUC", x.ruc), dato("Dirección", dir), dato("Ciudad", x.ciudad), dato("Motivo", "DEVOLUCION DE MERCADERIA"), d.items.filter(i => i.va).map(i => [dato("Factura", i.factura), dato("Código", i.codigo), dato("Producto", i.descripcion), dato("Cantidad", i.cantidad)])),
    h("form.fila", {style: "margin-top:12px", onsubmit: hacer(async e => { e.preventDefault(); if (!n.value.trim()) { avisar("Escribe el número que te dio OneView", "mal"); return n.focus(); } await guarda({grm: n.value}, "Guía Tecnodigi guardada"); })}, h("label", {style: "flex:1 1 260px"}, "Cuando salga, escribe su número", n), h("button.b.lleno", {style: "align-self:end"}, "Guardar"))];
}
function pasoCarta(d, b, guarda) {
  const t = h("textarea.campo", {"aria-label": "Texto final de la carta", style: "width:100%;min-height:80px", value: d.final}), f = Object.fromEntries(["cc", "firma", "cargo"].map(k => [k, h("input.campo", {value: d.fijos[k], "aria-label": {cc: "Con copia a", firma: "Quién firma", cargo: "Cargo"}[k]})]));
  const i = h("input", {type: "file", accept: ".pdf,image/png,image/jpeg", hidden: true, onchange: hacer(async () => { if (!i.files[0]) return; await pedir("devoluciones/etiqueta?id=" + d.id, i.files[0], true); avisar("Etiqueta puesta en la carta", "bien"); await pintarDevolucion(); })});
  const eti = d.guia && (d.etiqueta ? h("p", {}, "✓ La etiqueta de la guía ya está en la carta. ", h("button.b.chico", {onclick: () => i.click()}, "Cambiarla")) : h("div.aviso-caja", {style: "margin-bottom:12px"}, h("b", {}, "Falta la etiqueta de la guía en la carta."), h("div", {}, "Guarda el PDF de la guía en tu carpeta de OneDrive y en unos 2 minutos toca “Buscarla otra vez”. O elige tú el PDF."), h("div.fila", {style: "margin:10px 0 0"}, h("button.b.lleno", {onclick: ocupado(pintarDevolucion)}, "Buscarla otra vez"), h("button.b", {onclick: () => i.click()}, "Elegir el PDF"))));
  return [!d.guia && h("p", {}, "Primero haz la guía: su número y su etiqueta van en la carta."), eti, i, grande(d.guia && d.etiqueta ? ".oro" : "", d.carta ? "Ver e imprimir otra vez" : "Ver e imprimir la carta", () => { if (!d.guia && !confirm("Todavía no hay número de guía y la carta saldría sin él.\n\n¿Verla de todas formas?")) return; if (d.guia && !d.etiqueta && !confirm("La carta saldría sin la etiqueta de la guía.\n\n¿Verla de todas formas?")) return; verCarta(d, destinoDev(d, b), guarda); }),
    h("details.pen-menos", {}, h("summary", {}, "Cambiar el texto o quién firma"), h("label", {}, "Texto final", t), h("div.dos", {}, h("label", {}, "Con copia a", f.cc), h("label", {}, "Quién firma", f.firma), h("label", {}, "Cargo", f.cargo)), h("button.b.chico", {style: "margin-top:10px", onclick: ocupado(async () => { await pedir("devoluciones/fijos", {cc: f.cc.value, firma: f.firma.value, cargo: f.cargo.value}); await guarda({final: t.value}, "Guardado"); })}, "Guardar cambios"))];
}
// La carta del modelo de Jorge (HAT OCÉANO v1.5), con sus mismas medidas. Con varios productos se repite el detalle y se aprieta para que quepa en una hoja.
function cartaHTML(d, x) {
  const e = t => String(t ?? "").replace(/[&<>"]/g, m => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[m])), M = t => e(String(t || "").toUpperCase()), van = d.items.filter(i => i.va), li = (t, v) => `<li><b>${t}:</b> ${v}</li>`;
  const obs = i => i.falla && !i.estado.toUpperCase().includes(i.falla.toUpperCase()) ? (i.estado ? M(i.estado) + "<br>" : "") + "CLIENTE REPORTA: " + M(i.falla) : M(i.estado || i.falla);
  const una = i => `<ul class="detalle">${li("FACTURA", M(i.factura))}${li("RUC / IDENTIFICACIÓN", M(x.ruc || d.ruc))}${li("CÓDIGO DE BARRAS", M(i.codigo.padStart(12, "0")))}${li("PRODUCTO", `${e(i.cantidad.padStart(2, "0"))}. UNID. ${M(i.descripcion)}`)}${i.bodega ? li("BODEGA", M(i.bodega)) : ""}${li("FALLA / OBSERVACIÓN REPORTADA", obs(i))}${li("SOLUCIÓN SUGERIDA", M(i.solucion))}</ul>`;
  const rev = [...new Set(van.map(i => i.revisado).filter(Boolean))].join(", "), hoy = new Date().toLocaleDateString("es-EC", {day: "2-digit", month: "long", year: "numeric"}), suya = d.fijos.firma === "Juan Pablo Castillo" && d.fijos.cargo === "Jefe de Bodega";
  return `<!doctype html><html lang="es"><head><meta charset="utf-8"><title>CARTA DE CONSTANCIA ${e(d.pdf.replace("DEVOLUCION DE MERCADERIA ", ""))}</title><style>*{box-sizing:border-box}@page{size:A4;margin:8mm 10mm 9mm}body{margin:0;color:#111;font:13px "Courier New",monospace}.membrete{width:100%;display:block;margin:0 auto 4mm}.fecha{text-align:right;font-family:"Times New Roman",serif}.titulo{text-align:center;font:700 20px "Times New Roman",serif;letter-spacing:4px;margin:2mm 0 7mm}
.arriba{display:grid;grid-template-columns:1fr 90mm;gap:8mm;align-items:start}.datos{line-height:1.35;text-transform:uppercase}.datos b,.detalle b{letter-spacing:3px}.guia{min-height:45mm;text-align:center}.guia img{max-width:100%;max-height:55mm;object-fit:contain}.intro{margin:12mm 0 7mm;letter-spacing:2.5px}.detalle{line-height:1.55;letter-spacing:2.2px;margin:0 0 7mm 8mm;break-inside:avoid}.detalle li{margin-bottom:2mm;padding-left:2mm;overflow-wrap:anywhere}.rev{font-size:14px;letter-spacing:3px;margin:7mm 0 8mm}.rev b{letter-spacing:3px}.cierre{line-height:1.7;margin:0 0 6mm}.firma{display:block;width:42mm;margin:18mm auto 0;text-align:center;font:700 12px Arial,sans-serif}.junto{break-inside:avoid}
.varios .intro{margin:6mm 0 4mm;letter-spacing:1px}.varios .detalle{line-height:1.3;margin-bottom:3mm;letter-spacing:1px}.varios .detalle b{letter-spacing:1.5px}.varios .detalle li{margin-bottom:.5mm}.varios .detalle+.detalle{border-top:1px dashed #888;padding-top:2.5mm}.varios .rev{margin:4mm 0}.varios .cierre{line-height:1.3;margin:0}.varios .firma{margin-top:12mm}@media screen{body{width:210mm;min-height:297mm;margin:0 auto;padding:8mm 10mm 9mm;background:#fff;box-shadow:0 0 9px #0004}html{background:#EEF1F5}}</style></head><body class="${van.length > 1 ? "varios" : ""}">
<img class="membrete" src="/tecnodigi.png" alt="Membrete TECNODIGI"><div class="fecha">Cuenca, ${e(hoy)}</div><div class="titulo">CARTA DE CONSTANCIA</div><div class="arriba"><div class="datos"><b>De :</b> TECNODIGI CÍA. LTDA.<br><b>Para :</b> ${M(d.cliente)}<br><b>CC :</b> ${M(d.fijos.cc)}<br><b>Asunto :</b> DEVOLUCIÓN DE MERCADERÍA<br><b>Transporte :</b> ${M(d.transporte || "SERVIENTREGA")}<br><b>Guía No.:</b> ${e(d.guia || "")}</div><div class="guia">${d.etiqueta ? `<img src="${d.etiqueta}" alt="Guía de transporte">` : ""}</div></div>
<div class="intro">A través de la presente se deja constancia del ingreso de la mercadería según el siguiente detalle:</div>${van.map(una).join("")}<div class="junto"><div class="rev"><b>REVISADO POR:</b> ${M(rev)}</div><div class="cierre">Atentamente,<br><br>${e(d.final)}<br><br>Sin nada más que agregar, suscribo</div>${suya ? '<img class="firma" src="/firma.png" alt="Firma Jefe de Bodega">' : `<div class="firma">${e(d.fijos.firma)}<br>${e(d.fijos.cargo)}<br>TECNODIGI CÍA. LTDA.</div>`}</div></body></html>`;
}
function verCarta(d, x, guarda) {
  const m = h("iframe", {title: "Carta de constancia"}), cerrar = () => { v.remove(); removeEventListener("keydown", tecla); }, tecla = e => e.key === "Escape" && cerrar();
  const v = h("div", {id: "visor", role: "dialog", "aria-label": "Carta de constancia"}, h("div.fila", {}, h("b", {}, "Carta de " + d.cliente), h("span", {style: "display:flex;gap:10px"}, h("button.b.lleno", {onclick: hacer(async () => { m.contentWindow.focus(); m.contentWindow.print(); await guarda({carta: 1}); })}, "Imprimir"), h("button.b", {onclick: cerrar}, "Cerrar"))), m);
  m.srcdoc = cartaHTML(d, x); document.body.append(v); addEventListener("keydown", tecla); v.querySelector("button").focus();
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
  pon("facturas", E.estado?.facturas); pon("imprimir", E.porImprimir, 1); pon("guias", E.porRevisar, 1); pintarEstado();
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
    parte("No se pudo leer el número", "Abre el PDF y escribe la guía a mano.", x.ilegibles, () => tabla(["Factura", "Archivo", "Qué pasó", ""], x.ilegibles.map(i => h("tr", {}, h("td", {}, factura(i)), h("td", {}, i.archivo), h("td", {}, i.otro || i.guias.join(", ") || "Ninguno"), h("td", {}, i.tabla === "online" ? "" : h("button.b.chico", {onclick: () => { E.rep = {filtro: "todas", texto: i.secuencial, transporte: "", de: "", a: ""}; ir("pendientes"); }}, "Buscar factura")))))),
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
const ONEVIEW_WEB = "http://oneview.lavictoria.ec:8080/OneView/", ONEVIEW_SITIO = new URL(ONEVIEW_WEB).origin;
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
const LEE_CHAT = function (callado) {
  var todos = [].slice.call(document.querySelectorAll("[data-pre-plain-text]")), s = getSelection();
  var marcados = !callado && s && !s.isCollapsed ? todos.filter(function (n) { return s.containsNode(n, true); }) : [];
  if (!todos.length) { if (!callado) alert("Primero abre el chat donde te mandaron las facturas."); return null; }
  return (marcados.length ? marcados : todos.slice(-120)).map(function (n) {
    var m = /^\s*\[([^\]]+)\]\s*([\s\S]*?):?\s*$/.exec(n.getAttribute("data-pre-plain-text")) || [];
    var q = n.querySelector(".quoted-mention"), t = [].slice.call(n.querySelectorAll(".selectable-text")).filter(function (x) { return !x.parentElement.closest(".selectable-text") && !x.classList.contains("quoted-mention") && !x.closest(".quoted-mention") && !x.querySelector(".quoted-mention"); });
    return {cuando: m[1] || "", quien: m[2] || "", cita: q ? q.innerText : "", texto: t.length ? t[t.length - 1].innerText : q ? n.innerText.replace(q.innerText, "") : n.innerText};
  }).filter(function (x) { return x.texto.trim(); });
};
const lectorWhatsApp = () => "(" + LEE_CHAT + ")()";
// Lo corre solo el Navegador JAT. Mira qué chats hay en la lista TECNODIGI y lee el que esté abierto. Nunca toca ni abre nada: abrir un chat lo marcaría como visto.
const lectorSolo = () => "(" + function (leer, grupo) {
  var lado = document.querySelector("#side") || document.querySelector("#pane-side"); if (!lado) return {filas: [], nombres: [], titulos: [], mensajes: []};
  var liso = function (t) { return String(t || "").replace(/[\u200e\u200f]/g, "").replace(/\s+/g, " ").trim(); }, l = function (q, d) { return [].slice.call((d || lado).querySelectorAll(q)); }, FILA = "[role=listitem],[role=row]";
  var busca = new RegExp("^(buscar en|search in|search) " + grupo + "\\b", "i"), chip = new RegExp("^" + grupo + "( ?\\d+\\+?)?$", "i");
  var activa = l("[aria-selected=true],[aria-pressed=true],[aria-checked=true]").some(function (e) { return !e.closest(FILA) && chip.test(liso(e.innerText)); })
    || l("[placeholder],[aria-placeholder],[data-placeholder],[aria-label],[title],input,p,span").some(function (e) { return !e.closest(FILA) && [e.getAttribute("placeholder"), e.getAttribute("aria-placeholder"), e.getAttribute("data-placeholder"), e.getAttribute("aria-label"), e.getAttribute("title"), e.children.length ? "" : e.textContent].some(function (t) { return busca.test(liso(t)); }); });
  var nombres = activa ? l(FILA).map(function (f) { var s = f.querySelector("span[title]"); return s ? liso(s.getAttribute("title")) : ""; }).filter(Boolean) : [];
  var cab = document.querySelector("#main header"), titulos = cab ? l("span[dir=auto],span[title]", cab).map(function (e) { return liso(e.getAttribute("title") || e.textContent); }).filter(Boolean).slice(0, 2) : [];
  // de cada chat, lo que se ve en la lista: hora y último mensaje. Así se sabe cuál falta leer sin abrirlo
  var filas = l(FILA).map(function (f) {
    var s = f.querySelector("span[title]"), n = s ? liso(s.getAttribute("title")) : "", w = document.createTreeWalker(f, 4), t = [], hora = "", x, y;
    while ((x = w.nextNode())) { y = liso(x.textContent); if (!y || s && s.contains(x) || x.parentElement.closest("[aria-label*=leído],[aria-label*=unread]")) continue;
      if (!hora && /^(\d{1,2}:\d\d( ?[ap]\.? ?m\.?)?|ayer|yesterday|\d{1,2}\/\d{1,2}\/\d{2,4}|(lun|mart|mi[eé]rcol|juev|viern)es|s[aá]bado|domingo)$/i.test(y)) hora = y; else t.push(y); }
    t = t.join(" "); return {nombre: n, hora: hora, texto: t, mio: /^(tú|you) ?:/i.test(t) || !!f.querySelector("[data-icon*=check],[data-icon^=status-]"), va: /(escribiendo|grabando)/i.test(t)};
  }).filter(function (f) { return f.nombre && !f.va; });
  return {filas: filas, nombres: nombres, titulos: titulos, mensajes: cab ? leer(true) || [] : []};
} + ")(" + LEE_CHAT + ", 'TECNODIGI')";
let ultimoChat = "";
window.jatChat = async d => {
  if (!E.yo || E.yo.solo_ver) return;
  const t = JSON.stringify(d); if (t === ultimoChat && Date.now() - (jatChat.cuando || 0) < 60000) return;
  try { const r = await pedir("whatsapp/solo", d); ultimoChat = t; jatChat.cuando = Date.now(); if (r.nuevas) avisar(r.nuevas === 1 ? "1 indicación nueva de WhatsApp" : r.nuevas + " indicaciones nuevas de WhatsApp", "bien"); } catch { }
};
const WHATSAPP_WEB = "https://web.whatsapp.com/";
window.jatMensajes = hacer(async mensajes => {
  if (!E.yo) throw Object.assign(new Error("Primero entra con tu nombre y clave, y vuelve a tocar JAT WhatsApp"), {red: 1});
  if (E.yo.solo_ver) throw Object.assign(new Error("Tu usuario es solo para ver"), {red: 1});
  E.msj = {mensajes}; ir("whatsapp");
});
const DATO = {observaciones: "Observaciones", direccion: "Dirección", ciudad: "Ciudad", bultos: "Bultos", peso: "Peso (kg)"};
async function pintarWhatsApp() {
  if (E.yo.solo_ver) return ir("pendientes");
  if (E.msj) return revisarMensajes();
  const no = E.estado?.wa?.quitados || [], t = h("textarea.campo", {style: "width:100%;min-height:150px", placeholder: "Pega aquí los mensajes", "aria-label": "Mensajes de WhatsApp"});
  llenar($("main"), h("h2", {}, "Leer pedidos de WhatsApp"),
    no.length > 0 && h("div.paso", {}, h("h3", {style: "margin-top:0"}, "Chats de TECNODIGI que quitaste"), no.map(c => h("div.fila", {}, h("b", {}, c), h("button.b.chico", {onclick: ocupado(async () => { await pedir("whatsapp/no", {chat: c, quitar: false}); E.estado.wa.quitados = no.filter(x => x !== c); await pintarWhatsApp(); })}, "Volver a leer")))),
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
    h("div.fila.msj-barra", {}, boton, h("button.b", {onclick: () => { E.msj = null; pintarWhatsApp(); }}, "Leer otros"), h("button.b", {onclick: () => ir("pendientes")}, "Ir al Inicio")),
    guardado > 0 && h("div.aviso-caja.verde", {style: "margin:0 0 14px;max-width:1000px"}, "Guardado en el Reporte. Si algo quedó mal, en Historial se deshace."),
    h("p", {}, `${d.leidos} mensajes leídos. ` + (d.iguales ? `${d.iguales} ya estaban en el Reporte. ` : "") + (d.mensajes.length ? "" : d.iguales ? "No queda nada pendiente." : "Ninguno nombra una factura que esté en el Reporte. Si es nueva, primero tráela de OneView.")),
    d.mensajes.map(m => h("div.msj", {}, (m.quien || m.cuando) && h("div", {}, h("b", {}, m.quien), " ", m.cuando), h("div.msj-texto", {}, m.texto),
      m.no_estan.length > 0 && h("span.avi", {}, "No está en el Reporte: " + m.no_estan.join(", ") + ". Tráela primero de OneView."), m.facturas.map(factura), !m.facturas.length && !m.no_estan.length && suelto(m))));
  contar();
}
// ------------------------------------------------------ buscar una factura en OneView
// Lo corre el Navegador JAT dentro de la pestaña OneView, sin mover lo que la persona ve. Solo pide Buscar y Ride: nada que cambie datos.
const NAV = () => EN_NAVEGADOR && window.chrome?.webview;
function traerRides(facturas, cambiar, clave) {
  const R = E.ride ||= {no: {}}; if (!NAV() || R.va || R.no[clave] > Date.now()) return;
  R.va = {facturas, cambiar, clave, hora: Date.now()}; R.estado = ""; NAV().postMessage("ride:ya");
  setTimeout(() => { if (R.va?.clave === clave) window.jatRide({estado: "tarde", facturas: []}); }, 120000);
}
window.pideRide = () => E.ride?.va ? `(${buscaRide})(${JSON.stringify(E.ride.va.facturas)},${!!E.ride.va.cambiar}&&__PUEDE__)` : "";
window.jatRide = async r => {
  const R = E.ride, v = R?.va; if (!v) return; let n = 0;
  R.estado = r.estado; R.no[v.clave] = Date.now() + (r.estado === "bien" ? 36e5 : 6e4); 
  try {
    for (const f of r.facturas) if (f.pdf) n += (await pedir("oneview/ride", {sec: f.sec, pdf: f.pdf})).estado !== "no_es";
    if (r.pagina || r.estado === "no-esta") await pedir("oneview/fallo", {estado: r.estado, pasos: r.pasos, pagina: r.pagina || "", facturas: r.facturas.filter(f => !f.pdf).map(f => f.sec)});
  } catch (e) { if (!e.red) fallo(e); }
  R.va = null;
  if (v.clave === "solo" && E.vista === "devoluciones" && E.dev?.id && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) return pintarDevolucion();
  if (v.clave !== "solo" && E.vista === "devoluciones" && "dev" + E.dev?.id === v.clave) { const a = document.activeElement; if (n && !/INPUT|TEXTAREA/.test(a.tagName)) await pintarDevolucion(); else if (n) { const d = await pedir("devoluciones/abrir", {id: E.dev.id}), b = E.dev.borrador[d.id]; ponValor(d, b); llenar($("#dev-one"), h("button.b.oro", {type: "button", onclick: hacer(pintarDevolucion)}, "Ya llegó la factura: llenar celular y valor")); } else llenar($("#dev-one"), avisoRide({buscar: v.facturas})); }
};
function avisoRide(d) {
  const R = E.ride || {}, otra = h("button.b.chico", {type: "button", onclick: hacer(() => { R.no = {}; return pintarDevolucion(); })}, "Buscar otra vez"), ir1 = h("button.b.chico.oro", {type: "button", onclick: () => NAV().postMessage("pestana:OneView")}, "Abrir OneView");
  const baja = h("button.b.chico", {type: "button", onclick: hacer(async () => { const x = await pedir("oneview/fallo"), a = h("a", {href: URL.createObjectURL(new Blob([x.pagina], {type: "text/html"})), download: "OneView para Claude.html"}); a.click(); })}, "Bajar esta página para Claude");
  if (d.sin_valor) return h("div.aviso-caja", {}, `“${d.sin_valor}” no está en su factura. Escribe tú el valor.`);
  if (!d.buscar?.length) return d.valor ? h("p", {}, "Celular y valor: de la factura en OneView. El valor lleva IVA.") : null;
  if (!NAV()) return h("p", {}, "En el Navegador JAT, el celular y el valor se llenan solos desde OneView.");
  if (R.va) return h("div.aviso-caja", {}, "Buscando la factura en OneView…");
  const t = {login: ["OneView te pide la clave. Entra y vuelve aquí.", ir1, otra], ocupado: ["Estás usando OneView. Cuando termines, toca Buscar otra vez.", otra], "no-esta": ["No encontré la factura en OneView. Escribe tú el valor.", otra, baja], grupo: ["No pude entrar a Facturación. En OneView toca Cambiar grupo › ADMINISTRADOR COMERCIAL.", ir1, otra, baja]}[R.estado] || ["No pude leer la factura en OneView. Escribe tú el valor.", otra, baja];
  return h("div.aviso-caja", {}, h("div", {}, t[0]), h("div.fila", {style: "margin:8px 0 0"}, t.slice(1)));
}
async function buscaRide(L, puede) {
  var B = "/OneView/Comercializacion/", R = {estado: "bien", facturas: [], pasos: [], pagina: ""}, cambio = false, menu = null;
  var dame = async function (u, o) { var r = await fetch(u.split("#")[0], Object.assign({credentials: "same-origin"}, o || {})), t = await r.text(), d = new DOMParser().parseFromString(t, "text/html"); d.txt = t; d.de = r.url; R.pasos.push(r.status + " " + r.url.replace(/^https?:\/\/[^/]+/, "").split("?")[0]); if (d.querySelector("input[type=password]")) { throw new Error("login"); } return d; };
  var enlace = function (d, re) { return [].slice.call(d.querySelectorAll("a[href]")).find(function (a) { return re.test(((a.title || "") + "|" + a.textContent).trim()); }); };
  var dir = function (a, d) { return new URL(a.getAttribute("href"), (d && d.de) || location.href).href; };
  var lista = function (d) { return !!d.getElementById("fld303") || /Lista de Facturas/i.test(d.body.textContent); };
  var grupo = async function (d, re) {
    var a = (d && enlace(d, /Cambiar grupo/i)) || enlace(document, /Cambiar grupo/i); if (!a) { return d; }
    var g = await dame(dir(a, d)), f = [].slice.call(g.querySelectorAll("tr")).find(function (t) { return !t.querySelector("tr") && re.test(t.textContent) && enlace(t, /Seleccionar/i); });
    R.pasos.push(f ? "grupo: fila" : "grupo: sin fila"); if (!f) { return g; }
    cambio = true; return dame(dir(enlace(f, /Seleccionar/i), g));
  };
  var dia = function (f, n) { var x = f ? new Date(f + "T12:00:00") : new Date(); x.setDate(x.getDate() + n); return x.toISOString().slice(0, 10); };
  var pasa = function (f) { return f.split("-").reverse().join("/"); };
  var fila = function (d, s) { return [].slice.call(d.querySelectorAll("tr")).find(function (t) { return !t.querySelector("tr") && t.textContent.replace(/\s+/g, "").indexOf(s.slice(-17)) >= 0 && enlace(t, /^\s*Ride/i); }); };
  try {
    var d = await dame(B + "ListaFacturas.do"); menu = d;
    if (!lista(d)) {
      if (!puede) { R.estado = "ocupado"; return window.__jatRide = R; }
      var g = await grupo(d, /COMERCIAL/i); d = await dame(B + "ListaFacturas.do"); menu = d;
      if (!lista(d)) { R.estado = "grupo"; R.pagina = (g || d).txt; return window.__jatRide = R; }
    }
    for (var n = 0; n < L.length; n++) {
      var s = L[n].sec, T = null, P = d, hallada = {sec: s}; R.facturas.push(hallada);
      var plazos = (L[n].fecha ? [[dia(L[n].fecha, -4), dia(L[n].fecha, 4)]] : []).concat([["2015-01-01", dia("", 1)]]);
      for (var k = 0; k < plazos.length && !T; k++) {
        P = await dame(B + "ListaFacturas.do?" + new URLSearchParams({acond213: plazos[k][0], acond214: plazos[k][1], acond210: s, acond1s: "1"})); T = fila(P, s);
        var F = !T && d.getElementById("lpage103FormBean");
        if (F) {
          var q = new FormData(F); q.set("fld303", s); q.set("fld304_locale", pasa(plazos[k][0])); q.set("fld305_locale", pasa(plazos[k][1])); q.append("button:lln648", "Buscar");
          P = await dame(new URL(F.getAttribute("action"), d.de).href, {method: "POST", body: q}); T = fila(P, s);
        }
      }
      if (!T) { if (R.estado === "bien") { R.estado = "no-esta"; R.pagina = P.txt; } continue; }
      var r = await fetch(dir(enlace(T, /^\s*Ride/i), P).split("#")[0], {credentials: "same-origin"}), b = new Uint8Array(await r.arrayBuffer());
      R.pasos.push("ride " + r.status + " " + (r.headers.get("content-type") || "") + " " + b.length);
      if (String.fromCharCode.apply(null, b.subarray(0, 4)) !== "%PDF") { R.estado = "ride"; R.pagina = new TextDecoder().decode(b.subarray(0, 300000)); continue; }
      var t = ""; for (var j = 0; j < b.length; j += 8192) { t += String.fromCharCode.apply(null, b.subarray(j, j + 8192)); } hallada.pdf = btoa(t);
    }
  } catch (e) { R.estado = e.message === "login" ? "login" : "red"; R.pasos.push(e.message); }
  if (cambio) { try { await grupo(menu, /INVENTARIO/i); } catch (e) { R.pasos.push("volver: " + e.message); } }
  R.pagina = R.pagina.slice(0, 400000); window.__jatRide = R;
}

// El Navegador JAT entrega aquí las filas que leyó en OneView.
// La llama el Navegador JAT cada 5 minutos. Solo avisa si llegó algo nuevo.
window.jatVigia = async (info, filas) => {
  if (!E.yo || E.yo.solo_ver) return;
  try {
    const r = await pedir("oneview/vigia", {...info, filas: filas || null});
    if (info.estado === "bien") { const x = (await pedir("oneview/faltan", {})).facturas; if (x.length) traerRides(x, false, "solo"); }
    if (r.nuevas.length) { E.porImprimir = r.imprimir; avisar(`${r.nuevas.length === 1 ? "Llegó 1 factura nueva" : "Llegaron " + r.nuevas.length + " facturas nuevas"} de OneView (${r.nuevas.map(cortoSec).join(", ")}).\nPor imprimir: ${r.imprimir}`, "bien"); }
    if (E.vista === "facturas" || E.vista === "imprimir" || E.vista === "pendientes" && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) await recargar();
  } catch (e) { if (!e.red) fallo(e); }
};
window.jatRegistrar = hacer(async filas => {
  const no = t => { throw Object.assign(new Error(t), {codigo: 400}); };
  if (!E.yo) no("Primero entra con tu nombre y clave, y vuelve a tocar JAT Facturas");
  if (E.yo.solo_ver) no("Tu usuario es solo para ver");
  await registrar({filas});
});
async function pintarOneView() {
  if (E.yo.solo_ver) return ir("pendientes");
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
      h("p", {}, h("button.b.oro", {onclick: () => ir("pendientes")}, "Ver el reporte"))));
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
    if (!confirm("¿Este es el Excel que llenan todos los días?\n\nEl programa traerá todo lo que hay ahí. Tu Excel conserva sus fórmulas y colores.")) return;
    await seguirTarea("Conectando tu Excel", () => pedir("linea/conectar", {ruta}));
  });
  if (v.ruta) return h("div.paso", {}, h("h2", {}, "Excel en línea conectado"), h("b", {style: "overflow-wrap:anywhere"}, v.ruta),
    h("p", {}, "Lo que llenas en el Excel entra solo al programa. El programa pone en el Excel únicamente lo que está vacío o en 0, en el Reporte y en Ventas online. Tus fórmulas y colores no se tocan."),
    v.alto ? [h("div.aviso-caja.rojo", {}, "Detenido para proteger tus datos.\n" + v.alto), h("div.fila", {style: "margin-top:10px"},
      h("button.b.oro", {onclick: mandar("resolver", {usar_excel: false}, "Listo, quedó lo del programa")}, "Dejar lo del programa"),
      h("button.b", {onclick: ev => { if (confirm("Los datos borrados o cambiados en el Excel también cambiarán en el programa. Antes se guarda un respaldo. ¿Continuar?")) mandar("resolver", {usar_excel: true}, "Listo, quedó lo del Excel")(ev); }}, "Aceptar lo del Excel"))]
    : v.error ? h("div.aviso-caja.rojo", {}, v.error) : v.espera && h("div.aviso-caja", {}, v.espera),
    v.cuando > 0 && h("p", {}, "Última vez que se leyó: ", h("b", {}, new Date(v.cuando * 1000).toLocaleString("es-EC", {dateStyle: "long", timeStyle: "short"}))),
    h("div.fila", {}, !v.alto && h("button.b.lleno", {onclick: mandar("ya", {}, "Programa y Excel al día")}, "Igualar ahora"),
      h("button.b", {onclick: ev => { if (confirm("¿Desconectar? El Excel se queda como está y ya no se actualizará.")) mandar("desconectar", {}, "Desconectado")(ev); }}, "Desconectar")));
  if (!v.onedrive.length) return h("div.paso", {}, h("h2", {}, "Excel en línea"), h("div", {}, "No encontré OneDrive en esta computadora. Abre OneDrive, entra con tu cuenta y vuelve a encender Reporte JAT."));
  const c = h("input.campo", {style: "flex:1 1 420px", "aria-label": "Ruta del Excel"}), l = h("div", {}, "Buscando tu Excel en OneDrive…");
  pedir("linea/buscar").then(d => llenar(l, d.archivos.length ? d.archivos.map(x => h("div.lugar", {}, h("div", {}, h("b", {}, x.ruta.split(/[\\/]/).pop()), h("div", {}, "Último cambio: " + new Date(x.cuando * 1000).toLocaleString("es-EC", {dateStyle: "long", timeStyle: "short"})), h("div", {style: "overflow-wrap:anywhere"}, x.ruta)), h("button.b.chico.oro", {onclick: conectar(x.ruta)}, "Conectar este"))) : "No lo encontré solo. Escribe abajo dónde está.")).catch(fallo);
  return h("div.paso", {}, h("h2", {}, "Excel en línea"), h("p", {}, "Conecta el Excel que llenan todos los días. Fíjate en la fecha del último cambio: tiene que ser de hoy o de ayer. Si no aparece, ese Excel no está en el OneDrive de esta computadora."), l,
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
  const d = await pedir("yo"); E.info = d; E.yo = d.yo; E.porImprimir = d.imprimir; E.estado = d.estado;
  if (d.recuperada) avisar("La base estaba dañada y se recuperó del respaldo " + d.recuperada, "mal");
  await mostrar(); mirarAct();
}
// Trae lo que cambien los demás, sin interrumpir a quien está escribiendo.
setInterval(async () => {
  if (!E.yo || document.hidden || !$("#ficha").hidden || E.info.vacio || !(E.vista === "facturas" || E.vista === "imprimir" || E.vista === "pendientes" || E.info.secciones[E.vista])) return;
  const quieto = E.vista === "pendientes" && /INPUT|TEXTAREA/.test(document.activeElement.tagName);      // está escribiendo el peso
  if ($("#caja")?.contains(document.activeElement) && /INPUT|TEXTAREA/.test(document.activeElement.tagName)) return;
  try {
    const d = await pedir("pulso");
    if (JSON.stringify(d.estado) !== JSON.stringify(E.estado) || d.guias !== E.porRevisar || d.imprimir !== E.porImprimir) { E.estado = d.estado; E.porRevisar = d.guias; E.porImprimir = d.imprimir; pintarRevisar(); }
    if (E.cortado) { E.cortado = 0; avisar("Conexión recuperada", "bien"); }
    const ch = JSON.stringify(d.estado.wa?.faltan), nuevos = E.vista === "pendientes" && !E.pend?.modo && E.chats !== undefined && ch !== E.chats; E.chats = ch;
    if ((d.version !== E.version || nuevos) && !quieto) await recargar();
  } catch (e) { if (e.red && !E.cortado) { E.cortado = 1; fallo(e); } }
}, 4000);
setInterval(() => { if (!document.hidden && E.estado?.vigia?.cuando) pintarEstado(); }, 1000);
hacer(arrancar)();
