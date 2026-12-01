"""Desgaste de la pintura de cada línea del lote, medido en el video real (2026-11-11).

En el video de las cámaras 1 y 3 la pintura está gastada a trozos: hay tramos casi enteros (las amarillas de Doble_5 a
8-16 m de la cámara 1) y otros donde casi no queda. M_PinturaLinea gastaba las líneas con ruido (T_Charcos a 23 m), que
caía en otros sitios. Este script:

1. Toma el fondo (mediana de cuadros, calibrar_reales.fondo_video) de los tres clips de cada cámara (07:00, 10:00 y
   13:00 del 2026-11-09) y tapa las motos que encuentra en él el detector de las cámaras reales (reales_v1), con su
   sombra.
2. Recorre el eje de cada línea del layout cada PASO cm, lo proyecta con la calibración real y mira si ahí hay pintura:
   el píxel más claro a ±1 px del eje (en lineal) supera CONTRASTE veces el piso a LADO cm a los lados. Solo cuenta
   donde la línea mide al menos MIN_ANCHO_PX en la imagen, lejos de la fecha y fuera de lo que tapa el techo de la
   caseta. CONTRASTE se calibró con el render: con 1,5 la fracción medida en tramos de 1 m coincide con la cobertura
   que pone el material (0,43 frente a 0,42 en 1439 tramos de las dos cámaras a las 13:00; con 1,3 daba 0,57).
3. Saca la fracción con pintura de cada tramo de VENTANA cm en cada clip. En cada cámara usa el de las 13:00 y, donde
   ese no ve el tramo, el de las 07:00 y luego el de las 10:00 (ORDEN_CLIPS): a las 10:00 el lote está lleno y a las
   07:00 los bordes de las sombras confunden la prueba. Quedarse con el clip que más pintura ve inflaba la medida (0,71
   contra 0,56 con las 13:00 sola), porque entre clips la medida de una línea casi no se correlaciona. Promedia las dos
   cámaras donde ambas ven el tramo. Esa fracción pasa a umbral de T_Desgaste_Pintura (la pintura queda donde la luminancia de esa
   textura está por debajo del umbral) con la distribución de la propia textura.
4. Con --render <patrón> (un render degradado de las dos cámaras a las 13:00 con el lote vacío; {cam} = A o C) mide
   también la fuerza de la pintura. En el video la pintura que queda tiene casi el mismo contraste en todo el lote
   (línea / piso ~2,4 en las dos cámaras y las tres pinturas); en el render salía 2,5-2,7 en las blancas y 2,0 en las
   amarillas que ve A. Con el contraste de las muestras con pintura en el video y en el render en el mismo sitio (así la
   distancia y el desenfoque se cancelan), fuerza = mediana en la línea de (video - 1) / (render - 1) x la fuerza del
   mapa con el que se hizo el render. Por tramo esa razón es muy ruidosa (p10-p90 0,6-1,5 en las blancas), por eso va
   una por línea. Sin --render conserva la fuerza del mapa anterior (1 si no hay).
5. Las flechas del piso (generar_flechas.plan_flechas, que caen sobre las del video): su asta mide 7 cm y las dos
   cámaras la ubican con unos 8 cm de diferencia, así que no se prueba punto por punto sino con el exceso de brillo
   sobre el piso de alrededor sumado en la flecha y BANDA_FLECHA cm a su alrededor (el área pintada). Con
   --flechas-enteras <patrón> (un render como el de --render con MI_Flecha sin desgaste) se guarda en ENTERAS el exceso
   de cada flecha entera en cada cámara; la pintura es el del video dividido por ese (mismo orden de clips, promedio de
   cámaras) y da un umbral por flecha. MI_Flecha usa el mapa como las líneas. Una flecha es tan pequeña que la textura de desgaste que le
   cae no tiene la distribución de toda la textura: el umbral es el cuantil de la textura en sus propios puntos
   (reducida a MIP_DESGASTE px, lo que se ve a 10-30 m), que predice la pintura del render (0,34 / 0,14 / 0,11 contra
   0,32 / 0,13 / 0,11 medidas).
6. Con --render y --tono también el tono de cada línea: la croma (R - B) / G de la diferencia pintura - piso (lineal, mediana de
   las muestras con pintura a las 13:00) en el video y en el render. En el video las blancas del extremo Este de las
   filas 2 y 3 (cerca de la cámara C) son blanco hueso (+0,17 contra -0,02) y las amarillas del lado Sur están
   desteñidas (+0,10-0,24 contra +0,37-0,44). El tono lleva el color de cada línea hacia el blanco hueso (1) o lo aleja
   (-, más amarilla); el cambio es la diferencia de croma, menos MARGEN_CROMA de ruido, dividida por lo que cambia la
   croma del render entre esa pintura y la blanco hueso en líneas del mismo ancho en la imagen (BANDAS_ANCHO: la
   cámara desenfoca el color, aspecto_camara.CROMA_SIGMA, y a las finas casi no les queda). Quedó apagado: con la
   blanca y la amarilla de PINTURA y CROMA_SIGMA por cámara, lo que sobra en cada línea es ruido (en las blancas que
   ven las dos cámaras, la diferencia video - render de una no se parece a la de la otra: correlación -0,32), y el
   mapa lleva tono 0 (B = 128).

Escribe Scripts/datos/desgaste_lineas.png: un cuadrado de LADO_MAPA cm desde la esquina Noroeste del lote (el lote ocupa
x < 2640), con R = umbral (0-1), G = fuerza / 2 (M_PinturaLinea lleva el color del piso al de la pintura con ese
peso: 1 deja la pintura como está, menos la acerca al piso y más la aleja), B = (tono + 1) / 2 (lleva ColorPintura
hacia ColorCrema con ese peso) y A = 255 donde se midió. M_PinturaLinea lo usa en las líneas del lote (parámetro
UsarMapaDesgaste de MI_LineaBlanca, MI_LineaAmarilla y MI_LineaCrema); donde A = 0 sigue el ruido. Con --hoja deja
runs/reales/desgaste/hoja.png (las líneas vistas, coloreadas por la fracción con pintura, sobre el fondo de cada cámara).

Uso (sin editor): pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\desgaste_lineas.py [--hoja]
    [--render <carpeta>\\degradada_{cam}_1300.jpg [--tono]] [--flechas-enteras <carpeta>\\degradada_{cam}_1300_enteras.jpg]
"""
import json
import sys
import warnings
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "pipeline"))
sys.path.insert(0, str(RAIZ / "Scripts"))
import modelo_camara as mc  # noqa: E402
from generar_materiales import LADO_MAPA_DESGASTE, TEXTURAS  # noqa: E402
from layout_parqueadero import LW, build_layout  # noqa: E402

CAMARAS = {"A": "cam1", "C": "cam3"}
CLIPS = (3, 1, 2)                       # 13:00, 07:00 y 10:00, en orden de preferencia
DETECTOR = RAIZ / "runs" / "reales" / "reales_v1" / "weights" / "best.pt"
CONF_MOTO = 0.25
MARGEN_MOTO = 0.15                      # la caja de cada moto se agranda esto por lado (su sombra, las ruedas)
FONDOS = RAIZ / "runs" / "reales" / "calibracion"     # fondo_<cam>_<clip>.png (se calcula si falta)
VIDEOS = RAIZ / "grabacionesReales"
SALIDA = RAIZ / "Scripts" / "datos" / "desgaste_lineas.png"
ENTERAS = RAIZ / "Scripts" / "datos" / "flechas_enteras.json"   # pintura que mide la prueba en cada flecha entera
HOJA = RAIZ / "runs" / "reales" / "desgaste" / "hoja.png"
PASO = 4                                # cm entre muestras del eje
LADO = 22                               # cm del eje al piso con el que se compara
MIN_ANCHO_PX = 1.6                      # ancho mínimo de la línea (10 cm) en la imagen
CONTRASTE = 1.5                         # en lineal: pintura > CONTRASTE x piso + 0,01
ALTO_SELLO = 45                         # px de arriba con la fecha y la hora
VENTANA = 100                           # cm de línea que se promedian
MIN_VISTAS = 8                          # muestras vistas por ventana para dar un valor
COBERTURA = (0.03, 0.97)                # fracción con pintura que se le pide al material, como mucho
LADO_MAPA = LADO_MAPA_DESGASTE          # cm del cuadrado del mapa (el largo N-S del lote)
PX_MAPA = 512
DILATAR = 2                             # px del mapa alrededor de cada línea con el mismo valor
MIN_PINTADAS = 6                        # muestras con pintura por ventana para medir su contraste
FUERZA = (0.3, 1.8)                     # fuerza de la pintura, como mucho
MIN_ANCHO_FLECHA_PX = 7                 # px que deben medir 16 cm a lo ancho de la flecha (más lejos, la medida no sirve)
BANDA_FLECHA = 12                       # cm alrededor de la flecha donde se suma su exceso de brillo
MIN_CROMA = 8                           # muestras con pintura de la línea para medir su croma
MARGEN_CROMA = 0.04                     # diferencia de croma video - render que se toma como ruido
TONO = (-0.5, 1.0)                      # tono de una línea, como mucho
BANDAS_ANCHO = (3.0, 4.5, 7.0)          # px de ancho de la línea que separan los grupos con que se compara la croma
MIN_PASO_CROMA = 0.03                   # croma que debe separar la pintura de la blanco hueso para corregir el tono
MIP_DESGASTE = 256                      # px de T_Desgaste_Pintura (de 2048) con los que se predice una flecha


def fondo(real, clip):
    ruta = FONDOS / f"fondo_{real}_{clip}.png"
    if not ruta.exists():
        from calibrar_reales import fondo_video
        cv2.imwrite(str(ruta), fondo_video(VIDEOS / f"{real} ({clip}).mp4"))
    return cv2.imread(str(ruta))


def motos(img):
    """Máscara (1 = moto) con las cajas del detector real, agrandadas MARGEN_MOTO por lado. Va en la CPU: el editor
    puede estar abierto con la GPU ocupada."""
    mascara = np.zeros(img.shape[:2], np.uint8)
    if not DETECTOR.exists():
        print("Aviso: falta", DETECTOR.relative_to(RAIZ), "- no se tapan las motos")
        return mascara
    global _modelo
    if "_modelo" not in globals():
        from ultralytics import YOLO
        _modelo = YOLO(str(DETECTOR))
    for x0, y0, x1, y1 in _modelo.predict(img, imgsz=1280, conf=CONF_MOTO, device="cpu", verbose=False)[0].boxes.xyxy.tolist():
        mx, my = MARGEN_MOTO * (x1 - x0), MARGEN_MOTO * (y1 - y0)
        mascara[max(int(y0 - my), 0):int(y1 + my) + 1, max(int(x0 - mx), 0):int(x1 + mx) + 1] = 1
    return mascara


def lineal_rgb(img):
    """BGR (uint8) -> RGB lineal."""
    x = img[..., ::-1].astype(np.float32) / 255
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def lineal(img):
    return lineal_rgb(img).mean(2)


def muestras_linea(r):
    """Puntos del eje de la línea r = [x0, y0, x1, y1] cada PASO cm y el vector unitario perpendicular a ella."""
    x0, y0, x1, y1 = r
    a_lo_largo_x = (x1 - x0) > (y1 - y0)
    largo = max(x1 - x0, y1 - y0)
    t = (np.arange(max(int(largo / PASO), 1)) + 0.5) / max(int(largo / PASO), 1)
    if a_lo_largo_x:
        return np.c_[x0 + t * (x1 - x0), np.full(len(t), (y0 + y1) / 2)], np.array([0.0, 1.0])
    return np.c_[np.full(len(t), (x0 + x1) / 2), y0 + t * (y1 - y0)], np.array([1.0, 0.0])


def observar(lineas, imagenes=None):
    """{cámara: [por línea, [(vista, pintura, razón línea / piso, color línea - piso (N, 3) lineal) por imagen]]} por
    muestra. imagenes = {cámara: [BGR]} (por defecto los fondos de los clips)."""
    calib = json.loads((RAIZ / "pipeline" / "camaras_reales.json").read_text(encoding="utf-8"))
    salida = {}
    for cam, real in CAMARAS.items():
        m = mc.modelo(cam)
        c = m.camara(*mc.pose_real(real))
        bgr = imagenes[cam] if imagenes else [fondo(real, k) for k in CLIPS]
        colores = [lineal_rgb(i) for i in bgr]
        imgs = [x.mean(2) for x in colores]
        tapadas_motos = [motos(i) for i in bgr]
        salida[cam] = []
        alto, ancho = imgs[0].shape
        tapada = np.zeros((alto, ancho), np.uint8)
        if calib[real].get("oclusion"):
            cv2.fillPoly(tapada, [np.int32(calib[real]["oclusion"])], 1)

        def px(p):
            uv, prof = c.proyectar(np.c_[p, np.zeros(len(p))])
            return m.lente.distorsionar(uv), prof

        for i, r in enumerate(lineas):
            eje, perp = muestras_linea(r)
            uv, prof = px(eje)
            ua, _ = px(eje + LADO * perp)
            ub, _ = px(eje - LADO * perp)
            wa, _ = px(eje + LW / 2 * perp)
            wb, _ = px(eje - LW / 2 * perp)
            dentro = lambda q: (q[:, 0] > 2) & (q[:, 0] < ancho - 3) & (q[:, 1] > ALTO_SELLO) & (q[:, 1] < alto - 3)
            ok = (prof > 1) & dentro(uv) & dentro(ua) & dentro(ub) & (np.linalg.norm(wa - wb, axis=1) >= MIN_ANCHO_PX)
            if not ok.any():
                salida[cam].append([(ok, ok, np.ones(len(ok)), np.zeros((len(ok), 3)))] * len(imgs))
                continue
            idx = lambda q: (np.clip(np.round(q[:, 1] - 0.5).astype(int), 0, alto - 1),
                             np.clip(np.round(q[:, 0] - 0.5).astype(int), 0, ancho - 1))
            ok &= (tapada[idx(uv)] == 0) & (tapada[idx(ua)] == 0) & (tapada[idx(ub)] == 0)
            d = (ua - uv) / np.maximum(np.linalg.norm(ua - uv, axis=1, keepdims=True), 1e-6)
            por_imagen = []
            for lum, rgb, mo in zip(imgs, colores, tapadas_motos):
                cerca = [idx(uv + k * d) for k in (-1, 0, 1)]
                valores = np.stack([lum[q] for q in cerca])
                mas_clara = valores.argmax(0)
                linea = valores.max(0)
                color = np.stack([rgb[q] for q in cerca])[mas_clara, np.arange(len(linea))]
                piso = np.minimum(lum[idx(ua)], lum[idx(ub)])
                vista = ok & (mo[idx(uv)] == 0) & (mo[idx(ua)] == 0) & (mo[idx(ub)] == 0)
                por_imagen.append((vista, vista & (linea > CONTRASTE * piso + 0.01), linea / np.maximum(piso, 1e-4),
                                   color - (rgb[idx(ua)] + rgb[idx(ub)]) / 2))
            salida[cam].append(por_imagen)
    return salida


def fracciones(obs, i):
    """Fracción con pintura por muestra de la línea i (ventana de VENTANA cm) y si es válida: en cada cámara la del
    primer clip (en el orden de CLIPS) que ve el tramo; promedio entre cámaras."""
    k = max(int(VENTANA / PASO), 1)
    por_cam = []
    for cam in obs:
        mejor = None
        for vista, pint, *_ in obs[cam][i]:
            nv = np.convolve(vista.astype(float), np.ones(k), "same")
            f = np.where(nv >= MIN_VISTAS, np.convolve(pint.astype(float), np.ones(k), "same") / np.maximum(nv, 1), np.nan)
            mejor = f if mejor is None else np.where(np.isnan(mejor), f, mejor)
        por_cam.append(mejor)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)     # tramos que no ve ninguna cámara
        f = np.nanmean(np.stack(por_cam), axis=0)
    return f, np.isfinite(f)


def contrastes(obs, i):
    """Contraste línea / piso de la pintura por muestra de la línea i: mediana de las muestras con pintura en la ventana
    (mismo orden de clips y promedio entre cámaras que fracciones)."""
    k = max(int(VENTANA / PASO), 1)
    por_cam = []
    for cam in obs:
        mejor = None
        for _, pint, razon, _ in obs[cam][i]:
            q = np.full(len(pint), np.nan)
            for j in range(len(pint)):
                a, b = max(j - k // 2, 0), j + k // 2 + 1
                trozo = razon[a:b][pint[a:b]]          # (las muestras sin pintura no dicen cuánta tiene)
                if len(trozo) >= MIN_PINTADAS:
                    q[j] = np.median(trozo)
            mejor = q if mejor is None else np.where(np.isnan(mejor), q, mejor)
        por_cam.append(mejor)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        return np.nanmean(np.stack(por_cam), axis=0)


def banda_ancho(r):
    """Grupo (0 a len(BANDAS_ANCHO)) del ancho medio en px de la línea r en el centro, en las cámaras que la ven."""
    eje, perp = muestras_linea(r)
    centro = eje[len(eje) // 2]
    anchos = []
    for cam, real in CAMARAS.items():
        m = mc.modelo(cam)
        c = m.camara(*mc.pose_real(real))
        uv, prof = c.proyectar(np.c_[np.array([centro + LW / 2 * perp, centro - LW / 2 * perp]), np.zeros(2)])
        uv = m.lente.distorsionar(uv)
        if (prof > 1).all() and ((uv > 0) & (uv < (1280, 720))).all():
            anchos.append(float(np.linalg.norm(uv[0] - uv[1])))
    return int(np.searchsorted(BANDAS_ANCHO, np.mean(anchos))) if anchos else -1


def croma(obs, i, valida):
    """Croma (R - B) / G de la diferencia pintura - piso de la línea i, con la mediana por canal de sus muestras con
    pintura en las ventanas válidas, en la primera imagen (las 13:00) de cada cámara; promedio de cámaras o NaN."""
    por_cam = []
    for cam in obs:
        _, pint, _, dif = obs[cam][i][0]
        sel = pint & valida
        if sel.sum() >= MIN_CROMA:
            m = np.median(dif[sel], 0)
            if m[1] > 1e-3:
                por_cam.append((m[0] - m[2]) / m[1])
    return float(np.mean(por_cam)) if por_cam else np.nan


def observar_flechas(imagenes=None):
    """[(contorno en el piso (N, 2) cm, puntos del interior (M, 2) cm, {cámara: exceso o NaN})] por flecha de
    generar_flechas.plan_flechas. El exceso es la suma de (luminancia / piso - 1) en la flecha y BANDA_FLECHA cm
    alrededor (cm2 x contraste): el área pintada, que no cambia con el desenfoque ni con un error de unos cm en dónde cae
    la flecha. imagenes = {cámara: [BGR]} (por defecto los fondos de los clips)."""
    import math
    from generar_flechas import PUNTOS, plan_flechas
    pts = np.array(PUNTOS, float)
    contorno = pts[[0, 1, 6, 4, 5, 2, 3]].astype(np.float32)
    X, Y = np.meshgrid(np.arange(-130, 130, 2.0), np.arange(-45, 45, 2.0))
    malla = np.c_[X.ravel(), Y.ravel()]
    dist = np.array([cv2.pointPolygonTest(contorno, (float(x), float(y)), True) for x, y in malla])
    interior = malla[dist > 0]
    banda = malla[dist > -BANDA_FLECHA]
    X, Y = np.meshgrid(np.arange(-200, 200, 4.0), np.arange(-90, 90, 4.0))
    lejos = np.c_[X.ravel(), Y.ravel()]
    dist = np.array([cv2.pointPolygonTest(contorno, (float(x), float(y)), True) for x, y in lejos])
    anillo = lejos[(dist < -30) & (dist > -70)]
    calib = json.loads((RAIZ / "pipeline" / "camaras_reales.json").read_text(encoding="utf-8"))
    plan = plan_flechas()
    por_cam = []
    for cam, real in CAMARAS.items():
        m = mc.modelo(cam)
        c = m.camara(*mc.pose_real(real))
        bgr = imagenes[cam] if imagenes else [fondo(real, k) for k in CLIPS]
        imgs, tapadas_motos = [lineal(i) for i in bgr], [motos(i) for i in bgr]
        alto, ancho = imgs[0].shape
        tapada = np.zeros((alto, ancho), np.uint8)
        if calib[real].get("oclusion"):
            cv2.fillPoly(tapada, [np.int32(calib[real]["oclusion"])], 1)
        fr = np.full(len(plan), np.nan)
        for k, f in enumerate(plan):
            a = math.radians(f["yaw"])
            rot = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])

            def px(q):
                uv, prof = c.proyectar(np.c_[q @ rot.T + (f["x"], f["y"]), np.zeros(len(q))])
                uv = m.lente.distorsionar(uv)
                ok = (prof > 1) & (uv[:, 0] > 2) & (uv[:, 0] < ancho - 3) & (uv[:, 1] > ALTO_SELLO) & (uv[:, 1] < alto - 3)
                return (np.clip(np.round(uv[:, 1] - 0.5).astype(int), 0, alto - 1),
                        np.clip(np.round(uv[:, 0] - 0.5).astype(int), 0, ancho - 1)), ok, uv
            ii, oki, _ = px(banda)
            ie, oke, _ = px(anillo)
            _, _, w = px(np.array([[0.0, -8], [0.0, 8]]))
            if oki.mean() < 0.95 or oke.mean() < 0.8 or np.linalg.norm(w[1] - w[0]) < MIN_ANCHO_FLECHA_PX:
                continue
            if tapada[ii].mean() > 0.05:
                continue
            for lum, mo in zip(imgs, tapadas_motos):
                if mo[ii].mean() > 0.05:
                    continue
                piso = np.median(lum[ie][oke & (mo[ie] == 0)])
                fr[k] = (lum[ii][oki] / piso - 1).sum() * 4            # cm2 de la cuadrícula de 2 cm
                break
        por_cam.append(fr)
    salida = []
    for k, f in enumerate(plan):
        a = math.radians(f["yaw"])
        rot = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
        salida.append((contorno @ rot.T + (f["x"], f["y"]), interior @ rot.T + (f["x"], f["y"]),
                       {cam: float(v[k]) for cam, v in zip(CAMARAS, por_cam)}))
    return salida


def pintura_flechas():
    """[(contorno, puntos del interior, fracción con pintura)] de las flechas medidas: el exceso del video dividido por
    el de la flecha entera del render (ENTERAS) en cada cámara, promedio de cámaras."""
    medidas = observar_flechas()
    if "--flechas-enteras" not in sys.argv and not ENTERAS.exists():
        print("Aviso: falta", ENTERAS.relative_to(RAIZ), "(--flechas-enteras): las flechas siguen con el ruido")
        return []
    if "--flechas-enteras" in sys.argv:
        patron = sys.argv[sys.argv.index("--flechas-enteras") + 1]
        llenas = observar_flechas({c: [cv2.imread(patron.format(cam=c))] for c in CAMARAS})
        ENTERAS.write_text(json.dumps([v for _, _, v in llenas], indent=1), encoding="utf-8")
    enteras = json.loads(ENTERAS.read_text(encoding="utf-8")) if ENTERAS.exists() else [{}] * len(medidas)
    salida = []
    for (q, p, v), e in zip(medidas, enteras):
        fr = [float(np.clip(v[c] / e[c], 0, 1)) for c in v if np.isfinite(v[c]) and e.get(c, 0) > 0]
        if fr:
            salida.append((q, p, float(np.mean(fr))))
    return salida


def umbral_local(puntos, f):
    """Umbral que deja pintura en la fracción f de los puntos (cm del mundo), con T_Desgaste_Pintura como la muestrea
    M_PinturaLinea (UV = mundo / TAMANO_DESGASTE, luminancia de Desaturation) reducida a MIP_DESGASTE px."""
    from generar_materiales import TAMANO_DESGASTE
    img = cv2.imread(str(TEXTURAS["T_Desgaste_Pintura"][0])).astype(np.float32) / 255
    lum = cv2.resize(img[..., ::-1] @ np.array([0.3, 0.59, 0.11], np.float32), (MIP_DESGASTE, MIP_DESGASTE),
                     interpolation=cv2.INTER_AREA)
    t = np.pad(lum, 1, mode="wrap")
    u = (puntos[:, 0] / TAMANO_DESGASTE) % 1 * MIP_DESGASTE + 0.5
    v = (puntos[:, 1] / TAMANO_DESGASTE) % 1 * MIP_DESGASTE + 0.5
    valores = cv2.remap(t, u.astype(np.float32)[:, None], v.astype(np.float32)[:, None], cv2.INTER_LINEAR).ravel()
    return float(np.quantile(valores, np.clip(f, *COBERTURA)))


def cobertura_a_umbral():
    """Función fracción con pintura -> umbral de luminancia de T_Desgaste_Pintura (Desaturation de UE en lineal)."""
    img = cv2.imread(str(TEXTURAS["T_Desgaste_Pintura"][0])).astype(np.float32) / 255
    lum = np.sort((img[..., ::-1] @ np.array([0.3, 0.59, 0.11], np.float32)).ravel())
    return lambda f: np.interp(np.clip(f, *COBERTURA), (np.arange(len(lum)) + 0.5) / len(lum), lum)


def main():
    d = build_layout()
    lineas = d["lineas"]
    obs = observar(lineas)
    render = sys.argv[sys.argv.index("--render") + 1] if "--render" in sys.argv else None
    obs_render = observar(lineas, {c: [cv2.imread(render.format(cam=c))] for c in CAMARAS}) if render else None
    anterior = cv2.imread(str(SALIDA), cv2.IMREAD_UNCHANGED) if SALIDA.exists() else None
    if anterior is not None and anterior.shape != (PX_MAPA, PX_MAPA, 4):
        anterior = None
    # Tono con el que se hizo el render (canal B; un mapa con B = 0 en todo es de antes del tono: 0).
    tono_ant = (anterior[..., 0] / 255.0 * 2 - 1 if anterior is not None and anterior[..., 0].any()
                else np.zeros((PX_MAPA, PX_MAPA)))
    umbral_de = cobertura_a_umbral()
    suma = np.zeros((PX_MAPA, PX_MAPA), np.float64)
    suma_f = np.zeros((PX_MAPA, PX_MAPA), np.float64)
    suma_t = np.zeros((PX_MAPA, PX_MAPA), np.float64)
    n = np.zeros((PX_MAPA, PX_MAPA), np.float64)
    escala = PX_MAPA / LADO_MAPA
    medidas, puntos, fuerzas = [], [], []
    pinturas = d["lineas_pintura"]
    cromas = {}                                  # línea: (croma del video, del render, tono con el que se hizo)
    if obs_render and "--tono" in sys.argv:
        for i, r in enumerate(lineas):
            f, valida = fracciones(obs, i)
            if valida.any():
                eje, _ = muestras_linea(r)
                xi = np.clip((eje[valida, 0] * escala).astype(int), 0, PX_MAPA - 1)
                yi = np.clip((eje[valida, 1] * escala).astype(int), 0, PX_MAPA - 1)
                cromas[i] = (croma(obs, i, valida), croma(obs_render, i, valida), float(np.median(tono_ant[yi, xi])),
                             banda_ancho(r))
    # Croma de cada pintura en el render (líneas sin tono) por ancho: cuánto la cambia ir hacia la blanco hueso.
    croma_pintura = {}
    for nombre in set(pinturas):
        for b in range(len(BANDAS_ANCHO) + 1):
            v = [c[1] for i, c in cromas.items()
                 if pinturas[i] == nombre and c[3] == b and np.isfinite(c[1]) and abs(c[2]) < 0.05]
            croma_pintura[(nombre, b)] = float(np.median(v)) if len(v) >= 3 else np.nan
    tonos = []
    for i, r in enumerate(lineas):
        f, valida = fracciones(obs, i)
        if not valida.any():
            continue
        eje, _ = muestras_linea(r)
        f = f[valida]
        medidas.append(f)
        puntos.append((eje[valida], f))
        u = umbral_de(f)
        xi = np.clip((eje[valida, 0] * escala).astype(int), 0, PX_MAPA - 1)
        yi = np.clip((eje[valida, 1] * escala).astype(int), 0, PX_MAPA - 1)
        # Fuerza con la que se hizo el render (canal G del mapa anterior; 1 si no había: mapa sin fuerza).
        previa = anterior[yi, xi, 1] / 255.0 * 2 if anterior is not None else np.ones(len(xi))
        previa = float(np.median(np.where(previa > 0, previa, 1.0)))
        fz = previa
        if obs_render:
            with np.errstate(invalid="ignore", divide="ignore"):
                razon = (contrastes(obs, i)[valida] - 1) / (contrastes(obs_render, i)[valida] - 1)
            razon = razon[np.isfinite(razon)]
            if len(razon) >= MIN_PINTADAS:
                fz = float(np.clip(np.median(razon) * previa, *FUERZA))
                fuerzas.append(np.full(len(razon), fz))
        tono = float(np.median(tono_ant[yi, xi]))
        if i in cromas:
            real, sim, _, b = cromas[i]
            paso = croma_pintura.get(("crema", b), np.nan) - croma_pintura.get((pinturas[i], b), np.nan)
            dif = real - sim
            if np.isfinite(dif) and np.isfinite(paso) and abs(paso) > MIN_PASO_CROMA:
                tono = float(np.clip(tono + np.sign(dif) * max(abs(dif) - MARGEN_CROMA, 0) / paso, *TONO))
                tonos.append((pinturas[i], tono))
        np.add.at(suma, (yi, xi), u)
        np.add.at(suma_f, (yi, xi), fz)
        np.add.at(suma_t, (yi, xi), tono)
        np.add.at(n, (yi, xi), 1)
    # Flechas: un umbral por flecha en los píxeles del mapa que cubre (la fuerza, la del mapa anterior o 1).
    flechas = pintura_flechas()
    for q, puntos_flecha, f in flechas:
        dentro = np.zeros((PX_MAPA, PX_MAPA), np.uint8)
        cv2.fillPoly(dentro, [np.round(q * escala * 4 - 2).astype(np.int32)], 1, shift=2)
        yi, xi = np.nonzero(dentro)
        previa = anterior[yi, xi, 1] / 255.0 * 2 if anterior is not None else np.ones(len(xi))
        np.add.at(suma, (yi, xi), umbral_local(puntos_flecha, f))
        np.add.at(suma_f, (yi, xi), np.where(previa > 0, previa, 1.0))
        np.add.at(n, (yi, xi), 1)
    medido = n > 0
    valor = np.where(medido, suma / np.maximum(n, 1), 0).astype(np.float32)
    fuerza = np.where(medido, suma_f / np.maximum(n, 1), 1).astype(np.float32)
    tono = np.where(medido, suma_t / np.maximum(n, 1), 0).astype(np.float32)
    # Los píxeles vecinos (hasta DILATAR) toman la media de los medidos a su alrededor: el muestreo bilineal del
    # material no mezcla el valor con el vacío.
    peso = medido.astype(np.float32)
    nucleo = np.ones((2 * DILATAR + 1, 2 * DILATAR + 1), np.float32)
    w = cv2.filter2D(peso, -1, nucleo, borderType=cv2.BORDER_CONSTANT)
    for mapa, vacio in ((valor, 0.0), (fuerza, 1.0), (tono, 0.0)):
        s = cv2.filter2D(mapa * peso, -1, nucleo, borderType=cv2.BORDER_CONSTANT)
        mapa[:] = np.where(medido, mapa, np.where(w > 0, s / np.maximum(w, 1e-6), vacio))
    alfa = w > 0
    bgra = np.zeros((PX_MAPA, PX_MAPA, 4), np.uint8)
    bgra[..., 2] = np.round(np.clip(valor, 0, 1) * 255).astype(np.uint8)                   # R: umbral
    bgra[..., 0] = np.round(np.clip((tono + 1) / 2, 0, 1) * 255).astype(np.uint8)          # B: (tono + 1) / 2
    bgra[..., 1] = np.round(np.clip(fuerza / 2, 0, 1) * 255).astype(np.uint8)              # G: fuerza / 2
    bgra[..., 3] = np.where(alfa, 255, 0).astype(np.uint8)
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(SALIDA), bgra)
    todas = np.concatenate(medidas) if medidas else np.zeros(0)
    print(f"{len(medidas)} de {len(lineas)} líneas medidas, {int(medido.sum())} píxeles del mapa "
          f"({int(alfa.sum())} con la dilatación); pintura en el {todas.mean():.0%} del largo medido "
          f"(p10 {np.percentile(todas, 10):.0%}, p50 {np.percentile(todas, 50):.0%}, p90 {np.percentile(todas, 90):.0%})")
    if flechas:
        fr = np.array([f for _, _, f in flechas])
        print(f"{len(flechas)} flechas medidas: pintura en el {fr.mean():.0%} (de {fr.min():.0%} a {fr.max():.0%})")
    if fuerzas:
        todas_f = np.concatenate(fuerzas)
        print(f"Fuerza de la pintura (contra {render}): p10 {np.percentile(todas_f, 10):.2f}, "
              f"p50 {np.percentile(todas_f, 50):.2f}, p90 {np.percentile(todas_f, 90):.2f}")
    if cromas:
        print("Croma de cada pintura en el render por ancho:",
              ", ".join(f"{k}/{b} {v:+.2f}" for (k, b), v in sorted(croma_pintura.items())))
        for nombre in sorted(set(pinturas)):
            t = np.array([v for k, v in tonos if k == nombre])
            if len(t):
                print(f"Tono {nombre}: {len(t)} líneas, {np.mean(t > 0.05):.0%} hacia blanco hueso, "
                      f"{np.mean(t < -0.05):.0%} al contrario (p10 {np.percentile(t, 10):+.2f}, p50 {np.percentile(t, 50):+.2f}, "
                      f"p90 {np.percentile(t, 90):+.2f})")
    print(f"Escrito {SALIDA.relative_to(RAIZ)}")
    if "--hoja" in sys.argv:
        hoja(puntos)


def hoja(puntos):
    filas = []
    for cam, real in CAMARAS.items():
        m = mc.modelo(cam)
        c = m.camara(*mc.pose_real(real))
        img = fondo(real, 3).copy()
        for eje, f in puntos:
            uv, prof = c.proyectar(np.c_[eje, np.zeros(len(eje))])
            uv = m.lente.distorsionar(uv)
            for (x, y), q, fr in zip(uv, prof, f):
                if q > 1 and 0 <= x < img.shape[1] and 0 <= y < img.shape[0]:
                    cv2.circle(img, (int(x), int(y)), 1, (0, int(255 * fr), int(255 * (1 - fr))), -1)
        filas.append(img)
    HOJA.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(HOJA), np.vstack(filas))
    print(f"Hoja: {HOJA.relative_to(RAIZ)} (verde = pintura entera, rojo = gastada)")


if __name__ == "__main__":
    main()
