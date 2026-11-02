"""Pruebas de la demostración, sin Unreal ni GPU. Usan dataset/motos_yolo y runs/puestos/detecciones_val.npz.

Uso: pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\test_demo.py [Clase] [-v]
"""
import json
import sys
import unittest
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "Scripts"))
sys.path.insert(0, str(RAIZ / "pipeline"))
import evaluar_puestos as ev  # noqa: E402
import puestos as pu  # noqa: E402

mapa = pu.mapa_puestos()
pesos = pu.cargar_pesos()


@lru_cache(maxsize=None)
def vistas():
    return tuple(pu.vistas_fijas(mapa).values())


@lru_cache(maxsize=None)
def escena_val():
    """Primera escena de validación: (imágenes, detecciones guardadas, grises), en orden A, B, C."""
    semilla = ev.escenas_de("val")[0]
    nombres = [f"e{semilla:05d}_{c}" for c in "ABC"]
    with np.load(ev.SALIDAS / "detecciones_val.npz") as datos:
        detecciones = [datos[n] for n in nombres]
    imagenes = [cv2.imread(str(ev.DATASET / "images" / "val" / f"{n}.jpg")) for n in nombres]
    return imagenes, detecciones, [cv2.cvtColor(i, cv2.COLOR_BGR2GRAY) for i in imagenes]


class PruebasLectura(unittest.TestCase):
    def test_leer_puestos_no_cambia(self):
        _, detecciones, grises = escena_val()
        prob, luz = pu.leer_puestos(vistas(), detecciones, grises, pesos)
        lista = pu.rasgos_camaras(vistas(), detecciones, grises)
        np.testing.assert_allclose(prob, pu.probabilidad(lista, pesos, mapa))
        np.testing.assert_allclose(luz, pu.luz_puestos(vistas(), grises))

    def test_votos_tienen_el_signo_de_la_lectura(self):
        _, detecciones, grises = escena_val()
        prob, _ = pu.leer_puestos(vistas(), detecciones, grises, pesos)
        lista = pu.rasgos_camaras(vistas(), detecciones, grises)
        k_ocupado, k_libre = int(np.argmax(prob)), int(np.argmin(prob))
        self.assertGreaterEqual(prob[k_ocupado], 0.9)
        self.assertLessEqual(prob[k_libre], 0.1)
        self.assertEqual(len(pu.votos(lista, pesos, k_ocupado)), 3)
        self.assertGreater(sum(pu.votos(lista, pesos, k_ocupado)), 0)
        self.assertLess(sum(pu.votos(lista, pesos, k_libre)), 0)


class PruebasCaptura(unittest.TestCase):
    def test_variar_camaras_igual_al_dataset(self):
        import capturar_dataset as cd
        poses = {c: ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0)) for c in "ABC"}
        var = cd.variar_camaras(3, "ABC", poses)
        for c in "ABC":
            meta = json.loads((RAIZ / "dataset" / "crudo" / "meta" / f"e00003_{c}.json").read_text(encoding="utf-8"))
            for clave in ("dpitch", "dyaw", "exposicion_ev"):
                self.assertEqual(var[c][clave], meta["variacion"][clave])


if __name__ == "__main__":
    unittest.main()
