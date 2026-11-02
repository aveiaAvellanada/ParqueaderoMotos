"""Una ronda de la demostración: aplica la escena en Unreal, captura las 3 cámaras por la misma ruta del dataset y lee
los puestos con YOLO y la etapa de puestos, sin tocar nada de lo entrenado.
"""
import json
import re
import sys
import time
from collections import Counter
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "Scripts"))
sys.path.insert(0, str(RAIZ / "pipeline"))
import aspecto_camara as aspecto  # noqa: E402
import demo_escena as ds  # noqa: E402
import puestos as pu  # noqa: E402
from capturar_dataset import ESPERA_ESCENA, capturar_imagenes, mover_visor, variar_camaras  # noqa: E402
from clima import aplicar_clima  # noqa: E402
from evaluar_puestos import CONF_GUARDADA, IMGSZ, MAX_DET, PESOS  # noqa: E402
from generar_hojas import poblar_hojas  # noqa: E402
from poblar_motos import poblar  # noqa: E402
from poblar_personas import poblar_personas  # noqa: E402
from unreal_mcp import rotacion_hacia  # noqa: E402
from vigilar_puestos import guardar_atomico  # noqa: E402

CARPETA = RAIZ / "runs" / "demo"
CAMARAS = ("A", "B", "C")
TIMEOUT_UNREAL = 120            # s: una llamada al editor no tarda tanto salvo que esté detenido
AVISO_PROCESADOR = "YOLO corre en el procesador: falta memoria de video"
INMERSIVO = True            # solo la vista: 0,32 puntos de diferencia con el dataset, con el FOV en 104 (visor 1920x980)
FOV_NORMAL = 102            # FOV del visor con el editor normal, como en el dataset
ORIGEN_GENERAL = (1320.0, -900.0, 1500.0)
CENTRO_LOTE = (1320.0, 2264.0, 0.0)
CONF_CAJA = 0.25            # las cajas de YOLO con menos confianza casi no pesan y ensucian la imagen
COLOR_CAJA, COLOR_ELEGIDO = (255, 255, 255), (255, 0, 255)
PATRON_RONDA = r"\d{8}-\d{6}_s(\d+)"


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


def armar_resultado(pedido, armado, lectura, mapa, catalogo, vistas, pesos, puestos_elegidos=()):
    """Lo que muestra el panel de una ronda y se guarda en el historial. Solo tipos de Python: va a JSON."""
    motos = armado["escena"]["motos"]
    verdad = ds.verdad_puestos(armado["escena"], mapa, catalogo)
    filas = [dict(puesto=p["id"], estado=str(e), prob=round(float(q), 3), verdad=str(v), calificacion=ds.calificar(str(v), str(e)))
             for p, e, q, v in zip(mapa, lectura["estados"], lectura["prob"], verdad)]
    indice = {p["id"]: k for k, p in enumerate(mapa)}
    respuestas = []
    for ident in dict.fromkeys([c["puesto"] for c in pedido.cambios if "puesto" in c] + list(puestos_elegidos)):
        k = indice[ident]
        votos = pu.votos(lectura["rasgos"], pesos, k)
        respuestas.append(dict(filas[k], camaras={v.nombre: dict(cubre=bool(v.cubre[k]), voto=round(voto, 2))
                                                  for v, voto in zip(vistas, votos)}))
    manuales = armado.get("manuales", ())
    pasillo = [dict(x_m=round(m["x"] / 100, 2), y_m=round(m["y"] / 100, 2), calificacion=ds.calificar_pasillo(m, lectura["fuera"]))
               for m in motos if m["id"] in manuales and m["estado"] == "pasillo"]
    informe = pu.informe(mapa, lectura["estados"], lectura["prob"], lectura["fuera"])
    fuera = informe.pop("fuera_de_puesto")
    informe.pop("puestos")
    informe["verdad"] = dict(libres=int((verdad == "libre").sum()), ocupados=int((verdad == "ocupado").sum()),
                             invadidos=int((verdad == "invadido").sum()), motos=len(motos),
                             fuera_de_puesto=sum(m["estado"] not in ds.EN_PUESTO for m in motos))
    calificaciones = Counter(f["calificacion"] for f in filas)
    return dict(id=f"{datetime.now():%Y%m%d-%H%M%S}_s{pedido.semilla}", semilla=pedido.semilla, pedido=asdict(pedido),
                clima={k: armado["clima"][k] for k in ("hora", "clima", "franja")}, avisos=list(armado["avisos"]),
                respuestas=respuestas, vecinos=[f for f in filas if f["verdad"] == "invadido"], pasillo=pasillo, lote=informe,
                puestos=[{"id" if k == "puesto" else k: v for k, v in f.items()} for f in filas], fuera_de_puesto=fuera,
                conteo=dict(aciertos=calificaciones["acierto"], fallas=calificaciones["falla"], dudas=calificaciones["duda"]),
                tiempos={})


def _contorno(vista, puesto):
    x0, y0, x1, y1 = puesto["rect"]
    uv, _ = vista._a_imagen(np.array([[x0, y0, 0.0], [x1, y0, 0.0], [x1, y1, 0.0], [x0, y1, 0.0]]))
    return uv.round().astype(np.int32)


def dibujar_lectura(vista, imagen, estados, detecciones, elegidos=()):
    """dibujar_vista con las cajas de YOLO y los puestos elegidos resaltados."""
    salida = pu.dibujar_vista(vista, imagen, estados)
    for x0, y0, x1, y1, _ in detecciones[detecciones[:, 4] >= CONF_CAJA]:
        cv2.rectangle(salida, (round(x0), round(y0)), (round(x1), round(y1)), COLOR_CAJA, 1, cv2.LINE_AA)
    for p, cubre in zip(vista.puestos, vista.cubre):
        if cubre and p["id"] in elegidos:
            cv2.polylines(salida, [_contorno(vista, p)], True, COLOR_ELEGIDO, 3, cv2.LINE_AA)
    return salida


def guardar_ronda(carpeta, resultado, imagenes, lectura, mapa, vistas):
    """Guarda las imágenes y, de último, ronda.json: una ronda sin ese archivo no entra al historial."""
    salida = Path(carpeta) / resultado["id"]
    salida.mkdir(parents=True, exist_ok=True)
    elegidos = {r["puesto"] for r in resultado["respuestas"]}
    for vista, det in zip(vistas, lectura["detecciones"]):
        imagen = imagenes[vista.nombre]
        cv2.imwrite(str(salida / f"{vista.nombre}.jpg"), imagen)
        cv2.imwrite(str(salida / f"{vista.nombre}_lectura.jpg"), dibujar_lectura(vista, imagen, lectura["estados"], det, elegidos))
    cv2.imwrite(str(salida / "mapa.png"), pu.dibujar_mapa(mapa, lectura["estados"], lectura["fuera"]))
    texto = json.dumps(resultado, ensure_ascii=False, indent=1)
    guardar_atomico(salida / "ronda.json", lambda ruta: ruta.write_text(texto, encoding="utf-8"))
    return salida


def leer_ronda(carpeta, ident):
    """La ronda guardada con ese id, o None si no existe, no está completa o el id no es de una ronda."""
    if not re.fullmatch(PATRON_RONDA, str(ident)):
        return None
    try:
        ronda = json.loads((Path(carpeta) / ident / "ronda.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return ronda if isinstance(ronda, dict) and ronda.get("id") == ident else None


def listar_rondas(carpeta):
    """Las rondas completas, las más recientes primero."""
    carpeta = Path(carpeta)
    if not carpeta.is_dir():
        return []
    rondas = (leer_ronda(carpeta, d.name) for d in sorted(carpeta.iterdir(), key=lambda d: d.name, reverse=True))
    return [r for r in rondas if r]


def siguiente_semilla(carpeta):
    """La semilla que sigue a la mayor ya usada: mira el nombre de las carpetas, así cuentan también las rondas a medias."""
    carpeta = Path(carpeta)
    nombres = [d.name for d in carpeta.iterdir()] if carpeta.is_dir() else []
    usadas = [int(m[1]) for m in map(lambda n: re.fullmatch(PATRON_RONDA, n), nombres) if m]
    return max([ds.SEMILLA_INICIAL - 1, *usadas]) + 1
