"""Árboles invisibles al Este del lote que dan la sombra de la mañana del video real (2026-11-11).

A las 07:00 (clips "cam1 (1).mp4" y "cam3 (1).mp4", 2026-11-09) media mitad del lote está a la sombra de árboles altos
que quedan al Este, fuera del cuadro de las cámaras. Los árboles de "Fondo" (generar_fondo.py) están puestos al azar y
sombreaban otras zonas. Este script:

1. Saca el fondo de cada clip (mediana de cuadros, sin motos ni gente) y clasifica el piso visto desde arriba en sol
   o sombra con las dos cámaras calibradas (umbral de Otsu en el logaritmo de la luminancia, por cámara). Donde las
   cámaras no coinciden queda sin dato.
2. Calcula la sombra que ya dan los 12 árboles de Camilo (copas como elipsoides).
3. Escoge, con un ajuste voraz, árboles de las mallas de los 12 (escala 0,7 a 1,6) entre 2 y 16 m al Este del lote o
   al Noreste, cuya sombra a la hora del clip cubra la sombra real que falta sin oscurecer lo que en el video está al
   sol (cada píxel al sol cubierto cuesta LAMBDA píxeles de sombra).

Escribe Scripts/datos/sombras_este.json (malla, posición, escala y giro de cada árbol); generar_fondo.py los pone
invisibles, solo para las sombras. Con --hoja deja runs/reales/sombras/ajuste.png (real, antes y después).

Uso (sin editor): pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\sombras_este.py [--hoja]
"""
import datetime as dt
import heapq
import json
import math
import random
import sys
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "pipeline"))
sys.path.insert(0, str(RAIZ / "Scripts"))
import modelo_camara as mc  # noqa: E402
import sol  # noqa: E402
from entorno_parqueadero import arboles  # noqa: E402
from layout_parqueadero import build_layout  # noqa: E402

CLIPS = {"A": ("cam1", "grabacionesReales/cam1 (1).mp4"), "C": ("cam3", "grabacionesReales/cam3 (1).mp4")}
HORA = dt.datetime(2026, 11, 9, 7, 0)     # los clips empiezan a las 06:59:49 y 06:59:51
TRABAJO = RAIZ / "runs" / "reales" / "sombras"
SALIDA = RAIZ / "Scripts" / "datos" / "sombras_este.json"
PASO = 20                    # cm por píxel del mapa
MARGEN = 200                 # se mide el piso hasta 2 m fuera del lote
DIST_MAX = 4500              # cm de la cámara: más lejos el píxel del piso es demasiado grande
BANDA_ESTE = (200, 1600)     # cm al Este del borde del lote donde pueden ir los árboles
NORESTE = dict(x=(1400, 200), y=(-1500, -300))   # x desde 14 m hasta 2 m pasado el borde Este; y al Norte del lote
PASO_CANDIDATOS = 7          # píxeles (1,4 m) entre posiciones candidatas
ESCALAS = (0.7, 1.0, 1.3, 1.6)
LAMBDA = 2.5                 # costo de oscurecer un píxel que en el video está al sol
GANANCIA_MIN = 40            # píxeles (1,6 m²): por debajo deja de agregar árboles
SEPARACION = 250             # cm mínimos entre troncos
SEMILLA = 11


def mediana(cam):
    """Fondo del clip de la cámara (cache en runs/reales/sombras)."""
    real, video = CLIPS[cam]
    ruta = TRABAJO / f"mediana_{real}_0700.png"
    if not ruta.exists():
        import calibrar_reales
        TRABAJO.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(ruta), calibrar_reales.fondo_video(RAIZ / video, n=40))
    return cv2.imread(str(ruta))


class Rejilla:
    def __init__(self, lx, ly):
        self.x0, self.y0 = -MARGEN, NORESTE["y"][0] - 400
        self.x1, self.y1 = lx + BANDA_ESTE[1] + 400, ly + 2500
        self.xs = np.arange(self.x0, self.x1, PASO) + PASO / 2
        self.ys = np.arange(self.y0, self.y1, PASO) + PASO / 2
        self.X, self.Y = np.meshgrid(self.xs, self.ys)
        self.lote = (self.X >= -MARGEN) & (self.X <= lx + MARGEN) & (self.Y >= -MARGEN) & (self.Y <= ly + MARGEN)

    def indice(self, x, y):
        return int((y - self.y0) // PASO), int((x - self.x0) // PASO)


def observar(r):
    """+1 sombra, -1 sol, 0 sin dato, sobre la rejilla."""
    tapadas = json.loads((RAIZ / "pipeline" / "camaras_reales.json").read_text(encoding="utf-8"))
    votos, n = np.zeros(r.X.shape, np.float32), np.zeros(r.X.shape, np.float32)
    pts = np.stack([r.X[r.lote], r.Y[r.lote], np.zeros(r.lote.sum())], 1)
    for cam, (real, _) in CLIPS.items():
        img = mediana(cam).astype(np.float32) / 255
        lum = cv2.GaussianBlur(np.where(img <= 0.04045, img / 12.92, ((img + 0.055) / 1.055) ** 2.4).mean(2), (0, 0), 2.5)
        tapada = np.zeros(lum.shape, np.uint8)
        if tapadas[real].get("oclusion"):
            cv2.fillPoly(tapada, [np.int32(tapadas[real]["oclusion"])], 1)
        m = mc.modelo(cam)
        c = m.camara(*mc.pose_real(real))
        uv, prof = c.proyectar(pts)
        uv = m.lente.distorsionar(uv)
        ok = (prof > 1) & (uv[:, 0] > 2) & (uv[:, 0] < lum.shape[1] - 3) & (uv[:, 1] > 40) & (uv[:, 1] < lum.shape[0] - 3)
        ok &= np.hypot(pts[:, 0] - c.c[0], pts[:, 1] - c.c[1]) < DIST_MAX
        xi = np.clip(np.round(uv[:, 0] - 0.5).astype(int), 0, lum.shape[1] - 1)
        yi = np.clip(np.round(uv[:, 1] - 0.5).astype(int), 0, lum.shape[0] - 1)
        ok &= tapada[yi, xi] == 0
        lg = np.log(np.maximum(lum[yi[ok], xi[ok]], 1e-4))
        u8 = np.clip((lg - lg.min()) / (lg.max() - lg.min()) * 255, 0, 255).astype(np.uint8)
        t, _ = cv2.threshold(u8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        sombra = (u8 < t).astype(np.float32)
        v, k = np.zeros(len(pts), np.float32), np.zeros(len(pts), np.float32)
        v[ok], k[ok] = sombra, 1
        votos[r.lote] += v
        n[r.lote] += k
    obs = np.zeros(r.X.shape, np.int8)
    visto = n > 0
    frac = np.where(visto, votos / np.maximum(n, 1), 0.5)
    obs[visto & (frac > 0.75)] = 1
    obs[visto & (frac < 0.25)] = -1
    return obs


def copa(arbol, escala=1.0):
    """(alto del centro, radio horizontal, semieje vertical) de la copa, en cm."""
    return ((arbol["alto"] + arbol["ramas"]) / 2 * escala, arbol["radio"] * escala, (arbol["alto"] - arbol["ramas"]) / 2 * escala)


def elipse(X, Y, x, y, cz, rh, rv, elev, az):
    """Máscara de la sombra en el piso (puntos X, Y) de una copa elipsoidal con centro (x, y, cz): una elipse
    alargada en la dirección del sol, corrida cz / tan(elev) desde el tronco."""
    ux, uy = math.sin(math.radians(az)), -math.cos(math.radians(az))      # hacia el sol (+X Este, +Y Sur)
    corrida = cz / math.tan(math.radians(elev))
    gx, gy = x - corrida * ux, y - corrida * uy
    t2 = math.tan(math.radians(elev)) * rh / rv
    s2 = t2 / math.hypot(1.0, t2)
    a = ((X - gx) * ux + (Y - gy) * uy) * s2 / rh
    b = (-(X - gx) * uy + (Y - gy) * ux) / rh
    return a * a + b * b < 1.0


def sombra_copa(r, x, y, cz, rh, rv, elev, az):
    return elipse(r.X, r.Y, x, y, cz, rh, rv, elev, az)


def plantilla(cz, rh, rv, elev, az):
    """Desplazamientos (filas, columnas) de la sombra respecto al píxel del tronco."""
    t2 = math.tan(math.radians(elev)) * rh / rv
    alcance = cz / math.tan(math.radians(elev)) + rh * math.hypot(1.0, t2) / t2 + rh
    ext = int(alcance / PASO) + 2
    d = np.arange(-ext, ext + 1, dtype=float) * PASO
    DX, DY = np.meshgrid(d, d)
    ii, jj = np.nonzero(elipse(DX, DY, 0.0, 0.0, cz, rh, rv, elev, az))
    return ii - ext, jj - ext


def ajustar(r, obs, elev, az, lx, ly):
    base = np.zeros(r.X.shape, bool)
    propios = arboles()
    for a in propios:
        base |= sombra_copa(r, a["x"], a["y"], *copa(a), elev, az)
    peso = np.where(obs > 0, 1.0, np.where(obs < 0, -LAMBDA, 0.0)).astype(np.float32).ravel()
    cubierto = base.ravel().copy()
    formas = [(a, s, plantilla(*copa(a, s), elev, az)) for a in propios for s in ESCALAS]
    posiciones = []
    for j in range(0, len(r.xs), PASO_CANDIDATOS):
        for i in range(0, len(r.ys), PASO_CANDIDATOS):
            x, y = r.xs[j], r.ys[i]
            este = lx + BANDA_ESTE[0] <= x <= lx + BANDA_ESTE[1]
            noreste = lx - NORESTE["x"][0] <= x < lx + NORESTE["x"][1] and NORESTE["y"][0] <= y <= NORESTE["y"][1]
            if (este or noreste) and all(math.hypot(x - a["x"], y - a["y"]) > SEPARACION for a in propios):
                posiciones.append((i, j))
    alto, ancho = r.X.shape
    candidatos = []
    for (i, j) in posiciones:
        for k, (_, _, (di, dj)) in enumerate(formas):
            ii, jj = di + i, dj + j
            ok = (ii >= 0) & (ii < alto) & (jj >= 0) & (jj < ancho)
            candidatos.append((i, j, k, (ii[ok] * ancho + jj[ok]).astype(np.int32)))

    def ganancia(idx):
        return float(peso[idx][~cubierto[idx]].sum())

    cola = [(-ganancia(c[3]), n) for n, c in enumerate(candidatos)]
    heapq.heapify(cola)
    elegidos, troncos = [], []
    while cola:
        g, n = heapq.heappop(cola)
        i, j, k, idx = candidatos[n]
        x, y = r.xs[j], r.ys[i]
        if any(math.hypot(x - tx, y - ty) < SEPARACION for tx, ty in troncos):
            continue
        g = ganancia(idx)
        if cola and g < -cola[0][0]:
            heapq.heappush(cola, (-g, n))
            continue
        if g < GANANCIA_MIN:
            break
        cubierto[idx] = True
        troncos.append((x, y))
        elegidos.append((x, y, k, g))
    return base, cubierto.reshape(r.X.shape), elegidos, formas


def resumen(obs, sombra, r):
    m = r.lote & (obs != 0)
    real = obs[m] > 0
    sim = sombra[m]
    return dict(sombra_real=round(float(real.mean()), 3), sombra_sim=round(float(sim.mean()), 3),
                acierto=round(float((real == sim).mean()), 3),
                sombra_real_cubierta=round(float(sim[real].mean()), 3), sol_real_oscurecido=round(float(sim[~real].mean()), 3))


def hoja(r, obs, base, final, elev, az, elegidos, formas):
    def pintar(m, titulo):
        img = np.full(r.X.shape + (3,), 128, np.uint8)
        img[obs > 0] = (110, 70, 40)
        img[obs < 0] = (170, 225, 245)
        if m is not None:
            img[m & (obs > 0)] = (60, 30, 10)
            img[m & (obs < 0)] = (40, 40, 220)          # sol real oscurecido: error
            img[m & (obs == 0)] = (90, 90, 90)
        lx, ly = build_layout()["lote"]
        p = lambda x, y: (int((x - r.x0) / PASO), int((y - r.y0) / PASO))   # noqa: E731
        cv2.rectangle(img, p(0, 0), p(lx, ly), (0, 0, 255), 1)
        for a in arboles():
            cv2.circle(img, p(a["x"], a["y"]), max(2, int(a["radio"] / PASO)), (0, 140, 0), 1)
        if m is not None and titulo.startswith("ajuste"):
            for x, y, k, _ in elegidos:
                cv2.circle(img, p(x, y), max(2, int(copa(formas[k][0], formas[k][1])[1] / PASO)), (0, 220, 255), 1)
        cv2.putText(img, titulo, (5, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        return img
    paneles = [pintar(None, f"video {HORA:%H:%M} (sol {elev:.0f} gr)"), pintar(base, "arboles de Camilo"),
               pintar(final, "ajuste")]
    sep = np.full((r.X.shape[0], 4, 3), 255, np.uint8)
    img = np.hstack([paneles[0], sep, paneles[1], sep, paneles[2]])
    TRABAJO.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(TRABAJO / "ajuste.png"), cv2.resize(img, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST))


def main():
    lx, ly = build_layout()["lote"]
    r = Rejilla(lx, ly)
    elev, az = sol.posicion(HORA)
    obs = observar(r)
    base, final, elegidos, formas = ajustar(r, obs, elev, az, lx, ly)
    rng = random.Random(SEMILLA)
    plan = []
    for x, y, k, g in elegidos:
        a, s, _ = formas[k]
        plan.append(dict(malla=f"/Game/Arboles/{a['nombre']}/SM_{a['nombre']}", x=round(float(x)), y=round(float(y)),
                         escala=s, yaw=round(rng.uniform(0, 360), 1), alto=round(a["alto"] * s), ganancia=round(g)))
    antes, despues = resumen(obs, base, r), resumen(obs, final, r)
    SALIDA.write_text(json.dumps(dict(hora=HORA.isoformat(), sol=[round(elev, 2), round(az, 2)], antes=antes,
                                      despues=despues, arboles=plan), indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Sol a las {HORA:%H:%M}: {elev:.1f} grados de alto, azimut {az:.1f}")
    print("Solo los árboles de Camilo:", antes)
    print(f"Con {len(plan)} árboles más:", despues)
    for p in plan:
        print(f"  {p['malla'].rsplit('_', 1)[-1]} x{p['escala']} ({p['x'] / 100:.1f}, {p['y'] / 100:.1f}) m, "
              f"{p['alto'] / 100:.1f} m de alto, ganancia {p['ganancia']}")
    if "--hoja" in sys.argv:
        hoja(r, obs, base, final, elev, az, elegidos, formas)
        print("Hoja en", TRABAJO / "ajuste.png")


if __name__ == "__main__":
    main()
