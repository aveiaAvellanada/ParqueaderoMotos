"""Figuras del documento "OpenCV y YOLO en el parqueadero de motos" (docs/OpenCV_y_YOLO_ParqueaderoMotos.pdf).

Uso: pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\generar_figuras_opencv.py

Antes: Scripts/opencv_capturar_pasos.py (capturas intermedias de las semillas 35, 15 y 131 en runs/opencv_explicado/).
No necesita Unreal. Usa el código del proyecto (anotacion, aspecto_camara, puestos...) para rehacer cada paso de OpenCV
sobre datos reales y guardar el antes y el después en docs/opencv_explicado/img/, más los números que cita el documento
en docs/opencv_explicado/datos.json.
"""
import json
import math
import random
import sys
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "Scripts"))
sys.path.insert(0, str(RAIZ / "pipeline"))
import anotacion as an  # noqa: E402
import aspecto_camara as aspecto  # noqa: E402
import capturar_dataset as cd  # noqa: E402
import puestos as pu  # noqa: E402
from motos import modelos  # noqa: E402
from personas import plan_completo  # noqa: E402

CRUDO = RAIZ / "runs" / "opencv_explicado"
SALIDA = RAIZ / "docs" / "opencv_explicado" / "img"
DATOS = {}
CATALOGO = modelos()
DIA, LLUVIA, NOCHE = 35, 15, 131           # semillas capturadas con sus pasos intermedios
PRUEBA_DIA, PRUEBA_NOCHE = 279, 70          # escenas del conjunto de prueba (YOLO nunca las vio)
PESOS = RAIZ / "runs" / "motos" / "final" / "weights" / "best.pt"
VERDE, ROJO, AZUL, AMARILLO, BLANCO = (60, 200, 60), (50, 50, 230), (230, 140, 40), (0, 220, 255), (255, 255, 255)


def guardar(nombre, img, calidad=90):
    ruta = SALIDA / nombre
    if ruta.suffix == ".jpg":
        cv2.imwrite(str(ruta), img, [cv2.IMWRITE_JPEG_QUALITY, calidad])
    else:
        cv2.imwrite(str(ruta), img)
    return ruta


def leer(semilla, camara, parte):
    ext = "jpg" if parte == "final" else "png"
    return cv2.imread(str(CRUDO / f"s{semilla:05d}_{camara}_{parte}.{ext}"))


def info(semilla):
    return json.loads((CRUDO / f"s{semilla:05d}.json").read_text(encoding="utf-8"))


def ampliar(img, caja, alto=420, interp=cv2.INTER_CUBIC):
    """Recorte [x0, y0, x1, y1] ampliado a `alto` píxeles."""
    x0, y0, x1, y1 = (int(round(v)) for v in caja)
    h, w = img.shape[:2]
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, w), min(y1, h)
    r = img[y0:y1, x0:x1]
    return cv2.resize(r, (round(r.shape[1] * alto / r.shape[0]), alto), interpolation=interp)


def rotulo(img, texto, pos=(10, 30), escala=0.8):
    cv2.putText(img, texto, pos, cv2.FONT_HERSHEY_SIMPLEX, escala, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(img, texto, pos, cv2.FONT_HERSHEY_SIMPLEX, escala, BLANCO, 1, cv2.LINE_AA)
    return img


# --- 1. recorte del visor ---------------------------------------------------------------------
def fig_recorte():
    d = info(DIA)["camaras"]["A"]
    visor = leer(DIA, "A", "visor")
    h, w = visor.shape[:2]
    f_visor = (w / 2) / math.tan(math.radians(d["fov_captura"]) / 2)
    ancho = 2 * f_visor * math.tan(math.radians(an.FOV_H) / 2)
    alto = ancho * an.ALTO / an.ANCHO
    x0, y0 = (w - ancho) / 2, (h - alto) / 2
    marcado = visor.copy()
    cv2.rectangle(marcado, (round(x0), round(y0)), (round(x0 + ancho), round(y0 + alto)), AMARILLO, 3, cv2.LINE_AA)
    rotulo(marcado, f"Visor de Unreal: {w} x {h} px, FOV {d['fov_captura']:.0f} grados", (14, 34), 0.9)
    rotulo(marcado, f"recorte: {ancho:.0f} x {alto:.0f} px = FOV 98 grados en 16:9", (round(x0) + 10, round(y0 + alto) - 14), 0.8)
    guardar("01_recorte_visor.jpg", marcado)
    limpia = leer(DIA, "A", "limpia")
    guardar("01_recorte_resultado.jpg", rotulo(limpia.copy(), "Resultado de cv2.warpAffine: 1280 x 720 px", (14, 34), 0.9))
    DATOS["recorte"] = dict(visor=[w, h], fov_visor=d["fov_captura"], recorte=[round(ancho), round(alto)],
                            escala=round(an.ANCHO / ancho, 4))
    # Máscara: con vecino más cercano no se inventan valores de stencil; con interpolación lineal sí.
    msk = leer(DIA, "A", "mascara_visor")
    lineal = an.recortar_captura(msk, d["fov_mascara"], cv2.INTER_LINEAR)
    cercano = an.recortar_captura(msk, d["fov_mascara"], cv2.INTER_NEAREST)
    escena, _ = plan_completo(DIA, catalogo=CATALOGO)
    validos = np.array(sorted({an.stencil(m["id"]) for m in escena["motos"]}))
    for nombre, img in (("lineal", lineal), ("cercano", cercano)):
        g = img[..., 1]
        DATOS["recorte"][f"pixeles_invalidos_{nombre}"] = int(((g > 0) & ~np.isin(g, validos)).sum())


# --- 2. lente gran angular --------------------------------------------------------------------
def fig_lente():
    lente = aspecto.Lente(*aspecto.LENTES["C"])
    grilla = np.full((an.ALTO, an.ANCHO, 3), 245, np.uint8)
    for x in range(0, an.ANCHO + 1, 80):
        cv2.line(grilla, (x, 0), (x, an.ALTO), (40, 40, 40), 2, cv2.LINE_AA)
    for y in range(0, an.ALTO + 1, 80):
        cv2.line(grilla, (0, y), (an.ANCHO, y), (40, 40, 40), 2, cv2.LINE_AA)
    cv2.rectangle(grilla, (0, 0), (an.ANCHO - 1, an.ALTO - 1), ROJO, 6)
    guardar("02_lente_grilla_antes.png", grilla)
    guardar("02_lente_grilla_despues.png", lente.aplicar(grilla))
    limpia = leer(DIA, "C", "limpia").copy()
    for x in range(0, an.ANCHO + 1, 160):
        cv2.line(limpia, (x, 0), (x, an.ALTO), BLANCO, 1, cv2.LINE_AA)
    for y in range(0, an.ALTO + 1, 120):
        cv2.line(limpia, (0, y), (an.ANCHO, y), BLANCO, 1, cv2.LINE_AA)
    guardar("02_lente_foto_antes.jpg", limpia)
    guardar("02_lente_foto_despues.jpg", lente.aplicar(limpia))
    DATOS["lente"] = {c: dict(k1=k[0], k2=k[1], grados=[round(v, 1) for v in aspecto.cobertura(aspecto.Lente(*k))])
                      for c, k in aspecto.LENTES.items()}


# --- 3. aspecto de cámara paso a paso ----------------------------------------------------------
def degradar_por_pasos(img, rng, camara, clima, lente, mancha):
    """aspecto_camara.degradar, guardando la imagen después de cada paso (mismo código y mismo orden de azar)."""
    A = aspecto
    pasos = [("0. Imagen limpia de Unreal (recortada)", img.copy())]

    def ver(x):
        return np.clip(x * 255, 0, 255).astype(np.uint8)

    franja = clima["franja"]
    p = {}
    x = lente.aplicar(img).astype(np.float32) / 255
    pasos.append(("1. Lente gran angular (cv2.remap)", ver(x)))
    p["desenfoque_sigma"] = round(rng.uniform(*A.DESENFOQUE), 2)
    x = cv2.GaussianBlur(x, (0, 0), p["desenfoque_sigma"])
    pasos.append((f"2. Desenfoque de la óptica (cv2.GaussianBlur, sigma {p['desenfoque_sigma']})", ver(x)))
    mascara_gotas = None
    if clima.get("intensidad_lluvia", 0) > 0:
        n = round(A.GOTAS[0] + (A.GOTAS[1] - A.GOTAS[0]) * clima["intensidad_lluvia"])
        borrosa = cv2.GaussianBlur(x, (0, 0), 11) * 1.06
        mascara_gotas = np.zeros(x.shape[:2], np.float32)
        for _ in range(n):
            centro = (rng.randrange(an.ANCHO), rng.randrange(an.ALTO))
            ejes = (rng.randint(7, 30), rng.randint(7, 30))
            cv2.ellipse(mascara_gotas, centro, ejes, rng.uniform(0, 180), 0, 360, 1.0, -1, cv2.LINE_AA)
        mascara_gotas = cv2.GaussianBlur(mascara_gotas, (0, 0), 3.0)[..., None]
        x, p["gotas"] = x * (1 - mascara_gotas) + borrosa * mascara_gotas, n
        pasos.append((f"3. Gotas en el domo ({n} elipses con cv2.ellipse + cv2.GaussianBlur)", ver(x)))
    if franja == "transicion":
        p["balance_automatico"] = round(rng.uniform(*A.BALANCE_AUTOMATICO), 3)
        medias = x.reshape(-1, 3).mean(0)
        x = x * (medias.mean() / np.maximum(medias, 1e-3)) ** p["balance_automatico"]
    x = x * np.array(A.BALANCE[camara], np.float32)
    gris = cv2.cvtColor(np.clip(x, 0, 1), cv2.COLOR_BGR2GRAY)[..., None]
    p["saturacion"] = round(rng.uniform(*A.SATURACION[franja]), 3)
    x = gris + (x - gris) * p["saturacion"]
    p["pedestal"], p["gamma"] = round(rng.uniform(*A.PEDESTAL), 3), round(rng.uniform(*A.GAMMA), 3)
    x = p["pedestal"] + (1 - p["pedestal"]) * np.clip(x, 0, 1) ** p["gamma"]
    pasos.append((f"4. Color pobre: balance, saturación {p['saturacion']} (cv2.cvtColor a gris), negros levantados", ver(x)))
    yy, xx = np.mgrid[:an.ALTO, :an.ANCHO]
    r2 = ((xx - an.ANCHO / 2) ** 2 + (yy - an.ALTO / 2) ** 2) / ((an.ANCHO / 2) ** 2 + (an.ALTO / 2) ** 2)
    p["vineta"] = round(rng.uniform(*A.VINETA), 3)
    x = x * (1 - p["vineta"] * r2[..., None]).astype(np.float32) * mancha
    pasos.append((f"5. Viñeta ({p['vineta']}) y lente sucio (ruido + cv2.GaussianBlur sigma 45)", ver(x)))
    p["ruido_sigma"] = round(rng.uniform(*A.RUIDO[franja]), 2)
    azar = np.random.default_rng(rng.getrandbits(32))
    luz = azar.normal(0, p["ruido_sigma"] / 255, (an.ALTO, an.ANCHO, 1)).astype(np.float32)
    tinte = cv2.resize(azar.normal(0, 0.7 * p["ruido_sigma"] / 255, (an.ALTO // 2, an.ANCHO // 2, 3)).astype(np.float32),
                       (an.ANCHO, an.ALTO))
    x = x + luz + tinte
    pasos.append((f"6. Ruido del sensor (sigma {p['ruido_sigma']}; el de color se agranda con cv2.resize)", ver(x)))
    p["definicion"] = round(rng.uniform(*A.ESCALA_DEFINICION), 3)
    chica = cv2.resize(x, None, fx=p["definicion"], fy=p["definicion"], interpolation=cv2.INTER_AREA)
    x = cv2.resize(chica, (an.ANCHO, an.ALTO), interpolation=cv2.INTER_LINEAR)
    p["enfoque"] = round(rng.uniform(*A.ENFOQUE), 3)
    x = x + p["enfoque"] * (x - cv2.GaussianBlur(x, (0, 0), 1.3))
    pasos.append((f"7. Menos definición ({p['definicion']:.0%}, cv2.resize ida y vuelta) y enfoque digital", ver(x)))
    salida = np.clip(x * 255, 0, 255).astype(np.uint8)
    A.sobreimpresion(salida, camara, clima, rng.randrange(60))
    pasos.append(("8. Fecha, hora y cámara (cv2.putText)", salida.copy()))
    p["calidad_video"] = rng.randint(*A.JPEG_VIDEO)
    salida = cv2.imdecode(cv2.imencode(".jpg", salida, [cv2.IMWRITE_JPEG_QUALITY, p["calidad_video"]])[1], cv2.IMREAD_COLOR)
    p["jpeg_calidad"] = rng.randint(*A.JPEG_FINAL)
    jpg = cv2.imencode(".jpg", salida, [cv2.IMWRITE_JPEG_QUALITY, p["jpeg_calidad"]])[1].tobytes()
    final = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
    pasos.append((f"9. Compresión de video (JPEG {p['calidad_video']}) y JPEG final ({p['jpeg_calidad']})", final))
    return pasos, jpg, p, mascara_gotas


def rng_de(semilla, camara):
    var = cd.variar_camaras(semilla, [camara], {camara: ((0, 0, 0), (0, 0, 0))})
    return var[camara]["rng"]


def fig_aspecto():
    DATOS["aspecto"] = {}
    zonas = {DIA: [700, 300, 1060, 502], LLUVIA: [560, 250, 1000, 497], NOCHE: [520, 280, 880, 482]}
    for semilla, prefijo in ((DIA, "03_dia"), (LLUVIA, "03_lluvia"), (NOCHE, "03_noche")):
        clima = info(semilla)["clima"]
        limpia = leer(semilla, "A", "limpia")
        lente, mancha = aspecto.lentes(["A"])["A"]
        pasos, jpg, p, gotas = degradar_por_pasos(limpia, rng_de(semilla, "A"), "A", clima, lente, mancha)
        igual = jpg == (CRUDO / f"s{semilla:05d}_A_final.jpg").read_bytes()
        DATOS["aspecto"][str(semilla)] = dict(parametros=p, igual_al_capturado=igual, hora=clima["hora"], clima=clima["clima"],
                                              franja=clima["franja"], pasos=[t for t, _ in pasos])
        for i, (titulo, img) in enumerate(pasos):
            guardar(f"{prefijo}_paso{i}.jpg", img, 92)
            guardar(f"{prefijo}_paso{i}_zoom.png", ampliar(img, zonas[semilla], 300, cv2.INTER_NEAREST))
        if gotas is not None:
            guardar(f"{prefijo}_mascara_gotas.png", (np.clip(gotas[..., 0], 0, 1) * 255).astype(np.uint8))


# --- 4. máscara y anotación --------------------------------------------------------------------
def escena_anotada(semilla, camara):
    d = info(semilla)["camaras"][camara]
    escena, _ = plan_completo(semilla, catalogo=CATALOGO)
    cam = an.Camara(d["pose"][0], d["pose"][1])
    msk = leer(semilla, camara, "mascara")
    limpia = leer(semilla, camara, "limpia")
    lente, _ = aspecto.lentes([camara])[camara]
    anotadas, descartadas = an.anotar(cam, escena["motos"], CATALOGO, msk[..., 2], msk[..., 1], lente,
                                      cv2.cvtColor(limpia, cv2.COLOR_BGR2GRAY))
    return dict(escena=escena, cam=cam, msk=msk, limpia=limpia, lente=lente, anotadas=anotadas, descartadas=descartadas,
                camara=camara)


def registro(e, ident):
    return next(r for r in e["anotadas"] + e["descartadas"] if r["id"] == ident)


def color_stencil(canal):
    """Cada número de stencil con un color distinto (0 = negro)."""
    rng = np.random.default_rng(3)
    tabla = rng.integers(60, 256, (256, 3)).astype(np.uint8)
    tabla[0] = 0
    return tabla[canal]


def fig_mascara(e):
    msk = e["msk"]
    guardar("04_mascara.png", msk)
    guardar("04_mascara_rojo.png", color_stencil(msk[..., 2]))
    guardar("04_mascara_verde.png", color_stencil(msk[..., 1]))
    solo_verde = ((msk[..., 1] > 0) & (msk[..., 2] == 0))
    tapada = np.zeros_like(msk)
    tapada[msk[..., 1] > 0] = (70, 70, 70)
    tapada[solo_verde] = (0, 255, 0)
    guardar("04_mascara_tapado.png", tapada)
    DATOS["mascara"] = dict(pixeles_moto=int((msk[..., 1] > 0).sum()), pixeles_visibles=int((msk[..., 2] > 0).sum()),
                            pixeles_tapados=int(solo_verde.sum()))


def elegir_motos(e):
    visibles = [a for a in e["anotadas"] if a["visible"] > 0.97 and 90 < a["caja"][3] - a["caja"][1] < 170
                and 150 < a["caja"][0] < 1000 and a["caja"][1] > 200]
    tapadas = [d for d in e["descartadas"] if d["motivo"].startswith("se ve") and 0.08 < d["visible"] < 0.27
               and d["caja"][3] - d["caja"][1] > 60 and d["caja"][0] > 40 and d["caja"][2] < 1240]
    v = max(visibles, key=lambda a: a["caja"][3] - a["caja"][1])
    t = max(tapadas, key=lambda a: a["caja"][3] - a["caja"][1])
    return v, t


def fig_silueta(e, reg, nombre):
    moto = next(m for m in e["escena"]["motos"] if m["id"] == reg["id"])
    info_m = CATALOGO[moto["modelo"]]
    g = an.geometria(moto["modelo"])
    cam, msk, limpia = e["cam"], e["msk"], e["limpia"]
    s = an.stencil(moto["id"])
    uv, z = cam.proyectar(an.al_mundo(g["caja"], moto, info_m))
    uv = uv[z > an.PROFUNDIDAD_MIN]
    x0, y0 = uv.min(0)
    x1, y1 = uv.max(0)
    m = 0.25 * max(x1 - x0, y1 - y0)
    zona = [max(x0 - m, 0), max(y0 - m, 0), min(x1 + m, an.ANCHO), min(y1 + m, an.ALTO)]
    alto = 360
    # a) imagen limpia
    guardar(f"05_{nombre}_a_foto.png", ampliar(limpia, zona, alto))
    # b) vértices proyectados
    puntos = (limpia * 0.45).astype(np.uint8)
    k = max(1, len(uv) // 2500)
    for u_, v_ in uv[::k]:
        cv2.circle(puntos, (int(u_), int(v_)), 0, AMARILLO, -1)
    guardar(f"05_{nombre}_b_vertices.png", ampliar(puntos, zona, alto, cv2.INTER_NEAREST))
    # c) silueta rellena con cv2.fillPoly
    lienzo, (ox, oy), _ = an.silueta(cam, an.al_mundo(g["silueta"], moto, info_m), g["triangulos"])
    sil = np.zeros((an.ALTO, an.ANCHO), np.uint8)
    yy, xx = np.nonzero(lienzo)
    xx, yy = xx + int(ox), yy + int(oy)
    ok = (xx >= 0) & (yy >= 0) & (xx < an.ANCHO) & (yy < an.ALTO)
    sil[yy[ok], xx[ok]] = 255
    guardar(f"05_{nombre}_c_silueta.png", ampliar(cv2.cvtColor(sil, cv2.COLOR_GRAY2BGR), zona, alto, cv2.INTER_NEAREST))
    # d) comparación con la máscara: verde = se ve; rojo = la tapa otra moto; magenta = la tapa el escenario
    #    (árbol, persona, caseta); gris = borde de la silueta donde no hay moto (no cuenta)
    comp = (limpia * 0.35).astype(np.uint8)
    dentro = sil > 0
    visible = dentro & (msk[..., 2] == s)
    tapado = dentro & (msk[..., 1] != 0) & ~visible
    por_moto = tapado & (msk[..., 2] != 0)
    por_escenario = tapado & (msk[..., 2] == 0)
    borde = dentro & (msk[..., 1] == 0)
    comp[visible] = (60, 210, 60)
    comp[por_moto] = (60, 60, 235)
    comp[por_escenario] = (235, 60, 235)
    comp[borde] = (150, 150, 150)
    guardar(f"05_{nombre}_d_comparacion.png", ampliar(comp, zona, alto, cv2.INTER_NEAREST))
    # e) control con cv2.dilate: silueta ensanchada 2 px y los píxeles del stencil de la moto
    ancha = cv2.dilate(lienzo, np.ones((5, 5), np.uint8))
    ctrl = np.zeros((an.ALTO, an.ANCHO, 3), np.uint8)
    ya, xa = np.nonzero(ancha)
    xa, ya = xa + int(ox), ya + int(oy)
    oka = (xa >= 0) & (ya >= 0) & (xa < an.ANCHO) & (ya < an.ALTO)
    ctrl[ya[oka], xa[oka]] = (0, 140, 255)              # anillo que agrega la dilatación (naranja)
    ctrl[dentro] = (200, 200, 200)                      # silueta original (gris claro)
    propios = msk[..., 2] == s
    zona_ancha = np.zeros((an.ALTO, an.ANCHO), bool)
    zona_ancha[ya[oka], xa[oka]] = True
    ctrl[propios & zona_ancha] = (60, 210, 60)
    ctrl[propios & ~zona_ancha] = (60, 60, 235)
    guardar(f"05_{nombre}_e_dilatada.png", ampliar(ctrl, zona, alto, cv2.INTER_NEAREST))
    presentes = int(dentro[msk[..., 1] != 0].sum()) if False else int((dentro & (msk[..., 1] != 0)).sum())
    DATOS.setdefault("silueta", {})[nombre] = dict(
        id=moto["id"], modelo=info_m["nombre"], vertices=int(len(uv)), triangulos=int(len(g["triangulos"])),
        pixeles_silueta=int(lienzo.sum()), dentro_imagen=int(dentro.sum()), fuera_imagen=int(lienzo.sum() - dentro.sum()),
        visibles=int(visible.sum()), tapados_moto=int(por_moto.sum()), tapados_escenario=int(por_escenario.sum()), borde=int(borde.sum()),
        camara=e["camara"],
        presentes=presentes, fraccion=reg["visible"], coincidencia=reg["coincidencia"], caja=reg["caja"],
        motivo=reg.get("motivo"), yolo=reg.get("yolo"))


def fig_caja(e):
    """Caja sin y con el modelo de lente, para la moto que más se mueve con la distorsión."""
    final = leer(DIA, "A", "final")
    mejor = None
    for a in e["anotadas"]:
        moto = next(m for m in e["escena"]["motos"] if m["id"] == a["id"])
        g = an.geometria(moto["modelo"])
        uv, z = e["cam"].proyectar(an.al_mundo(g["caja"], moto, CATALOGO[moto["modelo"]]))
        uv = uv[z > an.PROFUNDIDAD_MIN]
        sin = [*np.maximum(uv.min(0), 0), *np.minimum(uv.max(0), (an.ANCHO, an.ALTO))]
        corrimiento = max(abs(p - q) for p, q in zip(sin, a["caja"]))
        alto = a["caja"][3] - a["caja"][1]
        if alto > 70 and (mejor is None or corrimiento > mejor[0]):
            mejor = (corrimiento, a, sin)
    corr, a, sin = mejor
    img = final.copy()
    cv2.rectangle(img, tuple(round(v) for v in sin[:2]), tuple(round(v) for v in sin[2:]), (255, 0, 255), 2, cv2.LINE_AA)
    cv2.rectangle(img, tuple(round(v) for v in a["caja"][:2]), tuple(round(v) for v in a["caja"][2:]), VERDE, 2, cv2.LINE_AA)
    x0, y0, x1, y1 = a["caja"]
    m = 0.6 * max(x1 - x0, y1 - y0)
    guardar("06_caja_lente.png", ampliar(img, [x0 - m, y0 - m, x1 + m, y1 + m], 380))
    DATOS["caja_lente"] = dict(id=a["id"], sin_lente=[round(v, 1) for v in sin], con_lente=a["caja"], corrimiento_px=round(corr, 1),
                               yolo=a["yolo"])


def fig_resultado(e):
    final = leer(DIA, "A", "final")
    img = final.copy()
    for d in e["descartadas"]:
        cv2.rectangle(img, tuple(round(v) for v in d["caja"][:2]), tuple(round(v) for v in d["caja"][2:]), (0, 0, 255), 1)
    for a in e["anotadas"]:
        cv2.rectangle(img, tuple(round(v) for v in a["caja"][:2]), tuple(round(v) for v in a["caja"][2:]), (0, 255, 0), 1)
    guardar("07_anotacion_final.jpg", img, 92)
    meta = json.loads((RAIZ / "dataset" / "crudo" / "meta" / f"e{DIA:05d}_A.json").read_text(encoding="utf-8"))
    motivos = {}
    for d in e["descartadas"]:
        clave = "poco visible" if d["motivo"].startswith("se ve") else "oscura" if d["motivo"].startswith("oscura") else "pequeña"
        motivos[clave] = motivos.get(clave, 0) + 1
    DATOS["anotacion"] = dict(anotadas=len(e["anotadas"]), descartadas=len(e["descartadas"]), motivos=motivos,
                              dataset_anotadas=meta["motos"], dataset_descartadas=len(meta["descartadas"]),
                              lineas=an.lineas_yolo(e["anotadas"][:4]).strip().splitlines())


def fig_coincidencia():
    """Histograma del control con cv2.dilate en las 3000 imágenes del dataset."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    valores = []
    for f in (RAIZ / "dataset" / "crudo" / "meta").glob("*.json"):
        m = json.loads(f.read_text(encoding="utf-8"))
        valores += [a["coincidencia"] for a in m["anotadas"] if a.get("coincidencia") is not None]
    v = np.array(valores)
    fig, ax = plt.subplots(figsize=(7, 2.6), dpi=200)
    ax.hist(v, bins=np.linspace(0.8, 1.0, 41), color="#2e7d32")
    ax.set_xlabel("coincidencia: parte de la moto (máscara de Unreal) dentro de la silueta ensanchada con cv2.dilate", fontsize=8)
    ax.set_ylabel("motos anotadas")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(SALIDA / "08_coincidencia.png")
    plt.close(fig)
    DATOS["coincidencia"] = dict(motos=int(len(v)), mediana=round(float(np.median(v)), 4), p1=round(float(np.percentile(v, 1)), 3),
                                 sobre_95=round(float((v >= 0.95).mean()), 4))


# --- 5. texturas y escenario --------------------------------------------------------------------
def fig_texturas():
    foto = cv2.imread(str(RAIZ / "docs" / "referencias" / "concreto.png"))
    guardar("09_concreto_foto.png", cv2.resize(foto, (round(foto.shape[1] * 360 / foto.shape[0]), 360)))
    color = cv2.imread(str(RAIZ / "Recursos" / "texturas" / "concreto_lote" / "color.png"))
    normal = cv2.imread(str(RAIZ / "Recursos" / "texturas" / "concreto_lote" / "normal_dx.png"))
    rug = cv2.imread(str(RAIZ / "Recursos" / "texturas" / "concreto_lote" / "rugosidad.png"))
    for n, img in (("color", color), ("normal", normal), ("rugosidad", rug)):
        guardar(f"09_concreto_{n}.png", cv2.resize(img[:600, :600], (360, 360), interpolation=cv2.INTER_AREA))
    # Calibración de color: máscara HSV del amarillo en las fotos de referencia.
    from calibrar_colores import mascara
    for ref in ("pintura", "concreto"):
        img = cv2.imread(str(RAIZ / "docs" / "referencias" / f"{ref}.png"))
        img = cv2.resize(img, (round(img.shape[1] * 300 / img.shape[0]), 300))
        tipo = "amarillo" if ref == "pintura" else "no_amarillo"
        m = mascara(img, tipo)
        vista = img.copy()
        vista[~m] = (vista[~m] * 0.25).astype(np.uint8)
        guardar(f"10_calibrar_{ref}_foto.png", img)
        guardar(f"10_calibrar_{ref}_mascara.png", vista)
    DATOS["tintes"] = json.loads((RAIZ / "Scripts" / "datos" / "tintes.json").read_text(encoding="utf-8"))


def fig_caseta():
    import generar_caseta as gc
    foto = cv2.imread(str(gc.FOTO))
    marcada = foto.copy()
    for f, color in ((gc.FOTO_NORTE, AMARILLO), (gc.FOTO_OESTE, (255, 200, 0))):
        esq = list(f.values())
        quad = np.int32([esq[0], esq[1], esq[3], esq[2]])
        cv2.polylines(marcada, [quad], True, color, 3, cv2.LINE_AA)
        for p in esq:
            cv2.circle(marcada, p, 7, color, -1, cv2.LINE_AA)
    for poli in gc.BORRAR_NORTE + gc.BORRAR_OESTE:
        cv2.polylines(marcada, [np.int32(poli)], True, (0, 0, 255), 3, cv2.LINE_AA)
    guardar("11_caseta_foto.jpg", marcada)
    c = gc.CASETA
    alto, total = c["alto"] - c["placa"]["alto"], c["cumbrera"] - c["placa"]["alto"]
    f = gc.FOTO_OESTE
    esq = [f["abajo_norte"], f["abajo_sur"], f["arriba_norte"], f["arriba_sur"]]
    sin = gc.rectificar(foto, esq, c["y1"] - c["y0"], alto, alto, None)
    con = gc.rectificar(foto, esq, c["y1"] - c["y0"], alto, alto, gc.BORRAR_OESTE)
    guardar("11_caseta_rectificada.jpg", sin)
    guardar("11_caseta_inpaint.jpg", con)


def fig_calcomanias():
    import generar_calcomanias as gcal
    rng = np.random.default_rng(31)
    blanco = rng.normal(0, 1, (256, 256)).astype(np.float32)
    suave = cv2.GaussianBlur(blanco, (0, 0), 8)
    def ver(x):
        x = (x - x.min()) / (x.max() - x.min() + 1e-9)
        return (x * 255).astype(np.uint8)
    guardar("12_ruido_blanco.png", ver(blanco))
    guardar("12_ruido_suave.png", ver(suave))
    aceite = gcal.textura_aceite(np.random.default_rng(31))
    fondo = np.full(aceite.shape[:2] + (3,), (154, 172, 182), np.uint8)
    a = aceite[..., 3:4].astype(np.float32) / 255
    guardar("12_aceite.png", (fondo * (1 - a) + aceite[..., :3] * a).astype(np.uint8))
    relieve = cv2.imread(str(RAIZ / "Recursos" / "texturas" / "charcos" / "relieve.png"), cv2.IMREAD_GRAYSCALE)
    r = cv2.resize(relieve, (360, 360), interpolation=cv2.INTER_AREA)
    guardar("12_charcos_relieve.png", r)
    for nivel, nombre in ((0.10, "poco"), (0.25, "mucho")):
        umbral = np.quantile(r, nivel)
        agua = np.full(r.shape + (3,), (150, 170, 180), np.uint8)
        agua[r <= umbral] = (90, 70, 50)
        guardar(f"12_charcos_{nombre}.png", agua)


# --- 6. YOLO ------------------------------------------------------------------------------------
def detectar(imagenes, conf):
    from ultralytics import YOLO
    modelo = YOLO(str(PESOS))
    res = modelo.predict(imagenes, imgsz=1280, conf=conf, max_det=500, verbose=False)
    return [np.column_stack([r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy()]) for r in res]


def fig_yolo():
    from ultralytics.data.augment import LetterBox
    carpeta = RAIZ / "dataset" / "motos_yolo"
    nombre = f"e{PRUEBA_DIA:05d}_A"
    img = cv2.imread(str(carpeta / "images" / "test" / f"{nombre}.jpg"))
    guardar("13_letterbox.jpg", LetterBox(new_shape=(1280, 1280), auto=False, scaleup=False)(image=img.copy()))
    det = detectar([img], 0.25)[0]
    pred = img.copy()
    for x0, y0, x1, y1, c in det:
        cv2.rectangle(pred, (round(x0), round(y0)), (round(x1), round(y1)), (255, 120, 0), 1, cv2.LINE_AA)
    guardar("13_yolo_prediccion.jpg", pred, 92)
    etiquetas, _ = __import__("dibujar_cajas").leer_yolo(carpeta / "labels" / "test" / f"{nombre}.txt", 1280, 720)
    verdad = np.array(etiquetas)
    m = pu.iou(det[:, :4], verdad) if len(det) and len(verdad) else np.zeros((0, 0))
    usadas, aciertos = set(), 0
    for d in np.argsort(-det[:, 4]):
        j = int(m[d].argmax()) if m.shape[1] else -1
        if j >= 0 and m[d, j] >= 0.5 and j not in usadas:
            usadas.add(j)
            aciertos += 1
    zoom = pred.copy()
    for x0, y0, x1, y1 in verdad:
        cv2.rectangle(zoom, (round(x0), round(y0)), (round(x1), round(y1)), (0, 255, 0), 1)
    guardar("13_yolo_zoom.png", ampliar(zoom, [430, 150, 910, 420], 380))
    DATOS["yolo"] = dict(imagen=nombre, detecciones=int(len(det)), etiquetas=int(len(verdad)), aciertos_iou50=aciertos,
                         conf_media=round(float(det[:, 4].mean()), 3) if len(det) else 0)


# --- 7. puestos libres ---------------------------------------------------------------------------
def fig_puestos():
    import demo_escena as ds
    carpeta = RAIZ / "dataset" / "motos_yolo" / "images" / "test"
    imagenes = [cv2.imread(str(carpeta / f"e{PRUEBA_DIA:05d}_{c}.jpg")) for c in pu.CAMARAS_LOTE]
    mapa = pu.mapa_puestos()
    vistas = list(pu.vistas_fijas(mapa).values())
    detecciones = detectar(imagenes, 0.05)
    grises = [cv2.cvtColor(i, cv2.COLOR_BGR2GRAY) for i in imagenes]
    rasgos = pu.rasgos_camaras(vistas, detecciones, grises)
    prob = pu.probabilidad(rasgos, pu.cargar_pesos(), mapa)
    luz = pu.luz_puestos(vistas, grises)
    estados = pu.clasificar(prob, luz, pu.vistos(vistas))
    fuera = pu.motos_fuera(vistas, detecciones)
    escena, _ = plan_completo(PRUEBA_DIA, catalogo=CATALOGO)
    verdad = ds.verdad_puestos(escena, mapa, CATALOGO)
    vA, imgA, detA = vistas[0], imagenes[0], detecciones[0]
    # a) cajas esperadas de una moto en cada puesto
    esperadas = imgA.copy()
    for caja, cubre in zip(vA.cajas, vA.cubre):
        if cubre:
            cv2.rectangle(esperadas, (round(caja[0]), round(caja[1])), (round(caja[2]), round(caja[3])), (255, 255, 0), 1, cv2.LINE_AA)
    guardar("14_puestos_esperadas.jpg", esperadas, 92)
    # b) contornos de los puestos (proyección del piso) y detecciones
    import demo_ronda as dr
    guardar("14_puestos_lectura.jpg", dr.dibujar_lectura(vA, imgA, estados, detA), 92)
    # c) mapa de estados y mapa de la verdad
    guardar("14_puestos_mapa.png", pu.dibujar_mapa(mapa, estados, fuera))
    v_est = np.where(verdad == "ocupado", pu.OCUPADO, np.where(verdad == "libre", pu.LIBRE, pu.OCUPADO))
    guardar("14_puestos_verdad.png", pu.dibujar_mapa(mapa, v_est))
    decididos = estados != pu.SIN_CONFIRMAR
    aciertos = int((((verdad == "libre") == (estados == pu.LIBRE)) & decididos).sum())
    DATOS["puestos"] = dict(escena=PRUEBA_DIA, libres=int((estados == pu.LIBRE).sum()), ocupados=int((estados == pu.OCUPADO).sum()),
                            sin_confirmar=int((~decididos).sum()), aciertos=aciertos, decididos=int(decididos.sum()),
                            verdad_libres=int((verdad == "libre").sum()), verdad_ocupados=int((verdad == "ocupado").sum()),
                            verdad_invadidos=int((verdad == "invadido").sum()), fuera=len(fuera),
                            detecciones={c: int((d[:, 4] >= 0.25).sum()) for c, d in zip(pu.CAMARAS_LOTE, detecciones)})
    fig_homografia(vA, imgA, detA, mapa)
    fig_luz(mapa)


def fig_homografia(vista, img, det, mapa):
    """Vista de pájaro de la cámara A: quita el lente (cv2.remap) y lleva la imagen al piso con la homografía
    (cv2.warpPerspective). Es una ilustración hecha con la misma calibración que usa puestos.py."""
    lente = vista.lente
    yy, xx = np.mgrid[:an.ALTO, :an.ANCHO].astype(np.float64)
    d = lente.distorsionar(np.column_stack([xx.ravel() + 0.5, yy.ravel() + 0.5])) - 0.5
    sin_lente = cv2.remap(img, d[:, 0].reshape(an.ALTO, an.ANCHO).astype(np.float32),
                          d[:, 1].reshape(an.ALTO, an.ANCHO).astype(np.float32), cv2.INTER_LINEAR)
    guardar("15_sin_lente.jpg", sin_lente)
    from layout_parqueadero import build_layout
    lx, ly = build_layout()["lote"]
    s = 0.3                                             # píxeles por cm en la vista de pájaro
    y_ini, y_fin = 1000, 3600                           # franja del lote que la cámara A ve de cerca (cm)
    S = np.array([[s, 0, 0], [0, s, -y_ini * s], [0, 0, 1]], dtype=np.float64)
    pajaro = cv2.warpPerspective(sin_lente, S @ vista.imagen_a_piso, (round(lx * s), round((y_fin - y_ini) * s)))
    for p in mapa:
        x0, y0, x1, y1 = p["rect"]
        cv2.rectangle(pajaro, (round(x0 * s), round((y0 - y_ini) * s)), (round(x1 * s), round((y1 - y_ini) * s)), (255, 255, 0), 1)
    # Puntos de las detecciones (pie de la moto) llevados al piso con a_piso (cv2.remap + cv2.perspectiveTransform).
    det = det[det[:, 4] >= 0.5]
    pie = np.column_stack([(det[:, 0] + det[:, 2]) / 2, det[:, 3] - 0.2 * (det[:, 3] - det[:, 1])])
    piso = vista.a_piso(pie)
    for x, y in piso:
        if 0 <= x <= lx and y_ini <= y <= y_fin:
            cv2.circle(pajaro, (round(x * s), round((y - y_ini) * s)), 5, (0, 0, 255), -1, cv2.LINE_AA)
    guardar("15_vista_pajaro.jpg", pajaro, 92)
    marcada = img.copy()
    for (u, v) in pie:
        cv2.circle(marcada, (round(u), round(v)), 3, (0, 0, 255), -1, cv2.LINE_AA)
    guardar("15_pies.jpg", marcada, 92)
    DATOS["homografia"] = dict(H=[[round(float(v), 6) for v in fila] for fila in vista.piso_a_imagen],
                               puntos=int(len(piso)))


def fig_luz(mapa):
    """Brillo de cada puesto con la imagen integral (cv2.integral), de noche."""
    carpeta = RAIZ / "dataset" / "motos_yolo" / "images" / "test"
    img = cv2.imread(str(carpeta / f"e{PRUEBA_NOCHE:05d}_A.jpg"))
    gris = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    integral = cv2.integral(gris)
    vista = pu.vistas_fijas(mapa)["A"]
    luz = pu.luz_cajas(vista, gris)
    guardar("16_noche.jpg", img, 92)
    vis = cv2.applyColorMap(cv2.normalize(integral[1:, 1:].astype(np.float64) ** 0.5, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8),
                            cv2.COLORMAP_VIRIDIS)
    guardar("16_integral.jpg", vis)
    marcada = img.copy()
    for caja, cubre, l in zip(vista.cajas, vista.cubre, luz):
        if cubre:
            color = (0, 0, 255) if l < pu.LUZ_LIBRE else (0, 255, 0)
            cv2.rectangle(marcada, (round(caja[0]), round(caja[1])), (round(caja[2]), round(caja[3])), color, 1, cv2.LINE_AA)
    guardar("16_luz_puestos.jpg", marcada, 92)
    oscuros = int(((luz < pu.LUZ_LIBRE) & vista.cubre).sum())
    DATOS["luz"] = dict(escena=PRUEBA_NOCHE, cubiertos=int(vista.cubre.sum()), oscuros=oscuros,
                        ejemplo=[int(v) for v in integral[1:4, 1:4].ravel()])


# --- 8. diagramas ----------------------------------------------------------------------------------
def fig_integral_ejemplo():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    img = np.array([[3, 1, 4, 1, 5], [9, 2, 6, 5, 3], [5, 8, 9, 7, 9], [3, 2, 3, 8, 4], [6, 2, 6, 4, 3]])
    ii = cv2.integral(img.astype(np.uint8))
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.0), dpi=200)
    for ax, m, titulo in ((axs[0], img, "imagen (brillo de cada píxel)"), (axs[1], ii, "cv2.integral (suma de todo lo de arriba a la izquierda)")):
        ax.imshow(np.zeros_like(m), cmap="Greys", vmin=0, vmax=1)
        for i in range(m.shape[0]):
            for j in range(m.shape[1]):
                ax.text(j, i, str(m[i, j]), ha="center", va="center", fontsize=9)
        ax.set_xticks(np.arange(-0.5, m.shape[1]), minor=True)
        ax.set_yticks(np.arange(-0.5, m.shape[0]), minor=True)
        ax.grid(which="minor", color="#999", lw=0.6)
        ax.set_xticks([]); ax.set_yticks([])
        ax.set_title(titulo, fontsize=8.5)
    axs[0].add_patch(Rectangle((0.5, 0.5), 3, 2, fill=False, ec="#d32f2f", lw=2.2))
    for (i, j), col in (((1, 1), "#1565c0"), ((1, 4), "#1565c0"), ((3, 1), "#1565c0"), ((3, 4), "#d32f2f")):
        axs[1].add_patch(Rectangle((j - 0.5, i - 0.5), 1, 1, fill=False, ec=col, lw=2.2))
    fig.tight_layout()
    fig.savefig(SALIDA / "16_integral_ejemplo.png")
    plt.close(fig)
    suma = int(img[1:3, 1:4].sum())
    DATOS["integral_ejemplo"] = dict(suma=suma, d=int(ii[3, 4]), b=int(ii[1, 4]), c=int(ii[3, 1]), a=int(ii[1, 1]))


def main():
    SALIDA.mkdir(parents=True, exist_ok=True)
    fig_recorte()
    fig_lente()
    fig_aspecto()
    e = escena_anotada(DIA, "A")
    e_c = escena_anotada(DIA, "C")
    fig_mascara(e_c)
    v, borde = elegir_motos(e)
    fig_silueta(e, v, "visible")
    fig_silueta(e_c, registro(e_c, 108), "otra_moto")
    fig_silueta(e_c, registro(e_c, 213), "escenario")
    fig_silueta(e, borde, "borde")
    fig_caja(e)
    fig_resultado(e)
    fig_coincidencia()
    fig_texturas()
    fig_caseta()
    fig_calcomanias()
    fig_integral_ejemplo()
    fig_yolo()
    fig_puestos()
    (SALIDA.parent / "datos.json").write_text(json.dumps(DATOS, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: DATOS[k] for k in ("recorte", "anotacion", "coincidencia", "yolo", "puestos", "luz")},
                     ensure_ascii=False, default=str)[:3000])


if __name__ == "__main__":
    main()
