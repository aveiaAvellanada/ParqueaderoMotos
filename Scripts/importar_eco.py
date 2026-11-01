"""Importa las plantas de la franja alrededor del lote (mallas de eco_mallas.py) y el piso de bosque.

Uso (editor abierto; antes: descomprimir_eco.py, eco_mallas.py e importar_arboles.py, que crea los materiales):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\importar_eco.py [Planta ...]   (sin argumentos: todas)

- /Game/Eco/<Planta>/SM_<Planta>, con una instancia de M_ArbolHojas (si la textura tiene alfa: hojas
  recortadas, dos caras) o de M_ArbolTronco (opaco) por slot. Los modelos realistas (paquete tropical, juncos)
  quedan con su color; los de estilo anime y el arbusto verde (verde muy saturado) llevan un tinte a verdes de
  follaje tropical; el arbolito sin texturas usa su color de glTF sobre una textura blanca.
- Piso de bosque (Poly Haven, CC0): texturas reducidas a 2K en /Game/Eco/Piso/ (color, normal OpenGL, rugosidad).
/Content/Eco/ no va en git (licencia estándar de Sketchfab en varios modelos); se regenera con este script.
"""
import json
import random
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eco_mallas import FUENTES, RUTA_DATOS, SALIDA  # noqa: E402
from importar_arboles import HOJAS_SRGB, color_medio, lineal  # noqa: E402
from importar_motos import SM, importar_textura, nombre_asset  # noqa: E402
from unreal_mcp import ASSET, MAT_INST, Unreal  # noqa: E402

CARPETA = "/Game/Eco"
HOJAS = "/Game/Materiales/M_ArbolHojas.M_ArbolHojas"
TRONCO = "/Game/Materiales/M_ArbolTronco.M_ArbolTronco"
BLANCO = {"refPath": "/Game/Caseta/Texturas/T_Caseta_Blanco.T_Caseta_Blanco"}
PISO = FUENTES / "forrest_ground_01_4k.gltf" / "textures"
TRABAJO = Path(__file__).resolve().parent.parent / "Recursos" / "eco_piso"
SEMILLA = 11


def tiene_alfa(archivo):
    im = cv2.imread(str(archivo), cv2.IMREAD_UNCHANGED)
    return im.ndim == 3 and im.shape[2] == 4 and (im[..., 3] < 128).mean() > 0.02


def importar_planta(u, nombre, d, rng):
    destino = f"{CARPETA}/{nombre}"
    if u.herramienta(ASSET, "exists", path=destino):
        u.herramienta(ASSET, "delete", path=destino)
    u.herramienta(SM, "import_file", folder_path=destino, asset_name=f"SM_{nombre}",
                  source_file=str(SALIDA / nombre / "modelo.obj"), import_materials=True, import_textures=False,
                  combine_meshes=True)
    malla = {"refPath": f"{destino}/SM_{nombre}.SM_{nombre}"}
    slots = u.herramienta(SM, "get_material_slots", mesh=malla)
    objetivo = lineal(HOJAS_SRGB[rng.randrange(len(HOJAS_SRGB))]) * (1 + rng.uniform(-0.08, 0.08))
    for m in d["materiales"]:
        if m["slot"] not in slots:
            continue
        archivo = FUENTES / d["carpeta"] / m["base_tex"] if m["base_tex"] else None
        hoja = archivo is not None and tiene_alfa(archivo)
        mi = u.herramienta(MAT_INST, "create", folder_path=destino, asset_name=f"MI_{nombre}_{m['indice']}",
                           parent={"refPath": HOJAS if hoja else TRONCO})
        if archivo is not None:
            tex = importar_textura(u, f"{CARPETA}/Texturas/{nombre_asset(d['carpeta'])}",
                                   "T_" + nombre_asset(Path(m["base_tex"]).stem), archivo, "color")
            tinte = np.ones(3)
            if d["anime"] or d["carpeta"] == "green_bush":
                tinte = objetivo / color_medio(archivo, hoja)
        else:
            tex, tinte = BLANCO, np.array(m["base_color"][:3], float)
        u.herramienta(MAT_INST, "set_texture_parameter", instance=mi, name="ColorBase", value=tex)
        r, g, b = tinte.tolist()
        u.herramienta(MAT_INST, "set_vector_parameter", instance=mi, name="Tinte", value={"r": r, "g": g, "b": b, "a": 1})
        u.herramienta(SM, "set_material", mesh=malla, slot_name=m["slot"], material=mi)
    for a in u.herramienta(ASSET, "find_assets", folder_path=destino, name="mat_", recursive=False) or []:
        u.herramienta(ASSET, "delete", path=a)
    u.herramienta(ASSET, "save_assets", asset_paths=[])
    b = u.herramienta(SM, "get_bounds", mesh=malla)
    print(f"{nombre}: {d['triangulos']} tri, {len(slots)} slots, caja {[round(b['max'][k] - b['min'][k]) for k in 'xyz']} cm")


def texturas_piso(u):
    """Texturas del piso de bosque a 2K (las de 4K pesan ~32 MB y no se notan desde las cámaras)."""
    TRABAJO.mkdir(parents=True, exist_ok=True)
    refs = {}
    for clave, sufijo, tipo in (("color", "diff", "color"), ("normal", "nor_gl", "normal"), ("rugosidad", "rough", "lineal")):
        src = PISO / f"forrest_ground_01_{sufijo}_4k.jpg"
        dst = TRABAJO / f"T_PisoBosque_{clave}.png"
        cv2.imwrite(str(dst), cv2.resize(cv2.imread(str(src), cv2.IMREAD_COLOR), (2048, 2048), interpolation=cv2.INTER_AREA))
        refs[clave] = importar_textura(u, f"{CARPETA}/Piso", f"T_PisoBosque_{clave}", dst, tipo)
    u.herramienta(ASSET, "save_assets", asset_paths=[])
    return refs


def main():
    datos = json.loads(RUTA_DATOS.read_text(encoding="utf-8"))
    elegidos = [a for a in sys.argv[1:] if not a.startswith("--")] or list(datos)
    u = Unreal()
    if "--solo-plantas" not in sys.argv:
        print("Piso:", [r["refPath"] for r in texturas_piso(u).values()])
    for nombre in elegidos:
        importar_planta(u, nombre, datos[nombre], random.Random(f"{SEMILLA}-{nombre}"))


if __name__ == "__main__":
    main()
