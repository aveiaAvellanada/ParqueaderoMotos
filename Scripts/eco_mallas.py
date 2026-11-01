"""Mallas de la vegetación de la franja alrededor del lote (modelos de eco/, descomprimidos en Recursos/eco/).

Uso: pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\eco_mallas.py      (no necesita el editor)

Cada planta (los paquetes traen varias: se separan por su nodo en el glTF) se pone de pie (Z arriba), se centra
en planta, se apoya en Z = 0 y se escala sin deformar a una altura natural (PLANTAS). Escribe
Recursos/eco_obj/<planta>/modelo.obj y Scripts/datos/eco_mallas.json (alto, radio, materiales, licencia).
"""
import json
import re
import sys
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "Scripts"))
from gltf_a_obj import cargar_trozos, describir_materiales, escribir_obj  # noqa: E402

FUENTES = RAIZ / "Recursos" / "eco"
SALIDA = RAIZ / "Recursos" / "eco_obj"
RUTA_DATOS = RAIZ / "Scripts" / "datos" / "eco_mallas.json"
ROT = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)    # glTF (Y arriba) -> Z arriba, sin espejo
TROPICAL = "tropical_plants_pack_m02p"

# nombre: (carpeta, nodo del glTF o None = todo el modelo, alto en cm, tipo, estilo anime)
PLANTAS = {
    "Palma_1": (TROPICAL, 3, 450, "palma", False),
    "Palma_2": (TROPICAL, 6, 380, "palma", False),
    "Palma_3": (TROPICAL, 9, 320, "palma", False),
    "Banano_1": (TROPICAL, 12, 350, "banano", False),
    "Banano_2": (TROPICAL, 15, 300, "banano", False),
    "Helecho_1": (TROPICAL, 18, 90, "helecho", False),
    "Helecho_2": (TROPICAL, 20, 75, "helecho", False),
    "Helecho_3": (TROPICAL, 22, 80, "helecho", False),
    "Helecho_4": (TROPICAL, 24, 65, "helecho", False),
    "Helecho_5": (TROPICAL, 26, 100, "helecho", False),
    "Helecho_6": (TROPICAL, 28, 70, "helecho", False),
    "Monstera_1": (TROPICAL, 30, 130, "monstera", False),
    "Monstera_2": (TROPICAL, 33, 110, "monstera", False),
    "Monstera_3": (TROPICAL, 37, 140, "monstera", False),
    "Monstera_4": (TROPICAL, 40, 100, "monstera", False),
    "Arbusto_Verde": ("green_bush", None, 120, "arbusto", False),
    "Arbusto_1": ("jabami_anime_bush_v1", 3, 140, "arbusto", True),
    "Arbusto_2": ("jabami_anime_bush_v1", 6, 110, "arbusto", True),
    "Arbusto_3": ("jabami_anime_bush_v1", 9, 160, "arbusto", True),
    "Arbusto_4": ("jabami_anime_bush_v1", 12, 90, "arbusto", True),
    "Juncos": ("conen__cattail__low_poly", None, 160, "juncos", False),
    "Arbolito": ("simple_tree", None, 450, "arbolito", False),
}


def licencia(carpeta):
    texto = (FUENTES / carpeta / "license.txt").read_text(encoding="utf-8", errors="replace")

    def campo(k):
        m = re.search(rf"\*\s*{k}:\s*(.+)", texto)
        return m.group(1).strip() if m else ""

    return {"titulo": campo("title"), "fuente": campo("source"), "autor": campo("author"),
            "licencia": campo("license type")}


def preparar(nombre, carpeta, nodo, alto):
    gltf = next((FUENTES / carpeta).glob("*.gltf"))
    trozos, d = cargar_trozos(gltf, solo=nodo)
    mats = describir_materiales(d)
    todas = np.vstack([t[0] for l in trozos.values() for t in l]) @ ROT.T
    mn, mx = todas.min(0), todas.max(0)
    centro = np.array([(mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, mn[2]])
    f = alto / (mx[2] - mn[2])
    salida = {}
    for m, lista in trozos.items():
        salida[m] = []
        for pos, nrm, uv, idx in lista:
            p = (pos @ ROT.T - centro) * f
            n = nrm @ ROT.T if nrm is not None else None
            salida[m].append((p, n, uv, idx))
    carpeta_obj = SALIDA / nombre
    carpeta_obj.mkdir(parents=True, exist_ok=True)
    tri = escribir_obj(salida, carpeta_obj / "modelo.obj", f"{carpeta}/{gltf.name}")
    p = np.vstack([t[0] for l in salida.values() for t in l])
    radio = float(np.percentile(np.hypot(p[:, 0], p[:, 1]), 97))
    usados = sorted(salida)
    return dict(carpeta=carpeta, nodo=nodo, triangulos=tri, alto=round(float(p[:, 2].max()), 1),
                radio=round(radio, 1), slots=[f"mat_{m}" for m in usados],
                materiales=[m for m in mats if m["indice"] in usados], licencia=licencia(carpeta))


def main():
    datos = {}
    for nombre, (carpeta, nodo, alto, tipo, anime) in PLANTAS.items():
        r = preparar(nombre, carpeta, nodo, alto)
        datos[nombre] = dict(r, tipo=tipo, anime=anime)
        print(f"{nombre}: {r['triangulos']} tri, alto {r['alto'] / 100:.2f} m, radio {r['radio'] / 100:.2f} m, "
              f"materiales {[m['nombre'][:22] + '/' + m['alfa'] for m in r['materiales']]}")
    RUTA_DATOS.write_text(json.dumps(datos, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
