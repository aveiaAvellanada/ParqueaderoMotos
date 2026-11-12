"""Una Sesion sin Unreal ni GPU, para probar el panel: siempre lee la misma escena de validación con sus detecciones
guardadas. Lo que responde no tiene que ver con la escena pedida.

Las detecciones son las de runs/puestos si se hicieron con los pesos de YOLO de ahora; si no (mientras no haya modelo
nuevo y no se haya medido), las del dataset de 3 cámaras, del que usa A y C.
"""
import sys
import time
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "Scripts"))
sys.path.insert(0, str(RAIZ / "pipeline"))
import demo_escena as ds  # noqa: E402
import demo_ronda as dr  # noqa: E402
import evaluar_puestos as ev  # noqa: E402
from motos import modelos  # noqa: E402

PAUSA = 0.4                     # s por paso: se ve avanzar el panel
V1 = (RAIZ / "dataset" / "v1_3camaras" / "motos_yolo", ev.SALIDAS / "v1_3camaras" / "detecciones_val.npz")    # de antes del 2026-11-11
INESPERADO = "inesperado"       # valor de fallar_en que lanza un error cualquiera, en vez de SinUnreal


def datos_guardados():
    """(carpeta del dataset, detecciones de validación) con los que se lee sin GPU."""
    actuales = ev.SALIDAS / "detecciones_val.npz"
    if ev.PESOS.exists() and ev.detecciones_guardadas(actuales, ev.PESOS) is not None:
        return ev.DATASET, actuales
    return V1


@lru_cache(maxsize=1)
def _escena():
    """(Lector, imágenes) de la primera escena de validación."""
    dataset, cache = datos_guardados()
    semilla = ev.escenas_de("val", dataset)[0]
    nombres = {c: f"e{semilla:05d}_{c}" for c in dr.CAMARAS}
    with np.load(cache) as datos:
        detecciones = [datos[nombres[c]] for c in dr.CAMARAS]
    imagenes = {c: cv2.imread(str(dataset / "images" / "val" / f"{n}.jpg")) for c, n in nombres.items()}
    return dr.Lector(lambda lista: detecciones), imagenes


class SesionFalsa:
    """Misma interfaz de demo_ronda.Sesion. fallar_en es la operación que falla y operaciones lo que se le pidió."""

    def __init__(self, fallar_en=None, carpeta=dr.CARPETA / "falsa", pausa=PAUSA):
        self.fallar_en, self.carpeta, self.pausa = fallar_en, carpeta, pausa
        self.operaciones = []
        self.avance = lambda paso: None
        self.conectada = True
        self.cerrada = False        # Unreal se cerró sin que ninguna operación se enterara
        self.vista = "general"
        self.catalogo = modelos()

    def _operar(self, nombre):
        self.operaciones.append(nombre)
        if self.fallar_en == INESPERADO:
            raise RuntimeError("Falla de prueba")
        if self.fallar_en == nombre:
            self.conectada = False
        if not self.conectada:
            raise dr.SinUnreal("Unreal no está conectado")

    def _paso(self, nombre):
        self.avance(nombre)
        time.sleep(self.pausa)

    def conectar(self):
        self.conectada = True
        self._operar("conectar")

    def comprobar(self):
        self.conectada = self.conectada and not self.cerrada
        return self.conectada

    def aplicar(self, pedido):
        self._operar("aplicar")
        self._paso("escena")
        return ds.armar_plan(pedido, self.catalogo)

    def preguntar(self, pedido, puestos_elegidos=()):
        self._operar("preguntar")
        lector, imagenes = _escena()
        self._paso("escena")
        armado = ds.armar_plan(pedido, self.catalogo)
        self._paso("camaras")
        lectura = lector.leer(imagenes, self._paso)
        resultado = dr.armar_resultado(pedido, armado, lectura, lector.mapa, self.catalogo, lector.vistas, lector.pesos, puestos_elegidos)
        self._paso("listo")
        resultado["tiempos"] = {paso: self.pausa for paso in ("escena", "camaras", "yolo", "puestos")}
        resultado["avisos"].append("Sesión falsa: siempre lee la misma escena de validación")
        dr.guardar_ronda(self.carpeta, resultado, imagenes, lectura, lector.mapa, lector.vistas)
        return resultado

    def ir_a(self, vista):
        self._operar("ir_a")
        self._paso("escena")
        self.vista = vista

    def cerrar(self):
        self.operaciones.append("cerrar")
        self.conectada = False
