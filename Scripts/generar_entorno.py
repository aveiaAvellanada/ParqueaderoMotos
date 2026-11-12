"""Construye el entorno: terreno, caseta, 3 postes con cámara y reflector, y los 12 árboles.

Uso (con el editor abierto, /Game/Mapas/Parqueadero cargado y el servidor MCP activo):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\generar_entorno.py

Antes: generar_caseta.py (SM_Caseta), arboles_mallas.py + importar_arboles.py (SM_Arbol_NN) y
cobertura_camaras.py (pose de las cámaras). Es idempotente: borra lo que haya en la carpeta del Outliner
"Entorno" (y la carpeta "Prueba") y lo vuelve a crear. Datos en entorno_parqueadero.py.
"""
import json
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
from entorno_parqueadero import (CAMARA_ASPECTO, CAMARA_CUERPO, POSTE_DIAMETRO, REFLECTOR_ADELANTE,  # noqa: E402
                                 REFLECTOR_ALCANCE, REFLECTOR_CAJA, REFLECTOR_CONOS, REFLECTOR_LUMENES,
                                 REFLECTOR_TEMPERATURA, TERRENO_LADO, TERRENO_Z, arboles, camaras, reflector)
from layout_parqueadero import build_layout  # noqa: E402
import modelo_camara as mc  # noqa: E402
from unreal_mcp import (ACTOR, ASSET, MALLA_CILINDRO, MALLA_CUBO, MALLA_PLANO, OBJECT, SCENE, SIN_COLISION,  # noqa: E402
                        Unreal, asegurar_materiales, transform)

CARPETA = "Entorno"
PRIMITIVE = "editor_toolset.toolsets.primitive.PrimitiveTools"
SENSOR_ANCHO = 23.76          # mm, filmback 16:9 por defecto de la CineCamera
MALLA_CASETA = "/Game/Caseta/SM_Caseta"

MATERIALES = {
    "MI_Tierra": ("#8A7B66", 1.0),          # tierra / afirmado
    "MI_Poste": ("#8E8C86", 0.8),           # poste de concreto (foto)
    "MI_CamaraCuerpo": ("#E8E8E4", 0.4),
    "MI_Reflector": ("#3A3B3D", 0.5),       # carcasa de aluminio pintada
}


def poner_material(u, actor, material):
    u.herramienta(OBJECT, "set_properties", instance={"refPath": actor["refPath"] + ".StaticMeshComponent0"},
                  values=json.dumps({"OverrideMaterials": [material]}))


def caja(u, etiqueta, carpeta, malla, material, x, y, z, escala, yaw=0.0, pitch=0.0):
    a = u.herramienta(SCENE, "add_to_scene_from_asset", asset_path=malla, name=etiqueta,
                      xform=transform(x, y, z, yaw=yaw, pitch=pitch, escala=escala))
    u.herramienta(SCENE, "set_actor_folder", actor=a, folder_path=carpeta)
    poner_material(u, a, material)
    return a


def luz_reflector(u, p):
    """Carcasa, brazo y SpotLight de 50 W (5000 lm, 6000 K) del poste `p`, apuntando al parqueadero."""
    mats = asegurar_materiales(u, MATERIALES)
    carpeta = f"{CARPETA}/Vigilancia"
    (x, y, z), (pitch, yaw) = reflector(p)
    fondo, ancho, alto = REFLECTOR_CAJA
    caja(u, f"{p['reflector']}_Carcasa", carpeta, MALLA_CUBO, mats["MI_Reflector"], x, y, z,
         (fondo / 100, ancho / 100, alto / 100), yaw=yaw, pitch=pitch)
    largo = REFLECTOR_ADELANTE - POSTE_DIAMETRO / 2
    cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    medio = POSTE_DIAMETRO / 2 + largo / 2
    caja(u, f"{p['reflector']}_Brazo", carpeta, MALLA_CUBO, mats["MI_Poste"], p["x"] + medio * cy, p["y"] + medio * sy,
         z + alto / 2 - 3, (largo / 100, 0.05, 0.05), yaw=yaw)
    # La luz sale del frente de la carcasa.
    cp, sp = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
    adelante = fondo / 2 + 1
    lx, ly, lz = x + adelante * cp * cy, y + adelante * cp * sy, z + adelante * sp
    luz = u.herramienta(SCENE, "add_to_scene_from_class", actor_type={"refPath": "/Script/Engine.SpotLight"},
                        name=p["reflector"], xform=transform(lx, ly, lz, yaw=yaw, pitch=pitch))
    u.herramienta(SCENE, "set_actor_folder", actor=luz, folder_path=carpeta)
    comp = next(c for c in u.herramienta(ACTOR, "get_components", actor=luz) if "LightComponent" in c["refPath"])
    u.herramienta(OBJECT, "set_properties", instance=comp, values=json.dumps({
        "Mobility": "Movable", "IntensityUnits": "Lumens"}))
    u.herramienta(OBJECT, "set_properties", instance=comp, values=json.dumps({
        "Intensity": REFLECTOR_LUMENES, "bUseTemperature": True, "Temperature": REFLECTOR_TEMPERATURA,
        "InnerConeAngle": REFLECTOR_CONOS[0], "OuterConeAngle": REFLECTOR_CONOS[1],
        "AttenuationRadius": REFLECTOR_ALCANCE, "SourceRadius": 10.0, "CastShadows": True}))
    leido = json.loads(u.herramienta(OBJECT, "get_properties", instance=comp, properties=[
        "Intensity", "IntensityUnits", "Temperature", "OuterConeAngle", "Mobility"]))
    return leido


def main():
    t0 = time.time()
    u = Unreal()
    nivel = u.herramienta(SCENE, "get_current_level")
    if nivel != "/Game/Mapas/Parqueadero":
        sys.exit(f"Abre /Game/Mapas/Parqueadero en el editor (nivel actual: {nivel})")
    faltan = [m for m in [MALLA_CASETA] + [f"/Game/Arboles/{a['nombre']}/SM_{a['nombre']}" for a in arboles()]
              if not u.herramienta(ASSET, "exists", path=m)]
    if faltan:
        sys.exit(f"Faltan mallas (generar_caseta.py / importar_arboles.py): {faltan}")
    mats = asegurar_materiales(u, MATERIALES)
    print(f"Borrados {u.borrar_carpeta(CARPETA)} actores de '{CARPETA}' y {u.borrar_carpeta('Prueba')} de 'Prueba'")

    lx, ly = build_layout()["lote"]
    # MI_Terreno (generar_vegetacion.py): tierra con la franja de piso de bosque alrededor del lote.
    piso = ({"refPath": "/Game/Materiales/MI_Terreno.MI_Terreno"} if u.herramienta(ASSET, "exists", path="/Game/Materiales/MI_Terreno")
            else mats["MI_Tierra"])
    caja(u, "Terreno", f"{CARPETA}/Terreno", MALLA_PLANO, piso, lx / 2, ly / 2, TERRENO_Z,
         (TERRENO_LADO / 100, TERRENO_LADO / 100, 1))
    caseta = u.herramienta(SCENE, "add_to_scene_from_asset", asset_path=MALLA_CASETA, name="Caseta",
                           xform=transform(0, 0, 0))
    u.herramienta(SCENE, "set_actor_folder", actor=caseta, folder_path=f"{CARPETA}/Caseta")
    print("Terreno y caseta")

    for p in camaras():
        # FOV de la CineCamera = el de su modelo (la captura no lo usa: el visor toma la pose y su propio FOV).
        focal = SENSOR_ANCHO / 2 / math.tan(math.radians(mc.modelo(p["camara"][-1]).fov_h / 2))
        caja(u, p["poste"], f"{CARPETA}/Vigilancia", MALLA_CILINDRO, mats["MI_Poste"], p["x"], p["y"], p["alto"] / 2,
             (POSTE_DIAMETRO / 100, POSTE_DIAMETRO / 100, p["alto"] / 100))
        cam = u.herramienta(SCENE, "add_to_scene_from_class",
                            actor_type={"refPath": "/Script/CinematicCamera.CineCameraActor"}, name=p["camara"],
                            xform=transform(p["cx"], p["cy"], p["cz"], yaw=p["yaw"], pitch=p["pitch"], roll=p["roll"]))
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
        # Brazo horizontal del eje del poste a la parte de atrás del cuerpo (en la cámara real 1 mide ~1,6 m).
        cp, sp = math.cos(math.radians(p["pitch"])), math.sin(math.radians(p["pitch"]))
        cyw, syw = math.cos(math.radians(p["yaw"])), math.sin(math.radians(p["yaw"]))
        ax, ay, az = p["cx"] - largo * cp * cyw, p["cy"] - largo * cp * syw, p["cz"] - largo * sp
        brazo = math.hypot(ax - p["x"], ay - p["y"])
        if brazo > POSTE_DIAMETRO / 2:
            caja(u, f"{p['camara']}_Brazo", f"{CARPETA}/Vigilancia", MALLA_CUBO, mats["MI_Poste"],
                 (p["x"] + ax) / 2, (p["y"] + ay) / 2, az, (brazo / 100, 0.06, 0.06),
                 yaw=math.degrees(math.atan2(ay - p["y"], ax - p["x"])))
        luz = luz_reflector(u, p)
        print(f"  {p['poste']} ({p['alto'] / 100:.0f} m) + {p['camara']} a {p['cz'] / 100:.1f} m (yaw {p['yaw']}, "
              f"pitch {p['pitch']}, roll {p['roll']}) + {p['reflector']} a {p['z_reflector'] / 100:.1f} m: {luz}")

    for a in arboles():
        act = u.herramienta(SCENE, "add_to_scene_from_asset", asset_path=f"/Game/Arboles/{a['nombre']}/SM_{a['nombre']}",
                            name=a["nombre"], xform=transform(a["x"], a["y"], 0))
        u.herramienta(SCENE, "set_actor_folder", actor=act, folder_path=f"{CARPETA}/Arboles")
        u.herramienta(OBJECT, "set_properties", instance={"refPath": act["refPath"] + ".StaticMeshComponent0"},
                      values=json.dumps({"BodyInstance": SIN_COLISION}))
    print(f"{len(arboles())} árboles")

    u.guardar_y_recargar()
    print(f"Nivel guardado y recargado. Listo en {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
