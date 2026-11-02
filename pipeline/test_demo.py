"""Pruebas de la demostración, sin Unreal ni GPU. Usan dataset/motos_yolo y runs/puestos/detecciones_val.npz.

Uso: pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\test_demo.py [Clase] [-v]
"""
import json
import sys
import unittest
from functools import lru_cache
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "Scripts"))
sys.path.insert(0, str(RAIZ / "pipeline"))
import demo_escena as ds  # noqa: E402
import demo_ronda as dr  # noqa: E402
import evaluar_puestos as ev  # noqa: E402
import puestos as pu  # noqa: E402
from clima import plan_clima  # noqa: E402
from generar_hojas import capas_hojas  # noqa: E402
from motos import modelos  # noqa: E402
from personas import plan_completo  # noqa: E402

mapa = pu.mapa_puestos()
pesos = pu.cargar_pesos()
catalogo = modelos()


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


def detector_guardado(imagenes):
    return escena_val()[1]


class Cajas:
    """Lo que entrega Ultralytics: un tensor con .cpu().numpy()."""

    def __init__(self, arreglo):
        self.arreglo = arreglo

    def cpu(self):
        return self

    def numpy(self):
        return self.arreglo


class ModeloSinMemoria:
    """Sin memoria de video: predict solo funciona en el procesador."""

    def __init__(self, error="CUDA out of memory"):
        self.error, self.dispositivos = error, []

    def predict(self, imagenes, device=None, **opciones):
        self.dispositivos.append(device)
        if device != "cpu":
            raise RuntimeError(self.error)
        cajas = type("Boxes", (), dict(xyxy=Cajas(np.zeros((1, 4))), conf=Cajas(np.ones(1))))
        return [type("Resultado", (), dict(boxes=cajas)) for _ in imagenes]


class PruebasRuta(unittest.TestCase):
    def test_armado_base_igual_al_dataset(self):
        a = ds.armado_base(3, catalogo=catalogo)
        escena, gente = plan_completo(3, catalogo=catalogo)
        self.assertEqual(a["escena"], escena)
        self.assertEqual(a["gente"], gente)
        self.assertEqual(a["clima"], plan_clima(3))
        self.assertEqual(a["hojas"], capas_hojas(3))

    def test_hora_no_cambia_las_motos(self):
        a, b = ds.armado_base(1001, hora="08:00", catalogo=catalogo), ds.armado_base(1001, hora="20:30", catalogo=catalogo)
        self.assertEqual(a["escena"]["motos"], b["escena"]["motos"])
        self.assertEqual((a["clima"]["hora"], b["clima"]["hora"]), ("08:00", "20:30"))

    def test_lector_con_escena_de_validacion(self):
        lectura = dr.Lector(detector=detector_guardado).leer(dict(zip("ABC", escena_val()[0])))
        self.assertEqual(lectura["estados"].shape, (340,))
        self.assertTrue(((lectura["prob"] >= 0) & (lectura["prob"] <= 1)).all())

    def test_lector_sin_ninguna_deteccion(self):
        lector = dr.Lector(detector=lambda ims: [np.zeros((0, 5)) for _ in ims])
        lectura = lector.leer(dict(zip("ABC", escena_val()[0])))
        self.assertEqual(lectura["fuera"], [])
        self.assertNotIn("ocupado", set(lectura["estados"].tolist()))

    def test_sin_memoria_pasa_al_procesador(self):
        modelo = ModeloSinMemoria()
        detectar = dr.detector_yolo(modelo=modelo)
        self.assertIsNone(detectar.aviso)
        salida = detectar([np.zeros((720, 1280, 3), np.uint8)])
        self.assertEqual(salida[0].shape, (1, 5))
        self.assertEqual(modelo.dispositivos, [None, "cpu"])
        self.assertIn("procesador", detectar.aviso)
        detectar([np.zeros((720, 1280, 3), np.uint8)])
        self.assertEqual(modelo.dispositivos, [None, "cpu", "cpu"])         # ya no reintenta en la GPU

    def test_otro_error_de_yolo_no_se_esconde(self):
        detectar = dr.detector_yolo(modelo=ModeloSinMemoria("otra cosa"))
        with self.assertRaisesRegex(RuntimeError, "otra cosa"):
            detectar([np.zeros((720, 1280, 3), np.uint8)])

    def test_capturar_escena_empieza_en_la_camara_c(self):
        poses = {c: ((float(i), 0.0, 0.0), (0.0, 0.0, 0.0)) for i, c in enumerate("ABC")}
        r = mock.Mock(poses=poses, lentes=dr.aspecto.lentes("ABC"))
        crudas = {c: np.full((720, 1280, 3), 90, np.uint8) for c in "ABC"}
        with (mock.patch.object(dr, "mover_visor") as mover, mock.patch.object(dr, "capturar_imagenes", return_value=crudas),
              mock.patch.object(dr.time, "sleep") as dormir):
            imagenes = dr.capturar_escena(r, dict(semilla=1001, clima=plan_clima(1001)))
        self.assertEqual(mover.call_args_list[0].args[1:], poses["C"])
        dormir.assert_called_once_with(dr.ESPERA_ESCENA)
        self.assertEqual(imagenes["B"].shape, (720, 1280, 3))


if __name__ == "__main__":
    unittest.main()
