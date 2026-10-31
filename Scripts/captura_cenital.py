"""Captura cenital del lote, rectificada al plano 2D de referencia y comparada con él.

Uso: pipeline\\.venv\\Scripts\\python.exe Scripts\\captura_cenital.py docs/capturas/fase1

La cámara del visor mira exactamente hacia abajo (pitch -90) sobre una escena casi plana, así que la
imagen del piso es una proyección ortográfica escalada: se rectifica con una transformación afín
calculada de la pose y el FOV de la cámara. Genera:
  <prefijo>_cenital.png       captura rectificada, Norte arriba, misma escala que el plano
  <prefijo>_comparacion.png   plano de referencia | captura | superposición (contornos del plano)
e imprime cuánto coinciden las líneas amarillas de la captura con las del plano.
"""
import math
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from layout_parqueadero import build_layout  # noqa: E402
from unreal_mcp import Unreal  # noqa: E402
from verificar_parqueadero import dibujar_plano  # noqa: E402

PX_POR_CM = 0.25    # escala del plano de referencia
MARGEN_PX = 40      # margen del plano (igual que dibujar_plano)
HOLGURA_CM = 60     # margen alrededor del lote en la captura


def mascara_amarilla(img):
    """Píxeles amarillos aunque estén lavados por la autoexposición: rojo y verde claramente sobre el azul."""
    b, g, r = (img[..., i].astype(np.int16) for i in range(3))
    return (((r + g) // 2 - b > 25) & (r > 150) & (abs(r - g) < 60)).astype(np.uint8) * 255


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("prefijo", nargs="?", default="docs/capturas/fase1")
    ap.add_argument("--sin-marcadores", action="store_true", help="oculta los planos de los puestos durante la captura")
    args = ap.parse_args()
    prefijo = Path(args.prefijo)
    prefijo.parent.mkdir(parents=True, exist_ok=True)
    d = build_layout()
    lx, ly = d["lote"]
    xc, yc = lx / 2, ly / 2

    # Cámara con yaw 0 mirando abajo: arriba en pantalla = +X, derecha = +Y. El lado largo del lote (Y)
    # queda a lo ancho de la imagen, que es donde hay más píxeles; después se rota para dejar el Norte arriba.
    u = Unreal()
    tmp = prefijo.with_name(prefijo.name + "_cruda.png")
    aspecto = 1.885  # ancho/alto aproximado del visor; se corrige con la imagen real abajo
    h = max((ly + 2 * HOLGURA_CM) / 2, (lx + 2 * HOLGURA_CM) * aspecto / 2) / math.tan(math.radians(45))
    if args.sin_marcadores:
        from capturar_vistas import marcadores_visibles
        marcadores_visibles(u, False)
    try:
        meta = u.capturar(tmp, ubicacion=(xc, yc, h), rotacion=(-90, 0, 0), ancho=None)
    finally:
        if args.sin_marcadores:
            marcadores_visibles(u, True)
    cruda = cv2.imread(str(tmp))
    tmp.unlink()
    alto_img, ancho_img = cruda.shape[:2]
    f = (ancho_img / 2) / math.tan(math.radians(meta["cameraFOV"] / 2))   # FOV horizontal
    if (lx + 2 * HOLGURA_CM) / 2 * f / h > alto_img / 2:
        print("Aviso: el lote no cabe entero en vertical; ajusta HOLGURA_CM o el tamaño del visor")

    # Afín mundo -> imagen cruda: u = W/2 + f (Y - yc)/h ; v = H/2 - f (X - xc)/h
    def a_cruda(x, y):
        return ancho_img / 2 + f * (y - yc) / h, alto_img / 2 - f * (x - xc) / h

    def a_plano(x, y):
        return MARGEN_PX + x * PX_POR_CM, MARGEN_PX + y * PX_POR_CM

    puntos = [(0, 0), (lx, 0), (0, ly)]
    A = cv2.getAffineTransform(np.float32([a_cruda(*p) for p in puntos]), np.float32([a_plano(*p) for p in puntos]))
    tam = (int(lx * PX_POR_CM) + 2 * MARGEN_PX, int(ly * PX_POR_CM) + 2 * MARGEN_PX)
    cenital = cv2.warpAffine(cruda, A, tam, flags=cv2.INTER_AREA)
    cv2.imwrite(str(prefijo.with_name(prefijo.name + "_cenital.png")), cenital)

    ref_path = prefijo.with_name(prefijo.name + "_plano_referencia.png")
    dibujar_plano(d, ref_path, PX_POR_CM, MARGEN_PX)
    ref = cv2.imread(str(ref_path))

    # Coincidencia de líneas amarillas (con 1 px de tolerancia por el antialiasing).
    m_ref, m_cap = mascara_amarilla(ref), mascara_amarilla(cenital)
    k = np.ones((3, 3), np.uint8)
    cobertura = (cv2.bitwise_and(m_ref, cv2.dilate(m_cap, k)) > 0).sum() / max((m_ref > 0).sum(), 1)
    precision = (cv2.bitwise_and(m_cap, cv2.dilate(m_ref, k)) > 0).sum() / max((m_cap > 0).sum(), 1)

    superpuesta = cenital.copy()
    for r in d["lineas"] + d["topes"] + [s["rect"] for s in d["puestos"]]:
        p0, p1 = a_plano(r[0], r[1]), a_plano(r[2], r[3])
        cv2.rectangle(superpuesta, tuple(map(round, p0)), tuple(map(round, p1)), (255, 0, 255), 1)
    sep = np.full((tam[1], 8, 3), 255, np.uint8)
    comp = np.hstack([ref, sep, cenital, sep, superpuesta])
    for i, txt in enumerate(["Plano de referencia (apendice A)", "Captura cenital rectificada", "Captura + contornos del plano"]):
        cv2.putText(comp, txt, (10 + i * (tam[0] + 8), tam[1] - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 1)
    cv2.imwrite(str(prefijo.with_name(prefijo.name + "_comparacion.png")), comp)

    print(f"Camara: altura {h / 100:.1f} m, FOV {meta['cameraFOV']:.1f}, imagen {ancho_img}x{alto_img}, "
          f"{f / h * 100:.1f} px/m")
    print(f"Lineas amarillas: {cobertura:.1%} del plano aparecen en la captura; "
          f"{precision:.1%} de lo amarillo capturado cae sobre lineas del plano")


if __name__ == "__main__":
    main()
