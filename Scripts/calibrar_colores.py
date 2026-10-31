"""Calcula los tintes de los materiales comparando la foto real del lote con las texturas descargadas.

Uso: pipeline\\.venv\\Scripts\\python.exe -I Scripts\\calibrar_colores.py [foto]

Si se pasa la foto, primero recorta zonas de referencia (sin personas) en docs/referencias/. Después mide
el color medio de cada referencia y de la textura correspondiente y escribe en Scripts/datos/tintes.json el
factor (en espacio lineal) por el que hay que multiplicar la textura para que su color medio sea el de la foto.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
REFS = RAIZ / "docs" / "referencias"
TEX = RAIZ / "Recursos" / "texturas"
# zona: (x0, y0, x1, y1) como fracción de la foto 960x1280 del puesto (sin la persona)
RECORTES = {
    "concreto": (0.35, 0.06, 0.64, 0.44),
    "pintura": (0.68, 0.02, 0.76, 0.62),
    "tope": (0.36, 0.745, 0.65, 0.82),
}
PARES = {   # referencia -> (textura, máscara de píxeles a medir en la referencia)
    "concreto": ("concreto_lote", "no_amarillo"),
    "pintura": ("Paint006", "amarillo"),
    "tope": ("Concrete046", "claro"),
}


def lineal(c):
    c = c / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def mascara(img, tipo):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    amarillo = (hsv[..., 0] >= 15) & (hsv[..., 0] <= 40) & (hsv[..., 1] > 90)
    if tipo == "amarillo":
        return amarillo
    if tipo == "claro":
        return hsv[..., 2] > 150
    return ~amarillo


def color_medio(img, m=None):
    px = img.reshape(-1, 3)[m.reshape(-1)] if m is not None else img.reshape(-1, 3)
    return lineal(px.astype(np.float64)).mean(0)[::-1]   # RGB lineal


def main():
    REFS.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) > 1:
        foto = cv2.imread(sys.argv[1])
        h, w = foto.shape[:2]
        for nombre, (x0, y0, x1, y1) in RECORTES.items():
            cv2.imwrite(str(REFS / f"{nombre}.png"), foto[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)])
        print("Recortes guardados en", REFS)
    tintes = {}
    for ref, (tex, tipo) in PARES.items():
        img = cv2.imread(str(REFS / f"{ref}.png"))
        objetivo = color_medio(img, mascara(img, tipo))
        archivo = next((TEX / tex).glob("color.*"))
        textura = color_medio(cv2.resize(cv2.imread(str(archivo)), (512, 512)))
        factor = objetivo / textura
        tintes[ref] = {"textura": tex, "factor_lineal": [round(float(v), 4) for v in factor],
                       "color_foto_srgb": [int(round(255 * (v ** (1 / 2.2)))) for v in objetivo],
                       "color_textura_srgb": [int(round(255 * (v ** (1 / 2.2)))) for v in textura]}
        print(f"{ref:<9} foto {tintes[ref]['color_foto_srgb']}  textura {tex} {tintes[ref]['color_textura_srgb']}  "
              f"factor {tintes[ref]['factor_lineal']}")
    (RAIZ / "Scripts" / "datos" / "tintes.json").write_text(json.dumps(tintes, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
