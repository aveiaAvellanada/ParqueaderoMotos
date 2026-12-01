"""Flechas de sentido pintadas en el piso: dos por pasillo, en su mitad, siempre circulando por la derecha.

Uso (editor abierto; antes: generar_parqueadero.py):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\generar_flechas.py [--solo-plan]

Camilo (2026-11-01, foto docs/referencias/flechas_pasillo.webp): flechas blancas una al lado de la otra, en sentidos
contrarios. En los pasillos Este-Oeste la de la mitad sur va hacia el Este y la de la mitad norte hacia el Oeste. Medidas
en el video de las cámaras reales (PUNTOS). Un poco movidas y giradas al azar porque se pintan a mano.
Posición (2026-11-11): en el video de las cámaras reales 1 y 3 los pares de los pasillos 3, 4 y 5 están a x ≈ 11,2 m (las
dos cámaras coinciden), no en la mitad del lote; el lote real no tiene franja libre al oeste, así que no lleva flechas ahí.
Una malla plana (Scripts escribe el OBJ) con MI_Flecha, una instancia blanca de M_PinturaLinea con la humedad y los
charcos de las líneas. Desde el 2026-11-11 el desgaste de las flechas que se ven de cerca es el medido en el video
(desgaste_lineas.py las mide y las escribe en T_DesgasteLote: a las cuatro más cercanas les queda del 54 al 100 % de
pintura, 80 % de media); las demás llevan PINTURA_SIN_MEDIDA con el ruido. Antes el ruido las dejaba casi borradas. También crea MI_PinturaBlanca (sin mapa), la que usa generar_entrada.py. ISM en la carpeta "Flechas"
del Outliner. Es idempotente.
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
from motos import CARRIL, bandas_pasillo  # noqa: E402
from unreal_mcp import ASSET, Unreal, crear_ism, matriz  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
CARPETA = "Flechas"
CARPETA_ASSETS = "/Game/Senalizacion"
OBJ = RAIZ / "Recursos" / "senalizacion" / "flecha.obj"
COLOR = (0.72, 0.72, 0.69)      # blanco de pintura de tráfico, algo sucio (lineal): el de MI_PinturaBlanca (entrada)
# Las flechas del lote son tan blancas como las líneas en el video (contraste con el piso 2,0-2,4): su mismo color.
Z = 0.35                        # sobre el piso, a la altura de las líneas
SEMILLA = 5
JUEGO = (8.0, 1.5)              # cm y grados de variación a mano
X_FLECHAS = 1120.0              # cm, medido en el video de las cámaras reales
PINTURA_SIN_MEDIDA = 0.8        # fracción con pintura de las flechas que el video no ve de cerca (la media medida)

# Silueta (cm, punta hacia +X): asta delgada y cabeza triangular. Medida el 2026-11-11 en ortofotos del piso (1 cm por
# píxel, proyectando una rejilla del piso a la imagen con la calibración) del video de las cámaras reales a las 13:00:
# 215-220 cm de largo, asta de 4-7 cm, cabeza de 28-37 cm de ancho y 33-47 de largo. Antes era una flecha de 170 cm con
# el cuerpo de 10-16 cm y una cabeza de 60 cm de ancho, estimada en una foto.
PUNTOS = [(-110, -3.5), (68, -3.5), (68, 3.5), (-110, 3.5), (106, 0), (62, 16), (62, -16)]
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
        poner(X_FLECHAS, yc + CARRIL, 0.0)        # hacia el Este, por el Sur
        poner(X_FLECHAS, yc - CARRIL, 180.0)      # hacia el Oeste, por el Norte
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
    maestro = {"refPath": "/Game/Materiales/M_PinturaLinea.M_PinturaLinea"}
    instancia(u, "MI_PinturaBlanca", maestro, vectores={"ColorPintura": COLOR})          # la de generar_entrada.py
    from desgaste_lineas import cobertura_a_umbral
    umbral = round(float(cobertura_a_umbral()(PINTURA_SIN_MEDIDA)), 4)
    from generar_materiales import PINTURA, lineal
    color_flecha = [round(float(v), 4) for v in lineal(PINTURA["blanca"])]
    pintura = instancia(u, "MI_Flecha", maestro, vectores={"ColorPintura": color_flecha},
                        escalares={"UsarMapaDesgaste": 1.0, "UmbralDesgaste": umbral, "UmbralDesgasteMin": umbral})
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
