"""Importa las personas (mallas de personas_mallas.py) a /Game/Personas.

Uso (editor abierto; antes: descomprimir_personas.py y personas_mallas.py):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\importar_personas.py [pose ...]   (sin argumentos: todas)

- Una textura a 2K por cuerpo (las originales miden 8K y desde las cámaras una persona ocupa menos de 200 píxeles) y
  una instancia de M_MotoPBR por cuerpo, sin metal y con rugosidad de tela. Los cascos usan otra instancia de color liso.
- /Game/Personas/<pose>/SM_<pose>. Los actores del pool se borran antes, porque usan estas mallas: al terminar hay que
  volver a correr generar_personas.py.
/Content/Personas/ no va en git (se regenera con este script; Adrian y Jason son CC-BY-NC-SA, ver docs/CREDITOS.md).
"""
import json
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importar_motos import MAESTRO, SM, importar_textura  # noqa: E402
from personas_mallas import CUERPOS, ESTATICOS, FUENTES, RAIZ, RUTA_DATOS, SALIDA  # noqa: E402
from unreal_mcp import ASSET, CARPETA_MATERIALES, MAT_INST, Unreal  # noqa: E402

CARPETA = "/Game/Personas"
CARPETA_POOL = "Personas"
TRABAJO = RAIZ / "Recursos" / "personas_tex"
LADO_TEXTURA = 2048
RUGOSIDAD_TELA = 0.75
RUGOSIDAD_CASCO = 0.25
PADRE = {"refPath": f"{CARPETA_MATERIALES}/{MAESTRO}.{MAESTRO}"}


def instancia(u, nombre, escalares, vectores=None, textura=None):
    ruta = f"{CARPETA}/Materiales/{nombre}"
    if u.herramienta(ASSET, "exists", path=ruta):
        mi = {"refPath": f"{ruta}.{nombre}"}
    else:
        mi = u.herramienta(MAT_INST, "create", folder_path=f"{CARPETA}/Materiales", asset_name=nombre, parent=PADRE)
    if textura:
        u.herramienta(MAT_INST, "set_texture_parameter", instance=mi, name="ColorBase", value=textura)
    for k, v in escalares.items():
        u.herramienta(MAT_INST, "set_scalar_parameter", instance=mi, name=k, value=float(v))
    for k, (r, g, b) in (vectores or {}).items():
        u.herramienta(MAT_INST, "set_vector_parameter", instance=mi, name=k, value={"r": r, "g": g, "b": b, "a": 1})
    return mi


def materiales(u):
    """{cuerpo: instancia} y {cuerpo: instancia del casco}."""
    TRABAJO.mkdir(parents=True, exist_ok=True)
    cuerpos, cascos = {}, {}
    for nombre, cfg in {**CUERPOS, **ESTATICOS}.items():
        carpeta = FUENTES / cfg["carpeta"] / "textures"
        origen = next(p for p in sorted(carpeta.iterdir()) if "emissive" not in p.name)
        destino = TRABAJO / f"T_{nombre}.png"
        cv2.imwrite(str(destino), cv2.resize(cv2.imread(str(origen), cv2.IMREAD_COLOR), (LADO_TEXTURA, LADO_TEXTURA),
                                             interpolation=cv2.INTER_AREA))
        tex = importar_textura(u, f"{CARPETA}/Texturas", f"T_{nombre}", destino, "color")
        cuerpos[nombre] = instancia(u, f"MI_{nombre}", {"FactorMetalico": 0.0, "FactorRugosidad": RUGOSIDAD_TELA}, textura=tex)
        if "casco" in cfg:
            cascos[nombre] = instancia(u, f"MI_Casco_{nombre}", {"FactorMetalico": 0.0, "FactorRugosidad": RUGOSIDAD_CASCO},
                                       {"FactorColor": cfg["casco"]})
    u.herramienta(ASSET, "save_assets", asset_paths=[])
    return cuerpos, cascos


def importar(u, nombre, d, cuerpos, cascos):
    destino = f"{CARPETA}/{nombre}"
    if u.herramienta(ASSET, "exists", path=destino):
        u.herramienta(ASSET, "delete", path=destino)
    u.herramienta(SM, "import_file", folder_path=destino, asset_name=f"SM_{nombre}",
                  source_file=str(SALIDA / nombre / "modelo.obj"), import_materials=True, import_textures=False,
                  combine_meshes=True)
    malla = {"refPath": f"{destino}/SM_{nombre}.SM_{nombre}"}
    for slot in u.herramienta(SM, "get_material_slots", mesh=malla):
        mi = cascos[d["cuerpo"]] if slot == "mat_casco" else cuerpos[d["cuerpo"]]
        u.herramienta(SM, "set_material", mesh=malla, slot_name=slot, material=mi)
    for a in u.herramienta(ASSET, "find_assets", folder_path=destino, name="mat_", recursive=False) or []:
        u.herramienta(ASSET, "delete", path=a)
    u.herramienta(ASSET, "save_assets", asset_paths=[])
    b = u.herramienta(SM, "get_bounds", mesh=malla)
    print(f"{nombre}: {d['triangulos']} tri, caja {[round(b['max'][k] - b['min'][k]) for k in 'xyz']} cm", flush=True)


def main():
    datos = json.loads(RUTA_DATOS.read_text(encoding="utf-8"))
    elegidos = sys.argv[1:] or list(datos)
    u = Unreal()
    print(f"Borrados {u.borrar_carpeta(CARPETA_POOL)} actores del pool")
    cuerpos, cascos = materiales(u)
    for nombre in elegidos:
        importar(u, nombre, datos[nombre], cuerpos, cascos)


if __name__ == "__main__":
    main()
