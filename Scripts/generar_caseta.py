"""Caseta como la real (foto de Camilo, docs/referencias/caseta_foto.webp, y video de las cámaras reales): malla,
texturas y materiales.

Uso (editor abierto):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\generar_caseta.py [--solo-texturas] [--desde-video]

Medidas en entorno_parqueadero.CASETA (desde el 2026-11-11, medidas en el video con la calibración de las cámaras).
- Texturas: las caras Norte (la de la puerta, la ventana con persiana y la rejilla) y Oeste (persiana con grafiti
  y el mural del tigrillo) salen de la foto, rectificadas con una homografía (4 esquinas marcadas a mano); la
  silla y el aviso "Punto de encuentro", que están delante de la pared, se borran (inpainting). La Este (el grafiti
  grande) sale del video de la cámara real 3: cada punto de la pared se proyecta con su calibración en el fondo de
  las 13:00 (runs/reales/calibracion/fondo_cam3.png) y se corrige la luz (a esa hora la pared está a la sombra) con
  la pintura blanca de arriba como referencia; queda en docs/referencias/caseta_este_video.png, que se usa si ya
  existe (--desde-video la rehace). La Sur no sale en ninguna parte: pintura crema con zócalo gris.
- Malla (OBJ -> /Game/Caseta/SM_Caseta, pivote en el origen del lote: el actor va en (0, 0, 0)): placa de concreto,
  paredes con los hastiales Norte y Sur, techo de dos aguas de lámina trapezoidal (las nervaduras bajan por la
  pendiente, cada 25 cm como en la cámara 1) con porche al Norte, caballete, correas bajo la lámina y la varilla del
  techo.
- Materiales: M_Caseta (textura x tinte, rugosidad, metálico) y MI_Concreto para la placa.
"""
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import modelo_camara as mc  # noqa: E402
from entorno_parqueadero import CASETA  # noqa: E402
from generar_materiales import Grafo  # noqa: E402
from gltf_a_obj import escribir_obj  # noqa: E402
from importar_motos import SM, importar_textura  # noqa: E402
from unreal_mcp import ACTOR, ASSET, MAT_INST, OBJECT, Unreal  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
FOTO = RAIZ / "docs" / "referencias" / "caseta_foto.webp"
TRABAJO = RAIZ / "Recursos" / "caseta"
CARPETA = "/Game/Caseta"
PX_CM = 1.0                   # resolución de las texturas rectificadas (1 px por cm)
FONDO_CAM3 = RAIZ / "runs" / "reales" / "calibracion" / "fondo_cam3.png"     # calibrar_reales.py (13:00)
REF_ESTE = RAIZ / "docs" / "referencias" / "caseta_este_video.png"
Z_VISTO = 300                 # cm: más arriba el alero tapa la pared Este en la cámara 3
BLANCO_ARRIBA = (285, 300)    # cm: franja de pintura blanca sin mural, de referencia para la luz
BLANCO_ABAJO = (255, 270)
BLANCO_PINTURA = 226          # sRGB al que queda la pintura blanca

# Esquinas de las caras en la foto (px), medidas sobre una ampliación con cuadrícula. Abajo = encima de la placa;
# arriba = línea del alero.
FOTO_NORTE = dict(abajo_este=(242, 527), abajo_oeste=(533, 551), arriba_este=(247, 257), arriba_oeste=(535, 241))
FOTO_OESTE = dict(abajo_norte=(533, 551), abajo_sur=(845, 515), arriba_norte=(535, 242), arriba_sur=(842, 282))
# Cosas delante de la pared que no son parte de ella (polígonos en px de la foto).
BORRAR_NORTE = [[(240, 430), (305, 430), (305, 528), (240, 528)]]                      # silla
BORRAR_OESTE = [[(563, 310), (630, 310), (630, 388), (563, 388)],                     # aviso
                [(591, 386), (606, 386), (606, 560), (591, 560)]]                     # su poste
CREMA, ZOCALO, ALTO_ZOCALO = (213, 207, 192), (184, 180, 170), 110   # sRGB y cm, medidos en la foto

# Lámina trapezoidal (cm): cada `paso`, valle, subida, cresta y bajada (perfil a lo largo de Y).
LAMINA = dict(paso=25.0, alto=3.5, perfil=((0.0, 0.0), (8.5, 0.0), (10.5, 1.0), (13.5, 1.0), (15.5, 0.0)))
CORREAS = dict(lado=5.0, este=(60, 0, -140), oeste=(-260, -380))   # x de las correas, desde la pared Este
COLORES = {   # sRGB, rugosidad, metálico
    # Lámina pintada de azul claro: en el video de las 13:00 se ve RGB ~(115, 177, 217) con el piso en ~155, y brilla
    # con el cielo (a las 7:00 casi blanca). Pintura (no metal), lisa. El color sale de la relación techo/piso en lineal
    # (real 0,53 / 1,38 / 2,23 por canal; con el color visto tal cual el render daba 0,33 / 0,95 / 1,75).
    "techo": ((146, 212, 247), 0.25, 0.0), "techo_abajo": ((104, 104, 100), 0.6, 0.3),
    "correas": ((58, 54, 50), 0.6, 0.4), "pared": ((255, 255, 255), 0.85, 0.0),
    "lisa": ((226, 226, 226), 0.85, 0.0),     # pintura algo sucia: sin esto se veía blanca al sol
    "varilla": ((34, 40, 62), 0.5, 0.4),
}


# --- texturas -----------------------------------------------------------------------------------
def rectificar(foto, esquinas, ancho_cm, alto_cm, alto_total_cm, borrar):
    """Recorta la cara de la foto a un rectángulo de ancho_cm x alto_total_cm (el alero a alto_cm; lo que sigue
    hacia arriba es el hastial). `esquinas`: abajo-izq, abajo-der, arriba-izq, arriba-der vistos desde afuera."""
    w, h, ht = round(ancho_cm * PX_CM), round(alto_cm * PX_CM), round(alto_total_cm * PX_CM)
    origen = np.float32(esquinas)
    destino = np.float32([(0, ht), (w, ht), (0, ht - h), (w, ht - h)])
    H = cv2.getPerspectiveTransform(origen, destino)
    cara = cv2.warpPerspective(foto, H, (w, ht), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    if borrar:
        mascara = np.zeros(foto.shape[:2], np.uint8)
        for poli in borrar:
            cv2.fillPoly(mascara, [np.int32(poli)], 255)
        mascara = cv2.dilate(cv2.warpPerspective(mascara, H, (w, ht), flags=cv2.INTER_NEAREST), np.ones((5, 5), np.uint8))
        cara = cv2.inpaint(cara, mascara, 9, cv2.INPAINT_TELEA)
    return cara


def pared_lisa(ancho_cm, alto_cm, semilla=3):
    """Pintura crema con zócalo gris, manchas suaves y chorreados verticales."""
    w, h = round(ancho_cm * PX_CM), round(alto_cm * PX_CM)
    rng = np.random.default_rng(semilla)
    z = (h - np.arange(h))[:, None] / PX_CM                     # cm sobre la placa
    base = np.where(z < ALTO_ZOCALO, np.array(ZOCALO[::-1], float), np.array(CREMA[::-1], float))   # (h, 3)
    img = np.broadcast_to(base[:, None, :], (h, w, 3)).astype(np.float32).copy()
    manchas = cv2.GaussianBlur(rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), 25)
    img += (manchas / (manchas.std() + 1e-6) * 4)[..., None]
    chorreado = cv2.GaussianBlur(rng.normal(0, 1, (1, w)).astype(np.float32), (0, 0), 3)
    img -= (np.clip(chorreado, 0, None) * 10 * np.clip((z - ALTO_ZOCALO) / 150, 0, 1)).astype(np.float32)[..., None]
    img[np.abs(z[:, 0] - ALTO_ZOCALO) < 1.2] *= 0.88           # filo del zócalo
    img += rng.normal(0, 2.5, img.shape).astype(np.float32)
    return np.clip(img, 0, 255).astype(np.uint8)


def a_lineal(img):
    c = img.astype(np.float32) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def a_srgb(lin):
    c = np.clip(lin, 0, 1)
    return np.clip(np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055) * 255, 0, 255).astype(np.uint8)


def textura_este():
    """La cara Este (el grafiti grande) desde el video de la cámara 3. Ver el docstring del módulo."""
    if REF_ESTE.exists() and "--desde-video" not in sys.argv:
        return cv2.imread(str(REF_ESTE))
    c = CASETA
    zp, za = c["placa"]["alto"], c["alto"]
    m = mc.modelo("cam3")
    cam = m.camara(*mc.pose_real("cam3"))
    fondo = cv2.imread(str(FONDO_CAM3))
    w, h = round((c["y1"] - c["y0"]) * PX_CM), round((za - zp) * PX_CM)
    uu, vv = np.meshgrid((np.arange(w) + 0.5) / PX_CM, (np.arange(h) + 0.5) / PX_CM)
    z = za - vv                                          # vista desde el Este: izquierda = Sur
    puntos = np.stack([np.full(uu.size, float(c["x1"])), (c["y1"] - uu).ravel(), z.ravel()], 1)
    uv, _ = cam.proyectar(puntos)
    f = m.lente.distorsionar(uv).reshape(h, w, 2).astype(np.float32) - 0.5
    lin = a_lineal(cv2.remap(fondo, f[..., 0], f[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE))
    # Luz: la de la pintura blanca de arriba (sin mural), interpolada en altura; abajo, la de la franja más baja.
    zz = z[:, 0]

    def blanco(franja):
        filas = (zz >= franja[0]) & (zz <= franja[1])
        return np.percentile(lin[filas, w // 2:].reshape(-1, 3), 75, axis=0), float(np.mean(franja))

    (b_alto, z_alto), (b_bajo, z_bajo) = blanco(BLANCO_ARRIBA), blanco(BLANCO_ABAJO)
    t = np.clip((zz - z_bajo) / (z_alto - z_bajo), 0, 1)[:, None, None]
    luz = b_bajo * (1 - t) + b_alto * t
    albedo = lin / np.maximum(luz, 1e-4) * a_lineal(np.array([BLANCO_PINTURA], np.uint8))[0]
    tex = a_srgb(albedo)
    # Lo que tapa el alero (y el techo que asoma): la pintura de la franja de abajo, fundida en 8 cm.
    franja = (zz > Z_VISTO - 12) & (zz <= Z_VISTO)
    pintura = np.median(tex[franja, w // 2:].reshape(-1, 3), axis=0)
    mezcla = np.clip((zz - (Z_VISTO - 8)) / 8, 0, 1)[:, None, None]
    tex = (tex * (1 - mezcla) + pintura * mezcla).astype(np.uint8)
    REF_ESTE.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(REF_ESTE), tex)
    return tex


def texturas():
    c = CASETA
    TRABAJO.mkdir(parents=True, exist_ok=True)
    foto = cv2.imread(str(FOTO))
    alto, total = c["alto"] - c["placa"]["alto"], c["cumbrera"] - c["placa"]["alto"]
    f = FOTO_NORTE
    norte = rectificar(foto, [f["abajo_este"], f["abajo_oeste"], f["arriba_este"], f["arriba_oeste"]],
                       c["x1"] - c["x0"], alto, total, BORRAR_NORTE)
    f = FOTO_OESTE
    oeste = rectificar(foto, [f["abajo_norte"], f["abajo_sur"], f["arriba_norte"], f["arriba_sur"]],
                       c["y1"] - c["y0"], alto, alto, BORRAR_OESTE)
    lisa = pared_lisa(max(c["x1"] - c["x0"], c["y1"] - c["y0"]), total)
    este = textura_este()
    # Encima del alero la foto muestra el techo (el alero tapa el hastial): ahí va la pintura lisa.
    corte = round((total - alto) * PX_CM)
    mezcla = np.clip((np.arange(norte.shape[0]) - corte + 6) / 12, 0, 1)[:, None, None]
    norte = (norte * mezcla + lisa[:norte.shape[0], :norte.shape[1]] * (1 - mezcla)).astype(np.uint8)
    blanca = np.full((8, 8, 3), 255, np.uint8)
    rutas = {}
    for nombre, img in (("Norte", norte), ("Oeste", oeste), ("Este", este), ("Lisa", lisa), ("Blanco", blanca)):
        rutas[nombre] = TRABAJO / f"T_Caseta_{nombre}.png"
        cv2.imwrite(str(rutas[nombre]), img)
    cv2.imwrite(str(RAIZ / "docs" / "capturas" / "caseta_texturas.png"),
                np.hstack([cv2.resize(x, (round(368 * x.shape[1] / x.shape[0]), 368)) for x in (norte, oeste, este, lisa)]))
    return rutas


# --- malla --------------------------------------------------------------------------------------
class Malla:
    """Triángulos por material en coordenadas de Unreal (cm); se escriben al OBJ con Y invertida."""

    def __init__(self):
        self.trozos = {}

    def cara(self, material, puntos, uvs, normal):
        """Polígono convexo (en orden) con sus UV (u, v hacia arriba) y su normal hacia afuera (Unreal)."""
        p = np.asarray(puntos, float)
        uv = np.asarray(uvs, float)
        idx = np.array([(0, i, i + 1) for i in range(1, len(p) - 1)])
        self.agregar(material, p, uv, np.tile(normal, (len(p), 1)), idx)

    def agregar(self, material, p, uv, n, idx):
        po = p * (1, -1, 1)                                  # Unreal -> OBJ (mano derecha)
        no = np.asarray(n, float) * (1, -1, 1)
        idx = np.asarray(idx).copy()
        # Sentido antihorario visto desde afuera (en el marco del OBJ).
        a, b, c = po[idx[:, 0]], po[idx[:, 1]], po[idx[:, 2]]
        mal = (np.cross(b - a, c - a) * no[idx[:, 0]]).sum(1) < 0
        idx[mal] = idx[mal][:, ::-1]
        uv_gltf = np.c_[uv[:, 0], 1 - uv[:, 1]]               # escribir_obj espera v hacia abajo (glTF)
        self.trozos.setdefault(material, []).append((po, no, uv_gltf, idx))

    def caja(self, material, mn, mx, escala_uv=100.0):
        (x0, y0, z0), (x1, y1, z1) = mn, mx
        caras = [((1, 0, 0), [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)]),
                 ((-1, 0, 0), [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)]),
                 ((0, 1, 0), [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)]),
                 ((0, -1, 0), [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)]),
                 ((0, 0, 1), [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]),
                 ((0, 0, -1), [(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)])]
        for n, pts in caras:
            p = np.array(pts, float)
            ejes = [i for i in range(3) if n[i] == 0]
            self.cara(material, p, p[:, ejes] / escala_uv, n)


def malla_caseta():
    c, pl = CASETA, CASETA["placa"]
    x0, x1, y0, y1 = c["x0"], c["x1"], c["y0"], c["y1"]
    zp, za, zc = pl["alto"], c["alto"], c["cumbrera"]
    xm = (x0 + x1) / 2
    pend = (zc - za) / (xm - x0)
    m = Malla()
    m.caja("placa", (pl["x0"], pl["y0"], 0), (pl["x1"], pl["y1"], zp))
    alto_tex = zc - zp
    # Cara Norte (y0), vista desde el Norte: izquierda = Este. Hastial hasta la cumbrera.
    norte = [(x1, y0, zp), (x0, y0, zp), (x0, y0, za), (xm, y0, zc), (x1, y0, za)]
    m.cara("norte", norte, [((x1 - x) / (x1 - x0), (z - zp) / alto_tex) for x, _, z in norte], (0, -1, 0))
    sur = [(x0, y1, zp), (x1, y1, zp), (x1, y1, za), (xm, y1, zc), (x0, y1, za)]
    lisa = max(x1 - x0, y1 - y0)                    # ancho de la textura lisa (cm)
    m.cara("lisa", sur, [((x - x0) / lisa, (z - zp) / alto_tex) for x, _, z in sur], (0, 1, 0))
    oeste = [(x0, y0, zp), (x0, y1, zp), (x0, y1, za), (x0, y0, za)]
    m.cara("oeste", oeste, [((y - y0) / (y1 - y0), (z - zp) / (za - zp)) for _, y, z in oeste], (-1, 0, 0))
    este = [(x1, y1, zp), (x1, y0, zp), (x1, y0, za), (x1, y1, za)]
    m.cara("este", este, [((y1 - y) / (y1 - y0), (z - zp) / (za - zp)) for _, y, z in este], (1, 0, 0))

    # Techo: dos láminas trapezoidales (nervaduras a lo largo de la pendiente) con su cara de abajo.
    ya, yb = y0 - c["alero_norte"], y1 + c["alero_sur"]
    paso, perfil = LAMINA["paso"], LAMINA["perfil"]
    ys = np.array([ya + k * paso + d for k in range(int(math.ceil((yb - ya) / paso))) for d, _ in perfil]
                  + [yb])
    ys = np.unique(ys[ys <= yb])
    fase = (ys - ya) % paso
    onda = LAMINA["alto"] * np.interp(fase, [d for d, _ in perfil] + [paso], [a for _, a in perfil] + [0.0])
    n_y = len(ys) - 1
    for lado, xe in (("este", x1 + c["alero_este"]), ("oeste", x0 - c["alero_oeste"])):
        sgn = 1 if lado == "este" else -1
        n_sup = np.array([sgn * pend, 0, 1]) / math.hypot(pend, 1)
        z_borde = za - abs(xe - (x1 if lado == "este" else x0)) * pend
        largo = math.hypot(xe - xm, zc - z_borde)
        for cara, desfase, normal in (("techo", 0.3, n_sup), ("techo_abajo", 0.0, -n_sup)):
            # Cada tramo del perfil (valle, subida, cresta, bajada) con sus propios vértices y su normal plana: aristas
            # vivas como la lámina real. Hasta el 2026-11-11 las normales se promediaban entre tramos (np.gradient) y
            # los valles salían sombreados en degradé, con el techo ~0,8 veces más oscuro que en el video.
            pts, uvs, nn = [], [], []
            for k in range(n_y):
                pendiente = (onda[k + 1] - onda[k]) / (ys[k + 1] - ys[k])
                n_k = np.array([normal[0], -pendiente * np.sign(normal[2]), normal[2]])
                for j in (k, k + 1):
                    d = (onda[j] + desfase) * n_sup
                    pts += [(xm + d[0], ys[j], zc + d[2]), (xe + d[0], ys[j], z_borde + d[2])]
                    uvs += [((ys[j] - ya) / 100, 0), ((ys[j] - ya) / 100, largo / 100)]
                    nn += [n_k, n_k]
            idx = [(4 * k, 4 * k + 1, 4 * k + 3) for k in range(n_y)] + [(4 * k, 4 * k + 3, 4 * k + 2) for k in range(n_y)]
            nn = np.array(nn)
            nn /= np.linalg.norm(nn, axis=1, keepdims=True)
            m.agregar(cara, np.array(pts), np.array(uvs), nn, idx)
        # Correas (perfiles cuadrados) bajo la lámina, a lo largo de todo el techo.
        for dx in CORREAS[lado]:
            xc = x1 + dx
            zt = zc - abs(xc - xm) * pend
            s = CORREAS["lado"]
            # 2 cm por debajo de la lámina: más cerca, a 20 m de la cámara, asomaban por los valles.
            m.caja("correas", (xc - s / 2, ya, zt - 2 - s), (xc + s / 2, yb, zt - 2))
    # Caballete: lámina doblada de 15 cm a cada lado de la cumbrera.
    for sgn in (1, -1):
        a = 15
        p = [(xm, ya, zc + 2.6), (xm + sgn * a, ya, zc + 2.6 - a * pend), (xm + sgn * a, yb, zc + 2.6 - a * pend), (xm, yb, zc + 2.6)]
        n = np.array([sgn * pend, 0, 1]) / math.hypot(pend, 1)
        m.cara("techo", p, [(0, 0), (0, 0.15), (5.8, 0.15), (5.8, 0)], n)
        m.cara("techo_abajo", p[::-1], [(5.8, 0), (5.8, 0.15), (0, 0.15), (0, 0)], -n)
    # Varilla sobre el techo (cámara 1).
    v = c["varilla"]
    z_techo = zc - abs(v["x"] - xm) * pend
    m.caja("varilla", (v["x"] - v["lado"] / 2, v["y"] - v["lado"] / 2, z_techo - 5),
           (v["x"] + v["lado"] / 2, v["y"] + v["lado"] / 2, v["arriba"]))
    return m


# --- Unreal -------------------------------------------------------------------------------------
def material_maestro(u, defecto):
    g = Grafo(u, "M_Caseta")
    t = g.nodo("TextureSampleParameter2D", ParameterName="ColorBase", Group="Texturas", Texture=defecto,
               SamplerType="SAMPLERTYPE_Color")
    g.salida(g.op("Multiply", t, g.vector("Tinte", [1, 1, 1]), sa="RGB"), "", "MP_BaseColor")
    g.salida(g.escalar("Rugosidad", 0.85), "", "MP_Roughness")
    g.salida(g.escalar("Metalico", 0.0), "", "MP_Metallic")
    return g.terminar(bUsedWithInstancedStaticMeshes=False)


def lineal(rgb):
    c = np.asarray(rgb, float) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).tolist()


def main():
    rutas = texturas()
    print("Texturas:", ", ".join(p.name for p in rutas.values()))
    if "--solo-texturas" in sys.argv:
        return
    obj = TRABAJO / "caseta.obj"
    m = malla_caseta()
    tri = escribir_obj(m.trozos, obj, FOTO.name)
    orden = sorted(m.trozos)          # escribir_obj nombra los grupos mat_<clave> en este orden
    print(f"Malla: {tri} triángulos, materiales {orden}")

    u = Unreal()
    texs = {n: importar_textura(u, f"{CARPETA}/Texturas", f"T_Caseta_{n}", p, "color") for n, p in rutas.items()}
    maestro = material_maestro(u, texs["Blanco"])
    malla_ruta = f"{CARPETA}/SM_Caseta"
    if u.herramienta(ASSET, "exists", path=malla_ruta):
        u.herramienta(ASSET, "delete", path=malla_ruta)
    u.herramienta(SM, "import_file", folder_path=CARPETA, asset_name="SM_Caseta", source_file=str(obj),
                  import_materials=True, import_textures=False, combine_meshes=True)
    malla = {"refPath": f"{malla_ruta}.SM_Caseta"}
    slots = u.herramienta(SM, "get_material_slots", mesh=malla)
    textura_de = {"norte": "Norte", "oeste": "Oeste", "este": "Este", "lisa": "Lisa"}
    for nombre in orden:
        slot = f"mat_{nombre}"
        if slot not in slots:
            print("  falta el slot", slot, slots)
            continue
        if nombre == "placa":
            mi = {"refPath": "/Game/Materiales/MI_Concreto.MI_Concreto"}
        else:
            mi_ruta = f"{CARPETA}/MI_Caseta_{nombre}"
            if not u.herramienta(ASSET, "exists", path=mi_ruta):
                u.herramienta(MAT_INST, "create", folder_path=CARPETA, asset_name=f"MI_Caseta_{nombre}", parent=maestro)
            mi = {"refPath": f"{mi_ruta}.MI_Caseta_{nombre}"}
            tex = texs[textura_de.get(nombre, "Blanco")]
            color, rug, met = COLORES.get(nombre, COLORES["pared"])
            r, g, b = lineal(color)
            u.herramienta(MAT_INST, "set_texture_parameter", instance=mi, name="ColorBase", value=tex)
            u.herramienta(MAT_INST, "set_vector_parameter", instance=mi, name="Tinte", value={"r": r, "g": g, "b": b, "a": 1})
            u.herramienta(MAT_INST, "set_scalar_parameter", instance=mi, name="Rugosidad", value=rug)
            u.herramienta(MAT_INST, "set_scalar_parameter", instance=mi, name="Metalico", value=met)
        u.herramienta(SM, "set_material", mesh=malla, slot_name=slot, material=mi)
    for a in u.herramienta(ASSET, "find_assets", folder_path=CARPETA, name="mat_", recursive=False) or []:
        u.herramienta(ASSET, "delete", path=a)
    u.herramienta(ASSET, "save_assets", asset_paths=[])
    b = u.herramienta(SM, "get_bounds", mesh=malla)
    print("SM_Caseta:", json.dumps({k: [round(b["min"][k]), round(b["max"][k])] for k in "xyz"}))
    # Borrar y reimportar la malla deja sin malla al actor "Caseta" de generar_entorno: se le vuelve a poner.
    actores = u.actores_en_carpeta("Entorno")
    etiquetas = u.lote([(f"{ACTOR}.get_label", {"actor": a}) for a in actores]) if actores else []
    for a, etiqueta in zip(actores, etiquetas):
        if etiqueta == "Caseta":
            u.herramienta(OBJECT, "set_properties", instance={"refPath": a["refPath"] + ".StaticMeshComponent0"},
                          values=json.dumps({"StaticMesh": malla}))
            u.guardar_y_recargar()
            print("Actor Caseta con la malla nueva; nivel guardado y recargado")


if __name__ == "__main__":
    main()
