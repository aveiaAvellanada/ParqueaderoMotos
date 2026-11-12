"""Aspecto de cámara de seguridad: lo que le hace una cámara real a la imagen limpia que sale de Unreal.

- Lente: desde el 2026-11-11, el de modelo_camara (el de las cámaras reales: distorsión radial alrededor del centro
  óptico), que lleva el lienzo que sale de Unreal a la imagen final de 1280 x 720. Mueve las motos, así que
  anotacion.anotar calcula las cajas con la misma distorsión. (Lente y LENTES son el modelo anterior, de barril
  centrado sobre una captura de 98°: solo los usan los scripts de las figuras de docs/.)
- Sensor y procesado, desde el 2026-11-11 medidos contra el video de las cámaras reales 1 y 3 (13:00, mismos puntos del
  lote en las dos imágenes): las reales dejan el piso gris neutro (balance de blancos automático) y a ~150 de brillo
  de día (exposición automática), con colores normales, poca viñeta y mucha nitidez (graban a 2560 x 1440 y se usan
  reducidas a 1280 x 720, igual que el supermuestreo de capturar_dataset). De noche la exposición la decide el clima y
  el ruido sube con la ganancia.
- Lente sucio: manchas tenues fijas por cámara, y gotas borrosas con la lluvia.
- Sobreimpresión: fecha y hora como las imprimen las cámaras reales ("11-09-2026 Mon 12:59:55": mes-día-año, día en
  inglés, letra monoespaciada sin contorno que se vuelve negra sobre fondo claro; sin nombre de cámara).
- Compresión: una pasada suave (la del video, reducida a la mitad) y el JPEG final.
Determinista con el rng de cada imagen; la distorsión, el balance y la suciedad son de la cámara, no de la escena.
"""
import datetime
import math

import cv2
import numpy as np

import modelo_camara as mc
from anotacion import ALTO, ANCHO

# Modelo anterior al 2026-11-11: (k1, k2) de la distorsión de barril. Radio en unidades de medio ancho de imagen.
LENTES = {"A": (-0.12, 0.015), "B": (-0.10, 0.012), "C": (-0.14, 0.018)}
# Color al que lleva cada cámara la media lineal del cuadro (ganancia B, G, R tras el balance automático): el de las
# cámaras reales, promedio de sus tres clips (cam1 = A, cam3 = C; B, el promedio de las dos). Las reales quedan algo
# frías, la 3 más que la 1 (2026-11-11). Corregido el mismo día con el piso: a las 13:00 el del video quedaba más
# tibio que el del render (croma (R - B) / G +0,04 a +0,08 en las dos cámaras) y el cuadro entero también (R/B 0,916
# contra 0,851 en A y 0,989 contra 0,920 en C). Con R x 1,035 y B / 1,035 en C y x 1,015 en A (con CROMA_MAX_LUZ, A
# ya sube sola) el piso queda a +-0,02 del video y el cuadro a R/B 0,92 / 0,98. B, el promedio de las dos.
BALANCE = {"A": (0.992, 1.0, 1.003), "B": (0.999, 1.0, 1.0065), "C": (1.006, 1.0, 1.01)}
R2_MAX = 4.0                    # la distorsión deja de crecer aquí (vértices muy fuera de cuadro)
SATURACION = dict(dia=(0.95, 1.12), transicion=(0.85, 1.05), noche=(0.7, 0.9))
# Balance de blancos automático: mundo gris sobre todo el cuadro (media lineal, sin la fecha, lo quemado ni lo muy
# saturado, CROMA_MAX); 1 = neutro del todo. Es lo que hacen las cámaras reales: la media lineal del cuadro sale casi
# gris en los seis clips (R/G 0,95-1,04, B/G 0,99-1,07), con la sombra azul y el sol tibio de la mañana. Mirando solo
# los píxeles grises de la mitad de abajo (antes del 2026-11-11), la sombra de la mañana quedaba gris y el sol naranja;
# contando lo saturado, el techo azul de la caseta dejaba el piso de la cámara A tibio a mediodía.
BALANCE_AUTOMATICO = dict(dia=(0.85, 1.0), transicion=(0.5, 0.8), noche=(0.3, 0.6))
# Exposición automática: lleva la luminancia lineal media del cuadro (sin la fecha) a OBJETIVO_MEDIA, con esta fuerza
# (0 = la del clima). Es lo que mantienen las cámaras reales: 0,27-0,32 en los seis clips (07:00, 10:00 y 13:00),
# mientras la mediana del piso va de 67 (lote lleno de motos oscuras) a 158; con la mediana como objetivo, la mañana
# con medio lote a la sombra salía quemada (2026-11-11). De noche no se toca: no hay video de noche para medirla.
EXPOSICION_AUTOMATICA = dict(dia=1.0, transicion=0.5, noche=0.0)
OBJETIVO_MEDIA = (0.27, 0.33)
ALTO_SELLO = 40                 # filas de arriba con la fecha y la hora, fuera de la medición
CROMA_MAX = 0.6                 # (máx - mín) / máx en lineal: lo más saturado (techo azul, pasto) no cuenta para el balance
# ... si además es claro (canal más alto, lineal, sobre CROMA_MAX_LUZ). A las 07:00 la sombra del piso es azul y
# saturada: sin este límite quedaba fuera del balance, que neutralizaba solo el piso al sol, y el cuadro salía azul
# (R/B 0,70 y 0,75 contra 1,05 y 0,89 en el video). Con 0,2: cuadro 0,80 / 0,90, piso al sol R/B 1,53 / 1,45 (video
# 1,65 / 1,27) y sombra B/R 2,65 (video 1,73 / 4,95: cada cámara real balancea distinto a esa hora); a las 13:00 casi
# no cambia (cuadro de A 0,94 contra 0,92) (2026-11-11).
CROMA_MAX_LUZ = 0.2
PEDESTAL = (0.0, 0.012)         # negros casi sin levantar
GAMMA = (0.94, 1.04)
VINETA = (0.0, 0.08)            # oscurecimiento en las esquinas (casi nada en las reales)
DESENFOQUE = (0.0, 0.35)        # sigma en px de la óptica
RUIDO = dict(dia=(1.0, 2.5), transicion=(2.0, 5.0), noche=(4.5, 9.0))   # niveles de 0 a 255
ESCALA_DEFINICION = (0.93, 1.0)                          # definición efectiva
# Enfoque digital (máscara de desenfoque de radio RADIO_ENFOQUE px). Medido el 2026-11-11 con el espectro del piso
# cercano: aun con los remapeos cúbicos, el render tiene la mitad de la amplitud de la cámara real a 0,25 ciclos/px y
# un tercio a 0,35; las cámaras reales enfocan fuerte (bordes con halo claro).
ENFOQUE = (1.0, 1.6)
RADIO_ENFOQUE = 1.0
JPEG_VIDEO = (72, 90)           # la pasada que imita la compresión de video (HEVC reducido a la mitad)
JPEG_FINAL = (85, 95)
# Croma completa (4:4:4) en las dos pasadas: el video real es HEVC 4:2:0 de 2560 x 1440 que se reduce a 1280 x 720,
# así que su color queda casi a resolución completa; con el 4:2:0 de OpenCV a 1280 x 720, las líneas amarillas de
# 1-2 px salían grises (2026-11-11).
CROMA_JPEG = [cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444]
# Desenfoque del color (Cr y Cb, px), después del enfoque. Medido el 2026-11-11 con la croma (R - B) / G de la
# pintura menos el piso de cada línea, por ancho en la imagen: en el video las amarillas de menos de 3 px dan +0,22,
# las de 3-4,5 px +0,52 y las de 4,5-7 px +0,61; sin desenfoque el render daba lo mismo en todos los anchos
# (+0,62 / +0,72 / +0,62). Con 1,5 px y la amarilla de PINTURA: +0,29 / +0,44 / +0,63. La cámara 3 (C) le quita más
# color a lo fino que la 1: con 1,5 px sus amarillas quedaban 0,19 más saturadas que en el video en todas las filas
# (las de A, +0,03 y -0,11); con 2,5 px, -0,03. B (óptica de la cámara 1) va como A.
CROMA_SIGMA = dict(A=1.5, B=1.5, C=2.5)
GOTAS = (6, 30)                 # gotas en el lente con lluvia, de ligera a fuerte
TEXTO = (255, 255, 255)
# Sello de las cámaras reales (medido a 1280 x 720): empieza en x = 33, letras de ~20 px de alto y 15,9 px de paso.
SELLO = dict(x=33, base=25, paso=15.9, escala=0.97, grosor=2, angosto=0.76, claro=150)
DIAS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


class Lente:
    """Modelo anterior al 2026-11-11 (ver modelo_camara.Lente). Distorsión de barril. Con la escala s, una esquina de la imagen sin distorsión cae en la esquina de la final, así
    que no quedan zonas sin imagen."""

    def __init__(self, k1, k2, ancho=ANCHO, alto=ALTO):
        self.k1, self.k2, self.w, self.h = k1, k2, ancho, alto
        r2 = 1.0 + (alto / ancho) ** 2
        self.s = 1.0 / (1.0 + k1 * r2 + k2 * r2 * r2)
        self.mapas = self._mapas()

    def _g(self, r2):
        r2 = np.minimum(r2, R2_MAX)
        return 1.0 + self.k1 * r2 + self.k2 * r2 * r2

    def distorsionar(self, uv):
        """Píxeles de la imagen sin distorsión (N, 2; 0 = borde) a píxeles de la imagen final."""
        m = self.w / 2
        x = (uv[:, 0] - m) / m
        y = (uv[:, 1] - self.h / 2) / m
        f = self.s * self._g(x * x + y * y)
        return np.stack([m + x * f * m, self.h / 2 + y * f * m], 1)

    def _mapas(self):
        m = self.w / 2
        xx, yy = np.meshgrid((np.arange(self.w) + 0.5 - m) / m, (np.arange(self.h) + 0.5 - self.h / 2) / m)
        rd = np.maximum(np.hypot(xx, yy), 1e-9)
        ru = rd / self.s
        for _ in range(15):
            ru = (rd / self.s) / self._g(ru * ru)
        f = ru / rd
        return (np.float32(m + xx * f * m - 0.5), np.float32(self.h / 2 + yy * f * m - 0.5))

    def aplicar(self, img):
        return cv2.remap(img, self.mapas[0], self.mapas[1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def suciedad(camara):
    """Manchas fijas del lente de una cámara: factor (alto, ancho, 1) cercano a 1."""
    rng = np.random.default_rng(sum(map(ord, camara)) * 7)
    c = cv2.GaussianBlur(rng.normal(0, 1, (ALTO, ANCHO)).astype(np.float32), (0, 0), 45)
    c /= c.std()
    return (1.0 - 0.07 * np.clip(c - 0.6, 0, 2.5))[..., None]


def gotas(img, rng, intensidad):
    """Gotas sobre el domo: círculos que dejan ver la escena muy borrosa y algo más clara."""
    n = round(GOTAS[0] + (GOTAS[1] - GOTAS[0]) * intensidad)
    borrosa = cv2.GaussianBlur(img, (0, 0), 11) * 1.06
    mascara = np.zeros(img.shape[:2], np.float32)
    for _ in range(n):
        centro = (rng.randrange(ANCHO), rng.randrange(ALTO))
        ejes = (rng.randint(7, 30), rng.randint(7, 30))
        cv2.ellipse(mascara, centro, ejes, rng.uniform(0, 180), 0, 360, 1.0, -1, cv2.LINE_AA)
    mascara = cv2.GaussianBlur(mascara, (0, 0), 3.0)[..., None]
    return img * (1 - mascara) + borrosa * mascara, n


def texto_sello(fecha, hora, segundos):
    """"2026-11-09", "13:00", 15 -> "11-09-2026 Mon 13:00:15" (el formato de las cámaras reales)."""
    a, m, d = (int(x) for x in fecha.split("-"))
    dia = DIAS[datetime.date(a, m, d).weekday()]
    return f"{m:02d}-{d:02d}-{a:04d} {dia} {hora}:{segundos:02d}"


def sobreimpresion(img, camara, clima, segundos):
    """Fecha y hora arriba a la izquierda, letra a letra con paso fijo y letras angostas; cada letra es blanca, o negra
    si el fondo debajo es claro (como el color automático del sello de las cámaras reales)."""
    s = SELLO
    texto = texto_sello(clima["fecha"], clima["hora"], segundos)
    paso = s["paso"] / s["angosto"]                     # se dibuja ancho y se encoge en horizontal
    alto = s["base"] + 4
    ancho = round(paso * len(texto)) + 4
    letras = np.zeros((len(texto), alto, ancho), np.uint8)
    for k, letra in enumerate(texto):
        (w, _), _ = cv2.getTextSize(letra, cv2.FONT_HERSHEY_SIMPLEX, s["escala"], s["grosor"])
        cv2.putText(letras[k], letra, (round(k * paso + (paso - w) / 2), s["base"]), cv2.FONT_HERSHEY_SIMPLEX,
                    s["escala"], 255, s["grosor"], cv2.LINE_AA)
    ancho_final = min(round(ancho * s["angosto"]), img.shape[1] - s["x"])
    zona = img[:alto, s["x"]:s["x"] + ancho_final].astype(np.float32)
    gris = cv2.cvtColor(img[:alto, s["x"]:s["x"] + ancho_final], cv2.COLOR_BGR2GRAY)
    for k in range(len(texto)):
        a = cv2.resize(letras[k], (round(ancho * s["angosto"]), alto), interpolation=cv2.INTER_AREA)[:, :ancho_final]
        a = a.astype(np.float32)[..., None] / 255
        x0, x1 = round(k * s["paso"]), round((k + 1) * s["paso"])
        claro = gris[4:alto, x0:x1].mean() > s["claro"] if x1 <= ancho_final else False
        color = np.zeros(3, np.float32) if claro else np.array(TEXTO, np.float32)
        zona = zona * (1 - a) + color * a
    img[:alto, s["x"]:s["x"] + ancho_final] = np.clip(zona, 0, 255).astype(np.uint8)


def degradar(img, rng, camara, clima, lente, mancha):
    """Pasa la imagen limpia por la cámara: img es el lienzo del modelo de la cámara (BGR) y lente.aplicar la lleva a
    ANCHO x ALTO. Devuelve (bytes JPEG, parámetros usados)."""
    franja = clima["franja"]
    p = {}
    x = lente.aplicar(img, cv2.INTER_CUBIC).astype(np.float32) / 255
    p["desenfoque_sigma"] = round(rng.uniform(*DESENFOQUE), 2)
    if p["desenfoque_sigma"] > 0.05:
        x = cv2.GaussianBlur(x, (0, 0), p["desenfoque_sigma"])
    if clima.get("intensidad_lluvia", 0) > 0:
        x, p["gotas"] = gotas(x, rng, clima["intensidad_lluvia"])
    # Balance y exposición automáticos sobre todo el cuadro (sin la fecha), en lineal, como las cámaras reales.
    lin = np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)
    cuadro = lin[ALTO_SELLO:].reshape(-1, 3)
    p["balance_automatico"] = round(rng.uniform(*BALANCE_AUTOMATICO[franja]), 3)
    alto, bajo = cuadro.max(1), cuadro.min(1)
    validos = (alto < 0.95) & ((alto - bajo < CROMA_MAX * alto) | (alto < CROMA_MAX_LUZ))
    medias = (cuadro[validos] if validos.mean() > 0.2 else cuadro).mean(0)
    lin = lin * (((medias.mean() / np.maximum(medias, 1e-4)) ** p["balance_automatico"])
                 * np.array(BALANCE[camara])).astype(np.float32)
    if EXPOSICION_AUTOMATICA[franja] > 0:
        objetivo = rng.uniform(*OBJETIVO_MEDIA)
        cuadro = lin[ALTO_SELLO:].mean(2)
        ganancia = 1.0
        for _ in range(4):          # lo que se quema ya no sube: se mide sobre la imagen recortada a 1
            ganancia *= objetivo / max(float(np.clip(cuadro * ganancia, 0, 1).mean()), 1e-4)
        ganancia = ganancia ** EXPOSICION_AUTOMATICA[franja]
        p["exposicion_automatica"] = round(float(np.clip(ganancia, 0.35, 3.0)), 3)
        lin = lin * p["exposicion_automatica"]
    lin = np.clip(lin, 0, 1)
    x = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055).astype(np.float32)
    gris = cv2.cvtColor(np.clip(x, 0, 1), cv2.COLOR_BGR2GRAY)[..., None]
    p["saturacion"] = round(rng.uniform(*SATURACION[franja]), 3)
    x = gris + (x - gris) * p["saturacion"]
    p["pedestal"], p["gamma"] = round(rng.uniform(*PEDESTAL), 3), round(rng.uniform(*GAMMA), 3)
    x = p["pedestal"] + (1 - p["pedestal"]) * np.clip(x, 0, 1) ** p["gamma"]
    # Viñeta y lente sucio.
    yy, xx = np.mgrid[:ALTO, :ANCHO]
    r2 = ((xx - ANCHO / 2) ** 2 + (yy - ALTO / 2) ** 2) / ((ANCHO / 2) ** 2 + (ALTO / 2) ** 2)
    p["vineta"] = round(rng.uniform(*VINETA), 3)
    x = x * (1 - p["vineta"] * r2[..., None]).astype(np.float32) * mancha
    # Definición efectiva y enfoque digital.
    p["definicion"] = round(rng.uniform(*ESCALA_DEFINICION), 3)
    if p["definicion"] < 1.0:
        chica = cv2.resize(x, None, fx=p["definicion"], fy=p["definicion"], interpolation=cv2.INTER_AREA)
        x = cv2.resize(chica, (ANCHO, ALTO), interpolation=cv2.INTER_CUBIC)
    p["enfoque"] = round(rng.uniform(*ENFOQUE), 3)
    x = x + p["enfoque"] * (x - cv2.GaussianBlur(x, (0, 0), RADIO_ENFOQUE))
    # Color más borroso que la luminancia (reducción de ruido de color de la cámara).
    if CROMA_SIGMA[camara] > 0:
        ycc = cv2.cvtColor(np.clip(x, 0, 1), cv2.COLOR_BGR2YCrCb)
        ycc[..., 1:] = cv2.GaussianBlur(ycc[..., 1:], (0, 0), CROMA_SIGMA[camara])
        x = cv2.cvtColor(ycc, cv2.COLOR_YCrCb2BGR)
    # Ruido del sensor (después del enfoque: la compresión del video limpia el que el enfoque levantaría): de color en
    # manchas más grandes que un píxel.
    p["ruido_sigma"] = round(rng.uniform(*RUIDO[franja]), 2)
    azar = np.random.default_rng(rng.getrandbits(32))
    luz = azar.normal(0, p["ruido_sigma"] / 255, (ALTO, ANCHO, 1)).astype(np.float32)
    tinte = cv2.resize(azar.normal(0, 0.7 * p["ruido_sigma"] / 255, (ALTO // 2, ANCHO // 2, 3)).astype(np.float32), (ANCHO, ALTO))
    x = x + luz + tinte
    salida = np.clip(x * 255, 0, 255).astype(np.uint8)
    sobreimpresion(salida, camara, clima, rng.randrange(60))
    # Compresión de video y JPEG final.
    p["calidad_video"] = rng.randint(*JPEG_VIDEO)
    salida = cv2.imdecode(cv2.imencode(".jpg", salida, [cv2.IMWRITE_JPEG_QUALITY, p["calidad_video"], *CROMA_JPEG])[1], cv2.IMREAD_COLOR)
    p["jpeg_calidad"] = rng.randint(*JPEG_FINAL)
    return cv2.imencode(".jpg", salida, [cv2.IMWRITE_JPEG_QUALITY, p["jpeg_calidad"], *CROMA_JPEG])[1].tobytes(), p


def lentes(camaras):
    """{cámara: (lente de su modelo, manchas)} para las cámaras dadas."""
    return {c: (mc.modelo(c).lente, suciedad(c)) for c in camaras}


def cobertura(lente):
    """Modelo anterior: grados que ve a cada lado la imagen final, en horizontal y vertical."""
    from anotacion import FOV_H
    t = math.tan(math.radians(FOV_H) / 2)
    m = lente.w / 2
    borde = lente.mapas[0][lente.h // 2, -1] + 0.5
    arriba = lente.mapas[1][0, lente.w // 2] + 0.5
    return (math.degrees(math.atan((borde - m) / m * t)), math.degrees(math.atan((lente.h / 2 - arriba) / m * t)))
