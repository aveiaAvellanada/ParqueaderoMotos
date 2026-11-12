"""Captura desde Unreal los pasos intermedios de una escena del dataset para el documento de OpenCV.

Uso (editor abierto con /Game/Mapas/Parqueadero, visible y sin minimizar):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\opencv_capturar_pasos.py [--semillas 35 15 131]

Hace lo mismo que pipeline/capturar_dataset.py con cada semilla, pero guarda lo que el dataset no guarda:
- <s>_<c>_visor.png: la captura cruda del visor de Unreal (antes de recortarla).
- <s>_<c>_limpia.png: la imagen ya recortada a 1280 x 720 con FOV 98° (cv2.warpAffine), antes del aspecto de cámara.
- <s>_<c>_mascara_visor.png y <s>_<c>_mascara.png: la máscara cruda y recortada (vecino más cercano).
- <s>_<c>_final.jpg: la imagen final (aspecto_camara.degradar), como la del dataset.
- <s>.json: pose de cada cámara, FOV del visor, clima y parámetros de la degradación.
Salida en runs/opencv_explicado/ (fuera de git). Al terminar deja el visor como lo usa el editor.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import cv2

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "Scripts"))
sys.path.insert(0, str(RAIZ / "pipeline"))
import anotacion as an  # noqa: E402
import aspecto_camara as aspecto  # noqa: E402
import capturar_dataset as cd  # noqa: E402
import visor  # noqa: E402
from capturar_vistas import marcadores_visibles  # noqa: E402
from clima import aplicar_clima, plan_clima  # noqa: E402
from generar_hojas import capas_hojas, poblar_hojas  # noqa: E402
from personas import plan_completo  # noqa: E402
from poblar_motos import poblar  # noqa: E402
from poblar_personas import poblar_personas  # noqa: E402
from unreal_mcp import NIVEL, SCENE, Unreal  # noqa: E402

SALIDA = RAIZ / "runs" / "opencv_explicado"
CAMARAS = ["A", "B", "C"]


def una_escena(u, r, semilla, fov):
    escena, gente = plan_completo(semilla, catalogo=r.catalogo)
    poblar(u, escena, r.refs, r.catalogo)
    poblar_personas(u, gente, r.refs_gente)
    poblar_hojas(u, capas_hojas(semilla), r.refs_capas)
    clima = plan_clima(semilla)
    aplicar_clima(u, clima, r.pp, r.comp_lluvia, r.luces)
    time.sleep(cd.ESPERA_ESCENA)
    var = cd.variar_camaras(semilla, CAMARAS, r.poses)
    datos = dict(semilla=semilla, clima=clima, fov_visor=fov, camaras={})
    crudas = {}
    for c, v in var.items():
        cd.poner(u, r.pp, {"Settings": {"bOverride_AutoExposureBias": True,
                                        "autoExposureBias": clima["sesgo_exposicion"] + v["exposicion_ev"]}})
        cd.mover_visor(u, *v["pose"])
        time.sleep(cd.ESPERA_CAMARA)
        crudas[c] = cd.capturar(u, *v["pose"])
    cd.poner(u, r.pp, {"Settings": {"bOverride_AutoExposureBias": True, "autoExposureBias": clima["sesgo_exposicion"]}})
    mascaras = {}
    visor.antialiasing(u, False)
    cd.poner(u, r.pp_mascara, {"bEnabled": True})
    try:
        for c, v in var.items():
            mascaras[c] = cd.capturar(u, *v["pose"])
    finally:
        cd.poner(u, r.pp_mascara, {"bEnabled": False})
        visor.antialiasing(u, True)
    for c, v in var.items():
        img, fov_c = crudas[c]
        msk, fov_m = mascaras[c]
        limpia = an.recortar_captura(img, fov_c)
        msk_rec = an.recortar_captura(msk, fov_m, cv2.INTER_NEAREST)
        lente, mancha = r.lentes[c]
        jpg, deg = aspecto.degradar(limpia, v["rng"], c, clima, lente, mancha)
        base = SALIDA / f"s{semilla:05d}_{c}"
        cv2.imwrite(f"{base}_visor.png", img)
        cv2.imwrite(f"{base}_limpia.png", limpia)
        cv2.imwrite(f"{base}_mascara_visor.png", msk)
        cv2.imwrite(f"{base}_mascara.png", msk_rec)
        Path(f"{base}_final.jpg").write_bytes(jpg)
        datos["camaras"][c] = dict(pose=[list(v["pose"][0]), list(v["pose"][1])], fov_captura=fov_c, fov_mascara=fov_m,
                                   tam_visor=list(img.shape[:2]), dpitch=v["dpitch"], dyaw=v["dyaw"],
                                   exposicion_ev=v["exposicion_ev"], degradacion=deg)
    (SALIDA / f"s{semilla:05d}.json").write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Semilla {semilla}: {clima['hora']} {clima['clima']} ({clima['franja']}), {len(escena['motos'])} motos", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--semillas", type=int, nargs="*", default=[35, 15, 131])
    args = ap.parse_args()
    SALIDA.mkdir(parents=True, exist_ok=True)
    u = Unreal()
    if u.herramienta(SCENE, "get_current_level") != NIVEL:
        sys.exit(f"Abre {NIVEL} en el editor")
    r = cd.cargar_recursos(u, CAMARAS)
    marcadores_visibles(u, False)
    try:
        fov = cd.preparar_visor(u, r.pp_mascara, r.poses)
        for s in args.semillas:
            una_escena(u, r, s, fov)
    finally:
        cd.restaurar_visor(u)


if __name__ == "__main__":
    main()
