"""Ventanas de la demostración: el panel flota sobre Unreal, en uno de sus tres tamaños, y el editor no se queda minimizado."""
import ctypes
import subprocess
from ctypes import wintypes
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
PERFIL = RAIZ / "runs" / "demo" / "perfil_edge"
PANEL = "Panel del parqueadero"                 # el título de pipeline/panel/index.html
EDITOR = "ParqueaderoMotos - Unreal Editor"     # la ventana principal: las flotantes del editor tienen otro título
CADA = 5                                        # s entre revisiones del editor
HWND_TOP = 0
HWND_TOPMOST = -1
SWP_NOSIZE = 0x1
SWP_NOMOVE = 0x2
SWP_SHOWWINDOW = 0x40
SPI_GETWORKAREA = 0x30
SW_MAXIMIZE = 3
SW_SHOWNOACTIVATE = 4
DESPIERTO = 0x80000003                          # ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
NORMAL = 0x80000000                             # ES_CONTINUOUS
CONSCIENTE_V2 = -4                              # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
ENUMERAR = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(CONSCIENTE_V2))    # todo lo que sigue se mide en píxeles reales


def tamanos(ancho, alto):
    """{tamaño: (x, y, ancho, alto)} de la ventana del panel. La preparación deja ver el 60 % izquierdo de Unreal."""
    mapa, preparacion, resultado = (int(alto * 0.30), int(alto * 0.55)), int(ancho * 0.40), int(ancho * 0.98)
    return dict(mapa=(ancho - mapa[0], 0, *mapa), preparacion=(ancho - preparacion, 0, preparacion, alto),
                resultado=((ancho - resultado) // 2, 0, resultado, alto))


def area_de_trabajo():
    """(ancho, alto) de la pantalla sin la barra de tareas."""
    area = wintypes.RECT()
    user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(area), 0)
    return area.right, area.bottom


def abrir_panel(url):
    """Edge sin barras y con perfil propio, para no tocar el del equipo."""
    return subprocess.Popen([str(EDGE), f"--app={url}", f"--user-data-dir={PERFIL}", "--no-first-run", "--no-default-browser-check"])


def buscar_ventana(titulo):
    """La primera ventana visible cuyo título empieza así, o 0."""
    halladas = []

    def revisar(h, _):
        texto = ctypes.create_unicode_buffer(user32.GetWindowTextLengthW(h) + 1)
        user32.GetWindowTextW(h, texto, len(texto))
        if user32.IsWindowVisible(h) and texto.value.startswith(titulo):
            halladas.append(h)
        return not halladas

    user32.EnumWindows(ENUMERAR(revisar), 0)
    return halladas[0] if halladas else 0


def fijar_encima(hwnd, x, y, w, h):
    user32.SetWindowPos(wintypes.HWND(hwnd), wintypes.HWND(HWND_TOPMOST), x, y, w, h, SWP_SHOWWINDOW)


def colocador(titulo=PANEL):
    """La función que deja la ventana en un tamaño. Mide la pantalla cada vez: la conexión remota puede cambiarla."""
    def colocar(tamano):
        hwnd = buscar_ventana(titulo)
        if hwnd:
            fijar_encima(hwnd, *tamanos(*area_de_trabajo())[tamano])
    return colocar


def al_frente(hwnd):
    """Maximizada y delante de lo que no flote, como el Explorador desde el que se abrió la demostración."""
    user32.ShowWindow(wintypes.HWND(hwnd), SW_MAXIMIZE)
    user32.SetWindowPos(wintypes.HWND(hwnd), wintypes.HWND(HWND_TOP), 0, 0, 0, 0, SWP_NOSIZE | SWP_NOMOVE)


def vigilar_editor(detener):
    """Hasta que detener se active: trae el editor cuando aparece, lo restaura si se minimiza, sin quitar el foco, y no
    deja suspender el equipo."""
    kernel32.SetThreadExecutionState(DESPIERTO)
    visto = False
    while not detener.is_set():
        h = buscar_ventana(EDITOR)
        if h and not visto:
            al_frente(h)
            visto = True
        if h and user32.IsIconic(h):
            user32.ShowWindow(wintypes.HWND(h), SW_SHOWNOACTIVATE)
        detener.wait(CADA)
    kernel32.SetThreadExecutionState(NORMAL)
