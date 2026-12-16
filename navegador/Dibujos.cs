using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Linq;
using System.Windows.Forms;

namespace NavegadorJat
{
    /// <summary>Colores, botones, mensajes y la firma. Letra grande en todo.</summary>
    static class Estilo
    {
        public static readonly Color Azul = ColorTranslator.FromHtml("#0B2545"), Azul2 = ColorTranslator.FromHtml("#1D3F6E"), Dorado = ColorTranslator.FromHtml("#F2B705"), Verde = ColorTranslator.FromHtml("#0B7A3B"), Claro = ColorTranslator.FromHtml("#EEF2F7");
        public static Font Letra(float t, bool negrita = true) => new Font("Segoe UI", t, negrita ? FontStyle.Bold : FontStyle.Regular);

        public static Button Boton(string texto, Color fondo, Color letra, float t, Action al)
        {
            var b = new Button { Text = texto, BackColor = fondo, ForeColor = letra, Font = Letra(t), FlatStyle = FlatStyle.Flat, AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink, Padding = new Padding(8, 3, 8, 3), Margin = new Padding(3), Cursor = Cursors.Hand, UseMnemonic = false, TabStop = true };
            b.FlatAppearance.BorderSize = 0;
            if (al != null) b.Click += (s, e) => al();
            return b;
        }
    }

    /// <summary>Mensaje a pantalla completa dentro de una pestaña, con sus botones.</summary>
    sealed class Mensaje : TableLayoutPanel
    {
        public Mensaje(string titulo, string texto, params Button[] botones)
        {
            Dock = DockStyle.Fill; BackColor = Color.White; ColumnCount = 3; RowCount = 5;
            ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 15)); ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 70)); ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 15));
            RowStyles.Add(new RowStyle(SizeType.Percent, 35)); for (int i = 0; i < 3; i++) RowStyles.Add(new RowStyle(SizeType.AutoSize)); RowStyles.Add(new RowStyle(SizeType.Percent, 65));
            Controls.Add(new Label { Text = titulo, Font = Estilo.Letra(24), ForeColor = Estilo.Azul, AutoSize = true, UseMnemonic = false, Anchor = AnchorStyles.Left | AnchorStyles.Right }, 1, 1);
            Controls.Add(new Label { Text = texto, Font = Estilo.Letra(15, false), ForeColor = Color.Black, AutoSize = true, UseMnemonic = false, Margin = new Padding(3, 12, 3, 18), Anchor = AnchorStyles.Left | AnchorStyles.Right }, 1, 2);
            var f = new FlowLayoutPanel { AutoSize = true, Dock = DockStyle.Fill };
            f.Controls.AddRange(botones); Controls.Add(f, 1, 3);
        }
    }

    sealed class Firma : Control
    {
        public Firma() { DoubleBuffered = true; BackColor = Color.White; Font = Estilo.Letra(9.5f, false); AccessibleName = "JanOceans"; }
        protected override void OnPaint(PaintEventArgs e)
        {
            var g = e.Graphics; g.SmoothingMode = SmoothingMode.AntiAlias;
            float s = DeviceDpi / 96f, m = Height / 2f, x = 10 * s;
            using (var p = new Pen(ColorTranslator.FromHtml("#16A34A"), 2.4f * s) { StartCap = LineCap.Round, EndCap = LineCap.Round })
                foreach (var y in new[] { m - 4 * s, m + 4 * s })
                    g.DrawCurve(p, Enumerable.Range(0, 8).Select(i => new PointF(x + i * 6 * s, y + (i % 2 == 0 ? 2.2f : -2.2f) * s)).ToArray(), 0.6f);
            x += 50 * s;
            using (var n = Estilo.Letra(11))
            {
                foreach (var (t, c, f) in new[] { ("Jan", Estilo.Verde, n), ("Oceans", Color.Black, n), ("    JAT – Jorge Andrés Toledo · Cuenca, Ecuador · diciembre 2026 · versión " + Programa.Version, Color.Black, Font) })
                {
                    var z = TextRenderer.MeasureText(g, t, f, Size.Empty, TextFormatFlags.NoPadding);
                    TextRenderer.DrawText(g, t, f, new Point((int)x, (int)(m - z.Height / 2f)), c, TextFormatFlags.NoPadding);
                    x += z.Width;
                }
            }
        }
    }

    /// <summary>Pregunta con una o varias casillas. Devuelve null si se cancela.</summary>
    static class Pregunta
    {
        public static string[] Hacer(IWin32Window padre, string titulo, string texto, string aceptar, params (string rotulo, string valor)[] casillas)
        {
            using (var f = new Form { Text = "Navegador JAT", FormBorderStyle = FormBorderStyle.FixedDialog, MaximizeBox = false, MinimizeBox = false, StartPosition = FormStartPosition.CenterParent, BackColor = Color.White, AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink, ShowInTaskbar = false, Padding = new Padding(22) })
            {
                int ancho = 640 * f.DeviceDpi / 96;
                var t = new FlowLayoutPanel { FlowDirection = FlowDirection.TopDown, AutoSize = true, WrapContents = false };
                t.Controls.Add(new Label { Text = titulo, Font = Estilo.Letra(19), ForeColor = Estilo.Azul, AutoSize = true, MaximumSize = new Size(ancho, 0), UseMnemonic = false });
                t.Controls.Add(new Label { Text = texto, Font = Estilo.Letra(13, false), AutoSize = true, MaximumSize = new Size(ancho, 0), UseMnemonic = false, Margin = new Padding(3, 8, 3, 12) });
                var cajas = new List<TextBox>();
                foreach (var (rotulo, valor) in casillas)
                {
                    t.Controls.Add(new Label { Text = rotulo, Font = Estilo.Letra(13), AutoSize = true, UseMnemonic = false });
                    var c = new TextBox { Text = valor, Font = Estilo.Letra(15, false), Width = ancho, AccessibleName = rotulo, Margin = new Padding(3, 2, 3, 12) };
                    cajas.Add(c); t.Controls.Add(c);
                }
                var b = new FlowLayoutPanel { AutoSize = true };
                var si = Estilo.Boton(aceptar, Estilo.Dorado, Estilo.Azul, 15, null); si.DialogResult = DialogResult.OK;
                var no = Estilo.Boton("Cancelar", Estilo.Claro, Color.Black, 15, null); no.DialogResult = DialogResult.Cancel;
                b.Controls.Add(si); b.Controls.Add(no); t.Controls.Add(b);
                f.Controls.Add(t); f.AcceptButton = si; f.CancelButton = no;
                return f.ShowDialog(padre) == DialogResult.OK ? cajas.Select(c => c.Text.Trim()).ToArray() : null;
            }
        }
    }
}
