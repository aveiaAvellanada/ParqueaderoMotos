"""Crea el pool de personas: POOL actores Persona_## ocultos, en la carpeta "Personas" del Outliner.

Uso (editor abierto; antes: importar_personas.py):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\generar_personas.py

Móviles, sin colisión y sin Custom Depth (no se anotan: la máscara las ve como escenario, igual que un árbol que tapa
una moto). No reciben calcomanías. poblar_personas.py decide en cada escena cuáles se ven, con qué malla y dónde.
Es idempotente.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from personas import POOL, mallas  # noqa: E402
from poblar_personas import CARPETA, ref_malla  # noqa: E402
from unreal_mcp import ACTOR, NIVEL, OBJECT, SCENE, SIN_COLISION, ASSET, Unreal, transform  # noqa: E402


def main():
    u = Unreal()
    print(f"Borrados {u.borrar_carpeta(CARPETA)} actores anteriores")
    primera = ref_malla(mallas()["caminando"][0])["refPath"]
    props = {"Mobility": "Movable", "bVisible": False, "CastShadow": True, "BodyInstance": SIN_COLISION,
             "bReceivesDecals": False, "bRenderCustomDepth": False}
    for k in range(1, POOL + 1):
        a = u.herramienta(SCENE, "add_to_scene_from_asset", asset_path=primera, name=f"Persona_{k:02d}",
                          xform=transform(1320, 2264, 0))
        u.herramienta(SCENE, "set_actor_folder", actor=a, folder_path=CARPETA)
        u.herramienta(ACTOR, "add_tag", actor=a, tag="persona")
        u.herramienta(OBJECT, "set_properties", instance={"refPath": a["refPath"] + ".StaticMeshComponent0"},
                      values=json.dumps(props))
    u.herramienta(ASSET, "save_assets", asset_paths=[NIVEL])
    print(f"{POOL} personas creadas")


if __name__ == "__main__":
    main()
