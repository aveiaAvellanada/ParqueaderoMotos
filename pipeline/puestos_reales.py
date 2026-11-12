"""Puestos libres con las cámaras reales (cam1 y cam3): lo mismo que puestos.py, con lo que cambia en el lote real.

- Puestos: las filas dobles reales tienen 26 puestos por lado, desde x = 0,70 m. Con las dos filas sencillas son 364
  (desde el 2026-11-11 el plano del simulador es el mismo).
- Cámaras: dos, calibradas en camaras_reales.json. Su modelo es el de modelo_camara (anotacion.Camara con el centro
  óptico corrido (cx, cy) y distorsión radial k1, k2 alrededor de él), el mismo de las cámaras A y C del simulador.
  Cada una puede tener una zona tapada (el techo de la caseta en cam1): los puestos que caen ahí no cuentan para esa
  cámara.
- Cobertura: los puestos que no ve ninguna cámara quedan "sin_camara" y no se cuentan ni libres ni ocupados.
- Decisión (decidir): una regla explícita en vez de los pesos aprendidos con las imágenes sintéticas. Esos pesos
  suponen 3 cámaras y un detector que casi no pierde motos, así que una cámara que no ve la moto vota "libre" con
  fuerza; en el video real el detector pierde las motos tapadas en las filas apretadas y con esos pesos el lote lleno
  de las 10:00 salía con 38 ocupados de 106 puestos con moto detectada. La regla: ocupado si alguna cámara le casa una
  detección; libre solo si ninguna lo hace y al menos una lo ve despejado (sin detecciones encima, sin motos más
  cercanas que lo tapen, grande y con luz); si no, sin confirmar. Ante la duda no se da un puesto por libre.
(probabilidad conserva la versión con pesos, con el contexto medido solo en los puestos vistos, para comparar.)
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import puestos as pu  # noqa: E402
import modelo_camara as mc  # noqa: E402
from anotacion import ALTO, ANCHO  # noqa: E402
from layout_parqueadero import build_layout  # noqa: E402

ARCHIVO = AQUI / "camaras_reales.json"
SIN_CAMARA = "sin_camara"
COLORES = {**pu.COLORES, SIN_CAMARA: (190, 190, 190)}
TAPADO_MAX = 0.5        # parte de la caja esperada dentro de la zona tapada a partir de la cual la cámara no cuenta
CONF_MOTO = 0.3         # confianza mínima de una detección para dar un puesto por ocupado
CONF_PISTA = pu.CONF_MIN    # desde aquí una detección ya impide afirmar que un puesto está libre
CERCANA_LIBRE = 0.2     # IoU máxima de cualquier detección con la caja del puesto para verlo despejado
TAPADO_LIBRE = 0.3      # parte máxima de la caja tapada por motos más cercanas para verlo despejado
SUELO_LIBRE = 0.15      # parte máxima del piso del puesto que puede caer dentro de alguna detección para verlo vacío
MARGEN_APOYO = 25.0     # cm alrededor del puesto en los que el punto de apoyo de una detección cuenta como encima
ALTO_LIBRE = 25         # px: alto mínimo de la caja esperada para afirmar que el puesto está vacío
SUELO_MUESTRAS = (3, 5)     # puntos del piso de cada puesto que se miran (a lo ancho, a lo largo)


def mapa_puestos_reales():
    """Los 364 puestos del lote real, en orden de id: Sencillo_N, Doble_1_N, Doble_1_S, ..., Sencillo_S.

    Desde el 2026-11-11 el layout del simulador (layout_parqueadero) es el del lote real, así que son sus puestos."""
    return build_layout()["puestos"]


class VistaReal(pu.Vista):
    """Una cámara real calibrada (ver camaras_reales.json)."""

    def __init__(self, nombre, calibracion, puestos):
        c = calibracion
        self.tapada = np.zeros((ALTO, ANCHO), np.uint8)
        if c.get("oclusion"):
            cv2.fillPoly(self.tapada, [np.int32(c["oclusion"])], 1)
        self._integral_tapada = cv2.integral(self.tapada)
        super().__init__(nombre, tuple(c["ubicacion"]), tuple(c["rotacion"]), puestos,
                         modelo=mc.de_calibracion(nombre, c))

    def _fijar(self, rotacion):
        super()._fijar(rotacion)
        self.cubre = self.cubre & (self.parte_tapada() < TAPADO_MAX)
        # puntos del piso de cada puesto (rejilla dentro del rectángulo) en la imagen
        a, b = SUELO_MUESTRAS
        rect = np.array([p["rect"] for p in self.puestos], dtype=np.float64)
        fx, fy = np.meshgrid((np.arange(a) + 0.5) / a, (np.arange(b) + 0.5) / b)
        x = rect[:, None, 0] + fx.ravel() * (rect[:, None, 2] - rect[:, None, 0])
        y = rect[:, None, 1] + fy.ravel() * (rect[:, None, 3] - rect[:, None, 1])
        uv, z = self._a_imagen(np.column_stack([x.ravel(), y.ravel(), np.zeros(x.size)]))
        self.suelo_uv = uv.reshape(len(rect), a * b, 2)
        self.suelo_dentro = ((z > 10) & (uv[:, 0] >= 0) & (uv[:, 0] < ANCHO) & (uv[:, 1] >= 0)
                             & (uv[:, 1] < ALTO)).reshape(len(rect), a * b)

    def suelo_cubierto(self, detecciones):
        """Parte del piso de cada puesto que cae dentro de alguna de las detecciones."""
        mascara = np.zeros((ALTO, ANCHO), np.uint8)
        for x0, y0, x1, y1 in np.round(detecciones[:, :4]).astype(int):
            mascara[max(y0, 0):max(y1, 0), max(x0, 0):max(x1, 0)] = 1
        u = np.clip(self.suelo_uv[..., 0].astype(int), 0, ANCHO - 1)
        v = np.clip(self.suelo_uv[..., 1].astype(int), 0, ALTO - 1)
        dentro = (mascara[v, u] > 0) & self.suelo_dentro
        return dentro.sum(1) / np.maximum(self.suelo_dentro.sum(1), 1)

    def apoyos(self, detecciones):
        """Cuántas detecciones tienen su punto de apoyo (centro del borde de abajo) dentro de cada puesto."""
        if not len(detecciones):
            return np.zeros(len(self.puestos), int)
        x0, y0, x1, y1 = detecciones[:, :4].T
        piso = self.a_piso(np.column_stack([(x0 + x1) / 2, y1]))
        rect = np.array([p["rect"] for p in self.puestos], dtype=np.float64)
        m = MARGEN_APOYO
        dentro = ((piso[None, :, 0] >= rect[:, None, 0] - m) & (piso[None, :, 0] <= rect[:, None, 2] + m)
                  & (piso[None, :, 1] >= rect[:, None, 1] - m) & (piso[None, :, 1] <= rect[:, None, 3] + m))
        return dentro.sum(1)

    def parte_tapada(self):
        """Parte de la caja esperada de cada puesto que cae en la zona tapada de esta cámara."""
        s = self._integral_tapada
        x0, y0, x1, y1 = self.cajas.astype(int).T
        area = np.maximum((x1 - x0) * (y1 - y0), 1)
        return (s[y1, x1] - s[y0, x1] - s[y1, x0] + s[y0, x0]) / area


def cargar_camaras(ruta=ARCHIVO):
    datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    return {k: v for k, v in datos.items() if not k.startswith("_")}


def vistas_reales(puestos=None, camaras=None):
    """Las cámaras reales calibradas, en el orden de camaras_reales.json (cam1, cam3)."""
    puestos = puestos or mapa_puestos_reales()
    camaras = camaras or cargar_camaras()
    return {nombre: VistaReal(nombre, c, puestos) for nombre, c in camaras.items()}


_vecinos = {}


def matriz_vecinos(puestos):
    """Como puestos.matriz_vecinos, para el mapa real."""
    clave = len(puestos)
    if clave not in _vecinos:
        filas = {(p["modulo"], p["i"]): k for k, p in enumerate(puestos)}
        m = np.zeros((len(puestos), len(puestos)))
        for k, p in enumerate(puestos):
            for d in (-1, 1):
                if (p["modulo"], p["i"] + d) in filas:
                    m[k, filas[(p["modulo"], p["i"] + d)]] = 1.0
        _vecinos[clave] = m
    return _vecinos[clave]


def probabilidad(lista_rasgos, pesos, puestos, vistos):
    """puestos.probabilidad con el contexto (lote y vecinos) medido solo en los puestos que alguna cámara ve."""
    base = pu.logistica(np.sum(lista_rasgos, axis=0), pesos["votos"])
    p = np.clip(base, 1e-4, 1.0 - 1e-4)
    voto = np.log(p / (1.0 - p))[:, None]
    lote = np.full_like(voto, p[vistos].mean() if vistos.any() else 0.5)
    m = matriz_vecinos(puestos) * vistos[None, :]
    n = m.sum(1)
    cerca = np.where(n > 0, (m @ p) / np.maximum(n, 1), lote[:, 0])[:, None]
    dudoso = (1.0 - 2.0 * np.abs(p - 0.5))[:, None]
    x = np.hstack([voto, lote, cerca, voto * lote, dudoso, dudoso * lote, dudoso * cerca, lote * lote])
    return pu.logistica(x, pesos["contexto"])


MOTO, VACIO, NO_SABE, ENCIMA = 1, -1, 0, 2     # votos de una cámara sobre un puesto


def voto_camara(vista, detecciones, gris):
    """Lo que dice una cámara de cada puesto: MOTO (le casa una detección), ENCIMA (una detección se le monta o se
    apoya en él, aunque se la llevó un vecino), VACIO (lo ve despejado: nada tapa su piso ni su caja) o NO_SABE
    (tapado, muy chico, oscuro o fuera de la imagen)."""
    pistas = detecciones[detecciones[:, 4] >= CONF_PISTA]
    motos = detecciones[detecciones[:, 4] >= CONF_MOTO]
    _, detectada, _ = pu.asignar(vista, motos, pu.IOU_MIN)
    # una moto ya asignada a un puesto no veta a sus vecinos por montarse en su caja (en una vista oblicua las cajas
    # de puestos vecinos se pisan); sí los veta si su punto de apoyo cae en ellos
    asignadas = {tuple(m) for m in motos[detectada[detectada >= 0], :4]}
    sueltas = np.array([d for d in pistas if tuple(d[:4]) not in asignadas]).reshape(-1, 5)
    cercana = pu.iou(sueltas[:, :4], vista.cajas).max(0) if len(sueltas) else np.zeros(len(vista.puestos))
    encima = (cercana >= CERCANA_LIBRE) | (vista.apoyos(pistas) > 0)
    alto = vista.cajas[:, 3] - vista.cajas[:, 1]
    claro = ((pu.tapado(vista, pistas) < TAPADO_LIBRE) & (vista.suelo_cubierto(pistas) < SUELO_LIBRE)
             & (alto >= ALTO_LIBRE) & (pu.luz_cajas(vista, gris) >= pu.LUZ_LIBRE))
    voto = np.where(detectada >= 0, MOTO, np.where(encima, ENCIMA, np.where(claro, VACIO, NO_SABE)))
    voto[~vista.cubre] = NO_SABE
    return voto


def decidir(votos):
    """Probabilidad de ocupación a partir de los votos de las cámaras: 1 si alguna ve moto; 0 si alguna lo ve vacío
    y ninguna ve moto ni algo encima; 0,5 en otro caso (sin confirmar)."""
    votos = np.asarray(votos)
    libre = (votos == VACIO).any(0) & ~(votos == ENCIMA).any(0)
    return np.where((votos == MOTO).any(0), 1.0, np.where(libre, 0.0, 0.5))


def leer_puestos(vistas, detecciones, grises, pesos=None):
    """(probabilidad de ocupación, luz, visto) de cada puesto. Las listas van en el orden de las cámaras.
    Con pesos usa la suma de votos aprendida con las imágenes sintéticas (probabilidad); sin ellos, la regla."""
    for vista, det in zip(vistas, detecciones):
        vista.alinear(det)
    vistos = np.any([v.cubre for v in vistas], axis=0)
    luz = pu.luz_puestos(vistas, grises)
    if pesos is not None:
        lista = [pu.rasgos(v, d[d[:, 4] >= pu.CONF_MIN], g) for v, d, g in zip(vistas, detecciones, grises)]
        return probabilidad(lista, pesos, vistas[0].puestos, vistos), luz, vistos
    return decidir([voto_camara(v, d, g) for v, d, g in zip(vistas, detecciones, grises)]), luz, vistos


def estados(seguimiento, prob, luz, vistos):
    """Estado filtrado en el tiempo; los puestos sin cámara quedan aparte."""
    return np.where(vistos, seguimiento.actualizar(prob, luz), SIN_CAMARA)


def informe(puestos, estados_, prob, fuera):
    """Resumen de un instante (como puestos.informe), con los puestos sin cámara aparte y los libres por zona."""
    e = np.asarray(estados_)
    vistos = e != SIN_CAMARA
    libres, ocupados = int((e == pu.LIBRE).sum()), int((e == pu.OCUPADO).sum())
    duda = e == pu.SIN_CONFIRMAR
    por_zona = {}
    for p, est in zip(puestos, e):
        if est == pu.LIBRE:
            por_zona[p["modulo"]] = por_zona.get(p["modulo"], 0) + 1
    # con la regla, la mayoría de los puestos sin confirmar son vecinos de una moto, no motos: las motos se cuentan
    # con lo confirmado y el máximo suma los sin confirmar
    return dict(vistos=int(vistos.sum()), sin_camara=int((~vistos).sum()), libres=libres, ocupados=ocupados,
                sin_confirmar=int(duda.sum()), libres_estimados=int(round(libres + duda.sum() / 2)),
                motos_fuera_de_puesto=len(fuera), motos=ocupados + len(fuera),
                motos_max=ocupados + len(fuera) + int(duda.sum()),
                libres_por_zona=por_zona,
                puestos=[dict(id=p["id"], zona=p["modulo"], x_m=round(p["cx"] / 100, 2), y_m=round(p["cy"] / 100, 2),
                              estado=str(s), prob_ocupado=round(float(q), 3)) for p, s, q in zip(puestos, e, prob)],
                fuera_de_puesto=[dict(x_m=round(x / 100, 2), y_m=round(y / 100, 2)) for x, y in fuera])


def dibujar_mapa(puestos, estados_, fuera=(), vistas=()):
    """Plano del lote (Norte arriba), cada puesto del color de su estado; gris si ninguna cámara lo ve."""
    escala = pu.ESCALA_MAPA
    lote_x, lote_y = build_layout()["lote"]
    margen = 40
    img = np.full((round(lote_y * escala) + 2 * margen, round(lote_x * escala) + 2 * margen, 3), 235, dtype=np.uint8)

    def a_px(x, y):
        return round(x * escala) + margen, round(y * escala) + margen

    cv2.rectangle(img, a_px(0, 0), a_px(lote_x, lote_y), (120, 120, 120), 1)
    for p, estado in zip(puestos, estados_):
        x0, y0, x1, y1 = p["rect"]
        cv2.rectangle(img, a_px(x0, y0), a_px(x1, y1), COLORES[str(estado)], -1)
        cv2.rectangle(img, a_px(x0, y0), a_px(x1, y1), (60, 60, 60), 1)
    for x, y in fuera:
        cv2.circle(img, a_px(x, y), 7, (40, 40, 40), -1)
    for v in vistas:
        c = a_px(*v.ubicacion[:2])
        cv2.circle(img, (min(max(c[0], 6), img.shape[1] - 6), c[1]), 6, (200, 80, 0), -1)
        cv2.putText(img, v.nombre, (min(max(c[0] - 18, 2), img.shape[1] - 40), c[1] - 10), cv2.FONT_HERSHEY_SIMPLEX,
                    0.4, (200, 80, 0), 1, cv2.LINE_AA)
    return img


def dibujar_vista(vista, imagen, estados_):
    """Imagen de una cámara con el contorno de cada puesto que cubre, del color de su estado."""
    salida = imagen.copy()
    if vista.tapada.any():
        sombra = salida.copy()
        sombra[vista.tapada > 0] = (90, 90, 90)
        salida = cv2.addWeighted(salida, 0.6, sombra, 0.4, 0)
    for p, estado, cubre in zip(vista.puestos, estados_, vista.cubre):
        if not cubre:
            continue
        x0, y0, x1, y1 = p["rect"]
        uv, _ = vista._a_imagen(np.array([[x0, y0, 0.0], [x1, y0, 0.0], [x1, y1, 0.0], [x0, y1, 0.0]]))
        cv2.polylines(salida, [uv.round().astype(np.int32)], True, COLORES[str(estado)], 2, cv2.LINE_AA)
    return salida


if __name__ == "__main__":
    mapa = mapa_puestos_reales()
    vistas = vistas_reales(mapa)
    vistos = np.any([v.cubre for v in vistas.values()], axis=0)
    print(f"{len(mapa)} puestos; los ve alguna cámara: {int(vistos.sum())}")
    for nombre, v in vistas.items():
        print(f"  {nombre}: cubre {int(v.cubre.sum())}")
    zonas = {}
    for p, s in zip(mapa, vistos):
        zonas.setdefault(p["modulo"], [0, 0])[0 if s else 1] += 1
    for z, (si, no) in zonas.items():
        print(f"  {z:12s} vistos {si:2d}  sin cámara {no:2d}")
