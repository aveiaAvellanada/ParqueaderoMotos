"""Modelo de cámara común al simulador y a las cámaras reales (desde el 2026-11-11).

Cada cámara es una cámara de agujero (anotacion.Camara: pose de Unreal y FOV horizontal) con el centro óptico corrido
(cx, cy) píxeles del centro de la imagen y distorsión radial k1, k2 alrededor de él. Es el modelo que
calibrar_reales.py ajusta en las cámaras reales. Las cámaras A y C del simulador son las reales 1 y 3
(camaras_reales.json: pose, FOV y lente); la B, que todavía no existe en el lote real, usa la óptica de la cámara 1 con
el centro óptico en el medio.

Tres imágenes:
- final: ANCHO x ALTO, la que se guarda y la que ve YOLO (con distorsión).
- lienzo: la imagen ideal (sin distorsión) justa para armar la final. Sus píxeles son los de la final sin distorsión,
  corridos por un origen (ox, oy); Camara proyecta directo en el lienzo. Las máscaras de anotación están en el lienzo.
- visor: lo que captura Unreal. Para no desperdiciar resolución, la toma se gira un ángulo fijo por cámara para que el
  centro del visor apunte al centro del lienzo (el centro óptico de las cámaras reales está lejos del centro de la
  imagen), y el lienzo se saca del visor con la homografía de ese giro.
"""
import json
import math
from pathlib import Path

import cv2
import numpy as np

from anotacion import ALTO, ANCHO, Camara

AQUI = Path(__file__).resolve().parent
CAMARAS_REALES = AQUI / "camaras_reales.json"
R2_MAX = 3.0                    # la distorsión deja de crecer aquí (puntos muy fuera de cuadro)
MARGEN_LIENZO = 2               # píxeles de más alrededor de lo que necesita la imagen final
MARGEN_FOV = 0.5                # grados de más en el FOV del visor
ASPECTO_VISOR = 1523 / 808      # el visor del editor maximizado en este equipo (el giro de la toma se optimiza para él)
CAMARA_B = "cam1"               # óptica de la cámara del simulador que no existe en el lote real


class Lente:
    """Distorsión radial alrededor del centro óptico, entre el lienzo (ideal) y la imagen final.

    Coordenadas continuas: el píxel i ocupa [i, i + 1) y su centro es i + 0,5 (como anotacion.Camara)."""

    def __init__(self, k1, k2, cx, cy, fov_h, ancho=ANCHO, alto=ALTO):
        self.k1, self.k2, self.fov_h = k1, k2, fov_h
        self.w, self.h = ancho, alto
        self.c = np.array([ancho / 2 + cx, alto / 2 + cy])
        self.f = (ancho / 2) / math.tan(math.radians(fov_h) / 2)
        ix, iy = self._ideal()
        self.ox = math.floor(min(ix.min(), 0.0)) - MARGEN_LIENZO
        self.oy = math.floor(min(iy.min(), 0.0)) - MARGEN_LIENZO
        self.lienzo = (math.ceil(max(ix.max(), ancho)) + MARGEN_LIENZO - self.ox,
                       math.ceil(max(iy.max(), alto)) + MARGEN_LIENZO - self.oy)
        self.centro_lienzo = self.c - (self.ox, self.oy)
        self.mapas = (np.float32(ix - self.ox - 0.5), np.float32(iy - self.oy - 0.5))   # final -> lienzo, para remap

    def _g(self, r2):
        r2 = np.minimum(r2, R2_MAX)
        return 1.0 + self.k1 * r2 + self.k2 * r2 * r2

    def _ideal(self):
        """Para cada píxel de la imagen final, su punto en la imagen ideal (iteración de punto fijo)."""
        xx, yy = np.meshgrid(np.arange(self.w) + 0.5, np.arange(self.h) + 0.5)
        dx, dy = (xx - self.c[0]) / self.f, (yy - self.c[1]) / self.f
        rd = np.maximum(np.hypot(dx, dy), 1e-9)
        ru = rd.copy()
        for _ in range(20):
            ru = rd / self._g(ru * ru)
        k = ru / rd
        return self.c[0] + dx * k * self.f, self.c[1] + dy * k * self.f

    def distorsionar(self, uv):
        """Píxeles del lienzo (N, 2) a píxeles de la imagen final."""
        d = (np.asarray(uv, dtype=np.float64) + (self.ox, self.oy) - self.c) / self.f
        return self.c + d * self.f * self._g((d * d).sum(1))[:, None]

    def aplicar(self, img, interpolacion=cv2.INTER_LINEAR):
        """Imagen del lienzo -> imagen final."""
        return cv2.remap(img, self.mapas[0], self.mapas[1], interpolacion, borderMode=cv2.BORDER_REPLICATE)


def rotador(adelante, derecha, arriba):
    """(pitch, yaw, roll) de Unreal con esos ejes (la inversa de anotacion.Camara)."""
    pitch = math.degrees(math.asin(max(-1.0, min(1.0, adelante[2]))))
    yaw = math.degrees(math.atan2(adelante[1], adelante[0]))
    roll = math.degrees(math.atan2(-derecha[2], arriba[2]))
    return pitch, yaw, roll


class ModeloCamara:
    """Óptica de una cámara (FOV, lente, centro óptico) y cómo capturarla con el visor de Unreal."""

    def __init__(self, nombre, fov_h, k1, k2, cx, cy):
        self.nombre, self.fov_h = nombre, fov_h
        self.lente = Lente(k1, k2, cx, cy, fov_h)
        self.ancho, self.alto = self.lente.lienzo
        # Giro de la toma (filas: ejes adelante, derecha, arriba de la toma en ejes de la cámara): el que deja el lienzo
        # dentro del visor con el menor FOV, buscado de grueso a fino.
        L = self.lente
        bordes = np.arange(0, 1.0001, 1 / 64)
        self._borde = np.concatenate([np.stack([bordes * self.ancho, np.zeros_like(bordes)], 1),
                                      np.stack([bordes * self.ancho, np.full_like(bordes, self.alto)], 1),
                                      np.stack([np.zeros_like(bordes), bordes * self.alto], 1),
                                      np.stack([np.full_like(bordes, self.ancho), bordes * self.alto], 1)])
        mejor = (0.0, 0.0)
        for paso in (2.0, 0.5, 0.1):
            mejor = min(((mejor[0] + i * paso, mejor[1] + j * paso) for i in range(-8, 9) for j in range(-8, 9)),
                        key=lambda g: self._fov_con(self._matriz_giro(*g), ASPECTO_VISOR))
        self.giro_grados = mejor
        self.giro = self._matriz_giro(*mejor)
        self._mapas_visor = {}

    @staticmethod
    def _matriz_giro(yaw, pitch):
        y, p = math.radians(yaw), math.radians(pitch)
        a = np.array([math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)])
        d = np.array([-math.sin(y), math.cos(y), 0.0])
        return np.stack([a, d, np.cross(a, d)])

    def _fov_con(self, giro, aspecto):
        L = self.lente
        u, v = self._borde[:, 0], self._borde[:, 1]
        r = np.stack([np.ones_like(u), (u - L.centro_lienzo[0]) / L.f, -(v - L.centro_lienzo[1]) / L.f], -1) @ giro.T
        if (r[:, 0] <= 0.05).any():
            return 1e9
        t = max(np.abs(r[:, 1] / r[:, 0]).max(), np.abs(r[:, 2] / r[:, 0]).max() * aspecto)
        return math.degrees(2 * math.atan(t))

    def camara(self, ubicacion, rotacion):
        """anotacion.Camara que proyecta en el lienzo."""
        return Camara(ubicacion, rotacion, ancho=self.ancho, alto=self.alto, f=self.lente.f, centro=self.lente.centro_lienzo)

    def pose_captura(self, ubicacion, rotacion):
        """(ubicación, rotación) de la toma del visor para la cámara en esa pose."""
        cam = Camara(ubicacion, rotacion)
        ejes = self.giro @ np.stack([cam.adelante, cam.derecha, cam.arriba])
        return tuple(ubicacion), rotador(*ejes)

    def _rayos(self, u, v):
        """Rayos (en ejes de la toma) de los puntos (u, v) del lienzo: (adelante, derecha, arriba)."""
        L = self.lente
        r = np.stack([np.ones_like(u), (u - L.centro_lienzo[0]) / L.f, -(v - L.centro_lienzo[1]) / L.f], -1)
        return r @ self.giro.T

    def fov_visor(self, ancho_visor, alto_visor):
        """FOV horizontal mínimo del visor (más MARGEN_FOV) para que la toma cubra el lienzo."""
        return self._fov_con(self.giro, ancho_visor / alto_visor) + MARGEN_FOV

    def a_lienzo(self, captura, fov_visor, interpolacion=cv2.INTER_LINEAR):
        """Captura del visor (tomada con pose_captura y FOV fov_visor) -> lienzo. Falla si el visor no alcanza."""
        h, w = captura.shape[:2]
        clave = (w, h, round(float(fov_visor), 4))
        if clave not in self._mapas_visor:
            if fov_visor < self.fov_visor(w, h) - MARGEN_FOV - 1e-6:
                raise ValueError(f"El visor ({w}x{h}, FOV {fov_visor}) no cubre la cámara {self.nombre}: "
                                 f"hace falta FOV {self.fov_visor(w, h):.1f}")
            fv = (w / 2) / math.tan(math.radians(fov_visor) / 2)
            uu, vv = np.meshgrid(np.arange(self.ancho) + 0.5, np.arange(self.alto) + 0.5)
            r = self._rayos(uu, vv)
            self._mapas_visor[clave] = (np.float32(w / 2 + fv * r[..., 1] / r[..., 0] - 0.5),
                                        np.float32(h / 2 - fv * r[..., 2] / r[..., 0] - 0.5))
        mx, my = self._mapas_visor[clave]
        return cv2.remap(captura, mx, my, interpolacion, borderMode=cv2.BORDER_REPLICATE)

    def a_final(self, lienzo, interpolacion=cv2.INTER_LINEAR):
        return self.lente.aplicar(lienzo, interpolacion)


def calibraciones_reales():
    return {k: v for k, v in json.loads(CAMARAS_REALES.read_text(encoding="utf-8")).items() if not k.startswith("_")}


def de_calibracion(nombre, c, centrada=False):
    return ModeloCamara(nombre, c["fov_h"], c["k1"], c["k2"], 0.0 if centrada else c["cx"], 0.0 if centrada else c["cy"])


_modelos = {}


def modelo(nombre):
    """Modelo de una cámara del simulador (A, B, C) o real (cam1, cam3). Crearlo cuesta: se guarda."""
    if nombre not in _modelos:
        reales = calibraciones_reales()
        if nombre in reales:
            _modelos[nombre] = de_calibracion(nombre, reales[nombre])
        elif nombre == "B":
            _modelos[nombre] = de_calibracion(nombre, reales[CAMARA_B], centrada=True)
        else:
            real = next(k for k, v in reales.items() if v.get("parecida") == nombre)
            _modelos[nombre] = de_calibracion(nombre, reales[real])
    return _modelos[nombre]


def pose_real(nombre):
    """Pose calibrada (ubicación, rotación) de la cámara real que corresponde a una del simulador, o None."""
    for k, v in calibraciones_reales().items():
        if v.get("parecida") == nombre or k == nombre:
            return tuple(v["ubicacion"]), tuple(v["rotacion"])
    return None
