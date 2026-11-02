"""Prepara el cambio de color de las motos: rehace M_MotoPBR y mide la pintura de cada modelo.

Uso (editor abierto; antes: importar_motos.py):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\colores_motos.py

M_MotoPBR recibe el color de cada moto por Custom Primitive Data (ver importar_motos.pintar). Para conservar las luces y
sombras de la pintura al cambiarle el tono, cada instancia necesita saber qué tan clara es su pintura original
(parámetro LuzPintura): aquí se mide en la textura, como la luminancia mediana de los píxeles saturados.
Imprime qué parte de la textura de cada modelo se puede recolorear: un modelo casi negro apenas cambia.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generar_materiales import lineal  # noqa: E402
from gltf_a_obj import describir_materiales  # noqa: E402
from importar_motos import FUENTES, LUZ_MINIMA_PINTURA, SATURACION_PINTURA, material_maestro, nombre_asset  # noqa: E402
from motos import modelos  # noqa: E402
from unreal_mcp import ASSET, MAT_INST, Unreal  # noqa: E402

LADO_MEDICION = 512
MINIMO_PINTURA = 0.005          # fracción de la textura por debajo de la cual se deja el valor por defecto


def medir(archivo, factor):
    """(luminancia mediana de la pintura, fracción de la textura que es pintura), en lineal. Sin textura, el color del
    material es el factor de glTF."""
    if archivo is None:
        c = np.array(factor[:3], float).reshape(1, 1, 3)
    else:
        img = cv2.resize(cv2.imread(str(archivo), cv2.IMREAD_COLOR), (LADO_MEDICION, LADO_MEDICION),
                         interpolation=cv2.INTER_AREA)
        c = lineal(img[..., ::-1].astype(float)) * np.array(factor[:3])
    alto, bajo = c.max(2), c.min(2)
    luz = c @ np.array([0.3, 0.59, 0.11])
    pintura = ((alto - bajo) / np.maximum(alto, 0.02) > SATURACION_PINTURA[1]) & (luz > LUZ_MINIMA_PINTURA[1])
    if pintura.mean() < MINIMO_PINTURA:
        return None, float(pintura.mean())
    return float(np.median(luz[pintura])), float(pintura.mean())


def main():
    u = Unreal()
    material_maestro(u)
    print("M_MotoPBR rehecho")
    for carpeta in sorted(modelos()):
        nombre = nombre_asset(carpeta)
        d = json.loads((FUENTES / carpeta / "scene.gltf").read_text(encoding="utf-8"))
        partes = []
        for m in describir_materiales(d):
            if m["vidrio"]:
                continue
            archivo = FUENTES / carpeta / m["base_tex"].replace("%20", " ") if m["base_tex"] else None
            luz, frac = medir(archivo, m["base_color"])
            if luz is None:
                continue
            ruta = f"/Game/Motos/{nombre}/Materiales/MI_{nombre}_{m['indice']}"
            u.herramienta(MAT_INST, "set_scalar_parameter", instance={"refPath": f"{ruta}.MI_{nombre}_{m['indice']}"},
                          name="LuzPintura", value=max(luz, 0.01))
            partes.append(f"mat{m['indice']}: luz {luz:.3f}, {frac:.0%}")
        print(f"{carpeta}: {'; '.join(partes) or 'sin pintura de color'}", flush=True)
    u.herramienta(ASSET, "save_assets", asset_paths=[])


if __name__ == "__main__":
    main()
