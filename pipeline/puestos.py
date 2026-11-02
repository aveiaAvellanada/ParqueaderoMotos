"""De las detecciones de YOLO a los puestos: cuáles están libres, juntando las 3 cámaras.

1. Calibración (Vista): con la pose y el lente de cada cámara se calcula la caja en la que se vería una moto en cada
   puesto, y la homografía de OpenCV entre la imagen y el piso.
2. Voto de cada cámara (rasgos): compara sus detecciones con esas cajas. Si ve una moto, cuenta qué tan bien encaja; si
   no, si el puesto estaba tapado, lejos o a oscuras.
3. Unión (probabilidad): suma los votos de las 3 cámaras con los pesos aprendidos en validación (pesos_puestos.json) y
   da la probabilidad de que el puesto esté ocupado: ocupado, libre o sin confirmar (clasificar).
4. Motos fuera de puesto (motos_fuera): las detecciones que no encajan se llevan al piso y se unen entre cámaras.
5. Tiempo (Seguimiento): suaviza la probabilidad y solo cambia un puesto si el cambio se mantiene unos segundos.
"""
import json
import math
import sys
from collections import deque
from pathlib import Path

import cv2
import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from anotacion import ALTO, ANCHO, FOV_H, Camara  # noqa: E402
from aspecto_camara import LENTES, Lente  # noqa: E402
from layout_parqueadero import build_layout  # noqa: E402

LIBRE, OCUPADO, SIN_CONFIRMAR = "libre", "ocupado", "sin_confirmar"
CAMARAS = {"A": dict(ubicacion=(-81.96, 1217.3, 550.0), rotacion=(-29.0, 43.8, 0.0)),
           "B": dict(ubicacion=(-80.71, 3084.1, 750.0), rotacion=(-36.0, -39.5, 0.0)),
           "C": dict(ubicacion=(2783.8, 1197.32, 550.0), rotacion=(-25.0, 158.1, 0.0))}     # calibración fija (cm y grados)
ARCHIVO_PESOS = AQUI / "pesos_puestos.json"
UMBRAL_LIBRE, UMBRAL_OCUPADO = 0.2, 0.8     # entre los dos, el puesto queda sin confirmar
LUZ_LIBRE = 15                  # brillo mínimo (0-255) para afirmar que un puesto está libre
CONF_FUERA = 0.4                # confianza mínima de una moto fuera de puesto
ALTO_FUERA = 45                 # alto mínimo de su caja (px): más lejos, su punto en el piso no es fiable
MARGEN_FUERA = 30.0             # cm que debe alejarse de todo puesto
RADIO_UNION = 200.0             # cm: dos cámaras que ven una moto a esta distancia ven la misma
LECTURAS_MEDIANA = 5            # lecturas seguidas que se comparan: hasta dos equivocadas no cambian un puesto
ESCALA_MAPA = 0.3               # píxeles por cm en el mapa
COLORES = {LIBRE: (90, 190, 70), OCUPADO: (60, 60, 215), SIN_CONFIRMAR: (0, 190, 240)}

MOTO = ((180.0, 20.0, 70.0), (110.0, 50.0, 120.0))     # moto típica: ruedas y cuerpo (largo, ancho y alto en cm)
COBERTURA_MIN = 0.4             # parte de la caja esperada que debe caer en la imagen para que la cámara cubra el puesto
CONF_MIN = 0.1                  # confianza mínima de una detección
IOU_MIN = 0.3                   # coincidencia mínima entre una detección y la caja esperada de un puesto
BORDES = dict(iou=(0.45, 0.55, 0.65, 0.75, 0.85), conf=(0.2, 0.35, 0.5, 0.7, 0.85), alto=(30, 45, 70, 110),
              separacion=(0.3, 0.5, 0.7), margen=(0.05, 0.15, 0.3), tapado=(0.2, 0.4, 0.6, 0.8), luz=(25, 50, 90),
              cercana=(0.3, 0.5, 0.7), salida=(0.3, 0.45, 0.6, 0.75))   # intervalos de los rasgos del voto de cada cámara
SALIDA = 75.0                   # cm que sobresale hacia el pasillo una moto mal puesta
CONF_ALINEAR = 0.5              # confianza mínima de las motos que sirven de referencia para alinear la cámara
ALINEAR_MIN = 8                 # con menos referencias se queda la calibración fija
ALINEAR_BUSQUEDA = ((0.3, 3), (0.1, 2))     # (paso en grados, pasos a cada lado): primero grueso, después fino

_lentes = {}
_vecinos = None


def lente(nombre):
    """Lente de una cámara. Crearlo cuesta: se guarda."""
    if nombre not in _lentes:
        _lentes[nombre] = Lente(*LENTES[nombre])
    return _lentes[nombre]


def mapa_puestos():
    """Los 340 puestos del layout, en orden de id."""
    return build_layout()["puestos"]


def caja_moto(puesto, moto=MOTO, salida=0.0):
    """Las esquinas (cm, mundo) de una moto típica en el puesto; con salida, corrida esos cm hacia el pasillo."""
    c, s = np.cos(np.radians(puesto["yaw"])), np.sin(np.radians(puesto["yaw"]))
    cx, cy = puesto["cx"] - salida * c, puesto["cy"] - salida * s
    esquinas = []
    for largo, ancho, alto in moto:
        a, b, z = np.meshgrid((-largo / 2, largo / 2), (-ancho / 2, ancho / 2), (0.0, alto), indexing="ij")
        a, b, z = a.ravel(), b.ravel(), z.ravel()
        esquinas.append(np.stack([cx + a * c - b * s, cy + a * s + b * c, z], 1))
    return np.concatenate(esquinas)


class Vista:
    """Una cámara calibrada: dónde se ve cada puesto y cómo pasar de píxel a piso."""

    def __init__(self, nombre, ubicacion, rotacion, fov_h, puestos, moto=MOTO):
        self.nombre, self.ubicacion, self.rotacion, self.fov_h = nombre, ubicacion, tuple(rotacion), fov_h
        self.lente = lente(nombre)
        self.puestos = puestos
        self.esquinas = np.stack([caja_moto(p, moto) for p in puestos])
        self.esquinas_salidas = np.stack([caja_moto(p, moto, SALIDA) for p in puestos])
        self._fijar(self.rotacion)

    def _fijar(self, rotacion):
        self.camara = Camara(self.ubicacion, rotacion, fov_h=self.fov_h)
        self.cajas, self.cubre = self._cajas(self.esquinas, self.camara)
        self.cajas_salidas, _ = self._cajas(self.esquinas_salidas, self.camara)
        self.piso_a_imagen, self.imagen_a_piso = self._homografias()
        vecinos = iou(self.cajas, self.cajas)
        np.fill_diagonal(vecinos, 0.0)
        self.separacion = vecinos.max(1)        # cuánto se confunde cada puesto con el vecino que más se le parece

    def _a_imagen(self, puntos):
        uv, z = self.camara.proyectar(puntos)
        return self.lente.distorsionar(uv), z

    def _cajas(self, esquinas, camara):
        """Caja en la imagen de cada moto esperada y si la cámara cubre ese puesto."""
        n, k, _ = esquinas.shape
        uv, z = camara.proyectar(esquinas.reshape(-1, 3))
        uv = self.lente.distorsionar(uv).reshape(n, k, 2)
        delante = (z.reshape(n, k) >= 10).all(1)
        x0, y0 = uv.min(1).T
        x1, y1 = uv.max(1).T
        cajas = np.column_stack([x0.clip(0, ANCHO), y0.clip(0, ALTO), x1.clip(0, ANCHO), y1.clip(0, ALTO)])
        area = np.maximum(x1 - x0, 1e-6) * np.maximum(y1 - y0, 1e-6)
        cubre = delante & ((cajas[:, 2] - cajas[:, 0]) * (cajas[:, 3] - cajas[:, 1]) / area >= COBERTURA_MIN)
        cajas[~delante] = 0.0
        return cajas, cubre

    def alinear(self, detecciones):
        """Corrige la calibración con las motos que se ven: busca el pequeño giro (pitch, yaw) que mejor las hace
        coincidir con las cajas esperadas. Parte siempre de la calibración fija y devuelve el giro encontrado."""
        det = detecciones[detecciones[:, 4] >= CONF_ALINEAR, :4]
        if len(det) < ALINEAR_MIN:
            self._fijar(self.rotacion)
            return 0.0, 0.0
        pitch, yaw, roll = self.rotacion

        def puntaje(giro):
            camara = Camara(self.ubicacion, (pitch + giro[0], yaw + giro[1], roll), fov_h=self.fov_h)
            cajas, cubre = self._cajas(self.esquinas, camara)
            return iou(det, cajas[cubre]).max(1).sum()

        mejor = (0.0, 0.0)
        for paso, vueltas in ALINEAR_BUSQUEDA:
            pasos = [i * paso for i in range(-vueltas, vueltas + 1)]
            mejor = max(((mejor[0] + a, mejor[1] + b) for a in pasos for b in pasos), key=puntaje)
        self._fijar((pitch + mejor[0], yaw + mejor[1], roll))
        return mejor

    def _homografias(self):
        """Homografía con las esquinas de los puestos, como quien marca puntos del piso en la imagen."""
        piso = np.array([[x, y] for p in self.puestos for x in p["rect"][::2] for y in p["rect"][1::2]], dtype=np.float64)
        uv, z = self.camara.proyectar(np.column_stack([piso, np.zeros(len(piso))]))
        adentro = (z > 10) & (uv[:, 0] >= 0) & (uv[:, 1] >= 0) & (uv[:, 0] < ANCHO) & (uv[:, 1] < ALTO)
        h, _ = cv2.findHomography(piso[adentro], uv[adentro])
        return h, np.linalg.inv(h)

    def a_piso(self, puntos):
        """Píxeles (N, 2) de la imagen final a coordenadas del piso (N, 2), en cm."""
        p = np.asarray(puntos, dtype=np.float32).reshape(-1, 1, 2)
        ux = cv2.remap(self.lente.mapas[0], p[..., 0] - 0.5, p[..., 1] - 0.5, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        uy = cv2.remap(self.lente.mapas[1], p[..., 0] - 0.5, p[..., 1] - 0.5, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        ideal = np.stack([ux + 0.5, uy + 0.5], -1).astype(np.float64).reshape(-1, 1, 2)
        return cv2.perspectiveTransform(ideal, self.imagen_a_piso).reshape(-1, 2)


def iou(a, b):
    """IoU entre las cajas a (N, 4) y b (M, 4): matriz (N, M)."""
    x0 = np.maximum(a[:, None, 0], b[None, :, 0])
    y0 = np.maximum(a[:, None, 1], b[None, :, 1])
    x1 = np.minimum(a[:, None, 2], b[None, :, 2])
    y1 = np.minimum(a[:, None, 3], b[None, :, 3])
    interseccion = np.clip(x1 - x0, 0, None) * np.clip(y1 - y0, 0, None)
    area_a = (a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1])
    area_b = (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1])
    return interseccion / np.maximum(area_a[:, None] + area_b[None, :] - interseccion, 1e-6)


def asignar(vista, detecciones, iou_min):
    """Une detecciones y puestos de una cámara, de la pareja que mejor coincide a la peor, sin repetir ninguno.

    Devuelve (IoU de cada puesto con su detección, 0 si no tiene; índice de la detección de cada puesto, -1 si no tiene;
    matriz de IoU entre detecciones y puestos).
    """
    n = len(vista.puestos)
    coincidencia = np.zeros(n)
    detectada = np.full(n, -1)
    if not len(detecciones):
        return coincidencia, detectada, np.zeros((0, n))
    m = iou(detecciones[:, :4], vista.cajas)
    m[:, ~vista.cubre] = 0.0
    filas, columnas = np.nonzero(m >= iou_min)
    usadas = set()
    for k in np.argsort(-m[filas, columnas]):
        d, p = int(filas[k]), int(columnas[k])
        if d not in usadas and detectada[p] < 0:
            usadas.add(d)
            detectada[p] = d
            coincidencia[p] = m[d, p]
    return coincidencia, detectada, m


def tapado(vista, detecciones, margen=4.0):
    """Parte de la caja esperada de cada puesto cubierta por motos detectadas más cerca de la cámara (más abajo en la imagen)."""
    lienzo = np.zeros((ALTO, ANCHO), dtype=np.uint8)
    cerca = detecciones[np.argsort(-detecciones[:, 3])] if len(detecciones) else detecciones
    salida = np.zeros(len(vista.puestos))
    k = 0
    for i in np.argsort(-vista.cajas[:, 3]):
        x0, y0, x1, y1 = vista.cajas[i].astype(int)
        while k < len(cerca) and cerca[k, 3] > vista.cajas[i, 3] + margen:
            a0, b0, a1, b1 = cerca[k, :4].astype(int)
            lienzo[b0:b1, a0:a1] = 1
            k += 1
        if x1 > x0 and y1 > y0:
            salida[i] = lienzo[y0:y1, x0:x1].mean()
    return salida


def luz_cajas(vista, gris):
    """Brillo medio de la imagen en gris dentro de la caja esperada de cada puesto."""
    suma = cv2.integral(gris)
    x0, y0, x1, y1 = vista.cajas.astype(int).T
    area = np.maximum((x1 - x0) * (y1 - y0), 1)
    return (suma[y1, x1] - suma[y0, x1] - suma[y1, x0] + suma[y0, x0]) / area


def _clase(valores, bordes):
    """Matriz (N, len(bordes) + 1) con un 1 en el intervalo de cada valor."""
    salida = np.zeros((len(valores), len(bordes) + 1))
    salida[np.arange(len(valores)), np.digitize(valores, bordes)] = 1.0
    return salida


def rasgos(vista, detecciones, gris):
    """Lo que dice una cámara de cada puesto, como vector de rasgos (N, D). Sin cobertura, ceros."""
    coincidencia, detectada, m = asignar(vista, detecciones, IOU_MIN)
    hay = detectada >= 0
    conf = np.where(hay, detecciones[detectada.clip(0), 4] if len(detecciones) else 0.0, 0.0)
    if len(detecciones):
        otros = m.copy()
        otros[detectada[hay], np.nonzero(hay)[0]] = 0.0
        rival = np.where(hay, otros[detectada.clip(0)].max(1), 0.0)
        cercana = m.max(0)
        sobrantes = np.setdiff1d(np.arange(len(detecciones)), detectada[hay])
        salida = iou(detecciones[sobrantes, :4], vista.cajas_salidas).max(0) if len(sobrantes) else np.zeros(len(hay))
    else:
        rival = cercana = salida = np.zeros(len(hay))
    alto = vista.cajas[:, 3] - vista.cajas[:, 1]
    tamano = _clase(alto, BORDES["alto"])
    separacion = _clase(vista.separacion, BORDES["separacion"])
    vista_moto = np.hstack([_clase(coincidencia, BORDES["iou"]), _clase(conf, BORDES["conf"]), tamano, separacion,
                            _clase(coincidencia - rival, BORDES["margen"])])
    sin_moto = np.hstack([_clase(tapado(vista, detecciones), BORDES["tapado"]), tamano, separacion,
                          _clase(luz_cajas(vista, gris), BORDES["luz"]), _clase(cercana, BORDES["cercana"]),
                          _clase(salida, BORDES["salida"])])
    salida = np.hstack([vista_moto * hay[:, None], sin_moto * ~hay[:, None]])
    salida[~vista.cubre] = 0.0
    return salida


def logistica(x, pesos):
    return 1.0 / (1.0 + np.exp(-(x @ pesos[1:] + pesos[0])))


def matriz_vecinos(puestos):
    """(N, N): cada fila promedia los puestos pegados al de esa fila, en su misma hilera."""
    global _vecinos
    if _vecinos is None:
        filas = {(p["modulo"], p["i"]): k for k, p in enumerate(puestos)}
        _vecinos = np.zeros((len(puestos), len(puestos)))
        for k, p in enumerate(puestos):
            lados = [filas[(p["modulo"], p["i"] + d)] for d in (-1, 1) if (p["modulo"], p["i"] + d) in filas]
            _vecinos[k, lados] = 1.0 / len(lados)
    return _vecinos


def contexto(prob, puestos):
    """Rasgos de la segunda pasada: en un lote lleno, un puesto sin evidencia clara suele tener una moto tapada."""
    p = np.clip(prob, 1e-4, 1.0 - 1e-4)[:, None]
    voto = np.log(p / (1.0 - p))
    lote = np.full_like(p, p.mean())
    cerca = matriz_vecinos(puestos) @ p
    dudoso = 1.0 - 2.0 * np.abs(p - 0.5)
    return np.hstack([voto, lote, cerca, voto * lote, dudoso, dudoso * lote, dudoso * cerca, lote * lote])


def probabilidad(lista_rasgos, pesos, puestos):
    """Probabilidad de que cada puesto esté ocupado: suma el voto de cada cámara y después mira el contexto."""
    base = logistica(np.sum(lista_rasgos, axis=0), pesos["votos"])
    return logistica(contexto(base, puestos), pesos["contexto"])


def ajustar_pesos(x, y, regularizacion=3.0, iteraciones=25):
    """Regresión logística (IRLS) con primer peso de sesgo: aprende cuánto vale el voto de cada situación."""
    x = np.hstack([np.ones((len(x), 1)), x])
    pesos = np.zeros(x.shape[1])
    identidad = np.eye(x.shape[1]) * regularizacion
    identidad[0, 0] = 0.0
    for _ in range(iteraciones):
        p = 1.0 / (1.0 + np.exp(-x @ pesos))
        w = np.clip(p * (1.0 - p), 1e-6, None)
        gradiente = x.T @ (p - y) + identidad @ pesos
        pesos -= np.linalg.solve((x.T * w) @ x + identidad, gradiente)
    return pesos


def cargar_pesos():
    datos = json.loads(ARCHIVO_PESOS.read_text(encoding="utf-8"))
    return {k: np.array(datos[k]) for k in ("votos", "contexto")}


def vistas_fijas(puestos=None):
    """Las 3 cámaras con su calibración fija."""
    puestos = puestos or mapa_puestos()
    return {c: Vista(c, d["ubicacion"], d["rotacion"], FOV_H, puestos) for c, d in CAMARAS.items()}


def clasificar(prob, luz):
    """Estado de cada puesto según la probabilidad de que esté ocupado. Sin luz no se puede afirmar que esté libre."""
    libre = (prob <= UMBRAL_LIBRE) & (luz >= LUZ_LIBRE)
    return np.where(prob >= UMBRAL_OCUPADO, OCUPADO, np.where(libre, LIBRE, SIN_CONFIRMAR))


def luz_puestos(vistas, grises):
    """El brillo con el que la cámara mejor iluminada ve cada puesto."""
    return np.max([np.where(v.cubre, luz_cajas(v, g), 0.0) for v, g in zip(vistas, grises)], axis=0)


def rasgos_camaras(vistas, detecciones, grises):
    """Alinea cada cámara con lo que ve y devuelve sus rasgos. Las tres listas van en el mismo orden de cámaras."""
    for vista, det in zip(vistas, detecciones):
        vista.alinear(det)
    return [rasgos(v, d[d[:, 4] >= CONF_MIN], g) for v, d, g in zip(vistas, detecciones, grises)]


def votos(lista_rasgos, pesos, k):
    """El voto de cada cámara sobre el puesto de índice k: positivo apunta a ocupado y negativo a libre."""
    return [float(x[k] @ pesos["votos"][1:]) for x in lista_rasgos]


def leer_puestos(vistas, detecciones, grises, pesos):
    """(probabilidad de ocupación, luz) de cada puesto. Las tres listas van en el mismo orden de cámaras."""
    lista = rasgos_camaras(vistas, detecciones, grises)
    return probabilidad(lista, pesos, vistas[0].puestos), luz_puestos(vistas, grises)


def motos_fuera(vistas, detecciones):
    """Motos que no encajan en ningún puesto: posición (x, y) en cm de cada una, unida entre cámaras."""
    puestos = vistas[0].puestos
    rects = np.array([p["rect"] for p in puestos], dtype=np.float64)
    puntos = []
    for vista, det in zip(vistas, detecciones):
        det = det[det[:, 4] >= CONF_FUERA]
        if not len(det):
            continue
        _, detectada, m = asignar(vista, det, IOU_MIN)
        libres = np.setdiff1d(np.arange(len(det)), detectada[detectada >= 0])
        libres = libres[(m[libres].max(1) < IOU_MIN) & (det[libres, 3] - det[libres, 1] >= ALTO_FUERA)]
        if not len(libres):
            continue
        x0, y0, x1, y1 = det[libres, :4].T
        piso = vista.a_piso(np.column_stack([(x0 + x1) / 2, y1 - 0.2 * (y1 - y0)]))
        dx = np.maximum(np.maximum(rects[:, None, 0] - piso[:, 0], piso[:, 0] - rects[:, None, 2]), 0.0)
        dy = np.maximum(np.maximum(rects[:, None, 1] - piso[:, 1], piso[:, 1] - rects[:, None, 3]), 0.0)
        puntos.extend(piso[np.hypot(dx, dy).min(0) >= MARGEN_FUERA].tolist())
    grupos = []
    for p in puntos:
        for g in grupos:
            if math.dist(p, np.mean(g, axis=0)) <= RADIO_UNION:
                g.append(p)
                break
        else:
            grupos.append([p])
    return [tuple(float(v) for v in np.mean(g, axis=0)) for g in grupos]


class Seguimiento:
    """Filtra el estado en el tiempo para que una detección perdida o una persona que pasa no cambien un puesto."""

    def __init__(self, lecturas=LECTURAS_MEDIANA):
        self.lecturas = deque(maxlen=lecturas)
        self.prob = None

    def actualizar(self, prob, luz):
        """Agrega una lectura y devuelve el estado de cada puesto: el de la mediana de las últimas."""
        self.lecturas.append(prob)
        self.prob = np.median(self.lecturas, axis=0)
        return clasificar(self.prob, luz)


def informe(puestos, estados, prob, fuera):
    """Resumen de un instante, listo para guardar como JSON."""
    libres, ocupados = int((estados == LIBRE).sum()), int((estados == OCUPADO).sum())
    duda = estados == SIN_CONFIRMAR
    return dict(libres=libres, ocupados=ocupados, sin_confirmar=int(duda.sum()),
                libres_estimados=int(round(libres + duda.sum() / 2)), motos_fuera_de_puesto=len(fuera),
                motos=int(round(ocupados + len(fuera) + prob[duda].sum())),
                puestos=[dict(id=p["id"], zona=p["modulo"], x_m=round(p["cx"] / 100, 2), y_m=round(p["cy"] / 100, 2),
                              estado=str(e), prob_ocupado=round(float(q), 3)) for p, e, q in zip(puestos, estados, prob)],
                fuera_de_puesto=[dict(x_m=round(x / 100, 2), y_m=round(y / 100, 2)) for x, y in fuera])


def dibujar_mapa(puestos, estados, fuera=()):
    """Plano del lote visto desde arriba (Norte arriba), con cada puesto del color de su estado."""
    lote_x, lote_y = build_layout()["lote"]
    img = np.full((round(lote_y * ESCALA_MAPA), round(lote_x * ESCALA_MAPA), 3), 235, dtype=np.uint8)
    for p, estado in zip(puestos, estados):
        x0, y0, x1, y1 = (round(v * ESCALA_MAPA) for v in p["rect"])
        cv2.rectangle(img, (x0, y0), (x1, y1), COLORES[str(estado)], -1)
        cv2.rectangle(img, (x0, y0), (x1, y1), (60, 60, 60), 1)
        cv2.putText(img, str(p["id"]), (x0 + 1, (y0 + y1) // 2 + 3), cv2.FONT_HERSHEY_SIMPLEX, 0.28, (20, 20, 20), 1, cv2.LINE_AA)
    for x, y in fuera:
        cv2.circle(img, (round(x * ESCALA_MAPA), round(y * ESCALA_MAPA)), 7, (40, 40, 40), -1)
    return img


def dibujar_vista(vista, imagen, estados):
    """Imagen de una cámara con el contorno de cada puesto del color de su estado."""
    salida = imagen.copy()
    for p, estado, cubre in zip(vista.puestos, estados, vista.cubre):
        if not cubre:
            continue
        x0, y0, x1, y1 = p["rect"]
        uv, _ = vista._a_imagen(np.array([[x0, y0, 0.0], [x1, y0, 0.0], [x1, y1, 0.0], [x0, y1, 0.0]]))
        cv2.polylines(salida, [uv.round().astype(np.int32)], True, COLORES[str(estado)], 1, cv2.LINE_AA)
    return salida
