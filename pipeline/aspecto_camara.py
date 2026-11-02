"""Aspecto de cámara de seguridad: lo que le hace una cámara real a la imagen limpia que sale de Unreal.

- Lente gran angular: distorsión de barril fija por cámara (Lente). Mueve las motos, así que anotacion.anotar calcula las
  cajas con la misma distorsión. Para no perder cobertura al recortar las esquinas, Unreal captura con FOV_H = 98° y
  con estos valores la imagen final conserva los ~90° de las cámaras (47° a cada lado).
- Sensor y procesado: viñeta, tono con negros levantados, saturación pobre, balance de blancos de cada cámara (más uno
  automático al amanecer y al atardecer), ruido de luminancia y de color (mucho más de noche, con la ganancia alta),
  definición efectiva menor que los 1280 x 720 y enfoque digital que deja halos en los bordes.
- Lente sucio: manchas tenues fijas por cámara, y gotas borrosas con la lluvia.
- Sobreimpresión: fecha, hora y nombre de la cámara, como en un grabador real.
- Compresión: una pasada fuerte (la del video) y el JPEG final.
Determinista con el rng de cada imagen; la distorsión, el balance y la suciedad son de la cámara, no de la escena.
"""
import math

import cv2
import numpy as np

from anotacion import ALTO, ANCHO

# (k1, k2) de la distorsión de barril. Radio en unidades de medio ancho de imagen.
LENTES = {"A": (-0.12, 0.015), "B": (-0.10, 0.012), "C": (-0.14, 0.018)}
BALANCE = {"A": (1.03, 1.0, 0.95), "B": (0.97, 1.0, 1.04), "C": (1.0, 1.02, 0.97)}    # ganancia B, G, R de cada cámara
R2_MAX = 4.0                    # la distorsión deja de crecer aquí (vértices muy fuera de cuadro)
SATURACION = dict(dia=(0.72, 0.92), transicion=(0.65, 0.88), noche=(0.6, 0.85))
BALANCE_AUTOMATICO = (0.5, 0.8)  # cuánto corrige la cámara el tono del crepúsculo (mundo gris: 1 = neutro del todo)
PEDESTAL = (0.015, 0.05)        # negros levantados
GAMMA = (0.92, 1.06)
VINETA = (0.12, 0.26)           # oscurecimiento en las esquinas
DESENFOQUE = (0.45, 1.0)        # sigma en px de la óptica
RUIDO = dict(dia=(1.2, 3.5), transicion=(2.5, 6.5), noche=(4.5, 9.0))   # niveles de 0 a 255
ESCALA_DEFINICION = (0.7, 0.95)                          # definición efectiva
ENFOQUE = (0.35, 0.9)           # fuerza del enfoque digital
JPEG_VIDEO = (32, 60)           # la pasada que imita la compresión de video
JPEG_FINAL = (78, 92)
GOTAS = (6, 30)                 # gotas en el lente con lluvia, de ligera a fuerte
TEXTO = (235, 235, 235)


class Lente:
    """Distorsión de barril. Con la escala s, una esquina de la imagen sin distorsión cae en la esquina de la final, así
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


def sobreimpresion(img, camara, clima, segundos):
    """Fecha, hora y nombre de la cámara. Texto claro con contorno, como en los grabadores."""
    numero = "ABC".index(camara) + 1
    for texto, pos in ((f"{clima['fecha']} {clima['hora']}:{segundos:02d}", (18, 30)), (f"CAM {numero:02d}", (ANCHO - 96, ALTO - 18))):
        cv2.putText(img, texto, pos, cv2.FONT_HERSHEY_SIMPLEX, 0.62, (20, 20, 20), 3, cv2.LINE_AA)
        cv2.putText(img, texto, pos, cv2.FONT_HERSHEY_SIMPLEX, 0.62, TEXTO, 1, cv2.LINE_AA)


def degradar(img, rng, camara, clima, lente, mancha):
    """Pasa la imagen limpia (BGR, ANCHO x ALTO) por la cámara. Devuelve (bytes JPEG, parámetros usados)."""
    franja = clima["franja"]
    p = {}
    x = lente.aplicar(img).astype(np.float32) / 255
    p["desenfoque_sigma"] = round(rng.uniform(*DESENFOQUE), 2)
    x = cv2.GaussianBlur(x, (0, 0), p["desenfoque_sigma"])
    if clima.get("intensidad_lluvia", 0) > 0:
        x, p["gotas"] = gotas(x, rng, clima["intensidad_lluvia"])
    # Balance, saturación y curva de tono del procesador de la cámara. Al amanecer y al atardecer la luz del cielo tiñe
    # todo de morado o naranja y el balance automático lo corrige en parte, mirando la escena (mundo gris).
    if franja == "transicion":
        p["balance_automatico"] = round(rng.uniform(*BALANCE_AUTOMATICO), 3)
        medias = x.reshape(-1, 3).mean(0)
        x = x * (medias.mean() / np.maximum(medias, 1e-3)) ** p["balance_automatico"]
    x = x * np.array(BALANCE[camara], np.float32)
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
    # Ruido del sensor: de color en manchas más grandes que un píxel.
    p["ruido_sigma"] = round(rng.uniform(*RUIDO[franja]), 2)
    azar = np.random.default_rng(rng.getrandbits(32))
    luz = azar.normal(0, p["ruido_sigma"] / 255, (ALTO, ANCHO, 1)).astype(np.float32)
    tinte = cv2.resize(azar.normal(0, 0.7 * p["ruido_sigma"] / 255, (ALTO // 2, ANCHO // 2, 3)).astype(np.float32), (ANCHO, ALTO))
    x = x + luz + tinte
    # Definición efectiva y enfoque digital.
    p["definicion"] = round(rng.uniform(*ESCALA_DEFINICION), 3)
    chica = cv2.resize(x, None, fx=p["definicion"], fy=p["definicion"], interpolation=cv2.INTER_AREA)
    x = cv2.resize(chica, (ANCHO, ALTO), interpolation=cv2.INTER_LINEAR)
    p["enfoque"] = round(rng.uniform(*ENFOQUE), 3)
    x = x + p["enfoque"] * (x - cv2.GaussianBlur(x, (0, 0), 1.3))
    salida = np.clip(x * 255, 0, 255).astype(np.uint8)
    sobreimpresion(salida, camara, clima, rng.randrange(60))
    # Compresión de video y JPEG final.
    p["calidad_video"] = rng.randint(*JPEG_VIDEO)
    salida = cv2.imdecode(cv2.imencode(".jpg", salida, [cv2.IMWRITE_JPEG_QUALITY, p["calidad_video"]])[1], cv2.IMREAD_COLOR)
    p["jpeg_calidad"] = rng.randint(*JPEG_FINAL)
    return cv2.imencode(".jpg", salida, [cv2.IMWRITE_JPEG_QUALITY, p["jpeg_calidad"]])[1].tobytes(), p


def lentes(camaras):
    """{cámara: (Lente, manchas)} para las cámaras dadas."""
    return {c: (Lente(*LENTES[c]), suciedad(c)) for c in camaras}


def cobertura(lente):
    """Grados que ve a cada lado la imagen final, en horizontal y vertical (para comprobar la cobertura)."""
    from anotacion import FOV_H
    t = math.tan(math.radians(FOV_H) / 2)
    m = lente.w / 2
    borde = lente.mapas[0][lente.h // 2, -1] + 0.5
    arriba = lente.mapas[1][0, lente.w // 2] + 0.5
    return (math.degrees(math.atan((borde - m) / m * t)), math.degrees(math.atan((lente.h / 2 - arriba) / m * t)))
