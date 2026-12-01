"""Tono del piso del lote medido en el video real (2026-11-11).

En el video el concreto del lote tiene zonas claras y oscuras de metros (parches, manchas, partes más gastadas): a las
13:00 la mediana del piso va de ~137 a ~182 según la zona, y en el render salía pareja (~150-160) porque M_Concreto solo
varía el tono con ruido (TAMANO_MACRO). Este script:

1. Toma el fondo de las 13:00 de cada cámara (y el de las 10:00 donde el de las 13:00 no ve el piso), tapa las motos del
   detector real (desgaste_lineas.motos), lo que tapa el techo de la caseta, la fecha, las líneas y los topes.
2. Proyecta una rejilla de PASO cm del piso con la calibración real y lee el color en lineal (imagen suavizada). Quita
   las sombras y lo muy claro: lo que queda por debajo de SOMBRA o por encima de CLARO veces la mediana local (VECINDAD).
3. Divide cada canal por la mediana del piso de esa cámara (así no importa la exposición ni el balance de cada una),
   promedia las cámaras donde las dos ven la celda, rellena lo no visto con la media de alrededor (cada vez más amplia)
   y suaviza un poco.

Escribe Scripts/datos/piso_lote.png: el mismo cuadrado de LADO_MAPA_DESGASTE cm que desgaste_lineas.png, con el factor
de cada canal entre 0 y 2 (RGB = factor / 2) y A = 255 dentro del lote. M_Concreto multiplica su color por ese factor
donde UsarMapaPiso = 1 (MI_Concreto) en vez del ruido de tono. Con --hoja deja runs/reales/piso/hoja.png.

Uso (sin editor): pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\piso_lote.py [--hoja]
"""
import json
import sys
import warnings
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "pipeline"))
sys.path.insert(0, str(RAIZ / "Scripts"))
import modelo_camara as mc  # noqa: E402
from desgaste_lineas import ALTO_SELLO, CAMARAS, fondo, motos  # noqa: E402
from generar_materiales import LADO_MAPA_DESGASTE  # noqa: E402
from layout_parqueadero import build_layout  # noqa: E402

CLIPS = (3, 2)                  # 13:00; el de las 10:00 solo donde el de las 13:00 no ve (a las 07:00 hay sombra)
SALIDA = RAIZ / "Scripts" / "datos" / "piso_lote.png"
HOJA = RAIZ / "runs" / "reales" / "piso" / "hoja.png"
PASO = 20                       # cm por celda de la rejilla
DIST_MAX = 3500                 # cm de la cámara
DESENFOQUE = 0.7                # px: suaviza el agregado sin traer la pintura de al lado
MARGEN_LINEA = 25               # cm alrededor de cada línea que no se miran
MARGEN_TOPE = 40                # cm alrededor de cada tope (y su sombra)
VECINDAD = 15                   # celdas (3 m) de la mediana local
SOMBRA, CLARO = 0.7, 1.5        # fuera de este rango (veces la mediana local) no es piso al sol
SOMBRA_GLOBAL = 0.65            # ni por debajo de esto veces la mediana de la cámara (sombras de árboles grandes)
RANGO = (0.6, 1.4)              # factor por canal, como mucho
SUAVIZAR = 0.75                 # celdas
PX_MAPA = 256


def rejilla(lote):
    xs = np.arange(PASO / 2, lote[0], PASO)
    ys = np.arange(PASO / 2, lote[1], PASO)
    return np.meshgrid(xs, ys)


def libre_de_pintura(d, X, Y):
    """Celdas lejos de líneas y topes."""
    ok = np.ones(X.shape, bool)
    for rects, margen in ((d["lineas"], MARGEN_LINEA), (d["topes"], MARGEN_TOPE)):
        for x0, y0, x1, y1 in rects:
            ok &= ~((X > x0 - margen) & (X < x1 + margen) & (Y > y0 - margen) & (Y < y1 + margen))
    return ok


def mediana_local(valor, valido):
    """Mediana de los válidos en una ventana de VECINDAD celdas (aprox.: media de los válidos sin los extremos)."""
    v = np.where(valido, valor, np.nan)
    pad = VECINDAD // 2
    p = np.pad(v, pad, constant_values=np.nan)
    ventanas = np.lib.stride_tricks.sliding_window_view(p, (VECINDAD, VECINDAD))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)       # ventanas sin ningún válido
        return np.nanmedian(ventanas.reshape(*v.shape, -1), axis=2)


def observar(d, X, Y, base):
    """Factor RGB por celda (NaN donde no se vio) por cámara."""
    calib = json.loads((RAIZ / "pipeline" / "camaras_reales.json").read_text(encoding="utf-8"))
    pts = np.stack([X.ravel(), Y.ravel(), np.zeros(X.size)], 1)
    por_cam = {}
    for cam, real in CAMARAS.items():
        m = mc.modelo(cam)
        c = m.camara(*mc.pose_real(real))
        uv, prof = c.proyectar(pts)
        uv = m.lente.distorsionar(uv)
        tapada = np.zeros((720, 1280), np.uint8)
        if calib[real].get("oclusion"):
            cv2.fillPoly(tapada, [np.int32(calib[real]["oclusion"])], 1)
        rgb = np.full((X.size, 3), np.nan, np.float32)
        for clip in CLIPS:
            img = fondo(real, clip)
            alto, ancho = img.shape[:2]
            x = img.astype(np.float32) / 255
            lin = cv2.GaussianBlur(np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4), (0, 0), DESENFOQUE)
            mo = motos(img)
            ok = (prof > 1) & (uv[:, 0] > 2) & (uv[:, 0] < ancho - 3) & (uv[:, 1] > ALTO_SELLO) & (uv[:, 1] < alto - 3)
            ok &= np.hypot(pts[:, 0] - c.c[0], pts[:, 1] - c.c[1]) < DIST_MAX
            ok &= base.ravel()
            yi = np.clip(np.round(uv[:, 1] - 0.5).astype(int), 0, alto - 1)
            xi = np.clip(np.round(uv[:, 0] - 0.5).astype(int), 0, ancho - 1)
            ok &= (tapada[yi, xi] == 0) & (mo[yi, xi] == 0)
            val = lin[yi, xi][:, ::-1]                                # RGB
            lum = val.mean(1).reshape(X.shape)
            local = mediana_local(lum, ok.reshape(X.shape))
            with np.errstate(invalid="ignore"):
                ok &= ((lum > SOMBRA * local) & (lum < CLARO * local)).ravel()
                ok &= lum.ravel() > SOMBRA_GLOBAL * np.median(lum.ravel()[ok])
            nuevo = np.isnan(rgb[:, 0]) & ok
            rgb[nuevo] = val[nuevo] / np.median(val[ok], axis=0)      # mediana de la cámara en ese clip
        por_cam[cam] = rgb.reshape(*X.shape, 3)
    return por_cam


def rellenar(f, valido):
    """Rellena lo no visto con la media ponderada de alrededor, cada vez más amplia."""
    f = np.where(valido[..., None], f, 0).astype(np.float32)
    w = valido.astype(np.float32)
    for sigma in (2, 5, 12, 30):
        s = cv2.GaussianBlur(f * w[..., None], (0, 0), sigma)
        n = cv2.GaussianBlur(w, (0, 0), sigma)
        falta = w == 0
        relleno = s / np.maximum(n, 1e-6)[..., None]
        f[falta & (n > 0.05)] = relleno[falta & (n > 0.05)]
        w = np.where(falta & (n > 0.05), 1.0, w)
    f[w == 0] = 1.0
    return f


def main():
    d = build_layout()
    lote = d["lote"]
    X, Y = rejilla(lote)
    base = libre_de_pintura(d, X, Y)
    por_cam = observar(d, X, Y, base)
    pila = np.stack(list(por_cam.values()))
    with np.errstate(invalid="ignore"):
        visto = np.isfinite(pila[..., 0])
        f = np.nansum(np.nan_to_num(pila) * visto[..., None], axis=0) / np.maximum(visto.sum(0), 1)[..., None]
    valido = visto.any(0)
    f = rellenar(f, valido)
    f = cv2.GaussianBlur(f, (0, 0), SUAVIZAR)
    f = np.clip(f / np.median(f.reshape(-1, 3), axis=0), *RANGO)
    lum = f.mean(2)
    print(f"Piso visto en el {valido.mean():.0%} del lote (celdas de {PASO} cm); factor de luminancia p5 {np.percentile(lum, 5):.2f}, "
          f"p50 {np.percentile(lum, 50):.2f}, p95 {np.percentile(lum, 95):.2f}")
    # Al mapa: cuadrado de LADO_MAPA_DESGASTE cm, píxel (i, j) = celda en (j + 0,5, i + 0,5) * escala.
    escala = LADO_MAPA_DESGASTE / PX_MAPA
    ji = (np.arange(PX_MAPA) + 0.5) * escala
    mx, my = np.meshgrid(ji / PASO - 0.5, ji / PASO - 0.5)
    dentro = (mx * PASO < lote[0]) & (my * PASO < lote[1])
    canales = [cv2.remap(f[..., k].astype(np.float32), mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_REPLICATE) for k in range(3)]
    bgra = np.zeros((PX_MAPA, PX_MAPA, 4), np.uint8)
    for k, ch in enumerate(canales):                 # RGB -> BGR
        bgra[..., 2 - k] = np.round(np.clip(ch / 2, 0, 1) * 255).astype(np.uint8)
    bgra[..., 3] = np.where(dentro, 255, 0).astype(np.uint8)
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(SALIDA), bgra)
    print(f"Escrito {SALIDA.relative_to(RAIZ)}")
    if "--hoja" in sys.argv:
        HOJA.parent.mkdir(parents=True, exist_ok=True)
        vista = np.clip((lum - 0.6) / 0.8 * 255, 0, 255).astype(np.uint8)
        vista = cv2.applyColorMap(cv2.resize(vista, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST), cv2.COLORMAP_VIRIDIS)
        vista[cv2.resize((~valido).astype(np.uint8), None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST) > 0] //= 2
        cv2.imwrite(str(HOJA), vista)
        print(f"Hoja: {HOJA.relative_to(RAIZ)} (Norte arriba; oscurecido = no visto, relleno)")


if __name__ == "__main__":
    main()
