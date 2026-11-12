"""Fase 1: construye el lote (piso, líneas, topes y 364 puestos) en el nivel /Game/Mapas/Parqueadero.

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

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generar_materiales import materiales_lote  # noqa: E402
from gltf_a_obj import escribir_obj  # noqa: E402
from layout_parqueadero import L, W, build_layout  # noqa: E402
from unreal_mcp import (ASSET, MALLA_CUBO, MALLA_PLANO, SCENE, SIN_COLISION, Unreal, asegurar_materiales,  # noqa: E402
                        crear_ism, matriz, transform)

# --- Constantes de construcción (cm) -----------------------------------------------------------
ESPESOR_PISO = 10        # caja del piso, cara superior en Z = 0
ESPESOR_LINEA = 0.3      # placas de pintura sobre el piso
ALTO_TOPE = 10           # medido en el video (2026-11-11, ver TOPE_PERFIL); antes 12, asumido (sección 10)
Z_PUESTO = 0.5           # plano marcador del puesto, apenas sobre el piso (no se cruza con líneas ni topes)

CARPETA = "Parqueadero"
# Tope (2026-11-11, video de las cámaras reales): no es una caja; tiene un costado casi vertical bajo, una arista viva,
# un chaflán y el lomo abombado, todo pintado de blanco (gastado), y los extremos algo inclinados. La malla usa el
# marco del cubo de 100 cm (pivote en el centro, -50..50) para escalarse por instancia igual que antes (60 x 16 x
# ALTO_TOPE cm). En el video, a lo largo de la vertical de la cara norte de los topes a menos de 16 m (a la sombra a
# las 13:00), el costado oscuro mide 5,8 cm en la cámara 1 y 7,1 en la 3, desenfoque incluido; con el perfil anterior
# (12 cm, empinado hasta el 80 %) el render daba 12-12,5, y el lomo claro se veía mucho más angosto que en el video.
MALLA_TOPE = "/Game/Lote/SM_Tope.SM_Tope"
TOPE_PERFIL = ((50, -50), (48, 0), (30, 30), (14, 46), (6, 50))   # medio perfil (y, z), de abajo al lomo
TOPE_ARISTAS = (1,)        # vértices del medio perfil con arista viva (normales sin promediar)
TOPE_EXTREMO = 6           # los extremos se inclinan: arriba quedan 6 unidades (~3,6 cm) más adentro
TOPE_OBJ = Path(__file__).resolve().parent.parent / "Recursos" / "lote" / "tope.obj"
SM = "editor_toolset.toolsets.static_mesh.StaticMeshTools"
MATERIALES = {           # nombre: (color sRGB, rugosidad) de las instancias planas de M_Base
    "MI_Puesto": ("#3D7FD9", 1.0),   # marcador de editor, oculto en juego
}
# MI_Concreto, MI_LineaBlanca, MI_LineaAmarilla, MI_LineaCrema y MI_Tope son los materiales realistas de
# generar_materiales.py (texturas de la foto real y CC0); ese script debe ejecutarse antes que este.
LINEAS = {"Lineas_Blancas": "blanca", "Lineas_Amarillas": "amarilla", "Lineas_Crema": "crema"}   # ISM: pintura
MATERIAL_PINTURA = {"blanca": "MI_LineaBlanca", "amarilla": "MI_LineaAmarilla", "crema": "MI_LineaCrema"}
PUESTOS_POR_LOTE = 40


def centro(r):
    return (r[0] + r[2]) / 2, (r[1] + r[3]) / 2, r[2] - r[0], r[3] - r[1]


def malla_tope():
    """Trozos del OBJ de SM_Tope (ver TOPE_PERFIL): costados y lomo con normales suaves salvo en TOPE_ARISTAS,
    extremos planos."""
    medio = list(TOPE_PERFIL)
    perfil = np.array(medio + [(-y, z) for y, z in reversed(medio)], float)      # de y=+50 a y=-50 por arriba
    n = len(perfil)
    seg = perfil[1:] - perfil[:-1]
    n_seg = np.c_[seg[:, 1], -seg[:, 0]]                                          # normal (y, z) hacia afuera
    n_seg /= np.linalg.norm(n_seg, axis=1, keepdims=True)
    if (n_seg[:, 1] < 0).sum() > n // 2:
        n_seg = -n_seg
    largo = np.r_[0, np.cumsum(np.linalg.norm(seg, axis=1))]
    v = np.clip((largo - largo[1]) / (largo[-2] - largo[1]), 0, 1)                # el lomo cubre la foto entera

    vivas = {0, n - 1} | {a for a in TOPE_ARISTAS} | {n - 1 - a for a in TOPE_ARISTAS}

    def xe(z):
        return 50 - TOPE_EXTREMO * (z + 50) / 100

    pts, nrm, uv, idx = [], [], [], []
    for i in range(n - 1):
        for j in (i, i + 1):
            # Normal del vértice: promedio de los dos tramos, salvo en las esquinas de abajo y en TOPE_ARISTAS.
            if j in vivas:
                nn = n_seg[i]
            else:
                nn = n_seg[j - 1] + n_seg[j]
            nn = nn / np.linalg.norm(nn)
            y, z = perfil[j]
            for sx in (-1, 1):
                pts.append((sx * xe(z), y, z))
                nrm.append((0.0, nn[0], nn[1]))
                uv.append(((sx * xe(z) + 50) / 100, v[j]))
        k = 4 * i
        idx += [(k, k + 1, k + 3), (k, k + 3, k + 2)]
    caras = [(np.array(pts), np.array(nrm), np.array(uv), np.array(idx))]
    for sx in (-1, 1):                                                           # extremos
        q = np.array([(sx * xe(z), y, z) for y, z in perfil])
        nn = np.array([sx, 0.0, TOPE_EXTREMO / 100])
        nn /= np.linalg.norm(nn)
        caras.append((q, np.tile(nn, (n, 1)), np.c_[(perfil[:, 0] + 50) / 100, (perfil[:, 1] + 50) / 100],
                      np.array([(0, i, i + 1) for i in range(1, n - 1)])))
    trozos = []
    for p, nn, t, ix in caras:
        po, no = p * (1, -1, 1), nn * (1, -1, 1)                                 # Unreal -> OBJ (mano derecha)
        a, b, c = po[ix[:, 0]], po[ix[:, 1]], po[ix[:, 2]]
        mal = (np.cross(b - a, c - a) * no[ix[:, 0]]).sum(1) < 0
        ix = ix.copy()
        ix[mal] = ix[mal][:, ::-1]
        trozos.append((po, no, np.c_[t[:, 0], 1 - t[:, 1]], ix))
    return {"tope": trozos}


def importar_tope(u):
    """(Re)importa SM_Tope desde el OBJ de malla_tope."""
    TOPE_OBJ.parent.mkdir(parents=True, exist_ok=True)
    escribir_obj(malla_tope(), TOPE_OBJ, "tope")
    carpeta, nombre = MALLA_TOPE.rsplit("/", 1)
    nombre = nombre.split(".")[0]
    if u.herramienta(ASSET, "exists", path=f"{carpeta}/{nombre}"):
        u.herramienta(ASSET, "delete", path=f"{carpeta}/{nombre}")
    u.herramienta(SM, "import_file", folder_path=carpeta, asset_name=nombre, source_file=str(TOPE_OBJ),
                  import_materials=True, import_textures=False, combine_meshes=True)
    for a in u.herramienta(ASSET, "find_assets", folder_path=carpeta, name="mat_", recursive=False) or []:
        u.herramienta(ASSET, "delete", path=a)
    b = u.herramienta(SM, "get_bounds", mesh={"refPath": MALLA_TOPE})
    print("SM_Tope:", json.dumps({k: [round(b["min"][k]), round(b["max"][k])] for k in "xyz"}))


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
    importar_tope(u)

    # Piso: caja de lote_x x lote_y x ESPESOR_PISO con la cara superior en Z = 0.
    piso = u.herramienta(SCENE, "add_to_scene_from_asset", asset_path=MALLA_CUBO, name="Piso_Lote",
                         xform=transform(lote_x / 2, lote_y / 2, -ESPESOR_PISO / 2,
                                         escala=(lote_x / 100, lote_y / 100, ESPESOR_PISO / 100)))
    u.herramienta(SCENE, "set_actor_folder", actor=piso, folder_path=f"{CARPETA}/Piso")
    u.herramienta("editor_toolset.toolsets.object.ObjectTools", "set_properties",
                  instance={"refPath": piso["refPath"] + ".StaticMeshComponent0"},
                  values=json.dumps({"OverrideMaterials": [mats["MI_Concreto"]]}))

    for etiqueta, pintura in LINEAS.items():
        rects = [r for r, p in zip(d["lineas"], d["lineas_pintura"]) if p == pintura]
        crear_ism(u, etiqueta, f"{CARPETA}/Lineas", MALLA_CUBO, mats[MATERIAL_PINTURA[pintura]],
                  instancias(rects, ESPESOR_LINEA), sombra=False)
    crear_ism(u, "Topes", f"{CARPETA}/Topes", MALLA_TOPE, mats["MI_Tope"],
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
