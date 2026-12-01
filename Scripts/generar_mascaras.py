"""Fase 5 (anotación): prepara el nivel para sacar máscaras de las motos visibles en cada captura.

Uso (editor abierto; una vez, después de generar_motos.py y generar_clima.py):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\generar_mascaras.py

- Stencil por moto: Moto_### lleva CustomDepthStencilValue = (### - 1) % 255 + 1 (el stencil es de 8 bits;
  las motos 256-364 comparten valor con las 1-109, que quedan en otras filas del lote: la anotación las separa
  con la silueta proyectada de cada una).
- M_MascaraMotos: material de postproceso que reemplaza al tonemapper y escribe en el canal rojo el stencil de
  la moto que se ve en cada píxel (0 si ahí no se ve ninguna: la tapa un árbol, la caseta u otra cosa que no es
  moto) y en el verde el stencil sin contar lo que no es moto. Una moto se ve donde su profundidad de Custom
  Depth coincide con la de la escena.
- Postproceso_Mascara: PostProcessVolume global, apagado, con prioridad alta y ese material. capturar_dataset.py
  lo enciende solo para la captura de la máscara.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generar_materiales import Grafo  # noqa: E402
from unreal_mcp import ACTOR, ASSET, NIVEL, OBJECT, SCENE, Unreal, transform  # noqa: E402

CARPETA = "Clima"                  # junto al postproceso global
ETIQUETA_PP = "Postproceso_Mascara"
MATERIAL = "M_MascaraMotos"
TOLERANCIA_PROFUNDIDAD = (1.002, 2.0)   # visible si CustomDepth <= SceneDepth * a + b (cm)


def stencil(numero):
    """Valor de stencil de Moto_### (1..255)."""
    return (numero - 1) % 255 + 1


def material_mascara(u):
    g = Grafo(u, MATERIAL)

    def textura_escena(id_):
        t = g.nodo("SceneTexture", SceneTextureId=id_)
        r = g.nodo("ComponentMask", R=True, G=False, B=False, A=False)
        g.unir(t, "Color", r, "None")
        return r

    sten = textura_escena("PPI_CustomStencil")
    prof_moto = textura_escena("PPI_CustomDepth")
    prof_escena = textura_escena("PPI_SceneDepth")
    a, b = TOLERANCIA_PROFUNDIDAD
    limite = g.op("Add", g.op("Multiply", prof_escena, g.nodo("Constant", R=a)), g.nodo("Constant", R=b))
    # If(A = profundidad de la moto, B = límite): A > B -> 0 (la tapa algo), A <= B -> 1.
    visible = g.nodo("If")
    g.unir(prof_moto, "", visible, "A")
    g.unir(limite, "", visible, "B")
    cero, uno = g.nodo("Constant", R=0.0), g.nodo("Constant", R=1.0)
    g.unir(cero, "", visible, "A > B")
    g.unir(uno, "", visible, "A == B")
    g.unir(uno, "", visible, "A < B")
    escala = g.nodo("Constant", R=1.0 / 255.0)
    sten_n = g.op("Multiply", sten, escala)
    rojo = g.op("Multiply", sten_n, visible)
    rg = g.op("AppendVector", rojo, sten_n)
    rgb = g.op("AppendVector", rg, cero)
    g.salida(rgb, "", "MP_EmissiveColor")
    return g.terminar(MaterialDomain="MD_PostProcess", BlendableLocation="BL_ReplacingTonemapper",
                      bUsedWithInstancedStaticMeshes=False)


def volumen_mascara(u, material):
    pp = next((r for r in u.actores_en_carpeta(CARPETA) if u.herramienta(ACTOR, "get_label", actor=r) == ETIQUETA_PP),
              None)
    if pp is None:
        pp = u.herramienta(SCENE, "add_to_scene_from_class", actor_type={"refPath": "/Script/Engine.PostProcessVolume"},
                           name=ETIQUETA_PP, xform=transform(1320, 2264, -50000))
        u.herramienta(SCENE, "set_actor_folder", actor=pp, folder_path=CARPETA)
    u.herramienta(ACTOR, "set_actor_transform", actor=pp, xform=transform(1320, 2264, -50000))
    u.herramienta(OBJECT, "set_properties", instance=pp, values=json.dumps({
        "bUnbound": True, "bEnabled": False, "Priority": 100.0, "BlendWeight": 1.0,
        "Settings": {"weightedBlendables": {"array": [{"weight": 1.0, "object": material}]}}}))
    leido = json.loads(u.herramienta(OBJECT, "get_properties", instance=pp,
                                     properties=["bUnbound", "bEnabled", "Priority", "Settings"]))
    print("Postproceso_Mascara:", {k: leido[k] for k in ("bUnbound", "bEnabled", "Priority")},
          leido["Settings"]["weightedBlendables"])
    return pp


def stencils_motos(u):
    refs = [r["refPath"] for r in u.actores_en_carpeta("Motos")]
    etiquetas = u.lote([(f"{ACTOR}.get_label", {"actor": {"refPath": r}}) for r in refs])
    motos = {int(e.split("_")[1]): r for e, r in zip(etiquetas, refs) if e.startswith("Moto_")}
    u.lote([(f"{OBJECT}.set_properties", {"instance": {"refPath": r + ".StaticMeshComponent0"}, "values": json.dumps(
        {"bRenderCustomDepth": True, "CustomDepthStencilValue": stencil(n)})}) for n, r in sorted(motos.items())])
    leidos = u.lote([(f"{OBJECT}.get_properties", {"instance": {"refPath": r + ".StaticMeshComponent0"},
                                                   "properties": ["CustomDepthStencilValue", "bRenderCustomDepth"]})
                     for _, r in sorted(motos.items())])
    malos = [n for (n, _), t in zip(sorted(motos.items()), leidos)
             if json.loads(t)["CustomDepthStencilValue"] != stencil(n) or not json.loads(t)["bRenderCustomDepth"]]
    print(f"Stencil de {len(motos)} motos: {'bien' if not malos else f'fallan {malos[:10]}'}")
    return not malos


def main():
    u = Unreal()
    if u.herramienta(SCENE, "get_current_level") != NIVEL:
        sys.exit(f"Abre {NIVEL} en el editor")
    material = material_mascara(u)
    print("Material:", material["refPath"],
          json.loads(u.herramienta(OBJECT, "get_properties", instance=material,
                                   properties=["MaterialDomain", "BlendableLocation"])))
    volumen_mascara(u, material)
    if stencils_motos(u):
        u.herramienta(ASSET, "save_assets", asset_paths=[NIVEL])


if __name__ == "__main__":
    main()
