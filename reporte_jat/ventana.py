import os
"""Ventana pequeña que muestra que el programa está encendido."""
import http.client, json, subprocess, sys, threading, traceback, webbrowser

from . import sistema
from .servidor import App, crear

AZUL, DORADO, VERDE = "#0B2545", "#F2B705", "#0B7A3B"


def ya_encendido():
    try:
        c = http.client.HTTPConnection("127.0.0.1", sistema.PUERTO, timeout=3)
        c.request("GET", "/api/yo", headers={"X-JAT": "1", "Host": f"127.0.0.1:{sistema.PUERTO}"})
        r = c.getresponse(); d = r.read()
        if not r.getheader("Server", "").startswith("ReporteJAT"):
            return None
        return json.loads(d).get("version", "0.0.0")
    except (OSError, ValueError, http.client.HTTPException):
        return None


def abrir(direccion, esperar=False):
    """Abre el Navegador JAT. Si no está o falla al empezar, abre el navegador de siempre."""
    try:
        exe = sistema.navegador()
        p = exe and subprocess.Popen([exe], env=sistema.entorno_limpio())
    except Exception:
        sistema.anotar_error(traceback.format_exc())
        p = None
    if not p:
        return webbrowser.open(direccion)

    def cuidar():
        try:
            if p.wait(timeout=12):
                sistema.anotar_error(f"El Navegador JAT se cerró con {p.returncode}")
                webbrowser.open(direccion)
        except subprocess.TimeoutExpired:
            pass                                 # sigue abierto: todo bien
    if esperar:
        cuidar()
    else:
        threading.Thread(target=cuidar, daemon=True).start()


def principal():
    direccion = f"http://127.0.0.1:{sistema.PUERTO}/"
    oculto = "--oculto" in sys.argv
    otra = ya_encendido()
    if otra and sistema._v(otra) >= sistema._v(sistema.VERSION):
        abrir(direccion, esperar=True)
        return
    import tkinter as tk
    from tkinter import messagebox
    v = tk.Tk(); v.withdraw(); v.title("Reporte JAT")
    try: v._sello = tk.PhotoImage(file=os.path.join(os.path.dirname(os.path.abspath(__file__)), "sello.png")); v.iconphoto(True, v._sello)   # 🔴 sello de cera
    except Exception: pass
    while otra:             # abrió la versión nueva con la anterior todavía encendida
        if not messagebox.askretrycancel("Reporte JAT", f"La versión anterior ({otra}) sigue abierta.\n\nCierra su ventana y toca Reintentar."):
            return
        otra = ya_encendido()
    try:
        if sistema.instalarse():
            return
    except Exception:       # si no se pudo instalar, igual funciona desde donde está
        sistema.anotar_error(traceback.format_exc())
    try:
        app = App()
        srv = crear(app)
    except Exception:
        sistema.anotar_error(traceback.format_exc())
        messagebox.showerror("Reporte JAT", "No pudo encender. El detalle quedó en:\n" + sistema.carpeta_datos() + "\\errores.log")
        raise SystemExit(1)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    threading.Thread(target=app.vigilar, daemon=True).start()

    v.configure(bg="white"); v.resizable(False, False)
    f = "Segoe UI"
    tk.Label(v, text="Reporte JAT", bg=AZUL, fg="white", font=(f, 24, "bold"), padx=28, pady=14, anchor="w").pack(fill="x")
    c = tk.Frame(v, bg="white", padx=28, pady=18); c.pack(fill="both")
    tk.Label(c, text="● Encendido", bg="white", fg=VERDE, font=(f, 18, "bold")).pack(anchor="w")
    tk.Label(c, text="Déjalo abierto mientras tú o tus compañeros lo usen.", bg="white", fg="black", font=(f, 13)).pack(anchor="w", pady=(0, 14))
    tk.Button(c, text="Abrir el reporte", bg=DORADO, fg=AZUL, font=(f, 17, "bold"), relief="flat", padx=20, pady=8,
              cursor="hand2", command=lambda: abrir(direccion)).pack(fill="x")
    tk.Button(c, text="Abrir en mi navegador de siempre", bg="#EEF2F7", fg="black", font=(f, 13), relief="flat", pady=4,
              cursor="hand2", command=lambda: webbrowser.open(direccion)).pack(fill="x", pady=(8, 0))
    tk.Label(c, text="Tus compañeros entran desde su navegador a:", bg="white", fg="black", font=(f, 13)).pack(anchor="w", pady=(18, 0))
    dirs = tk.Entry(c, font=(f, 17, "bold"), fg=AZUL, relief="solid", bd=1, justify="center")
    dirs.insert(0, sistema.mi_direccion()); dirs.configure(state="readonly", readonlybackground="white"); dirs.pack(fill="x", ipady=6)
    if sistema.WIN:
        con = tk.BooleanVar(value=sistema.abre_con_windows())
        tk.Checkbutton(c, text="Encender junto con Windows", variable=con, bg="white", activebackground="white", font=(f, 13),
                       command=lambda: sistema.poner_con_windows(con.get())).pack(anchor="w", pady=(14, 0))
    nuevo = tk.Button(c, bg=VERDE, fg="white", font=(f, 14, "bold"), relief="flat", pady=6, cursor="hand2")

    def cerrar(preguntar=True):
        if preguntar and not messagebox.askokcancel("Cerrar Reporte JAT", "Se hará un respaldo y se apagará.\nTus compañeros no podrán entrar hasta que lo abras de nuevo.", parent=v):
            return
        v.withdraw(); v.update()
        app.vivo = False
        try:
            app.respaldo_completo()
            app.sinc.ciclo(ya=True)
        except Exception:
            sistema.anotar_error(traceback.format_exc())
        app.base.cerrar()
        v.destroy()

    def tocar():
        if app.act["estado"] == "hay" or app.act.get("version") and app.act["estado"] == "mal":
            try:
                app.actualizar()
            except Exception as e:
                messagebox.showinfo("Reporte JAT", str(e), parent=v)
        elif app.act["estado"] not in ("buscando", "bajando", "cerrando"):
            app.act = {"estado": "buscando"}
            threading.Thread(target=app.buscar_act, args=(True,), daemon=True).start()

    nuevo.configure(command=tocar); nuevo.pack(fill="x", pady=(14, 0))

    def mirar():
        if app.debe_cerrar:
            return cerrar(False)
        a = app.act; e, n = a["estado"], a.get("version")
        t = {"buscando": "Buscando…", "aldia": "Estás al día. Buscar otra vez", "hay": f"Actualizar a la versión {n}", "bajando": f"Descargando… {a.get('avance', 0)} %",
             "cerrando": "Reiniciando…", "mal": "No se pudo. Tocar para intentar otra vez"}.get(e, "Buscar actualizaciones")
        if nuevo["text"] != t:
            nuevo.configure(text=t, bg=VERDE if n else "#EEF2F7", fg="white" if n else "black")
        v.after(500, mirar)

    mirar()
    p = tk.Frame(v, bg="white", padx=28); p.pack(fill="x", pady=(0, 16))
    o = tk.Canvas(p, width=58, height=24, bg="white", highlightthickness=0); o.pack(side="left")
    for y in (8, 17):
        o.create_line([z for i in range(8) for z in (3 + i * 7, y + (-4 if i % 2 else 4))], fill="#16A34A", width=3, smooth=True, capstyle="round")
    tk.Label(p, text="Jan", bg="white", fg=VERDE, font=(f, 13, "bold"), padx=0).pack(side="left")
    tk.Label(p, text="Oceans", bg="white", fg="black", font=(f, 13, "bold"), padx=0).pack(side="left")
    tk.Label(p, text=f"JAT – Jorge Andrés Toledo · Cuenca, Ecuador\ndiciembre 2026 · versión {sistema.VERSION}", bg="white", fg="black", font=(f, 10), justify="left", padx=10).pack(side="left")
    v.protocol("WM_DELETE_WINDOW", cerrar)
    v.deiconify()
    if oculto:
        v.iconify()
    else:
        abrir(direccion)
    v.mainloop()
