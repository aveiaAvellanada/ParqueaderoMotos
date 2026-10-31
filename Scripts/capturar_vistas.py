"""Capturas de revisión: vista de cada CamaraVigilancia_* (16:9, 1280x720), cenital general y vista oblicua.

Uso: pipeline\\.venv\\Scripts\\python.exe Scripts\\capturar_vistas.py docs/capturas/fase2 [--sin-marcadores]

Las poses de las cámaras se leen del editor (no del script), así que la captura muestra lo que hay en el nivel.
Las capturas usan el visor del editor (autoexposición del editor, sprites de editor visibles).
--sin-marcadores oculta los planos azules de los puestos durante las capturas y luego los vuelve a mostrar.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))
from entorno_parqueadero import CAMARA_ASPECTO, POSTES  # noqa: E402
from unreal_mcp import ACTOR, OBJECT, Unreal, rotacion_hacia  # noqa: E402

AREA_CENITAL = (-3300, -3500, 6300, 7100)   # x0, y0, x1, y1: árboles medidos + un poco de relleno


def marcadores_visibles(u, visibles):
    refs = u.actores_en_carpeta("Parqueadero/Puestos")
    u.lote([(f"{OBJECT}.set_properties", {"instance": {"refPath": r["refPath"] + ".StaticMeshComponent0"},
                                           "values": json.dumps({"bVisible": visibles})}) for r in refs])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prefijo", nargs="?", default="docs/capturas/fase2")
    ap.add_argument("--sin-marcadores", action="store_true")
    args = ap.parse_args()
    prefijo = Path(args.prefijo)
    prefijo.parent.mkdir(parents=True, exist_ok=True)
    u = Unreal()
    if args.sin_marcadores:
        marcadores_visibles(u, False)
    try:
        capturar(u, prefijo)
    finally:
        if args.sin_marcadores:
            marcadores_visibles(u, True)


def capturar(u, prefijo):
    camaras = {u.herramienta(ACTOR, "get_label", actor=r): r for r in u.actores_en_carpeta("Entorno/Vigilancia")}
    for p in POSTES:
        xf = u.herramienta(ACTOR, "get_actor_transform", actor=camaras[p["camara"]])
        loc, rot = xf["location"], xf["rotation"]
        ruta = prefijo.with_name(f"{prefijo.name}_{p['camara']}.png")
        u.capturar(ruta, (loc["x"], loc["y"], loc["z"]), (rot["pitch"], rot["yaw"], rot["roll"]), aspecto=CAMARA_ASPECTO)
        print(f"{ruta.name}: yaw {rot['yaw']:.1f}, pitch {rot['pitch']:.1f}")

    # Cenital general, Norte arriba: yaw -90 y pitch -90 dejan +X a la derecha y -Y (Norte) arriba.
    x0, y0, x1, y1 = AREA_CENITAL
    ruta = prefijo.with_name(f"{prefijo.name}_cenital_general.png")
    prueba = u.capturar(ruta, ((x0 + x1) / 2, (y0 + y1) / 2, 10000), (-90, -90, 0), ancho=None)
    alto_img, ancho_img = cv2.imread(str(ruta)).shape[:2]
    th = math.tan(math.radians(prueba["cameraFOV"] / 2))
    altura = max((x1 - x0) / 2 / th, (y1 - y0) / 2 / (th * alto_img / ancho_img))
    u.capturar(ruta, ((x0 + x1) / 2, (y0 + y1) / 2, altura), (-90, -90, 0))
    print(f"{ruta.name}: altura {altura / 100:.0f} m")

    origen, destino = (-2600, 7600, 2600), (1320, 2264, 0)
    ruta = prefijo.with_name(f"{prefijo.name}_vista_suroeste.png")
    u.capturar(ruta, origen, rotacion_hacia(origen, destino))
    print(ruta.name)


if __name__ == "__main__":
    main()
