"""Pruebas de la demostración, sin Unreal ni GPU. Usan una escena de validación con sus detecciones guardadas
(sesion_falsa.datos_guardados: las de ahora si ya se midieron con el modelo de ahora; si no, las del dataset de 3
cámaras, del que se usan A y C) y la captura en curso de dataset/crudo.

Uso: pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\test_demo.py [Clase] [-v]
"""
import io
import json
import math
import socket
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from dataclasses import replace
from functools import lru_cache
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError, URLError

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "Scripts"))
sys.path.insert(0, str(RAIZ / "pipeline"))
import demo_escena as ds  # noqa: E402
import demo_ronda as dr  # noqa: E402
import evaluar_puestos as ev  # noqa: E402
import modelo_camara as mc  # noqa: E402
import panel_demo as pd  # noqa: E402
import puestos as pu  # noqa: E402
import ventanas_demo as vd  # noqa: E402
import verificar_demo as vf  # noqa: E402
from clima import plan_clima  # noqa: E402
from generar_hojas import capas_hojas  # noqa: E402
from motos import ACTORES_LIBRES, modelos, poligono_moto, separados  # noqa: E402
from personas import plan_completo  # noqa: E402
from sesion_falsa import SesionFalsa, datos_guardados  # noqa: E402

mapa = pu.mapa_puestos()
pesos = pu.cargar_pesos()
catalogo = modelos()


def dataset_del_plano_actual():
    """El dataset se capturó con el plano y las cámaras de ahora (364 puestos, cámaras reales; desde el 2026-11-11 su
    meta trae el lienzo). Las pruebas que reproducen mediciones hechas en él no valen con el dataset anterior."""
    dataset = datos_guardados()[0]
    meta = dataset / "meta" / f"e{ev.escenas_de('val', dataset)[0]:05d}_A.json"
    return meta.exists() and "lienzo" in json.loads(meta.read_text(encoding="utf-8"))["pose"]


@lru_cache(maxsize=None)
def vistas():
    return tuple(pu.vistas_fijas(mapa).values())


@lru_cache(maxsize=None)
def escena_val():
    """Primera escena de validación: (imágenes, detecciones guardadas, grises), en el orden de dr.CAMARAS."""
    dataset, cache = datos_guardados()
    semilla = ev.escenas_de("val", dataset)[0]
    nombres = [f"e{semilla:05d}_{c}" for c in dr.CAMARAS]
    with np.load(cache) as datos:
        detecciones = [datos[n] for n in nombres]
    imagenes = [cv2.imread(str(dataset / "images" / "val" / f"{n}.jpg")) for n in nombres]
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
        self.assertEqual(len(pu.votos(lista, pesos, k_ocupado)), len(dr.CAMARAS))
        self.assertGreater(sum(pu.votos(lista, pesos, k_ocupado)), 0)
        self.assertLess(sum(pu.votos(lista, pesos, k_libre)), 0)


    def test_clasificar_sin_camara(self):
        prob, luz = np.array([0.9, 0.1, 0.5, 0.1]), np.full(4, 50.0)
        visto = np.array([True, True, True, False])
        self.assertEqual(pu.clasificar(prob, luz, visto).tolist(), ["ocupado", "libre", "sin_confirmar", "sin_camara"])
        self.assertEqual(pu.clasificar(prob, luz).tolist()[-1], "libre")

    def test_las_camaras_del_lote(self):
        self.assertEqual(dr.CAMARAS, ("A", "C"))
        self.assertEqual(list(pu.vistas_fijas(mapa)), ["A", "C"])
        self.assertEqual(int(pu.vistos(vistas()).sum()), 278)      # los mismos 278 puestos que se ven en el lote real

    def test_ve_en_piso(self):
        # Una moto suelta cuenta como vista si alguna cámara ve ese punto: en el centro de los puestos coincide con cubre.
        # Vistas recién hechas: las de vistas() las alinean otras pruebas y cubren un poco distinto.
        nuevas = list(pu.vistas_fijas(mapa).values())
        centros = np.array([[(p["rect"][0] + p["rect"][2]) / 2, (p["rect"][1] + p["rect"][3]) / 2] for p in mapa])
        ve = np.any([v.ve_en_piso(centros) for v in nuevas], axis=0)
        np.testing.assert_array_equal(ve, pu.vistos(nuevas))
        for v in nuevas:                                            # justo debajo de su lente: fuera de su imagen
            self.assertFalse(v.ve_en_piso(v.ubicacion[:2])[0])      # (la C sí ve el pie del poste de la A)

    def test_detecciones_guardadas_de_otros_pesos(self):
        with tempfile.TemporaryDirectory() as d:
            pesos, cache = Path(d) / "best.pt", Path(d) / "det.npz"
            pesos.write_bytes(b"uno")
            np.savez_compressed(cache, _pesos=np.array(ev.huella_pesos(pesos)), e00001_A=np.zeros((0, 5)))
            self.assertEqual(list(ev.detecciones_guardadas(cache, pesos)), ["e00001_A"])
            pesos.write_bytes(b"otros")
            self.assertIsNone(ev.detecciones_guardadas(cache, pesos))
            np.savez_compressed(cache, e00001_A=np.zeros((0, 5)))      # sin huella: de antes del 2026-11-11
            self.assertIsNone(ev.detecciones_guardadas(cache, pesos))
            self.assertEqual(list(ev.detecciones_guardadas(cache)), ["e00001_A"])


class PruebasCaptura(unittest.TestCase):
    def test_variar_camaras_igual_al_dataset(self):
        import capturar_dataset as cd
        poses = {c: ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0)) for c in dr.CAMARAS}
        var = cd.variar_camaras(3, dr.CAMARAS, poses)
        for c in dr.CAMARAS:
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
        lectura = dr.Lector(detector=detector_guardado).leer(dict(zip(dr.CAMARAS, escena_val()[0])))
        self.assertEqual(lectura["estados"].shape, (len(mapa),))
        self.assertTrue(((lectura["prob"] >= 0) & (lectura["prob"] <= 1)).all())

    def test_lector_sin_ninguna_deteccion(self):
        lector = dr.Lector(detector=lambda ims: [np.zeros((0, 5)) for _ in ims])
        lectura = lector.leer(dict(zip(dr.CAMARAS, escena_val()[0])))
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

    def test_capturar_escena_empieza_en_la_ultima_camara(self):
        poses = {c: ((float(i), 0.0, 0.0), (0.0, 0.0, 0.0)) for i, c in enumerate(dr.CAMARAS)}
        r = mock.Mock(poses=poses, lentes=dr.aspecto.lentes(dr.CAMARAS))
        r.toma.grupos.return_value = [[c] for c in dr.CAMARAS]
        lienzos = {c: np.full((mc.modelo(c).alto, mc.modelo(c).ancho, 3), 90, np.uint8) for c in dr.CAMARAS}
        captura = lambda u, pp, clima, var, toma, supermuestreo=True: {c: lienzos[c] for c in var}  # noqa: E731
        with (mock.patch.object(dr, "capturar_imagenes", side_effect=captura) as capturar,
              mock.patch.object(dr.time, "sleep") as dormir):
            imagenes = dr.capturar_escena(r, dict(semilla=1001, clima=plan_clima(1001)))
        self.assertEqual(r.toma.mover.call_args_list[0].args, ("C", poses["C"]))
        dormir.assert_called_once_with(dr.ESPERA_ESCENA)
        self.assertEqual({c: i.shape for c, i in imagenes.items()}, {c: (720, 1280, 3) for c in dr.CAMARAS})
        # En inmersivo no hay consola: el supermuestreo lo deja puesto conectar y la captura no toca el porcentaje.
        self.assertTrue(all(c.kwargs.get("supermuestreo") is False for c in capturar.call_args_list))


def armar(**campos):
    return ds.armar_plan(ds.Pedido(semilla=1001, **campos), catalogo)


def poner(p, colocacion, lado=1):
    return {"tipo": "poner", "puesto": p, "colocacion": colocacion, "lado": lado}


def moto(a, ident):
    return next(m for m in a["escena"]["motos"] if m["id"] == ident)


def puesto(ident):
    return next(p for p in mapa if p["id"] == ident)


def en_pasillo(x, y):
    fuera_de_puestos = not any(p["rect"][0] <= x <= p["rect"][2] and p["rect"][1] <= y <= p["rect"][3] for p in mapa)
    return fuera_de_puestos and 0 <= x <= 2640 and 0 <= y <= 4528


class PruebasMotos(unittest.TestCase):
    def test_sin_cambios_es_el_plan_base(self):
        a = ds.armar_plan(ds.Pedido(semilla=1001), catalogo)
        self.assertEqual(a["escena"]["motos"], ds.armado_base(1001, catalogo=catalogo)["escena"]["motos"])
        self.assertEqual(a["manuales"], [])

    def test_colocaciones(self):
        p = puesto(124)
        c, s = math.cos(math.radians(p["yaw"])), math.sin(math.radians(p["yaw"]))
        m = ds.colocar(p, "sobre_linea", -1)
        self.assertAlmostEqual(-(m["x"] - p["cx"]) * s + (m["y"] - p["cy"]) * c, -40)
        self.assertEqual((m["estado"], m["desorden"]), ("mal_puesta", "sobre_linea"))
        m = ds.colocar(p, "afuera")
        self.assertAlmostEqual((m["x"] - p["cx"]) * c + (m["y"] - p["cy"]) * s, -75)
        self.assertAlmostEqual(ds.colocar(p, "torcida", -1)["yaw"], p["yaw"] - 22)
        m = ds.colocar(p, "bien")
        self.assertEqual(m["estado"], "puesto")
        self.assertNotIn("desorden", m)

    def test_reemplaza_la_moto_del_puesto(self):
        a = armar(ocupacion=1.0, cambios=[poner(124, "torcida")])
        self.assertEqual(sum(m["id"] == 124 for m in a["escena"]["motos"]), 1)
        self.assertEqual(moto(a, 124)["desorden"], "torcida")
        self.assertEqual(a["manuales"], [124])

    def test_choque_quita_la_vecina_y_avisa(self):
        a = armar(ocupacion=1.0, cambios=[poner(124, "sobre_linea", 1)])
        self.assertTrue(any("se quitó la moto del puesto" in t for t in a["avisos"]))
        m = moto(a, 124)
        nueva = poligono_moto(catalogo[m["modelo"]], m["x"], m["y"], m["yaw"], 2.5)
        for otra in a["escena"]["motos"]:
            if otra["id"] != 124:
                self.assertTrue(separados(nueva, poligono_moto(catalogo[otra["modelo"]], otra["x"], otra["y"], otra["yaw"], 2.5)))

    def test_bien_puesta_no_quita_vecinas_bien_puestas(self):
        base = armar(ocupacion=1.0)
        for p in mapa[::2]:
            a = armar(ocupacion=1.0, cambios=[poner(p["id"], "bien")])
            quitadas = {m["id"] for m in base["escena"]["motos"]} - {m["id"] for m in a["escena"]["motos"]}
            self.assertFalse([i for i in quitadas if moto(base, i)["estado"] == "puesto"], p["id"])

    def test_quitar(self):
        a = armar(ocupacion=1.0, cambios=[poner(124, "bien"), {"tipo": "quitar", "puesto": 124}])
        self.assertFalse(any(m["id"] == 124 for m in a["escena"]["motos"]))
        self.assertEqual(a["manuales"], [])

    def test_quitar_un_puesto_vacio_solo_avisa(self):
        a = armar(ocupacion=0.0, cambios=[{"tipo": "quitar", "puesto": 124}])
        self.assertTrue(any("vacío" in t for t in a["avisos"]))

    def test_ultima_palabra_sobre_un_puesto_gana(self):
        a = armar(ocupacion=0.0, cambios=[poner(124, "torcida"), poner(124, "bien")])
        self.assertEqual(moto(a, 124)["estado"], "puesto")
        self.assertEqual(a["manuales"], [124])

    def test_todos_los_puestos_admiten_una_moto_bien_puesta(self):
        a = armar(ocupacion=0.0, cambios=[poner(p["id"], "bien") for p in mapa])
        self.assertEqual(sorted(m["id"] for m in a["escena"]["motos"] if m["estado"] == "puesto"), [p["id"] for p in mapa])

    def test_personas_que_chocan_se_quitan(self):
        for semilla in range(1001, 1060):
            base = ds.armar_plan(ds.Pedido(semilla=semilla, ocupacion=0.2), catalogo)
            g = next((g for g in base["gente"] if g["moto"] is None and en_pasillo(g["x"], g["y"])), None)
            if g:
                break
        pedido = ds.Pedido(semilla=semilla, ocupacion=0.2, cambios=[{"tipo": "pasillo", "x": g["x"], "y": g["y"]}])
        a = ds.armar_plan(pedido, catalogo)
        self.assertNotIn(g["actor"], [h["actor"] for h in a["gente"]])
        lejos = [h for h in base["gente"] if math.dist((h["x"], h["y"]), (g["x"], g["y"])) > 300]
        self.assertTrue(all(h in a["gente"] for h in lejos))

    def test_persona_de_una_moto_quitada_se_va(self):
        for semilla in range(1001, 1060):
            base = ds.armar_plan(ds.Pedido(semilla=semilla, ocupacion=0.5), catalogo)
            g = next((g for g in base["gente"] if g["moto"] and moto(base, g["moto"])["estado"] == "puesto"), None)
            if g:
                break
        pedido = ds.Pedido(semilla=semilla, ocupacion=0.5, cambios=[{"tipo": "quitar", "puesto": g["moto"]}])
        self.assertNotIn(g["actor"], [h["actor"] for h in ds.armar_plan(pedido, catalogo)["gente"]])

    def test_pasillo_con_el_lote_lleno(self):
        a = armar(ocupacion=1.0, cambios=[{"tipo": "pasillo", "x": 900.0, "y": 356.0}])
        m = [m for m in a["escena"]["motos"] if m["estado"] == "pasillo" and m["id"] in a["manuales"]]
        self.assertEqual(len(m), 1)
        self.assertIn(m[0]["id"], ACTORES_LIBRES)
        self.assertEqual(len({m["id"] for m in a["escena"]["motos"]}), len(a["escena"]["motos"]))

    def test_pasillo_con_el_lote_vacio(self):
        a = armar(ocupacion=0.0, cambios=[{"tipo": "pasillo", "x": 1000.0, "y": 2264.0}])
        m = next(m for m in a["escena"]["motos"] if m["id"] in a["manuales"])
        self.assertEqual((m["estado"], m["yaw"]), ("pasillo", 0))

    def test_pasillo_dentro_de_un_puesto_se_rechaza(self):
        with self.assertRaisesRegex(ds.ErrorEscena, "dentro del puesto"):
            armar(cambios=[{"tipo": "pasillo", "x": puesto(124)["cx"], "y": puesto(124)["cy"]}])

    def test_pasillo_fuera_del_lote_se_rechaza(self):
        with self.assertRaisesRegex(ds.ErrorEscena, "fuera del lote"):
            armar(cambios=[{"tipo": "pasillo", "x": -50.0, "y": 356.0}])

    def test_es_determinista(self):
        self.assertEqual(armar(cambios=[poner(124, "torcida")]), armar(cambios=[poner(124, "torcida")]))

    def test_pedidos_invalidos(self):
        for pedido in (dict(hora="25:00"), dict(hora="8:30"), dict(hora="04:00"), dict(hora="23:00"), dict(hora="12:61"),
                       dict(clima="nieve"), dict(ocupacion=1.5), dict(ocupacion=-0.1), dict(ocupacion="mucho"),
                       dict(ocupacion=True), dict(fecha="ayer"),
                       dict(cambios=[poner(0, "bien")]), dict(cambios=[poner(len(mapa) + 1, "bien")]),
                       dict(cambios=[poner("abc", "bien")]), dict(cambios=[poner(True, "bien")]),
                       dict(cambios=[poner(5, "volando")]), dict(cambios=[poner(5, "torcida", 2)]),
                       dict(cambios=[{"tipo": "otra"}]), dict(cambios=["124"]),
                       dict(cambios=[{"tipo": "pasillo", "x": "a", "y": 1.0}])):
            with self.subTest(pedido), self.assertRaises(ds.ErrorEscena):
                ds.validar_pedido(ds.Pedido(semilla=1001, **pedido))

    def test_semillas_del_dataset_se_rechazan(self):
        with self.assertRaises(ds.ErrorEscena):
            ds.validar_pedido(ds.Pedido(semilla=1000))

    def test_pedidos_validos(self):
        for pedido in (dict(hora="05:30"), dict(hora="22:30"), dict(clima="lluvia_fuerte"), dict(ocupacion=0), dict(ocupacion=1.0),
                       dict(fecha="2026-11-02"), dict(cambios=[poner(1, "bien"), poner(len(mapa), "sobre_linea", -1)])):
            ds.validar_pedido(ds.Pedido(semilla=1001, **pedido))


class PruebasVerdad(unittest.TestCase):
    @unittest.skipUnless(dataset_del_plano_actual(), "el dataset es del plano anterior (340 puestos): hay que capturar "
                         "el nuevo, medir con evaluar_puestos.py y poner aquí sus cuentas")
    def test_reproduce_la_medicion_de_validacion(self):
        invadidos = propias = 0
        for s in ev.escenas_de("val"):
            escena, _ = plan_completo(s, catalogo=catalogo)
            invadidos += int((ds.verdad_puestos(escena, mapa, catalogo) == "invadido").sum())
            polys = [poligono_moto(catalogo[m["modelo"]], m["x"], m["y"], m["yaw"]) for m in escena["motos"]]
            propias += sum(not ds.cabe_referencia(puesto(m["id"]), polys) for m in escena["motos"]
                           if m["estado"] == "mal_puesta")
        # Las 201 escenas de validación del dataset de A y C (2026-11-12).
        self.assertEqual(invadidos, 260)
        self.assertEqual(propias, 1961)

    def test_lote_vacio_todo_libre(self):
        self.assertEqual(set(ds.verdad_puestos({"motos": []}, mapa, catalogo)), {"libre"})

    def test_calificar(self):
        for verdad, estado, esperado in (("ocupado", "ocupado", "acierto"), ("invadido", "ocupado", "acierto"),
                                         ("ocupado", "libre", "falla"), ("invadido", "libre", "falla"),
                                         ("libre", "libre", "acierto"), ("libre", "ocupado", "falla"),
                                         ("ocupado", "sin_confirmar", "duda"), ("libre", "sin_confirmar", "duda"),
                                         ("ocupado", "sin_camara", "sin_camara"), ("libre", "sin_camara", "sin_camara")):
            self.assertEqual(ds.calificar(verdad, estado), esperado)

    def test_pasillo_a_tres_metros(self):
        moto = dict(x=1000.0, y=1000.0)
        self.assertEqual(ds.calificar_pasillo(moto, [(1299.0, 1000.0)]), "acierto")
        self.assertEqual(ds.calificar_pasillo(moto, [(1301.0, 1000.0)]), "falla")
        self.assertEqual(ds.calificar_pasillo(moto, []), "falla")


@lru_cache(maxsize=None)
def lector_guardado():
    return dr.Lector(detector_guardado)


def lectura_val():
    lector = lector_guardado()
    imagenes = dict(zip(lector.camaras, escena_val()[0]))
    return imagenes, lector.leer(imagenes)


def resultado_de_prueba(cambios=(), elegidos=(), semilla=1001):
    """El resultado de un pedido, con las imágenes guardadas de validación: sirve para la forma, no para los aciertos."""
    pedido = ds.Pedido(semilla=semilla, cambios=list(cambios))
    armado = ds.armar_plan(pedido, catalogo)
    lector = lector_guardado()
    _, lectura = lectura_val()
    return dr.armar_resultado(pedido, armado, lectura, mapa, catalogo, lector.vistas, lector.pesos, elegidos)


def guardar_prueba(carpeta, **campos):
    r = resultado_de_prueba(**campos)
    imagenes, lectura = lectura_val()
    dr.guardar_ronda(carpeta, r, imagenes, lectura, mapa, lector_guardado().vistas)
    return r


class PruebasResultado(unittest.TestCase):
    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.carpeta = Path(temporal.name)

    def test_resultado_de_una_escena(self):
        r = resultado_de_prueba(cambios=[poner(124, "sobre_linea", 1)])
        c = r["conteo"]
        self.assertEqual(c["aciertos"] + c["fallas"] + c["dudas"] + c["sin_camara"], len(mapa))
        self.assertEqual(c["aciertos"] + c["fallas"] + c["dudas"], c["vistos"])
        self.assertEqual(len(r["puestos"]), len(mapa))
        self.assertEqual(r["respuestas"][0]["puesto"], 124)
        self.assertEqual(r["respuestas"][0]["verdad"], "ocupado")
        self.assertEqual(set(r["respuestas"][0]["camaras"]), set(dr.CAMARAS))
        json.dumps(r)       # todo debe poder guardarse en JSON

    def test_el_conteo_coincide_con_los_puestos(self):
        r = resultado_de_prueba()
        for clave, calificacion in (("aciertos", "acierto"), ("fallas", "falla"), ("dudas", "duda"), ("sin_camara", "sin_camara")):
            self.assertEqual(r["conteo"][clave], sum(p["calificacion"] == calificacion for p in r["puestos"]))

    def test_respuestas_sin_repetir_cambios_y_elegidos(self):
        r = resultado_de_prueba(cambios=[poner(124, "bien")], elegidos=(124, 30))
        self.assertEqual([a["puesto"] for a in r["respuestas"]], [124, 30])

    def test_el_puesto_elegido_va_primero(self):
        r = resultado_de_prueba(cambios=[poner(124, "bien"), poner(200, "bien")], elegidos=(200,))
        self.assertEqual([a["puesto"] for a in r["respuestas"]], [200, 124])

    def test_quitar_tambien_se_responde(self):
        r = resultado_de_prueba(cambios=[{"tipo": "quitar", "puesto": 124}])
        self.assertEqual(r["respuestas"][0]["puesto"], 124)
        self.assertNotEqual(r["respuestas"][0]["verdad"], "ocupado")

    def test_vecino_invadido(self):
        p = puesto(124)
        hacia = -round(math.sin(math.radians(p["yaw"])))          # "sobre_linea" con lado 1 corre la moto hacia ahí
        vecino = next(q for q in mapa if q["cx"] == p["cx"] + 100 * hacia and q["cy"] == p["cy"])["id"]
        cambios = [{"tipo": "quitar", "puesto": vecino}, poner(124, "sobre_linea", 1)]

        def invadido(semilla):      # solo una moto ancha deja al vecino sin lugar: depende del modelo que toque
            escena = ds.armar_plan(ds.Pedido(semilla=semilla, cambios=cambios), catalogo)["escena"]
            return ds.verdad_puestos(escena, [puesto(vecino)], catalogo)[0] == "invadido"

        r = resultado_de_prueba(cambios=cambios, semilla=next(s for s in range(1001, 1041) if invadido(s)))
        fila = next(v for v in r["vecinos"] if v["puesto"] == vecino)
        self.assertEqual(fila["verdad"], "invadido")
        self.assertNotIn("camaras", fila)
        vistos = [v for v in r["vecinos"] if v["estado"] != pu.SIN_CAMARA]      # la verdad del lote cuenta solo los vistos
        self.assertEqual(r["lote"]["verdad"]["invadidos"], len(vistos))

    def test_moto_en_el_pasillo(self):
        r = resultado_de_prueba(cambios=[{"tipo": "pasillo", "x": 1000, "y": 356}])
        self.assertEqual(len(r["pasillo"]), 1)
        self.assertEqual((r["pasillo"][0]["x_m"], r["pasillo"][0]["y_m"]), (10.0, 3.56))
        self.assertIn(r["pasillo"][0]["calificacion"], ("acierto", "falla"))

    def test_lote_sin_listas_y_con_verdad(self):
        r = resultado_de_prueba()
        self.assertNotIn("puestos", r["lote"])
        self.assertNotIn("fuera_de_puesto", r["lote"])
        verdad = r["lote"]["verdad"]
        self.assertEqual(verdad["libres"] + verdad["ocupados"] + verdad["invadidos"] + verdad["sin_camara"], len(mapa))
        self.assertEqual(verdad["sin_camara"], r["lote"]["sin_camara"])
        escena = ds.armado_base(1001, catalogo=catalogo)["escena"]
        vistos = {p["id"] for p in r["puestos"] if p["estado"] != pu.SIN_CAMARA}
        en_vistos = sum(m["estado"] in ds.EN_PUESTO and m["id"] in vistos for m in escena["motos"])
        self.assertEqual(verdad["motos"], en_vistos + verdad["fuera_de_puesto"])
        self.assertLess(verdad["motos"], len(escena["motos"]))         # con A y C, una parte del lote no se ve
        self.assertEqual(verdad["fuera_de_puesto"], verdad["motos"] - verdad["ocupados"])

    def test_puesto_sin_camara(self):
        sin_camara = next(p["id"] for p, v in zip(mapa, pu.vistos(lector_guardado().vistas)) if not v)
        r = resultado_de_prueba(cambios=[poner(sin_camara, "bien")])
        a = r["respuestas"][0]
        self.assertEqual((a["puesto"], a["estado"], a["calificacion"]), (sin_camara, pu.SIN_CAMARA, "sin_camara"))
        self.assertFalse(any(v["cubre"] for v in a["camaras"].values()))

    def test_dibujar_lectura_no_toca_la_imagen(self):
        imagenes, lectura = lectura_val()
        lector = lector_guardado()
        original = imagenes["A"].copy()
        visto = mapa[int(np.flatnonzero(lector.vistas[0].cubre)[0])]["id"]      # un puesto que ve la cámara A
        comun = pu.dibujar_vista(lector.vistas[0], original, lectura["estados"])
        salida = dr.dibujar_lectura(lector.vistas[0], original, lectura["estados"], lectura["detecciones"][0])
        resaltada = dr.dibujar_lectura(lector.vistas[0], original, lectura["estados"], lectura["detecciones"][0], {visto})
        np.testing.assert_array_equal(original, imagenes["A"])
        self.assertEqual(salida.shape, original.shape)
        self.assertTrue((salida != comun).any())
        self.assertTrue((salida != resaltada).any())

    def test_guardar_y_listar(self):
        r = guardar_prueba(self.carpeta)
        for nombre in [f"{c}{fin}.jpg" for c in dr.CAMARAS for fin in ("", "_lectura")] + ["mapa.png", "ronda.json"]:
            self.assertTrue((self.carpeta / r["id"] / nombre).exists(), nombre)
        self.assertFalse((self.carpeta / r["id"] / "B.jpg").exists())
        self.assertEqual(dr.listar_rondas(self.carpeta)[0]["id"], r["id"])
        self.assertEqual(dr.leer_ronda(self.carpeta, r["id"])["semilla"], r["semilla"])

    def test_historial_ignora_rondas_a_medias_o_danadas(self):
        r = guardar_prueba(self.carpeta)
        (self.carpeta / "20261102-120000_s1001").mkdir()         # sin ronda.json
        (self.carpeta / "20261102-120100_s1002").mkdir()
        (self.carpeta / "20261102-120100_s1002" / "ronda.json").write_text("{roto", encoding="utf-8")
        (self.carpeta / "regresion").mkdir()
        self.assertEqual([x["id"] for x in dr.listar_rondas(self.carpeta)], [r["id"]])

    def test_historial_mas_reciente_primero(self):
        for ident in ("20261102-120000_s1001", "20261102-130000_s1002"):
            (self.carpeta / ident).mkdir()
            (self.carpeta / ident / "ronda.json").write_text(json.dumps({"id": ident}), encoding="utf-8")
        self.assertEqual([x["id"] for x in dr.listar_rondas(self.carpeta)], ["20261102-130000_s1002", "20261102-120000_s1001"])

    def test_leer_ronda_que_no_existe_o_sale_de_la_carpeta(self):
        self.assertIsNone(dr.leer_ronda(self.carpeta, "20261102-120000_s1001"))
        self.assertIsNone(dr.leer_ronda(self.carpeta, "../../CLAUDE.md"))

    def test_historial_de_carpeta_que_no_existe(self):
        self.assertEqual(dr.listar_rondas(self.carpeta / "nada"), [])
        self.assertEqual(dr.siguiente_semilla(self.carpeta / "nada"), 1001)

    def test_siguiente_semilla(self):
        self.assertEqual(dr.siguiente_semilla(self.carpeta), 1001)
        (self.carpeta / "20261102-120000_s1004").mkdir()
        self.assertEqual(dr.siguiente_semilla(self.carpeta), 1005)


class PruebasSesion(unittest.TestCase):
    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.carpeta = Path(temporal.name)
        self.orden = []
        self.m = {}
        for dueno, nombres in ((dr, ("aplicar_escena", "capturar_escena", "preparar_visor", "cargar_recursos", "mover_visor",
                                     "restaurar_visor", "ajustar_fov", "marcadores_visibles")),
                               (dr.visor, ("inmersivo", "fijar_fov", "_poner_casilla", "porcentaje"))):
            for nombre in nombres:
                parche = mock.patch.object(dueno, nombre)
                self.m[nombre] = parche.start()
                self.addCleanup(parche.stop)
                self.m[nombre].side_effect = self._anotar(nombre)
        self.m["capturar_escena"].return_value = lectura_val()[0]
        self.m["capturar_escena"].side_effect = None
        poses = {c: ((float(i), 0.0, 0.0), (0.0, 0.0, 0.0)) for i, c in enumerate(dr.CAMARAS)}
        self.m["cargar_recursos"].side_effect = None
        self.m["cargar_recursos"].return_value = mock.Mock(catalogo=catalogo, poses=poses)
        self.fabrica = mock.Mock()
        self.fabrica.return_value.herramienta.return_value = dr.NIVEL
        self.s = dr.Sesion(lector=lector_guardado(), fabrica_unreal=self.fabrica, carpeta=self.carpeta)
        self.s.conectar()
        self.pedido = ds.Pedido(semilla=1001)

    def test_comprobar_sigue_conectada_con_el_puerto_abierto(self):
        with mock.patch.object(dr, "puerto_abierto", return_value=True):
            self.assertTrue(self.s.comprobar())
        self.assertTrue(self.s.conectada)

    def test_comprobar_nota_que_unreal_se_cerro(self):
        with mock.patch.object(dr, "puerto_abierto", return_value=False):
            self.assertFalse(self.s.comprobar())
        self.assertFalse(self.s.conectada)

    def test_puerto_abierto_mira_quien_escucha(self):
        with socket.create_server(("127.0.0.1", 0)) as escucha:
            url = f"http://127.0.0.1:{escucha.getsockname()[1]}/mcp"
            self.assertTrue(dr.puerto_abierto(url))
        self.assertFalse(dr.puerto_abierto(url, espera=0.2))

    def _anotar(self, nombre):
        def funcion(*args, **campos):
            self.orden.append((nombre, args[1]) if nombre in ("inmersivo", "porcentaje") else nombre)
            return mock.DEFAULT
        return funcion

    def test_conectar_sin_editor(self):
        self.fabrica.side_effect = URLError("conexión rechazada")
        s = dr.Sesion(lector=self.s.lector, fabrica_unreal=self.fabrica, carpeta=self.carpeta)
        with self.assertRaises(dr.SinUnreal) as e:
            s.conectar()
        self.assertEqual(str(e.exception), "Unreal no responde")
        self.assertFalse(s.conectada)

    def test_no_reaplica_si_el_pedido_no_cambio(self):
        self.s.aplicar(self.pedido)
        self.s.preguntar(self.pedido)
        self.assertEqual(self.m["aplicar_escena"].call_count, 1)

    def test_reaplica_si_el_pedido_cambio(self):
        self.s.aplicar(self.pedido)
        self.s.preguntar(replace(self.pedido, hora="20:30"))
        self.assertEqual(self.m["aplicar_escena"].call_count, 2)

    def test_reaplica_si_cambio_la_lista_de_cambios_del_mismo_pedido(self):
        pedido = ds.Pedido(semilla=1001, cambios=[])
        self.s.aplicar(pedido)
        pedido.cambios.append(poner(124, "bien"))
        self.s.preguntar(pedido)
        self.assertEqual(self.m["aplicar_escena"].call_count, 2)

    def test_preguntar_sin_aplicar_antes(self):
        r = self.s.preguntar(self.pedido)
        self.assertEqual(self.m["aplicar_escena"].call_count, 1)
        self.assertEqual(dr.listar_rondas(self.carpeta)[0]["id"], r["id"])

    def test_pedido_imposible_no_toca_unreal(self):
        with self.assertRaises(ds.ErrorEscena):
            self.s.aplicar(ds.Pedido(semilla=1))
        self.m["aplicar_escena"].assert_not_called()
        self.assertTrue(self.s.conectada)

    def test_avisa_los_pasos_y_guarda_los_tiempos(self):
        pasos = []
        self.s.avance = pasos.append
        r = self.s.preguntar(self.pedido)
        self.assertEqual(pasos, ["escena", "camaras", "yolo", "puestos", "listo"])
        self.assertEqual(set(r["tiempos"]), {"escena", "camaras", "yolo", "puestos"})

    def test_aviso_del_detector_llega_al_resultado(self):
        def detector(imagenes):
            return escena_val()[1]
        detector.aviso = dr.AVISO_PROCESADOR
        s = dr.Sesion(lector=dr.Lector(detector), fabrica_unreal=self.fabrica, carpeta=self.carpeta)
        s.conectar()
        self.assertIn(dr.AVISO_PROCESADOR, s.preguntar(self.pedido)["avisos"])

    def test_se_cae_unreal_y_vuelve(self):
        dr.visor._ref_consola["ref"] = "tb1"
        self.m["capturar_escena"].side_effect = URLError("refused")
        with self.assertRaises(dr.SinUnreal):
            self.s.preguntar(self.pedido)
        self.assertFalse(self.s.conectada)
        self.assertEqual(dr.visor._ref_consola, {})
        self.m["capturar_escena"].side_effect = None
        self.s.conectar()
        self.assertTrue(self.s.conectada)
        self.assertEqual(self.fabrica.call_count, 2)        # sesión MCP y recursos nuevos

    def test_tras_reconectar_vuelve_a_aplicar(self):
        self.s.aplicar(self.pedido)
        self.m["capturar_escena"].side_effect = URLError("refused")
        with self.assertRaises(dr.SinUnreal):
            self.s.preguntar(self.pedido)
        self.m["capturar_escena"].side_effect = None
        self.s.conectar()
        self.s.preguntar(self.pedido)
        self.assertEqual(self.m["aplicar_escena"].call_count, 2)

    def test_no_guarda_ronda_si_falla(self):
        self.m["capturar_escena"].side_effect = dr.ErrorUnreal("se cayó")
        with self.assertRaises(dr.SinUnreal):
            self.s.preguntar(self.pedido)
        self.assertEqual(dr.listar_rondas(self.carpeta), [])

    def test_sin_conectar(self):
        s = dr.Sesion(lector=lector_guardado(), fabrica_unreal=self.fabrica, carpeta=self.carpeta)
        self.assertFalse(s.conectada)
        for llamada in (lambda: s.aplicar(self.pedido), lambda: s.preguntar(self.pedido), lambda: s.ir_a("general")):
            with self.assertRaises(dr.SinUnreal):
                llamada()

    def test_conectar_sin_unreal(self):
        self.fabrica.return_value.herramienta.side_effect = URLError("refused")
        s = dr.Sesion(lector=lector_guardado(), fabrica_unreal=self.fabrica, carpeta=self.carpeta)
        with self.assertRaises(dr.SinUnreal):
            s.conectar()
        self.assertFalse(s.conectada)

    def test_conectar_con_otro_nivel(self):
        self.fabrica.return_value.herramienta.return_value = "/Game/Otro"
        s = dr.Sesion(lector=lector_guardado(), fabrica_unreal=self.fabrica, carpeta=self.carpeta)
        with self.assertRaises(dr.SinUnreal):
            s.conectar()
        self.m["preparar_visor"].reset_mock()
        self.assertFalse(s.conectada)

    def test_conectar_sale_de_inmersivo_antes_de_preparar_el_visor(self):
        # El supermuestreo va por la consola, que no se ve en inmersivo: se fija antes de entrar y queda toda la sesión.
        self.assertEqual(self.orden[:7], [("inmersivo", False), "marcadores_visibles", "preparar_visor",
                                          ("porcentaje", dr.SUPERMUESTREO), ("inmersivo", dr.INMERSIVO), "ajustar_fov",
                                          "mover_visor"])

    def test_cerrar_devuelve_el_editor(self):
        del self.orden[:]
        self.s.cerrar()
        self.assertEqual(self.orden, [("inmersivo", False), ("porcentaje", 100), "fijar_fov", "restaurar_visor",
                                      "_poner_casilla"])
        self.assertEqual(self.m["_poner_casilla"].call_args.args[1:], (2, "Visor en tiempo real", False))
        self.assertFalse(self.s.conectada)


    def _inmersivo_que_falla(self, veces):
        """inmersivo anota su llamada y lanza ErrorVisor las primeras `veces`, como cuando la interfaz tarda."""
        anotar, fallos = self._anotar("inmersivo"), [veces]

        def funcion(*args, **campos):
            anotar(*args, **campos)
            if fallos[0] > 0:
                fallos[0] -= 1
                raise dr.visor.ErrorVisor("No pude salir del modo inmersivo")
            return mock.DEFAULT
        self.m["inmersivo"].side_effect = funcion

    def test_cerrar_reintenta_si_la_interfaz_tarda(self):
        del self.orden[:]
        self._inmersivo_que_falla(1)
        with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            self.s.cerrar()
        self.assertEqual(self.orden, [("inmersivo", False), ("inmersivo", False), ("porcentaje", 100), "fijar_fov",
                                      "restaurar_visor", "_poner_casilla"])
        self.assertEqual(err.getvalue(), "")
        self.assertFalse(self.s.conectada)

    def test_cerrar_avisa_si_no_puede_devolver_el_editor(self):
        del self.orden[:]
        self._inmersivo_que_falla(2)
        with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            self.s.cerrar()
        self.assertIn("no pude dejar el editor como estaba", err.getvalue())
        self.assertEqual(self.orden, [("inmersivo", False), ("inmersivo", False)])
        self.assertFalse(self.s.conectada)

    def test_cerrar_sin_unreal_no_falla(self):
        self.m["restaurar_visor"].side_effect = URLError("refused")
        with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            self.s.cerrar()
        self.assertIn("URLError", err.getvalue())
        self.assertEqual(self.m["restaurar_visor"].call_count, 1)      # sin Unreal no se reintenta
        self.assertFalse(self.s.conectada)
        self.s.cerrar()

    def test_vuelve_a_la_ultima_vista(self):
        self.s.ir_a("puesto:124")
        pose = self.m["mover_visor"].call_args
        self.m["mover_visor"].reset_mock()
        self.s.preguntar(self.pedido)
        self.assertEqual(self.m["mover_visor"].call_args, pose)

    def test_vistas(self):
        self.s.ir_a("general")
        self.assertEqual(self.m["mover_visor"].call_args.args[1:], dr.vista_general())
        self.s.ir_a("C")
        self.assertEqual(self.m["mover_visor"].call_args.args[1:], self.s.r.poses["C"])
        self.s.ir_a("puesto:124")
        origen, rotacion = self.m["mover_visor"].call_args.args[1:]
        p = puesto(124)
        c, s = math.cos(math.radians(p["yaw"])), math.sin(math.radians(p["yaw"]))
        np.testing.assert_allclose(origen, (p["cx"] - 600.0 * c, p["cy"] - 600.0 * s, 260.0), atol=1e-6)
        self.assertLess(rotacion[0], 0)

    def test_vista_invalida(self):
        for vista in ("puesto:999", "B", "D", "puesto:", "", None):
            with self.assertRaises(ds.ErrorEscena):
                self.s.ir_a(vista)



class PruebasPanel(unittest.TestCase):
    def setUp(self):
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.carpeta = Path(temporal.name)
        self.sesion = SesionFalsa(carpeta=self.carpeta, pausa=0.01)
        self.tamanos = []
        self.panel = pd.Panel(self.sesion, self.carpeta, ventana=self.tamanos.append)
        self.servidor = pd.crear_servidor(self.panel, 0)
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()
        self.addCleanup(self.servidor.server_close)
        self.addCleanup(self.servidor.shutdown)
        self.base = f"http://127.0.0.1:{self.servidor.server_address[1]}"

    def pedir(self, ruta, cuerpo=None):
        """(código, cuerpo en bytes) de un GET, o de un POST si hay cuerpo."""
        datos = None if cuerpo is None else cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo).encode()
        try:
            with urllib.request.urlopen(urllib.request.Request(self.base + ruta, data=datos), timeout=20) as r:
                return r.status, r.read()
        except HTTPError as e:
            return e.code, e.read()

    def get(self, ruta):
        return json.loads(self.pedir(ruta)[1])

    def post(self, ruta, cuerpo=b"{}"):
        codigo, datos = self.pedir(ruta, cuerpo)
        return codigo, json.loads(datos)

    def esperar_libre(self):
        for _ in range(1000):
            if not self.get("/api/estado")["ocupado"]:
                return
            time.sleep(0.01)
        self.fail("La operación no terminó")

    def ronda(self, puestos=()):
        self.assertEqual(self.post("/api/preguntar", {"puestos": list(puestos)})[0], 202)
        self.esperar_libre()
        return self.get("/api/estado")["ultima_ronda"]

    def test_solo_escucha_en_este_equipo(self):
        self.assertEqual(self.servidor.server_address[0], "127.0.0.1")

    def test_estado_inicial(self):
        e = self.get("/api/estado")
        self.assertEqual(len(e["verdad"]), len(mapa))
        self.assertEqual(e["pedido"]["semilla"], 1001)
        self.assertEqual(e["opciones"]["hora_min"], "05:30")
        self.assertEqual(e["opciones"]["hora_max"], "22:30")
        self.assertEqual(len(e["opciones"]["climas"]), 5)
        self.assertEqual(e["unreal"], "listo")
        self.assertFalse(e["ocupado"])
        self.assertIsNone(e["ultima_ronda"])

    def test_semilla_inicial_sigue_a_las_guardadas(self):
        (self.carpeta / "20261102-120000_s1004").mkdir()
        self.assertEqual(pd.Panel(self.sesion, self.carpeta).estado()["pedido"]["semilla"], 1005)

    def test_entradas_invalidas(self):
        for ruta, cuerpo in (("/api/escena", {"hora": "25:00"}), ("/api/escena", {"ocupacion": 1.5}),
                             ("/api/escena", {"clima": ["lluvia"]}), ("/api/escena", {"clima": "nieve"}),
                             ("/api/moto", {"tipo": "poner", "puesto": 0, "colocacion": "bien"}),
                             ("/api/moto", {"tipo": "poner", "puesto": len(mapa) + 1, "colocacion": "bien"}),
                             ("/api/moto", {"tipo": "poner", "puesto": "abc", "colocacion": "bien"}),
                             ("/api/moto", {"tipo": "poner", "puesto": [1], "colocacion": "bien"}),
                             ("/api/moto", {"tipo": "poner", "puesto": 124, "colocacion": ["bien"]}),
                             ("/api/moto", {"tipo": "volar"}), ("/api/moto", [1]), ("/api/moto", b"{roto"),
                             ("/api/vista", {"vista": "puesto:999"}), ("/api/vista", {"vista": ["A"]}), ("/api/vista", {}),
                             ("/api/preguntar", {"puestos": [999]}), ("/api/preguntar", {"puestos": "124"}),
                             ("/api/ventana", {"tamano": "gigante"})):
            with self.subTest(ruta=ruta, cuerpo=cuerpo):
                codigo, datos = self.post(ruta, cuerpo)
                self.assertEqual(codigo, 400)
                self.assertTrue(datos["error"])
        self.assertEqual(self.sesion.operaciones, [])       # nada llegó a Unreal
        self.assertEqual(self.tamanos, [])

    def test_ruta_que_no_existe(self):
        self.assertEqual(self.pedir("/api/nada")[0], 404)
        self.assertEqual(self.pedir("/api/nada", {})[0], 404)

    def test_moto_que_no_cabe_no_cambia_el_pedido(self):
        with mock.patch.object(ds, "armar_plan", side_effect=ds.ErrorEscena("Esa moto no cabe en el puesto 124")):
            codigo, datos = self.post("/api/moto", {"tipo": "poner", "puesto": 124, "colocacion": "bien"})
        self.assertEqual((codigo, datos["error"]), (400, "Esa moto no cabe en el puesto 124"))
        self.assertEqual(self.get("/api/estado")["pedido"]["cambios"], [])

    def test_doble_clic_en_preguntar(self):
        self.sesion.pausa = 0.1
        self.assertEqual(self.post("/api/preguntar", {"puestos": [124]})[0], 202)
        codigo, datos = self.post("/api/preguntar", {"puestos": [124]})
        self.assertEqual(codigo, 409)
        self.assertTrue(datos["error"])
        self.esperar_libre()
        self.assertEqual(self.sesion.operaciones.count("preguntar"), 1)

    def test_otra_operacion_durante_una_ronda(self):
        self.sesion.pausa = 0.1
        self.post("/api/preguntar", {"puestos": []})
        for ruta, cuerpo in (("/api/escena", {"nueva": True}), ("/api/vista", {"vista": "A"}), ("/api/terminar", {}),
                             ("/api/moto", {"tipo": "poner", "puesto": 124, "colocacion": "bien"})):
            self.assertEqual(self.post(ruta, cuerpo)[0], 409, ruta)
        self.assertEqual(self.get("/api/estado")["pedido"]["cambios"], [])
        self.esperar_libre()

    def test_muestra_el_paso_en_curso(self):
        self.sesion.pausa = 0.1
        self.post("/api/preguntar", {"puestos": []})
        pasos, operaciones = set(), set()
        while True:
            e = self.get("/api/estado")
            if not e["ocupado"]:
                break
            pasos.add(e["paso"])
            operaciones.add(e["operacion"])
        self.assertLessEqual({"camaras", "yolo", "puestos"}, pasos)
        self.assertEqual(operaciones, {"preguntar"})
        self.assertIsNone(e["operacion"])

    def test_pregunta_deja_la_ronda_en_el_historial(self):
        ident = self.ronda([124])
        self.assertEqual(self.get("/api/rondas")[0]["id"], ident)
        self.assertEqual(self.get(f"/api/rondas/{ident}")["respuestas"][0]["puesto"], 124)
        self.assertEqual(self.pedir("/api/rondas/20261102-120000_s1")[0], 404)

    def test_nueva_escena_y_ocupacion_borran_lo_manual(self):
        self.post("/api/moto", {"tipo": "poner", "puesto": 124, "colocacion": "bien"})
        self.esperar_libre()
        _, r = self.post("/api/escena", {"ocupacion": 0.5})
        self.esperar_libre()
        self.assertTrue(r["avisos"])
        self.assertEqual(self.get("/api/estado")["manuales"], [])

    def test_hora_conserva_lo_manual(self):
        self.post("/api/moto", {"tipo": "poner", "puesto": 124, "colocacion": "bien"})
        self.esperar_libre()
        self.post("/api/escena", {"hora": "20:30", "clima": "lluvia_ligera"})
        self.esperar_libre()
        e = self.get("/api/estado")
        self.assertEqual(e["manuales"], [124])
        self.assertEqual((e["clima"]["hora"], e["clima"]["clima"]), ("20:30", "lluvia_ligera"))

    def test_moto_en_el_pasillo_no_cuenta_como_puesto(self):
        self.post("/api/moto", {"tipo": "pasillo", "x": 1000, "y": 356})
        self.esperar_libre()
        e = self.get("/api/estado")
        self.assertEqual(e["manuales"], [])
        self.assertEqual([(m["x"], m["y"]) for m in e["motos_pasillo"] if m["manual"]], [(1000.0, 356.0)])

    def test_nueva_escena_siempre_cambia_de_semilla(self):
        self.post("/api/escena", {"nueva": True})
        self.esperar_libre()
        self.post("/api/escena", {"nueva": True})     # sin haber preguntado
        self.esperar_libre()
        self.assertEqual(self.get("/api/estado")["pedido"]["semilla"], 1003)

    def test_vista(self):
        self.assertEqual(self.post("/api/vista", {"vista": "puesto:124"})[0], 202)
        self.esperar_libre()
        self.assertEqual(self.sesion.vista, "puesto:124")

    def test_mapa(self):
        m = self.get("/api/mapa")
        self.assertEqual(m["lote"], [2640, 4528])
        self.assertEqual(len(m["puestos"]), len(mapa))
        self.assertEqual(set(m["puestos"][0]), {"id", "rect", "cx", "cy", "yaw", "modulo", "camaras"})
        self.assertEqual(m["camaras"], list(dr.CAMARAS))
        self.assertEqual(sum(p["camaras"] == 0 for p in m["puestos"]), int((~pu.vistos(pu.vistas_fijas(mapa).values())).sum()))
        # Calibración fija: las de vistas() pueden haber quedado alineadas por otras pruebas.
        una = sum(v.cubre.astype(int) for v in pu.vistas_fijas(mapa).values()) == 1
        self.assertEqual(sum(p["camaras"] == 1 for p in m["puestos"]), int(una.sum()))

    def test_ventana(self):
        self.assertEqual(self.post("/api/ventana", {"tamano": "resultado"})[0], 200)
        self.assertEqual(self.tamanos, ["resultado"])

    def test_ventana_sin_ventana(self):
        self.assertIsNone(pd.Panel(self.sesion, self.carpeta).cambiar_ventana({"tamano": "mapa"}))

    def test_unreal_cae(self):
        self.sesion.fallar_en = "preguntar"
        self.post("/api/preguntar", {"puestos": []})
        self.esperar_libre()
        e = self.get("/api/estado")
        self.assertEqual(e["unreal"], "sin_conexion")
        self.assertIn("no terminó", e["error"])
        self.assertIsNone(e["ultima_ronda"])
        self.assertEqual(self.get("/api/rondas"), [])

    def test_error_inesperado_libera_el_panel(self):
        self.sesion.fallar_en = "inesperado"
        with mock.patch.object(pd.traceback, "print_exc"):
            self.post("/api/preguntar", {"puestos": []})
            self.esperar_libre()
        self.assertTrue(self.get("/api/estado")["error"])
        self.sesion.fallar_en = None
        self.assertTrue(self.ronda())
        self.assertIsNone(self.get("/api/estado")["error"])

    def test_no_sirve_archivos_fuera_de_la_ronda(self):
        ident = self.ronda()
        self.assertEqual(self.pedir(f"/rondas/{ident}/A_lectura.jpg")[0], 200)
        self.assertEqual(self.pedir(f"/rondas/{ident}/mapa.png")[0], 200)
        self.assertEqual(self.pedir(f"/rondas/{ident}/../../../CLAUDE.md")[0], 404)
        self.assertEqual(self.pedir(f"/rondas/{ident}/ronda.json")[0], 404)
        self.assertEqual(self.pedir("/rondas/..%2F..%2F/A.jpg")[0], 404)

    def test_terminar(self):
        self.assertEqual(self.post("/api/terminar")[0], 200)
        for _ in range(200):
            if "cerrar" in self.sesion.operaciones:
                break
            time.sleep(0.01)
        self.assertIn("cerrar", self.sesion.operaciones)

    def test_no_reconecta_al_terminar(self):
        self.post("/api/terminar")
        self.esperar(lambda: not self.panel.candado.locked())       # el servidor ya no contesta
        self.panel.conectar()
        self.assertNotIn("conectar", self.sesion.operaciones)

    def test_conectar_deja_la_escena_del_plan(self):
        self.sesion.conectada = False
        self.panel.conectar()
        self.assertEqual(self.sesion.operaciones, ["conectar", "aplicar"])
        e = self.get("/api/estado")
        self.assertEqual((e["unreal"], e["mensaje"], e["ocupado"]), ("listo", None, False))

    def test_conectar_falla_y_dice_por_que(self):
        self.sesion.fallar_en = "conectar"
        self.panel.conectar()
        e = self.get("/api/estado")
        self.assertEqual((e["unreal"], e["mensaje"], e["ocupado"]), ("sin_conexion", "Unreal no está conectado", False))

    def test_conectar_tarde_avisa_restaurar_paquetes(self):
        self.sesion.fallar_en = "conectar"
        self.panel.conectar(limite=0)
        self.assertIn("Restaurar paquetes", self.get("/api/estado")["mensaje"])

    def test_conectar_cuenta_lo_que_tardo_el_intento(self):
        """Unreal detenido por un cuadro: el primer intento tarda el timeout, y ese mismo fallo debe traer el aviso."""
        self.sesion.fallar_en = "conectar"
        fallar = self.sesion.conectar

        def lento():
            time.sleep(0.1)
            fallar()

        self.sesion.conectar = lento
        self.panel.conectar(limite=time.monotonic() + 0.05)
        self.assertIn("Restaurar paquetes", self.panel.mensaje)

    def test_conectar_no_borra_el_error_de_la_ronda(self):
        self.sesion.fallar_en = "preguntar"
        self.post("/api/preguntar", {"puestos": []})
        self.esperar_libre()
        error = self.get("/api/estado")["error"]
        self.assertIn("La ronda no terminó", error)
        self.sesion.fallar_en = None
        self.panel.conectar()
        e = self.get("/api/estado")
        self.assertEqual((e["unreal"], e["error"]), ("listo", error))

    def test_conectar_no_corre_junto_a_otra_operacion(self):
        self.assertTrue(self.panel.candado.acquire(blocking=False))
        self.addCleanup(self.panel.candado.release)
        self.sesion.conectada = False
        self.panel.conectar()
        self.assertEqual(self.sesion.operaciones, [])

    def mantener(self, **campos):
        detener = threading.Event()
        hilo = threading.Thread(target=pd.mantener_conexion, args=(self.panel, detener), kwargs=dict(cada=0.01, **campos), daemon=True)
        hilo.start()
        self.addCleanup(hilo.join, 5)
        self.addCleanup(detener.set)

    def esperar(self, condicion):
        limite = time.monotonic() + 5
        while not condicion() and time.monotonic() < limite:
            time.sleep(0.01)
        self.assertTrue(condicion())

    def test_mantener_conexion_reintenta_hasta_conectar(self):
        self.sesion.conectada = False
        self.sesion.fallar_en = "conectar"
        self.mantener()
        self.esperar(lambda: self.sesion.operaciones.count("conectar") >= 2)
        self.sesion.fallar_en = None
        self.esperar(lambda: "aplicar" in self.sesion.operaciones)
        self.esperar(lambda: not self.panel.candado.locked())
        self.assertEqual(self.get("/api/estado")["unreal"], "listo")

    def test_mantener_conexion_vuelve_si_se_cae_unreal(self):
        self.mantener()
        self.sesion.conectada = False
        self.esperar(lambda: self.sesion.operaciones.count("conectar") == 1 and self.sesion.conectada)

    def test_mantener_conexion_avisa_cuando_tarda(self):
        self.sesion.conectada = False
        self.sesion.fallar_en = "conectar"
        self.mantener(espera=0)
        self.esperar(lambda: "Restaurar paquetes" in (self.panel.mensaje or ""))

    def test_mantener_conexion_nota_que_unreal_se_cerro_en_reposo(self):
        self.sesion.cerrada = True
        self.sesion.fallar_en = "conectar"
        self.mantener()
        self.esperar(lambda: self.get("/api/estado")["unreal"] == "sin_conexion")
        self.sesion.cerrada, self.sesion.fallar_en = False, None
        self.esperar(lambda: self.get("/api/estado")["unreal"] == "listo")
        self.assertIn("aplicar", self.sesion.operaciones)

    def test_comprobar_espera_a_la_operacion_en_curso(self):
        self.sesion.cerrada = True
        with self.panel.candado:
            self.panel.comprobar()
        self.assertTrue(self.sesion.conectada)

    def test_no_admite_otro_servidor_en_el_mismo_puerto(self):
        with self.assertRaises(OSError):
            pd.crear_servidor(self.panel, self.servidor.server_address[1])

    def test_el_puerto_se_puede_reabrir_al_terminar(self):
        otro = pd.crear_servidor(self.panel, 0)
        puerto = otro.server_address[1]
        threading.Thread(target=otro.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{puerto}"
        self.get("/api/estado")
        otro.shutdown()
        otro.server_close()
        pd.crear_servidor(self.panel, puerto).server_close()


class PruebasVentanas(unittest.TestCase):
    def test_tamanos(self):
        t = vd.tamanos(1536, 864)
        self.assertLessEqual(t["preparacion"][2], 1536 * 0.42)
        self.assertEqual(t["preparacion"][0] + t["preparacion"][2], 1536)       # pegado a la derecha
        self.assertGreater(t["resultado"][2], 1536 * 0.9)
        self.assertLess(t["mapa"][2], t["preparacion"][2])
        for x, y, w, h in t.values():
            self.assertLessEqual(y + h, 864)

    def colocar(self, hwnd):
        with (mock.patch.object(vd, "buscar_ventana", return_value=hwnd), mock.patch.object(vd, "area_de_trabajo", return_value=(1536, 864)),
              mock.patch.object(vd, "fijar_encima") as fijar):
            vd.colocador()("preparacion")
        return fijar

    def test_colocador_usa_el_tamano_pedido(self):
        self.colocar(7).assert_called_once_with(7, *vd.tamanos(1536, 864)["preparacion"])

    def test_colocador_sin_ventana_no_hace_nada(self):
        self.colocar(0).assert_not_called()

    def vigilar(self, ventanas, minimizada):
        """(user32 falso, kernel32 falso, llamadas a al_frente) tras una vuelta por cada ventana hallada."""
        detener = mock.Mock()
        detener.is_set.side_effect = [False] * len(ventanas) + [True]
        with (mock.patch.object(vd, "user32") as user32, mock.patch.object(vd, "kernel32") as kernel32,
              mock.patch.object(vd, "al_frente") as frente, mock.patch.object(vd, "buscar_ventana", side_effect=ventanas)):
            user32.IsIconic.side_effect = minimizada
            vd.vigilar_editor(detener)
        return user32, kernel32, frente

    def test_vigilar_restaura_el_editor_minimizado(self):
        user32, kernel32, _ = self.vigilar([7, 7], [False, True])
        user32.ShowWindow.assert_called_once()
        self.assertEqual([c.args[0] for c in kernel32.SetThreadExecutionState.call_args_list], [vd.DESPIERTO, vd.NORMAL])

    def test_vigilar_trae_el_editor_una_sola_vez_cuando_aparece(self):
        self.vigilar([0, 7, 7], [False, False])[2].assert_called_once_with(7)


class PruebasVerificacion(unittest.TestCase):
    def test_validacion_igual_no_cuenta_el_tiempo(self):
        base = dict(acierto=96.3, segundos_por_lectura=0.285)
        self.assertTrue(vf.validacion_igual(base, dict(acierto=96.3, segundos_por_lectura=0.314)))

    def test_validacion_igual_nota_un_cambio_en_las_metricas(self):
        base = dict(acierto=96.3, segundos_por_lectura=0.285)
        self.assertFalse(vf.validacion_igual(base, dict(acierto=96.2, segundos_por_lectura=0.285)))


if __name__ == "__main__":
    unittest.main()
