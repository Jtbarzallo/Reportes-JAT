"""Cosas de Windows: carpetas, abrir con Windows, dirección en la red y actualizaciones."""
import hashlib, json, os, re, socket, subprocess, sys, tempfile, time, urllib.request

NOMBRE, VERSION, REPO = "Reporte JAT", os.environ.get("REPORTE_JAT_PRUEBA_VERSION") or "1.19.0", "Jtbarzallo/Reportes-JAT"
PUERTO = int(os.environ.get("REPORTE_JAT_PUERTO", 8770))
WIN = sys.platform == "win32"
EMPACADO = getattr(sys, "frozen", False)


def carpeta_datos():
    return os.environ.get("REPORTE_JAT_DATOS") or os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "ReporteJAT")


def documentos():
    if os.environ.get("REPORTE_JAT_DOCS"):
        return os.environ["REPORTE_JAT_DOCS"]
    if WIN:                       # la carpeta Documentos de verdad, aunque OneDrive la haya movido
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
                return os.path.join(os.path.expandvars(winreg.QueryValueEx(k, "Personal")[0]), NOMBRE)
        except OSError:
            pass
    return os.path.join(os.path.expanduser("~"), "Documents", NOMBRE)


def carpetas_onedrive():
    """Carpetas de OneDrive de esta PC (personal y de empresa, sin repetir)."""
    r = []
    for k in ("OneDriveConsumer", "OneDriveCommercial", "OneDrive"):
        d = os.environ.get(k)
        if d and os.path.isdir(d) and os.path.normcase(d) not in map(os.path.normcase, r):
            r.append(d)
    return r


def onedrive_apagado():
    """True solo si es seguro: sin OneDrive abierto, los archivos de esta PC pueden estar atrasados."""
    if not WIN or not carpetas_onedrive():
        return False
    try:
        r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq OneDrive.exe", "/NH", "/FO", "CSV"], capture_output=True, timeout=15, creationflags=0x08000000)
        return r.returncode == 0 and b"onedrive.exe" not in r.stdout.lower()
    except (OSError, subprocess.SubprocessError):
        return False


def anotar_error(texto):
    try:
        os.makedirs(carpeta_datos(), exist_ok=True)
        ruta = os.path.join(carpeta_datos(), "errores.log")
        if os.path.exists(ruta) and os.path.getsize(ruta) > 500_000:
            os.remove(ruta)
        with open(ruta, "a", encoding="utf-8") as f:
            f.write(time.strftime("[%Y-%m-%d %H:%M:%S] ") + texto + "\n")
    except OSError:
        pass


def mi_direccion():
    """Dirección de esta PC en la red de la oficina (no envía nada)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
    except OSError:
        ip = "127.0.0.1"
    finally:
        s.close()
    return f"http://{ip}:{PUERTO}"


def _carpeta_windows(nombre, defecto):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            return os.path.expandvars(winreg.QueryValueEx(k, nombre)[0])
    except OSError:
        return defecto


def acceso_directo(lnk, destino):
    """Crea un icono .lnk con las funciones propias de Windows (IShellLink)."""
    import ctypes
    from ctypes import wintypes as w
    class GUID(ctypes.Structure):
        _fields_ = [("a", w.DWORD), ("b", w.WORD), ("c", w.WORD), ("d", ctypes.c_ubyte * 8)]
    ole = ctypes.OleDLL("ole32")
    def guid(t):
        g = GUID(); ole.CLSIDFromString(ctypes.c_wchar_p(t), ctypes.byref(g)); return g
    def llamar(obj, n, tipos, *a):
        tabla = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *tipos)(tabla[n])(obj, *a)
    P = ctypes.c_wchar_p
    try:
        ole.CoInitialize(None)
    except OSError:
        pass                                  # ya estaba iniciado de otra forma: sirve igual
    link, arch = ctypes.c_void_p(), ctypes.c_void_p()
    ole.CoCreateInstance(ctypes.byref(guid("{00021401-0000-0000-C000-000000000046}")), None, 1,
                         ctypes.byref(guid("{000214F9-0000-0000-C000-000000000046}")), ctypes.byref(link))
    try:
        for n, tipos, a in ((20, [P], [destino]), (9, [P], [os.path.dirname(destino)]), (17, [P, ctypes.c_int], [destino, 0]), (7, [P], [NOMBRE])):
            if llamar(link, n, tipos, *a) < 0:
                raise OSError("acceso directo")
        iid = guid("{0000010B-0000-0000-C000-000000000046}")
        if llamar(link, 0, [ctypes.c_void_p, ctypes.c_void_p], ctypes.addressof(iid), ctypes.addressof(arch)) < 0:
            raise OSError("acceso directo")
        try:
            if llamar(arch, 6, [P, w.BOOL], lnk, True) < 0:
                raise OSError("acceso directo")
        finally:
            llamar(arch, 2, [])
    finally:
        llamar(link, 2, [])


def entorno_limpio():
    return {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI", "REPORTE_JAT_PRUEBA"))} | {"PYINSTALLER_RESET_ENVIRONMENT": "1"}


def instalarse():
    """Se copia a un lugar fijo y deja su icono en el Escritorio y en el menú Inicio.
    Devuelve True si ya abrió la copia instalada y esta debe cerrarse."""
    if not (WIN and EMPACADO):
        return False
    import shutil
    local = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    fijo = os.path.join(local, "Programs", "ReporteJAT", "ReporteJAT.exe")
    aqui = os.path.normcase(os.path.abspath(sys.executable)) == os.path.normcase(os.path.abspath(fijo))
    nota = os.path.join(os.path.dirname(fijo), "version.txt")
    if aqui:
        with open(nota, "w") as f:
            f.write(VERSION)
    try:
        with open(nota) as f:
            hay = f.read() if os.path.exists(fijo) else "0"
    except OSError:
        hay = "0"
    if not aqui and _v(hay) <= _v(VERSION):          # un descargado viejo no reemplaza a uno más nuevo
        os.makedirs(os.path.dirname(fijo), exist_ok=True)
        shutil.copyfile(sys.executable, fijo + ".tmp")
        try:
            os.replace(fijo + ".tmp", fijo)
        except PermissionError:                      # el anterior aún se está cerrando: Windows deja cambiarle el nombre
            os.replace(fijo, f"{fijo}.{int(time.time())}.viejo")
            os.replace(fijo + ".tmp", fijo)
    for x in os.listdir(os.path.dirname(fijo)):
        if x.startswith("ReporteJAT.exe.") and x.endswith(".viejo"):
            try:
                os.remove(os.path.join(os.path.dirname(fijo), x))
            except OSError:
                pass
    escritorio = _carpeta_windows("Desktop", os.path.expanduser(r"~\Desktop"))
    inicio = _carpeta_windows("Programs", os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs"))
    marca = os.path.join(carpeta_datos(), "icono_puesto")
    for c in (inicio, escritorio):
        lnk = os.path.join(c, NOMBRE + ".lnk")
        # si la persona borra el icono del Escritorio a propósito, no se vuelve a poner al abrirlo desde la copia fija
        if os.path.isdir(c) and not os.path.exists(lnk) and not (aqui and os.path.exists(marca)):
            try:
                acceso_directo(lnk, fijo)
            except OSError as e:
                anotar_error(f"icono: {e!r}")
    os.makedirs(carpeta_datos(), exist_ok=True)
    open(marca, "w").close()
    if aqui:
        return False
    if abre_con_windows():
        poner_con_windows(True, fijo)
    subprocess.Popen([fijo, *sys.argv[1:]], env=entorno_limpio(), cwd=os.path.dirname(fijo))
    return True


def navegador():
    """Deja el Navegador JAT junto al programa, con su icono, y devuelve dónde quedó. None si no se puede usar."""
    if not (WIN and EMPACADO):
        return None
    import filecmp, shutil
    traido = os.path.join(sys._MEIPASS, "NavegadorJAT.exe")
    fijo = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "Programs", "ReporteJAT", "NavegadorJAT.exe")
    if os.path.exists(traido) and not (os.path.exists(fijo) and filecmp.cmp(traido, fijo, shallow=False)):
        try:
            os.makedirs(os.path.dirname(fijo), exist_ok=True)
            shutil.copyfile(traido, fijo + ".tmp")
            if os.path.exists(fijo):            # puede estar abierto: Windows deja cambiarle el nombre, no borrarlo
                os.replace(fijo, f"{fijo}.{int(time.time())}.viejo")
            os.replace(fijo + ".tmp", fijo)
        except OSError as e:
            anotar_error(f"navegador: {e!r}")
    for x in os.listdir(os.path.dirname(fijo)) if os.path.isdir(os.path.dirname(fijo)) else ():
        if x.startswith("NavegadorJAT.exe.") and x.endswith(".viejo"):
            try:
                os.remove(os.path.join(os.path.dirname(fijo), x))
            except OSError:
                pass                             # sigue abierto: se borra la próxima vez
    if not os.path.exists(fijo):
        return None
    marca = os.path.join(carpeta_datos(), "icono_navegador")
    if not os.path.exists(marca):                # una sola vez: si la persona lo borra, no vuelve
        for c in (_carpeta_windows("Desktop", os.path.expanduser(r"~\Desktop")), _carpeta_windows("Programs", os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs"))):
            try:
                if os.path.isdir(c):
                    acceso_directo(os.path.join(c, "Navegador JAT.lnk"), fijo)
            except OSError as e:
                anotar_error(f"icono navegador: {e!r}")
        os.makedirs(carpeta_datos(), exist_ok=True)
        open(marca, "w").close()
    return fijo


_CLAVE = r"Software\Microsoft\Windows\CurrentVersion\Run"


def abre_con_windows():
    if not WIN:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _CLAVE) as k:
            return bool(winreg.QueryValueEx(k, "ReporteJAT")[0])
    except OSError:
        return False


def poner_con_windows(si, exe=None):
    if not WIN:
        return
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _CLAVE, 0, winreg.KEY_SET_VALUE) as k:
        if si:
            orden = f'"{exe or sys.executable}" --oculto' if EMPACADO else f'"{sys.executable}" "{os.path.abspath(sys.argv[0])}" --oculto'
            winreg.SetValueEx(k, "ReporteJAT", 0, winreg.REG_SZ, orden)
        else:
            try:
                winreg.DeleteValue(k, "ReporteJAT")
            except OSError:
                pass


def _v(s):
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", s.strip())
    return tuple(map(int, m.groups())) if m else (0,)


def buscar_version():
    """Los datos de la versión más nueva, o None si ya está al día. Sin internet da OSError."""
    cab = {"User-Agent": "ReporteJAT"}
    try:
        with urllib.request.urlopen(urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest", headers=cab), timeout=15) as r:
            d = json.load(r)
        if _v(d["tag_name"]) <= _v(VERSION):
            return None
        a = next(a for a in d["assets"] if a["name"].lower() == "reportejat.exe")
        return {"version": d["tag_name"].lstrip("v"), "url": a["browser_download_url"], "peso": a.get("size"), "huella": a.get("digest") or "", "novedades": (d.get("body") or "").strip()}
    except (OSError, ValueError, KeyError, StopIteration):
        pass
    # segundo camino: GitHub limita las consultas de cada red; su página siempre lleva a la última versión
    with urllib.request.urlopen(urllib.request.Request(f"https://github.com/{REPO}/releases/latest", headers=cab), timeout=15) as r:
        v = r.geturl().rstrip("/").rpartition("/")[2]
    if _v(v) == (0,):
        raise OSError("GitHub no dijo cuál es la última versión")
    return None if _v(v) <= _v(VERSION) else {"version": v.lstrip("v"), "url": f"https://github.com/{REPO}/releases/download/{v}/ReporteJAT.exe", "peso": None, "huella": "", "novedades": ""}


def bajar(x, nuevo, avance=lambda p: None):
    """Baja el .exe y comprueba que llegó completo e igual al publicado. Si no, lo borra y da OSError."""
    h, n = hashlib.sha256(), 0
    try:
        with urllib.request.urlopen(urllib.request.Request(x["url"], headers={"User-Agent": "ReporteJAT"}), timeout=60) as r, open(nuevo, "wb") as f:
            total = x.get("peso") or int(r.headers.get("Content-Length") or 0)
            while b := r.read(1 << 16):
                f.write(b); h.update(b); n += len(b)
                avance(min(99, n * 100 // total) if total else 0)
        if n < 1_000_000 or total and n != total or x.get("huella", "").startswith("sha256:") and x["huella"][7:].lower() != h.hexdigest():
            raise OSError(f"La descarga llegó incompleta o cambiada: {n} de {total}")
    except BaseException:
        if os.path.exists(nuevo):
            os.remove(nuevo)
        raise


def instalar_version(x, avance=lambda p: None):
    """Baja el .exe nuevo; al cerrarse este programa se reemplaza y se abre otra vez."""
    if not (WIN and EMPACADO):
        raise OSError("Solo se actualiza solo el ReporteJAT.exe de Windows")
    actual, nuevo = sys.executable, os.path.join(os.path.dirname(sys.executable), "ReporteJAT.nuevo.exe")
    bajar(x, nuevo, avance)
    cmd = os.path.join(tempfile.gettempdir(), "actualizar_reportejat.cmd")
    # espera hasta 5 minutos: antes de cerrarse, el programa termina su respaldo
    with open(cmd, "w", encoding="utf-8", newline="") as f:
        f.write("@echo off\r\nchcp 65001 >nul\r\nsetlocal enabledelayedexpansion\r\nset n=0\r\n:esperar\r\nping -n 2 127.0.0.1 >nul\r\n"
                f'move /y "{nuevo}" "{actual}" >nul 2>&1\r\nif errorlevel 1 (\r\n  set /a n+=1\r\n  if !n! lss 300 goto esperar\r\n)\r\n'
                f'start "" "{actual}"\r\ndel "%~f0"\r\n')
    subprocess.Popen(["cmd.exe", "/c", cmd], creationflags=0x08000000, env=entorno_limpio())
