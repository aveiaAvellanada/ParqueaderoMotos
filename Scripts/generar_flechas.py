"""Flechas de sentido pintadas en el piso: dos por pasillo, en su mitad, siempre circulando por la derecha.

Uso (editor abierto; antes: generar_parqueadero.py):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\generar_flechas.py [--solo-plan]

Camilo (2026-11-01, foto docs/referencias/flechas_pasillo.webp): flechas blancas una al lado de la otra, en sentidos
contrarios. En los pasillos Este-Oeste la de la mitad sur va hacia el Este y la de la mitad norte hacia el Oeste; en la
franja oeste (Norte-Sur) la de la mitad oeste va hacia el Sur y la de la mitad este hacia el Norte. Medidas estimadas en
la foto comparando con el ancho de un puesto. Un poco movidas y giradas al azar porque se pintan a mano.
Una malla plana (Scripts escribe el OBJ) con una instancia blanca de M_PinturaLinea: el mismo desgaste, humedad y charcos
de las líneas amarillas. ISM en la carpeta "Flechas" del Outliner. Es idempotente.
"""
import json
import random
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generar_materiales import instancia  # noqa: E402
from gltf_a_obj import escribir_obj  # noqa: E402
from importar_motos import SM  # noqa: E402
from layout_parqueadero import build_layout  # noqa: E402
from motos import CARRIL, X_FRANJA_OESTE, bandas_pasillo  # noqa: E402
from unreal_mcp import ASSET, Unreal, crear_ism, matriz  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
CARPETA = "Flechas"
CARPETA_ASSETS = "/Game/Senalizacion"
OBJ = RAIZ / "Recursos" / "senalizacion" / "flecha.obj"
COLOR = (0.72, 0.72, 0.69)      # blanco de pintura de tráfico, algo sucio (lineal)
Z = 0.35                        # sobre el piso, a la altura de las líneas
SEMILLA = 5
JUEGO = (8.0, 1.5)              # cm y grados de variación a mano

# Silueta (cm, punta hacia +X): cuerpo que se ensancha un poco hacia la punta y cabeza con las aletas hacia atrás.
PUNTOS = [(-85, -5), (26, -8), (26, 8), (-85, 5), (85, 0), (10, 30), (10, -30)]
TRIANGULOS = [(0, 1, 2), (0, 2, 3), (4, 5, 2), (4, 2, 1), (4, 1, 6)]


def plan_flechas(semilla=SEMILLA):
    """[{x, y, yaw}] en cm y grados."""
    rng = random.Random(semilla)
    d = build_layout()
    lx, _ = d["lote"]
    out = []

    def poner(x, y, yaw):
        out.append(dict(x=round(x + rng.uniform(-JUEGO[0], JUEGO[0]), 1), y=round(y + rng.uniform(-JUEGO[0] / 3, JUEGO[0] / 3), 1),
                        yaw=round(yaw + rng.uniform(-JUEGO[1], JUEGO[1]), 2)))

    for y0, y1 in bandas_pasillo(d["puestos"]):
        yc = (y0 + y1) / 2
        poner(lx / 2, yc + CARRIL, 0.0)        # hacia el Este, por el Sur
        poner(lx / 2, yc - CARRIL, 180.0)      # hacia el Oeste, por el Norte
    # Franja oeste: a la altura del centro de la tercera fila doble (en la mitad del lote cae el cruce con un pasillo).
    fila = next(m for m in d["modulos"] if m["nombre"] == "Doble_3")
    y = fila["y0"] + fila["largo"] / 2
    poner(X_FRANJA_OESTE - CARRIL, y, 90.0)    # hacia el Sur, por el Oeste
    poner(X_FRANJA_OESTE + CARRIL, y, -90.0)   # hacia el Norte, por el Este
    return out


def escribir_malla():
    OBJ.parent.mkdir(parents=True, exist_ok=True)
    xy = np.array(PUNTOS, float)
    pos = np.c_[xy, np.zeros(len(xy))]
    nrm = np.tile((0.0, 0.0, 1.0), (len(xy), 1))
    escribir_obj({"0": [(pos, nrm, xy / 100, np.array(TRIANGULOS, np.int64))]}, OBJ, "generar_flechas.py")


def main():
    plan = plan_flechas()
    print(f"{len(plan)} flechas")
    (RAIZ / "Scripts" / "datos" / "flechas.json").write_text(json.dumps(plan, indent=1), encoding="utf-8")
    if "--solo-plan" in sys.argv:
        return
    u = Unreal()
    print(f"Borradas {u.borrar_carpeta(CARPETA)} instancias anteriores")
    if u.herramienta(ASSET, "exists", path=CARPETA_ASSETS):
        u.herramienta(ASSET, "delete", path=CARPETA_ASSETS)
    escribir_malla()
    u.herramienta(SM, "import_file", folder_path=CARPETA_ASSETS, asset_name="SM_FlechaPiso", source_file=str(OBJ),
                  import_materials=True, import_textures=False, combine_meshes=True)
    malla = {"refPath": f"{CARPETA_ASSETS}/SM_FlechaPiso.SM_FlechaPiso"}
    pintura = instancia(u, "MI_PinturaBlanca", {"refPath": "/Game/Materiales/M_PinturaLinea.M_PinturaLinea"},
                        vectores={"ColorPintura": COLOR})
    for slot in u.herramienta(SM, "get_material_slots", mesh=malla):
        u.herramienta(SM, "set_material", mesh=malla, slot_name=slot, material=pintura)
    for a in u.herramienta(ASSET, "find_assets", folder_path=CARPETA_ASSETS, name="mat_", recursive=False) or []:
        u.herramienta(ASSET, "delete", path=a)
    u.herramienta(ASSET, "save_assets", asset_paths=[])
    crear_ism(u, "Flechas_Piso", CARPETA, malla["refPath"], None, [matriz(f["x"], f["y"], Z, yaw=f["yaw"]) for f in plan],
              sombra=False)
    u.guardar_y_recargar()
    print("Nivel guardado y recargado")


if __name__ == "__main__":
    main()
