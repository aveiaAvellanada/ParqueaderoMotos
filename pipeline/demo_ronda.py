"""Una ronda de la demostración: aplica la escena en Unreal, captura las 3 cámaras por la misma ruta del dataset y lee
los puestos con YOLO y la etapa de puestos, sin tocar nada de lo entrenado.
"""
import sys
import time
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "Scripts"))
sys.path.insert(0, str(RAIZ / "pipeline"))
import aspecto_camara as aspecto  # noqa: E402
import puestos as pu  # noqa: E402
from capturar_dataset import ESPERA_ESCENA, capturar_imagenes, mover_visor, variar_camaras  # noqa: E402
from clima import aplicar_clima  # noqa: E402
from evaluar_puestos import CONF_GUARDADA, IMGSZ, MAX_DET, PESOS  # noqa: E402
from generar_hojas import poblar_hojas  # noqa: E402
from poblar_motos import poblar  # noqa: E402
from poblar_personas import poblar_personas  # noqa: E402
from unreal_mcp import rotacion_hacia  # noqa: E402

CARPETA = RAIZ / "runs" / "demo"
CAMARAS = ("A", "B", "C")
TIMEOUT_UNREAL = 120            # s: una llamada al editor no tarda tanto salvo que esté detenido
AVISO_PROCESADOR = "YOLO corre en el procesador: falta memoria de video"
INMERSIVO = True            # solo la vista: 0,32 puntos de diferencia con el dataset, con el FOV en 104 (visor 1920x980)
FOV_NORMAL = 102           # FOV del visor con el editor normal, como en el dataset               # lo decide la prueba de equivalencia (verificar_demo.py)
ORIGEN_GENERAL = (1320.0, -900.0, 1500.0)
CENTRO_LOTE = (1320.0, 2264.0, 0.0)


def vista_general():
    """Pose (ubicación, rotación) del visor con todo el lote a la vista."""
    return ORIGEN_GENERAL, rotacion_hacia(ORIGEN_GENERAL, CENTRO_LOTE)


def aplicar_escena(r, armado):
    """Deja en Unreal las motos, las personas, las hojas, la hora y el clima del armado."""
    poblar(r.u, armado["escena"], r.refs, r.catalogo)
    poblar_personas(r.u, armado["gente"], r.refs_gente)
    poblar_hojas(r.u, armado["hojas"], r.refs_capas)
    aplicar_clima(r.u, armado["clima"], r.pp, r.comp_lluvia, r.luces)


def capturar_escena(r, armado):
    """{cámara: imagen BGR}, tal como la vio el modelo: decodificada del JPEG de aspecto.degradar."""
    mover_visor(r.u, *r.poses[CAMARAS[-1]])     # en el dataset, la exposición se adaptaba desde la cámara C
    time.sleep(ESPERA_ESCENA)
    var = variar_camaras(armado["semilla"], CAMARAS, r.poses)
    crudas = capturar_imagenes(r.u, r.pp, armado["clima"], var)
    imagenes = {}
    for c in CAMARAS:
        lente, mancha = r.lentes[c]
        jpg, _ = aspecto.degradar(crudas[c], var[c]["rng"], c, armado["clima"], lente, mancha)
        imagenes[c] = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
    return imagenes


def detector_yolo(pesos=PESOS, modelo=None):
    """Función que recibe imágenes BGR y devuelve, por cada una, (N, 5): x0, y0, x1, y1 y confianza.

    Si falta memoria de video sigue en el procesador y lo deja dicho en su atributo aviso.
    """
    if modelo is None:
        from ultralytics import YOLO
        modelo = YOLO(str(pesos))
    opciones = dict(imgsz=IMGSZ, conf=CONF_GUARDADA, max_det=MAX_DET, verbose=False)

    def detectar(imagenes):
        try:
            resultados = modelo.predict(imagenes, **opciones)
        except RuntimeError as e:
            if "out of memory" not in str(e).lower() or detectar.aviso:
                raise
            import torch
            torch.cuda.empty_cache()
            opciones["device"] = "cpu"
            detectar.aviso = AVISO_PROCESADOR
            resultados = modelo.predict(imagenes, **opciones)
        return [np.column_stack([r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy()]) for r in resultados]

    detectar.aviso = None
    return detectar


class Lector:
    """YOLO y la etapa de puestos sobre una foto de cada cámara. Una ronda es una sola lectura: no usa Seguimiento."""

    def __init__(self, detector, camaras=CAMARAS):
        self.detector, self.camaras = detector, camaras
        self.mapa = pu.mapa_puestos()
        fijas = pu.vistas_fijas(self.mapa)
        self.vistas = [fijas[c] for c in camaras]
        self.pesos = pu.cargar_pesos()

    def leer(self, imagenes, avance=lambda paso: None):
        lista = [imagenes[c] for c in self.camaras]
        grises = [cv2.cvtColor(i, cv2.COLOR_BGR2GRAY) for i in lista]
        avance("yolo")
        detecciones = self.detector(lista)
        avance("puestos")
        rasgos = pu.rasgos_camaras(self.vistas, detecciones, grises)
        prob = pu.probabilidad(rasgos, self.pesos, self.mapa)
        luz = pu.luz_puestos(self.vistas, grises)
        return dict(prob=prob, luz=luz, estados=pu.clasificar(prob, luz), fuera=pu.motos_fuera(self.vistas, detecciones),
                    detecciones=detecciones, rasgos=rasgos, grises=grises)
