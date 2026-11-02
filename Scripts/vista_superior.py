"""Vista superior del lote (Norte arriba) con cuadrícula en metros, para ubicar cosas en el plano (p. ej. árboles).

Uso (editor abierto con /Game/Mapas/Parqueadero):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\vista_superior.py docs/capturas/vista_superior
        [--margen 10] [--px-m 40] [--con-motos]

Arma un mosaico de capturas cenitales (pitch -90) tomadas cada pocos metros desde 150 m con el visor a FOV 10°
(casi ortográfico): cada píxel sale de la captura cuyo centro está más cerca, así el piso queda a escala exacta y
lo alto (árboles de 12 m, postes, caseta) se corre a lo sumo ~0,6 m en las uniones. Al terminar el FOV del visor
vuelve a 102° (el que usa capturar_dataset.py). La escena
se pone a las 12:00 despejado (sombras cortas) y sin motos (salvo --con-motos); al terminar vuelve a la escena
neutra guardada (semilla 42, 40 %, 10:00 despejado).

Coordenadas: las de la sección 3 de la especificación, en metros: origen en la esquina noroeste del lote,
X hacia el Este (derecha), Y hacia el Sur (abajo). Genera <prefijo>.png (cuadrícula cada 1 m, rótulos cada 5 m,
lote, caseta, postes con su cámara, Norte y escala) y <prefijo>_limpia.png (solo la imagen).
"""
import argparse
import base64
import json
import math
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import visor  # noqa: E402
from capturar_vistas import marcadores_visibles  # noqa: E402
from clima import aplicar_clima, plan_clima, postproceso  # noqa: E402
from generar_clima import EXPOSICION  # noqa: E402
from entorno_parqueadero import CASETA, arboles, camaras  # noqa: E402
from layout_parqueadero import build_layout  # noqa: E402
from motos import plan_escena  # noqa: E402
from poblar_motos import poblar  # noqa: E402
from unreal_mcp import EDITOR, OBJECT, Unreal  # noqa: E402

ALTURA_CM = 15000           # altura de cada captura: con FOV 10° y 1523 px de ancho da ~1,7 cm por píxel
FOV_MOSAICO = 10.0
FOV_VISOR = 102.0           # el de capturar_dataset.py
PASO_CM = (800, 1000)       # separación de las capturas en X y en Y (lo que ve cada una es ~14 x 26 m)
BORDE_PX = 70               # borde blanco para los rótulos de los ejes
ANOTACIONES_VACIAS = {"gridSpacing": 0, "gridExtent": 0, "gridHeight": 0, "maxLabelDistance": 0,
                      "classFilter": {"refPath": "/Script/Engine.Actor"}, "maxLabels": 0}


def exposicion(u, ev=None):
    """Fija la exposición del postproceso global en `ev` (EV100) para que todas las capturas del mosaico tengan el
    mismo brillo; sin `ev` vuelve al rango automático de generar_clima.py."""
    lo, hi = (ev, ev) if ev is not None else (EXPOSICION["autoExposureMinBrightness"], EXPOSICION["autoExposureMaxBrightness"])
    u.herramienta(OBJECT, "set_properties", instance=postproceso(u), values=json.dumps({"Settings": {
        "bOverride_AutoExposureMinBrightness": True, "autoExposureMinBrightness": lo,
        "bOverride_AutoExposureMaxBrightness": True, "autoExposureMaxBrightness": hi}}))


def capturar(u, x, y, z):
    """Captura cenital desde (x, y, z): con yaw 0 y pitch -90, arriba en la imagen = +X y derecha = +Y."""
    xf = {"location": {"x": x, "y": y, "z": z}, "rotation": {"pitch": -90.0, "yaw": 0.0, "roll": 0.0}}
    rv = u.herramienta(EDITOR, "CaptureViewport", captureTransform=xf, annotations=ANOTACIONES_VACIAS, bShowUI=False)
    img = cv2.imdecode(np.frombuffer(base64.b64decode(rv["image"]["data"]), np.uint8), cv2.IMREAD_COLOR)
    return img, rv["cameraFOV"]


def mosaico(u, xmin, xmax, ymin, ymax, px_m):
    """Imagen Norte arriba de [xmin, xmax] x [ymin, ymax] (cm) a px_m píxeles por metro."""
    ppcm = px_m / 100
    ancho, alto = round((xmax - xmin) * ppcm), round((ymax - ymin) * ppcm)
    salida = np.zeros((alto, ancho, 3), np.uint8)
    nx = math.ceil((xmax - xmin) / PASO_CM[0])
    ny = math.ceil((ymax - ymin) / PASO_CM[1])
    for i in range(nx):
        for j in range(ny):
            # Celda de la salida que le toca a esta captura y su centro (nadir de la cámara).
            x0, x1 = xmin + i * (xmax - xmin) / nx, xmin + (i + 1) * (xmax - xmin) / nx
            y0, y1 = ymin + j * (ymax - ymin) / ny, ymin + (j + 1) * (ymax - ymin) / ny
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            img, fov = capturar(u, cx, cy, ALTURA_CM)
            h, w = img.shape[:2]
            s = 2 * ALTURA_CM * math.tan(math.radians(fov) / 2) / w      # cm por píxel en el piso
            c0, c1 = round((x0 - xmin) * ppcm), round((x1 - xmin) * ppcm)
            r0, r1 = round((y0 - ymin) * ppcm), round((y1 - ymin) * ppcm)
            cols, filas = np.meshgrid(np.arange(c0, c1), np.arange(r0, r1))
            X = xmin + (cols + 0.5) / ppcm
            Y = ymin + (filas + 0.5) / ppcm
            mapa_u = (w / 2 + (Y - cy) / s - 0.5).astype(np.float32)
            mapa_v = (h / 2 - (X - cx) / s - 0.5).astype(np.float32)
            salida[r0:r1, c0:c1] = cv2.remap(img, mapa_u, mapa_v, cv2.INTER_LINEAR)
        print(f"  columna {i + 1}/{nx}", flush=True)
    return salida


def anotar(img, xmin, ymin, px_m):
    """Cuadrícula, rótulos y elementos fijos sobre la imagen (coordenadas en cm -> píxeles)."""
    ppcm = px_m / 100
    alto, ancho = img.shape[:2]
    lienzo = cv2.copyMakeBorder(img, BORDE_PX, BORDE_PX, BORDE_PX, BORDE_PX, cv2.BORDER_CONSTANT, value=(255, 255, 255))

    def p(x, y):
        return (round(BORDE_PX + (x - xmin) * ppcm), round(BORDE_PX + (y - ymin) * ppcm))

    fina, gruesa = lienzo.copy(), lienzo.copy()
    for m in range(math.ceil(xmin / 100), math.floor((xmin + ancho / ppcm) / 100) + 1):
        destino = gruesa if m % 5 == 0 else fina
        cv2.line(destino, p(m * 100, ymin), p(m * 100, ymin + alto / ppcm), (255, 255, 255), 2 if m % 5 == 0 else 1)
    for m in range(math.ceil(ymin / 100), math.floor((ymin + alto / ppcm) / 100) + 1):
        destino = gruesa if m % 5 == 0 else fina
        cv2.line(destino, p(xmin, m * 100), p(xmin + ancho / ppcm, m * 100), (255, 255, 255), 2 if m % 5 == 0 else 1)
    lienzo = cv2.addWeighted(fina, 0.25, lienzo, 0.75, 0)
    lienzo = np.where((gruesa != cv2.copyMakeBorder(img, BORDE_PX, BORDE_PX, BORDE_PX, BORDE_PX, cv2.BORDER_CONSTANT,
                                                    value=(255, 255, 255))).any(2, keepdims=True),
                      cv2.addWeighted(gruesa, 0.6, lienzo, 0.4, 0), lienzo)
    letra = cv2.FONT_HERSHEY_SIMPLEX

    def texto(t, xy, escala=0.6, color=(0, 0, 0), grosor=1, centro=True):
        (tw, th), _ = cv2.getTextSize(t, letra, escala, grosor)
        org = (xy[0] - tw // 2, xy[1] + th // 2) if centro else xy
        cv2.putText(lienzo, t, org, letra, escala, color, grosor, cv2.LINE_AA)

    # Rótulos de los ejes cada 5 m (arriba y abajo para X, izquierda y derecha para Y).
    for m in range(math.ceil(xmin / 500) * 5, math.floor((xmin + ancho / ppcm) / 100) + 1, 5):
        x = p(m * 100, ymin)[0]
        texto(str(m), (x, BORDE_PX // 2))
        texto(str(m), (x, BORDE_PX + alto + BORDE_PX // 2))
    for m in range(math.ceil(ymin / 500) * 5, math.floor((ymin + alto / ppcm) / 100) + 1, 5):
        y = p(xmin, m * 100)[1]
        texto(str(m), (BORDE_PX // 2, y))
        texto(str(m), (BORDE_PX + ancho + BORDE_PX // 2, y))
    texto("X (m), hacia el Este ->", (BORDE_PX + 8, 16), 0.5, centro=False)
    texto("Y (m), hacia el Sur", (4, BORDE_PX - 10), 0.45, centro=False)

    # Lote, caseta y postes.
    lx, ly = build_layout()["lote"]
    cv2.rectangle(lienzo, p(0, 0), p(lx, ly), (255, 255, 0), 2)
    texto("Lote (0, 0)", (p(0, 0)[0] + 6, p(0, 0)[1] - 8), 0.55, (255, 255, 0), 2, centro=False)
    c = CASETA
    cv2.rectangle(lienzo, p(c["x0"], c["y0"]), p(c["x1"], c["y1"]), (0, 165, 255), 2)
    texto("Caseta", p((c["x0"] + c["x1"]) / 2, (c["y0"] + c["y1"]) / 2), 0.7, (0, 90, 200), 2)
    for cam in camaras():
        letra_cam = cam["camara"][-1]
        cv2.circle(lienzo, p(cam["x"], cam["y"]), 9, (0, 0, 255), 2)
        dx = math.cos(math.radians(cam["yaw"])) * 150
        dy = math.sin(math.radians(cam["yaw"])) * 150
        cv2.arrowedLine(lienzo, p(cam["x"], cam["y"]), p(cam["x"] + dx, cam["y"] + dy), (0, 0, 255), 2, tipLength=0.3)
        texto(f"Poste {cam['numero']} ({letra_cam})", (p(cam["x"], cam["y"])[0] + 14, p(cam["x"], cam["y"])[1] - 14), 0.6, (0, 0, 255), 2,
              centro=False)

    for a in arboles():
        texto(a["nombre"].split("_")[1], (p(a["x"], a["y"])[0] + 12, p(a["x"], a["y"])[1] + 12), 0.55, (0, 110, 0), 2,
              centro=False)
        cv2.circle(lienzo, p(a["x"], a["y"]), 5, (0, 110, 0), -1)

    # Norte y escala de 5 m.
    nx_, ny_ = BORDE_PX + ancho - 40, BORDE_PX + 90
    cv2.arrowedLine(lienzo, (nx_, ny_), (nx_, ny_ - 60), (0, 0, 0), 3, tipLength=0.35)
    texto("N", (nx_, ny_ + 18), 0.9, (0, 0, 0), 2)
    x0, y0 = BORDE_PX + 20, BORDE_PX + alto - 25
    cv2.rectangle(lienzo, (x0 - 6, y0 - 26), (x0 + round(500 * ppcm) + 6, y0 + 10), (255, 255, 255), -1)
    cv2.line(lienzo, (x0, y0), (x0 + round(500 * ppcm), y0), (0, 0, 0), 4)
    texto("5 m", (x0 + round(250 * ppcm), y0 - 14), 0.6)
    return lienzo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prefijo", nargs="?", default="docs/capturas/vista_superior")
    ap.add_argument("--margen", type=float, default=10.0, help="metros alrededor del lote y la caseta")
    ap.add_argument("--px-m", type=int, default=40, help="píxeles por metro")
    ap.add_argument("--con-motos", action="store_true")
    ap.add_argument("--ev", type=float, default=14.0, help="exposición fija (EV100) durante el mosaico")
    args = ap.parse_args()
    prefijo = Path(args.prefijo)
    prefijo.parent.mkdir(parents=True, exist_ok=True)
    lx, ly = build_layout()["lote"]
    m = args.margen * 100
    xmin, xmax = min(0, CASETA["x0"]) - m, lx + m
    ymin, ymax = -m, ly + m

    u = Unreal()
    marcadores_visibles(u, False)
    visor.vista_juego(u, True)          # sin íconos ni ejes del editor
    visor.fijar_fov(u, FOV_MOSAICO)
    try:
        if not args.con_motos:
            poblar(u, plan_escena(42, 0.0))
        aplicar_clima(u, plan_clima(42, hora="12:00", clima="despejado", fecha="2026-03-20"))
        exposicion(u, args.ev)
        time.sleep(2.5)
        t = time.time()
        img = mosaico(u, xmin, xmax, ymin, ymax, args.px_m)
        print(f"Mosaico {img.shape[1]}x{img.shape[0]} px en {time.time() - t:.0f} s")
    finally:
        exposicion(u)
        poblar(u, plan_escena(42, 0.4))
        aplicar_clima(u, plan_clima(42, hora="10:00", clima="despejado", fecha="2026-03-20"))
        marcadores_visibles(u, True)
        visor.vista_juego(u, False)
        visor.fijar_fov(u, FOV_VISOR)
    cv2.imwrite(str(prefijo.with_name(prefijo.name + "_limpia.png")), img)
    cv2.imwrite(str(prefijo.with_suffix(".png")), anotar(img, xmin, ymin, args.px_m))
    print("Escrito", prefijo.with_suffix(".png"))


if __name__ == "__main__":
    main()
