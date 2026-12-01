"""Materiales realistas del lote: concreto con agregado, pintura amarilla desgastada y topes blancos.

Uso (editor abierto; antes: descargar_recursos.py y calibrar_colores.py):
    pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\generar_materiales.py

1. Importa las texturas CC0 de Recursos/texturas y la foto del tope (docs/referencias/tope.png) a /Game/Texturas.
2. Construye M_Concreto, M_PinturaLinea y M_Tope (se rehacen si ya existen, conservando las referencias).
3. Deja MI_Concreto, MI_LineaBlanca, MI_LineaAmarilla, MI_LineaCrema y MI_Tope (las que usa el lote) como instancias
   de esos materiales. Desde el 2026-11-11 los colores del piso y de la pintura son los del video de las cámaras reales
   a las 13:00 (COLOR_VIDEO y PINTURA); tintes.json da el color medio de cada textura y el tinte de los topes.

Todos tienen el parámetro "Humedad" (0 = seco, 1 = mojado) para la lluvia de la fase 4. El concreto y las líneas
tienen además "Charcos" (0 = ninguno, 1 = ~25 % del piso con agua): charcos en sitios fijos (las depresiones de
T_Charcos, un relieve de ruido fractal que se repite cada 30 m) que crecen con la lluvia; donde hay agua el piso
queda oscuro, liso y espejado, y alrededor hay una orilla mojada.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from unreal_mcp import ASSET, CARPETA_MATERIALES, MAT_INST, MATERIAL, OBJECT, Unreal  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
TEX_LOCAL = RAIZ / "Recursos" / "texturas"
CARPETA_TEX = "/Game/Texturas"
TEXTURAS = {   # asset: (archivo, tipo)
    # Concreto sintetizado a partir de la foto real (generar_textura_concreto.py).
    "T_Concreto_Color": (TEX_LOCAL / "concreto_lote" / "color.png", "color"),
    "T_Concreto_Normal": (TEX_LOCAL / "concreto_lote" / "normal_dx.png", "normal"),
    "T_Concreto_Rugosidad": (TEX_LOCAL / "concreto_lote" / "rugosidad.png", "lineal"),
    "T_Desgaste_Pintura": (TEX_LOCAL / "concrete_floor_painted" / "color.jpg", "lineal"),
    "T_Pintura_Color": (TEX_LOCAL / "Paint006" / "color.jpg", "color"),
    "T_Pintura_Normal": (TEX_LOCAL / "Paint006" / "normal_dx.jpg", "normal"),
    "T_Pintura_Rugosidad": (TEX_LOCAL / "Paint006" / "rugosidad.jpg", "lineal"),
    "T_TopeConcreto_Color": (TEX_LOCAL / "Concrete046" / "color.jpg", "color"),
    "T_TopeConcreto_Normal": (TEX_LOCAL / "Concrete046" / "normal_dx.jpg", "normal"),
    "T_TopeConcreto_Rugosidad": (TEX_LOCAL / "Concrete046" / "rugosidad.jpg", "lineal"),
    "T_Tope_Foto": (RAIZ / "docs" / "referencias" / "tope.png", "color"),
    "T_Charcos": (TEX_LOCAL / "charcos" / "relieve.png", "lineal"),      # generar_relieve_charcos()
    "T_Asfalto_Color": (TEX_LOCAL / "asfalto" / "color.png", "color"),   # generar_textura_asfalto()
    "T_Asfalto_Normal": (TEX_LOCAL / "asfalto" / "normal_dx.png", "normal"),
    "T_Asfalto_Rugosidad": (TEX_LOCAL / "asfalto" / "rugosidad.png", "lineal"),
    # Desgaste de cada línea medido en el video real (desgaste_lineas.py; en git, no se descarga).
    "T_DesgasteLote": (RAIZ / "Scripts" / "datos" / "desgaste_lineas.png", "datos"),
    # Tono del concreto del lote medido en el video real (piso_lote.py; en git).
    "T_PisoLote": (RAIZ / "Scripts" / "datos" / "piso_lote.png", "datos"),
}
SAMPLER = {"color": "SAMPLERTYPE_Color", "normal": "SAMPLERTYPE_Normal", "lineal": "SAMPLERTYPE_LinearColor",
           "datos": "SAMPLERTYPE_LinearColor"}

# Escalas (cm por repetición de la textura) y parámetros por defecto
TAMANO_CONCRETO = 200          # gravel_embedded_concrete mide 2 x 2 m
TAMANO_MACRO = 1700            # variación de tono a gran escala para que no se note la repetición
# En el lote, desde el 2026-11-11, el tono a gran escala es el del video (T_PisoLote, de piso_lote.py; mismo cuadrado
# que T_DesgasteLote): las dos cámaras ven el centro (Doble_4, Pasillo_5) ~10 % más claro y Doble_2 y Doble_6 ~10-15 %
# más oscuros, y el render salía parejo (0,96-1,02). El ruido de tono sigue fuera del lote (UsarMapaPiso = 0).
MACRO_RANGO = (0.88, 1.12)
TAMANO_PINTURA = 100
TAMANO_DESGASTE = 150
DESGASTE_UMBRAL = 0.30         # luminancia de T_Desgaste_Pintura sobre la que se ve concreto (~35 % de la línea)
# En el video real (2026-11-11) las líneas están muy gastadas y el desgaste cambia por zonas: midiendo cada 4 cm el eje
# de las líneas a menos de 16 m de las cámaras, se ve pintura en el 40-60 % del largo (de ~5 % a ~80 % según la línea);
# el render con un 15 % de desgaste daba 80 %. El umbral baja de DESGASTE_UMBRAL a DESGASTE_UMBRAL_MIN (~90 % de
# concreto) según T_Charcos leída a otra escala (manchones de decenas de metros, sin relación con los charcos).
DESGASTE_UMBRAL_MIN = 0.205
TAMANO_DESGASTE_MACRO = 2300
# Desde el 2026-11-11 las líneas del lote que ven las cámaras reales (189 de 257) llevan el desgaste medido en el video
# (T_DesgasteLote, de desgaste_lineas.py: R = umbral, G = fuerza / 2, A = medido; el mapa cubre un cuadrado de
# LADO_MAPA_DESGASTE cm desde la esquina Noroeste del lote). Allí hay pintura en el 50 % del largo (p10 12 %, p90 88 %).
# Medida igual en el render de las 13:00, la fracción con pintura por línea se correlaciona 0,77 con la del video (0,26
# con el ruido) y el error medio baja de 0,24 a 0,15; por tramos de 1 m, render = 0,98 x video + 0,05. La fuerza (una
# por línea) lleva su contraste con el piso al del video. Sigue el ruido donde no hay medida y en las pinturas de fuera
# del lote (UsarMapaDesgaste = 0).
LADO_MAPA_DESGASTE = 4528
TOPE_TILING_COSTADOS = 0.25    # los costados del tope (≤ 60 cm) usan un cuarto de Concrete046 (2,4 m)
TOPE_FOTO_GIRADA = False       # True si la foto queda a lo ancho del tope en vez de a lo largo
# Medido el 2026-11-11 en los mismos puntos del video y del render a las 13:00: la cara de arriba de los topes reales
# casi satura (~250) y salía en ~210 con la foto tal cual; las líneas, en ~0,6 de lo real (en lineal). Con el lomo
# abombado de TOPE_PERFIL, 1,85 lo deja en 211-214 de gris en los topes a menos de 16 m (225-231 en el video); un
# tercio de la foto pasa de albedo 1 y queda en blanco, como la pintura más entera del video.
TOPE_TINTE_SUPERIOR = 1.85
# Costados y extremos del tope: todo el tope está pintado de blanco (gastado). Medido cara por cara en los topes a
# menos de 16 m de las cámaras (13:00, sol al sur y algo al Oeste): las caras a la sombra (costado norte y punta Este)
# dan ~85 de gris en el video, las dos por igual, y la punta Oeste al sol ~179. Antes se tomó el costado norte, oscuro
# por la sombra, como concreto sin pintar (0,4: daba 52) y las puntas como pintura (1,45: la Este a la sombra daba 106).
# Con el mismo valor en costados y extremos la diferencia la pone la luz, como en el video.
TOPE_LADOS_ESCALA = 1.15
TOPE_EXTREMOS_ESCALA = 1.15
# Una cara es de punta si |normal X en mundo| pasa de estos valores: el eje largo de SM_Tope es su X local y las
# instancias de generar_parqueadero no giran, así que es la X del mundo (las puntas inclinadas dan ~0,96).
TOPE_EXTREMO_NORMAL = (0.5, 0.75)
# Parte pintada del tope: normal en mundo con Z entre estos valores pasa de costado a pintura. Con SM_Tope (lomo
# redondeado) la pintura cubre el lomo y los hombros, como en el video; los costados empinados y los extremos quedan
# de concreto.
TOPE_PINTADO = (0.35, 0.5)
PINTURA_ESCALA = 1.0           # la pintura ya no se escala con ALBEDO_CONCRETO
ALBEDO_CONCRETO = 0.8          # la foto de celular aclara los medios tonos: el concreto real refleja ~35 %
# sRGB medido en el video de las cámaras reales 1 y 3 a las 13:00 del 2026-11-09 (mediana de cientos de puntos de
# las líneas y del piso a su lado): el piso es gris neutro, la línea blanca refleja 2,2 veces lo que el piso y la
# amarilla (Doble_5, Doble_6, Sencillo_S) es un amarillo pálido gastado. La pintura se escala con ALBEDO_CONCRETO
# igual que el piso, para conservar la proporción.
COLOR_VIDEO = dict(piso=(170, 165, 162), blanca=(242, 236, 230), amarilla=(227, 211, 176))
# Color de cada pintura (sRGB). La amarilla y la blanco hueso se calibraron el 2026-11-11 con la croma (R - B) / G de
# la diferencia pintura menos piso en lineal, que no cambia con lo delgada o gastada que esté la línea, medida en el
# video de la cámara 1 a las 13:00 y en el render ya degradado (aspecto_camara): con (227, 211, 176) la amarilla daba
# 0,25-0,49 contra 0,4-0,9 en el video, y la blanca sale neutra (0,0) donde la blanco hueso real (lado norte de
# Doble_3) da 0,11-0,17 y es ~18 % más oscura.
# Después (mismo día) resultó que esos renders pasaban por un JPEG 4:2:0 de más, que le quitaba color a las líneas
# finas; con la cámara de aspecto_camara (CROMA_SIGMA) y sin ese JPEG, la amarilla pasa de (233, 211, 156) a
# (239, 211, 137): 1,3 veces la croma, con la misma luminancia. Medida por ancho de la línea en la imagen, la croma
# de las blancas del video (+0,02 / +0,04 / +0,08 / +0,18 en líneas de < 3, 3-4,5, 4,5-7 y > 7 px) es la de la blanco
# hueso del render (+0,00 / +0,03 / +0,08 / +0,15) y no la de la blanca (0,00 en todas): la blanca pasa de
# COLOR_VIDEO["blanca"] a (246, 236, 223), con la croma de la blanco hueso y la luminancia de la blanca.
PINTURA = dict(blanca=(246, 236, 223), amarilla=(239, 211, 137), crema=(232, 223, 213))
HUMEDAD_OSCURECE = 0.6         # color x 0,6 con Humedad = 1
HUMEDAD_RUGOSIDAD = 0.25       # rugosidad x 0,25 con Humedad = 1
TAMANO_CHARCOS = 3000          # cm que cubre una repetición del relieve de los charcos
CHARCOS_AREA_MAX = 0.25        # fracción del piso con agua con Charcos = 1
CHARCOS_COLOR = 0.35           # el agua oscurece el piso (casi todo lo que se ve es reflejo)
CHARCOS_RUGOSIDAD = 0.03
CHARCOS_ORILLA = 0.10          # ancho de la orilla mojada (en unidades del relieve)
TAMANO_ASFALTO = 300           # cm que cubre una repetición de la textura del asfalto
TAMANO_MACRO_ASFALTO = 4500    # variación de tono a gran escala (reutiliza T_Charcos, que se repite cada 30 m)
MACRO_ASFALTO = (0.8, 1.15)


def lineal(c):
    c = np.asarray(c, float) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


class Grafo:
    """Construye el grafo de un material con las herramientas del MCP."""

    def __init__(self, u, nombre):
        self.u = u
        ruta = f"{CARPETA_MATERIALES}/{nombre}"
        if u.herramienta(ASSET, "exists", path=ruta):
            self.m = {"refPath": f"{ruta}.{nombre}"}
            for e in u.herramienta(MATERIAL, "get_expressions", material_or_function=self.m) or []:
                u.herramienta(MATERIAL, "delete_expression", material_or_function=self.m, expression=e)
        else:
            self.m = u.herramienta(MATERIAL, "create_material", folder_path=CARPETA_MATERIALES, asset_name=nombre)
        self.ruta = ruta
        self.y = 0

    def nodo(self, clase, x=-600, **props):
        self.y += 120
        e = self.u.herramienta(MATERIAL, "add_expression", material_or_function=self.m,
                               expression_class={"refPath": f"/Script/Engine.MaterialExpression{clase}"}, x=x, y=self.y)
        if props:
            self.u.herramienta(OBJECT, "set_properties", instance=e, values=json.dumps(props))
        return e

    def unir(self, desde, salida, hacia, entrada):
        self.u.herramienta(MATERIAL, "connect_expressions", from_expression=desde, from_output_name=salida,
                           to_expression=hacia, to_input_name=entrada)

    def op(self, clase, a, b, sa="", sb="", **props):
        """Nodo de dos entradas (A, B) conectado a (a, salida sa) y (b, salida sb)."""
        e = self.nodo(clase, **props)
        self.unir(a, sa, e, "A")
        self.unir(b, sb, e, "B")
        return e

    def escalar(self, nombre, valor, grupo="Parametros"):
        return self.nodo("ScalarParameter", ParameterName=nombre, DefaultValue=valor, Group=grupo)

    def vector(self, nombre, rgb, grupo="Parametros"):
        r, g, b = rgb
        return self.nodo("VectorParameter", ParameterName=nombre, DefaultValue={"r": r, "g": g, "b": b, "a": 1},
                         Group=grupo)

    def textura(self, nombre_param, asset, uvs=None, salida_uv=""):
        tipo = TEXTURAS[asset][1]
        e = self.nodo("TextureSampleParameter2D", ParameterName=nombre_param, Group="Texturas",
                      Texture={"refPath": f"{CARPETA_TEX}/{asset}.{asset}"}, SamplerType=SAMPLER[tipo])
        if uvs is not None:
            self.unir(uvs, salida_uv, e, "UVs")
        return e

    def uv_mundo(self, nombre_tamano, tamano):
        wp = self.nodo("WorldPosition")
        return self.op("Divide", wp, self.escalar(nombre_tamano, tamano, "Escala"), sa="XY")

    def salida(self, desde, salida, propiedad):
        self.u.herramienta(MATERIAL, "connect_to_output", expression=desde, output_name=salida,
                           material_property=propiedad)

    def humedad(self, color, rugosidad, sal_color="", sal_rug=""):
        """Oscurece el color y baja la rugosidad según el parámetro Humedad."""
        h = self.escalar("Humedad", 0.0, "Clima")
        f_col = self.nodo("LinearInterpolate", ConstA=1.0, ConstB=HUMEDAD_OSCURECE)
        self.unir(h, "", f_col, "Alpha")
        f_rug = self.nodo("LinearInterpolate", ConstA=1.0, ConstB=HUMEDAD_RUGOSIDAD)
        self.unir(h, "", f_rug, "Alpha")
        return self.op("Multiply", color, f_col, sa=sal_color), self.op("Multiply", rugosidad, f_rug, sa=sal_rug)

    def charcos(self, color, rugosidad, normal, sal_color="", sal_rug="", sal_nor=""):
        """Agua en las depresiones de T_Charcos según el parámetro Charcos. Devuelve (color, rugosidad, normal)."""
        nivel = self.escalar("Charcos", 0.0, "Clima")
        relieve = self.textura("RelieveCharcos", "T_Charcos", self.uv_mundo("TamanoCharcos", TAMANO_CHARCOS))
        # Profundidad uniforme en [0, 1] (el relieve está ecualizado): hay agua donde supera el umbral.
        umbral = self.nodo("LinearInterpolate", ConstA=1.02, ConstB=1 - CHARCOS_AREA_MAX)
        self.unir(nivel, "", umbral, "Alpha")
        prof = self.nodo("OneMinus")
        self.unir(relieve, "R", prof, "None")
        agua = self.nodo("SmoothStep")
        self.unir(self.op("Subtract", umbral, self.nodo("Constant", R=0.015)), "", agua, "Min")
        self.unir(self.op("Add", umbral, self.nodo("Constant", R=0.015)), "", agua, "Max")
        self.unir(prof, "", agua, "Value")
        orilla = self.nodo("SmoothStep")
        self.unir(self.op("Subtract", umbral, self.nodo("Constant", R=CHARCOS_ORILLA)), "", orilla, "Min")
        self.unir(umbral, "", orilla, "Max")
        self.unir(prof, "", orilla, "Value")
        f_orilla = self.nodo("LinearInterpolate", ConstA=1.0, ConstB=HUMEDAD_OSCURECE)
        self.unir(orilla, "", f_orilla, "Alpha")
        f_agua = self.nodo("LinearInterpolate", ConstA=1.0, ConstB=CHARCOS_COLOR)
        self.unir(agua, "", f_agua, "Alpha")
        color = self.op("Multiply", self.op("Multiply", color, f_orilla, sa=sal_color), f_agua)
        rug = self.nodo("LinearInterpolate")
        self.unir(rugosidad, sal_rug, rug, "A")
        self.unir(self.nodo("Constant", R=CHARCOS_RUGOSIDAD), "", rug, "B")
        self.unir(agua, "", rug, "Alpha")
        nor = self.nodo("LinearInterpolate")
        self.unir(normal, sal_nor, nor, "A")
        self.unir(self.nodo("Constant3Vector", Constant={"r": 0, "g": 0, "b": 1, "a": 1}), "", nor, "B")
        self.unir(agua, "", nor, "Alpha")
        return color, rug, nor

    def terminar(self, **props_material):
        props = {"bUsedWithInstancedStaticMeshes": True, **props_material}
        self.u.herramienta(OBJECT, "set_properties", instance=self.m, values=json.dumps(props))
        self.u.herramienta(MATERIAL, "layout_expressions", material_or_function=self.m)
        self.u.herramienta(MATERIAL, "recompile", material_or_function=self.m)
        self.u.herramienta(ASSET, "save_assets", asset_paths=[self.ruta])
        return self.m


def generar_relieve_charcos(lado=2048, semilla=5):
    """Relieve de los charcos: ruido fractal periódico (espectro 1/f^2,4, se repite sin costuras), ecualizado para
    que la fracción con agua sea igual al umbral."""
    archivo = TEXTURAS["T_Charcos"][0]
    if archivo.exists():
        return
    rng = np.random.default_rng(semilla)
    f = np.fft.fftfreq(lado)
    k = np.hypot(*np.meshgrid(f, f))
    k[0, 0] = 1.0
    espectro = (rng.normal(size=(lado, lado)) + 1j * rng.normal(size=(lado, lado))) / k ** 2.4
    espectro[k > 0.08] *= np.exp(-((k[k > 0.08] - 0.08) / 0.03) ** 2)       # sin detalle fino: bordes suaves
    campo = np.real(np.fft.ifft2(espectro))
    rango = campo.ravel().argsort().argsort().reshape(campo.shape) / (campo.size - 1)
    archivo.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(archivo), np.round(rango * 255).astype(np.uint8))


def generar_textura_asfalto(lado=2048, semilla=9):
    """Asfalto sintético y periódico: piedras claras de ~1,5 cm metidas en betún oscuro, sin variación a gran escala
    (por eso no se le nota la repetición). Color, normal DirectX y rugosidad en Recursos/texturas/asfalto/."""
    carpeta = TEXTURAS["T_Asfalto_Color"][0].parent
    if (carpeta / "rugosidad.png").exists():
        return
    rng = np.random.default_rng(semilla)
    f = np.fft.fftfreq(lado)
    k = np.hypot(*np.meshgrid(f, f))

    def banda(periodo_px, ancho):
        campo = np.real(np.fft.ifft2((rng.normal(size=(lado, lado)) + 1j * rng.normal(size=(lado, lado)))
                                     * np.exp(-((k - 1 / periodo_px) / (ancho / periodo_px)) ** 2)))
        return campo / campo.std()

    piedras = banda(13, 0.45)                      # 1,46 mm/px: piedras de ~1,5-2 cm
    fino = banda(4, 0.5)
    tono = banda(26, 0.6)                          # cada piedra con su gris
    mascara = np.clip((piedras - 0.25) / 0.7, 0, 1)
    gris = 40 + mascara * (46 + 20 * np.clip(tono, -1.2, 1.5)) + 5 * fino
    color = np.clip(np.dstack([gris * 0.98, gris * 0.99, gris * 1.02]), 0, 255).astype(np.uint8)
    alto = np.clip(piedras, -0.3, 2.2) + 0.25 * fino
    dx = (np.roll(alto, -1, 1) - np.roll(alto, 1, 1)) * 1.1
    dy = (np.roll(alto, -1, 0) - np.roll(alto, 1, 0)) * 1.1
    n = np.dstack([-dx, -dy, np.ones_like(dx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    normal = np.clip((n * 0.5 + 0.5) * 255, 0, 255).astype(np.uint8)
    rugosidad = np.clip((0.62 + 0.25 * mascara + 0.04 * fino) * 255, 0, 255).astype(np.uint8)
    carpeta.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(carpeta / "color.png"), color)
    cv2.imwrite(str(carpeta / "normal_dx.png"), normal[..., ::-1])
    cv2.imwrite(str(carpeta / "rugosidad.png"), rugosidad)


def importar_texturas(u, forzar=False, solo=None):
    for asset, (archivo, tipo) in TEXTURAS.items():
        if solo and asset not in solo:
            continue
        if not archivo.exists():
            sys.exit(f"Falta {archivo}: ejecuta descargar_recursos.py y calibrar_colores.py"
                     + (" (o desgaste_lineas.py / piso_lote.py)" if tipo == "datos" else ""))
        ruta = f"{CARPETA_TEX}/{asset}"
        existe = u.herramienta(ASSET, "exists", path=ruta)
        if forzar and existe:
            # import_file no sobrescribe: se borra la textura vieja (los grafos que la usaban ya se vaciaron).
            if not u.herramienta(ASSET, "delete", path=ruta):
                sys.exit(f"No se pudo borrar {ruta} para reimportarla")
            existe = False
        if not existe:
            u.herramienta("editor_toolset.toolsets.texture.TextureTools", "import_file", folder_path=CARPETA_TEX,
                          asset_name=asset, source_file=str(archivo))
        ref = {"refPath": f"{ruta}.{asset}"}
        # Los PNG se importan como TC_EditorIcon sin mipmaps, que altera los colores en los materiales:
        # se fija siempre la compresión, los mipmaps y el sRGB según el tipo de mapa.
        # Los mapas de datos van sin comprimir, sin mipmaps (con ellos A se mezcla con el vacío de lejos) y sin repetir.
        props = {"color": {"CompressionSettings": "TC_Default", "SRGB": True},
                 "normal": {"CompressionSettings": "TC_Normalmap", "SRGB": False},
                 "lineal": {"CompressionSettings": "TC_Default", "SRGB": False},
                 "datos": {"CompressionSettings": "TC_VectorDisplacementmap", "SRGB": False,
                           "MipGenSettings": "TMGS_NoMipmaps", "AddressX": "TA_Clamp", "AddressY": "TA_Clamp"}}[tipo]
        props.setdefault("MipGenSettings", "TMGS_FromTextureGroup")
        u.herramienta(OBJECT, "set_properties", instance=ref, values=json.dumps(props))
    u.herramienta(ASSET, "save_assets", asset_paths=[f"{CARPETA_TEX}/{a}" for a in (solo or TEXTURAS)])
    print(f"Texturas importadas: {len(solo or TEXTURAS)}")


def soltar_y_reimportar(u, material, textura):
    """Los mapas medidos en el video (T_DesgasteLote, T_PisoLote) cambian cada vez que se miden de nuevo: se sueltan
    del grafo viejo del material y se reimportan siempre."""
    if u.herramienta(ASSET, "exists", path=f"{CARPETA_MATERIALES}/{material}"):
        Grafo(u, material).terminar()
    importar_texturas(u, forzar=True, solo=[textura])


def material_concreto(u, tinte):
    soltar_y_reimportar(u, "M_Concreto", "T_PisoLote")
    g = Grafo(u, "M_Concreto")
    uv = g.uv_mundo("TamanoTextura", TAMANO_CONCRETO)
    col = g.textura("Color", "T_Concreto_Color", uv)
    rug = g.textura("Rugosidad", "T_Concreto_Rugosidad", uv)
    nor = g.textura("Normal", "T_Concreto_Normal", uv)
    # Variación de tono a gran escala: la misma textura muy ampliada, desaturada, entre MACRO_RANGO.
    uv_macro = g.uv_mundo("TamanoMacro", TAMANO_MACRO)
    macro = g.textura("ColorMacro", "T_Concreto_Color", uv_macro)
    gris = g.nodo("Desaturation")
    g.unir(macro, "RGB", gris, "None")
    var = g.nodo("LinearInterpolate", ConstA=MACRO_RANGO[0], ConstB=MACRO_RANGO[1])
    g.unir(gris, "", var, "Alpha")
    # En el lote, el tono medido en el video (factor por canal = 2 x RGB del mapa).
    mapa = g.textura("MapaPiso", "T_PisoLote", g.uv_mundo("TamanoMapaPiso", LADO_MAPA_DESGASTE))
    factor = g.op("Multiply", mapa, g.nodo("Constant", R=2.0), sa="RGB")
    tono = g.nodo("LinearInterpolate")
    g.unir(var, "", tono, "A")
    g.unir(factor, "", tono, "B")
    g.unir(g.op("Multiply", mapa, g.escalar("UsarMapaPiso", 0.0), sa="A"), "", tono, "Alpha")
    base = g.op("Multiply", g.op("Multiply", col, g.vector("Tinte", tinte), sa="RGB"), tono)
    color, rugosidad = g.humedad(base, rug, sal_rug="R")
    color, rugosidad, normal = g.charcos(color, rugosidad, nor, sal_nor="RGB")
    g.salida(color, "", "MP_BaseColor")
    g.salida(rugosidad, "", "MP_Roughness")
    g.salida(normal, "", "MP_Normal")
    return g.terminar()


def material_asfalto(u):
    g = Grafo(u, "M_Asfalto")
    uv = g.uv_mundo("TamanoTextura", TAMANO_ASFALTO)
    col = g.textura("Color", "T_Asfalto_Color", uv)
    rug = g.textura("Rugosidad", "T_Asfalto_Rugosidad", uv)
    nor = g.textura("Normal", "T_Asfalto_Normal", uv)
    macro = g.textura("TonoMacro", "T_Charcos", g.uv_mundo("TamanoMacro", TAMANO_MACRO_ASFALTO))
    var = g.nodo("LinearInterpolate", ConstA=MACRO_ASFALTO[0], ConstB=MACRO_ASFALTO[1])
    g.unir(macro, "R", var, "Alpha")
    color, rugosidad = g.humedad(g.op("Multiply", col, var, sa="RGB"), rug, sal_rug="R")
    color, rugosidad, normal = g.charcos(color, rugosidad, nor, sal_nor="RGB")
    g.salida(color, "", "MP_BaseColor")
    g.salida(rugosidad, "", "MP_Roughness")
    g.salida(normal, "", "MP_Normal")
    return g.terminar()


def material_pintura(u, color_objetivo, norm_detalle, color_crema):
    soltar_y_reimportar(u, "M_PinturaLinea", "T_DesgasteLote")
    g = Grafo(u, "M_PinturaLinea")
    uv = g.uv_mundo("TamanoTextura", TAMANO_PINTURA)
    col = g.textura("Color", "T_Pintura_Color", uv)
    rug = g.textura("Rugosidad", "T_Pintura_Rugosidad", uv)
    nor = g.textura("Normal", "T_Pintura_Normal", uv)
    # La textura solo aporta detalle de luminancia; el color sale de la foto.
    detalle = g.nodo("Desaturation")
    g.unir(col, "RGB", detalle, "None")
    # Mapa medido en el video (desgaste_lineas.py): R = umbral de desgaste, G = fuerza / 2, B = (tono + 1) / 2,
    # A = medido.
    mapa = g.textura("MapaDesgaste", "T_DesgasteLote", g.uv_mundo("TamanoMapaDesgaste", LADO_MAPA_DESGASTE))
    peso = g.op("Multiply", mapa, g.escalar("UsarMapaDesgaste", 0.0), sa="A")
    # Tono: lleva ColorPintura hacia ColorCrema (1) o lo aleja (< 0), línea por línea.
    tono = g.nodo("LinearInterpolate")
    g.unir(g.vector("ColorPintura", color_objetivo), "", tono, "A")
    g.unir(g.vector("ColorCrema", color_crema), "", tono, "B")
    g.unir(g.op("Multiply", g.op("Subtract", g.op("Multiply", mapa, g.nodo("Constant", R=2.0), sa="B"),
                                 g.nodo("Constant", R=1.0)), peso), "", tono, "Alpha")
    base = g.op("Multiply", g.op("Multiply", detalle, g.escalar("NormalizarDetalle", norm_detalle)), tono)
    # Fuerza: lleva el color del piso al de la pintura con ese peso (1 = la pintura tal cual; con más de 1 extrapola).
    # El contraste línea / piso pasa de q a 1 + fuerza (q - 1), y la croma de la diferencia pintura - piso no cambia.
    fuerza = g.nodo("LinearInterpolate", ConstA=1.0)
    g.unir(g.op("Multiply", mapa, g.nodo("Constant", R=2.0), sa="G"), "", fuerza, "B")
    g.unir(peso, "", fuerza, "Alpha")
    con_fuerza = g.nodo("LinearInterpolate")
    g.unir(g.vector("ColorPiso", [round(float(v * ALBEDO_CONCRETO), 4) for v in lineal(COLOR_VIDEO["piso"])]), "",
           con_fuerza, "A")
    g.unir(base, "", con_fuerza, "B")
    g.unir(fuerza, "", con_fuerza, "Alpha")
    base = con_fuerza
    # Desgaste: donde la máscara es clara (concreto descubierto) la pintura desaparece (material masked).
    uv_d = g.uv_mundo("TamanoDesgaste", TAMANO_DESGASTE)
    mask_tex = g.textura("Desgaste", "T_Desgaste_Pintura", uv_d)
    lum = g.nodo("Desaturation")
    g.unir(mask_tex, "RGB", lum, "None")
    macro = g.textura("DesgasteMacro", "T_Charcos", g.uv_mundo("TamanoDesgasteMacro", TAMANO_DESGASTE_MACRO))
    umbral = g.nodo("LinearInterpolate")
    g.unir(g.escalar("UmbralDesgaste", DESGASTE_UMBRAL), "", umbral, "A")
    g.unir(g.escalar("UmbralDesgasteMin", DESGASTE_UMBRAL_MIN), "", umbral, "B")
    g.unir(macro, "R", umbral, "Alpha")
    medido = g.nodo("LinearInterpolate")
    g.unir(umbral, "", medido, "A")
    g.unir(mapa, "R", medido, "B")
    g.unir(peso, "", medido, "Alpha")
    umbral = medido
    paso = g.nodo("SmoothStep")
    g.unir(g.op("Subtract", umbral, g.nodo("Constant", R=0.03)), "", paso, "Min")
    g.unir(g.op("Add", umbral, g.nodo("Constant", R=0.03)), "", paso, "Max")
    g.unir(lum, "", paso, "Value")
    opacidad = g.nodo("OneMinus")
    g.unir(paso, "", opacidad, "None")
    color, rugosidad = g.humedad(base, rug, sal_rug="R")
    color, rugosidad, normal = g.charcos(color, rugosidad, nor, sal_nor="RGB")
    g.salida(color, "", "MP_BaseColor")
    g.salida(rugosidad, "", "MP_Roughness")
    g.salida(normal, "", "MP_Normal")
    g.salida(opacidad, "", "MP_OpacityMask")
    return g.terminar(BlendMode="BLEND_Masked", OpacityMaskClipValue=0.5)


def material_tope(u, tinte_lados, tinte_extremos):
    g = Grafo(u, "M_Tope")
    # Cara superior: la foto real del tope con las UV del cubo (0..1 por cara).
    uv = g.nodo("TextureCoordinate")
    if TOPE_FOTO_GIRADA:
        # ComponentMask trae R y G activados por defecto: siempre se fijan los cuatro canales.
        u_c = g.nodo("ComponentMask", R=True, G=False, B=False, A=False)
        v_c = g.nodo("ComponentMask", R=False, G=True, B=False, A=False)
        g.unir(uv, "", u_c, "None")
        g.unir(uv, "", v_c, "None")
        uv = g.op("AppendVector", v_c, u_c)
    foto = g.op("Multiply", g.textura("FotoSuperior", "T_Tope_Foto", uv),
                g.vector("TinteSuperior", [TOPE_TINTE_SUPERIOR] * 3), sa="RGB")
    # Costados: concreto blanco con una fracción de la textura.
    uv_c = g.nodo("TextureCoordinate", UTiling=TOPE_TILING_COSTADOS, VTiling=TOPE_TILING_COSTADOS)
    col_c = g.textura("ColorCostados", "T_TopeConcreto_Color", uv_c)
    rug = g.textura("Rugosidad", "T_TopeConcreto_Rugosidad", uv_c)
    nor = g.textura("Normal", "T_TopeConcreto_Normal", uv_c)
    # Lados largos claros y puntas oscuras según la normal en X.
    normal_ws = g.nodo("VertexNormalWS")
    nx = g.nodo("ComponentMask", R=True, G=False, B=False, A=False)
    g.unir(normal_ws, "", nx, "None")
    abs_x = g.nodo("Abs")
    g.unir(nx, "", abs_x, "None")
    extremo = g.nodo("SmoothStep", ConstMin=TOPE_EXTREMO_NORMAL[0], ConstMax=TOPE_EXTREMO_NORMAL[1])
    g.unir(abs_x, "", extremo, "Value")
    tinte = g.nodo("LinearInterpolate")
    g.unir(g.vector("TinteLados", tinte_lados), "", tinte, "A")
    g.unir(g.vector("TinteExtremos", tinte_extremos), "", tinte, "B")
    g.unir(extremo, "", tinte, "Alpha")
    costados = g.op("Multiply", col_c, tinte, sa="RGB")
    # Máscara "mira hacia arriba" con la normal en mundo.
    z = g.nodo("ComponentMask", R=False, G=False, B=True, A=False)
    g.unir(normal_ws, "", z, "None")
    arriba = g.nodo("SmoothStep", ConstMin=TOPE_PINTADO[0], ConstMax=TOPE_PINTADO[1])
    g.unir(z, "", arriba, "Value")
    base = g.nodo("LinearInterpolate")
    g.unir(costados, "", base, "A")
    g.unir(foto, "", base, "B")
    g.unir(arriba, "", base, "Alpha")
    color, rugosidad = g.humedad(base, rug, sal_rug="R")
    g.salida(color, "", "MP_BaseColor")
    g.salida(rugosidad, "", "MP_Roughness")
    g.salida(nor, "RGB", "MP_Normal")
    return g.terminar()


def instancia(u, nombre, padre, vectores=None, escalares=None):
    ruta = f"{CARPETA_MATERIALES}/{nombre}"
    if u.herramienta(ASSET, "exists", path=ruta):
        mi = {"refPath": f"{ruta}.{nombre}"}
        u.herramienta(MAT_INST, "clear_parameters", instance=mi)
        u.herramienta(MAT_INST, "set_parent", instance=mi, parent=padre)
    else:
        mi = u.herramienta(MAT_INST, "create", folder_path=CARPETA_MATERIALES, asset_name=nombre, parent=padre)
    for k, (r, g, b) in (vectores or {}).items():
        u.herramienta(MAT_INST, "set_vector_parameter", instance=mi, name=k, value={"r": r, "g": g, "b": b, "a": 1})
    for k, v in (escalares or {}).items():
        u.herramienta(MAT_INST, "set_scalar_parameter", instance=mi, name=k, value=v)
    u.herramienta(ASSET, "save_assets", asset_paths=[ruta])
    return mi


def materiales_lote(u, construir=True, reimportar=False):
    """Asegura las instancias del lote y devuelve {nombre: ref}. Con construir=False solo las busca."""
    nombres = ("MI_Concreto", "MI_LineaBlanca", "MI_LineaAmarilla", "MI_LineaCrema", "MI_Tope")
    if not construir:
        return {n: {"refPath": f"{CARPETA_MATERIALES}/{n}.{n}"} for n in nombres}
    tintes = json.loads((RAIZ / "Scripts" / "datos" / "tintes.json").read_text(encoding="utf-8"))
    if reimportar:
        for nombre in ("M_Concreto", "M_PinturaLinea", "M_Tope"):   # quita las referencias a las texturas viejas
            if u.herramienta(ASSET, "exists", path=f"{CARPETA_MATERIALES}/{nombre}"):
                Grafo(u, nombre).terminar()
    generar_relieve_charcos()
    importar_texturas(u, forzar=reimportar)
    factor = lineal(COLOR_VIDEO["piso"]) / lineal(tintes["concreto"]["color_textura_srgb"])
    m_conc = material_concreto(u, [round(float(f * ALBEDO_CONCRETO), 4) for f in factor])

    def pintura(nombre):
        return [round(float(v * PINTURA_ESCALA), 4) for v in lineal(PINTURA[nombre])]

    color_pintura = pintura("blanca")
    img = cv2.resize(cv2.imread(str(TEXTURAS["T_Pintura_Color"][0])), (512, 512)).astype(float)
    lum = (lineal(img[..., ::-1]) @ np.array([0.3, 0.59, 0.11])).mean()   # pesos de Desaturation
    m_pint = material_pintura(u, color_pintura, round(float(1 / lum), 4), pintura("crema"))
    m_tope = material_tope(u, *([round(float(f * escala), 4) for f in tintes["tope"]["factor_lineal"]]
                                for escala in (TOPE_LADOS_ESCALA, TOPE_EXTREMOS_ESCALA)))
    print("Materiales: M_Concreto, M_PinturaLinea, M_Tope")
    return {
        "MI_Concreto": instancia(u, "MI_Concreto", m_conc, escalares={"UsarMapaPiso": 1.0}),
        **{f"MI_Linea{n.capitalize()}": instancia(u, f"MI_Linea{n.capitalize()}", m_pint,
                                                  vectores={"ColorPintura": pintura(n)},
                                                  escalares={"UsarMapaDesgaste": 1.0})
           for n in ("blanca", "amarilla", "crema")},
        "MI_Tope": instancia(u, "MI_Tope", m_tope),
    }


if __name__ == "__main__":
    print("Instancias:", ", ".join(materiales_lote(Unreal(), reimportar="--reimportar" in sys.argv)))
