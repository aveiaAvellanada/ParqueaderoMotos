"""Verifica la fase 3: relee las 364 Moto_### desde el editor y las compara con el plan de la escena.

Uso: pipeline\\.venv\\Scripts\\python.exe -I Scripts\\verificar_motos.py --semilla 42 [--ocupacion 0.4]

Comprueba: visibles = plan; modelo (mesh), posición, giro y color = plan; tag "moto" y "puesto:###"; Custom
Depth con el stencil de cada moto; huella en el suelo de cada moto bien puesta dentro de su puesto (como mucho media
línea de invasión; las mal puestas y las de los pasillos no cuentan); cajas completas sin solaparse entre motos.
Imprime una huella SHA-256 del estado leído: misma semilla y ocupación => misma huella. Sale con código 1 si algo
falla. El nivel debe tener poblada esa misma escena (poblar_motos.py --semilla N).
"""
import argparse
import collections
import hashlib
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generar_mascaras import stencil  # noqa: E402
from layout_parqueadero import L, W, build_layout  # noqa: E402
from motos import HOLGURA_LINEA, cajas_locales, huella, modelos, separados  # noqa: E402
from personas import plan_completo  # noqa: E402
from poblar_motos import centro_caja, colocacion, datos_color, refs_motos  # noqa: E402
from unreal_mcp import ACTOR, OBJECT, Unreal  # noqa: E402

SCRIPT_LECTURA = """
import json
REFS = json.loads({refs})

def t(nombre, args):
    return execute_tool(nombre, json.dumps(args))['returnValue']

def run():
    out = []
    for r in REFS:
        a = {{'refPath': r}}
        out.append({{'xform': t('{actor}.get_actor_transform', {{'actor': a}}),
                     'tags': t('{actor}.get_tags', {{'actor': a}}),
                     'props': json.loads(t('{obj}.get_properties', {{'instance': {{'refPath': r + '.StaticMeshComponent0'}},
                         'properties': ['bVisible', 'bRenderCustomDepth', 'CustomDepthStencilValue', 'OverrideMaterials',
                                        'StaticMesh', 'CustomPrimitiveData']}}))}})
    return {{'motos': out}}
"""


def leer_estado(u, refs, tam=85):
    ids = sorted(refs)
    out = []
    for i in range(0, len(ids), tam):
        codigo = SCRIPT_LECTURA.format(refs=repr(json.dumps([refs[k] for k in ids[i:i + tam]])), actor=ACTOR, obj=OBJECT)
        out += u.script(codigo)["motos"]
    return dict(zip(ids, out))


def invasion(esquinas, p):
    """Cuánto sale la huella del interior del puesto (cm), a lo ancho y a lo largo."""
    c, s = math.cos(math.radians(p["yaw"])), math.sin(math.radians(p["yaw"]))
    lat = lon = 0.0
    for x, y in esquinas:
        dx, dy = x - p["cx"], y - p["cy"]
        lon = max(lon, abs(dx * c + dy * s) - L / 2)
        lat = max(lat, abs(-dx * s + dy * c) - W / 2)
    return lat, lon


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--semilla", type=int, required=True)
    ap.add_argument("--ocupacion", type=float)
    args = ap.parse_args()
    catalogo = modelos()
    plan, _ = plan_completo(args.semilla, args.ocupacion, catalogo)
    por_malla = {info["malla"]: k for k, info in catalogo.items()}
    puestos = {p["id"]: p for p in build_layout()["puestos"]}
    por_id = {m["id"]: m for m in plan["motos"]}

    u = Unreal()
    refs = refs_motos(u)
    estado = leer_estado(u, refs)
    errores = []

    def check(cond, msg):
        print(("  OK   " if cond else "  FALLA ") + msg)
        if not cond:
            errores.append(msg)

    check(sorted(refs) == list(range(1, len(puestos) + 1)), f"{len(refs)} actores Moto_001 ... Moto_{len(puestos):03d}")
    visibles = {k for k, e in estado.items() if e["props"]["bVisible"]}
    check(visibles == set(por_id), f"{len(visibles)} motos visibles = plan ({len(por_id)}, ocupacion {plan['ocupacion']:.1%})")
    check(all({"moto", f"puesto:{k:03d}"} <= set(e["tags"]) for k, e in estado.items()), "tags 'moto' y 'puesto:###'")
    check(all(e["props"]["bRenderCustomDepth"] and e["props"]["CustomDepthStencilValue"] == stencil(k) for k, e in estado.items()),
          "Custom Depth activado con el stencil de cada moto")

    malas, bajas, completas, max_lat, max_lon = [], {}, {}, 0.0, 0.0
    for k in sorted(visibles & set(por_id)):
        m, e = por_id[k], estado[k]
        malla = e["props"]["StaticMesh"]["refPath"].split(".")[0]
        modelo_real = por_malla.get(malla)
        info = catalogo.get(modelo_real or m["modelo"])
        loc, rot = colocacion(m, catalogo[m["modelo"]])
        real_loc, real_rot = e["xform"]["location"], e["xform"]["rotation"]
        color_ok = all(abs(a - b) < 1e-3 for a, b in zip(e["props"]["CustomPrimitiveData"]["data"], datos_color(m["color"])))
        if info["recolorable"]:
            color_ok = f"MI_Moto_{m['color']}." in e["props"]["OverrideMaterials"][info["slot_color"]]["refPath"]
        if (modelo_real != m["modelo"] or not color_ok
                or math.dist((real_loc["x"], real_loc["y"], real_loc["z"]), (loc["x"], loc["y"], loc["z"])) > 0.01
                or abs((real_rot["yaw"] - rot["yaw"] + 180) % 360 - 180) > 0.01
                or abs(real_rot["roll"] - rot["roll"]) > 0.01):
            malas.append(k)
        # Huella y caja reconstruidas desde lo que hay en el editor (no desde el plan).
        giro = real_rot["yaw"]
        cx, cy = centro_caja(real_loc, real_rot, info)
        caja, baja = cajas_locales(info)
        bajas[k] = huella(baja, cx, cy, giro)
        completas[k] = huella(caja, cx, cy, giro)
        if m["estado"] == "puesto":     # las mal puestas y las de los pasillos no respetan las líneas a propósito
            lat, lon = invasion(bajas[k], puestos[k])
            max_lat, max_lon = max(max_lat, lat), max(max_lon, lon)
    check(not malas, f"modelo, posicion, giro y color de cada moto = plan ({len(malas)} distintas: {malas[:5]})")
    check(max_lat <= HOLGURA_LINEA + 0.01 and max_lon <= HOLGURA_LINEA + 0.01,
          f"ninguna moto bien puesta cruza las lineas: su huella en el suelo invade como mucho {max_lat:.1f} cm a lo ancho y "
          f"{max_lon:.1f} cm a lo largo (limite {HOLGURA_LINEA:.0f} cm = media linea)")
    ids = sorted(completas)
    pares = [(a, b) for i, a in enumerate(ids) for b in ids[i + 1:]
             if math.dist(completas[a][0], completas[b][0]) < 400 and not separados(completas[a], completas[b])]
    check(not pares, f"ningun par de motos se solapa, contando espejos y manubrio ({len(pares)} pares: {pares[:3]})")
    invertidas = [k for k in ids if por_id[k]["invertida"]]
    print(f"  Desorden: {plan['desorden']}")
    print(f"  Invertidas: {len(invertidas)} ({len(invertidas) / max(len(ids), 1):.1%}); "
          f"modelos: {dict(sorted(collections.Counter(m['modelo'] for m in plan['motos']).items()))}")

    canon = json.dumps({k: [round(e["xform"]["location"][a], 2) for a in "xyz"] + [round(e["xform"]["rotation"]["yaw"], 2),
                            e["props"]["bVisible"], e["props"]["StaticMesh"]["refPath"],
                            [o["refPath"] if isinstance(o, dict) else o for o in e["props"]["OverrideMaterials"]]]
                        for k, e in sorted(estado.items())}, sort_keys=True)
    print(f"  Huella del estado: {hashlib.sha256(canon.encode()).hexdigest()[:16]}")
    print(f"\n{'TODO OK' if not errores else str(len(errores)) + ' FALLAS'}")
    sys.exit(1 if errores else 0)


if __name__ == "__main__":
    main()
