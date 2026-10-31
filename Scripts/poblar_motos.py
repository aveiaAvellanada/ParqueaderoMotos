"""Pobla el parqueadero para una escena: aplica el plan de motos.plan_escena() a las 340 Moto_### del nivel.

Uso: pipeline\\.venv\\Scripts\\python.exe -I Scripts\\poblar_motos.py --semilla 42 [--ocupacion 0.4] [--plan salida.json]

Sin --ocupacion se sortea con la mezcla de motos.OCUPACION_MEZCLA. Cada moto recibe en una sola llamada su
mesh (el modelo sorteado), posición, giro, visibilidad y materiales. No guarda el nivel (cada escena es
temporal); usa --guardar para dejarla guardada.
"""
import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from layout_parqueadero import build_layout  # noqa: E402
from motos import modelos, plan_escena  # noqa: E402
from unreal_mcp import ACTOR, ASSET, NIVEL, OBJECT, Unreal  # noqa: E402

CARPETA = "Motos"


def refs_motos(u):
    """{número de puesto: ref del actor} de las Moto_### del nivel."""
    refs = [r["refPath"] for r in u.actores_en_carpeta(CARPETA)]
    etiquetas = u.lote([(f"{ACTOR}.get_label", {"actor": {"refPath": r}}) for r in refs])
    return {int(e.split("_")[1]): r for e, r in zip(etiquetas, refs) if e.startswith("Moto_")}


def ref_malla(info):
    return {"refPath": f"{info['malla']}.{info['malla'].rsplit('/', 1)[1]}"}


def colocacion(moto, info):
    """Ubicación y giro del actor para que la caja del mesh quede centrada en (x, y), con el frente hacia yaw."""
    cx = (info["min"][0] + info["max"][0]) / 2
    cy = (info["min"][1] + info["max"][1]) / 2
    giro = moto["yaw"] + info["yaw_malla"]
    c, s = math.cos(math.radians(giro)), math.sin(math.radians(giro))
    return ({"x": moto["x"] - (cx * c - cy * s), "y": moto["y"] - (cx * s + cy * c), "z": -info["min"][2]},
            {"pitch": 0.0, "yaw": giro, "roll": 0.0})


def materiales(color, info):
    """Overrides de material: el color de la escena en el placeholder; ninguno en los modelos reales."""
    if not info["recolorable"]:
        return []
    mats = list(info["materiales"])
    mats[info["slot_color"]] = {"refPath": f"/Game/Materiales/MI_Moto_{color}.MI_Moto_{color}"}
    return mats


def poblar(u, plan, refs=None, catalogo=None):
    """Aplica el plan. Las motos que no salen en la escena quedan ocultas en el centro de su puesto, con el
    primer modelo del catálogo, para que el estado completo del nivel dependa solo del plan (reproducible)."""
    catalogo = catalogo or modelos()
    defecto = sorted(catalogo)[0]
    refs = refs or refs_motos(u)
    por_id = {m["id"]: m for m in plan["motos"]}
    puestos = {p["id"]: p for p in build_layout()["puestos"]}
    llamadas = []
    for pid, ref in sorted(refs.items()):
        m = por_id.get(pid)
        visible = m is not None
        if not visible:
            p = puestos[pid]
            m = dict(modelo=defecto, x=p["cx"], y=p["cy"], yaw=p["yaw"], color="negro")
        info = catalogo[m["modelo"]]
        loc, rot = colocacion(m, info)
        valores = {"StaticMesh": ref_malla(info), "RelativeLocation": loc, "RelativeRotation": rot,
                   "bVisible": visible, "OverrideMaterials": materiales(m.get("color") or "negro", info)}
        llamadas.append((f"{OBJECT}.set_properties", {"instance": {"refPath": ref + ".StaticMeshComponent0"},
                                                      "values": json.dumps(valores)}))
    u.lote(llamadas)
    return len(por_id)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--semilla", type=int, required=True)
    ap.add_argument("--ocupacion", type=float, help="fracción de puestos ocupados (0..1); si falta, se sortea")
    ap.add_argument("--plan", help="ruta JSON donde guardar el plan de la escena")
    ap.add_argument("--guardar", action="store_true", help="guarda el nivel después de poblar")
    args = ap.parse_args()
    plan = plan_escena(args.semilla, args.ocupacion)
    u = Unreal()
    n = poblar(u, plan)
    por_modelo = {}
    for m in plan["motos"]:
        por_modelo[m["modelo"]] = por_modelo.get(m["modelo"], 0) + 1
    print(f"Escena semilla {plan['semilla']}: ocupacion {plan['ocupacion']:.1%}, {n} motos, "
          f"{sum(m['invertida'] for m in plan['motos'])} invertidas; modelos {dict(sorted(por_modelo.items()))}")
    if args.plan:
        Path(args.plan).write_text(json.dumps(plan, indent=1), encoding="utf-8")
    if args.guardar:
        u.herramienta(ASSET, "save_assets", asset_paths=[NIVEL])


if __name__ == "__main__":
    main()
