"""Captura y anotación automática (sección 8 de la especificación): imágenes de las 3 cámaras con etiquetas YOLO.

Uso (editor abierto con /Game/Mapas/Parqueadero; antes Scripts/generar_mascaras.py):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\capturar_dataset.py dataset\\prueba_fase5 --escenas 17
        [--semilla-inicial 1] [--camaras A B C] [--mascaras]

Por escena (semilla N): pobla las motos (motos.plan_escena(N): ocupación, modelos, ruido, desorden), las personas
(personas.plan_personas) y las capas de hojas (generar_hojas.capas_hojas), aplica hora y clima (clima.plan_clima(N)) y,
por cada cámara, con la pose de su CamaraVigilancia_* movida ±1° en yaw y pitch:
1. Imagen: captura del visor (vista de juego, antialiasing) con la exposición movida ±0,3 EV, recortada a
   1280 x 720 con FOV horizontal 98°; después aspecto_camara.degradar (lente, sensor, sobreimpresión, compresión).
2. Máscara: la misma vista con Postproceso_Mascara encendido y sin antialiasing (stencil exacto por píxel).
3. Etiquetas: anotacion.anotar (vértices del mesh proyectados con la distorsión del lente, filtros de visibilidad, de
   oscuridad y de tamaño).

Salida (nombre = e<semilla:05d>_<cámara>): images/<nombre>.jpg, labels/<nombre>.txt (YOLO: "0 cx cy w h"
normalizado), meta/<nombre>.json (cámara, pose, hora, clima, ocupación, semilla, variaciones, desorden, personas,
motos anotadas y descartadas) y, con --mascaras, mascaras/<nombre>.png (rojo: stencil visible; verde: sin contar el
escenario). Las personas no se anotan: en la máscara son escenario, así que tapan motos como un árbol.
Todo es reproducible con la semilla (salvo el ruido temporal del render). Las escenas ya capturadas se saltan.
"""
import argparse
import base64
import json
import math
import random
import sys
import time
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "Scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import anotacion as an  # noqa: E402
import aspecto_camara as aspecto  # noqa: E402
import visor  # noqa: E402
from capturar_vistas import marcadores_visibles  # noqa: E402
from capturas_clima import pose_camara  # noqa: E402
from clima import aplicar_clima, lluvia, plan_clima, postproceso, reflectores  # noqa: E402
from generar_hojas import capas_hojas, poblar_hojas, refs_hojas  # noqa: E402
from generar_mascaras import ETIQUETA_PP  # noqa: E402
from motos import modelos  # noqa: E402
from personas import plan_completo  # noqa: E402
from poblar_motos import poblar, refs_motos  # noqa: E402
from poblar_personas import poblar_personas, refs_personas  # noqa: E402
from unreal_mcp import ACTOR, EDITOR, NIVEL, OBJECT, SCENE, Unreal  # noqa: E402

# Variación por cámara (sección 8): pose y exposición. El resto de la degradación está en aspecto_camara.py.
JITTER_GRADOS = 1.0
EXPOSICION_EV = 0.3
ESPERA_ESCENA = 2.5                 # s para que se adapten exposición, nubes y lluvia tras cambiar la escena
ESPERA_CAMARA = 0.8                 # s con el visor en la pose antes de capturar (exposición automática)
MEZCLA_MAX = 20                     # píxeles de máscara con un stencil que no es de ninguna moto de la escena

ANOTACIONES_VACIAS = {"gridSpacing": 0, "gridExtent": 0, "gridHeight": 0, "maxLabelDistance": 0,
                      "classFilter": {"refPath": "/Script/Engine.Actor"}, "maxLabels": 0}


def capturar(u, ubicacion, rotacion):
    """Captura el visor desde una pose: (imagen BGR, FOV horizontal del visor)."""
    xf = {"location": dict(zip("xyz", ubicacion)), "rotation": dict(zip(("pitch", "yaw", "roll"), rotacion))}
    rv = u.herramienta(EDITOR, "CaptureViewport", captureTransform=xf, annotations=ANOTACIONES_VACIAS, bShowUI=False)
    img = cv2.imdecode(np.frombuffer(base64.b64decode(rv["image"]["data"]), np.uint8), cv2.IMREAD_COLOR)
    return img, rv["cameraFOV"]


def mover_visor(u, ubicacion, rotacion):
    u.herramienta(EDITOR, "SetCameraTransform", transform={
        "location": dict(zip("xyz", ubicacion)), "rotation": dict(zip(("pitch", "yaw", "roll"), rotacion)),
        "scale": {"x": 1, "y": 1, "z": 1}})


def actor(u, carpeta, etiqueta):
    return next(r for r in u.actores_en_carpeta(carpeta) if u.herramienta(ACTOR, "get_label", actor=r) == etiqueta)


def poner(u, ref, valores):
    u.herramienta(OBJECT, "set_properties", instance=ref, values=json.dumps(valores))


def revisar_mascara(img, stencils):
    """Errores de la captura de máscara: superposiciones del editor (azul) o stencils mezclados."""
    if int((img[..., 0] > 0).sum()) > 0:
        return "azul"
    g = img[..., 1]
    if int(((g > 0) & ~np.isin(g, list(stencils))).sum()) > MEZCLA_MAX:
        return "mezcla"
    return None


def preparar_visor(u, pp_mascara, poses):
    """Deja el visor listo: tiempo real, 100 % de pantalla, FOV suficiente, antialiasing y vista de juego."""
    visor.cerrar_menus(u)
    # Ajustes que solo se cambian en los menús de la barra del visor: se quedan puestos mientras el editor
    # siga abierto. Si otra ventana tapa la barra, se avisa y se sigue (la revisión de cada máscara detecta
    # un reescalado; el FOV se comprueba abajo).
    comprobados = []
    for nombre, ajuste in (("tiempo real", visor.tiempo_real), ("100 % de pantalla", visor.pantalla_100)):
        try:
            ajuste(u)
            comprobados.append(nombre)
        except visor.ErrorVisor as e:
            print(f"Aviso: no pude comprobar '{nombre}' en el menú del visor ({str(e)[:120]})")
            visor.cerrar_menus(u)
    visor.antialiasing(u, True)
    img, fov = capturar(u, *poses["A"])
    necesario = an.fov_visor_necesario(img.shape[1], img.shape[0])
    if fov < necesario - 0.4:
        visor.fijar_fov(u, math.ceil(necesario))
        img, fov = capturar(u, *poses["A"])
    an.recortar_captura(img, fov)               # falla si el visor no alcanza
    # Vista de juego (por consola). En la máscara (tonemapper reemplazado) solo pueden quedar en azul las
    # superposiciones del editor (ejes, íconos): se comprueba que no haya.
    visor.vista_juego(u, True)
    visor.antialiasing(u, False)
    poner(u, pp_mascara, {"bEnabled": True})
    try:
        img, _ = capturar(u, *poses["A"])
        if (img[..., 0] > 0).any():
            raise visor.ErrorVisor("El visor sigue mostrando elementos del editor (ejes o íconos) con la vista de juego")
    finally:
        poner(u, pp_mascara, {"bEnabled": False})
        visor.antialiasing(u, True)
    print(f"Visor: {img.shape[1]}x{img.shape[0]}, FOV {fov}, vista de juego"
          + "".join(f", {c}" for c in comprobados))
    return fov


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("salida")
    ap.add_argument("--escenas", type=int, default=17)
    ap.add_argument("--semilla-inicial", type=int, default=1)
    ap.add_argument("--camaras", nargs="*", default=["A", "B", "C"])
    ap.add_argument("--mascaras", action="store_true", help="guarda también las máscaras (PNG)")
    args = ap.parse_args()
    salida = Path(args.salida)
    for d in ("images", "labels", "meta") + (("mascaras",) if args.mascaras else ()):
        (salida / d).mkdir(parents=True, exist_ok=True)

    u = Unreal()
    if u.herramienta(SCENE, "get_current_level") != NIVEL:
        sys.exit(f"Abre {NIVEL} en el editor")
    catalogo = modelos()
    refs, refs_gente, refs_capas = refs_motos(u), refs_personas(u), refs_hojas(u)
    pp, pp_mascara, comp_lluvia = postproceso(u), actor(u, "Clima", ETIQUETA_PP), lluvia(u)
    luces = reflectores(u)
    poses = {c: pose_camara(u, c) for c in args.camaras}
    lentes = aspecto.lentes(args.camaras)
    marcadores_visibles(u, False)
    total_img = total_motos = 0
    t0 = time.time()
    try:
        fov = preparar_visor(u, pp_mascara, poses)

        def una_escena(semilla, nombres):
            """Captura, anota y guarda las imágenes de una escena. Devuelve (imágenes, motos anotadas)."""
            n_img = n_motos = 0
            t = time.time()
            escena, gente = plan_completo(semilla, catalogo=catalogo)
            poblar(u, escena, refs, catalogo)
            poblar_personas(u, gente, refs_gente)
            hojas = capas_hojas(semilla)
            poblar_hojas(u, hojas, refs_capas)
            clima = plan_clima(semilla)
            aplicar_clima(u, clima, pp, comp_lluvia, luces)
            stencils = {an.stencil(m["id"]) for m in escena["motos"]}
            time.sleep(ESPERA_ESCENA)

            # Variaciones por cámara, deterministas por semilla.
            var, capt = {}, {}
            for c in args.camaras:
                rng = random.Random(f"camara-{semilla}-{c}")
                (loc, (pitch, yaw, roll)) = poses[c]
                dp, dy = rng.uniform(-JITTER_GRADOS, JITTER_GRADOS), rng.uniform(-JITTER_GRADOS, JITTER_GRADOS)
                var[c] = dict(rng=rng, pose=(loc, (pitch + dp, yaw + dy, roll)), dpitch=round(dp, 3), dyaw=round(dy, 3),
                              exposicion_ev=round(rng.uniform(-EXPOSICION_EV, EXPOSICION_EV), 3))
            # 1. Imágenes (con antialiasing).
            for c in args.camaras:
                v = var[c]
                poner(u, pp, {"Settings": {"bOverride_AutoExposureBias": True,
                                           "autoExposureBias": clima["sesgo_exposicion"] + v["exposicion_ev"]}})
                mover_visor(u, *v["pose"])
                time.sleep(ESPERA_CAMARA)
                img, fov_c = capturar(u, *v["pose"])
                capt[c] = {"rgb": an.recortar_captura(img, fov_c)}
            poner(u, pp, {"Settings": {"bOverride_AutoExposureBias": True, "autoExposureBias": clima["sesgo_exposicion"]}})
            # 2. Máscaras (sin antialiasing).
            visor.antialiasing(u, False)
            poner(u, pp_mascara, {"bEnabled": True})
            try:
                for c in args.camaras:
                    img, fov_c = capturar(u, *var[c]["pose"])
                    problema = revisar_mascara(img, stencils)
                    if problema:
                        raise visor.ErrorVisor(f"Máscara de la cámara {c} (semilla {semilla}) con problema: {problema}")
                    capt[c]["mascara"] = an.recortar_captura(img, fov_c, cv2.INTER_NEAREST)
            finally:
                poner(u, pp_mascara, {"bEnabled": False})
                visor.antialiasing(u, True)

            # 3. Anotación y archivos.
            resumen = []
            for c in args.camaras:
                v, nombre = var[c], nombres[c]
                cam = an.Camara(*v["pose"])
                msk = capt[c]["mascara"]
                lente, mancha = lentes[c]
                anotadas, descartadas = an.anotar(cam, escena["motos"], catalogo, msk[..., 2], msk[..., 1], lente,
                                                  cv2.cvtColor(capt[c]["rgb"], cv2.COLOR_BGR2GRAY))
                jpg, deg = aspecto.degradar(capt[c]["rgb"], v["rng"], c, clima, lente, mancha)
                (salida / "images" / f"{nombre}.jpg").write_bytes(jpg)
                (salida / "labels" / f"{nombre}.txt").write_text(an.lineas_yolo(anotadas), encoding="utf-8")
                if args.mascaras:
                    cv2.imwrite(str(salida / "mascaras" / f"{nombre}.png"), msk)
                meta = dict(
                    imagen=f"{nombre}.jpg", camara=c, semilla=semilla,
                    escena=dict(ocupacion=escena["ocupacion"], frac_invertidas=escena["frac_invertidas"],
                                motos_en_escena=len(escena["motos"]), desorden=escena["desorden"], personas=gente,
                                capas_hojas=hojas),
                    clima=clima,
                    pose=dict(ubicacion=[round(x, 2) for x in v["pose"][0]], rotacion=[round(x, 4) for x in v["pose"][1]],
                              fov_h=an.FOV_H, ancho=an.ANCHO, alto=an.ALTO, fov_visor=fov),
                    variacion=dict(dpitch=v["dpitch"], dyaw=v["dyaw"], exposicion_ev=v["exposicion_ev"], **deg),
                    filtros=dict(visible_min=an.VISIBLE_MIN, lado_min_px=an.LADO_MIN_PX),
                    motos=len(anotadas), anotadas=anotadas, descartadas=descartadas)
                (salida / "meta" / f"{nombre}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                                                encoding="utf-8")
                n_img += 1
                n_motos += len(anotadas)
                resumen.append(f"{c}:{len(anotadas)}+{len(descartadas)}d")
            print(f"Escena {semilla}: {escena['ocupacion']:.0%} ({len(escena['motos'])} motos, {len(gente)} personas), "
                  f"{clima['hora']} {clima['clima']}; {' '.join(resumen)} ({time.time() - t:.0f} s)", flush=True)
            return n_img, n_motos

        for semilla in range(args.semilla_inicial, args.semilla_inicial + args.escenas):
            nombres = {c: f"e{semilla:05d}_{c}" for c in args.camaras}
            if all((salida / "meta" / f"{n}.json").exists() for n in nombres.values()):
                continue
            for intento in (1, 2):
                try:
                    n_img, n_motos = una_escena(semilla, nombres)
                    break
                except visor.ErrorVisor as e:
                    # La interfaz a veces no responde a tiempo: se cierra todo y se repite la escena una vez.
                    print(f"Escena {semilla}, intento {intento}: {e}", flush=True)
                    visor.cerrar_menus(u)
                    poner(u, pp_mascara, {"bEnabled": False})
                    visor.antialiasing(u, True)
                    if intento == 2:
                        raise
            total_img += n_img
            total_motos += n_motos
    finally:
        visor.cerrar_menus(u)
        visor.consola(u, "ShowFlag.AntiAliasing 2")     # vuelve a lo del visor
        visor.vista_juego(u, False)
        marcadores_visibles(u, True)
    print(f"{total_img} imágenes, {total_motos} motos anotadas, {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
