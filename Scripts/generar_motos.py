"""Fase 3: crea el mesh placeholder de moto, sus materiales y el pool de 340 motos (una por puesto, ocultas).

Uso (editor abierto con /Game/Mapas/Parqueadero):
    pipeline\\.venv\\Scripts\\python.exe -I Scripts\\generar_motos.py              # todo
    pipeline\\.venv\\Scripts\\python.exe -I Scripts\\generar_motos.py --solo-malla # cambia el mesh de las motos existentes

Cada Moto_### lleva el tag "moto" y "puesto:###", Custom Depth activado con stencil 1, sin colisión y móvil.
Quedan ocultas; poblar_motos.py decide en cada escena cuáles se ven, dónde y de qué color.
También deja el proyecto con Custom Depth-Stencil en "EnabledWithStencil" (necesario para el stencil).
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from layout_parqueadero import build_layout  # noqa: E402
from motos import (COLOR_PIEZAS, COLORES_MOTO, MALLA_MOTO, PIEZAS_PLACEHOLDER, RUTA_INFO_MALLA, SLOT_COLOR,  # noqa: E402
                   YAW_MALLA)
from unreal_mcp import (ACTOR, ASSET, MALLA_CILINDRO, MALLA_CUBO, OBJECT, SCENE, SIN_COLISION, Unreal,  # noqa: E402
                        asegurar_materiales, transform)

CARPETA = "Motos"
CONFIG = "ConfigSettingsToolset.ConfigSettingsToolset"
MATERIALES = {**{f"MI_Moto_{n}": (c, 0.35) for n, (c, _) in COLORES_MOTO.items()},
              "MI_MotoPiezas": (COLOR_PIEZAS, 0.6)}
ZONA_TRABAJO = (0, -8000, 0)    # lejos del lote: ahí se arma y se mide el mesh
MOTOS_POR_LOTE = 60

SCRIPT_POOL = """
import json
DATOS = json.loads({datos})
PROPS = json.loads({props})

def t(nombre, args):
    return execute_tool(nombre, json.dumps(args))['returnValue']

def run():
    refs = []
    for m in DATOS:
        a = t('{scene}.add_to_scene_from_asset', {{'asset_path': '{malla}', 'name': m['etiqueta'], 'xform': m['xform']}})
        t('{scene}.set_actor_folder', {{'actor': a, 'folder_path': '{carpeta}'}})
        for tag in m['tags']:
            t('{actor}.add_tag', {{'actor': a, 'tag': tag}})
        t('{obj}.set_properties', {{'instance': {{'refPath': a['refPath'] + '.StaticMeshComponent0'}},
                                    'values': json.dumps(PROPS)}})
        refs.append(a['refPath'])
    return {{'refs': refs}}
"""


def asegurar_stencil(u):
    actual = json.loads(u.herramienta(CONFIG, "GetSectionPropertyValues", containerName="Project", categoryName="Engine",
                                      sectionName="Rendering", propertyNames=["customDepthStencil"]))
    if actual["customDepthStencil"] != "EnabledWithStencil":
        u.herramienta(CONFIG, "SetSectionProperties", containerName="Project", categoryName="Engine",
                      sectionName="Rendering", propertiesJson=json.dumps({"customDepthStencil": "EnabledWithStencil"}))
    print("Custom Depth-Stencil:", json.loads(u.herramienta(
        CONFIG, "GetSectionPropertyValues", containerName="Project", categoryName="Engine", sectionName="Rendering",
        propertyNames=["customDepthStencil"]))["customDepthStencil"])


def crear_placeholder(u, mats):
    """Arma el placeholder con cubos y cilindros en la zona de trabajo y lo junta en un solo mesh."""
    ox, oy, oz = ZONA_TRABAJO
    piezas = []
    for nombre, malla, (x, y, z), (sx, sy, sz), roll in PIEZAS_PLACEHOLDER:
        a = u.herramienta(SCENE, "add_to_scene_from_asset", asset_path=MALLA_CUBO if malla == "cubo" else MALLA_CILINDRO,
                          name=f"Placeholder_{nombre}",
                          xform=transform(ox + x, oy + y, oz + z, roll=roll, escala=(sx / 100, sy / 100, sz / 100)))
        mat = mats["MI_Moto_rojo"] if nombre == "Cuerpo" else mats["MI_MotoPiezas"]
        u.herramienta(OBJECT, "set_properties", instance={"refPath": a["refPath"] + ".StaticMeshComponent0"},
                      values=json.dumps({"OverrideMaterials": [mat]}))
        piezas.append(a)
    carpeta, nombre = MALLA_MOTO.rsplit("/", 1)
    u.herramienta(ASSET, "create_folder", path=carpeta)
    # merge_actors antepone "SM_" al nombre del asset, así que se le pasa sin ese prefijo.
    salida = f"{carpeta}/{nombre[3:] if nombre.startswith('SM_') else nombre}"
    unida = u.herramienta(SCENE, "merge_actors", actors=piezas, output_path=salida, name="Placeholder_Moto",
                          destroy_source_actors=True)
    u.herramienta(SCENE, "remove_from_scene", actor=unida)
    if not u.herramienta(ASSET, "save_assets", asset_paths=[MALLA_MOTO]):
        raise RuntimeError("No se pudo guardar " + MALLA_MOTO)
    print("Mesh placeholder creado:", MALLA_MOTO)


def medir_malla(u):
    """Coloca el mesh en la zona de trabajo (yaw = YAW_MALLA) y guarda su caja local y sus materiales."""
    ox, oy, oz = ZONA_TRABAJO
    a = u.herramienta(SCENE, "add_to_scene_from_asset", asset_path=MALLA_MOTO, name="Medicion_Moto",
                      xform=transform(ox, oy, oz, yaw=YAW_MALLA))
    b = u.herramienta(ACTOR, "get_actor_bounds", actor=a)
    nombre = MALLA_MOTO.rsplit("/", 1)[1]
    slots = json.loads(u.herramienta(OBJECT, "get_properties", instance={"refPath": f"{MALLA_MOTO}.{nombre}"},
                                     properties=["StaticMaterials"]))["StaticMaterials"]
    u.herramienta(SCENE, "remove_from_scene", actor=a)
    materiales = [s.get("materialInterface") for s in slots]
    slot = SLOT_COLOR
    if slot is None:
        slot = next(i for i, m in enumerate(materiales) if m and "MI_MotoPiezas" not in str(m))
    info = {
        "malla": MALLA_MOTO, "yaw_malla": YAW_MALLA, "slot_color": slot, "materiales": materiales,
        "min": [b["min"]["x"] - ox, b["min"]["y"] - oy, b["min"]["z"] - oz],
        "max": [b["max"]["x"] - ox, b["max"]["y"] - oy, b["max"]["z"] - oz],
    }
    RUTA_INFO_MALLA.write_text(json.dumps(info, indent=1), encoding="utf-8")
    dims = [round(info["max"][i] - info["min"][i], 1) for i in range(3)]
    print(f"Mesh medido: {dims[0]} x {dims[1]} x {dims[2]} cm; slot de color {slot}; materiales {materiales}")
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--solo-malla", action="store_true", help="solo cambia el mesh de las Moto_### existentes")
    args = ap.parse_args()
    t0 = time.time()
    u = Unreal()
    if u.herramienta(SCENE, "get_current_level") != "/Game/Mapas/Parqueadero":
        sys.exit("Abre /Game/Mapas/Parqueadero en el editor")
    asegurar_stencil(u)
    mats = asegurar_materiales(u, MATERIALES)
    if not u.herramienta(ASSET, "exists", path=MALLA_MOTO):
        if not MALLA_MOTO.endswith("SM_Moto_Placeholder"):
            sys.exit(f"No existe {MALLA_MOTO}: impórtalo primero")
        crear_placeholder(u, mats)
    info = medir_malla(u)

    if args.solo_malla:
        refs = u.actores_en_carpeta(CARPETA)
        u.lote([(f"{OBJECT}.set_properties", {"instance": {"refPath": r["refPath"] + ".StaticMeshComponent0"},
                                               "values": json.dumps({"StaticMesh": {"refPath": f"{MALLA_MOTO}.{MALLA_MOTO.rsplit('/', 1)[1]}"}})})
                for r in refs])
        print(f"Mesh cambiado en {len(refs)} motos; vuelve a ejecutar poblar_motos.py")
    else:
        print(f"Borrados {u.borrar_carpeta(CARPETA)} actores anteriores de '{CARPETA}'")
        props = {"bRenderCustomDepth": True, "CustomDepthStencilValue": 1, "Mobility": "Movable", "bVisible": False,
                 "CastShadow": True, "BodyInstance": SIN_COLISION,
                 "bReceivesDecals": False}   # las manchas del piso (generar_calcomanias.py) no se pintan en las ruedas
        datos = [{"etiqueta": f"Moto_{p['id']:03d}", "tags": ["moto", f"puesto:{p['id']:03d}"],
                  "xform": transform(p["cx"], p["cy"], -info["min"][2], yaw=p["yaw"] + YAW_MALLA)}
                 for p in build_layout()["puestos"]]
        creadas = 0
        for i in range(0, len(datos), MOTOS_POR_LOTE):
            codigo = SCRIPT_POOL.format(datos=repr(json.dumps(datos[i:i + MOTOS_POR_LOTE])), props=repr(json.dumps(props)),
                                        scene=SCENE, actor=ACTOR, obj=OBJECT, malla=MALLA_MOTO, carpeta=CARPETA)
            creadas += len(u.script(codigo)["refs"])
            print(f"  motos: {creadas}/{len(datos)}")
    if not u.herramienta(ASSET, "save_assets", asset_paths=["/Game/Mapas/Parqueadero"]):
        raise RuntimeError("No se pudo guardar el nivel")
    print(f"Listo en {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
