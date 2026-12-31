using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Net.Sockets;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace NavegadorJat
{
    /// <summary>Una pestaña. Las fijas (Reporte, OneView…) tienen inicio; las que abre una página se pueden cerrar.</summary>
    sealed class Pestana
    {
        public string Nombre, Inicio;
        public bool Fija, Reporte, Excel, Oculta, Descargo;
        public Button Boton; public Panel Caja; public WebView2 Vista; public Mensaje Mensaje;
        public Pestana Vuelta;                            // a cuál se regresa al cerrarla
        public CoreWebView2 Web => Vista?.CoreWebView2;
        public Uri Dir => Web == null ? null : Ajustes.Dir(Web.Source);
    }

    sealed class Ventana : Form
    {
        readonly Ajustes aj; CoreWebView2Environment motor;
        readonly List<Pestana> pestanas = new List<Pestana>(); Pestana actual, reporte;
        readonly FlowLayoutPanel barra; readonly Panel centro; readonly Label direccion; readonly Firma firma;
        readonly Button atras, adelante, recargar, jat, imprimir, menos, mas, menu;
        readonly Timer reloj = new Timer { Interval = 1500 }; bool probando, encendi;
        public bool Fallo;
        // Vigía de OneView: lee la lista cada 5 minutos (10 si nadie usa la computadora). Así la sesión no caduca.
        readonly Timer chat = new Timer { Interval = 1000 * (int.TryParse(Environment.GetEnvironmentVariable("NAVEGADOR_JAT_CHAT"), out int sc) && sc > 0 ? sc : 30) }; bool leeChat;
        readonly Timer vigia = new Timer { Interval = 15000 }; DateTime proxima; bool leyendo;
        static readonly int Cada = int.TryParse(Environment.GetEnvironmentVariable("NAVEGADOR_JAT_VIGIA"), out int sg) && sg > 0 ? sg : 300;
        // Factura que se está imprimiendo: cuál, desde cuándo, y si se pidió desde la fila de Reporte JAT.
        string facImp; DateTime horaImp; bool desdeFila; Label avisoImp; string yaImp;

        static string ExeReporte => Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", "ReporteJAT", "ReporteJAT.exe");

        public Ventana(Ajustes a)
        {
            aj = a;
            Text = "Navegador JAT"; BackColor = Color.White; MinimumSize = new Size(900, 560); Size = new Size(1280, 800);
            StartPosition = FormStartPosition.CenterScreen; WindowState = FormWindowState.Maximized;
            try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch (Exception) { }

            barra = new FlowLayoutPanel { Dock = DockStyle.Top, AutoSize = true, BackColor = Estilo.Azul, Padding = new Padding(6, 6, 6, 0), AccessibleName = "Páginas" };
            atras = Estilo.Boton("←", Estilo.Claro, Estilo.Azul, 15, () => actual?.Web?.GoBack()); atras.AccessibleName = "Atrás";
            adelante = Estilo.Boton("→", Estilo.Claro, Estilo.Azul, 15, () => actual?.Web?.GoForward()); adelante.AccessibleName = "Adelante";
            recargar = Estilo.Boton("Recargar", Estilo.Claro, Estilo.Azul, 13, () => Recargar(actual));
            direccion = new Label { Dock = DockStyle.Fill, TextAlign = ContentAlignment.MiddleLeft, Font = Estilo.Letra(12, false), ForeColor = Color.Black, AutoEllipsis = true, UseMnemonic = false };
            jat = Estilo.Boton("JAT Guía", Estilo.Dorado, Estilo.Azul, 15, async () => await Seguro(BotonJat)); jat.Visible = false;
            imprimir = Estilo.Boton("Imprimir", Estilo.Claro, Estilo.Azul, 13, () => actual?.Web?.ShowPrintUI(CoreWebView2PrintDialogKind.Browser));
            menos = Estilo.Boton("A−", Estilo.Claro, Estilo.Azul, 13, () => Zoom(-10)); menos.AccessibleName = "Letra más pequeña";
            mas = Estilo.Boton("A+", Estilo.Claro, Estilo.Azul, 13, () => Zoom(10)); mas.AccessibleName = "Letra más grande";
            menu = Estilo.Boton("Menú", Estilo.Claro, Estilo.Azul, 13, AbrirMenu);
            var f = new TableLayoutPanel { Dock = DockStyle.Top, AutoSize = true, ColumnCount = 9, RowCount = 1, BackColor = Color.White, Padding = new Padding(4) };
            var todos = new Control[] { atras, adelante, recargar, direccion, jat, imprimir, menos, mas, menu };
            for (int i = 0; i < todos.Length; i++)
            {
                f.ColumnStyles.Add(i == 3 ? new ColumnStyle(SizeType.Percent, 100) : new ColumnStyle(SizeType.AutoSize));
                if (i != 3) todos[i].Anchor = AnchorStyles.None;
                f.Controls.Add(todos[i], i, 0);
            }
            centro = new Panel { Dock = DockStyle.Fill, BackColor = Color.White };
            firma = new Firma { Dock = DockStyle.Bottom, Height = 26 * DeviceDpi / 96 };
            Controls.Add(centro); Controls.Add(firma); Controls.Add(f); Controls.Add(barra);      // el último va más arriba

            ArmarFijas(); Pintar();
            SizeChanged += (s, e) => Pintar();
            reloj.Tick += async (s, e) => await Seguro(Esperar);
            proxima = DateTime.Now.AddSeconds(Math.Min(Cada, 60)); vigia.Tick += async (s, e) => await Seguro(() => Vigia(false)); vigia.Start();
            chat.Tick += async (s, e) => { try { await LeerChat(); } catch (Exception x) { Programa.Anotar(x); } }; chat.Start();      // va solo: si falla no interrumpe a la persona
            Shown += async (s, e) => await Seguro(Empezar);
        }

        async Task Seguro(Func<Task> f)
        {
            try { await f(); }
            catch (Exception e)
            {
                Programa.Anotar(e);
                if (motor == null) { Fallo = true; Close(); return; }        // no arrancó el motor: Reporte JAT abre el navegador de siempre
                if (!IsDisposed) MessageBox.Show(this, "Algo falló y quedó anotado. Intenta otra vez.", "Navegador JAT");
            }
        }

        async Task Empezar()
        {
            var op = new CoreWebView2EnvironmentOptions { Language = "es" };
            var extra = Environment.GetEnvironmentVariable("NAVEGADOR_JAT_PRUEBA");      // solo lo usan las pruebas automáticas
            if (!string.IsNullOrEmpty(extra)) op.AdditionalBrowserArguments = extra;
            motor = await CoreWebView2Environment.CreateAsync(null, Path.Combine(Ajustes.Carpeta, "perfil"), op);
            await Ir(reporte);
        }

        public void AlFrente()
        {
            if (WindowState == FormWindowState.Minimized) WindowState = FormWindowState.Maximized;
            TopMost = true; TopMost = false; Activate();
            if (motor != null) Mostrar(reporte);
        }

        // ------------------------------------------------------------ pestañas
        void ArmarFijas()
        {
            var l = new List<Pestana> {
                new Pestana { Nombre = "Reporte JAT", Inicio = aj.reporte, Reporte = true }, new Pestana { Nombre = "OneView", Inicio = Ajustes.OneView },
                new Pestana { Nombre = "LAAR", Inicio = Ajustes.Laar }, new Pestana { Nombre = "Servientrega", Inicio = Ajustes.Servi }, new Pestana { Nombre = "WhatsApp", Inicio = Ajustes.WhatsApp }, new Pestana { Nombre = "Excel en línea", Inicio = aj.excel, Excel = true } };
            l.AddRange(aj.extras.Select(x => new Pestana { Nombre = x.nombre, Inicio = x.url }));
            foreach (var p in l) { p.Fija = true; Agregar(p); }
            reporte = l[0]; actual = reporte;
        }

        void Agregar(Pestana p)
        {
            p.Caja = new Panel { Dock = DockStyle.Fill, Visible = false, BackColor = Color.White }; centro.Controls.Add(p.Caja);
            if (p.Oculta) return;
            p.Boton = Estilo.Boton(p.Nombre, Estilo.Azul2, Color.White, 14, null); p.Boton.Margin = new Padding(0, 0, 5, 0); p.Boton.Padding = new Padding(8, 4, 8, 6);
            p.Boton.Click += async (s, e) => await Seguro(() => p.Fija ? Ir(p) : Hecho(() => Mostrar(p)));
            p.Boton.MouseUp += (s, e) => { if (e.Button == MouseButtons.Middle && !p.Fija) Cerrar(p); };
            pestanas.Add(p); barra.Controls.Add(p.Boton);
            if (!p.Fija)
            {
                var x = Estilo.Boton("✕", Estilo.Azul2, Color.White, 12, () => Cerrar(p)); x.AccessibleName = "Cerrar " + p.Nombre; x.Margin = new Padding(-5, 0, 5, 0); x.Dock = DockStyle.Fill;
                p.Boton.Tag = x; barra.Controls.Add(x);
            }
        }
        static Task Hecho(Action a) { a(); return Task.CompletedTask; }

        void Mostrar(Pestana p)
        {
            actual = p;
            foreach (var q in pestanas) q.Caja.Visible = q == p;
            p.Vista?.Focus(); Pintar();
        }

        void Cerrar(Pestana p)
        {
            if (p.Caja.IsDisposed) return;
            int i = pestanas.IndexOf(p); pestanas.Remove(p);
            if (p.Boton != null) { (p.Boton.Tag as Control)?.Dispose(); p.Boton.Dispose(); }
            p.Caja.Dispose();                                  // también apaga la página
            if (actual == p) Mostrar(p.Vuelta != null && pestanas.Contains(p.Vuelta) ? p.Vuelta : pestanas[Math.Max(0, Math.Min(i, pestanas.Count) - 1)]);
        }

        /// <summary>Va a una página fija. Solo se carga la primera vez que se toca: así abre rápido y gasta menos.</summary>
        async Task Ir(Pestana p, string url = null)
        {
            if (p.Excel && p.Inicio == "" && url == null && !PedirExcel(p)) return;
            Mostrar(p);
            bool nueva = p.Web == null;
            if (nueva) await Preparar(p);
            if (url == null && !nueva) return;
            if (p.Reporte) await AbrirReporte(); else { Quitar(p); p.Web.Navigate(url ?? p.Inicio); }
        }

        async Task Preparar(Pestana p)
        {
            p.Vista = new WebView2 { Dock = DockStyle.Fill }; p.Caja.Controls.Add(p.Vista);
            await p.Vista.EnsureCoreWebView2Async(motor);
            var w = p.Web; var s = w.Settings;
            s.AreDevToolsEnabled = false; s.IsPasswordAutosaveEnabled = true; s.IsStatusBarEnabled = false;
            if (p.Reporte) s.UserAgent += " NavegadorJAT/" + Programa.Version;        // así Reporte JAT sabe que no hacen falta los favoritos
            if (aj.zoom.TryGetValue(p.Nombre, out int z)) p.Vista.ZoomFactor = z / 100.0;
            if (p.Reporte || DeOneView(p))
            {
                if (!p.Reporte) await w.AddScriptToExecuteOnDocumentCreatedAsync(VigilaImprimir);
                w.WebMessageReceived += async (o, e) => await Seguro(() => Aviso(p, e));
            }
            w.NavigationStarting += (o, e) =>
            {
                var u = Ajustes.Dir(e.Uri);
                if (aj.Permitida(u)) { if (p.Mensaje != null && !p.Reporte) Quitar(p); return; }
                e.Cancel = true; if (p.Oculta) Luego(() => Cerrar(p)); else Luego(() => Bloquear(p, e.Uri));
            };
            w.NavigationCompleted += (o, e) =>
            {
                bool descargo = p.Descargo; p.Descargo = false;
                if (e.IsSuccess) { if (p.Reporte) Quitar(p); }
                else if (e.HttpStatusCode == 0 && !descargo && e.WebErrorStatus != CoreWebView2WebErrorStatus.OperationCanceled && e.WebErrorStatus != CoreWebView2WebErrorStatus.Unknown) Luego(() => SinConexion(p));
                Pintar();
            };
            w.SourceChanged += (o, e) => Pintar(); w.HistoryChanged += (o, e) => Pintar();
            w.DocumentTitleChanged += (o, e) => { if (!p.Fija && !p.Oculta && w.DocumentTitle != "" && w.DocumentTitle != "about:blank") { p.Boton.Text = Corto(w.DocumentTitle); } };
            w.DownloadStarting += (o, e) => p.Descargo = true;
            w.PermissionRequested += (o, e) => { if (e.PermissionKind == CoreWebView2PermissionKind.Notifications || e.PermissionKind == CoreWebView2PermissionKind.Geolocation) e.State = CoreWebView2PermissionState.Deny; };
            w.WindowCloseRequested += (o, e) => { if (!p.Fija) Luego(() => Cerrar(p)); };
            w.ProcessFailed += (o, e) => Luego(() => Caida(p, e.ProcessFailedKind));
            w.NewWindowRequested += async (o, e) => await NuevaVentana(p, e);
        }
        void Luego(Action a) { if (!IsDisposed && IsHandleCreated) BeginInvoke(a); }
        static string Corto(string t) => t.Length > 22 ? t.Substring(0, 21).TrimEnd() + "…" : t;

        async Task NuevaVentana(Pestana p, CoreWebView2NewWindowRequestedEventArgs e)
        {
            var u = Ajustes.Dir(string.IsNullOrEmpty(e.Uri) ? "about:blank" : e.Uri);
            if (!aj.Permitida(u)) { e.Handled = true; Luego(() => Bloquear(p, e.Uri)); return; }
            // Desde Reporte JAT, “Abrir LAAR” va a la pestaña LAAR en vez de amontonar ventanas.
            var fija = p.Reporte ? pestanas.FirstOrDefault(q => q.Fija && !q.Reporte && q.Inicio != "" && Ajustes.Dir(q.Inicio).Host == u.Host) : null;
            if (fija != null) { e.Handled = true; var url = e.Uri; Luego(async () => await Seguro(() => Ir(fija, url))); return; }
            var d = e.GetDeferral();
            try
            {
                // El puente que pasa los datos de la guía trabaja escondido y se cierra solo.
                bool puente = aj.EsReporte(u) && u.Fragment == "#guia" && (Ajustes.EsTransporte(p.Dir) || Ajustes.EsGuiaTecnodigi(p.Dir));
                // ¿La abrió el botón Imprimir de una factura? Solo si se tocó hace poco.
                var fac = !puente && facImp != null && DeOneView(p) && (DateTime.Now - horaImp).TotalSeconds < 120 ? facImp : null; bool fila = desdeFila;
                if (fac != null) { facImp = null; desdeFila = false; }
                var n = new Pestana { Nombre = fac == null ? "Ventana" : "Factura " + fac.Substring(16).TrimStart('0'), Oculta = puente, Vuelta = p };
                Agregar(n);
                if (!puente) Mostrar(n);
                await Preparar(n);
                if (fac != null) BarraImprimir(n, fac, fila);
                e.NewWindow = n.Web; e.Handled = true;
                if (fac != null) AbrirImpresora(n);
                if (puente) { var t = new Timer { Interval = 30000, Enabled = true }; t.Tick += (o, x) => { t.Dispose(); Cerrar(n); }; }
            }
            catch (Exception x) { Programa.Anotar(x); e.Handled = true; }
            finally { d.Complete(); }
        }

        // ------------------------------------------------- vigía de OneView
        [System.Runtime.InteropServices.DllImport("user32.dll")] static extern bool GetLastInputInfo(ref Ultimo u);
        struct Ultimo { public uint cb, tiempo; }
        static double Quieto()        // segundos sin tocar teclado ni ratón en toda la computadora
        {
            var u = new Ultimo { cb = 8 };
            return GetLastInputInfo(ref u) ? unchecked((uint)Environment.TickCount - u.tiempo) / 1000.0 : 0;
        }

        // ¿La persona tiene algo a medio escribir en OneView? Entonces no se le cambia la página.
        const string Escribiendo = @"(function(){var n=0;function ver(d){[].forEach.call(d.querySelectorAll('input,textarea'),function(i){var t=(i.type||'').toLowerCase();
if(t=='hidden'||t=='password'||t=='submit'||t=='button'||i.readOnly)return;if(t=='checkbox'||t=='radio'){if(i.checked!=i.defaultChecked)n++;}else if(i.value!=i.defaultValue)n++;});
[].forEach.call(d.querySelectorAll('iframe,frame'),function(f){try{if(f.contentDocument)ver(f.contentDocument);}catch(e){}});}ver(document);return n;})()";
        const string PideClave = @"(function(){function ver(d){if(d.querySelector('input[type=password]'))return true;var m=d.querySelectorAll('iframe,frame');for(var i=0;i<m.length;i++){try{if(m[i].contentDocument&&ver(m[i].contentDocument))return true;}catch(e){}}return false;}return ver(document);})()";

        async Task Vigia(bool ya)
        {
            if (leyendo || IsDisposed || !ya && DateTime.Now < proxima) return;
            int seg = Quieto() > 1200 || WindowState == FormWindowState.Minimized ? Cada * 2 : Cada;
            proxima = DateTime.Now.AddSeconds(seg);
            if (reporte.Web == null || reporte.Mensaje != null) return;
            if (!aj.autoOneView) { await Contar("apagado", seg); return; }
            var one = pestanas.First(q => q.Fija && q.Inicio == Ajustes.OneView);
            if (string.IsNullOrEmpty(aj.listaOneView)) { await Contar("sin-lista", seg); return; }
            if (one.Web == null) await Preparar(one);
            if (Ajustes.EsGuiaTecnodigi(one.Dir)) { await Contar("ocupado", seg); return; }          // hay una guía Tecnodigi a medio hacer
            if (!ya && actual == one && Quieto() < 120) { proxima = DateTime.Now.AddSeconds(Math.Min(seg, 60)); return; }     // la está usando: no se le mueve
            if (one.Web.Source.StartsWith("http") && await one.Web.ExecuteScriptAsync(Escribiendo) != "0") { await Contar("ocupado", seg); return; }
            if (!ya && pestanas.Any(q => !q.Fija && q.Vuelta == one)) { proxima = DateTime.Now.AddSeconds(Math.Min(seg, 60)); return; }      // hay una factura abierta para imprimir
            leyendo = true;
            try
            {
                string filas = null;
                for (int intento = 0; intento < 2 && filas == null; intento++)
                {
                    var listo = new TaskCompletionSource<bool>();
                    EventHandler<CoreWebView2NavigationCompletedEventArgs> fin = (o, e) => listo.TrySetResult(e.IsSuccess);
                    one.Web.NavigationCompleted += fin;
                    try { Quitar(one); one.Web.Navigate(aj.listaOneView); if (await Task.WhenAny(listo.Task, Task.Delay(40000)) != listo.Task || !listo.Task.Result) { await Task.Delay(5000); continue; } }
                    finally { one.Web.NavigationCompleted -= fin; }
                    for (int i = 0; i < 8 && filas == null; i++)             // las listas con marcos tardan un poco más
                    {
                        await Task.Delay(1500);
                        if (await one.Web.ExecuteScriptAsync(PideClave) == "true") { await Contar("login", seg); return; }
                        var codigo = new JavaScriptSerializer().Deserialize<string>(await reporte.Web.ExecuteScriptAsync("favorito().slice(11)"));
                        var r = await one.Web.ExecuteScriptAsync("(function(){var R=null,A=window.alert;window.alert=function(){};window.__jatNav=function(f){R=f;};try{" + codigo + ";}finally{delete window.__jatNav;window.alert=A;}return R;})()");
                        if (r.StartsWith("[")) filas = r;
                    }
                }
                if (filas == null) { await Contar("sin-facturas", seg); return; }
                await reporte.Web.ExecuteScriptAsync("void (typeof jatVigia==='function'&&jatVigia({estado:'bien',proximo:" + seg + "}," + filas + "))");
            }
            finally { leyendo = false; }
        }

        // Busca facturas en OneView y trae su Ride (PDF) para Reporte JAT. Se pide por dentro: la página que la persona ve no se mueve.
        async Task TraerRide()
        {
            var one = pestanas.First(q => q.Fija && q.Inicio == Ajustes.OneView); string r = null;
            for (int i = 0; i < 90 && leyendo; i++) await Task.Delay(500);
            if (leyendo || IsDisposed || reporte.Web == null) return;
            leyendo = true;
            try
            {
                if (one.Web == null) await Preparar(one);
                if (!Ajustes.EsOneView(one.Dir))
                {
                    var listo = new TaskCompletionSource<bool>(); EventHandler<CoreWebView2NavigationCompletedEventArgs> fin = (o, e) => listo.TrySetResult(e.IsSuccess);
                    one.Web.NavigationCompleted += fin;
                    try { one.Web.Navigate(Ajustes.OneView); await Task.WhenAny(listo.Task, Task.Delay(30000)); } finally { one.Web.NavigationCompleted -= fin; }
                }
                // cambiar de grupo afecta lo que la persona tiene abierto: solo si no hay nada a medio hacer
                bool puede = !Ajustes.EsGuiaTecnodigi(one.Dir) && await one.Web.ExecuteScriptAsync(Escribiendo) == "0";
                var codigo = new JavaScriptSerializer().Deserialize<string>(await reporte.Web.ExecuteScriptAsync("typeof pideRide==='function'?pideRide():''"));
                if (string.IsNullOrEmpty(codigo)) return;
                await one.Web.ExecuteScriptAsync("window.__jatRide=0;void " + codigo.Replace("__PUEDE__", puede ? "true" : "false"));
                for (int i = 0; i < 220 && r == null; i++)
                {
                    await Task.Delay(500);
                    var x = await one.Web.ExecuteScriptAsync("window.__jatRide===undefined?null:window.__jatRide");
                    if (x == "null") break;                          // la persona cambió de página: se deja para otra vez
                    if (x.StartsWith("{")) r = x;
                }
            }
            finally
            {
                leyendo = false;
                if (!IsDisposed && reporte.Web != null) await reporte.Web.ExecuteScriptAsync("void (typeof jatRide==='function'&&jatRide(" + (r ?? "{estado:'ocupado',facturas:[]}") + "))");
            }
        }

        // El chat que la persona tiene abierto en WhatsApp pasa solo a Reporte JAT, que descarta los que no son de la lista TECNODIGI. Solo mira: no toca ni abre chats.
        async Task LeerChat()
        {
            var wa = pestanas.FirstOrDefault(q => q.Fija && q.Inicio == Ajustes.WhatsApp);
            if (leeChat || IsDisposed || wa?.Web == null || wa.Mensaje != null || !Ajustes.EsWhatsApp(wa.Dir) || reporte.Web == null || reporte.Mensaje != null) return;
            leeChat = true;
            try
            {
                var js = new JavaScriptSerializer { MaxJsonLength = int.MaxValue };
                var codigo = js.Deserialize<string>(await reporte.Web.ExecuteScriptAsync("typeof lectorSolo==='function'?lectorSolo():''"));
                if (string.IsNullOrEmpty(codigo)) return;
                var r = await wa.Web.ExecuteScriptAsync(codigo);
                if (r.StartsWith("{")) await reporte.Web.ExecuteScriptAsync("void jatChat(" + r + ")");
            }
            finally { leeChat = false; }
        }

        Task Contar(string estado, int seg) => reporte.Web == null || reporte.Mensaje != null ? Task.CompletedTask
            : (Task)reporte.Web.ExecuteScriptAsync("void (typeof jatVigia==='function'&&jatVigia({estado:'" + estado + "',proximo:" + seg + "}))");

        // --------------------------------------------- imprimir facturas de OneView
        static bool DeOneView(Pestana p) => p != null && (p.Inicio != null && Ajustes.EsOneView(Ajustes.Dir(p.Inicio)) || Ajustes.EsOneView(p.Dir) || !p.Fija && DeOneView(p.Vuelta));

        // Avisa qué factura se mandó a imprimir, la toque la persona o Reporte JAT. No cambia nada de la página.
        const string VigilaImprimir = @"(function(){
if(window.__jatVe)return;window.__jatVe=1;
try{var P=window.print;window.print=function(){window.__jatImp=1;return P.apply(window,arguments);};}catch(e){}
document.addEventListener('click',function(e){try{
var b=e.target&&e.target.closest&&e.target.closest('a,button,input,img,[onclick]');if(!b)return;
var t=[b.textContent,b.value,b.title,b.alt].join(' ');if(t.length>80||!/imprimir|\bride\b/i.test(t))return;
var f=b.closest('tr'),m=f&&/FAC-\d{3}-\d{3}-\d{3}-\d{9}/.exec(f.textContent.replace(/\s+/g,''));
if(m)(window.top.chrome||window.chrome).webview.postMessage('abrio:'+m[0]);
}catch(x){}},true);})();";

        // Busca la factura en la lista que está a la vista y toca su botón Imprimir.
        const string TocaImprimir = @"(function(S){var r='sin-fila';
function ver(d){var l=d.querySelectorAll('tr');for(var i=0;i<l.length;i++){var f=l[i];if(f.querySelector('tr')||f.textContent.replace(/\s+/g,'').indexOf(S)<0)continue;
r='sin-boton';var b=[].filter.call(f.querySelectorAll('a,button,input,img,[onclick]'),function(x){return /imprimir/i.test([x.textContent,x.value,x.title,x.alt].join(' '))&&!x.querySelector('a,button,input,img');})[0];
if(b){b.scrollIntoView({block:'center'});r='ok';setTimeout(function(){b.click();},150);return true;}}
var m=d.querySelectorAll('iframe,frame');for(var j=0;j<m.length;j++){try{if(m[j].contentDocument&&ver(m[j].contentDocument))return true;}catch(e){}}return false;}
ver(document);return r;})('FAC')";

        Task EnReporte(string js) => reporte.Web == null || reporte.Mensaje != null ? Task.CompletedTask : (Task)reporte.Web.ExecuteScriptAsync("typeof jatImpresa==='function'&&void " + js);

        async Task Aviso(Pestana p, CoreWebView2WebMessageReceivedEventArgs e)
        {
            string t; try { t = e.TryGetWebMessageAsString(); } catch (ArgumentException) { return; }
            if (t == null || t.Length > 200) return;
            var fac = Ajustes.Factura(t);
            if (p.Reporte)
            {
                if (!aj.EsReporte(Ajustes.Dir(e.Source))) return;
                if (t.StartsWith("imprimir:") && fac != null) await ImprimirFactura(fac);
                else if (t.StartsWith("whatsapp:") && fac != null) await BuscarEnWhatsApp(fac);
                else if (t == "vigia:ahora") await Vigia(true);
                else if (t == "ride:ya") await TraerRide();
                else if (t.StartsWith("pestana:")) { var q = pestanas.FirstOrDefault(x => x.Fija && !x.Reporte && x.Nombre == t.Substring(8)); if (q != null) await Ir(q); }
                else if (t.StartsWith("ya-impresa:")) { yaImp = t.Substring(11); Ojo(); }      // llega antes o después que la ventana
            }
            else if (t.StartsWith("abrio:") && fac != null)
            {
                if (facImp != fac) desdeFila = false;
                facImp = fac; horaImp = DateTime.Now; yaImp = null; avisoImp = null; if (p.Fija) QuitarTira(p);
                await EnReporte("jatAbierta('" + fac + "')");
            }
        }

        // Escribe el número en el buscador de WhatsApp (la lista de chats, nunca en un chat) para que la persona abra el resultado.
        const string BuscaWhatsApp = @"(function(n){var l=document.querySelector('#side');if(!l)return 'no';
var c=l.querySelector('[contenteditable=""true""],input[type=text],input[type=search],input:not([type])');if(!c)return 'no';c.focus();
if(document.activeElement!==c||!l.contains(c))return 'no';
if(c.isContentEditable){document.execCommand('selectAll',false,null);document.execCommand('insertText',false,n);}
else{Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(c,n);c.dispatchEvent(new Event('input',{bubbles:true}));}
return 'ok';})('NUM')";

        async Task BuscarEnWhatsApp(string fac)
        {
            var wa = pestanas.First(q => q.Fija && q.Inicio == Ajustes.WhatsApp); var num = fac.Substring(16).TrimStart('0');
            try { Clipboard.SetText(num); } catch (System.Runtime.InteropServices.ExternalException) { }
            await Ir(wa);
            Tira(wa, "Abre el chat que habla de la " + num + " y toca JAT WhatsApp. Si no la busca sola, pega el número en el buscador.", Gris("Volver a Reporte JAT", () => { QuitarTira(wa); Mostrar(reporte); }));
            for (int i = 0; i < 25 && !wa.Caja.IsDisposed && actual == wa && wa.Web != null; i++)       // la primera vez WhatsApp tarda en abrir
            {
                if (Ajustes.EsWhatsApp(wa.Dir) && await wa.Web.ExecuteScriptAsync(BuscaWhatsApp.Replace("'NUM'", "'" + num + "'")) == "\"ok\"") return;
                await Task.Delay(1000);
            }
        }

        async Task ImprimirFactura(string fac)
        {
            var one = pestanas.First(q => q.Fija && q.Inicio == Ajustes.OneView);
            string r = "sin-fila";
            if (one.Web != null && one.Mensaje == null) r = new JavaScriptSerializer().Deserialize<string>(await one.Web.ExecuteScriptAsync(TocaImprimir.Replace("('FAC')", "('" + fac + "')"))) ?? r;
            facImp = fac; desdeFila = true; horaImp = DateTime.Now;
            if (r == "ok") { Mostrar(one); return; }
            // No está a la vista: se lleva a OneView con el número copiado. Al tocar Imprimir allá, sigue igual.
            try { Clipboard.SetText(fac); } catch (System.Runtime.InteropServices.ExternalException) { }
            await Ir(one);
            Tira(one, (r == "sin-boton" ? "Esta lista no tiene el botón Imprimir. Abre la lista Facturación" : "Abre la lista Facturación donde salga") + " la " + fac + " y toca Imprimir. El número está copiado.", Gris("Ya está a la vista", async () => await Seguro(() => ImprimirFactura(fac))));
        }

        FlowLayoutPanel Tira(Pestana p, string texto, params Button[] botones)
        {
            QuitarTira(p);
            var f = new FlowLayoutPanel { Dock = DockStyle.Top, AutoSize = true, BackColor = Estilo.Dorado, Padding = new Padding(8, 6, 8, 6), Name = "tira" };
            f.Controls.Add(new Label { Text = texto, Font = Estilo.Letra(14), ForeColor = Color.Black, AutoSize = true, UseMnemonic = false, Anchor = AnchorStyles.Left, Margin = new Padding(3, 6, 14, 6) });
            f.Controls.AddRange(botones); f.Controls.Add(Gris("✕", () => Luego(() => QuitarTira(p))));
            p.Caja.Controls.Add(f); f.SendToBack(); return f;
        }
        static void QuitarTira(Pestana p) { if (p.Caja.IsDisposed) return; foreach (Control c in p.Caja.Controls.Find("tira", false)) c.Dispose(); }

        void BarraImprimir(Pestana n, string fac, bool fila)
        {
            void Fin(bool si) => Luego(async () => await Seguro(async () =>
            {
                Cerrar(n); if (fila) Mostrar(reporte);
                await EnReporte("jatImpresa('" + fac + "'," + (si ? "true" : "false") + "," + (fila ? "true" : "false") + ")");
            }));
            var sale = Estilo.Boton("Sí, ya está impresa", Estilo.Verde, Color.White, 15, () => Fin(true));
            var f = Tira(n, "Factura " + fac.Substring(16).TrimStart('0') + ": ¿salió bien el papel?", sale, Gris("No salió", () => Fin(false)), Gris("Imprimir otra vez", () => n.Web?.ShowPrintUI(CoreWebView2PrintDialogKind.Browser)));
            avisoImp = (Label)f.Controls[0]; Ojo();
        }
        void Ojo()
        {
            if (yaImp == null || avisoImp == null || avisoImp.IsDisposed) return;
            avisoImp.Text = "OJO: ya la imprimiste el " + yaImp + ". " + avisoImp.Text; avisoImp.ForeColor = Color.DarkRed; yaImp = null;
        }

        /// <summary>Cuando la factura termina de cargar, abre la impresora, salvo que la página ya lo haya hecho.</summary>
        void AbrirImpresora(Pestana n)
        {
            const string ver = "(function(){if(window.__jatImp)return 'ya';var t=document.body?document.body.innerText.trim():'';if(/session expired|sesi.n expirada/i.test(t))return 'ya';if(document.contentType==='application/pdf')return 'listo';return document.readyState==='complete'&&(t.length>40||document.querySelector('embed,object,iframe'))&&!/^procesando/i.test(t)?'listo':'no';})()";
            int seguidas = 0, veces = 0; bool ocupado = false; var t = new Timer { Interval = 700, Enabled = true };
            t.Tick += async (s, e) =>
            {
                if (ocupado) return;
                if (n.Caja.IsDisposed || n.Web == null || ++veces > 60) { t.Dispose(); return; }
                ocupado = true;
                try
                {
                    var r = await n.Web.ExecuteScriptAsync(ver);
                    if (r == "\"ya\"") { t.Dispose(); return; }
                    seguidas = r == "\"listo\"" ? seguidas + 1 : 0;
                    if (seguidas >= 2 && actual == n) { t.Dispose(); n.Web.ShowPrintUI(CoreWebView2PrintDialogKind.Browser); }
                }
                catch (Exception x) when (x is InvalidOperationException || x is System.Runtime.InteropServices.COMException || x is NullReferenceException) { t.Dispose(); }       // cerraron la ventana mientras tanto
                finally { ocupado = false; }
            };
        }

        // ------------------------------------------------------------ mensajes
        void Poner(Pestana p, Mensaje m)
        {
            Quitar(p); p.Mensaje = m; p.Caja.Controls.Add(m); m.BringToFront();
            if (p.Vista != null) p.Vista.Visible = false;
            Pintar();
        }
        void Quitar(Pestana p)
        {
            if (p.Mensaje == null) return;
            var m = p.Mensaje; p.Mensaje = null; if (p.Vista != null) p.Vista.Visible = true;
            Luego(() => m.Dispose());
        }
        static Button Oro(string t, Action a) => Estilo.Boton(t, Estilo.Dorado, Estilo.Azul, 15, a);
        static Button Gris(string t, Action a) => Estilo.Boton(t, Estilo.Claro, Color.Black, 15, a);

        void Bloquear(Pestana p, string url)
        {
            if (p.Caja.IsDisposed) return;
            var u = Ajustes.Dir(url); bool web = u != null && (u.Scheme == "http" || u.Scheme == "https");
            var b = new List<Button> { Oro("Volver", () => { bool vacia = p.Dir == null || p.Dir.Scheme == "about"; Quitar(p); if (!p.Fija && vacia) Cerrar(p); else if (vacia) Recargar(p); }) };
            if (web) b.Add(Gris("Abrir en mi navegador de siempre", () => { Afuera(u); bool vacia = p.Dir == null || p.Dir.Scheme == "about"; Quitar(p); if (!p.Fija && vacia) Cerrar(p); }));
            if (web && aj.Principal) b.Add(Gris("Permitir esta página", () => { Quitar(p); AgregarPagina(u.Host, u.GetLeftPart(UriPartial.Authority) + "/", url); }));
            Poner(p, new Mensaje("Esta página no es de Reporte JAT", (web ? u.Host : "Esa dirección") + "\n\nEl Navegador JAT solo abre las páginas del trabajo.", b.ToArray()));
        }
        static void Afuera(Uri u) { if (u != null && (u.Scheme == "http" || u.Scheme == "https")) Process.Start(new ProcessStartInfo(u.AbsoluteUri) { UseShellExecute = true }); }

        void SinConexion(Pestana p)
        {
            if (p.Caja.IsDisposed) return;
            if (p.Reporte) { Apagado(); return; }
            Poner(p, new Mensaje("No se pudo abrir " + p.Nombre, "Revisa el internet. Si las demás páginas sí abren, puede que esta esté fuera de servicio.", Oro("Intentar otra vez", () => Recargar(p))));
        }
        void Caida(Pestana p, CoreWebView2ProcessFailedKind k)
        {
            if (p.Caja.IsDisposed || k != CoreWebView2ProcessFailedKind.BrowserProcessExited && k != CoreWebView2ProcessFailedKind.RenderProcessExited && k != CoreWebView2ProcessFailedKind.RenderProcessUnresponsive) return;
            if (k == CoreWebView2ProcessFailedKind.BrowserProcessExited) Poner(p, new Mensaje("El navegador se detuvo", "Lo guardado en Reporte JAT está a salvo.", Oro("Abrir de nuevo", () => { Process.Start(new ProcessStartInfo(Application.ExecutablePath, "--espera") { UseShellExecute = false }); Environment.Exit(0); })));
            else Poner(p, new Mensaje(p.Nombre + " se detuvo", "Lo guardado en Reporte JAT está a salvo.", Oro("Abrir de nuevo", () => Recargar(p))));
        }
        void Recargar(Pestana p)
        {
            if (p?.Web == null) return;
            if (p.Reporte) { var t = Seguro(AbrirReporte); return; }
            bool vacia = p.Fija && (p.Dir == null || p.Dir.Scheme == "about" || p.Mensaje != null && !aj.Permitida(p.Dir));
            Quitar(p); if (vacia) p.Web.Navigate(p.Inicio); else p.Web.Reload();
        }

        // ------------------------------------------- Reporte JAT: espera y enciende
        async Task<bool> Contesta()
        {
            var u = Ajustes.Dir(aj.reporte);
            using (var c = new TcpClient())
            {
                var t = c.ConnectAsync(u.Host, u.Port);
                if (await Task.WhenAny(t, Task.Delay(1500)) != t) { var _ = t.ContinueWith(x => x.Exception); return false; }
                try { await t; return true; } catch (SocketException) { return false; }
            }
        }
        async Task AbrirReporte()
        {
            if (await Contesta())
            {
                reloj.Stop(); Quitar(reporte);
                if (aj.EsReporte(reporte.Dir)) reporte.Web.Reload(); else reporte.Web.Navigate(aj.reporte);
                return;
            }
            if (aj.Principal && File.Exists(ExeReporte) && !encendi)
            {
                encendi = true; Process.Start(new ProcessStartInfo(ExeReporte, "--oculto") { UseShellExecute = false, WorkingDirectory = Path.GetDirectoryName(ExeReporte) });
                Poner(reporte, new Mensaje("Encendiendo Reporte JAT…", "Espera unos segundos.")); reloj.Start(); return;
            }
            Apagado();
        }
        void Apagado()
        {
            var b = new List<Button>();
            if (aj.Principal && File.Exists(ExeReporte)) b.Add(Oro("Encender Reporte JAT", async () => { encendi = false; await Seguro(AbrirReporte); }));
            b.Add(Gris("Cambiar la dirección", CambiarDireccion));
            Poner(reporte, new Mensaje("Reporte JAT está apagado", aj.Principal && File.Exists(ExeReporte) ? "Enciéndelo y se abre solo." : "Lo busqué en " + aj.reporte + "\n\nRevisa que esté encendido en la computadora principal. Cuando conteste, se abre solo.\nSi esa no es su dirección, cámbiala: está en la ventana de Reporte JAT de esa computadora.", b.ToArray()));
            reloj.Start();
        }
        async Task Esperar()
        {
            if (probando || reporte.Web == null) return;
            probando = true;
            try { if (reporte.Mensaje == null) reloj.Stop(); else if (await Contesta()) { encendi = false; await AbrirReporte(); } }
            finally { probando = false; }
        }

        // --------------------------------------------------- los dos botones JAT
        async Task BotonJat()
        {
            var p = actual; if (p?.Web == null) return;
            if (reporte.Web == null || reporte.Mensaje != null || await reporte.Web.ExecuteScriptAsync("typeof jatRegistrar==='function'") != "true")
            { MessageBox.Show(this, "Primero abre Reporte JAT en su pestaña y vuelve a intentar.", "Navegador JAT"); return; }
            jat.Enabled = false;
            try
            {
                bool grm = Ajustes.EsGuiaTecnodigi(p.Dir), factura = !grm && Ajustes.EsOneView(p.Dir), msj = Ajustes.EsWhatsApp(p.Dir);
                var js = new JavaScriptSerializer { MaxJsonLength = int.MaxValue };
                var codigo = js.Deserialize<string>(await reporte.Web.ExecuteScriptAsync(msj ? "lectorWhatsApp()" : grm ? "llenaGRM()" : factura ? "favorito().slice(11)" : "decodeURIComponent(favoritoGuia().slice(11))"));
                if (msj)
                {
                    var m = await p.Web.ExecuteScriptAsync(codigo);               // null si no hay un chat abierto: la página ya lo dijo
                    if (m.StartsWith("[")) { QuitarTira(p); Mostrar(reporte); await reporte.Web.ExecuteScriptAsync("void jatMensajes(" + m + ")"); }
                    return;
                }
                if (!factura) { await p.Web.ExecuteScriptAsync(codigo); return; }
                var filas = await p.Web.ExecuteScriptAsync("(function(){var R=null;window.__jatNav=function(f){R=f;};try{" + codigo + ";}finally{delete window.__jatNav;}return R;})()");
                if (!filas.StartsWith("[")) return;                              // no había facturas: la página ya lo dijo
                if (aj.listaOneView != p.Web.Source) { aj.listaOneView = p.Web.Source; aj.Guardar(); }      // la lista que leerá solo
                Mostrar(reporte);
                await reporte.Web.ExecuteScriptAsync("void jatRegistrar(" + filas + ")");
            }
            finally { jat.Enabled = true; }
        }

        void Zoom(int d)
        {
            if (actual?.Vista == null) return;
            int z = Math.Max(50, Math.Min(250, (int)Math.Round(actual.Vista.ZoomFactor * 10) * 10 + d)); actual.Vista.ZoomFactor = z / 100.0;
            if (actual.Fija) { aj.zoom[actual.Nombre] = z; aj.Guardar(); }
        }

        void Pintar()
        {
            if (IsDisposed) return;
            foreach (var p in pestanas)
            {
                bool si = p == actual; p.Boton.BackColor = si ? Estilo.Dorado : Estilo.Azul2; p.Boton.ForeColor = si ? Estilo.Azul : Color.White;
                if (p.Boton.Tag is Button x) { x.BackColor = p.Boton.BackColor; x.ForeColor = p.Boton.ForeColor; }
            }
            var u = actual?.Dir; bool hay = actual?.Web != null && actual.Mensaje == null;
            atras.Enabled = hay && actual.Web.CanGoBack; adelante.Enabled = hay && actual.Web.CanGoForward; imprimir.Enabled = menos.Enabled = mas.Enabled = hay; recargar.Enabled = actual?.Web != null;
            direccion.Text = !hay || u == null || u.Scheme == "about" ? "" : "  " + u.Host;
            firma.Visible = !(hay && actual.Reporte);                            // Reporte JAT ya muestra la firma
            bool f = hay && Ajustes.EsOneView(u), g = hay && Ajustes.EsTransporte(u), m = hay && Ajustes.EsWhatsApp(u);
            jat.Text = m ? "JAT WhatsApp: leer facturas" : hay && Ajustes.EsGuiaTecnodigi(u) ? "JAT Guía: llenar la guía Tecnodigi" : f ? "JAT Facturas: pasar al Reporte" : "JAT Guía: llenar la guía"; jat.Visible = f || g || m;
            direccion.Visible = !(f || g || m) || ClientSize.Width > 1150 * DeviceDpi / 96;          // en pantalla chica gana el botón
        }

        // ------------------------------------------------------------- ajustes
        void AbrirMenu()
        {
            var m = new ContextMenuStrip { Font = Estilo.Letra(13, false), ShowImageMargin = false };
            void Op(string t, Action a) => m.Items.Add(t, null, (s, e) => a());
            Op("Páginas permitidas", VerPaginas); Op("Enlace del Excel en línea", () => { var p = pestanas.First(q => q.Excel); if (PedirExcel(p)) { var t = Seguro(() => Ir(p, p.Inicio)); } });
            Op("Dirección de Reporte JAT", CambiarDireccion);
            Op(aj.autoOneView ? "Traer facturas de OneView solas: PRENDIDO (tocar para apagar)" : "Traer facturas de OneView solas: APAGADO (tocar para prender)", () => Luego(async () => await Seguro(async () => { aj.autoOneView = !aj.autoOneView; aj.Guardar(); await Vigia(true); })));
            if (actual?.Dir != null && actual.Dir.Scheme.StartsWith("http")) Op("Abrir esta página en mi navegador de siempre", () => Afuera(actual.Dir));
            Op("Cerrar mis sesiones de las páginas", async () => { if (MessageBox.Show(this, "Tendrás que volver a entrar a OneView, LAAR, Servientrega y WhatsApp, y se olvidan las claves guardadas en este navegador.\n\n¿Continuar?", "Navegador JAT", MessageBoxButtons.OKCancel) == DialogResult.OK) await Seguro(async () => { await reporte.Web.Profile.ClearBrowsingDataAsync(); foreach (var p in pestanas.Where(q => q.Web != null).ToList()) Recargar(p); }); });
            m.Show(menu, new Point(0, menu.Height));
        }

        bool PedirExcel(Pestana p)
        {
            var r = Pregunta.Hacer(this, "Excel en línea", "Pega el enlace que compartes con los compañeros de ventas. Solo se pide una vez.", "Guardar", ("Enlace", p.Inicio));
            if (r == null) return false;
            var url = Ajustes.ArreglarPagina(r[0]);
            if (url == null || !Ajustes.EsMicrosoft(Ajustes.Dir(url))) { MessageBox.Show(this, "Ese no parece un enlace de OneDrive o Excel. Cópialo otra vez desde Compartir.", "Navegador JAT"); return false; }
            p.Inicio = aj.excel = url; aj.Guardar(); return true;
        }
        void CambiarDireccion()
        {
            var r = Pregunta.Hacer(this, "Dirección de Reporte JAT", "Está en la ventana de Reporte JAT de la computadora principal. Ejemplo: 192.168.1.20:8770\nEn la computadora principal es 127.0.0.1", "Guardar", ("Dirección", aj.reporte));
            if (r == null) return;
            var d = Ajustes.ArreglarReporte(r[0]);
            if (d == null) { MessageBox.Show(this, "Esa dirección no está completa.", "Navegador JAT"); return; }
            aj.reporte = reporte.Inicio = d; aj.Guardar(); Mostrar(reporte); var t = Seguro(AbrirReporte);
        }
        void AgregarPagina(string nombre, string url, string abrir = null)
        {
            var r = Pregunta.Hacer(this, "Agregar una página", "Tendrá su propio botón arriba.", "Agregar", ("Nombre", nombre), ("Dirección", url));
            if (r == null) return;
            var d = Ajustes.ArreglarPagina(r[1]); var n = Corto(r[0]);
            if (d == null || n == "") { MessageBox.Show(this, "Falta el nombre o la dirección no está completa.", "Navegador JAT"); return; }
            if (pestanas.Any(q => q.Fija && string.Equals(q.Nombre, n, StringComparison.CurrentCultureIgnoreCase))) { MessageBox.Show(this, "Ya hay una página con ese nombre.", "Navegador JAT"); return; }
            aj.extras.Add(new Pagina { nombre = n, url = d }); aj.Guardar();
            var p = new Pestana { Nombre = n, Inicio = d, Fija = true }; Agregar(p); var t = Seguro(() => Ir(p, abrir ?? d));
        }
        void VerPaginas()
        {
            using (var f = new Form { Text = "Navegador JAT", FormBorderStyle = FormBorderStyle.FixedDialog, MaximizeBox = false, MinimizeBox = false, StartPosition = FormStartPosition.CenterParent, BackColor = Color.White, AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink, Padding = new Padding(22), ShowInTaskbar = false })
            {
                var t = new TableLayoutPanel { AutoSize = true, ColumnCount = 2 }; f.Controls.Add(t);
                void Fila(Control a, Control b = null) { int n = t.RowCount++; a.Margin = new Padding(3, 5, 18, 5); t.Controls.Add(a, 0, n); if (b != null) t.Controls.Add(b, 1, n); else t.SetColumnSpan(a, 2); }
                Label L(string x, float z, bool n) => new Label { Text = x, Font = Estilo.Letra(z, n), AutoSize = true, MaximumSize = new Size(640 * DeviceDpi / 96, 0), UseMnemonic = false };
                Fila(L("Páginas permitidas", 19, true)); Fila(L("Siempre: Reporte JAT, OneView, LAAR, Servientrega, WhatsApp y el Excel en línea de Microsoft.", 13, false));
                Action despues = null;
                if (aj.Principal)
                {
                    foreach (var x in aj.extras.ToList()) Fila(L(x.nombre + "\n" + x.url, 13, true), Gris("Quitar", () => { despues = () => QuitarPagina(x); f.Close(); }));
                    Fila(Oro("Agregar una página", () => { despues = () => AgregarPagina("", ""); f.Close(); }), Gris("Cerrar", f.Close));
                }
                else { Fila(L("Las demás se agregan solo en la computadora principal.", 13, false)); Fila(Gris("Cerrar", f.Close)); }
                f.ShowDialog(this); despues?.Invoke();
            }
        }
        void QuitarPagina(Pagina x)
        {
            aj.extras.Remove(x); aj.Guardar();
            var p = pestanas.FirstOrDefault(q => q.Fija && q.Nombre == x.nombre && q.Inicio == x.url); if (p != null) Cerrar(p);
        }
    }
}
