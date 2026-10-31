"""Fase 1: construye el lote (piso, líneas, topes y 340 puestos) en el nivel /Game/Mapas/Parqueadero.

Uso (con el editor abierto y el servidor MCP activo):
    pipeline\\.venv\\Scripts\\python.exe Scripts\\generar_parqueadero.py

Es idempotente: borra lo que haya en la carpeta del Outliner "Parqueadero" y lo vuelve a crear.
El layout sale de layout_parqueadero.py (apéndice A de docs/ESPECIFICACION_PARQUEADERO_UNREAL.md).
Unidades en cm; origen = esquina NO del lote; +X Este, +Y Sur, +Z arriba.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generar_materiales import materiales_lote  # noqa: E402
from layout_parqueadero import L, W, build_layout  # noqa: E402
from unreal_mcp import (MALLA_CUBO, MALLA_PLANO, SCENE, SIN_COLISION, Unreal, asegurar_materiales,  # noqa: E402
                        crear_ism, matriz, transform)

# --- Constantes de construcción (cm) -----------------------------------------------------------
ESPESOR_PISO = 10        # caja del piso, cara superior en Z = 0
ESPESOR_LINEA = 0.3      # placas amarillas sobre el piso
ALTO_TOPE = 12           # asumido (sección 10)
Z_PUESTO = 0.5           # plano marcador del puesto, apenas sobre el piso (no se cruza con líneas ni topes)

CARPETA = "Parqueadero"
MATERIALES = {           # nombre: (color sRGB, rugosidad) de las instancias planas de M_Base
    "MI_Puesto": ("#3D7FD9", 1.0),   # marcador de editor, oculto en juego
}
# MI_Concreto, MI_LineaAmarilla y MI_Tope son los materiales realistas de generar_materiales.py
# (texturas de la foto real y CC0); ese script debe ejecutarse antes que este.
PUESTOS_POR_LOTE = 40


def centro(r):
    return (r[0] + r[2]) / 2, (r[1] + r[3]) / 2, r[2] - r[0], r[3] - r[1]


def instancias(rects, alto):
    out = []
    for r in rects:
        cx, cy, ancho, largo = centro(r)
        out.append(matriz(cx, cy, alto / 2, ancho / 100, largo / 100, alto / 100))
    return out


SCRIPT_PUESTOS = """
import json
DATOS = json.loads({datos})
PROPS = json.loads({props})

def t(nombre, args):
    return execute_tool(nombre, json.dumps(args))['returnValue']

def run():
    refs = []
    for p in DATOS:
        a = t('{scene}.add_to_scene_from_asset', {{'asset_path': '{plano}', 'name': p['etiqueta'], 'xform': p['xform']}})
        t('{scene}.set_actor_folder', {{'actor': a, 'folder_path': p['carpeta']}})
        for tag in p['tags']:
            t('editor_toolset.toolsets.actor.ActorTools.add_tag', {{'actor': a, 'tag': tag}})
        t('editor_toolset.toolsets.object.ObjectTools.set_properties',
          {{'instance': {{'refPath': a['refPath'] + '.StaticMeshComponent0'}}, 'values': json.dumps(PROPS)}})
        refs.append(a['refPath'])
    return {{'refs': refs}}
"""


def main():
    t0 = time.time()
    d = build_layout()
    lote_x, lote_y = d["lote"]
    print(f"Layout: lote {lote_x} x {lote_y}, {len(d['puestos'])} puestos, "
          f"{len(d['lineas'])} lineas, {len(d['topes'])} topes")

    u = Unreal()
    nivel = u.herramienta(SCENE, "get_current_level")
    if nivel != "/Game/Mapas/Parqueadero":
        sys.exit(f"Abre /Game/Mapas/Parqueadero en el editor (nivel actual: {nivel})")

    mats = asegurar_materiales(u, MATERIALES)
    mats.update(materiales_lote(u, construir=False))
    print("Materiales:", ", ".join(mats))

    borrados = u.borrar_carpeta(CARPETA)
    print(f"Borrados {borrados} actores anteriores de '{CARPETA}'")

    # Piso: caja de lote_x x lote_y x ESPESOR_PISO con la cara superior en Z = 0.
    piso = u.herramienta(SCENE, "add_to_scene_from_asset", asset_path=MALLA_CUBO, name="Piso_Lote",
                         xform=transform(lote_x / 2, lote_y / 2, -ESPESOR_PISO / 2,
                                         escala=(lote_x / 100, lote_y / 100, ESPESOR_PISO / 100)))
    u.herramienta(SCENE, "set_actor_folder", actor=piso, folder_path=f"{CARPETA}/Piso")
    u.herramienta("editor_toolset.toolsets.object.ObjectTools", "set_properties",
                  instance={"refPath": piso["refPath"] + ".StaticMeshComponent0"},
                  values=json.dumps({"OverrideMaterials": [mats["MI_Concreto"]]}))

    crear_ism(u, "Lineas_Amarillas", f"{CARPETA}/Lineas", MALLA_CUBO, mats["MI_LineaAmarilla"],
              instancias(d["lineas"], ESPESOR_LINEA), sombra=False)
    crear_ism(u, "Topes", f"{CARPETA}/Topes", MALLA_CUBO, mats["MI_Tope"],
              instancias(d["topes"], ALTO_TOPE), sombra=True, colision=True)
    print("Piso, lineas y topes creados")

    # Puestos: un plano de W x L por puesto. El eje X local apunta en el yaw de estacionamiento
    # (frente de la moto contra el tope), así que la escala X es el largo y la Y el ancho.
    props = {"OverrideMaterials": [mats["MI_Puesto"]], "bHiddenInGame": True, "CastShadow": False,
             "BodyInstance": SIN_COLISION}
    datos = [{
        "etiqueta": f"Puesto_{s['id']:03d}",
        "carpeta": f"{CARPETA}/Puestos/{s['modulo']}",
        "tags": ["puesto", f"modulo:{s['modulo']}", f"indice:{s['i']}"],
        "xform": transform(s["cx"], s["cy"], Z_PUESTO, yaw=s["yaw"], escala=(L / 100, W / 100, 1)),
    } for s in d["puestos"]]
    creados = 0
    for i in range(0, len(datos), PUESTOS_POR_LOTE):
        codigo = SCRIPT_PUESTOS.format(datos=repr(json.dumps(datos[i:i + PUESTOS_POR_LOTE])),
                                       props=repr(json.dumps(props)), scene=SCENE, plano=MALLA_PLANO)
        creados += len(u.script(codigo)["refs"])
        print(f"  puestos: {creados}/{len(datos)}")

    u.guardar_y_recargar()
    print(f"Nivel guardado y recargado. Listo en {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
