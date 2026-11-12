"""Calibración de las cámaras reales contra el plano del lote: escribe pipeline/camaras_reales.json.

Uso:
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\calibrar_reales.py [--camara cam1] [--sin-guardar]

1. Fondo: la mediana de cuadros sanos de una grabación (correspondencias_reales.json: "fondo"; si no existe, se arma
   con el "video").
2. Correspondencias leídas a mano en ese fondo (correspondencias_reales.json): topes con su número en una fila
   (x = 70 + 100 k) y puntos sobre otras filas de topes, sin número.
3. Líneas Norte-Sur de los puestos: segmentos de LSD sobre lo pintado (mascara). Cada uno debe caer sobre una línea
   x = constante del piso. Topes y filas no fijan la dirección Norte-Sur: sin estos segmentos cam3 quedaba girada unos
   10° y las dos cámaras discrepaban hasta 1,1 m en el piso; con ellos coinciden con 15 cm de mediana.
4. Modelo de 11 parámetros (x, y, z, pitch, yaw, roll, fov, k1, k2, cx, cy): anotacion.Camara con el centro óptico
   corrido (cx, cy) y distorsión radial alrededor de él, el mismo de puestos_reales (CamaraReal y LenteReal). Se ajusta
   con Levenberg-Marquardt (residuos con peso de Huber) desde varios arranques cerca de "inicio"; después se vuelven a
   buscar los segmentos con la cámara ajustada y se ajusta otra vez.
5. Guarda la cámara en camaras_reales.json (conserva "oclusion", "parecida" y "notas") y una imagen de control con
   los puestos reales dibujados en runs/reales/calibracion/control_<cámara>.jpg.

Si una cámara se mueve: volver a leer los topes en un fondo nuevo, cambiar "inicio" por la calibración anterior y
correr esto. Las demás piezas (puestos_reales, vigilar_reales) leen camaras_reales.json.
"""
import argparse
import itertools
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(AQUI))
from anotacion import ALTO, ANCHO, Camara  # noqa: E402
import puestos_reales as pr  # noqa: E402

ARCHIVO = AQUI / "camaras_reales.json"
CORRESPONDENCIAS = AQUI / "correspondencias_reales.json"
SALIDA = RAIZ / "runs" / "reales" / "calibracion"
NOMBRES = ("x", "y", "z", "pitch", "yaw", "roll", "fov", "k1", "k2", "cx", "cy")
PASOS = np.array([1.0, 1.0, 1.0, 0.01, 0.01, 0.01, 0.01, 1e-4, 1e-4, 0.05, 0.05])   # para la derivada numérica
HUBER = 3.0                     # px: más allá, un residuo pesa como distancia y no como cuadrado
PROF_MAX = 3500.0               # cm: los segmentos más lejanos son demasiado cortos y ruidosos
LOTE = (2640.0, 4528.0)


# ---------------------------------------------------------------- imagen
def fondo_video(ruta, n=30):
    """Mediana de n cuadros sanos repartidos en el video (leído de corrido: saltar falla en estos HEVC)."""
    from etiquetar_reales import es_gris
    captura = cv2.VideoCapture(str(ruta))
    total = int(captura.get(cv2.CAP_PROP_FRAME_COUNT))
    elegidos, cuadros, i = set(range(0, total, max(1, total // n))), [], 0
    while True:
        ok, c = captura.read()
        if not ok:
            break
        if i in elegidos and not es_gris(c):
            cuadros.append(cv2.resize(c, (ANCHO, ALTO), interpolation=cv2.INTER_AREA))
        i += 1
    return np.median(np.stack(cuadros), axis=0).astype(np.uint8)


def mascara(img):
    """Lo pintado del piso: más claro que su entorno y poco saturado (blanco), o amarillo."""
    h, s, _ = cv2.split(cv2.cvtColor(img, cv2.COLOR_BGR2HSV))
    gris = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    dif = gris.astype(np.float32) - cv2.medianBlur(gris, 21).astype(np.float32)
    m = (((dif > 30) & (s < 60)) | ((h >= 15) & (h <= 35) & (s > 80) & (dif > 12))).astype(np.uint8)
    m[:45] = 0                  # la fecha y la hora impresas
    n, etiquetas, datos, _ = cv2.connectedComponentsWithStats(m, 8)
    grandes = datos[:, cv2.CC_STAT_AREA] >= 12
    grandes[0] = False
    return grandes[etiquetas].astype(np.uint8) * 255


# ---------------------------------------------------------------- modelo
def proyectar(p, puntos):
    """Mundo (N, 3) a la imagen: lo mismo que VistaReal._a_imagen, sin crear los mapas del lente."""
    x, y, z, pitch, yaw, roll, fov, k1, k2, cx, cy = p
    uv, prof = Camara((x, y, z), (pitch, yaw, roll), fov_h=fov).proyectar(puntos)
    f = (ANCHO / 2) / math.tan(math.radians(fov) / 2)
    d = (uv - (ANCHO / 2, ALTO / 2)) / f
    r2 = np.minimum((d * d).sum(1), pr.R2_MAX)
    g = 1.0 + k1 * r2 + k2 * r2 * r2
    return np.array([ANCHO / 2 + cx, ALTO / 2 + cy]) + d * f * g[:, None], prof


def al_piso(p, uv, xy, iteraciones=6):
    """Newton: puntos del piso (z = 0) que se ven en los píxeles uv, partiendo de xy. Todos a la vez."""
    xy = np.array(xy, float)
    n = len(xy)
    for _ in range(iteraciones):
        cero = np.zeros(n)
        q, _ = proyectar(p, np.concatenate([np.column_stack([xy, cero]), np.column_stack([xy + (5, 0), cero]),
                                            np.column_stack([xy + (0, 5), cero])]))
        q0, qx, qy = q[:n], q[n:2 * n], q[2 * n:]
        a, b, c, d = (qx - q0)[:, 0] / 5, (qy - q0)[:, 0] / 5, (qx - q0)[:, 1] / 5, (qy - q0)[:, 1] / 5
        det = a * d - b * c
        det = np.where(np.abs(det) < 1e-9, 1e-9, det)
        e = uv - q0
        xy += np.clip(np.column_stack([(d * e[:, 0] - b * e[:, 1]) / det, (-c * e[:, 0] + a * e[:, 1]) / det]), -500, 500)
    return xy


def segmentos(img, p):
    """Segmentos de LSD sobre lo pintado que, con la cámara p, van en dirección Norte-Sur dentro del lote."""
    lsd = cv2.createLineSegmentDetector()
    crudos = lsd.detect(mascara(img))[0]
    if crudos is None:
        return None
    xs, ys = np.meshgrid(np.arange(-300, 2940, 20.0), np.arange(-300, 4830, 20.0))
    rejilla = np.column_stack([xs.ravel(), ys.ravel(), np.zeros(xs.size)])
    q, prof = proyectar(p, rejilla)
    q[prof <= 100] = 1e9
    a, b, piso = [], [], []
    for x1, y1, x2, y2 in crudos.reshape(-1, 4):
        largo = math.hypot(x2 - x1, y2 - y1)
        if largo < 14 or min(y1, y2) < 60:
            continue
        X, Y = rejilla[((q - ((x1 + x2) / 2, (y1 + y2) / 2)) ** 2).sum(1).argmin(), :2]
        if not (0 <= X <= LOTE[0] and 0 <= Y <= LOTE[1]):
            continue
        uv, pr_ = proyectar(p, np.array([[X, Y, 0.0], [X + 100, Y, 0.0], [X, Y + 100, 0.0]]))
        if pr_[0] > PROF_MAX:
            continue
        s = np.array([x2 - x1, y2 - y1]) / largo
        este, norte = uv[1] - uv[0], uv[2] - uv[0]
        ang_e = math.degrees(math.acos(min(1.0, abs(s @ este) / max(np.linalg.norm(este), 1e-9))))
        ang_n = math.degrees(math.acos(min(1.0, abs(s @ norte) / max(np.linalg.norm(norte), 1e-9))))
        if ang_e < 20 or ang_n > 30:
            continue
        a.append((x1, y1))
        b.append((x2, y2))
        piso.append((X, Y))
    return dict(a=np.array(a, float), b=np.array(b, float), piso=np.array(piso, float))


def residuos(p, datos, segs=None):
    """Píxeles: de cada tope a su proyección, de cada punto de fila a la fila proyectada y de cada extremo de segmento
    a la línea Norte-Sur que pasa por su punto medio."""
    r = []
    P = datos["puntos"]
    if len(P):
        uv, prof = proyectar(p, P[:, 2:])
        dif = uv - P[:, :2]
        dif[prof <= 0] = 500.0
        r.append(dif.ravel())
    for linea in datos["lineas"]:
        uv, prof = proyectar(p, linea["muestras"])
        uv = uv[prof > 50]
        if len(uv) < 2:
            r.append(np.full(len(linea["puntos"]), 500.0))
            continue
        a, ab = uv[:-1], uv[1:] - uv[:-1]
        q = linea["puntos"][:, None, :]
        t = np.clip(((q - a) * ab).sum(2) / np.maximum((ab ** 2).sum(1), 1e-9), 0, 1)
        r.append(np.sqrt(((q - (a + t[..., None] * ab)) ** 2).sum(2)).min(1))
    if segs is not None and len(segs["a"]):
        xy = al_piso(p, (segs["a"] + segs["b"]) / 2, segs["piso"])
        n = len(xy)
        q, _ = proyectar(p, np.concatenate([np.column_stack([xy[:, 0], xy[:, 1] - 80, np.zeros(n)]),
                                            np.column_stack([xy[:, 0], xy[:, 1] + 80, np.zeros(n)])]))
        d = q[n:] - q[:n]
        normal = np.column_stack([-d[:, 1], d[:, 0]]) / np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
        r += [((segs["a"] - q[:n]) * normal).sum(1), ((segs["b"] - q[:n]) * normal).sum(1)]
    return np.concatenate(r)


def ajustar(p0, datos, segs=None, iteraciones=200):
    """Levenberg-Marquardt con pesos de Huber y derivadas numéricas."""
    p = np.array(p0, float)
    lam = 1e-3

    def costo(r):
        w = np.where(np.abs(r) <= HUBER, 1.0, HUBER / np.maximum(np.abs(r), 1e-9))
        return w, (w * r * r).sum()

    for _ in range(iteraciones):
        r = residuos(p, datos, segs)
        w, c = costo(r)
        J = np.column_stack([(residuos(p + np.eye(11)[i] * PASOS[i], datos, segs) - r) / PASOS[i] for i in range(11)])
        A, g = J.T @ (J * w[:, None]), J.T @ (w * r)
        for _ in range(10):
            delta = -np.linalg.solve(A + lam * np.diag(np.diag(A) + 1e-9), g)
            if costo(residuos(p + delta, datos, segs))[1] < c:
                p, lam = p + delta, lam * 0.3
                break
            lam *= 10
        else:
            break
        if np.abs(delta).max() < 1e-6:
            break
    return p


def rms(r):
    return float(np.sqrt(np.mean(r ** 2))) if len(r) else 0.0


def cargar(c):
    lineas = []
    for linea in c["lineas"]:
        a, b = np.array(linea["a"], float), np.array(linea["b"], float)
        t = np.linspace(0, 1, max(2, int(np.linalg.norm(b - a) / 10)))
        lineas.append(dict(puntos=np.array(linea["puntos"], float), muestras=a + t[:, None] * (b - a)))
    return dict(puntos=np.array(c["puntos"], float).reshape(-1, 5), lineas=lineas)


def calibrar(img, c):
    datos = cargar(c)
    x, y, z, pitch, yaw, roll, fov = c["inicio"]
    arranques = [[x, y, z + dz, pitch, yaw, roll, fov + df, k1, 0.0, 0.0, 0.0]
                 for df, k1, dz in itertools.product((-10, 0, 10), (-0.3, -0.1, 0.0), (-100, 0, 100))]
    # 1) solo topes y filas, para tener con qué buscar los segmentos
    p = min((ajustar(a, datos, iteraciones=40) for a in arranques), key=lambda q: rms(residuos(q, datos)))
    p = ajustar(p, datos, iteraciones=200)
    # 2) con los segmentos Norte-Sur, dos vueltas (la segunda los vuelve a buscar con la cámara ya ajustada)
    for vuelta in range(2):
        segs = segmentos(img, p)
        inicios = arranques if vuelta == 0 else [p]
        p = min((ajustar(a, datos, segs, iteraciones=40) for a in inicios),
                key=lambda q: costo_total(q, datos, segs))
        p = ajustar(p, datos, segs, iteraciones=300)
    n_puntos = 2 * len(datos["puntos"])
    r = residuos(p, datos)
    rs = residuos(p, dict(puntos=np.zeros((0, 5)), lineas=[]), segs)
    return p, segs, dict(rms_topes_px=round(rms(r), 2), rms_puntos_px=round(rms(r[:n_puntos]), 2),
                         rms_lineas_px=round(rms(rs), 2), segmentos=int(len(segs["a"])))


def costo_total(p, datos, segs):
    r = residuos(p, datos, segs)
    return float(np.where(np.abs(r) <= HUBER, r * r, 2 * HUBER * np.abs(r) - HUBER ** 2).sum())


# ---------------------------------------------------------------- control
def dibujar_control(img, p, c, segs):
    d = img.copy()
    for puesto in pr.mapa_puestos_reales():
        x0, y0, x1, y1 = puesto["rect"]
        uv, prof = proyectar(p, np.array([[x0, y0, 0], [x1, y0, 0], [x1, y1, 0], [x0, y1, 0]], float))
        if (prof > 100).all():
            cv2.polylines(d, [uv.round().astype(np.int32)], True, (0, 255, 0), 1, cv2.LINE_AA)
    for a, b in zip(segs["a"], segs["b"]):
        cv2.line(d, tuple(np.int32(a)), tuple(np.int32(b)), (0, 0, 255), 2)
    datos = cargar(c)
    for u, v, *mundo in datos["puntos"]:
        q, _ = proyectar(p, np.array([mundo]))
        cv2.drawMarker(d, (int(u), int(v)), (0, 255, 255), cv2.MARKER_CROSS, 9, 1)
        cv2.circle(d, tuple(np.int32(q[0])), 3, (255, 0, 255), -1)
    for linea in datos["lineas"]:
        for u, v in linea["puntos"]:
            cv2.drawMarker(d, (int(u), int(v)), (255, 255, 0), cv2.MARKER_TILTED_CROSS, 7, 1)
    return d


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--camara", help="solo esta cámara (por defecto, todas las de correspondencias_reales.json)")
    ap.add_argument("--sin-guardar", action="store_true", help="no tocar camaras_reales.json")
    args = ap.parse_args()
    corr = {k: v for k, v in json.loads(CORRESPONDENCIAS.read_text(encoding="utf-8")).items() if not k.startswith("_")}
    camaras = json.loads(ARCHIVO.read_text(encoding="utf-8")) if ARCHIVO.exists() else {}
    SALIDA.mkdir(parents=True, exist_ok=True)
    for nombre, c in corr.items():
        if args.camara and nombre != args.camara:
            continue
        ruta = RAIZ / c["fondo"]
        if ruta.exists():
            img = cv2.resize(cv2.imread(str(ruta)), (ANCHO, ALTO), interpolation=cv2.INTER_AREA)
        else:
            img = fondo_video(RAIZ / c["video"])
            cv2.imwrite(str(ruta), img)
        p, segs, error = calibrar(img, c)
        print(f"{nombre}: topes {error['rms_puntos_px']} px, topes y filas {error['rms_topes_px']} px, "
              f"{error['segmentos']} segmentos Norte-Sur {error['rms_lineas_px']} px")
        print("  " + ", ".join(f"{n}={v:.3f}" for n, v in zip(NOMBRES, p)))
        cv2.imwrite(str(SALIDA / f"control_{nombre}.jpg"), dibujar_control(img, p, c, segs))
        anterior = camaras.get(nombre, {})
        camaras[nombre] = dict(ubicacion=[round(float(v), 1) for v in p[:3]], rotacion=[round(float(v), 3) for v in p[3:6]],
                               fov_h=round(float(p[6]), 3), k1=round(float(p[7]), 4), k2=round(float(p[8]), 4),
                               cx=round(float(p[9]), 2), cy=round(float(p[10]), 2),
                               parecida=anterior.get("parecida", ""), oclusion=anterior.get("oclusion", []),
                               rms_topes_px=error["rms_topes_px"], rms_lineas_px=error["rms_lineas_px"],
                               segmentos=error["segmentos"], notas=anterior.get("notas", ""))
    if not args.sin_guardar:
        ARCHIVO.write_text(json.dumps(camaras, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"Guardado en {ARCHIVO}")


if __name__ == "__main__":
    main()
