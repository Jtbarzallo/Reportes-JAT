using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Web.Script.Serialization;

namespace NavegadorJat
{
    public sealed class Pagina
    {
        public string nombre { get; set; } = "";
        public string url { get; set; } = "";
    }

    /// <summary>Lo que se recuerda, y la regla de qué páginas se pueden abrir.</summary>
    public sealed class Ajustes
    {
        public string reporte { get; set; } = "http://127.0.0.1:8770/";
        public string excel { get; set; } = "";
        public List<Pagina> extras { get; set; } = new List<Pagina>();
        public Dictionary<string, int> zoom { get; set; } = new Dictionary<string, int>();
        // Traer facturas de OneView solas: la lista que se lee (la última donde JAT Facturas encontró facturas) y si está prendido.
        public string listaOneView { get; set; } = "";
        public bool autoOneView { get; set; } = true;

        public const string OneView = "http://oneview.lavictoria.ec:8080/OneView/";
        public const string Laar = "https://fenix.laarcourier.com/Operaciones/View/Guias/Crear_Guias.aspx";
        public const string Servi = "https://servicli.servientrega.com.ec/Formularios/ImprimirGuiaA4.aspx";
        public const string WhatsApp = "https://web.whatsapp.com/";
        // El entorno de Reporte JAT. Cada nombre vale para el sitio y sus partes (fenix.laarcourier.com).
        static readonly string[] Trabajo = { "lavictoria.ec", "laarcourier.com", "servientrega.com.ec" };
        // El Excel en línea y la entrada a la cuenta de Microsoft.
        static readonly string[] Microsoft = { "1drv.ms", "onedrive.com", "live.com", "office.com", "sharepoint.com", "microsoftonline.com", "microsoft.com", "cloud.microsoft" };

        // ------------------------------------------------------------ reglas
        public static Uri Dir(string t) => Uri.TryCreate((t ?? "").Trim(), UriKind.Absolute, out var u) ? u : null;
        static string Sitio(Uri u) => u.IdnHost.ToLowerInvariant().TrimEnd('.');
        static bool Web(Uri u) => u != null && (u.Scheme == "http" || u.Scheme == "https");
        static bool Es(string host, string dominio) => host == dominio || host.EndsWith("." + dominio, StringComparison.Ordinal);

        public bool EsReporte(Uri u)
        {
            var r = Dir(reporte);
            return Web(u) && r != null && u.Scheme == r.Scheme && u.Port == r.Port && Sitio(u) == Sitio(r);
        }
        public static bool EsOneView(Uri u) => Web(u) && Es(Sitio(u), "lavictoria.ec");
        // FAC-000-001-101-000031645, aunque venga con espacios o dentro de otro texto
        public static string Factura(string t)
        {
            var m = System.Text.RegularExpressions.Regex.Match(System.Text.RegularExpressions.Regex.Replace(t ?? "", @"\s+", ""), @"FAC-\d{3}-\d{3}-\d{3}-\d{9}(?!\d)");
            return m.Success ? m.Value : null;
        }
        public static bool EsTransporte(Uri u) => Web(u) && (Es(Sitio(u), "laarcourier.com") || Es(Sitio(u), "servientrega.com.ec"));
        // La hoja de una guía de remisión de OneView (la "guía Tecnodigi"); la lista de guías no cuenta.
        public static bool EsGuiaTecnodigi(Uri u) => EsOneView(u) && u.AbsolutePath.EndsWith("/GuiaRemision.do", StringComparison.OrdinalIgnoreCase);
        public static bool EsWhatsApp(Uri u) => Web(u) && u.Scheme == "https" && Sitio(u) == "web.whatsapp.com";
        public static bool EsMicrosoft(Uri u) => Web(u) && Microsoft.Any(d => Es(Sitio(u), d));
        public bool Principal { get { var r = Dir(reporte); return r != null && r.IsLoopback; } }

        public bool Permitida(Uri u)
        {
            if (u == null) return false;
            if (u.Scheme == "about") return u.AbsolutePath == "blank";          // ventanas de impresión de OneView
            if (u.Scheme == "blob") return true;                                 // documentos que arma una página ya permitida
            if (!Web(u)) return false;
            var s = Sitio(u);
            return EsReporte(u) || Trabajo.Any(d => Es(s, d)) || EsMicrosoft(u) || EsWhatsApp(u) || extras.Any(x => Web(Dir(x.url)) && Es(s, Sitio(Dir(x.url))));
        }

        /// <summary>Acepta lo que escribe una persona: 192.168.1.20, 192.168.1.20:8770 o la dirección completa.</summary>
        public static string ArreglarReporte(string t)
        {
            t = (t ?? "").Trim();
            if (t == "" || t.Any(char.IsWhiteSpace)) return null;
            bool con = t.Contains("://");
            var u = Dir(con ? t : "http://" + t);
            if (!Web(u) || u.UserInfo != "") return null;
            var resto = t.Substring(con ? t.IndexOf("://") + 3 : 0).Split('/')[0];
            int puerto = resto.Contains(":") ? u.Port : 8770;
            return $"{u.Scheme}://{u.Host}:{puerto}/";
        }
        public static string ArreglarPagina(string t)
        {
            t = (t ?? "").Trim();
            if (t == "" || t.Any(char.IsWhiteSpace)) return null;
            var u = Dir(t.Contains("://") ? t : "https://" + t);
            return Web(u) && u.UserInfo == "" && (u.Host.Contains(".") || u.IsLoopback) ? u.AbsoluteUri : null;
        }

        // ------------------------------------------- guardar, con respaldo
        public static string Carpeta => Environment.GetEnvironmentVariable("NAVEGADOR_JAT_DATOS")
            ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "NavegadorJAT");
        static string Archivo => Path.Combine(Carpeta, "ajustes.json");
        static string Respaldo => Path.Combine(Environment.GetEnvironmentVariable("NAVEGADOR_JAT_DOCS")
            ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments), "Reporte JAT"), "Navegador JAT (respaldo).json");

        public static Ajustes Leer()
        {
            foreach (var r in new[] { Archivo, Respaldo })
                try
                {
                    if (!File.Exists(r)) continue;
                    var a = new JavaScriptSerializer().Deserialize<Ajustes>(File.ReadAllText(r));
                    if (a == null || ArreglarReporte(a.reporte) == null) continue;
                    a.reporte = ArreglarReporte(a.reporte);
                    a.excel = a.excel ?? "";
                    a.listaOneView = EsOneView(Dir(a.listaOneView)) ? a.listaOneView : "";
                    a.zoom = a.zoom ?? new Dictionary<string, int>();
                    a.extras = (a.extras ?? new List<Pagina>()).Where(x => x != null && ArreglarPagina(x.url) != null && !string.IsNullOrWhiteSpace(x.nombre)).ToList();
                    return a;
                }
                catch (Exception e) { Programa.Anotar(e); }          // dañado: se usa el respaldo
            return new Ajustes();
        }

        public void Guardar()
        {
            var t = new JavaScriptSerializer().Serialize(this);
            foreach (var r in new[] { Archivo, Respaldo })
                try
                {
                    Directory.CreateDirectory(Path.GetDirectoryName(r));
                    File.WriteAllText(r + ".tmp", t);
                    if (File.Exists(r)) File.Replace(r + ".tmp", r, null); else File.Move(r + ".tmp", r);
                }
                catch (Exception e) { Programa.Anotar(e); }
        }
    }
}
