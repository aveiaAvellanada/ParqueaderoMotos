"""Sintetiza la textura del concreto del lote a partir de las estadísticas de la foto real (repetible, sin costuras).

Uso: pipeline\\.venv\\Scripts\\python.exe -I Scripts\\generar_textura_concreto.py

La foto del puesto (docs/referencias/concreto.png) muestra cemento liso beige grisáceo con poros y piedrecitas
oscuras dispersas; ninguna textura CC0 encontrada se parecía (gravel_embedded_concrete es un granulado denso).
Medido en la foto (~3,8 px/cm): cemento RGB (182, 172, 154) ±12,5; poros RGB (138, 128, 110), ~0,16 por cm²,
~11 % del área. Genera en Recursos/texturas/concreto_lote/ color.png, normal_dx.png y rugosidad.png de
2048 px para 2 x 2 m (~1 px por mm), con semilla fija.

Desde el 2026-11-11 el reparto por escalas sale del video de las cámaras reales (pasillos rectificados a 1 cm/px a las
13:00, real contra render): a la distancia de las cámaras el grano de milímetros se promedia y lo que se ve es la
variación de 2 a 15 cm (piedrecitas, desgaste) y las grietas finas; los manchones de ~20 cm eran más fuertes que en el
piso real. Por eso pesa más el ruido de 1,5 y 6 cm, hay más piedrecitas oscuras y claras de 6 a 18 mm y una red de
grietas. Segunda pasada (con la captura nueva: remapeos cúbicos y enfoque de cámara): el render seguía con ~0,7 del
grano de 2-5 cm del video, 1,2 veces el de 5-15 cm y 1,6 veces el de 15-50 cm; ahora el grueso del ruido es de 4-8 mm
(grano de 1-3 cm), con más contraste y el doble de piedrecitas.
"""
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "Recursos" / "texturas" / "concreto_lote"
N = 2048                         # px
LADO_CM = 200
PX_MM = N / (LADO_CM * 10)       # ~1,02 px por mm
SEMILLA = 7

CEMENTO_RGB = np.array([182, 172, 154], float)
CEMENTO_DESV = 12.5
POROS_RGB = np.array([112, 105, 93], float)   # más oscuro que la media medida: esa media incluye bordes borrosos
POROS_POR_CM2 = 0.30
POROS_DIAM_MM = (np.log(4.0), 0.55)   # lognormal: mediana 4 mm, p90 ~8 mm
PIEDRAS_POR_CM2 = 0.12                 # piedrecitas más grandes (6–18 mm): el moteado que se ve desde las cámaras
PIEDRAS_CLARAS_POR_CM2 = 0.06          # y algunas claras
GRIETAS = 7                            # grietas por baldosa de 2 x 2 m (con ramas)
POLVO_POR_CM2 = 0.35                   # puntitos oscuros finos (1–2 mm)
GRANOS_CLAROS_POR_CM2 = 0.06           # granos claros de arena (1–2,5 mm)
ESCALAS_CEMENTO = ((220, 0.14), (60, 0.2), (15, 0.25), (8, 1.0), (4, 0.5), (2.0, 0.35))   # (sigma en px ~ mm, peso)
CONTRASTE_CEMENTO = 1.82               # x CEMENTO_DESV: la foto de cerca subestima el moteado que ven las cámaras


def ruido_periodico(rng, sigma_px):
    """Ruido gaussiano filtrado en frecuencia (periódico): media 0, desviación 1."""
    blanco = rng.standard_normal((N, N))
    f = np.fft.fftfreq(N)
    fx, fy = np.meshgrid(f, f)
    filtro = np.exp(-2 * (np.pi * sigma_px) ** 2 * (fx ** 2 + fy ** 2))
    r = np.real(np.fft.ifft2(np.fft.fft2(blanco) * filtro))
    return (r - r.mean()) / (r.std() + 1e-9)


def manchas(rng, densidad_cm2, diam_mm, color_fn):
    """Dibuja elipses (con vuelta al borde) y devuelve (color acumulado, máscara 0..1)."""
    margen = 64
    lienzo = np.zeros((N + 2 * margen, N + 2 * margen, 3), np.float32)
    mascara = np.zeros((N + 2 * margen, N + 2 * margen), np.float32)
    n = int(densidad_cm2 * LADO_CM * LADO_CM)
    for _ in range(n):
        d = diam_mm() * PX_MM
        ax = max(d / 2, 0.6)
        ay = max(ax / rng.uniform(1.0, 2.2), 0.5)
        cx, cy = rng.uniform(0, N), rng.uniform(0, N)
        ang = rng.uniform(0, 180)
        color = color_fn()
        for ox in (0, -N, N):
            for oy in (0, -N, N):
                x, y = cx + ox + margen, cy + oy + margen
                if -margen < x < N + 3 * margen and -margen < y < N + 3 * margen:
                    centro = (int(round(x * 4)), int(round(y * 4)))
                    ejes = (max(int(round(ax * 4)), 1), max(int(round(ay * 4)), 1))
                    cv2.ellipse(mascara, centro, ejes, ang, 0, 360, 1.0, -1, cv2.LINE_AA, 2)
                    cv2.ellipse(lienzo, centro, ejes, ang, 0, 360, color.tolist(), -1, cv2.LINE_AA, 2)
    # Plegar el margen sobre el centro (la textura es periódica).
    m = mascara[margen:margen + N, margen:margen + N].copy()
    c = lienzo[margen:margen + N, margen:margen + N].copy()
    m = cv2.GaussianBlur(np.clip(m, 0, 1), (0, 0), 0.7)
    return c, m


def grietas(rng):
    """Red de grietas finas (periódica): máscara 0..1 de líneas quebradas de 1,5 a 4 mm, con ramas."""
    margen = 400
    lienzo = np.zeros((N + 2 * margen, N + 2 * margen), np.float32)

    def trazo(x, y, ang, largo_mm, ancho, nivel):
        pts = [(x, y)]
        paso = 6 * PX_MM
        for _ in range(int(largo_mm / 6)):
            ang += rng.normal(0, 0.35)
            x, y = x + paso * np.cos(ang), y + paso * np.sin(ang)
            pts.append((x, y))
            if nivel < 2 and rng.random() < 0.012:
                trazo(x, y, ang + rng.choice([-1, 1]) * rng.uniform(0.5, 1.2), largo_mm * rng.uniform(0.2, 0.5),
                      max(ancho * 0.7, 1.0), nivel + 1)
        for ox in (0, -N, N):
            for oy in (0, -N, N):
                p = np.int32([[(px + ox + margen) * 4, (py + oy + margen) * 4] for px, py in pts])
                cv2.polylines(lienzo, [p], False, 1.0, max(int(round(ancho)), 1), cv2.LINE_AA, 2)

    for _ in range(GRIETAS):
        trazo(rng.uniform(0, N), rng.uniform(0, N), rng.uniform(0, 2 * np.pi), rng.uniform(250, 1100),
              rng.uniform(1.5, 4.0) * PX_MM, 0)
    m = lienzo[margen:margen + N, margen:margen + N]
    return cv2.GaussianBlur(np.clip(m, 0, 1), (0, 0), 0.6)


def main():
    rng = np.random.default_rng(SEMILLA)
    SALIDA.mkdir(parents=True, exist_ok=True)
    # Cemento: varias escalas de ruido (manchas grandes, medias y grano fino) con leve variación de tono.
    lum = sum(peso * ruido_periodico(rng, sigma) for sigma, peso in ESCALAS_CEMENTO)
    lum = lum / lum.std() * CEMENTO_DESV * CONTRASTE_CEMENTO
    tono = ruido_periodico(rng, 150)
    color = CEMENTO_RGB[None, None, :] + lum[..., None] + tono[..., None] * np.array([2.5, 0.5, -2.5])
    altura = 0.25 * ruido_periodico(rng, 2.0) + 0.15 * ruido_periodico(rng, 12)

    def color_poro():
        return np.clip(POROS_RGB + rng.normal(0, 18) + rng.normal(0, 2, 3), 40, 200)

    c, m0 = manchas(rng, POLVO_POR_CM2, lambda: rng.uniform(1.0, 2.0), color_poro)
    color = color * (1 - m0[..., None]) + c * m0[..., None] / np.maximum(m0[..., None], 1e-3) * m0[..., None]
    c, m = manchas(rng, POROS_POR_CM2, lambda: rng.lognormal(*POROS_DIAM_MM), color_poro)
    color = color * (1 - m[..., None]) + c * m[..., None] / np.maximum(m[..., None], 1e-3) * m[..., None]
    altura -= 0.9 * m                                  # poros: pequeñas depresiones
    c, m2 = manchas(rng, PIEDRAS_POR_CM2, lambda: rng.uniform(6, 18), color_poro)
    color = color * (1 - m2[..., None]) + c * m2[..., None] / np.maximum(m2[..., None], 1e-3) * m2[..., None]
    altura += 0.5 * m2                                 # piedrecitas: un poco salientes
    c, m3 = manchas(rng, GRANOS_CLAROS_POR_CM2, lambda: rng.uniform(1.0, 2.5),
                    lambda: np.clip(np.array([214, 208, 196.0]) + rng.normal(0, 8), 0, 255))
    color = color * (1 - m3[..., None]) + c * m3[..., None] / np.maximum(m3[..., None], 1e-3) * m3[..., None]
    c, m4 = manchas(rng, PIEDRAS_CLARAS_POR_CM2, lambda: rng.uniform(6, 14),
                    lambda: np.clip(np.array([205, 198, 186.0]) + rng.normal(0, 10), 0, 255))
    color = color * (1 - m4[..., None]) + c * m4[..., None] / np.maximum(m4[..., None], 1e-3) * m4[..., None]
    g = grietas(rng)
    color = color * (1 - 0.6 * g[..., None])
    altura -= 1.2 * g

    color = np.clip(color, 0, 255).astype(np.uint8)
    cv2.imwrite(str(SALIDA / "color.png"), color[..., ::-1])

    # Normal (convención DirectX: verde invertido) a partir de la altura, con derivadas periódicas.
    fuerza = 2.0
    dx = (np.roll(altura, -1, 1) - np.roll(altura, 1, 1)) / 2 * fuerza
    dy = (np.roll(altura, -1, 0) - np.roll(altura, 1, 0)) / 2 * fuerza
    nrm = np.dstack([-dx, dy, np.ones_like(dx)])          # DirectX: Y hacia abajo en la imagen
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    cv2.imwrite(str(SALIDA / "normal_dx.png"), ((nrm * 0.5 + 0.5) * 255).astype(np.uint8)[..., ::-1])

    rug = 0.82 + 0.05 * ruido_periodico(rng, 30) + 0.03 * ruido_periodico(rng, 2) - 0.08 * m
    cv2.imwrite(str(SALIDA / "rugosidad.png"), (np.clip(rug, 0, 1) * 255).astype(np.uint8))
    print(f"Texturas en {SALIDA}: area oscura {float((m0 + m + m2).clip(0, 1).mean()):.1%}, "
          f"color medio RGB {color.reshape(-1, 3).mean(0).round(1)}")


if __name__ == "__main__":
    main()
