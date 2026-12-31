using System;
using System.IO;

namespace NavegadorJat
{
    /// <summary>NavegadorJAT.exe --prueba: revisa las reglas sin abrir ventanas. Deja el resultado en pruebas.txt.</summary>
    static class Pruebas
    {
        static int bien, mal; static string log = "";
        static void Ok(string n, bool c) { if (c) bien++; else { mal++; log += "FALLA: " + n + "\r\n"; } }

        public static int Correr()
        {
            var a = new Ajustes();
            foreach (var x in new[] { "http://127.0.0.1:8770/", "http://127.0.0.1:8770/#guia", Ajustes.OneView, Ajustes.Laar, Ajustes.Servi, "https://laarcourier.com/", "HTTPS://FENIX.LaarCourier.com/x",
                "https://1drv.ms/x/s!abc", "https://login.live.com/", "https://login.microsoftonline.com/", "https://empresa.sharepoint.com/a", "https://web.whatsapp.com/", "about:blank", "blob:http://oneview.lavictoria.ec:8080/1-2" })
                Ok("debe abrir " + x, a.Permitida(Ajustes.Dir(x)));
            foreach (var x in new[] { "https://google.com/", "http://127.0.0.1:9999/", "http://localhost:8770/", "https://laarcourier.com.malo.com/", "https://malolaarcourier.com/", "https://malo.com/?u=laarcourier.com", "https://laarcourier.com@malo.com/",
                "file:///C:/Windows/win.ini", "javascript:alert(1)", "data:text/html,x", "about:config", "ftp://laarcourier.com/", "edge://settings", "https://1drv.ms.malo.com", "https://web.whatsapp.com.malo.com/", "http://web.whatsapp.com/", "https://wa.me/1", "", "nada" })
                Ok("no debe abrir " + x, !a.Permitida(Ajustes.Dir(x)));
            Ok("puente solo transporte", Ajustes.EsTransporte(Ajustes.Dir(Ajustes.Servi)) && !Ajustes.EsTransporte(Ajustes.Dir(Ajustes.OneView)) && !Ajustes.EsTransporte(Ajustes.Dir("https://malolaarcourier.com/")));
            Ok("guía Tecnodigi", Ajustes.EsGuiaTecnodigi(Ajustes.Dir(Ajustes.OneView + "Inventario/GuiaRemision.do?a=1")) && !Ajustes.EsGuiaTecnodigi(Ajustes.Dir(Ajustes.OneView + "Inventario/ListaGuiasRemision.do")) && !Ajustes.EsGuiaTecnodigi(Ajustes.Dir("https://malo.com/GuiaRemision.do")));
            Ok("factura", Ajustes.Factura("imprimir:FAC-000-001-101- 000031645 ") == "FAC-000-001-101-000031645" && Ajustes.Factura("EGR-000-001-101-000031645") == null && Ajustes.Factura("');alert(1)//") == null && Ajustes.Factura(null) == null);
            a.extras.Add(new Pagina { nombre = "SRI", url = "https://srienlinea.sri.gob.ec/" });
            Ok("página agregada", a.Permitida(Ajustes.Dir("https://srienlinea.sri.gob.ec/x")) && !a.Permitida(Ajustes.Dir("https://otra.gob.ec/")));
            foreach (var x in new[] { "192.168.1.20", "192.168.1.20:8770", "http://192.168.1.20:8770", " http://192.168.1.20:8770/#reporte " })
                Ok("dirección " + x, Ajustes.ArreglarReporte(x) == "http://192.168.1.20:8770/");
            Ok("otro puerto", Ajustes.ArreglarReporte("http://pc-jorge:9000/") == "http://pc-jorge:9000/");
            foreach (var x in new[] { "", "   ", "hola mundo", "file:///c:/x", "http://", null }) Ok("dirección mala " + x, Ajustes.ArreglarReporte(x) == null);
            Ok("página sin https", Ajustes.ArreglarPagina("sri.gob.ec") == "https://sri.gob.ec/"); Ok("página mala", Ajustes.ArreglarPagina("javascript:alert(1)") == null && Ajustes.ArreglarPagina("sri") == null);
            // guardar, dañar y recuperar del respaldo
            var d = Path.Combine(Path.GetTempPath(), "navjat" + Guid.NewGuid().ToString("N"));
            Environment.SetEnvironmentVariable("NAVEGADOR_JAT_DATOS", Path.Combine(d, "a")); Environment.SetEnvironmentVariable("NAVEGADOR_JAT_DOCS", Path.Combine(d, "b"));
            a.excel = "https://1drv.ms/x/ñ"; a.zoom["OneView"] = 130; a.Guardar(); a.Guardar();
            var b = Ajustes.Leer(); Ok("guarda y lee", b.excel == a.excel && b.zoom["OneView"] == 130 && b.extras.Count == 1);
            File.WriteAllText(Path.Combine(d, "a", "ajustes.json"), "{dañado"); Ok("si se daña usa el respaldo", Ajustes.Leer().excel == a.excel);
            Directory.Delete(Path.Combine(d, "a"), true); Ok("si se borra usa el respaldo", Ajustes.Leer().excel == a.excel);
            Directory.Delete(d, true); Ok("sin nada empieza limpio", Ajustes.Leer().reporte == "http://127.0.0.1:8770/" && Ajustes.Leer().Principal);
            File.WriteAllText("pruebas.txt", log + $"{bien} pruebas bien, {mal} mal\r\n");
            return mal;
        }
    }
}
