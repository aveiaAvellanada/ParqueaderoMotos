"""Ajustes del visor de nivel para capturar el dataset, hechos con el SlateInspector del MCP (la interfaz).

El MCP no tiene herramientas para el campo de visión, el porcentaje de pantalla ni las opciones de "Mostrar"
del visor, así que se cambian en sus menús como lo haría una persona. Los nombres de los menús son los del
editor en español. Cada función comprueba el resultado y falla con un mensaje claro si la interfaz cambió.

- Campo de visión del visor: lo bastante ancho para recortar una vista 16:9 con FOV horizontal de 90°
  (anotacion.fov_visor_necesario).
- Porcentaje de pantalla 100 (anulación del visor): sin reescalado.
- Visor en tiempo real y sin frenar la CPU con el editor en segundo plano: la exposición automática, las nubes
  y la lluvia avanzan aunque el editor no tenga el foco.
- Antialiasing: encendido para la imagen y apagado para la máscara (el antialiasing temporal mezcla los valores
  de stencil en los bordes). Se fuerza por consola (ShowFlag.AntiAliasing), no por el menú Mostrar.
- Vista de juego: sin íconos, ejes ni volúmenes del editor. Se emula por consola (ShowFlag.Editor 0 y
  ShowFlag.Game 1), así no depende de que el visor tenga el foco para la tecla G.
"""
import json
import re
import time
from pathlib import Path

from unreal_mcp import EDITOR

SL = "SlateInspectorToolset.SlateInspectorToolset"
CONFIG = "ConfigSettingsToolset.ConfigSettingsToolset"
LOG = Path(__file__).resolve().parent.parent / "Saved" / "Logs" / "ParqueaderoMotos.log"


class ErrorVisor(RuntimeError):
    pass


def _h(u, nombre, **args):
    return u.herramienta(SL, nombre, **args)


def _snap(u, ref=""):
    return _h(u, "Snapshot", ref=ref, maxDepth=60, bIncludeSourceLocations=False)


def _ventana(u):
    """Ref de la ventana principal del editor: su número cambia de una sesión del editor a otra."""
    m = re.search(r'window "[^"\n]*Unreal Editor"[^\n]*\[ref=(w\d+)\]', _h(u, "Snapshot", ref="", maxDepth=1,
                                                                           bIncludeSourceLocations=False))
    if not m:
        raise ErrorVisor("No encuentro la ventana principal del editor: ¿está minimizado? Con el editor minimizado "
                         "el SlateInspector no ve ninguna ventana")
    return m.group(1)


def _menu(u):
    """Texto de los menús emergentes abiertos (ventanas sin título), o "" si no hay. Las ventanas con título
    (el editor, un Explorador de contenido flotante, etc.) no cuentan."""
    partes = _snap(u).split("\nwindow ")
    return "\n".join(p for p in partes[1:] if p.startswith("[pos="))


def _esperar_menu(u, segundos=1.5):
    fin = time.time() + segundos
    while time.time() < fin:
        menu = _menu(u)
        if menu:
            return menu
        time.sleep(0.1)
    return ""


VENTANAS_FLOTANTES = ("Registro de mensajes", "Message Log", "Explorador de contenido", "Content Browser")


def cerrar_ventanas_flotantes(u):
    """Cierra las ventanas flotantes del editor que tapan la barra del visor ("Registro de mensajes" se abre sola
    tras importar). Devuelve los títulos cerrados."""
    import json
    cerradas = []
    for _ in range(len(VENTANAS_FLOTANTES) + 1):
        ventanas = json.loads(_h(u, "Windows"))
        flotante = next((w for w in ventanas if w.get("title") in VENTANAS_FLOTANTES), None)
        if flotante is None:
            break
        _h(u, "Windows", action="close", index=flotante["index"])
        cerradas.append(flotante["title"])
    return cerradas


def cerrar_menus(u):
    # La lista de ventanas siempre trae una ventana oculta: se mira si hay un menú en la instantánea.
    for _ in range(6):
        if not _menu(u):
            return
        _h(u, "PressKey", key="Escape")
        time.sleep(0.15)


def _barra(u):
    """Botones de la barra del visor en orden, [(x, ref del botón, texto)], y la ref del visor."""
    _h(u, "Observe", ref="", maxDepth=60)
    s = _snap(u, _ventana(u))
    combos = re.findall(r'combobox \[pos=(\d+),(\d+)[^\n]*\n\s+button[^\n]*\[ref=(b\d+)\]\n(?:\s+text(?: "([^"]*)")?)?', s)
    persp = [c for c in combos if c[3] == "Perspectiva"]
    if not persp:
        raise ErrorVisor("No encuentro la barra del visor (botón 'Perspectiva'): ¿el visor está pilotando una cámara?")
    fila = persp[0][1]
    barra = sorted((int(x), b, t) for x, y, b, t in combos if y == fila)
    lineas = s.splitlines()
    i = next(k for k, l in enumerate(lineas) if f"[ref={persp[0][2]}]" in l)
    sangria = len(lineas[i]) - len(lineas[i].lstrip())
    visor = None
    for l in reversed(lineas[:i]):
        if l.lstrip().startswith("splitter") and len(l) - len(l.lstrip()) < sangria:
            visor = re.search(r"\[ref=(\w+)\]", l).group(1)
            break
    return barra, visor


def _abrir(u, indice_desde_vista):
    """Abre el menú de la barra que está `indice_desde_vista` botones después del modo de vista ('Iluminación')."""
    cerrar_menus(u)
    barra, _ = _barra(u)
    i = next(k for k, (_, _, t) in enumerate(barra) if t == "Iluminación")
    _h(u, "Click", ref=barra[i + indice_desde_vista][1])
    menu = _esperar_menu(u)
    if not menu:
        raise ErrorVisor("No se abrió el menú del visor")
    return menu


def _abrir_perspectiva(u):
    cerrar_menus(u)
    barra, _ = _barra(u)
    _h(u, "Click", ref=next(b for _, b, t in barra if t == "Perspectiva"))
    menu = _esperar_menu(u)
    _h(u, "Observe", ref="", maxDepth=60)
    fin = time.time() + 1.5
    while "Campo de visi" not in menu and time.time() < fin:
        time.sleep(0.1)
        menu = _menu(u)
    return menu


def _ref(patron, texto, que):
    """El ref que captura `patron` en el texto de un menú. Si no está (el menú se cerró o aún no lo muestra),
    ErrorVisor: quien llama puede cerrar los menús y repetir."""
    m = re.search(patron, texto)
    if not m:
        raise ErrorVisor(f"No encuentro {que} en el menú del visor (se ve: {texto[:150]!r})")
    return m.group(1)


def _escribir_en_campo(u, leer_tramo, valor, espera=5.0):
    """Escribe un número en un campo numérico (slider) de un menú abierto y lo confirma quitándole el foco.
    espera: s que se espera la caja de texto. Eran 2; el 2026-11-30, con la GPU a 80 °C, una ronda no la vio a tiempo."""
    t = leer_tramo()
    if "textbox" not in t.split("image")[0]:
        _h(u, "Click", ref=_ref(r"slider[^\n]*\[ref=(sl\d+)\]", t, "el campo numérico"))
        # La caja de texto tarda en aparecer cuando el editor va cargado (captura del 2026-11-11, escena 142).
        fin = time.time() + espera
        time.sleep(0.4)
        t = leer_tramo()
        while "textbox" not in t.split("image")[0] and time.time() < fin:
            time.sleep(0.2)
            t = leer_tramo()
    caja = _ref(r"textbox[^\n]*\[ref=(tb\d+)\]", t, "la caja de texto del campo")
    _h(u, "PressKey", key="Ctrl+A")
    _h(u, "Type", ref=caja, text=str(valor), submit=True)
    time.sleep(0.3)
    # Escape revertiría el valor: se confirma haciendo clic en la etiqueta del campo.
    _h(u, "Click", ref=_ref(r'text "[^"]*"[^\n]*\[ref=(x\d+)\]', leer_tramo(), "la etiqueta del campo"))
    time.sleep(0.3)


def fijar_fov(u, valor):
    def tramo():
        m = _menu(u)
        i = m.find('text "Campo de visi')
        return m[i:i + 400] if i >= 0 else ""

    if not tramo():
        _abrir_perspectiva(u)
    _escribir_en_campo(u, tramo, f"{valor:g}")
    leido = re.search(r'slider[^\n]*\n\s+text "([\d,.]+)"', tramo())
    cerrar_menus(u)
    if not leido or abs(float(leido.group(1).replace(",", ".")) - valor) > 0.05:
        raise ErrorVisor(f"No pude fijar el campo de visión del visor en {valor}")


def _submenu_pantalla(u):
    m = _menu(u)
    i = m.find('text "RESUMEN"')
    return m[i:i + 2500] if i >= 0 else ""


def _abrir_pantalla(u):
    """Abre el submenú "Porcentaje de pantalla" y espera a que se llene."""
    patron = r'generic "Anulación personalizada"[^\n]*\n\s+checkbox \[(\w+)\][^\n]*\[ref=(cb\d+)\]'
    for _ in range(3):
        menu = _abrir_con(u, 2, "Porcentaje de pantalla")
        _h(u, "Hover", ref=re.search(r'generic "Porcentaje de pantalla"[^\n]*\[ref=(g\d+)\]', menu).group(1))
        fin = time.time() + 2.0
        while time.time() < fin:
            t = _submenu_pantalla(u)
            cb = re.search(patron, t)
            if cb and "Resolución:" in t:
                return t, cb
            time.sleep(0.1)
    raise ErrorVisor("No se abrió el submenú 'Porcentaje de pantalla' del visor")


def _resolucion(t):
    """("Resolución: 3046x1616 -> 1523x808") -> ((3046, 1616), (1523, 808)), o None."""
    m = re.search(r"Resolución: (\d+)x(\d+) -> (\d+)x(\d+)", t)
    return ((int(m.group(1)), int(m.group(2))), (int(m.group(3)), int(m.group(4)))) if m else None


def pantalla(u, porcentaje=100):
    """Anulación del porcentaje de pantalla del visor: con 100 el render es la salida; con 200 se renderiza al doble y
    se reduce (como la cámara real, que graba a 2560 x 1440 y se usa a 1280 x 720)."""
    def correcto(t):
        r = _resolucion(t)
        return r and abs(r[0][0] - r[1][0] * porcentaje / 100) <= 2

    t, cb = _abrir_pantalla(u)
    if correcto(t) and cb.group(1) == "checked":
        cerrar_menus(u)
        return
    if cb.group(1) == "unchecked":
        _h(u, "Click", ref=cb.group(2))
        time.sleep(0.5)
        if not _submenu_pantalla(u):
            _abrir_pantalla(u)

    def tramo():
        t = _submenu_pantalla(u)
        i = t.find('text "Porcentaje de pantalla"')
        return t[i:i + 400] if i >= 0 else ""

    _escribir_en_campo(u, tramo, porcentaje)
    t = _submenu_pantalla(u)
    cerrar_menus(u)
    if not correcto(t):
        raise ErrorVisor(f"El visor no quedó al {porcentaje} %: fija 'Porcentaje de pantalla' (anulación personalizada)")


def pantalla_100(u):
    pantalla(u, 100)


def porcentaje(u, valor):
    """Porcentaje de pantalla del visor por consola (r.Editor.Viewport.ScreenPercentage), confirmado en el log. Vale
    solo con la anulación personalizada apagada y el modo manual (pantalla_por_consola)."""
    consola(u, f"r.Editor.Viewport.ScreenPercentage {valor}")
    fin = time.time() + 3
    while time.time() < fin:
        if _ultimo_valor_log("r.Editor.Viewport.ScreenPercentage") == str(valor):
            return
        time.sleep(0.1)
    raise ErrorVisor(f"La consola no confirmó r.Editor.Viewport.ScreenPercentage {valor}")


def pantalla_por_consola(u):
    """Deja el porcentaje de pantalla en manos de la consola (sin anulación personalizada, modo manual) y en 100, y lo
    comprueba en el menú: así las imágenes se renderizan al doble y las máscaras 1:1 sin pasar por los menús."""
    t, cb = _abrir_pantalla(u)
    if cb.group(1) == "checked":
        _h(u, "Click", ref=cb.group(2))
        time.sleep(0.5)
    cerrar_menus(u)
    consola(u, "r.Editor.Viewport.ScreenPercentageMode.RealTime 0")
    porcentaje(u, 100)
    time.sleep(0.5)
    t, cb = _abrir_pantalla(u)
    r = _resolucion(t)
    cerrar_menus(u)
    if cb.group(1) == "checked" or not r or r[0] != r[1]:
        raise ErrorVisor(f"El porcentaje de pantalla no quedó en manos de la consola ({cb.group(1)}, {r})")


def _casilla(menu, nombre):
    m = re.search(rf'generic "{re.escape(nombre)}[^"]*"[^\n]*\[ref=(g\d+)\]\n\s+checkbox \[(\w+)\]', menu)
    if not m:
        raise ErrorVisor(f"No encuentro '{nombre}' en el menú del visor")
    return m.group(1), m.group(2) == "checked"


def _abrir_con(u, indice_menu, nombre, intentos=3):
    """Abre el menú y espera a que aparezca la opción `nombre` (el menú tarda unos instantes en llenarse)."""
    menu = ""
    for _ in range(intentos):
        menu = _abrir(u, indice_menu)
        # Observe("") solo cubre en profundidad las ventanas que ya existen: se repite con el menú abierto.
        _h(u, "Observe", ref="", maxDepth=60)
        fin = time.time() + 1.5
        while f'"{nombre}' not in menu and time.time() < fin:
            time.sleep(0.1)
            menu = _menu(u)
        if f'"{nombre}' in menu:
            return menu
    raise ErrorVisor(f"No encuentro '{nombre}' en el menú del visor (se abrió: {menu[:300]!r})")


def _poner_casilla(u, indice_menu, nombre, activo):
    ref, estado = _casilla(_abrir_con(u, indice_menu, nombre), nombre)
    if estado != activo:
        _h(u, "Click", ref=ref)          # cierra el menú: se vuelve a abrir para comprobar
        time.sleep(0.3)
        menu = _menu(u)
        if f'"{nombre}' not in menu:
            menu = _abrir_con(u, indice_menu, nombre)
        if _casilla(menu, nombre)[1] != activo:
            cerrar_menus(u)
            raise ErrorVisor(f"No pude {'activar' if activo else 'desactivar'} '{nombre}'")
    cerrar_menus(u)
    return estado


def antialiasing_menu(u, activo):
    """Casilla Antialiasing del menú Mostrar del visor. Devuelve el estado anterior."""
    return _poner_casilla(u, 1, "Antialiasing", activo)


_ref_consola = {}


def consola(u, comando):
    """Escribe un comando en la consola del editor (campo "Cmd" de la barra inferior)."""
    if "ref" not in _ref_consola:
        _h(u, "Observe", ref="", maxDepth=60)
        m = re.search(r'text "Cmd"[^\n]*\n(?:[^\n]*\n){0,3}?\s+textbox[^\n]*\[ref=(tb\d+)\]', _snap(u, _ventana(u)))
        if not m:
            raise ErrorVisor("No encuentro la consola del editor (campo 'Cmd' de la barra inferior)")
        _ref_consola["ref"] = m.group(1)
    ref = _ref_consola["ref"]
    _h(u, "Click", ref=ref)
    if not _h(u, "Type", ref=ref, text=comando, submit=True):
        _ref_consola.clear()
        raise ErrorVisor(f"No pude escribir en la consola: {comando}")


def _ultimo_valor_log(variable):
    """Último valor de una variable de consola según el log del editor (SearchCVars no ve los cambios de las
    variables ShowFlag.*)."""
    with open(LOG, "rb") as f:
        f.seek(0, 2)
        f.seek(max(0, f.tell() - 200_000))
        cola = f.read().decode("utf-8", "replace")
    valores = re.findall(rf'{re.escape(variable)} = "([^"]*)"', cola)
    return valores[-1] if valores else None


def _poner_flag(u, flag, valor):
    """ShowFlag.<flag> <valor> por consola (0 apaga, 1 enciende, 2 deja lo del visor), confirmado en el log."""
    consola(u, f"ShowFlag.{flag} {valor}")
    fin = time.time() + 3
    while time.time() < fin:
        if _ultimo_valor_log(f"ShowFlag.{flag}") == valor:
            return
        time.sleep(0.1)
    raise ErrorVisor(f"La consola no confirmó ShowFlag.{flag} {valor}")


def antialiasing(u, activo):
    """Fuerza el antialiasing de los visores (ShowFlag.AntiAliasing 1 / 0 por consola). Por consola no depende
    de la barra del visor, que puede quedar tapada por otra ventana del editor."""
    _poner_flag(u, "AntiAliasing", "1" if activo else "0")


def vista_juego(u, activa):
    """Emula la vista de juego (tecla G) con ShowFlag.Editor 0, ShowFlag.Game 1 y ShowFlag.Grid 0: sin íconos,
    ejes, flechas, cuadrícula ni marcadores del editor. Con False vuelven a lo del visor (2). No hace falta darle
    el foco al visor."""
    _poner_flag(u, "Editor", "0" if activa else "2")
    _poner_flag(u, "Game", "1" if activa else "2")
    _poner_flag(u, "Grid", "0" if activa else "2")       # la cuadrícula del piso no se apaga con Editor 0


def tiempo_real(u):
    u.herramienta(CONFIG, "SetSectionProperties", containerName="Editor", categoryName="General",
                  sectionName="EditorPerformanceSettings",
                  propertiesJson=json.dumps({"bThrottleCPUWhenNotForeground": False}))
    _poner_casilla(u, 2, "Visor en tiempo real", True)


def _tecla_en_visor(u, tecla):
    """Pulsa una tecla en el visor. El clic para darle el foco selecciona un actor: se deselecciona después."""
    cerrar_menus(u)
    _, visor = _barra(u)
    _h(u, "Click", ref=visor)
    time.sleep(0.3)
    _h(u, "PressKey", key=tecla)
    time.sleep(0.3)
    u.herramienta(EDITOR, "SelectActors", actors=[])


def alternar_vista_juego(u):
    """Pulsa G en el visor (alterna la vista de juego)."""
    _tecla_en_visor(u, "G")


def _en_inmersivo(u):
    _h(u, "Observe", ref="", maxDepth=60)
    return 'text "Cmd"' not in _snap(u, _ventana(u))


def inmersivo(u, activo):
    """Pone o quita el modo inmersivo: el visor ocupa toda la ventana del editor y la consola queda escondida.
    Se entra con F11; para salir se usa la casilla del extremo derecho de la barra, porque en inmersivo el visor
    no tiene panel propio donde hacer clic para darle el foco."""
    if _en_inmersivo(u) == activo:
        return
    if activo:
        _tecla_en_visor(u, "F11")
    else:
        cerrar_menus(u)
        fila = re.findall(r'checkbox \[\w+\] \[pos=(\d+),\d+[^\n]*\[ref=(cb\d+)\]', _snap(u, _ventana(u)))
        _h(u, "Click", ref=max(fila, key=lambda c: int(c[0]))[1])
    _ref_consola.clear()
    for _ in range(10):
        time.sleep(0.5)
        if _en_inmersivo(u) == activo:
            return
    raise ErrorVisor(f"No pude {'entrar en' if activo else 'salir de'} el modo inmersivo")
