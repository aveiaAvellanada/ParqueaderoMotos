"""Caseta como la de la foto de Camilo (docs/referencias/caseta_foto.webp): malla, texturas y materiales.

Uso (editor abierto):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\generar_caseta.py [--solo-texturas]

Medidas en entorno_parqueadero.CASETA (paredes de 4 x 5 m desde (-1, 13), alero a 3 m, cumbrera a 3,8 m).
- Texturas: las caras Norte (la de la puerta, la ventana con persiana y la rejilla) y Oeste (persiana con grafiti
  y el mural del tigrillo) salen de la foto, rectificadas con una homografía (4 esquinas marcadas a mano); la
  silla y el aviso "Punto de encuentro", que están delante de la pared, se borran (inpainting). Las caras Este
  y Sur no salen en la foto: pintura crema con zócalo gris, con los colores medidos en la foto.
- Malla (OBJ -> /Game/Caseta/SM_Caseta, pivote en el origen del lote: el actor va en (0, 0, 0)): placa de concreto,
  paredes con los hastiales Norte y Sur, techo de dos aguas de lámina ondulada (las ondas bajan por la pendiente,
  como en la foto) con alero largo al Este, caballete y correas bajo la lámina.
- Materiales: M_Caseta (textura x tinte, rugosidad, metálico) y MI_Concreto para la placa.
"""
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from entorno_parqueadero import CASETA  # noqa: E402
from generar_materiales import Grafo  # noqa: E402
from gltf_a_obj import escribir_obj  # noqa: E402
from importar_motos import SM, importar_textura  # noqa: E402
from unreal_mcp import ASSET, MAT_INST, Unreal  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
FOTO = RAIZ / "docs" / "referencias" / "caseta_foto.webp"
TRABAJO = RAIZ / "Recursos" / "caseta"
CARPETA = "/Game/Caseta"
PX_CM = 1.0                   # resolución de las texturas rectificadas (1 px por cm)

# Esquinas de las caras en la foto (px), medidas sobre una ampliación con cuadrícula. Abajo = encima de la placa;
# arriba = línea del alero.
FOTO_NORTE = dict(abajo_este=(242, 527), abajo_oeste=(533, 551), arriba_este=(247, 257), arriba_oeste=(535, 241))
FOTO_OESTE = dict(abajo_norte=(533, 551), abajo_sur=(845, 515), arriba_norte=(535, 242), arriba_sur=(842, 282))
# Cosas delante de la pared que no son parte de ella (polígonos en px de la foto).
BORRAR_NORTE = [[(240, 430), (305, 430), (305, 528), (240, 528)]]                      # silla
BORRAR_OESTE = [[(563, 310), (630, 310), (630, 388), (563, 388)],                     # aviso
                [(591, 386), (606, 386), (606, 560), (591, 560)]]                     # su poste
CREMA, ZOCALO, ALTO_ZOCALO = (213, 207, 192), (184, 180, 170), 110   # sRGB y cm, medidos en la foto

ONDA = dict(paso=7.6, alto=1.8, pasos=8)   # lámina ondulada (cm)
CORREAS = dict(lado=5.0, este=(10, -45, -200), oeste=(-400, -520))   # x de las correas bajo la lámina
COLORES = {   # sRGB, rugosidad, metálico
    "techo": ((176, 180, 182), 0.35, 0.7), "techo_abajo": ((104, 104, 100), 0.6, 0.3),
    "correas": ((58, 54, 50), 0.6, 0.4), "pared": ((255, 255, 255), 0.85, 0.0),
    "lisa": ((226, 226, 226), 0.85, 0.0),     # pintura algo sucia: sin esto se veía blanca al sol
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
    lisa = pared_lisa(c["x1"] - c["x0"], total)
    # Encima del alero la foto muestra el techo (el alero tapa el hastial): ahí va la pintura lisa.
    corte = round((total - alto) * PX_CM)
    mezcla = np.clip((np.arange(norte.shape[0]) - corte + 6) / 12, 0, 1)[:, None, None]
    norte = (norte * mezcla + lisa[:norte.shape[0], :norte.shape[1]] * (1 - mezcla)).astype(np.uint8)
    blanca = np.full((8, 8, 3), 255, np.uint8)
    rutas = {}
    for nombre, img in (("Norte", norte), ("Oeste", oeste), ("Lisa", lisa), ("Blanco", blanca)):
        rutas[nombre] = TRABAJO / f"T_Caseta_{nombre}.png"
        cv2.imwrite(str(rutas[nombre]), img)
    cv2.imwrite(str(RAIZ / "docs" / "capturas" / "caseta_texturas.png"),
                np.hstack([cv2.resize(x, (round(368 * x.shape[1] / x.shape[0]), 368)) for x in (norte, oeste, lisa)]))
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
    m.cara("lisa", sur, [((x - x0) / (x1 - x0), (z - zp) / alto_tex) for x, _, z in sur], (0, 1, 0))
    oeste = [(x0, y0, zp), (x0, y1, zp), (x0, y1, za), (x0, y0, za)]
    m.cara("oeste", oeste, [((y - y0) / (y1 - y0), (z - zp) / (za - zp)) for _, y, z in oeste], (-1, 0, 0))
    este = [(x1, y1, zp), (x1, y0, zp), (x1, y0, za), (x1, y1, za)]
    alto_lisa = alto_tex
    m.cara("lisa", este, [((y1 - y) / (x1 - x0), (z - zp) / alto_lisa) for _, y, z in este], (1, 0, 0))

    # Techo: dos láminas onduladas (ondas a lo largo de Y, bajando por la pendiente) con su cara de abajo.
    ya, yb = y0 - c["alero_norte"], y1 + c["alero_sur"]
    n_y = int(round((yb - ya) / ONDA["paso"] * ONDA["pasos"]))
    ys = np.linspace(ya, yb, n_y + 1)
    onda = ONDA["alto"] / 2 * (1 - np.cos(2 * np.pi * (ys - ya) / ONDA["paso"]))
    for lado, xe in (("este", x1 + c["alero_este"]), ("oeste", x0 - c["alero_oeste"])):
        sgn = 1 if lado == "este" else -1
        n_sup = np.array([sgn * pend, 0, 1]) / math.hypot(pend, 1)
        z_borde = za - abs(xe - (x1 if lado == "este" else x0)) * pend
        largo = math.hypot(xe - xm, zc - z_borde)
        for cara, desfase, normal in (("techo", 0.3, n_sup), ("techo_abajo", 0.0, -n_sup)):
            pts, uvs = [], []
            for k, y in enumerate(ys):
                d = (onda[k] + desfase) * n_sup
                pts += [(xm + d[0], y, zc + d[2]), (xe + d[0], y, z_borde + d[2])]
                uvs += [((y - ya) / 100, 0), ((y - ya) / 100, largo / 100)]
            idx = [(2 * k, 2 * k + 1, 2 * k + 3) for k in range(n_y)] + [(2 * k, 2 * k + 3, 2 * k + 2) for k in range(n_y)]
            # Normal de cada vértice: la de la lámina inclinada por la pendiente de la onda en Y.
            dz = np.gradient(onda, ys)
            nn = np.repeat(np.c_[np.full(len(ys), normal[0]), -dz * np.sign(normal[2]), np.full(len(ys), normal[2])], 2, 0)
            nn /= np.linalg.norm(nn, axis=1, keepdims=True)
            m.agregar(cara, np.array(pts), np.array(uvs), nn, idx)
        # Correas (perfiles cuadrados) bajo la lámina, a lo largo de todo el techo.
        for xc in CORREAS[lado]:
            zt = zc - abs(xc - xm) * pend
            s = CORREAS["lado"]
            m.caja("correas", (xc - s / 2, ya, zt - s), (xc + s / 2, yb, zt - 0.05))
    # Caballete: lámina doblada de 15 cm a cada lado de la cumbrera.
    for sgn in (1, -1):
        a = 15
        p = [(xm, ya, zc + 2.6), (xm + sgn * a, ya, zc + 2.6 - a * pend), (xm + sgn * a, yb, zc + 2.6 - a * pend), (xm, yb, zc + 2.6)]
        n = np.array([sgn * pend, 0, 1]) / math.hypot(pend, 1)
        m.cara("techo", p, [(0, 0), (0, 0.15), (5.8, 0.15), (5.8, 0)], n)
        m.cara("techo_abajo", p[::-1], [(5.8, 0), (5.8, 0.15), (0, 0.15), (0, 0)], -n)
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
    textura_de = {"norte": "Norte", "oeste": "Oeste", "lisa": "Lisa"}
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


if __name__ == "__main__":
    main()
