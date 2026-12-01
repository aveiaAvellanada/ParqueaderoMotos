"""Puestos libres en las grabaciones reales de cam1 y cam3: cuántos hay, dónde y cuántas motos.

Uso: pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\vigilar_reales.py "<video cam1>" "<video cam3>"
         --hora1 12:59:53 --hora3 12:59:57 [--cada 10] [--salida runs/puestos/reales/<nombre>] [--hojas]

Las horas son las que imprime cada cámara en el primer cuadro de su video: con ellas se toman cuadros del mismo
instante. Cada --cada segundos de ese reloj se toma el primer cuadro sano de cada cámara (los grises, de video dañado,
y los que les siguen se saltan; si una cámara no tiene ninguno cerca, esa lectura se salta), se detectan las motos y se
actualiza el estado con puestos_reales. En <salida> quedan:
  estado.json      el informe de la última lectura (conteos, libres por zona y estado de cada puesto)
  lecturas.jsonl   una línea por lectura con la hora y los conteos
  mapa.png, vista_cam1.jpg, vista_cam3.jpg   la última lectura
  hojas/HHMMSS.jpg (con --hojas) las dos vistas y el mapa de cada lectura
Los puestos que ninguna cámara ve (fila sencilla Norte, Doble_1 y parte de Doble_2) quedan como sin_camara.
"""
import argparse
import json
import sys
import time
from collections import deque
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "pipeline"))
import puestos as pu  # noqa: E402
import puestos_reales as pr  # noqa: E402
from anotacion import ALTO, ANCHO  # noqa: E402
from etiquetar_reales import MARGEN_GRIS, es_gris  # noqa: E402
from evaluar_puestos import CONF_GUARDADA, IMGSZ, MAX_DET  # noqa: E402
from vigilar_puestos import guardar_atomico  # noqa: E402

PESOS = RAIZ / "runs" / "reales" / "reales_v1" / "weights" / "best.pt"
FIN = "fin"
SATURACION_VENTANA = 60     # cuadros recientes con los que se compara la saturación de uno nuevo
SATURACION_CAIDA = 0.5      # por debajo de esta fracción de la saturación reciente, el cuadro está dañado


def segundos(hora):
    h, m, s = (int(v) for v in hora.split(":"))
    return h * 3600 + m * 60 + s


def hora_texto(t):
    t = int(round(t))
    return f"{t // 3600:02d}:{t % 3600 // 60:02d}:{t % 60:02d}"


class Grabacion:
    """Un video leído de corrido (saltar con seek falla en estos HEVC), con la hora de cada cuadro.

    Un cuadro dañado es gris (etiquetar_reales.es_gris) o pierde de golpe el color: bloques grises con algo de imagen,
    que el detector ve vacíos. Se compara con la saturación de los cuadros recientes, no con un umbral fijo, para que
    una cámara que de noche pase a blanco y negro no quede descartada entera."""

    def __init__(self, ruta, inicio):
        self.captura = cv2.VideoCapture(str(ruta))
        if not self.captura.isOpened():
            raise SystemExit(f"No se pudo abrir {ruta}")
        self.fps = self.captura.get(cv2.CAP_PROP_FPS) or 10.0
        self.inicio, self.i, self.ultimo_gris, self.pendiente = inicio, -1, -10 ** 9, None
        self.grises = 0
        self.saturaciones = deque(maxlen=SATURACION_VENTANA)

    def _danado(self, cuadro):
        if es_gris(cuadro):
            return True
        chico = cv2.resize(cuadro, (160, 90), interpolation=cv2.INTER_AREA)
        saturacion = cv2.cvtColor(chico, cv2.COLOR_BGR2HSV)[..., 1].mean()
        referencia = np.median(self.saturaciones) if len(self.saturaciones) >= 10 else None
        self.saturaciones.append(saturacion)
        return referencia is not None and referencia > 20 and saturacion < SATURACION_CAIDA * referencia

    def _siguiente(self):
        ok, cuadro = self.captura.read()
        if not ok:
            return None
        self.i += 1
        if self._danado(cuadro):
            self.ultimo_gris = self.i
            self.grises += 1
        sano = self.i - self.ultimo_gris > MARGEN_GRIS
        return self.inicio + self.i / self.fps, cuadro if sano else None

    def cuadro_desde(self, t, tolerancia):
        """El primer cuadro sano con hora entre t y t + tolerancia; None si no hay; FIN si el video se acabó."""
        while True:
            if self.pendiente is None:
                self.pendiente = self._siguiente()
                if self.pendiente is None:
                    return FIN
            hora, cuadro = self.pendiente
            if hora > t + tolerancia:
                return None                 # se queda guardado para la lectura siguiente
            self.pendiente = None
            if hora >= t and cuadro is not None:
                return cuadro


def hoja(vistas_img, mapa, titulo):
    """Las dos vistas una sobre otra y el mapa a la derecha, con un título."""
    izq = np.vstack([cv2.resize(v, (960, 540), interpolation=cv2.INTER_AREA) for v in vistas_img])
    m = cv2.resize(mapa, (round(mapa.shape[1] * izq.shape[0] / mapa.shape[0]), izq.shape[0]), interpolation=cv2.INTER_AREA)
    out = np.hstack([izq, m])
    barra = np.full((44, out.shape[1], 3), 30, np.uint8)
    cv2.putText(barra, titulo, (12, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
    return np.vstack([barra, out])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cam1", type=Path)
    ap.add_argument("cam3", type=Path)
    ap.add_argument("--hora1", default="00:00:00", help="hora del primer cuadro de cam1 (HH:MM:SS)")
    ap.add_argument("--hora3", default="00:00:00", help="hora del primer cuadro de cam3 (HH:MM:SS)")
    ap.add_argument("--cada", type=float, default=10.0, help="segundos entre lecturas")
    ap.add_argument("--salida", type=Path, default=RAIZ / "runs" / "puestos" / "reales" / "ultima")
    ap.add_argument("--pesos", type=Path, default=PESOS, help="pesos de YOLO")
    ap.add_argument("--hojas", action="store_true", help="guardar una hoja por lectura")
    ap.add_argument("--con-pesos", action="store_true",
                    help="decidir con los pesos aprendidos en las imágenes sintéticas en vez de la regla (para comparar)")
    args = ap.parse_args()
    from ultralytics import YOLO

    args.salida.mkdir(parents=True, exist_ok=True)
    if args.hojas:
        (args.salida / "hojas").mkdir(exist_ok=True)
    mapa = pr.mapa_puestos_reales()
    vistas = list(pr.vistas_reales(mapa).values())
    pesos = pu.cargar_pesos() if args.con_pesos else None
    modelo = YOLO(str(args.pesos))
    grabaciones = [Grabacion(args.cam1, segundos(args.hora1)), Grabacion(args.cam3, segundos(args.hora3))]
    seguimiento = pu.Seguimiento()
    tolerancia = max(1.0, min(args.cada / 2, 3.0))
    t = max(g.inicio for g in grabaciones)
    (args.salida / "lecturas.jsonl").write_text("", encoding="utf-8")
    lecturas = saltadas = 0
    reloj = time.monotonic()
    while True:
        cuadros = [g.cuadro_desde(t, tolerancia) for g in grabaciones]
        if any(c is FIN for c in cuadros):
            break
        if any(c is None for c in cuadros):
            faltan = [v.nombre for v, c in zip(vistas, cuadros) if c is None]
            print(f"{hora_texto(t)}: sin cuadro sano de {', '.join(faltan)}; lectura saltada", flush=True)
            saltadas += 1
            t += args.cada
            continue
        imagenes = [cv2.resize(c, (ANCHO, ALTO), interpolation=cv2.INTER_AREA) for c in cuadros]
        grises = [cv2.cvtColor(i, cv2.COLOR_BGR2GRAY) for i in imagenes]
        resultados = modelo.predict(imagenes, imgsz=IMGSZ, conf=CONF_GUARDADA, max_det=MAX_DET, verbose=False)
        detecciones = [np.column_stack([r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy()]) for r in resultados]
        prob, luz, vistos = pr.leer_puestos(vistas, detecciones, grises, pesos)
        estados = pr.estados(seguimiento, prob, luz, vistos)
        fuera = pu.motos_fuera(vistas, detecciones)
        inf = dict(hora=hora_texto(t), **pr.informe(mapa, estados, seguimiento.prob, fuera))
        detectadas = {v.nombre: int((d[:, 4] >= pu.CONF_MIN).sum()) for v, d in zip(vistas, detecciones)}
        resumen = {k: inf[k] for k in ("hora", "libres", "sin_confirmar", "libres_estimados", "ocupados", "motos", "motos_max",
                                       "motos_fuera_de_puesto", "vistos", "sin_camara", "libres_por_zona")}
        resumen["detecciones"] = detectadas
        with open(args.salida / "lecturas.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(resumen, ensure_ascii=False) + "\n")
        guardar_atomico(args.salida / "estado.json",
                        lambda r: r.write_text(json.dumps(inf, ensure_ascii=False, indent=1), encoding="utf-8"))
        imagen_mapa = pr.dibujar_mapa(mapa, estados, fuera, vistas)
        vistas_img = [pr.dibujar_vista(v, i, estados) for v, i in zip(vistas, imagenes)]
        guardar_atomico(args.salida / "mapa.png", lambda r: cv2.imwrite(str(r), imagen_mapa))
        for v, img in zip(vistas, vistas_img):
            guardar_atomico(args.salida / f"vista_{v.nombre}.jpg", lambda r, img=img: cv2.imwrite(str(r), img))
        if args.hojas:
            titulo = (f"{inf['hora']}  libres {inf['libres']} (+{inf['sin_confirmar']} sin confirmar)  ocupados "
                      f"{inf['ocupados']}  motos {inf['motos']}-{inf['motos_max']}  sin camara {inf['sin_camara']}")
            cv2.imwrite(str(args.salida / "hojas" / f"{inf['hora'].replace(':', '')}.jpg"),
                        hoja(vistas_img, imagen_mapa, titulo), [cv2.IMWRITE_JPEG_QUALITY, 85])
        lecturas += 1
        print(f"{inf['hora']}: ~{inf['libres_estimados']} libres ({inf['libres']} seguros y {inf['sin_confirmar']} sin "
              f"confirmar), {inf['ocupados']} ocupados, {inf['motos']} motos (hasta {inf['motos_max']}); detecciones {detectadas}", flush=True)
        t += args.cada
    print(f"{lecturas} lecturas, {saltadas} saltadas, {time.monotonic() - reloj:.0f} s; cuadros dañados (grises o sin color): "
          + ", ".join(f"{v.nombre} {g.grises}" for v, g in zip(vistas, grabaciones)), flush=True)


if __name__ == "__main__":
    main()
