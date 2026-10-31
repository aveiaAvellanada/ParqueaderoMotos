"""Fase 4 (lluvia): crea la lluvia con Niagara y la coloca sobre el lote.

Uso (editor abierto; antes generar_clima.py):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\generar_lluvia.py

- M_GotaLluvia: material translúcido; dibuja una línea fina y difuminada dentro de un sprite cuadrado (el
  toolset no deja editar el tamaño no uniforme del sprite) y usa el color/alfa de la partícula.
- NS_Lluvia: emisor "Gotas" a partir de la plantilla HangingParticulates, simulado en GPU, con caja de
  aparición sobre el lote, caída de ~8,5 m/s (velocidad terminal de gotas medianas), sprites alineados con la
  velocidad y sin viento turbulento ni arrastre. La tasa de aparición está enlazada a User.TasaLluvia
  (partículas por segundo), que clima.py fija en cada escena (0 = sin lluvia).
- Actor "Lluvia" en la carpeta Clima del Outliner.
Es idempotente (rehace el material, el sistema y el actor).
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generar_materiales import Grafo  # noqa: E402
from unreal_mcp import ACTOR, ASSET, NIVEL, OBJECT, SCENE, Unreal, transform  # noqa: E402

NS = "NiagaraToolsets.NiagaraToolset_System"
CARPETA_ASSETS = "/Game/Clima"
SISTEMA = f"{CARPETA_ASSETS}/NS_Lluvia"
PLANTILLA = "/Niagara/DefaultAssets/Templates/Emitters/HangingParticulates.HangingParticulates"
ADD_VELOCITY = "/Niagara/Modules/Spawn/Velocity/AddVelocity.AddVelocity"

CENTRO = (1320, 2264, 900)          # sobre el centro del lote
CAJA = (4600, 6400, 1400)           # lote (26 x 45 m) + margen; de 2 a 16 m de altura
VELOCIDAD = (60.0, 25.0, -850.0)    # cm/s: caída ~8,5 m/s con un poco de viento
VIDA = (1.6, 1.9)                   # s: lo justo para atravesar la caja
TAMANO_SPRITE = (25.0, 45.0)        # cm (cuadrado); la gota visible es una línea dentro de él (estela de 1/50 s)
COLOR = {"r": 0.78, "g": 0.8, "b": 0.84, "a": 0.55}
ANCHO_INVERSO = 14.0                # la línea ocupa ~1/14 del sprite (2–3 cm: estela con desenfoque de movimiento)
OPACIDAD = 0.5
# Las gotas que pasan a menos de unos metros del lente salían como manchas grandes (con el visor en tiempo
# real el sistema llega a su densidad completa): se desvanecen entre FADE_CERCA[0] y FADE_CERCA[1] cm.
FADE_CERCA = (300.0, 900.0)
# Probado en un visor sin tiempo real: 1/30 y 0,7 no se ve desde 6 m; 1/4 y 1,0 parece nieve. En tiempo real,
# 1/8 y 0,75 sin desvanecer parecía nieve.


def material_gota(u):
    g = Grafo(u, "M_GotaLluvia")
    g.ruta = f"/Game/Materiales/M_GotaLluvia"
    uv = g.nodo("TextureCoordinate")
    u_c = g.nodo("ComponentMask", R=True, G=False, B=False, A=False)
    v_c = g.nodo("ComponentMask", R=False, G=True, B=False, A=False)
    g.unir(uv, "", u_c, "None")
    g.unir(uv, "", v_c, "None")
    medio = g.nodo("Constant", R=0.5)

    def perfil(c, factor):
        """saturate(1 - |c - 0.5| * factor)"""
        abs_ = g.nodo("Abs")
        g.unir(g.op("Subtract", c, medio), "", abs_, "None")
        uno_menos = g.nodo("OneMinus")
        g.unir(g.op("Multiply", abs_, g.escalar(f"Factor{'Ancho' if factor > 2 else 'Largo'}", factor, "Gota")), "", uno_menos, "None")
        sat = g.nodo("Saturate")
        g.unir(uno_menos, "", sat, "None")
        return sat

    linea = perfil(u_c, ANCHO_INVERSO)
    largo = perfil(v_c, 2.0)
    particula = g.nodo("ParticleColor")
    opacidad = g.op("Multiply", g.op("Multiply", linea, largo), g.op("Multiply", particula, g.escalar("Opacidad", OPACIDAD, "Gota"), sa="A"))
    # Desvanecer cerca de la cámara: saturate((profundidad - inicio) / largo).
    lejos = g.nodo("Saturate")
    g.unir(g.op("Divide", g.op("Subtract", g.nodo("PixelDepth"), g.escalar("FadeInicio", FADE_CERCA[0], "Gota")),
                g.escalar("FadeLargo", FADE_CERCA[1] - FADE_CERCA[0], "Gota")), "", lejos, "None")
    opacidad = g.op("Multiply", opacidad, lejos)
    g.salida(particula, "RGB", "MP_BaseColor")
    g.salida(opacidad, "", "MP_Opacity")
    return g.terminar(BlendMode="BLEND_Translucent", bUsedWithNiagaraSprites=True, bUsedWithInstancedStaticMeshes=False)


def ref(sistema, script="", modulo="", entrada=None, renderer=-1):
    return {"system": sistema, "emitterName": "Gotas", "scriptName": script, "moduleName": modulo,
            "rendererIndex": renderer, "inputNameStack": [entrada] if entrada else []}


def flotante(v):
    return {"struct": {"refPath": "/Script/Niagara.NiagaraFloat"}, "value": {"value": v}}


def vector(x, y, z):
    return {"struct": {"refPath": "/Script/CoreUObject.Vector3f"}, "value": {"x": x, "y": y, "z": z}}


def entrada(u, sistema, script, modulo, nombre, valor):
    u.herramienta(NS, "SetStackInputData", stackInputRef=ref(sistema, script, modulo, nombre), inputData=valor)


def sistema_lluvia(u, material):
    if u.herramienta(ASSET, "exists", path=SISTEMA):
        u.herramienta(ASSET, "delete", path=SISTEMA)
    s = u.herramienta(NS, "CreateNiagaraSystem", assetName="NS_Lluvia", assetPath=CARPETA_ASSETS, templateSystem=None)
    u.herramienta(NS, "AddEmitter", system=s, templateEmitter={"refPath": PLANTILLA}, emitterName="Gotas")
    u.herramienta(NS, "AddUserVariables", system=s, variablesToAdd=[{
        "name": "User.TasaLluvia", "type": {"classStructOrEnum": {"refPath": "/Script/Niagara.NiagaraFloat"}},
        "defaultValue": flotante(0.0)}])
    entrada(u, s, "EmitterUpdateScript", "SpawnRate", "SpawnRate", {
        "struct": {"refPath": "/Script/NiagaraEditor.NiagaraExt_StackInputData_Linked"},
        "value": {"linkedVariable": {"name": "User.TasaLluvia",
                                     "type": {"classStructOrEnum": {"refPath": "/Script/Niagara.NiagaraFloat"}}}}})
    ps = "ParticleSpawnScript"
    entrada(u, s, ps, "InitializeParticle", "Lifetime Min", flotante(VIDA[0]))
    entrada(u, s, ps, "InitializeParticle", "Lifetime Max", flotante(VIDA[1]))
    entrada(u, s, ps, "InitializeParticle", "Uniform Sprite Size Min", flotante(TAMANO_SPRITE[0]))
    entrada(u, s, ps, "InitializeParticle", "Uniform Sprite Size Max", flotante(TAMANO_SPRITE[1]))
    entrada(u, s, ps, "InitializeParticle", "Color", {"struct": {"refPath": "/Script/CoreUObject.LinearColor"}, "value": COLOR})
    entrada(u, s, ps, "ShapeLocation", "Box Size", vector(*CAJA))
    u.herramienta(NS, "AddModule", moduleLocationRef=ref(s, ps), moduleAsset={"refPath": ADD_VELOCITY})
    entrada(u, s, ps, "AddVelocity", "Velocity", vector(*VELOCIDAD))
    for modulo in ("WindForce", "AerodynamicDrag", "ScaleSpriteSize"):
        u.herramienta(NS, "SetModuleEnabled", moduleRef=ref(s, "ParticleUpdateScript", modulo), bEnabled=False)
    mitad = [c / 2 + 200 for c in CAJA]
    u.herramienta(NS, "SetEmitterData", emitter=ref(s), emitterData={"propertyValues": json.dumps({
        "SimTarget": "GPUComputeSim", "CalculateBoundsMode": "Fixed",
        "FixedBounds": {"min": {"x": -mitad[0], "y": -mitad[1], "z": -mitad[2] - 1500},
                        "max": {"x": mitad[0], "y": mitad[1], "z": mitad[2]}, "isValid": True}})})
    u.herramienta(NS, "SetRendererData", renderer=ref(s, renderer=0), rendererData={"propertyValues": json.dumps({
        "Material": material, "Alignment": "VelocityAligned", "bCastShadows": False})})
    # Los problemas de la pila solo se pueden leer cuando termina de compilar.
    for _ in range(60):
        try:
            problemas = u.herramienta(NS, "GetStackIssues", system=s)
            break
        except Exception as e:  # noqa: BLE001
            if "compilación" not in str(e) and "compil" not in str(e).lower():
                raise
            time.sleep(1)
    else:
        problemas = "(sin respuesta: sigue compilando)"
    estado = u.herramienta(NS, "GetSystemCompileState", system=s)
    u.herramienta(ASSET, "save_assets", asset_paths=[SISTEMA])
    print("Compilación:", json.dumps(estado)[:300])
    print("Problemas de la pila:", json.dumps(problemas)[:800])
    return s


def main():
    u = Unreal()
    if u.herramienta(SCENE, "get_current_level") != NIVEL:
        sys.exit(f"Abre {NIVEL} en el editor")
    for r in u.actores_en_carpeta("Clima"):     # el actor apunta al sistema: se borra antes de rehacerlo
        if u.herramienta(ACTOR, "get_label", actor=r) == "Lluvia":
            u.herramienta(SCENE, "remove_from_scene", actor=r)
    material = material_gota(u)
    sistema = sistema_lluvia(u, material)
    actor = u.herramienta(SCENE, "add_to_scene_from_asset", asset_path=SISTEMA, name="Lluvia", xform=transform(*CENTRO))
    u.herramienta(SCENE, "set_actor_folder", actor=actor, folder_path="Clima")
    comps = u.herramienta(ACTOR, "get_components", actor=actor)
    print("Actor Lluvia:", actor["refPath"], [c["refPath"].split(".")[-1] for c in comps])
    u.herramienta(ASSET, "save_assets", asset_paths=[NIVEL])


if __name__ == "__main__":
    main()
