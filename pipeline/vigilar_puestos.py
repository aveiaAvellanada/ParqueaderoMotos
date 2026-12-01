"""Vigila el parqueadero simulado con una fuente de video por cámara: cuántos puestos hay libres y dónde, en todo momento.

Uso: pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\vigilar_puestos.py <video A> <video C> [--cada 2]
         [--salida runs/puestos/vivo] [--max-lecturas N] [--camaras A C]

Cada fuente es un archivo de video o una dirección de cámara (rtsp://...), en el orden de --camaras (desde el
2026-11-11, A y C; los puestos que no ve ninguna quedan sin cámara). Para las cámaras reales está vigilar_reales.py. Cada
--cada segundos toma un cuadro de cada una, detecta las motos y actualiza el estado. En <salida> deja estado.json (el
informe de ese instante: conteos y, por puesto, zona, coordenadas en metros y estado) y mapa.png. Para usar otras
cámaras hay que calibrarlas (calibrar_reales.py) y darles su modelo (modelo_camara.py) y su pose (CAMARAS).

Un archivo se lee a su propio ritmo (el tiempo sale de sus cuadros); una cámara en vivo, con el reloj.
"""
import argparse
import json
import sys
import threading
import time
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "pipeline"))
import puestos as pu  # noqa: E402
from anotacion import ALTO, ANCHO  # noqa: E402
from evaluar_puestos import CONF_GUARDADA, IMGSZ, MAX_DET, PESOS  # noqa: E402


def guardar_atomico(ruta, escribir):
    """Escribe en un temporal y lo renombra, para que quien lea el archivo nunca lo encuentre a medias."""
    temporal = ruta.with_name(f"tmp_{ruta.name}")
    escribir(temporal)
    temporal.replace(ruta)


class Fuente:
    def __init__(self, direccion):
        self.captura = cv2.VideoCapture(direccion)
        if not self.captura.isOpened():
            raise SystemExit(f"No se pudo abrir la fuente {direccion}")
        self.fps = self.captura.get(cv2.CAP_PROP_FPS) or 0.0
        self.es_archivo = Path(direccion).exists()
        if not self.es_archivo:
            _, self.ultimo = self.captura.read()
            threading.Thread(target=self._leer, daemon=True).start()

    def _leer(self):
        """Lee sin parar: si no, los cuadros de la cámara se acumulan y la lectura va cada vez más atrasada."""
        while self.ultimo is not None:
            _, self.ultimo = self.captura.read()

    def cuadro(self, t):
        """El cuadro del segundo t de un archivo, o el más reciente de una cámara. None si se acabó."""
        if self.es_archivo:
            self.captura.set(cv2.CAP_PROP_POS_FRAMES, round(t * self.fps))
            _, imagen = self.captura.read()
        else:
            imagen = self.ultimo
        return None if imagen is None else cv2.resize(imagen, (ANCHO, ALTO))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("fuentes", nargs="+", help="video o dirección de cada cámara, en el orden de --camaras")
    parser.add_argument("--camaras", nargs="+", default=list(pu.CAMARAS_LOTE))
    parser.add_argument("--cada", type=float, default=2.0, help="segundos entre lecturas")
    parser.add_argument("--salida", type=Path, default=RAIZ / "runs" / "puestos" / "vivo")
    parser.add_argument("--pesos", type=Path, default=PESOS, help="pesos de YOLO")
    parser.add_argument("--max-lecturas", type=int, default=0, help="0 = hasta que se acabe el video o se detenga")
    args = parser.parse_args()
    if len(args.fuentes) != len(args.camaras):
        parser.error(f"hacen falta {len(args.camaras)} fuentes, una por cámara ({' '.join(args.camaras)})")
    from ultralytics import YOLO

    args.salida.mkdir(parents=True, exist_ok=True)
    mapa = pu.mapa_puestos()
    vistas = list(pu.vistas_fijas(mapa, args.camaras).values())
    pesos = pu.cargar_pesos()
    modelo = YOLO(str(args.pesos))
    fuentes = [Fuente(f) for f in args.fuentes]
    seguimiento = pu.Seguimiento()
    archivos = all(f.es_archivo for f in fuentes)
    inicio = time.monotonic()
    t, lecturas = 0.0, 0
    while not args.max_lecturas or lecturas < args.max_lecturas:
        if not archivos:
            t = time.monotonic() - inicio
        imagenes = [f.cuadro(t) for f in fuentes]
        if any(i is None for i in imagenes):
            print("Una fuente dejó de entregar cuadros: la vigilancia se detiene.", flush=True)
            break
        grises = [cv2.cvtColor(i, cv2.COLOR_BGR2GRAY) for i in imagenes]
        resultados = modelo.predict(imagenes, imgsz=IMGSZ, conf=CONF_GUARDADA, max_det=MAX_DET, verbose=False)
        detecciones = [np.column_stack([r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy()]) for r in resultados]
        prob, luz = pu.leer_puestos(vistas, detecciones, grises, pesos)
        estados = seguimiento.actualizar(prob, luz, pu.vistos(vistas))
        fuera = pu.motos_fuera(vistas, detecciones)
        informe = dict(segundo=round(t, 1), **pu.informe(mapa, estados, seguimiento.prob, fuera))
        guardar_atomico(args.salida / "estado.json",
                        lambda r: r.write_text(json.dumps(informe, ensure_ascii=False, indent=1), encoding="utf-8"))
        guardar_atomico(args.salida / "mapa.png", lambda r: cv2.imwrite(str(r), pu.dibujar_mapa(mapa, estados, fuera)))
        lecturas += 1
        print(f"t={t:6.1f} s: ~{informe['libres_estimados']} libres ({informe['libres']} seguros y "
              f"{informe['sin_confirmar']} sin confirmar), {informe['ocupados']} ocupados, ~{informe['motos']} motos", flush=True)
        if archivos:
            t += args.cada
        else:
            time.sleep(max(0.0, args.cada - (time.monotonic() - inicio - t)))


if __name__ == "__main__":
    main()
