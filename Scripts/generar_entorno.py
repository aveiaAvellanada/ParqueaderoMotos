"""Fase 2: construye el entorno (terreno, caseta, postes con cámaras, 321 árboles y relleno exterior).

Uso (con el editor abierto, /Game/Mapas/Parqueadero cargado y el servidor MCP activo):
    pipeline\\.venv\\Scripts\\python.exe Scripts\\generar_entorno.py

Es idempotente: borra lo que haya en la carpeta del Outliner "Entorno" y lo vuelve a crear.
Las cámaras usan la pose ajustada de Scripts/datos/camaras_ajustadas.json (Scripts/cobertura_camaras.py)
o, si no existe, la inicial de la especificación.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from entorno_parqueadero import (CAMARA_ASPECTO, CAMARA_CUERPO, CAMARA_HFOV, CASETA, COLOR_TRONCO,  # noqa: E402
                                 COLORES_COPA, POSTE_ALTO, POSTE_DIAMETRO, TERRENO_LADO, TERRENO_Z, arboles,
                                 camaras, relleno, z_copa)
from layout_parqueadero import build_layout  # noqa: E402
from unreal_mcp import (ACTOR, MALLA_CILINDRO, MALLA_CUBO, MALLA_ESFERA, MALLA_PLANO, OBJECT, SCENE,  # noqa: E402
                        Unreal, asegurar_materiales, crear_ism, matriz, transform)

CARPETA = "Entorno"
PRIMITIVE = "editor_toolset.toolsets.primitive.PrimitiveTools"
SENSOR_ANCHO = 23.76          # mm, filmback 16:9 por defecto de la CineCamera
ARBOLES_POR_LOTE = 40

MATERIALES = {
    "MI_Tierra": ("#8A7B66", 1.0),          # tierra / afirmado
    "MI_Caseta": ("#D2D2CC", 0.85),
    "MI_Poste": ("#7F7F7B", 0.6),
    "MI_CamaraCuerpo": ("#E8E8E4", 0.4),
    "MI_Tronco": (COLOR_TRONCO, 0.95),
    **{f"MI_Copa_{i + 1}": (c, 0.9) for i, c in enumerate(COLORES_COPA)},
}

SCRIPT_ARBOLES = """
import json
DATOS = json.loads({datos})
MATS = json.loads({mats})
BILLBOARD = {{'refPath': '/Script/Engine.BillboardComponent'}}

def t(nombre, args):
    return execute_tool(nombre, json.dumps(args))['returnValue']

def run():
    refs = []
    for a in DATOS:
        act = t('{scene}.add_to_scene_from_class', {{'actor_type': {{'refPath': '/Script/Engine.Actor'}},
                                                     'name': a['nombre'], 'xform': a['xform']}})
        t('{scene}.set_actor_folder', {{'actor': act, 'folder_path': '{carpeta}/Arboles'}})
        for c in t('{actor}.get_components', {{'actor': act, 'component_type': BILLBOARD}}) or []:
            t('{obj}.set_properties', {{'instance': c, 'values': json.dumps({{'bVisible': False}})}})
        tronco = t('{prim}.add_cylinder', {{'actor': act, 'name': 'Tronco', 'radius': a['radio_tronco'],
                                            'height': a['zc'], 'local_transform': {{'location': {{'x': 0, 'y': 0, 'z': a['zc'] / 2}}}}}})
        copa = t('{prim}.add_sphere', {{'actor': act, 'name': 'Copa', 'radius': a['r'],
                                        'local_transform': {{'location': a['copa']}}}})
        t('{obj}.set_properties', {{'instance': tronco, 'values': json.dumps({{'OverrideMaterials': [MATS['MI_Tronco']]}})}})
        t('{obj}.set_properties', {{'instance': copa, 'values': json.dumps({{'OverrideMaterials': [MATS[a['material']]]}})}})
        refs.append(act['refPath'])
    return {{'refs': refs}}
"""


def poner_material(u, actor, material):
    u.herramienta(OBJECT, "set_properties", instance={"refPath": actor["refPath"] + ".StaticMeshComponent0"},
                  values=json.dumps({"OverrideMaterials": [material]}))


def caja(u, etiqueta, carpeta, malla, material, x, y, z, escala):
    a = u.herramienta(SCENE, "add_to_scene_from_asset", asset_path=malla, name=etiqueta,
                      xform=transform(x, y, z, escala=escala))
    u.herramienta(SCENE, "set_actor_folder", actor=a, folder_path=carpeta)
    poner_material(u, a, material)
    return a


def main():
    t0 = time.time()
    u = Unreal()
    nivel = u.herramienta(SCENE, "get_current_level")
    if nivel != "/Game/Mapas/Parqueadero":
        sys.exit(f"Abre /Game/Mapas/Parqueadero en el editor (nivel actual: {nivel})")
    mats = asegurar_materiales(u, MATERIALES)
    print("Materiales:", ", ".join(mats))
    print(f"Borrados {u.borrar_carpeta(CARPETA)} actores anteriores de '{CARPETA}'")

    lx, ly = build_layout()["lote"]
    caja(u, "Terreno", f"{CARPETA}/Terreno", MALLA_PLANO, mats["MI_Tierra"], lx / 2, ly / 2, TERRENO_Z,
         (TERRENO_LADO / 100, TERRENO_LADO / 100, 1))
    c = CASETA
    caja(u, "Caseta", f"{CARPETA}/Caseta", MALLA_CUBO, mats["MI_Caseta"], (c["x0"] + c["x1"]) / 2,
         (c["y0"] + c["y1"]) / 2, c["alto"] / 2, ((c["x1"] - c["x0"]) / 100, (c["y1"] - c["y0"]) / 100, c["alto"] / 100))
    print("Terreno y caseta creados")

    focal = SENSOR_ANCHO / 2 / __import__("math").tan(__import__("math").radians(CAMARA_HFOV / 2))
    for p in camaras():
        caja(u, p["poste"], f"{CARPETA}/Vigilancia", MALLA_CILINDRO, mats["MI_Poste"], p["x"], p["y"], POSTE_ALTO / 2,
             (POSTE_DIAMETRO / 100, POSTE_DIAMETRO / 100, POSTE_ALTO / 100))
        cam = u.herramienta(SCENE, "add_to_scene_from_class",
                            actor_type={"refPath": "/Script/CinematicCamera.CineCameraActor"}, name=p["camara"],
                            xform=transform(p["cx"], p["cy"], p["cz"], yaw=p["yaw"], pitch=p["pitch"]))
        u.herramienta(SCENE, "set_actor_folder", actor=cam, folder_path=f"{CARPETA}/Vigilancia")
        u.herramienta(OBJECT, "set_properties", instance={"refPath": cam["refPath"] + ".CameraComponent"},
                      values=json.dumps({"Filmback": {"sensorWidth": SENSOR_ANCHO,
                                                      "sensorHeight": round(SENSOR_ANCHO / CAMARA_ASPECTO, 3)},
                                         "CurrentFocalLength": round(focal, 3),
                                         "FocusSettings": {"focusMethod": "Disable"}}))
        largo, ancho, alto = CAMARA_CUERPO
        cuerpo = u.herramienta(PRIMITIVE, "add_cube", actor=cam, name="Cuerpo",
                               dimensions={"x": largo, "y": ancho, "z": alto},
                               local_transform={"location": {"x": -largo / 2, "y": 0, "z": 0}})
        u.herramienta(OBJECT, "set_properties", instance=cuerpo,
                      values=json.dumps({"OverrideMaterials": [mats["MI_CamaraCuerpo"]]}))
        print(f"  {p['poste']} + {p['camara']} (yaw {p['yaw']}, pitch {p['pitch']})")

    # Árboles medidos: actor en la base del tronco (escala 1); la copa va en el centro medido aunque el
    # tronco se haya movido. La variación de ±5 % ya viene aplicada a r y al Ø del tronco (arboles()).
    datos = [{
        "nombre": a["nombre"],
        "xform": transform(a["tx"], a["ty"], 0),
        "radio_tronco": round(a["tronco_d"] / 2, 2),
        "zc": a["zc"], "r": a["r"],
        "copa": {"x": a["cx"] - a["tx"], "y": a["cy"] - a["ty"], "z": a["zc"]},
        "material": f"MI_Copa_{a['color'] + 1}",
    } for a in arboles()]
    creados = 0
    for i in range(0, len(datos), ARBOLES_POR_LOTE):
        codigo = SCRIPT_ARBOLES.format(datos=repr(json.dumps(datos[i:i + ARBOLES_POR_LOTE])), mats=repr(json.dumps(mats)),
                                       scene=SCENE, actor=ACTOR, prim=PRIMITIVE, obj=OBJECT, carpeta=CARPETA)
        creados += len(u.script(codigo)["refs"])
        print(f"  arboles: {creados}/{len(datos)}")

    # Relleno exterior (sin datos de la foto): instancias, un ISM para troncos y uno por tono de copa.
    fill = relleno()
    troncos = [matriz(x, y, z_copa(r) / 2, 0.35, 0.35, z_copa(r) / 100) for x, y, r, _ in fill]
    crear_ism(u, "Relleno_Troncos", f"{CARPETA}/Relleno", MALLA_CILINDRO, mats["MI_Tronco"], troncos)
    for k in range(len(COLORES_COPA)):
        copas = [matriz(x, y, z_copa(r), r / 50, r / 50, r / 50) for x, y, r, color in fill if color == k]
        crear_ism(u, f"Relleno_Copas_{k + 1}", f"{CARPETA}/Relleno", MALLA_ESFERA, mats[f"MI_Copa_{k + 1}"], copas)
    print(f"Relleno: {len(fill)} arboles instanciados")

    u.guardar_y_recargar()
    print(f"Nivel guardado y recargado. Listo en {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
