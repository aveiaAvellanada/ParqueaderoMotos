"""Aplica el plan de personas de una escena (personas.plan_personas) a los actores Persona_## del nivel.

Uso: pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\poblar_personas.py --semilla 42

Cada persona recibe en una sola llamada su malla, posición, giro y visibilidad; las que sobran quedan ocultas.
capturar_dataset.py llama a poblar_personas() en cada escena, después de poblar las motos.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from motos import plan_escena  # noqa: E402
from unreal_mcp import ACTOR, OBJECT, Unreal  # noqa: E402

CARPETA = "Personas"


def ref_malla(pose):
    return {"refPath": f"/Game/Personas/{pose}/SM_{pose}.SM_{pose}"}


def refs_personas(u):
    """{número: ref del actor} de las Persona_## del nivel."""
    refs = [r["refPath"] for r in u.actores_en_carpeta(CARPETA)]
    etiquetas = u.lote([(f"{ACTOR}.get_label", {"actor": {"refPath": r}}) for r in refs])
    return {int(e.split("_")[1]): r for e, r in zip(etiquetas, refs) if e.startswith("Persona_")}


def poblar_personas(u, gente, refs=None):
    refs = refs or refs_personas(u)
    por_actor = {g["actor"]: g for g in gente}
    llamadas = []
    for k, ref in sorted(refs.items()):
        g = por_actor.get(k)
        if g:
            valores = {"StaticMesh": ref_malla(g["malla"]), "bVisible": True,
                       "RelativeLocation": {"x": g["x"], "y": g["y"], "z": g["z"]},
                       "RelativeRotation": {"pitch": 0.0, "yaw": g["yaw"], "roll": 0.0}}
        else:
            valores = {"bVisible": False}
        llamadas.append((f"{OBJECT}.set_properties", {"instance": {"refPath": ref + ".StaticMeshComponent0"},
                                                      "values": json.dumps(valores)}))
    u.lote(llamadas)


def main():
    from personas import plan_personas
    ap = argparse.ArgumentParser()
    ap.add_argument("--semilla", type=int, required=True)
    args = ap.parse_args()
    gente = plan_personas(args.semilla, plan_escena(args.semilla))
    poblar_personas(Unreal(), gente)
    for g in gente:
        print(g)


if __name__ == "__main__":
    main()
