"""Captura y anotación automática (sección 8 de la especificación): imágenes de las 3 cámaras con etiquetas YOLO.

Uso (editor abierto con /Game/Mapas/Parqueadero; antes Scripts/generar_mascaras.py):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\capturar_dataset.py dataset\\prueba_fase5 --escenas 17
        [--semilla-inicial 1] [--camaras A C] [--mascaras]

Por escena (semilla N): pobla las motos (motos.plan_escena(N): ocupación, modelos, ruido, desorden), las personas
(personas.plan_personas) y las capas de hojas (generar_hojas.capas_hojas), aplica hora y clima (clima.plan_clima(N)) y,
por cada cámara, con la pose de su CamaraVigilancia_* movida ±1° en yaw y pitch y su modelo (modelo_camara: desde el
2026-11-11, A y C son las cámaras reales 1 y 3, con su pose, FOV, centro óptico y lente):
1. Imagen: captura del visor (vista de juego, antialiasing) con la exposición movida ±0,3 EV, desde la pose de la toma
   (girada para no desperdiciar el visor, ModeloCamara.pose_captura) y llevada al lienzo (la imagen ideal sin
   distorsión, ModeloCamara.a_lienzo); después aspecto_camara.degradar (lente hasta 1280 x 720, sensor,
   sobreimpresión, compresión).
2. Máscara: la misma vista con Postproceso_Mascara encendido y sin antialiasing (stencil exacto por píxel), en el
   lienzo.
3. Etiquetas: anotacion.anotar (vértices del mesh proyectados en el lienzo y llevados por el lente a la imagen final,
   filtros de visibilidad, de oscuridad y de tamaño).
Cada cámara necesita su FOV del visor (Toma). Cambiarlo cuesta ~3 s en los menús, así que las cámaras que pueden
compartirlo van juntas, y cada escena empieza por el grupo que el visor tiene puesto: imágenes y máscaras de un grupo,
cambio de FOV, imágenes y máscaras del otro.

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
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "Scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import anotacion as an  # noqa: E402
import aspecto_camara as aspecto  # noqa: E402
import modelo_camara as mc  # noqa: E402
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
SUPERMUESTREO = 200                 # % de pantalla de las imágenes: se renderizan al doble y se reducen, como la cámara
                                    # real (2560 x 1440 usada a 1280 x 720). Las máscaras van al 100 % (sin mezclar ids).
ESPERA_ESCENA = 2.5                 # s para que se adapten exposición, nubes y lluvia tras cambiar la escena
ESPERA_CAMARA = 0.8                 # s con el visor en la pose antes de capturar (exposición automática)
MEZCLA_MAX = 20                     # píxeles de máscara con un stencil que no es de ninguna moto de la escena
AMPLIACION_MAX = 1.05               # una cámara comparte el FOV del visor de otra si su lienzo no queda ampliado más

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


def fovs_visor(camaras, ancho, alto):
    """FOV del visor para cada cámara (décimas de grado). Cada grupo usa el de la cámara que más necesita, y a él se
    suman las que necesitan menos y no quedan ampliadas más de AMPLIACION_MAX (su lienzo pide más píxeles que los del
    visor)."""
    necesario = {c: math.ceil(mc.modelo(c).fov_visor(ancho, alto) * 10) / 10 for c in camaras}
    fov = {}
    for c in sorted(camaras, key=lambda c: -necesario[c]):
        if c in fov:
            continue
        f_visor = (ancho / 2) / math.tan(math.radians(necesario[c]) / 2)
        for d in camaras:
            if d not in fov and necesario[d] <= necesario[c] and mc.modelo(d).lente.f / f_visor <= AMPLIACION_MAX:
                fov[d] = necesario[c]
    return fov


class Toma:
    """El visor para capturar cada cámara: tamaño, FOV de cada una (fovs_visor) y el que tiene puesto."""

    def __init__(self, u, camaras, poses):
        self.u = u
        img, self.fov = capturar(u, *poses[camaras[0]])
        self.ancho, self.alto = img.shape[1], img.shape[0]
        self.objetivo = fovs_visor(camaras, self.ancho, self.alto)

    def grupos(self, camaras):
        """Las cámaras por FOV del visor, primero las del que tiene puesto."""
        g = {}
        for c in camaras:
            g.setdefault(self.objetivo[c], []).append(c)
        return sorted(g.values(), key=lambda cs: abs(self.objetivo[cs[0]] - self.fov) > 0.05)

    def fijar(self, camara):
        f = self.objetivo[camara]
        if abs(f - self.fov) > 0.05:
            visor.fijar_fov(self.u, f)
            self.fov = f

    def tomar(self, camara, pose, interpolacion=cv2.INTER_CUBIC):
        """Captura la cámara en su pose (la de la cámara, no la de la toma): (captura del visor, lienzo).
        Cúbica para la imagen (la bilineal, sumada a la del lente, dejaba el render mucho más blando que la cámara
        real); las máscaras piden INTER_NEAREST."""
        self.fijar(camara)
        m = mc.modelo(camara)
        img, fov = capturar(self.u, *m.pose_captura(*pose))
        if img.shape[:2] != (self.alto, self.ancho):
            raise visor.ErrorVisor(f"El visor cambió de tamaño: {img.shape[1]}x{img.shape[0]}, "
                                   f"antes {self.ancho}x{self.alto}")
        self.fov = fov
        return img, m.a_lienzo(img, fov, interpolacion)       # falla si el visor no alcanza

    def mover(self, camara, pose):
        """Lleva el visor a la pose de la toma de la cámara (para que la exposición se adapte a lo que va a ver)."""
        mover_visor(self.u, *mc.modelo(camara).pose_captura(*pose))


def ajustar_fov(u, poses, camaras=("A", "B", "C")):
    """Mide el visor y calcula el FOV de cada cámara: la Toma. Cada captura comprueba después que su FOV alcanza."""
    return Toma(u, list(camaras), poses)


def preparar_visor(u, pp_mascara, poses, camaras=("A", "B", "C")):
    """Deja el visor listo: tiempo real, porcentaje de pantalla por consola (en 100), antialiasing y vista de juego.
    Devuelve la Toma."""
    for t in visor.cerrar_ventanas_flotantes(u):
        print(f"Cerrada la ventana flotante '{t}' (tapaba la barra del visor)")
    visor.cerrar_menus(u)
    # Ajustes que solo se cambian en los menús de la barra del visor: se quedan puestos mientras el editor
    # siga abierto. Si otra ventana tapa la barra, se avisa y se sigue (la revisión de cada máscara detecta
    # un reescalado; el FOV se comprueba abajo).
    comprobados = []
    for nombre, ajuste in (("tiempo real", visor.tiempo_real), ("pantalla por consola", visor.pantalla_por_consola)):
        try:
            ajuste(u)
            comprobados.append(nombre)
        except visor.ErrorVisor as e:
            print(f"Aviso: no pude comprobar '{nombre}' en el menú del visor ({str(e)[:120]})")
            visor.cerrar_menus(u)
    visor.antialiasing(u, True)
    toma = ajustar_fov(u, poses, camaras)
    # Vista de juego (por consola). En la máscara (tonemapper reemplazado) solo pueden quedar en azul las
    # superposiciones del editor (ejes, íconos): se comprueba que no haya.
    visor.vista_juego(u, True)
    visor.antialiasing(u, False)
    poner(u, pp_mascara, {"bEnabled": True})
    try:
        c = toma.grupos(list(camaras))[0][0]
        img, _ = toma.tomar(c, poses[c], cv2.INTER_NEAREST)
        if (img[..., 0] > 0).any():
            raise visor.ErrorVisor("El visor sigue mostrando elementos del editor (ejes o íconos) con la vista de juego")
    finally:
        poner(u, pp_mascara, {"bEnabled": False})
        visor.antialiasing(u, True)
    fovs = ", ".join(f"{c} {f:g}" for c, f in toma.objetivo.items())
    print(f"Visor: {toma.ancho}x{toma.alto}, FOV por cámara {fovs}, vista de juego" + "".join(f", {c}" for c in comprobados))
    return toma


FONDO_REAL = "FondoReal"            # carpeta del Outliner de Scripts/generar_fondo_real.py
_fondos = {}


def fondos_reales(u, camara=None):
    """Deja visible solo el fondo real de `camara`: cada uno está proyectado desde su cámara y desde otra se vería
    deformado (B y None: ninguno). Sin la carpeta FondoReal no hace nada."""
    estado = _fondos.get(id(u))
    if estado is None:
        refs = {}
        for r in u.actores_en_carpeta(FONDO_REAL):
            etiqueta = u.herramienta(ACTOR, "get_label", actor=r)
            if etiqueta.startswith("FondoReal_"):
                refs[etiqueta.split("_")[-1]] = {"refPath": r["refPath"] + ".StaticMeshComponent0"}
        estado = _fondos[id(u)] = {"refs": refs, "visible": "?"}
    if estado["refs"] and estado["visible"] != camara:
        u.lote([(f"{OBJECT}.set_properties", {"instance": ref, "values": json.dumps({"bVisible": c == camara})})
                for c, ref in estado["refs"].items()])
        estado["visible"] = camara


@dataclass
class Recursos:
    """Referencias de Unreal y datos que no cambian entre escenas."""
    u: Unreal
    catalogo: dict
    refs: object
    refs_gente: object
    refs_capas: object
    pp: object
    pp_mascara: object
    comp_lluvia: object
    luces: object
    poses: dict
    lentes: dict
    toma: object = None


def cargar_recursos(u, camaras):
    return Recursos(u=u, catalogo=modelos(), refs=refs_motos(u), refs_gente=refs_personas(u), refs_capas=refs_hojas(u),
                    pp=postproceso(u), pp_mascara=actor(u, "Clima", ETIQUETA_PP), comp_lluvia=lluvia(u),
                    luces=reflectores(u), poses={c: pose_camara(u, c) for c in camaras},
                    lentes=aspecto.lentes(camaras))


def variar_camaras(semilla, camaras, poses):
    """Variaciones por cámara, deterministas por semilla. aspecto.degradar sigue usando el mismo rng."""
    var = {}
    for c in camaras:
        rng = random.Random(f"camara-{semilla}-{c}")
        (loc, (pitch, yaw, roll)) = poses[c]
        dp, dy = rng.uniform(-JITTER_GRADOS, JITTER_GRADOS), rng.uniform(-JITTER_GRADOS, JITTER_GRADOS)
        var[c] = dict(rng=rng, pose=(loc, (pitch + dp, yaw + dy, roll)), dpitch=round(dp, 3), dyaw=round(dy, 3),
                      exposicion_ev=round(rng.uniform(-EXPOSICION_EV, EXPOSICION_EV), 3))
    return var


def capturar_imagenes(u, pp, clima, var, toma, supermuestreo=True):
    """Imagen de cada cámara de var en su lienzo (BGR, con antialiasing y supermuestreo). Deja la exposición en la del
    clima y el visor al 100 %. Con supermuestreo=False no toca el porcentaje de pantalla: quien llama ya lo dejó en
    SUPERMUESTREO (la demostración, porque en modo inmersivo no se ve la consola que lo cambia)."""
    imagenes = {}
    if supermuestreo:
        visor.porcentaje(u, SUPERMUESTREO)
    try:
        for c, v in var.items():
            toma.fijar(c)
            fondos_reales(u, c)
            poner(u, pp, {"Settings": {"bOverride_AutoExposureBias": True,
                                       "autoExposureBias": clima["sesgo_exposicion"] + v["exposicion_ev"]}})
            toma.mover(c, v["pose"])
            time.sleep(ESPERA_CAMARA)
            _, imagenes[c] = toma.tomar(c, v["pose"])
    finally:
        if supermuestreo:
            visor.porcentaje(u, 100)
    poner(u, pp, {"Settings": {"bOverride_AutoExposureBias": True, "autoExposureBias": clima["sesgo_exposicion"]}})
    return imagenes


def capturar_mascaras(u, pp_mascara, var, toma, stencils, semilla):
    """Máscara de cada cámara de var en su lienzo (sin antialiasing). Falla si la captura trae algo raro."""
    mascaras = {}
    visor.antialiasing(u, False)
    poner(u, pp_mascara, {"bEnabled": True})
    try:
        for c, v in var.items():
            fondos_reales(u, c)
            img, mascaras[c] = toma.tomar(c, v["pose"], cv2.INTER_NEAREST)
            problema = revisar_mascara(img, stencils)
            if problema:
                raise visor.ErrorVisor(f"Máscara de la cámara {c} (semilla {semilla}) con problema: {problema}")
    finally:
        poner(u, pp_mascara, {"bEnabled": False})
        visor.antialiasing(u, True)
    return mascaras


def restaurar_visor(u):
    """Devuelve el visor y los marcadores de los puestos a como los usa el editor."""
    visor.cerrar_menus(u)
    visor.consola(u, "ShowFlag.AntiAliasing 2")     # vuelve a lo del visor
    fondos_reales(u, None)
    visor.vista_juego(u, False)
    marcadores_visibles(u, True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("salida")
    ap.add_argument("--escenas", type=int, default=17)
    ap.add_argument("--semilla-inicial", type=int, default=1)
    ap.add_argument("--camaras", nargs="*", default=["A", "C"])     # las del lote real (desde el 2026-11-11)
    ap.add_argument("--mascaras", action="store_true", help="guarda también las máscaras (PNG)")
    args = ap.parse_args()
    salida = Path(args.salida)
    for d in ("images", "labels", "meta") + (("mascaras",) if args.mascaras else ()):
        (salida / d).mkdir(parents=True, exist_ok=True)

    u = Unreal()
    if u.herramienta(SCENE, "get_current_level") != NIVEL:
        sys.exit(f"Abre {NIVEL} en el editor")
    r = cargar_recursos(u, args.camaras)
    catalogo, pp, pp_mascara = r.catalogo, r.pp, r.pp_mascara
    marcadores_visibles(u, False)
    total_img = total_motos = 0
    t0 = time.time()
    try:
        toma = r.toma = preparar_visor(u, pp_mascara, r.poses, args.camaras)

        def una_escena(semilla, nombres):
            """Captura, anota y guarda las imágenes de una escena. Devuelve (imágenes, motos anotadas)."""
            n_img = n_motos = 0
            t = time.time()
            escena, gente = plan_completo(semilla, catalogo=catalogo)
            poblar(u, escena, r.refs, catalogo)
            poblar_personas(u, gente, r.refs_gente)
            hojas = capas_hojas(semilla)
            poblar_hojas(u, hojas, r.refs_capas)
            clima = plan_clima(semilla)
            aplicar_clima(u, clima, pp, r.comp_lluvia, r.luces)
            stencils = {an.stencil(m["id"]) for m in escena["motos"]}
            time.sleep(ESPERA_ESCENA)

            var = variar_camaras(semilla, args.camaras, r.poses)
            # 1. Imágenes (con antialiasing) y 2. máscaras (sin antialiasing), por grupos de FOV del visor.
            imagenes, mascaras, fov_visor = {}, {}, {}
            for grupo in toma.grupos(args.camaras):
                imagenes.update(capturar_imagenes(u, pp, clima, {c: var[c] for c in grupo}, toma))
                mascaras.update(capturar_mascaras(u, pp_mascara, {c: var[c] for c in grupo}, toma, stencils, semilla))
                fov_visor.update({c: toma.fov for c in grupo})

            # 3. Anotación y archivos.
            resumen = []
            for c in args.camaras:
                v, nombre = var[c], nombres[c]
                modelo = mc.modelo(c)
                cam = modelo.camara(*v["pose"])
                msk = mascaras[c]
                lente, mancha = r.lentes[c]
                anotadas, descartadas = an.anotar(cam, escena["motos"], catalogo, msk[..., 2], msk[..., 1], lente,
                                                  cv2.cvtColor(imagenes[c], cv2.COLOR_BGR2GRAY))
                jpg, deg = aspecto.degradar(imagenes[c], v["rng"], c, clima, lente, mancha)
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
                              fov_h=modelo.fov_h, ancho=lente.w, alto=lente.h, k1=lente.k1, k2=lente.k2,
                              centro_optico=[round(float(x), 2) for x in lente.c], lienzo=[cam.ancho, cam.alto],
                              origen_lienzo=[lente.ox, lente.oy], giro_toma=list(modelo.giro_grados),
                              fov_visor=fov_visor[c], visor=[toma.ancho, toma.alto]),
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
        restaurar_visor(u)
    print(f"{total_img} imágenes, {total_motos} motos anotadas, {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
