"""Anotación automática de las motos (sección 8 de la especificación): cámara, geometría y cajas YOLO.

- Caja: los vértices reales del mesh de cada moto (no su caja global), llevados al mundo con la misma
  colocación que usa poblar_motos.py y proyectados con el modelo de la cámara (modelo_camara: pose, FOV, centro
  óptico y lente de la cámara real); se recorta al borde de la imagen final.
- Visibilidad: la máscara que captura Unreal (M_MascaraMotos, generar_mascaras.py) trae en el canal rojo el
  stencil de la moto que se ve en cada píxel y en el verde el de la moto más cercana aunque la tape el
  escenario. Sobre la silueta proyectada de la moto: fracción visible = (píxeles con su stencil en rojo) /
  (píxeles donde hay alguna moto en verde + píxeles de la silueta fuera de la imagen). Así cuentan igual lo
  que tapa otra moto, un árbol o la caseta y lo que queda fuera del cuadro, y el borde de más que deja la
  silueta rasterizada (donde el verde es 0) no cuenta.
- Filtros: se anota la moto si se ve al menos VISIBLE_MIN de ella y su caja recortada mide al menos
  LADO_MIN_PX por lado; las demás quedan en los metadatos con el motivo.

Geometría: Recursos/motos_obj/<modelo>/modelo.obj (gltf_a_obj.py), con los vértices agrupados en una rejilla
de 1 cm (caja) y de 3 cm (silueta). Se guarda en geometria.npz junto al OBJ. El importador de OBJ de Unreal
invierte Y, así que en el marco del mesh un vértice (x, y, z) del OBJ queda en (x, -y, z).
"""
import math
import sys
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "Scripts"))
from generar_mascaras import stencil  # noqa: E402
from poblar_motos import colocacion, ejes  # noqa: E402

ANCHO, ALTO = 1280, 720          # imagen final (16:9)
FOV_H = 98.0                     # modelo anterior al 2026-11-11 (recortar_captura); el actual es modelo_camara
VISIBLE_MIN = 0.30               # fracción mínima visible para anotar una moto
LADO_MIN_PX = 12                 # lado mínimo de la caja recortada
LUZ_MIN = 14                     # brillo medio (0-255) de lo visible de la moto: más oscura no se distingue de noche
REJILLA_CAJA_CM = 1.0
REJILLA_SILUETA_CM = 3.0
PROFUNDIDAD_MIN = 10.0           # cm delante de la cámara
OBJS = RAIZ / "Recursos" / "motos_obj"

_geometrias = {}


# --- geometría de los modelos ------------------------------------------------------------------
def _leer_obj(ruta):
    vertices, caras = [], []
    with open(ruta, "rb") as f:
        for linea in f:
            if linea.startswith(b"v "):
                vertices.append(linea[2:])
            elif linea.startswith(b"f "):
                idx = [int(p.split(b"/")[0]) for p in linea[2:].split()]
                caras.extend((idx[0], idx[i], idx[i + 1]) for i in range(1, len(idx) - 1))
    v = np.array(b" ".join(vertices).split(), dtype=np.float64).reshape(-1, 3)
    v[:, 1] *= -1.0                  # marco del mesh en Unreal
    return v, np.asarray(caras, dtype=np.int64) - 1


def _agrupar(v, caras, rejilla):
    """Agrupa los vértices en celdas de `rejilla` cm (centroide de cada celda) y rehace los triángulos."""
    _, inv = np.unique(np.floor(v / rejilla).astype(np.int64), axis=0, return_inverse=True)
    inv = inv.ravel()
    n = inv.max() + 1
    cuenta = np.bincount(inv, minlength=n)
    centro = np.stack([np.bincount(inv, weights=v[:, k], minlength=n) for k in range(3)], 1) / cuenta[:, None]
    t = inv[caras]
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    return centro.astype(np.float32), np.unique(np.sort(t, axis=1), axis=0).astype(np.int32)


def geometria(modelo):
    """{'caja': vértices (N, 3), 'silueta': vértices (M, 3), 'triangulos': (K, 3)} en el marco del mesh (cm)."""
    if modelo in _geometrias:
        return _geometrias[modelo]
    obj = OBJS / modelo / "modelo.obj"
    cache = obj.with_name("geometria.npz")
    if cache.exists() and cache.stat().st_mtime >= obj.stat().st_mtime:
        d = dict(np.load(cache))
    else:
        if not obj.exists():
            raise FileNotFoundError(f"Falta {obj}: ejecuta Scripts/importar_motos.py --solo-datos {modelo}")
        v, caras = _leer_obj(obj)
        caja, _ = _agrupar(v, caras, REJILLA_CAJA_CM)
        silueta, triangulos = _agrupar(v, caras, REJILLA_SILUETA_CM)
        d = dict(caja=caja, silueta=silueta, triangulos=triangulos)
        np.savez_compressed(cache, **d)
    _geometrias[modelo] = d
    return d


def al_mundo(vertices, moto, info):
    """Vértices del mesh (marco local) a coordenadas del mundo con la colocación de poblar_motos.py."""
    loc, rot = colocacion(moto, info)
    ex, ey, ez = (np.array(e) for e in ejes(rot["yaw"], rot["roll"]))
    return vertices[:, :1] * ex + vertices[:, 1:2] * ey + vertices[:, 2:3] * ez + np.array([loc["x"], loc["y"], loc["z"]])


# --- cámara ------------------------------------------------------------------------------------
class Camara:
    """Cámara de Unreal (ubicación en cm, rotación (pitch, yaw, roll) en grados) con FOV horizontal fijo.

    f y centro (distancia focal y centro óptico en píxeles) reemplazan a fov_h y al centro de la imagen: los usa
    modelo_camara para proyectar en un lienzo que no está centrado en el eje óptico."""

    def __init__(self, ubicacion, rotacion, ancho=ANCHO, alto=ALTO, fov_h=FOV_H, f=None, centro=None):
        p, y, r = (math.radians(a) for a in rotacion)
        cp, sp, cy, sy, cr, sr = math.cos(p), math.sin(p), math.cos(y), math.sin(y), math.cos(r), math.sin(r)
        # Ejes de FRotationMatrix: X adelante, Y derecha, Z arriba.
        self.adelante = np.array([cp * cy, cp * sy, sp])
        self.derecha = np.array([sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp])
        self.arriba = np.array([-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp])
        self.c = np.asarray(ubicacion, dtype=np.float64)
        self.ancho, self.alto = ancho, alto
        self.f = f if f is not None else (ancho / 2) / math.tan(math.radians(fov_h) / 2)
        self.cu, self.cv = centro if centro is not None else (ancho / 2, alto / 2)

    def proyectar(self, puntos):
        """(N, 3) en el mundo -> (N, 2) en píxeles (origen en la esquina superior izquierda) y profundidad."""
        d = np.asarray(puntos, dtype=np.float64) - self.c
        z = d @ self.adelante
        zs = np.where(z > 1e-6, z, 1e-6)
        u = self.cu + self.f * (d @ self.derecha) / zs
        v = self.cv - self.f * (d @ self.arriba) / zs
        return np.stack([u, v], 1), z


def recortar_captura(img, fov_visor, interpolacion=cv2.INTER_LINEAR):
    """Pasa una captura del visor (FOV horizontal fov_visor, cualquier tamaño) a ANCHO x ALTO con FOV_H.

    Modelo anterior al 2026-11-11 (cámaras centradas de 98°): la captura usa ahora modelo_camara.ModeloCamara.a_lienzo.
    Se conserva para los scripts de las figuras de docs/.

    Toma el rectángulo central que ve exactamente FOV_H en horizontal con relación 16:9 y lo escala. Falla si
    el visor no alcanza a cubrir ese alto (hay que subir el FOV del visor).
    """
    h, w = img.shape[:2]
    f_visor = (w / 2) / math.tan(math.radians(fov_visor) / 2)
    ancho_rec = 2 * f_visor * math.tan(math.radians(FOV_H) / 2)
    alto_rec = ancho_rec * ALTO / ANCHO
    if ancho_rec > w + 1e-6 or alto_rec > h + 1e-6:
        raise ValueError(f"El visor ({w}x{h}, FOV {fov_visor}) no cubre una vista {ANCHO}x{ALTO} con FOV {FOV_H}: "
                         f"hace falta un recorte de {ancho_rec:.0f}x{alto_rec:.0f}")
    s = ANCHO / ancho_rec
    m = np.array([[s, 0, ANCHO / 2 - 0.5 - s * (w / 2 - 0.5)], [0, s, ALTO / 2 - 0.5 - s * (h / 2 - 0.5)]])
    return cv2.warpAffine(img, m, (ANCHO, ALTO), flags=interpolacion, borderMode=cv2.BORDER_REPLICATE)


def fov_visor_necesario(ancho_visor, alto_visor, margen=0.5):
    """FOV horizontal mínimo del visor (más un margen) para que el recorte 16:9 con FOV_H quepa en alto."""
    t = math.tan(math.radians(FOV_H) / 2) * (ALTO / ANCHO) * (ancho_visor / alto_visor)
    return max(FOV_H, math.degrees(2 * math.atan(t))) + margen


# --- anotación ---------------------------------------------------------------------------------
def silueta(camara, vertices, triangulos, escala=1.0):
    """Silueta rasterizada de un mesh ya en el mundo: (lienzo uint8, origen (x, y) del lienzo en píxeles de
    la imagen final, escala). Ignora triángulos con algún vértice detrás de la cámara."""
    uv, z = camara.proyectar(vertices)
    t = triangulos[(z[triangulos] > PROFUNDIDAD_MIN).all(1)]
    if not len(t):
        return None
    pts = uv[t] * escala - 0.5                        # (K, 3, 2); OpenCV pone el entero en el centro del píxel
    x0, y0 = np.floor(pts.reshape(-1, 2).min(0)).astype(int) - 1
    x1, y1 = np.ceil(pts.reshape(-1, 2).max(0)).astype(int) + 2
    lienzo = np.zeros((y1 - y0, x1 - x0), np.uint8)
    cv2.fillPoly(lienzo, list(np.round((pts - (x0, y0)) * 4).astype(np.int32)), 1, cv2.LINE_8, 2)
    return lienzo, (x0 / escala, y0 / escala), escala


def adentro(uv, ancho, alto):
    """Fracción de los puntos que cae dentro de la imagen."""
    return float(((uv[:, 0] >= 0) & (uv[:, 1] >= 0) & (uv[:, 0] < ancho) & (uv[:, 1] < alto)).mean())


def anotar(camara, motos, catalogo, visible, cercana, lente=None, gris=None):
    """Anota las motos de una imagen.

    camara: la de modelo_camara (ModeloCamara.camara), que proyecta en el lienzo: la imagen sin distorsión, de
    camara.ancho x camara.alto. motos: lista del plan de escena (motos.plan_escena); visible / cercana: canales rojo y
    verde de la máscara en el lienzo (stencil de la moto que se ve / de la moto más cercana sin contar el escenario;
    0 = ninguna). lente: modelo_camara.Lente (del lienzo a la imagen final de lente.w x lente.h); las cajas salen en la
    imagen final, ya distorsionada, y lo que queda fuera de ella cuenta como no visible. La visibilidad se mide en la
    máscara, que no tiene distorsión. gris: el lienzo en grises, para descartar las motos que quedan en la oscuridad
    (de noche, lejos de los reflectores). Sin lente, la imagen final es el lienzo.
    Devuelve (anotadas, descartadas): anotadas con caja [x0, y0, x1, y1] en píxeles, caja YOLO normalizada y
    fracción visible; descartadas con el motivo. Las motos fuera del cuadro no aparecen.
    """
    anotadas, descartadas = [], []
    W, H = (lente.w, lente.h) if lente else (camara.ancho, camara.alto)        # imagen final
    for m in motos:
        info = catalogo[m["modelo"]]
        g = geometria(m["modelo"])
        uv, z = camara.proyectar(al_mundo(g["caja"], m, info))
        uv = uv[z > PROFUNDIDAD_MIN]
        if not len(uv):
            continue
        uvd = lente.distorsionar(uv) if lente else uv
        (x0, y0), (x1, y1) = uvd.min(0), uvd.max(0)
        if x1 <= 0 or y1 <= 0 or x0 >= W or y0 >= H:
            continue
        cx0, cy0 = max(x0, 0.0), max(y0, 0.0)
        cx1, cy1 = min(x1, float(W)), min(y1, float(H))
        # Caja en la máscara, sin distorsión, para las comprobaciones.
        (ux0, uy0), (ux1, uy1) = np.maximum(uv.min(0), 0.0), uv.max(0)
        ux1, uy1 = min(ux1, float(camara.ancho)), min(uy1, float(camara.alto))
        s = stencil(m["id"])
        sil = silueta(camara, al_mundo(g["silueta"], m, info), g["triangulos"])
        visibles = presentes = 0
        coincidencia = luz = None
        if sil:
            # Píxeles de la silueta: los de la imagen se miran en la máscara; los de fuera cuentan como moto.
            # El stencil se repite cada 255 motos, pero las que lo comparten están en otra fila del lote.
            lienzo, (ox, oy), _ = sil
            yy, xx = np.nonzero(lienzo)
            xx, yy = xx + int(ox), yy + int(oy)
            dentro = (xx >= 0) & (yy >= 0) & (xx < camara.ancho) & (yy < camara.alto)
            xx, yy = xx[dentro], yy[dentro]
            visibles = int((visible[yy, xx] == s).sum())
            presentes = int((cercana[yy, xx] != 0).sum() + (~dentro).sum())
            # Control: qué parte de los píxeles con su stencil (en su caja) cae en su silueta ensanchada 2 px.
            ix0, iy0, ix1, iy1 = int(ux0), int(uy0), int(math.ceil(ux1)), int(math.ceil(uy1))
            propios = visible[iy0:iy1, ix0:ix1] == s
            if propios.any():
                ancha = cv2.dilate(lienzo, np.ones((5, 5), np.uint8))
                py, px = np.nonzero(propios)
                lx, ly = px + ix0 - int(ox), py + iy0 - int(oy)
                ok = (lx >= 0) & (ly >= 0) & (lx < ancha.shape[1]) & (ly < ancha.shape[0])
                coincidencia = round(float(ancha[ly[ok], lx[ok]].sum()) / len(px), 3)
                if gris is not None:
                    luz = round(float(gris[iy0:iy1, ix0:ix1][propios].mean()), 1)
        fraccion = visibles / presentes if presentes else 0.0
        if lente:
            base = adentro(uv, camara.ancho, camara.alto)
            fraccion *= min(1.0, adentro(uvd, W, H) / base) if base else 0.0
        caja = [round(float(v), 2) for v in (cx0, cy0, cx1, cy1)]
        reg = dict(id=m["id"], modelo=m["modelo"], caja=caja, caja_completa=[round(float(v), 2) for v in (x0, y0, x1, y1)],
                   visible=round(fraccion, 3), pixeles_visibles=visibles, coincidencia=coincidencia, luz=luz)
        if fraccion < VISIBLE_MIN:
            descartadas.append(dict(reg, motivo=f"se ve el {fraccion:.0%}"))
        elif luz is not None and luz < LUZ_MIN:
            descartadas.append(dict(reg, motivo=f"oscura, brillo {luz:.0f}"))
        elif cx1 - cx0 < LADO_MIN_PX or cy1 - cy0 < LADO_MIN_PX:
            descartadas.append(dict(reg, motivo=f"caja de {cx1 - cx0:.0f}x{cy1 - cy0:.0f} px"))
        else:
            reg["yolo"] = [0, round((cx0 + cx1) / 2 / W, 6), round((cy0 + cy1) / 2 / H, 6),
                           round((cx1 - cx0) / W, 6), round((cy1 - cy0) / H, 6)]
            anotadas.append(reg)
    return anotadas, descartadas


def lineas_yolo(anotadas):
    return "".join(f"{c} {x:.6f} {y:.6f} {w:.6f} {h:.6f}\n" for c, x, y, w, h in (a["yolo"] for a in anotadas))
