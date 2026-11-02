"""Carretera de entrada: el ramal de asfalto que sale del lote y el cruce en T con una vía principal.

Uso (editor abierto; antes: generar_materiales.py y generar_flechas.py, que crea MI_PinturaBlanca):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\generar_entrada.py

Como la imagen docs/referencias/carretera.webp: asfalto con línea amarilla continua en cada orilla y línea blanca
discontinua al centro. El ramal mide lo justo (ENTRADA en entorno_parqueadero.py) y desemboca en la carretera, que sale
del cuadro de la cámara C por los dos lados. Las esquinas del cruce son curvas (RADIO_CRUCE); las líneas amarillas de
la carretera se interrumpen en el cruce y el ramal tiene una línea de pare antes de salir.
- Asfalto: una malla plana con M_Asfalto (textura sintética, en coordenadas de mundo, con humedad y charcos).
- Pintura: placas como las líneas del lote, con M_PinturaLinea: MI_PinturaVial (ámbar de la imagen) y MI_PinturaBlanca.
Carpeta "Entrada" del Outliner. Vegetación (generar_vegetacion.py) y fondo (generar_fondo.py) dejan libre la calzada:
si cambian estas medidas hay que correrlos después. Es idempotente.
"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from entorno_parqueadero import CARRETERA, ENTRADA, RADIO_CRUCE  # noqa: E402
from generar_materiales import (generar_textura_asfalto, importar_texturas, instancia, lineal,  # noqa: E402
                                material_asfalto)
from generar_parqueadero import instancias  # noqa: E402
from gltf_a_obj import escribir_obj  # noqa: E402
from importar_motos import SM  # noqa: E402
from unreal_mcp import ASSET, MALLA_CUBO, SCENE, Unreal, crear_ism, transform  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
CARPETA = "Entrada"
CARPETA_ASSETS = "/Game/Senalizacion"
OBJ = RAIZ / "Recursos" / "senalizacion" / "carretera.obj"
ESPESOR_LINEA = 0.3
BORDE_LINEA = 18                # cm de la orilla a la línea amarilla
ANCHO_AMARILLA = 18
ANCHO_BLANCA = 16
RAYA, HUECO = 240, 140          # línea blanca discontinua: proporción de la imagen de referencia
ANCHO_PARE = 40
COLOR_AMBAR = tuple(float(v) for v in lineal((196, 136, 30)))


def rectangulo(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def curva(cx, cy, esquina, a0, a1, n=10):
    """Relleno entre una esquina del cruce y el arco de radio RADIO_CRUCE con centro (cx, cy)."""
    arco = [(cx + RADIO_CRUCE * math.cos(math.radians(a)), cy + RADIO_CRUCE * math.sin(math.radians(a)))
            for a in np.linspace(a0, a1, n)]
    return [esquina] + arco


def poligonos():
    """Polígonos convexos o en abanico de la calzada, en coordenadas del nivel (cm)."""
    e, c, r = ENTRADA, CARRETERA, RADIO_CRUCE
    x = e["x0"]
    return [rectangulo(x, e["y0"], e["x1"], e["y1"]), rectangulo(c["x0"], c["y0"], c["x1"], c["y1"]),
            curva(x + r, e["y0"] - r, (x, e["y0"]), 180, 90),      # esquina noreste del cruce
            curva(x + r, e["y1"] + r, (x, e["y1"]), 270, 180)]     # esquina sureste del cruce


def escribir_malla():
    """OBJ plano en Z = 0. El importador invierte Y, así que se escribe -y; cada polígono es un abanico."""
    pos, idx = [], []
    base = 0
    for pol in poligonos():
        for x, y in pol:
            pos.append((x, -y, 0.0))
        # Con Y invertida el sentido se invierte: se ordena para que la normal mire hacia arriba.
        area = sum(pol[i][0] * pol[(i + 1) % len(pol)][1] - pol[(i + 1) % len(pol)][0] * pol[i][1] for i in range(len(pol)))
        for i in range(1, len(pol) - 1):
            idx.append((base, base + i, base + i + 1) if area < 0 else (base, base + i + 1, base + i))
        base += len(pol)
    pos = np.array(pos, float)
    nrm = np.tile((0.0, 0.0, 1.0), (len(pos), 1))
    OBJ.parent.mkdir(parents=True, exist_ok=True)
    escribir_obj({"0": [(pos, nrm, pos[:, :2] / 100, np.array(idx, np.int64))]}, OBJ, "generar_entrada.py")


def rayas(desde, hasta):
    """Tramos (a, b) de una línea discontinua entre desde y hasta."""
    out, a = [], desde
    while a + RAYA <= hasta:
        out.append((a, a + RAYA))
        a += RAYA + HUECO
    return out


def lineas():
    """(rectángulos ámbar, rectángulos blancos) en [x0, y0, x1, y1]."""
    e, c, r = ENTRADA, CARRETERA, RADIO_CRUCE
    b, w = BORDE_LINEA, ANCHO_AMARILLA
    x_ramal = e["x0"] + r
    ambar = [[x_ramal, e["y0"] + b, e["x1"], e["y0"] + b + w], [x_ramal, e["y1"] - b - w, e["x1"], e["y1"] - b],
             [c["x0"] + b, c["y0"], c["x0"] + b + w, c["y1"]],                   # orilla oeste, continua
             [c["x1"] - b - w, c["y0"], c["x1"] - b, e["y0"] - r],               # orilla este, cortada por el cruce
             [c["x1"] - b - w, e["y1"] + r, c["x1"] - b, c["y1"]]]
    yc = (e["y0"] + e["y1"]) / 2
    xc = (c["x0"] + c["x1"]) / 2
    media = ANCHO_BLANCA / 2
    blancas = [[a, yc - media, f, yc + media] for a, f in rayas(x_ramal + 90, e["x1"] - 30)]
    blancas += [[xc - media, a, xc + media, f] for a, f in rayas(c["y0"], c["y1"])]
    # Línea de pare del carril que sale (hacia el Oeste va por el lado Norte).
    blancas.append([x_ramal + 10, e["y0"] + b + w, x_ramal + 10 + ANCHO_PARE, yc - media])
    return ambar, blancas


def main():
    u = Unreal()
    print(f"Borrados {u.borrar_carpeta(CARPETA)} actores anteriores")
    generar_textura_asfalto()
    importar_texturas(u, solo=("T_Asfalto_Color", "T_Asfalto_Normal", "T_Asfalto_Rugosidad"))
    asfalto = instancia(u, "MI_Asfalto", material_asfalto(u))
    pintura = {"refPath": "/Game/Materiales/M_PinturaLinea.M_PinturaLinea"}
    ambar_mi = instancia(u, "MI_PinturaVial", pintura, vectores={"ColorPintura": COLOR_AMBAR})
    blanca_mi = {"refPath": "/Game/Materiales/MI_PinturaBlanca.MI_PinturaBlanca"}

    ruta = f"{CARPETA_ASSETS}/SM_Carretera"
    if u.herramienta(ASSET, "exists", path=ruta):
        u.herramienta(ASSET, "delete", path=ruta)
    escribir_malla()
    u.herramienta(SM, "import_file", folder_path=CARPETA_ASSETS, asset_name="SM_Carretera", source_file=str(OBJ),
                  import_materials=True, import_textures=False, combine_meshes=True)
    malla = {"refPath": f"{ruta}.SM_Carretera"}
    for slot in u.herramienta(SM, "get_material_slots", mesh=malla):
        u.herramienta(SM, "set_material", mesh=malla, slot_name=slot, material=asfalto)
    for a in u.herramienta(ASSET, "find_assets", folder_path=CARPETA_ASSETS, name="mat_", recursive=False) or []:
        u.herramienta(ASSET, "delete", path=a)
    u.herramienta(ASSET, "save_assets", asset_paths=[])

    actor = u.herramienta(SCENE, "add_to_scene_from_asset", asset_path=malla["refPath"], name="Asfalto", xform=transform(0, 0, 0))
    u.herramienta(SCENE, "set_actor_folder", actor=actor, folder_path=CARPETA)
    ambar, blancas = lineas()
    crear_ism(u, "Lineas_Vial_Ambar", CARPETA, MALLA_CUBO, ambar_mi, instancias(ambar, ESPESOR_LINEA), sombra=False)
    crear_ism(u, "Lineas_Vial_Blancas", CARPETA, MALLA_CUBO, blanca_mi, instancias(blancas, ESPESOR_LINEA), sombra=False)
    u.guardar_y_recargar()
    e = ENTRADA
    print(f"Ramal de {(e['x1'] - e['x0']) / 100:.0f} m, {len(ambar)} líneas ámbar y {len(blancas)} blancas; nivel guardado y recargado")


if __name__ == "__main__":
    main()
