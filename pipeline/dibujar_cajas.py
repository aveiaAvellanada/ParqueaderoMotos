"""Verificación de las etiquetas (sección 8): dibuja con OpenCV las cajas YOLO sobre las imágenes.

Uso: pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\dibujar_cajas.py dataset\\prueba_fase5 [--n 50]
         [--descartadas] [--por-hoja 4]

Lee las cajas de labels/<nombre>.txt (lo mismo que leerá YOLO: "clase cx cy w h" normalizado), las dibuja en
verde y escribe revision/<nombre>.jpg y hojas de revisión revision/hoja_XX.jpg (2 columnas). Con
--descartadas dibuja en rojo, desde meta/<nombre>.json, las motos que se dejaron sin anotar (poco visibles o
muy pequeñas). Comprueba además que cada línea tenga 5 campos, clase 0 y valores normalizados dentro de [0, 1].
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np


def leer_yolo(ruta, ancho, alto):
    cajas, errores = [], []
    for i, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1):
        campos = linea.split()
        if len(campos) != 5:
            errores.append(f"{ruta.name}:{i}: {len(campos)} campos")
            continue
        c, cx, cy, w, h = int(campos[0]), *map(float, campos[1:])
        if c != 0 or not all(0 <= v <= 1 for v in (cx, cy, w, h)) or w <= 0 or h <= 0:
            errores.append(f"{ruta.name}:{i}: valores fuera de rango {campos}")
        cajas.append(((cx - w / 2) * ancho, (cy - h / 2) * alto, (cx + w / 2) * ancho, (cy + h / 2) * alto))
    return cajas, errores


def dibujar(img, cajas, descartadas=()):
    for x0, y0, x1, y1 in descartadas:
        cv2.rectangle(img, (round(x0), round(y0)), (round(x1), round(y1)), (0, 0, 255), 1)
    for x0, y0, x1, y1 in cajas:
        cv2.rectangle(img, (round(x0), round(y0)), (round(x1), round(y1)), (0, 255, 0), 1)
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset")
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--descartadas", action="store_true")
    ap.add_argument("--por-hoja", type=int, default=4)
    args = ap.parse_args()
    raiz = Path(args.dataset)
    salida = raiz / "revision"
    salida.mkdir(exist_ok=True)
    imagenes = sorted((raiz / "images").glob("*.jpg"))[:args.n]
    todos_errores, miniaturas = [], []
    for ruta in imagenes:
        img = cv2.imread(str(ruta))
        alto, ancho = img.shape[:2]
        cajas, errores = leer_yolo(raiz / "labels" / f"{ruta.stem}.txt", ancho, alto)
        todos_errores += errores
        meta = json.loads((raiz / "meta" / f"{ruta.stem}.json").read_text(encoding="utf-8"))
        if len(cajas) != meta["motos"]:
            todos_errores.append(f"{ruta.stem}: {len(cajas)} cajas en labels y {meta['motos']} en meta")
        desc = [d["caja"] for d in meta["descartadas"]] if args.descartadas else []
        dibujar(img, cajas, desc)
        texto = (f"{ruta.stem}  {meta['clima']['hora']} {meta['clima']['clima']}  ocupacion "
                 f"{meta['escena']['ocupacion']:.0%}  {len(cajas)} motos")
        cv2.rectangle(img, (0, 0), (ancho, 22), (0, 0, 0), -1)
        cv2.putText(img, texto, (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        cv2.imwrite(str(salida / f"{ruta.stem}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 90])
        miniaturas.append(img)
    k = args.por_hoja
    for i in range(0, len(miniaturas), k):
        grupo = miniaturas[i:i + k]
        grupo += [np.zeros_like(grupo[0])] * (k - len(grupo))
        filas = [np.hstack(grupo[j:j + 2]) for j in range(0, k, 2)]
        cv2.imwrite(str(salida / f"hoja_{i // k + 1:02d}.jpg"), np.vstack(filas), [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(f"{len(imagenes)} imágenes dibujadas en {salida}; {len(todos_errores)} errores de formato")
    for e in todos_errores[:20]:
        print("  ", e)
    sys.exit(1 if todos_errores else 0)


if __name__ == "__main__":
    main()
