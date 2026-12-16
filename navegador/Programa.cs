using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Threading;
using System.Windows.Forms;

namespace NavegadorJat
{
    static class Programa
    {
        public static string Version => Assembly.GetExecutingAssembly().GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion ?? "0.0.0";

        [STAThread]
        static int Main(string[] args)
        {
            AppDomain.CurrentDomain.AssemblyResolve += (s, e) =>
            {
                var b = Recurso(new AssemblyName(e.Name).Name + ".dll");
                return b == null ? null : Assembly.Load(b);
            };
            if (Array.IndexOf(args, "--prueba") >= 0) return Pruebas.Correr();
            if (Array.IndexOf(args, "--espera") >= 0) Thread.Sleep(2500);          // el anterior se está cerrando
            // Uno solo a la vez: la segunda vez solo trae al frente el que ya está abierto.
            using (var aviso = new EventWaitHandle(false, EventResetMode.AutoReset, "NavegadorJAT.mostrar", out bool primero))
            {
                if (!primero) { aviso.Set(); return 0; }
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException);
                Application.ThreadException += (s, e) => Anotar(e.Exception);      // un fallo suelto se anota y no cierra las pestañas
                try { return Abrir(aviso); }
                catch (Exception e) { Anotar(e); return 1; }                      // Reporte JAT lo nota y abre el navegador de siempre
            }
        }

        [MethodImpl(MethodImplOptions.NoInlining)]
        static int Abrir(EventWaitHandle aviso)
        {
            var dir = Path.Combine(Ajustes.Carpeta, "motor");
            Directory.CreateDirectory(dir);
            var dll = Path.Combine(dir, "WebView2Loader.dll");
            var b = Recurso("WebView2Loader.dll");
            if (!File.Exists(dll) || new FileInfo(dll).Length != b.Length) File.WriteAllBytes(dll, b);
            Microsoft.Web.WebView2.Core.CoreWebView2Environment.SetLoaderDllFolderPath(dir);
            var aj = Ajustes.Leer();
            try { Microsoft.Web.WebView2.Core.CoreWebView2Environment.GetAvailableBrowserVersionString(); }
            catch (Exception)
            {
                MessageBox.Show("A esta computadora le falta una pieza de Microsoft (WebView2) para el Navegador JAT.\n\nAbro Reporte JAT en tu navegador de siempre.", "Navegador JAT");
                Process.Start(aj.reporte);
                return 0;
            }
            var v = new Ventana(aj);
            ThreadPool.RegisterWaitForSingleObject(aviso, (o, t) => { try { v.BeginInvoke((Action)v.AlFrente); } catch (InvalidOperationException) { } }, null, -1, false);
            Application.Run(v);
            return v.Fallo ? 1 : 0;
        }

        static byte[] Recurso(string n)
        {
            using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream(n))
            {
                if (s == null) return null;
                var m = new MemoryStream(); s.CopyTo(m); return m.ToArray();
            }
        }

        public static void Anotar(Exception e)
        {
            try
            {
                Directory.CreateDirectory(Ajustes.Carpeta);
                var r = Path.Combine(Ajustes.Carpeta, "errores.log");
                if (File.Exists(r) && new FileInfo(r).Length > 500000) File.Delete(r);
                File.AppendAllText(r, $"[{DateTime.Now:yyyy-MM-dd HH:mm:ss}] {Version} {e}\r\n");
            }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
    }
}
