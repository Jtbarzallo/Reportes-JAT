"""Cosas de Windows: carpetas, abrir con Windows, dirección en la red y actualizaciones."""
import json, os, re, socket, subprocess, sys, tempfile, time, urllib.request

NOMBRE, VERSION, REPO = "Reporte JAT", "1.2.0", "Jtbarzallo/Reportes-JAT"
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


def poner_con_windows(si):
    if not WIN:
        return
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _CLAVE, 0, winreg.KEY_SET_VALUE) as k:
        if si:
            orden = f'"{sys.executable}" --oculto' if EMPACADO else f'"{sys.executable}" "{os.path.abspath(sys.argv[0])}" --oculto'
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
    """(versión, dirección del .exe) si hay una más nueva; si no, None."""
    try:
        pet = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest", headers={"User-Agent": "ReporteJAT"})
        with urllib.request.urlopen(pet, timeout=15) as r:
            d = json.load(r)
        if _v(d["tag_name"]) > _v(VERSION):
            for a in d["assets"]:
                if a["name"].lower() == "reportejat.exe":
                    return d["tag_name"].lstrip("v"), a["browser_download_url"]
    except Exception:
        pass
    return None


def instalar_version(url):
    """Baja el .exe nuevo; al cerrarse este programa se reemplaza y se abre otra vez."""
    if not (WIN and EMPACADO):
        return False
    actual, nuevo = sys.executable, os.path.join(os.path.dirname(sys.executable), "ReporteJAT.nuevo.exe")
    pet = urllib.request.Request(url, headers={"User-Agent": "ReporteJAT"})
    with urllib.request.urlopen(pet, timeout=60) as r, open(nuevo, "wb") as f:
        while b := r.read(1 << 16):
            f.write(b)
    if os.path.getsize(nuevo) < 1_000_000:
        os.remove(nuevo)
        return False
    cmd = os.path.join(tempfile.gettempdir(), "actualizar_reportejat.cmd")
    with open(cmd, "w", encoding="utf-8", newline="") as f:
        f.write("@echo off\r\nchcp 65001 >nul\r\nsetlocal enabledelayedexpansion\r\nset n=0\r\n:esperar\r\ntimeout /t 1 /nobreak >nul\r\n"
                f'move /y "{nuevo}" "{actual}" >nul 2>&1\r\nif errorlevel 1 (\r\n  set /a n+=1\r\n  if !n! lss 30 goto esperar\r\n)\r\n'
                f'start "" "{actual}"\r\ndel "%~f0"\r\n')
    entorno = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI"))}
    subprocess.Popen(["cmd.exe", "/c", cmd], creationflags=0x08000000, env=entorno)
    return True
