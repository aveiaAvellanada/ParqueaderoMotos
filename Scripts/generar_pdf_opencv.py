# -*- coding: utf-8 -*-
"""Arma docs/OpenCV_y_YOLO_ParqueaderoMotos.pdf: dónde, cómo y para qué se usó OpenCV (y YOLO) en el proyecto.

Uso (con el Python del sistema, que tiene reportlab; el venv del proyecto no lo tiene):
    py -3.12 -X utf8 Scripts\\generar_pdf_opencv.py

Antes hay que correr, con el venv:
    Scripts\\opencv_capturar_pasos.py   (con Unreal abierto: guarda los pasos intermedios en runs/opencv_explicado/)
    Scripts\\generar_figuras_opencv.py  (figuras en docs/opencv_explicado/img/ y cifras en docs/opencv_explicado/datos.json)
Usa también imágenes ya existentes del proyecto (docs/capturas, dataset, runs/motos/final, runs/demo).
"""
import json
import re
import shutil
from pathlib import Path

from PIL import Image as PImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Flowable, Frame, Image, KeepTogether, NextPageTemplate,
                                PageBreak, PageTemplate, Paragraph, Preformatted, Spacer, Table, TableStyle)
from reportlab.platypus.flowables import PageBreakIfNotEmpty
from reportlab.platypus.tableofcontents import TableOfContents

RAIZ = Path(__file__).resolve().parent.parent
FIG = RAIZ / "docs" / "opencv_explicado" / "img"
D = json.loads((RAIZ / "docs" / "opencv_explicado" / "datos.json").read_text(encoding="utf-8"))
SALIDA = RAIZ / "docs" / "OpenCV_y_YOLO_ParqueaderoMotos.pdf"
CACHE = RAIZ / "runs" / "opencv_explicado" / "pdf_cache"   # copias reducidas de las imágenes (fuera de git)
FINAL = RAIZ / "runs" / "motos" / "final"
DEMO = RAIZ / "runs" / "demo" / "comprobacion" / "20261102-153928_s5008"
PRUEBA_CAMARA = RAIZ / "dataset" / "prueba_camara"

# --- letras y colores --------------------------------------------------------------------------------
FUENTES = "C:/Windows/Fonts/"
for nombre, archivo in (("Segoe", "segoeui"), ("Segoe-B", "segoeuib"), ("Segoe-I", "segoeuii"), ("Segoe-BI", "segoeuiz"),
                        ("Consolas", "consola"), ("Consolas-B", "consolab")):
    pdfmetrics.registerFont(TTFont(nombre, f"{FUENTES}{archivo}.ttf"))
registerFontFamily("Segoe", normal="Segoe", bold="Segoe-B", italic="Segoe-I", boldItalic="Segoe-BI")
registerFontFamily("Consolas", normal="Consolas", bold="Consolas-B", italic="Consolas", boldItalic="Consolas-B")

ANCHO_PAG, ALTO_PAG = A4
MARGEN = 1.9 * cm
UTIL = ANCHO_PAG - 2 * MARGEN
BANDA = 8.0 * cm

AZUL = colors.HexColor("#0B4F6C")
VERDE = colors.HexColor("#2E7D32")
VERDE_CLARO = colors.HexColor("#ECF6EC")
MORADO = colors.HexColor("#6A1B9A")
MORADO_CLARO = colors.HexColor("#F4EAF8")
CELESTE = colors.HexColor("#EAF2F8")
AMBAR = colors.HexColor("#B26A00")
AMBAR_CLARO = colors.HexColor("#FFF5DC")
GRIS = colors.HexColor("#5F6368")
GRIS_CLARO = colors.HexColor("#F3F4F6")
LINEA = colors.HexColor("#D5D9DE")
TINTA = colors.HexColor("#202124")


def estilo(nombre, **kw):
    base = dict(fontName="Segoe", fontSize=9.6, leading=13.8, textColor=TINTA, spaceAfter=5)
    base.update(kw)
    return ParagraphStyle(nombre, **base)


E = {
    "cuerpo": estilo("cuerpo", alignment=TA_JUSTIFY),
    "lista": estilo("lista", leftIndent=14, bulletIndent=3, spaceAfter=2.6),
    "h1": estilo("h1", fontName="Segoe-B", fontSize=17, leading=21, textColor=AZUL, spaceAfter=2),
    "h2": estilo("h2", fontName="Segoe-B", fontSize=12.2, leading=15.5, textColor=AZUL, spaceBefore=10, spaceAfter=4),
    "h3": estilo("h3", fontName="Segoe-B", fontSize=10, leading=13.5, spaceBefore=6, spaceAfter=3),
    "entrada": estilo("entrada", fontName="Segoe-I", fontSize=9.8, leading=14, textColor=GRIS, spaceAfter=8),
    "pie": estilo("pie", fontName="Segoe-I", fontSize=8, leading=10.6, textColor=GRIS, spaceBefore=3, spaceAfter=10),
    "etiqueta": estilo("etiqueta", fontSize=7.6, leading=9.4, alignment=TA_CENTER, spaceAfter=0),
    "celda": estilo("celda", fontSize=7.9, leading=10.2, spaceAfter=0),
    "celda_c": estilo("celda_c", fontSize=7.9, leading=10.2, spaceAfter=0, alignment=TA_CENTER),
    "celda_t": estilo("celda_t", fontName="Segoe-B", fontSize=7.9, leading=10.2, spaceAfter=0, textColor=colors.white),
    "caja": estilo("caja", fontSize=9.2, leading=13.2, spaceAfter=3),
    "caja_lista": estilo("caja_lista", fontSize=9.2, leading=13.2, spaceAfter=2, leftIndent=12, bulletIndent=1),
    "codigo_titulo": estilo("codigo_titulo", fontSize=7.4, leading=9, textColor=GRIS, spaceAfter=0),
    "flecha": estilo("flecha", fontSize=6.9, leading=8.2, alignment=TA_CENTER, textColor=VERDE, spaceAfter=0),
    "paso": estilo("paso", fontName="Segoe-B", fontSize=9.4, leading=12, textColor=colors.white, spaceAfter=0),
    "toc0": estilo("toc0", fontName="Segoe-B", fontSize=10, leading=15, leftIndent=0, spaceAfter=0),
    "toc1": estilo("toc1", fontSize=9, leading=12.4, leftIndent=16, spaceAfter=0, textColor=GRIS),
    "portada_sup": estilo("portada_sup", fontName="Segoe-B", fontSize=8.6, leading=11, textColor=colors.HexColor("#BFE3F2")),
    "portada_tit": estilo("portada_tit", fontName="Segoe-B", fontSize=29, leading=34, textColor=colors.white),
    "portada_sub": estilo("portada_sub", fontSize=12.4, leading=17, textColor=colors.HexColor("#E3F1F7")),
}
VERDE_CODIGO = "#1B5E20"


# --- texto -------------------------------------------------------------------------------------------
def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def md(texto, color_codigo=VERDE_CODIGO):
    """Marcas mínimas: `código`, **negrita**, __cursiva__ y saltos de línea."""
    salida = []
    for parte in re.split(r"(`[^`]+`)", texto):
        if len(parte) > 1 and parte[0] == parte[-1] == "`":
            salida.append(f'<font name="Consolas" color="{color_codigo}">{esc(parte[1:-1])}</font>')
        else:
            t = esc(parte)
            t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
            t = re.sub(r"__(.+?)__", r"<i>\1</i>", t)
            salida.append(t)
    return "".join(salida).replace("\n", "<br/>")


def num(x, dec=0):
    s = f"{x:,.{dec}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def pct(x, dec=1):
    return f"{num(100 * x, dec)} %"


def P(texto, est="cuerpo"):
    return Paragraph(md(texto), E[est])


def L(*items, est="lista"):
    return [Paragraph(md(i), E[est], bulletText="•") for i in items]


def h1(texto, entrada=None):
    salida = [PageBreakIfNotEmpty(), Paragraph(esc(texto), E["h1"]), Linea(UTIL, AZUL, 1.4), Spacer(1, 7)]
    if entrada:
        salida.append(P(entrada, "entrada"))
    return salida


def h2(texto, reservar=5.5 * cm):
    """Título de subsección; pasa a la página siguiente si queda menos de `reservar` (evita títulos huérfanos)."""
    return [CondPageBreak(reservar), Paragraph(esc(texto), E["h2"])]


def h3(texto):
    return [CondPageBreak(3.5 * cm), Paragraph(md(texto), E["h3"])]


class Linea(Flowable):
    def __init__(self, ancho, color, grosor):
        super().__init__()
        self.width, self.color, self.grosor = ancho, color, grosor

    def wrap(self, *a):
        return self.width, self.grosor + 1

    def draw(self):
        self.canv.setStrokeColor(self.color)
        self.canv.setLineWidth(self.grosor)
        self.canv.line(0, 0, self.width, 0)


# --- cajas -------------------------------------------------------------------------------------------
def caja(titulo, contenido, fondo, borde, color_titulo):
    filas = [[Paragraph(esc(titulo), estilo("t", fontName="Segoe-B", fontSize=8.8, leading=12, textColor=color_titulo,
                                              spaceAfter=1))]]
    for x in contenido:
        if isinstance(x, str):
            x = Paragraph(md(x[2:]), E["caja_lista"], bulletText="•") if x.startswith("• ") else Paragraph(md(x), E["caja"])
        filas.append([x])
    t = Table(filas, colWidths=[UTIL])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), fondo), ("LINEBEFORE", (0, 0), (0, -1), 3, borde),
        ("LEFTPADDING", (0, 0), (-1, -1), 11), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
        ("TOPPADDING", (0, 0), (-1, 0), 7), ("BOTTOMPADDING", (0, -1), (-1, -1), 7)]))
    t.spaceAfter = 8
    return [KeepTogether([t])]


def simple(*contenido, titulo="En palabras simples"):
    return caja(titulo, contenido, VERDE_CLARO, VERDE, VERDE)


def tecnico(*contenido, titulo="Cómo está hecho"):
    return caja(titulo, contenido, CELESTE, AZUL, AZUL)


def ojo(*contenido, titulo="Precisión"):
    return caja(titulo, contenido, AMBAR_CLARO, AMBAR, AMBAR)


def yolo_caja(*contenido, titulo="YOLO"):
    return caja(titulo, contenido, MORADO_CLARO, MORADO, MORADO)


def codigo(texto, origen):
    pre = Preformatted(texto.strip("\n"), estilo("pre", fontName="Consolas", fontSize=7.2, leading=9.3, spaceAfter=0))
    t = Table([[Paragraph(md(origen), E["codigo_titulo"])], [pre]], colWidths=[UTIL])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), GRIS_CLARO), ("BOX", (0, 0), (-1, -1), 0.5, LINEA),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, 0), 4), ("BOTTOMPADDING", (0, 0), (-1, 0), 2),
        ("TOPPADDING", (0, 1), (-1, 1), 2), ("BOTTOMPADDING", (0, 1), (-1, 1), 6)]))
    t.spaceAfter = 8
    return [KeepTogether(t)]


def tabla(filas, anchos, centrar=(), resaltar=()):
    datos = []
    for i, fila in enumerate(filas):
        celdas = []
        for j, v in enumerate(fila):
            if isinstance(v, str):
                est = "celda_t" if i == 0 else ("celda_c" if j in centrar else "celda")
                v = Paragraph(md(v), E[est])
            celdas.append(v)
        datos.append(celdas)
    t = Table(datos, colWidths=anchos, repeatRows=1)
    estilos = [("BACKGROUND", (0, 0), (-1, 0), AZUL), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
               ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINEA), ("LEFTPADDING", (0, 0), (-1, -1), 5),
               ("RIGHTPADDING", (0, 0), (-1, -1), 5), ("TOPPADDING", (0, 0), (-1, -1), 3.2),
               ("BOTTOMPADDING", (0, 0), (-1, -1), 3.6)]
    for i in range(1, len(filas)):
        if i % 2 == 0:
            estilos.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#F7F8FA")))
    for i in resaltar:
        estilos.append(("BACKGROUND", (0, i), (-1, i), VERDE_CLARO))
    t.setStyle(TableStyle(estilos))
    t.spaceAfter = 9
    return [t]


# --- imágenes ----------------------------------------------------------------------------------------
_aspectos = {}


def ruta_de(r):
    r = Path(r)
    return r if r.is_absolute() else FIG / r


def aspecto(r):
    r = ruta_de(r)
    if r not in _aspectos:
        with PImage.open(r) as im:
            _aspectos[r] = im.size[0] / im.size[1]
    return _aspectos[r]


def preparar(r, ancho_pt):
    """Copia reducida (unos 180 ppp) para que el PDF no pese de más: PNG si tiene pocos colores, JPEG si es foto."""
    r = ruta_de(r)
    CACHE.mkdir(parents=True, exist_ok=True)
    with PImage.open(r) as im:
        w, h = im.size
        objetivo = min(w, max(80, round(ancho_pt * 2.5)))
        base = CACHE / f"{r.parent.name}_{r.stem}_{objetivo}"
        for ext in (".png", ".jpg"):
            if base.with_suffix(ext).exists():
                return str(base.with_suffix(ext))
        im = im.convert("RGB")
        if objetivo < w:
            im = im.resize((objetivo, max(1, round(h * objetivo / w))), PImage.LANCZOS)
        if im.getcolors(maxcolors=3000) is not None:
            destino = base.with_suffix(".png")
            im.save(destino, optimize=True)
        else:
            destino = base.with_suffix(".jpg")
            im.save(destino, quality=88, subsampling=0, optimize=True)
    return str(destino)


def img(r, ancho=None, alto=None):
    a = aspecto(r)
    if ancho is None:
        ancho = alto * a
    if alto is None:
        alto = ancho / a
    return Image(preparar(r, ancho), width=ancho, height=alto)


def fila(items, flechas=None, ancho=UTIL, alto_max=None, sep=7, ancho_flecha=46):
    """Imágenes de la misma altura en una fila, con su rótulo debajo y, si se piden, flechas con texto entre ellas.
    items: [(ruta, rótulo)]. flechas: textos de cada flecha (len(items) - 1)."""
    aspectos = [aspecto(r) for r, _ in items]
    huecos = sum(sep if flechas is None or flechas[i] is None else ancho_flecha for i in range(len(items) - 1))
    alto = (ancho - huecos - 2) / sum(aspectos)
    if alto_max:
        alto = min(alto, alto_max)
    fila_img, fila_rot, anchos = [], [], []
    for i, ((r, rotulo), a) in enumerate(zip(items, aspectos)):
        if i:
            if flechas is not None and flechas[i - 1] is not None:
                texto = flechas[i - 1]
                fila_img.append(Paragraph(f'<font size="17" color="#2E7D32">→</font><br/>{md(texto)}', E["flecha"]))
                anchos.append(ancho_flecha)
            else:
                fila_img.append("")
                anchos.append(sep)
            fila_rot.append("")
        fila_img.append(img(r, alto * a, alto))
        fila_rot.append(Paragraph(md(rotulo), E["etiqueta"]) if rotulo else "")
        anchos.append(alto * a)
    filas = [fila_img, fila_rot] if any(fila_rot) else [fila_img]
    t = Table(filas, colWidths=anchos)
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, 0), "MIDDLE"), ("VALIGN", (0, 1), (-1, -1), "TOP"),
                           ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 1),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    t.hAlign = "CENTER"
    return t


_figuras = [0]


def figura(contenido, pie):
    _figuras[0] += 1
    if not isinstance(contenido, list):
        contenido = [contenido]
    return [KeepTogether(contenido + [Paragraph(f"<b>Figura {_figuras[0]}.</b> {md(pie)}", E["pie"])])]


def paso(numero, titulo, opencv, texto, r_img, r_zoom, color=AZUL):
    """Un paso de la cadena de aspecto de cámara: barra con el título, explicación e imagen completa + ampliación."""
    barra = Table([[Paragraph(f"Paso {numero} · {esc(titulo)}" + (f'<font name="Segoe" size="8.4" color="#CFE8F3">'
                                                                   f'   {md(opencv, "#FFE082")}</font>' if opencv else ""), E["paso"])]],
                  colWidths=[UTIL])
    barra.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), color), ("LEFTPADDING", (0, 0), (-1, -1), 7),
                               ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    return [KeepTogether([barra, Spacer(1, 3), P(texto, "caja"),
                          fila([(r_img, "imagen completa"), (r_zoom, "ampliación de la misma zona en todos los pasos")],
                               alto_max=132), Spacer(1, 9)])]  # el último espacio se pierde al final de página


# --- diagrama del recorrido ----------------------------------------------------------------------------
class Recorrido(Flowable):
    """Diagrama de bloques del proyecto: verde = OpenCV, morado = YOLO, gris = Unreal, blanco = archivos."""
    TIPOS = {"opencv": (VERDE_CLARO, VERDE), "yolo": (MORADO_CLARO, MORADO), "unreal": (colors.HexColor("#ECEFF1"), GRIS),
             "archivo": (colors.white, colors.HexColor("#90A4AE"))}

    def __init__(self, ancho=UTIL):
        super().__init__()
        self.width, self.height = ancho, 300
        cw, gap = 84, (ancho - 5 * 84) / 4
        x = [i * (cw + gap) for i in range(5)]
        y = {1: 246, 2: 174, 3: 88, 4: 6}
        h = 50
        self.cw, self.h = cw, h
        self.nodos = {
            "U": (x[0], (y[1] + y[2]) / 2, "unreal", ["Unreal Engine", "escena 3D: motos,", "hora y clima"]),
            "R": (x[1], y[1], "opencv", ["Recorte", "cv2.warpAffine"]),
            "A": (x[2], y[1], "opencv", ["Aspecto de cámara", "cv2.remap, GaussianBlur,", "putText, imencode"]),
            "I": (x[3], y[1], "archivo", ["Imagen final", ".jpg 1280 × 720"]),
            "M": (x[1], y[2], "opencv", ["Máscara recortada", "cv2.warpAffine", "(vecino más cercano)"]),
            "N": (x[2], y[2], "opencv", ["Anotación", "cv2.fillPoly, cv2.dilate,", "cvtColor"]),
            "T": (x[3], y[2], "archivo", ["Etiquetas YOLO", ".txt (una línea", "por moto)"]),
            "S": (x[4], (y[1] + y[2]) / 2, "archivo", ["Dataset", "3000 imágenes", "(revisión: rectangle)"]),
            "E": (x[4], y[3], "yolo", ["YOLO: entrenamiento", "(OpenCV dentro de", "Ultralytics)"]),
            "W": (x[3], y[3], "archivo", ["best.pt", "modelo entrenado"]),
            "Y": (x[2], y[3], "yolo", ["YOLO: detección", "cajas de motos", "en cada cámara"]),
            "P": (x[1], y[3], "opencv", ["Puestos", "findHomography, remap,", "integral"]),
            "Z": (x[0], y[3], "opencv", ["Mapa y demostración", "rectangle, polylines,", "putText"]),
            "V": (x[2], y[4], "opencv", ["Video o cámaras", "cv2.VideoCapture,", "imdecode, resize"]),
        }
        self.flechas = [("U", "R", "h"), ("R", "A", "h"), ("A", "I", "h"), ("U", "M", "h"), ("M", "N", "h"),
                        ("N", "T", "h"), ("I", "S", "h"), ("T", "S", "h"), ("S", "E", "v"), ("E", "W", "h"),
                        ("W", "Y", "h"), ("Y", "P", "h"), ("P", "Z", "h"), ("V", "Y", "v")]

    def wrap(self, *a):
        return self.width, self.height

    def _caja(self, clave):
        x, y, tipo, lineas = self.nodos[clave]
        return x, y, self.cw, self.h

    def draw(self):
        c = self.canv
        for a, b, modo in self.flechas:
            xa, ya, wa, ha = self._caja(a)
            xb, yb, wb, hb = self._caja(b)
            if modo == "h":
                derecha = xb > xa
                x0 = xa + wa if derecha else xa
                x1 = xb if derecha else xb + wb
                y0, y1 = ya + ha / 2, yb + hb / 2
                xm = (x0 + x1) / 2
                puntos = [(x0, y0), (xm, y0), (xm, y1), (x1, y1)]
            else:
                arriba = yb > ya
                x0, x1 = xa + wa / 2, xb + wb / 2
                y0 = ya + ha if arriba else ya
                y1 = yb if arriba else yb + hb
                puntos = [(x0, y0), (x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2), (x1, y1)]
            c.setStrokeColor(colors.HexColor("#78909C"))
            c.setLineWidth(1.1)
            p = c.beginPath()
            p.moveTo(*puntos[0])
            for q in puntos[1:]:
                p.lineTo(*q)
            c.drawPath(p, stroke=1, fill=0)
            (xp, yp), (xq, yq) = puntos[-2], puntos[-1]
            dx, dy = xq - xp, yq - yp
            largo = max((dx * dx + dy * dy) ** 0.5, 1e-6)
            ux, uy = dx / largo, dy / largo
            c.setFillColor(colors.HexColor("#78909C"))
            p = c.beginPath()
            p.moveTo(xq, yq)
            p.lineTo(xq - 6 * ux + 3.2 * uy, yq - 6 * uy - 3.2 * ux)
            p.lineTo(xq - 6 * ux - 3.2 * uy, yq - 6 * uy + 3.2 * ux)
            p.close()
            c.drawPath(p, stroke=0, fill=1)
        for clave, (x, y, tipo, lineas) in self.nodos.items():
            fondo, borde = self.TIPOS[tipo]
            c.setFillColor(fondo)
            c.setStrokeColor(borde)
            c.setLineWidth(1.2)
            c.roundRect(x, y, self.cw, self.h, 6, stroke=1, fill=1)
            total = 9.4 + 8.2 * (len(lineas) - 1)
            yt = y + self.h / 2 + total / 2 - 7.6
            for i, linea in enumerate(lineas):
                if i == 0:
                    c.setFont("Segoe-B", 7.6)
                    c.setFillColor(borde if tipo != "archivo" else TINTA)
                else:
                    c.setFont("Segoe", 6.7)
                    c.setFillColor(TINTA)
                c.drawCentredString(x + self.cw / 2, yt, linea)
                yt -= 9.4 if i == 0 else 8.2


# --- documento -----------------------------------------------------------------------------------------
class Documento(BaseDocTemplate):
    def afterFlowable(self, f):
        if isinstance(f, Paragraph) and f.style.name in ("h1", "h2"):
            texto = f.getPlainText()
            nivel = 0 if f.style.name == "h1" else 1
            clave = f"t{abs(hash(texto))}"
            self.canv.bookmarkPage(clave)
            self.canv.addOutlineEntry(texto, clave, level=nivel, closed=nivel > 0)
            self.notify("TOCEntry", (nivel, texto, self.page, clave))


def pagina_portada(canv, doc):
    canv.saveState()
    canv.setFillColor(AZUL)
    canv.rect(0, ALTO_PAG - BANDA, ANCHO_PAG, BANDA, stroke=0, fill=1)
    canv.setFillColor(VERDE)
    canv.rect(0, ALTO_PAG - BANDA - 0.16 * cm, ANCHO_PAG, 0.16 * cm, stroke=0, fill=1)
    y = ALTO_PAG - 1.9 * cm
    for texto, est, despues in (
            ("PROYECTO DE VISIÓN COMPUTACIONAL · PARQUEADERO DE MOTOS EN UNREAL ENGINE", "portada_sup", 10),
            ("OpenCV y YOLO en el parqueadero de motos", "portada_tit", 10),
            ("Dónde, cómo y para qué se usó cada herramienta, paso a paso y con imágenes reales del proyecto: "
             "cómo se veía cada imagen antes y después de cada transformación.", "portada_sub", 0)):
        p = Paragraph(esc(texto), E[est])
        _, h = p.wrap(UTIL, 400)
        p.drawOn(canv, MARGEN, y - h)
        y -= h + despues
    canv.setFont("Segoe", 7.4)
    canv.setFillColor(GRIS)
    canv.drawCentredString(ANCHO_PAG / 2, 1.0 * cm, "Generado con Scripts/generar_pdf_opencv.py a partir de las figuras "
                                                   "de Scripts/generar_figuras_opencv.py")
    canv.restoreState()


def pagina_normal(canv, doc):
    canv.saveState()
    canv.setFont("Segoe", 7.4)
    canv.setFillColor(GRIS)
    canv.drawString(MARGEN, ALTO_PAG - 1.15 * cm, "OpenCV y YOLO en el parqueadero de motos")
    canv.drawRightString(ANCHO_PAG - MARGEN, ALTO_PAG - 1.15 * cm, "ParqueaderoMotos · visión computacional")
    canv.setStrokeColor(LINEA)
    canv.setLineWidth(0.5)
    canv.line(MARGEN, ALTO_PAG - 1.3 * cm, ANCHO_PAG - MARGEN, ALTO_PAG - 1.3 * cm)
    canv.setFont("Segoe", 8)
    canv.drawCentredString(ANCHO_PAG / 2, 0.95 * cm, str(doc.page))
    canv.restoreState()


# --- contenido -----------------------------------------------------------------------------------------
def portada():
    s = []
    s.append(fila([("03_dia_paso0.jpg", "**1.** Lo que entrega Unreal (escena 35, cámara A)"),
                   ("03_dia_paso8.jpg", "**2.** Después de OpenCV: como una cámara de seguridad")],
                  flechas=["OpenCV"], ancho_flecha=50))
    s.append(Spacer(1, 6))
    s.append(fila([("07_anotacion_final.jpg", "**3.** Cajas calculadas solas con OpenCV: 171 motos"),
                   ("14_puestos_lectura.jpg", "**4.** YOLO detecta y OpenCV lo lleva a los puestos")],
                  flechas=["YOLO"], ancho_flecha=50))
    s.append(Spacer(1, 12))
    s.append(P("Este documento muestra dónde se usó **OpenCV** en el proyecto: para construir el parqueadero virtual, "
               "para convertir cada captura de Unreal en una imagen de cámara de seguridad, para calcular sin ayuda "
               "humana las etiquetas del dataset y para convertir las detecciones en puestos libres. También explica "
               "**cuándo y cómo entra YOLO**: qué se entrenó, con qué, y cómo se usan sus detecciones."))
    s += tabla([["Dato", "Valor"],
                ["Proyecto", "Simulación de un parqueadero de motos en Unreal Engine 5.8 para generar datos sintéticos "
                             "(imágenes + etiquetas) y entrenar un detector YOLO."],
                ["Herramientas", "Python 3.11.9 · OpenCV 5.0.0 (`opencv-python` 5.0.0.93) · Ultralytics 8.4.193 "
                                 "(YOLO26s) · PyTorch 2.15.0 con CUDA 13.2 · RTX 4060"],
                ["Resultado", "3000 imágenes de 1000 escenas · mAP50 0,987 en prueba · 96,3 % de puestos bien leídos"],
                ["Imágenes", "Todas salen del proyecto (ver nota en la página siguiente)."],
                ["Fecha", "Noviembre de 2026"]], [70, UTIL - 70])
    return s


def contenido():
    toc = TableOfContents(dotsMinLevel=0)
    toc.levelStyles = [E["toc0"], E["toc1"]]
    s = [NextPageTemplate("normal"), PageBreak(),
         Paragraph("Contenido", estilo("c", fontName="Segoe-B", fontSize=17, leading=21, textColor=AZUL)),
         Linea(UTIL, AZUL, 1.4), Spacer(1, 8), toc, Spacer(1, 14)]
    s += ojo("Todas las imágenes salen del proyecto. Las de las escenas **35** (día, 12:21, despejado), **15** (10:01, "
             "lluvia fuerte) y **131** (noche, 21:54) se volvieron a capturar en Unreal con el mismo código que generó "
             "el dataset, guardando los pasos intermedios que el dataset no guarda (`Scripts/opencv_capturar_pasos.py`). "
             "Al recalcular las anotaciones salen idénticas a las del dataset (171 motos anotadas y 12 descartadas en "
             "la cámara A de la escena 35), y la imagen final reconstruida paso a paso es byte a byte la misma que "
             "produce la cadena real.",
             "Las demás figuras vienen del dataset (`dataset/`), del entrenamiento (`runs/motos/final/`), de la "
             "demostración (`runs/demo/`) y de `docs/capturas/`, o se dibujaron para este documento con las mismas "
             "funciones del proyecto (`Scripts/generar_figuras_opencv.py`). Cuando una figura es solo una ilustración "
             "(no algo que el proyecto haga), se dice.", titulo="Sobre las imágenes")
    return s


def seccion_1():
    s = h1("1. Antes de empezar")
    s += h2("1.1 El proyecto en un minuto")
    s.append(P("Para entrenar un detector de motos hacen falta miles de fotos con cada moto encerrada en una caja. "
               "Tomarlas y dibujar las cajas a mano llevaría semanas, así que el proyecto las **fabrica**:"))
    s += L("En **Unreal Engine** se construyó una copia 3D de un parqueadero de **340 puestos**, con tres cámaras en "
           "postes (A y C a 5,5 m de altura, B a 7,5 m).",
           "En cada **escena** se ponen motos al azar (bien parqueadas, torcidas, en los pasillos, circulando), personas "
           "y hojas, y se elige la hora y el clima (día, amanecer o atardecer, noche, lluvia).",
           "Cada cámara toma una foto. Como el programa sabe dónde está cada moto en 3D, **calcula su caja sin que nadie "
           "la dibuje**.",
           "Con **3000 imágenes** así (1000 escenas × 3 cámaras) se entrenó **YOLO**.",
           "Con lo que YOLO detecta y la posición conocida de cada puesto, el sistema dice **cuántos puestos hay libres "
           "y dónde**, juntando las tres cámaras.")
    s += h2("1.2 ¿Qué hace OpenCV y qué hace YOLO?")
    s += tabla([["", "OpenCV", "YOLO"],
                ["Qué es", "Una biblioteca de procesamiento de imágenes: una caja de herramientas con cientos de "
                           "operaciones (recortar, deformar, desenfocar, dibujar, comparar píxeles, leer video).",
                 "Una red neuronal que aprende a encontrar objetos viendo ejemplos (__You Only Look Once__: mira la "
                 "imagen una sola vez y devuelve todas las cajas)."],
                ["¿Aprende?", "No. Hace exactamente la operación que se le pide, siempre igual.",
                 "Sí. Se entrena una vez con el dataset; después detecta motos en imágenes nuevas."],
                ["En este proyecto", "Fabrica texturas, transforma las capturas de Unreal en imágenes de cámara real, "
                                     "calcula las etiquetas, revisa, y convierte las detecciones en puestos.",
                 "YOLO26s preentrenado, ajustado con nuestras imágenes para una sola clase: `moto`."]],
               [70, (UTIL - 70) / 2, (UTIL - 70) / 2])
    s += simple("OpenCV es el **taller**: tijeras, regla, pinceles y lupa. YOLO es el **alumno** que aprende a reconocer "
                "motos con las fichas que preparó el taller, y después las reconoce solo. Al final, el taller vuelve a "
                "trabajar: toma lo que el alumno vio y lo traduce a puestos del parqueadero.")
    s += h2("1.3 El recorrido de una imagen", reservar=13 * cm)
    s += figura([Recorrido()], "Recorrido completo. **Verde**: pasos donde trabaja OpenCV. **Morado**: YOLO. "
                               "**Gris**: Unreal Engine. **Blanco**: archivos. La fila de arriba fabrica el dataset; "
                               "la de abajo lo usa (se lee de derecha a izquierda).")
    s += h2("1.4 Los 10 momentos en que se usó OpenCV")
    s.append(P("Se revisaron los 33 archivos de Python que importan OpenCV (unas 200 llamadas). Se agrupan en diez "
               "momentos; cada uno tiene su sección con imágenes de antes y después."))
    filas = [["#", "Momento", "Archivos", "Funciones de OpenCV", "Sec."],
             ["1", "Construir el escenario", "`generar_textura_concreto.py`, `calibrar_colores.py`, `generar_caseta.py`, "
                                            "`generar_calcomanias.py`, `generar_hojas.py`",
              "`ellipse`, `GaussianBlur`, `cvtColor` (HSV), `getPerspectiveTransform`, `warpPerspective`, `fillPoly`, "
              "`dilate`, `inpaint`, `resize`, `line`", "2"],
             ["2", "Comprobar el nivel", "`captura_cenital.py`, `vista_superior.py`, `capturas_clima.py`, "
                                        "`revisar_modelos.py`, `cobertura_camaras.py`",
              "`getAffineTransform`, `warpAffine`, `dilate`, `bitwise_and`, `remap`, `copyMakeBorder`, `addWeighted`, "
              "`line`, `arrowedLine`, `putText`", "3"],
             ["3", "Traer y recortar la captura", "`unreal_mcp.py`, `capturar_dataset.py`, `anotacion.py`",
              "`imdecode`, `warpAffine`", "4"],
             ["4", "Aspecto de cámara de seguridad", "`aspecto_camara.py`",
              "`remap`, `GaussianBlur`, `ellipse`, `cvtColor`, `resize`, `putText`, `imencode`, `imdecode`", "5"],
             ["5", "Anotar sola cada moto", "`anotacion.py`", "`fillPoly`, `dilate`, `cvtColor`", "6"],
             ["6", "Revisar las anotaciones", "`dibujar_cajas.py`", "`imread`, `rectangle`, `putText`, `imwrite`", "7"],
             ["7", "Entrenar YOLO", "Ultralytics por dentro (`entrenar.py` lo llama)",
              "`imread`, `resize`, `copyMakeBorder`, `cvtColor`, `LUT`, `warpAffine`", "8"],
             ["8", "Leer los puestos", "`puestos.py`", "`findHomography`, `remap`, `perspectiveTransform`, `integral`, "
                                                       "`cvtColor`", "9"],
             ["9", "Dibujar el resultado", "`puestos.py`, `demo_ronda.py`", "`rectangle`, `polylines`, `putText`, "
                                                                           "`circle`", "10"],
             ["10", "En vivo y en la demostración", "`vigilar_puestos.py`, `demo_ronda.py`",
              "`VideoCapture`, `resize`, `cvtColor`, `imdecode`, `imwrite`", "10"]]
    s += tabla(filas, [22, 90, 150, 197, UTIL - 459], centrar=(0, 4))
    return s


def seccion_2():
    s = h1("2. Momento 1: construir el escenario",
           "Antes de capturar una sola imagen, el parqueadero de Unreal necesitaba superficies parecidas a las del lugar "
           "real: el piso de concreto, la pintura amarilla, la caseta. OpenCV se usó para fabricar y corregir esas "
           "texturas. Esto se hizo una sola vez.")
    s += h2("2.1 El concreto del lote: medir la foto y dibujar una textura nueva")
    s += simple("No se recortó ni se filtró la foto del piso. Se **midió**: qué color tiene, cuántas piedritas y "
                "manchas hay por centímetro y de qué tamaño. Con esas medidas, OpenCV **dibujó miles de elipses "
                "pequeñas** (las piedras del agregado) sobre un lienzo y las suavizó. El resultado es una textura nueva "
                "con el mismo aspecto, que se repite sin que se noten las uniones en los 50 m del lote.")
    s += figura(fila([("09_concreto_foto.png", "foto de referencia"), ("09_concreto_color.png", "color sintetizado"),
                      ("09_concreto_normal.png", "relieve (mapa normal)"), ("09_concreto_rugosidad.png", "rugosidad")],
                     flechas=["`ellipse` y `GaussianBlur`", None, None], ancho_flecha=52),
                "Del concreto real a las tres texturas del material del piso (`Recursos/texturas/concreto_lote/`). "
                "Recorte de 600 × 600 píxeles de cada textura.")
    s += codigo("""
centro = (int(round(x * 4)), int(round(y * 4)))
ejes = (max(int(round(ax * 4)), 1), max(int(round(ay * 4)), 1))
cv2.ellipse(mascara, centro, ejes, ang, 0, 360, 1.0, -1, cv2.LINE_AA, 2)
cv2.ellipse(lienzo, centro, ejes, ang, 0, 360, color.tolist(), -1, cv2.LINE_AA, 2)
...
m = cv2.GaussianBlur(np.clip(m, 0, 1), (0, 0), 0.7)""", "`Scripts/generar_textura_concreto.py`, líneas 60-67")
    s += tecnico("El último argumento de `cv2.ellipse` (**shift = 2**) dice que las coordenadas vienen en cuartos de "
                 "píxel: por eso se multiplican por 4. Así una piedra de 1,3 píxeles queda donde debe y con borde suave "
                 "(`LINE_AA`), en vez de saltar al píxel entero más cercano.",
                 "Cada piedra se dibuja también corrida un lado entero de la textura (±N en x y en y): lo que se sale "
                 "por un borde entra por el opuesto, y la textura queda **periódica** (sin costuras al repetirla).")
    s += h2("2.2 Calibrar colores con el espacio HSV")
    s.append(P("Para que el amarillo de las líneas y el gris del concreto de Unreal tuvieran el color de las fotos, había "
               "que medir el color medio **solo** de los píxeles de pintura (o solo de los de concreto)."))
    s += simple("Una imagen normal guarda cada píxel como azul, verde y rojo (BGR). Así es difícil decir \"esto es "
                "amarillo\", porque un amarillo oscuro y uno claro tienen números muy distintos. `cv2.cvtColor` pasa "
                "la imagen a **HSV**: tono (qué color), saturación (qué tan puro) y valor (qué tan claro). Ahí, "
                "\"amarillo\" es una regla simple: **tono entre 15 y 40 y saturación mayor que 90**, sin importar lo "
                "claro que sea.")
    s += figura(fila([("10_calibrar_pintura_foto.png", ""), ("10_calibrar_pintura_mascara.png", ""),
                      ("10_calibrar_concreto_foto.png", "concreto"), ("10_calibrar_concreto_mascara.png", "máscara")],
                     flechas=["HSV", None, "HSV"], alto_max=170, ancho_flecha=40),
                "A la izquierda, una franja de pintura amarilla y su máscara HSV; a la derecha, el concreto y la suya. Lo "
                "oscurecido no entra en el promedio. En el concreto se usa lo contrario: todo lo que __no__ es amarillo.")
    t = D["tintes"]
    s += tabla([["Material", "Color medio en la foto (sRGB)", "Color medio de la textura", "Factor que se aplica (R, G, B)"],
                ["Pintura amarilla", str(tuple(t["pintura"]["color_foto_srgb"])), str(tuple(t["pintura"]["color_textura_srgb"])),
                 ", ".join(num(v, 2) for v in t["pintura"]["factor_lineal"])],
                ["Concreto del lote", str(tuple(t["concreto"]["color_foto_srgb"])), str(tuple(t["concreto"]["color_textura_srgb"])),
                 ", ".join(num(v, 2) for v in t["concreto"]["factor_lineal"])]],
               [100, 120, 120, UTIL - 340], centrar=(1, 2, 3))
    s += codigo("""
hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
amarillo = (hsv[..., 0] >= 15) & (hsv[..., 0] <= 40) & (hsv[..., 1] > 90)""", "`Scripts/calibrar_colores.py`, líneas 38-39")
    s.append(P("El factor multiplica la textura dentro del material de Unreal (en valores lineales, no sRGB) para que su "
               "color medio quede igual al de la foto. El concreto casi no necesitó corrección; la pintura sí."))
    s += h2("2.3 La caseta: enderezar la foto y borrar lo que estorba")
    s += simple("La caseta se fotografió de lado, en perspectiva. Para usar la foto como textura de cada pared hay que "
                "**enderezarla**: se marcan las 4 esquinas de la pared y OpenCV calcula la deformación que las lleva a "
                "un rectángulo (`cv2.getPerspectiveTransform`) y la aplica (`cv2.warpPerspective`). Es lo mismo que "
                "hace una aplicación de escáner con el celular. Después, lo que no debe quedar pintado en la pared (un "
                "letrero que está delante) se marca con polígonos, y OpenCV lo **rellena con lo que hay alrededor** "
                "(`cv2.inpaint`).")
    s += figura(fila([("11_caseta_foto.jpg", "foto: esquinas de las paredes y, en rojo, lo que se borra")]),
                "Foto de referencia (`docs/referencias/caseta_foto.webp`). Amarillo: cara norte; celeste: cara oeste; "
                "rojo: zonas que se borran.")
    s += figura(fila([("11_caseta_rectificada.jpg", "cara oeste enderezada (`warpPerspective`)"),
                      ("11_caseta_inpaint.jpg", "con el letrero borrado (`inpaint`)")], flechas=["`inpaint`"]),
                "La pared oeste antes y después de borrar el letrero \"punto de encuentro\". El relleno toma los colores "
                "del borde de la zona y los propaga hacia adentro (método de Telea).")
    s += codigo("""
H = cv2.getPerspectiveTransform(origen, destino)
cara = cv2.warpPerspective(foto, H, (w, ht), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
if borrar:
    mascara = np.zeros(foto.shape[:2], np.uint8)
    for poli in borrar:
        cv2.fillPoly(mascara, [np.int32(poli)], 255)
    mascara = cv2.dilate(cv2.warpPerspective(mascara, H, (w, ht), flags=cv2.INTER_NEAREST),
                         np.ones((5, 5), np.uint8))
    cara = cv2.inpaint(cara, mascara, 9, cv2.INPAINT_TELEA)""", "`Scripts/generar_caseta.py`, líneas 63-70")
    s += tecnico("La máscara de lo que se borra se dibuja sobre la foto original con `cv2.fillPoly`, se endereza con la "
                 "**misma** matriz H (con vecino más cercano, para que siga siendo blanco o negro) y se ensancha 2 píxeles "
                 "con `cv2.dilate`, para que el relleno no deje un borde del letrero.")
    s += figura(fila([(RAIZ / "docs" / "capturas" / "entorno_caseta_foto_vs_unreal.png", "")]),
                "Resultado: la foto real y la caseta en Unreal con las texturas enderezadas (`docs/capturas/`).")
    s += h2("2.4 Manchas, aceite y hojas: ruido suavizado")
    s += simple("Muchas texturas \"naturales\" salen del mismo truco: se llena una imagen de **ruido aleatorio** (como la "
                "estática de un televisor viejo) y se **desenfoca** con `cv2.GaussianBlur`. Al desenfocar, cada punto "
                "se promedia con sus vecinos y aparecen manchas suaves. Con el tamaño del desenfoque (σ) se elige el "
                "tamaño de las manchas.")
    s += figura(fila([("12_ruido_blanco.png", "ruido aleatorio"), ("12_ruido_suave.png", "desenfocado (σ = 8)"),
                      ("12_aceite.png", "mancha de aceite sobre concreto")], flechas=["`GaussianBlur`", "forma + ruido"]),
                "El ruido suavizado da el borde irregular y la densidad variable de la mancha de aceite "
                "(`generar_calcomanias.py`).")
    s.append(P("El mismo recurso se usa en: el borde de las manchas de aceite y las huellas de llantas "
               "(`generar_calcomanias.py`, con `cv2.resize` para agrandar ruido más grueso), las manchas y chorreados de "
               "la pintura de la caseta (`generar_caseta.py`), el color de las hojas y su nervadura con `cv2.line` "
               "(`generar_hojas.py`) y el **lente sucio** de las cámaras (sección 5)."))
    s += ojo("Los **charcos** no se calculan con OpenCV: su relieve es ruido fractal hecho con la transformada de Fourier "
             "de numpy (`generar_materiales.py`). OpenCV solo guarda esa imagen (`cv2.imwrite`).")
    return s


def seccion_3():
    s = h1("3. Momento 2: comprobar que el nivel quedó como el plano",
           "Después de construir el parqueadero había que demostrar que sus medidas eran las del plano (apéndice A de la "
           "especificación). OpenCV se usó para comparar las capturas de Unreal con el plano dibujado y para armar hojas "
           "de revisión.")
    s += h2("3.1 Captura cenital contra el plano")
    s += simple("Se toma una foto desde arriba en Unreal. Para ponerla encima del plano se usan **3 puntos conocidos** (tres "
                "esquinas del lote): OpenCV calcula el estiramiento, giro y desplazamiento que los lleva a su lugar "
                "(`cv2.getAffineTransform`) y lo aplica a toda la foto (`cv2.warpAffine`). Después se comparan las líneas "
                "amarillas: `cv2.dilate` **engorda** cada dibujo un píxel (tolerancia) y `cv2.bitwise_and` deja solo lo que "
                "coincide, para contar cuánta línea del plano está en la captura y viceversa.")
    s += figura(fila([(RAIZ / "docs" / "capturas" / "fase1_comparacion.png", "")]),
                "Comparación de la fase 1 (`docs/capturas/fase1_comparacion.png`): plano de referencia, captura cenital "
                "llevada al plano con `cv2.warpAffine` y superposición.")
    s += codigo("""
A = cv2.getAffineTransform(np.float32([a_cruda(*p) for p in puntos]), np.float32([a_plano(*p) for p in puntos]))
cenital = cv2.warpAffine(cruda, A, tam, flags=cv2.INTER_AREA)
...
k = np.ones((3, 3), np.uint8)
cobertura = (cv2.bitwise_and(m_ref, cv2.dilate(m_cap, k)) > 0).sum() / max((m_ref > 0).sum(), 1)
precision = (cv2.bitwise_and(m_cap, cv2.dilate(m_ref, k)) > 0).sum() / max((m_cap > 0).sum(), 1)""",
                "`Scripts/captura_cenital.py`, líneas 76-89")
    s += tecnico("**Cobertura**: qué parte de las líneas del plano tiene una línea de la captura a un píxel o menos. "
                 "**Precisión**: qué parte de las líneas de la captura cae sobre una línea del plano. Si el lote estuviera "
                 "mal medido o corrido, las dos bajarían.")
    s += h2("3.2 Vista superior con cuadrícula")
    s.append(P("Para tener un plano \"de satélite\" del parqueadero se toman muchas capturas desde 150 m con un zoom muy "
               "cerrado (FOV 10°, casi sin perspectiva) y se arma un mosaico: `cv2.remap` pega cada captura en su lugar, "
               "`cv2.copyMakeBorder` agrega un margen blanco, `cv2.line` y `cv2.addWeighted` dibujan una cuadrícula "
               "semitransparente en metros, y `cv2.circle`, `cv2.arrowedLine`, `cv2.rectangle` y `cv2.putText` marcan "
               "cámaras, postes, caseta y árboles."))
    s += figura(fila([(RAIZ / "docs" / "capturas" / "vista_superior.png", "")], alto_max=430),
                "Vista superior armada con OpenCV (`Scripts/vista_superior.py`, `docs/capturas/vista_superior.png`). "
                "Norte arriba; cada cuadro mide 1 m.")
    s += h2("3.3 Hojas de revisión")
    s.append(P("Muchas comprobaciones terminan en una **hoja** de imágenes armada con OpenCV (`cv2.resize`, `cv2.rectangle`, "
               "`cv2.putText` y `np.hstack`/`np.vstack`) para revisar de un vistazo: la vista de cada cámara a distintas "
               "horas y climas (`capturas_clima.py`) o la orientación de cada modelo de moto importado "
               "(`revisar_modelos.py`)."))
    s += figura(fila([(RAIZ / "docs" / "capturas" / "fase4_A_hoja.png", "")]),
                "Hoja de horas y climas de la cámara A (`docs/capturas/fase4_A_hoja.png`).")
    return s


def seccion_4():
    r = D["recorte"]
    s = h1("4. Momento 3: traer la imagen de Unreal y recortarla",
           "Desde aquí empieza la fabricación del dataset. Cada escena se captura con las tres cámaras; las secciones 4, 5 "
           "y 6 siguen una misma imagen (escena 35, cámara A) desde que sale de Unreal hasta que queda anotada.")
    s += h2("4.1 De Unreal a una matriz de números")
    s.append(P("Unreal manda la captura del visor por la conexión MCP como texto (un PNG codificado en base64). "
               "`cv2.imdecode` la convierte en una **matriz** de alto × ancho × 3 colores, con valores de 0 a 255. Todo lo "
               "que sigue trabaja sobre esa matriz."))
    s += codigo("""
img = cv2.imdecode(np.frombuffer(base64.b64decode(rv["image"]["data"]), np.uint8), cv2.IMREAD_COLOR)""",
                "`Scripts/unreal_mcp.py`, línea 145 (igual en `pipeline/capturar_dataset.py`)")
    s += h2("4.2 Recortar con cv2.warpAffine")
    s.append(P(f"El visor del editor de Unreal mide {r['visor'][0]} × {r['visor'][1]} píxeles y se pone con un campo de "
               f"visión (FOV) de {r['fov_visor']}°. El dataset necesita imágenes de **1280 × 720** (16:9) que vean "
               f"exactamente **98°** en horizontal. Como el visor no tiene forma 16:9, se captura más ancho y se recorta el "
               f"rectángulo central que ve 98°: {r['recorte'][0]} × {r['recorte'][1]} píxeles, que luego se reduce a "
               f"1280 × 720 (escala {num(r['escala'], 4)})."))
    s += simple("Imagina una hoja transparente con un rectángulo dibujado, puesta encima de la captura: recortas el "
                "rectángulo y lo ajustas hasta que mida 1280 × 720. Eso hace `cv2.warpAffine` con una matriz de 2 × 3. "
                "\"Afín\" quiere decir que **las rectas siguen rectas y las paralelas siguen paralelas**: puede mover, "
                "escalar, girar o inclinar la imagen, pero nunca curvarla. Aquí solo escala y mueve.",
                "Cada píxel nuevo (x', y') toma el color del punto (x, y) de la captura que cumple "
                "x' = s·x + tx  y  y' = s·y + ty, con s = " + num(r["escala"], 4) + ".")
    s += figura(fila([("01_recorte_visor.jpg", "captura del visor; en amarillo, lo que ve 98°"),
                      ("01_recorte_resultado.jpg", "imagen recortada de 1280 × 720")], flechas=["`warpAffine`"]),
                "Antes y después del recorte (escena 35, cámara A).")
    s += codigo("""
s = ANCHO / ancho_rec
m = np.array([[s, 0, ANCHO / 2 - 0.5 - s * (w / 2 - 0.5)], [0, s, ALTO / 2 - 0.5 - s * (h / 2 - 0.5)]])
return cv2.warpAffine(img, m, (ANCHO, ALTO), flags=interpolacion, borderMode=cv2.BORDER_REPLICATE)""",
                "`pipeline/anotacion.py`, `recortar_captura`, líneas 136-138")
    s += tecnico("Los \"−0,5\" de la matriz vienen de que OpenCV pone la coordenada entera en el **centro** del píxel: sin "
                 "ellos, la imagen quedaría corrida medio píxel, y las cajas también.")
    s += h2("4.3 ¿Por qué la máscara se recorta con \"vecino más cercano\"?")
    s.append(P("Junto con cada imagen se captura una **máscara** (sección 6), donde cada píxel guarda el número de la moto "
               "que hay ahí. Se recorta con la misma función, pero cambiando cómo se calcula cada píxel nuevo."))
    s += simple("Al cambiar el tamaño, un píxel nuevo casi siempre cae **entre** píxeles viejos y hay que decidir su "
                "valor. En una foto se promedian los vecinos (`INTER_LINEAR`) y se ve suave. Pero en la máscara cada "
                "número es el **nombre** de una moto: el promedio entre la moto 20 y la moto 40 daría 30, ¡una moto que "
                "no está ahí! Por eso la máscara se recorta con `INTER_NEAREST`, que copia el valor del vecino más "
                "cercano sin inventar nada.")
    s += tabla([["Recorte de la máscara (escena 35, cámara A)", "Píxeles con un número de moto que no existe en la escena"],
                ["`cv2.INTER_LINEAR` (promedio)", num(r["pixeles_invalidos_lineal"])],
                ["`cv2.INTER_NEAREST` (vecino más cercano), el que se usa", num(r["pixeles_invalidos_cercano"])]],
               [UTIL * 0.6, UTIL * 0.4], centrar=(1,), resaltar=(2,))
    return s


def seccion_5():
    lentes = D["lente"]
    s = h1("5. Momento 4: que la imagen parezca de una cámara de seguridad",
           "Unreal entrega imágenes demasiado perfectas: nítidas, con colores vivos, sin ruido ni distorsión. Las cámaras "
           "de un parqueadero real son lo contrario. Si YOLO aprende solo con imágenes perfectas, puede fallar con las de "
           "una cámara de verdad. Por eso cada imagen pasa por una cadena de defectos hechos con OpenCV "
           "(`pipeline/aspecto_camara.py`).")
    s += h2("5.1 El lente gran angular: el modelo k1")
    s += simple("Las cámaras de seguridad usan lentes de **gran angular** que abomban la imagen: las líneas rectas se ven "
                "curvas, más cuanto más lejos están del centro, como en la mirilla de una puerta. Se llama **distorsión de "
                "barril** y se modela con una fórmula corta: cada punto se acerca o se aleja del centro según lo lejos que "
                "está de él.",
                "**r' = s · r · (1 + k1·r² + k2·r⁴)**",
                "• **r** es la distancia del punto al centro (0 en el centro, 1 en el borde izquierdo o derecho, 1,15 en "
                "las esquinas).",
                "• **k1** dice cuánto se curva la imagen. Negativo = barril: los puntos lejanos se encogen hacia el "
                f"centro. Cámara A: {num(lentes['A']['k1'], 2)}; B: {num(lentes['B']['k1'], 2)}; C: {num(lentes['C']['k1'], 2)}.",
                f"• **k2** es una corrección pequeña para los bordes ({num(lentes['A']['k2'], 3)}; {num(lentes['B']['k2'], 3)}; "
                f"{num(lentes['C']['k2'], 3)}).",
                "• **s** es una escala que deja las **esquinas en las esquinas**: así no quedan zonas negras. El precio es "
                "que el centro se amplía un poco (en la cámara A, un 15 %) y los bordes se aprietan.",
                "Es como dibujar la foto sobre un globo y mirarlo de frente: el centro casi no cambia y los bordes se "
                "doblan.")
    s += figura(fila([("02_lente_grilla_antes.png", "cuadrícula recta"), ("02_lente_grilla_despues.png", "con el lente de la cámara C")],
                     flechas=["`remap`"]),
                f"El lente de la cámara C (k1 = {num(lentes['C']['k1'], 2)}, el más fuerte) aplicado a una cuadrícula. "
                "Las esquinas no se mueven; los lados se curvan.")
    s += figura(fila([("02_lente_foto_antes.jpg", "imagen limpia (con guías blancas rectas)"),
                      ("02_lente_foto_despues.jpg", "con el lente")], flechas=["`remap`"]),
                "El mismo lente sobre la imagen de la cámara C (escena 35). Las guías blancas eran rectas.")
    s += simple("¿Cómo lo hace OpenCV? `cv2.remap` recibe **dos tablas** del tamaño de la imagen final: para cada píxel "
                "dicen de qué punto de la imagen limpia hay que traer el color. Las tablas se calculan **una vez por "
                "cámara** (invirtiendo la fórmula con 15 repeticiones) y se reutilizan en todas las imágenes.",
                titulo="cv2.remap en palabras simples")
    s += codigo("""
def _mapas(self):
    m = self.w / 2
    xx, yy = np.meshgrid((np.arange(self.w) + 0.5 - m) / m, (np.arange(self.h) + 0.5 - self.h / 2) / m)
    rd = np.maximum(np.hypot(xx, yy), 1e-9)
    ru = rd / self.s
    for _ in range(15):
        ru = (rd / self.s) / self._g(ru * ru)
    f = ru / rd
    return (np.float32(m + xx * f * m - 0.5), np.float32(self.h / 2 + yy * f * m - 0.5))

def aplicar(self, img):
    return cv2.remap(img, self.mapas[0], self.mapas[1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)""",
                "`pipeline/aspecto_camara.py`, clase `Lente`, líneas 62-73")
    s += ojo("El lente **mueve las motos**: una moto cerca del borde puede correrse decenas de píxeles. Por eso las cajas "
             "de las etiquetas se calculan con **la misma fórmula** (`Lente.distorsionar`, sección 6.5). Si no, YOLO "
             "aprendería cajas corridas.",
             f"Con el lente, cada imagen ve unos {num(lentes['A']['grados'][0], 0)}° a cada lado en horizontal (de los 49° "
             "de la captura de 98°): las cámaras reales de este tipo ven unos 90°-100°.")
    p = D["aspecto"]["35"]["parametros"]
    s += h2("5.2 Paso a paso, de día (escena 35, cámara A, 12:21, despejado)")
    s.append(P("Cada imagen sortea sus propios valores dentro de rangos (con la semilla de la escena, así que se puede "
               "repetir). Estos son los de esta imagen. A la derecha, la misma zona ampliada en todos los pasos para ver "
               "el cambio."))
    pasos = [
        ("Imagen limpia", "", "Lo que sale de Unreal ya recortado (sección 4): nítido, con colores vivos y sin ruido. "
                              "Ninguna cámara real se ve así."),
        ("Lente gran angular", "`cv2.remap`", "Las líneas rectas cerca de los bordes se curvan (sección 5.1). Fíjate en "
                                              "las líneas amarillas de la izquierda."),
        ("Desenfoque de la óptica", f"`cv2.GaussianBlur` (σ {num(p['desenfoque_sigma'], 2)})",
         "Un lente barato no enfoca perfecto: cada píxel se mezcla un poco con sus vecinos."),
        ("Color pobre", "`cv2.cvtColor` a gris",
         f"Cada cámara tiene su propio tinte (la A, algo azulada). La saturación baja al {pct(p['saturacion'], 0)}: cada "
         f"píxel se mezcla con su versión en gris. Los negros se levantan (pedestal {num(p['pedestal'], 3)}) y cambia la "
         f"curva de tono (gamma {num(p['gamma'], 2)}): las sombras quedan grisáceas, como en las cámaras baratas."),
        ("Viñeta y lente sucio", "ruido + `cv2.GaussianBlur` (σ 45)",
         f"Las esquinas se oscurecen (hasta un {pct(p['vineta'], 0)}) y aparecen manchas muy tenues, fijas para cada "
         "cámara: ruido aleatorio desenfocado con σ = 45 píxeles."),
        ("Ruido del sensor", "`cv2.resize`",
         f"Granos aleatorios de σ = {num(p['ruido_sigma'], 2)} niveles (de 255). El ruido de color se genera a la mitad "
         "de la resolución y se agranda con `cv2.resize`: forma granos de 2 píxeles, como los de un sensor real."),
        ("Menos definición y enfoque digital", "`cv2.resize` ida y vuelta + `GaussianBlur`",
         f"La imagen se reduce al {pct(p['definicion'], 0)} (`INTER_AREA`) y se vuelve a agrandar: tiene los píxeles de "
         f"una imagen HD, pero el detalle de una más pequeña. Luego el \"enfoque\" de la cámara: imagen + "
         f"{num(p['enfoque'], 2)} × (imagen − imagen desenfocada), que deja halos claros en los bordes."),
        ("Fecha, hora y cámara", "`cv2.putText`",
         "Como en un grabador de video (DVR): fecha y hora arriba a la izquierda y \"CAM 01\" abajo a la derecha. Cada "
         "texto se escribe dos veces: grueso y oscuro (contorno) y delgado y claro encima."),
        ("Compresión", "`cv2.imencode` / `cv2.imdecode`",
         f"Primero una compresión JPEG fuerte (calidad {p['calidad_video']}) que imita la del video del DVR y deja "
         f"bloques; después, el JPEG final (calidad {p['jpeg_calidad']}) que se guarda en el dataset."),
    ]
    for i, (titulo, ocv, texto) in enumerate(pasos):
        s += paso(i, titulo, ocv, texto, f"03_dia_paso{i}.jpg", f"03_dia_paso{i}_zoom.png",
                  color=GRIS if i == 0 else AZUL)
    s += codigo("""
x = lente.aplicar(img).astype(np.float32) / 255
x = cv2.GaussianBlur(x, (0, 0), p["desenfoque_sigma"])
...
gris = cv2.cvtColor(np.clip(x, 0, 1), cv2.COLOR_BGR2GRAY)[..., None]
x = gris + (x - gris) * p["saturacion"]
...
tinte = cv2.resize(azar.normal(0, 0.7 * p["ruido_sigma"] / 255, (ALTO // 2, ANCHO // 2, 3)).astype(np.float32),
                   (ANCHO, ALTO))
...
chica = cv2.resize(x, None, fx=p["definicion"], fy=p["definicion"], interpolation=cv2.INTER_AREA)
x = cv2.resize(chica, (ANCHO, ALTO), interpolation=cv2.INTER_LINEAR)
x = x + p["enfoque"] * (x - cv2.GaussianBlur(x, (0, 0), 1.3))
...
salida = cv2.imdecode(cv2.imencode(".jpg", salida, [cv2.IMWRITE_JPEG_QUALITY, p["calidad_video"]])[1],
                      cv2.IMREAD_COLOR)
return cv2.imencode(".jpg", salida, [cv2.IMWRITE_JPEG_QUALITY, p["jpeg_calidad"]])[1].tobytes(), p""",
                "`pipeline/aspecto_camara.py`, función `degradar`, líneas 105-149 (resumida)")
    pl = D["aspecto"]["15"]["parametros"]
    s += h2("5.3 Con lluvia: gotas en el domo (escena 15, 10:01, lluvia fuerte)")
    s += simple(f"Con lluvia, el domo de la cámara se llena de gotas. Se dibujan **{pl['gotas']} elipses** con "
                "`cv2.ellipse` sobre una máscara negra y se suaviza su borde con `cv2.GaussianBlur` (σ 3). Dentro de cada "
                "gota se pone una versión **muy desenfocada** de la imagen (σ 11), un poco más clara: así se ve una gota "
                "fuera de foco pegada al lente. Con lluvia ligera hay pocas gotas (desde 6) y con lluvia fuerte, muchas "
                "(hasta 30).")
    s += figura(fila([("03_lluvia_paso2.jpg", "antes de las gotas"), ("03_lluvia_mascara_gotas.png", "máscara de gotas"),
                      ("03_lluvia_paso3.jpg", "con las gotas")], flechas=["`ellipse`", "mezcla"]),
                "La máscara de gotas decide, píxel a píxel, cuánto se ve de la imagen desenfocada.")
    s += figura(fila([("03_lluvia_paso2_zoom.png", "antes"), ("03_lluvia_paso3_zoom.png", "con las gotas"),
                      ("03_lluvia_paso9_zoom.png", "imagen final")], flechas=["", ""]),
                "Ampliación de la misma zona.")
    s += figura(fila([("03_lluvia_paso0.jpg", "limpia"), ("03_lluvia_paso9.jpg", "final, como quedó en el dataset")],
                     flechas=["10 pasos"]), "La imagen con lluvia fuerte, antes y después de toda la cadena.")
    pn = D["aspecto"]["131"]["parametros"]
    s += h2("5.4 De noche (escena 131, 21:54)")
    s += simple(f"De noche el sensor amplifica la señal y aparece **mucho más ruido**: σ = {num(pn['ruido_sigma'], 2)} "
                f"niveles, frente a {num(p['ruido_sigma'], 2)} en la imagen de día. Los rangos de cada defecto dependen "
                "de la franja (día, transición o noche), por eso la noche tiene menos color y más grano.")
    s += figura(fila([("03_noche_paso0.jpg", "limpia"), ("03_noche_paso8.jpg", "final")], flechas=["9 pasos"]),
                "Escena de noche, cámara A, antes y después.")
    s += figura(fila([("03_noche_paso4_zoom.png", "antes del ruido"), ("03_noche_paso5_zoom.png", "con ruido del sensor"),
                      ("03_noche_paso8_zoom.png", "final")], flechas=["ruido", "definición, texto y JPEG"]),
                "Ampliación: el ruido de noche es el defecto que más cambia la imagen.")
    s += h2("5.5 Los valores de las tres imágenes", reservar=10 * cm)
    fil = [["Defecto", "Rango posible", "Día (35)", "Lluvia (15)", "Noche (131)"],
           ["Desenfoque σ (px)", "0,45 – 1,00", num(p["desenfoque_sigma"], 2), num(pl["desenfoque_sigma"], 2), num(pn["desenfoque_sigma"], 2)],
           ["Gotas", "6 – 30 (solo con lluvia)", "—", str(pl["gotas"]), "—"],
           ["Saturación", "día 0,72 – 0,92 · noche 0,60 – 0,85", num(p["saturacion"], 2), num(pl["saturacion"], 2), num(pn["saturacion"], 2)],
           ["Negros levantados", "0,015 – 0,050", num(p["pedestal"], 3), num(pl["pedestal"], 3), num(pn["pedestal"], 3)],
           ["Gamma", "0,92 – 1,06", num(p["gamma"], 2), num(pl["gamma"], 2), num(pn["gamma"], 2)],
           ["Viñeta", "0,12 – 0,26", num(p["vineta"], 2), num(pl["vineta"], 2), num(pn["vineta"], 2)],
           ["Ruido σ (de 255)", "día 1,2 – 3,5 · noche 4,5 – 9,0", num(p["ruido_sigma"], 2), num(pl["ruido_sigma"], 2), num(pn["ruido_sigma"], 2)],
           ["Definición efectiva", "0,70 – 0,95", num(p["definicion"], 2), num(pl["definicion"], 2), num(pn["definicion"], 2)],
           ["Enfoque digital", "0,35 – 0,90", num(p["enfoque"], 2), num(pl["enfoque"], 2), num(pn["enfoque"], 2)],
           ["JPEG del video", "32 – 60", str(p["calidad_video"]), str(pl["calidad_video"]), str(pn["calidad_video"])],
           ["JPEG final", "78 – 92", str(p["jpeg_calidad"]), str(pl["jpeg_calidad"]), str(pn["jpeg_calidad"])]]
    s += tabla(fil, [105, 150, 74, 74, UTIL - 403], centrar=(2, 3, 4))
    s.append(P("En la transición (amanecer y atardecer) se agrega un balance de blancos automático, que corrige en parte el "
               "tinte morado o naranja del cielo, y el ruido va de 2,5 a 6,5."))
    return s


def seccion_6():
    m = D["mascara"]
    sil = D["silueta"]
    s = h1("6. Momento 5: anotar cada moto sin dibujarla a mano",
           "Para entrenar YOLO, cada imagen necesita un archivo .txt con una línea por moto: la clase y la caja. Ninguna "
           "caja del dataset fue dibujada por una persona ni por YOLO: todas se calcularon con `pipeline/anotacion.py`.")
    s += simple("El programa sabe dónde está cada moto en 3D, así que puede calcular dónde cae en la imagen. Pero hay una "
                "trampa: que una moto esté frente a la cámara **no significa que se vea**. Puede taparla otra moto, un "
                "árbol, una persona o la caseta, o puede quedar cortada por el borde de la imagen. Si se anota una moto "
                "que no se ve, YOLO aprende a \"ver\" motos en un árbol. Para saber qué se ve de verdad se usa una "
                "segunda imagen: la **máscara**.")
    s += h2("6.1 La máscara")
    s.append(P("Junto a cada imagen, Unreal dibuja la misma vista con un material especial (`M_MascaraMotos`) que pinta "
               "cada moto con **un número propio** (su __stencil__, de 1 a 255) en vez de su color real. El resto queda en "
               "negro. Esta imagen no es para entrenar: es una herramienta de medición."))
    pr = PRUEBA_CAMARA
    s += figura(fila([(pr / "images" / "e00603_A.jpg", "imagen del dataset de prueba"),
                      (pr / "mascaras" / "e00603_A.png", "su máscara")]),
                "Una de las máscaras de `dataset/prueba_camara/mascaras` (la carpeta de la imagen amarilla y verde que se "
                "mostró). La imagen tiene el lente gran angular y la máscara no: por eso no calzan exactamente en los bordes.")
    s += simple("La máscara usa dos de sus tres canales de color:",
                "• **Canal rojo (R)**: el número de la moto que **se ve** en ese píxel. Si algo la tapa (un árbol, una "
                "persona, la caseta), ahí el rojo es 0.",
                "• **Canal verde (G)**: el número de la moto **más cercana** en ese píxel, **ignorando el escenario**. "
                "Aunque un árbol la tape, el verde sigue diciendo qué moto hay detrás.",
                "• Donde la moto se ve, rojo y verde tienen el mismo valor y la mezcla se ve **amarilla**. Donde el "
                "escenario la tapa, queda **solo verde**. El brillo cambia de una moto a otra porque cada una tiene su "
                "número.")
    s += figura(fila([("04_mascara.png", "máscara (R + G)"), ("04_mascara_rojo.png", "canal R: lo que se ve")]),
                "Máscara de la cámara C, escena 35. A la derecha, cada número del canal rojo con un color distinto para "
                "distinguir las motos.")
    s += figura(fila([("04_mascara_verde.png", "canal G: qué moto hay"), ("04_mascara_tapado.png", "verde: tapado por el escenario")]),
                f"En esta máscara hay {num(m['pixeles_moto'])} píxeles de moto (G ≠ 0); {num(m['pixeles_visibles'])} se ven y "
                f"{num(m['pixeles_tapados'])} ({pct(m['pixeles_tapados'] / m['pixeles_moto'])}) están tapados por el "
                "escenario, sobre todo por los árboles de la izquierda.")
    s += tecnico("**stencil(n) = (n − 1) mod 255 + 1**: el búfer de stencil de Unreal tiene 8 bits, así que después de 255 "
                 "motos los números se repiten. Las motos que comparten número están en otra fila del lote, lejos entre sí.",
                 "La máscara se captura **sin antialiasing** (`ShowFlag.AntiAliasing 0`): el antialiasing mezcla los "
                 "bordes y crearía números falsos, por la misma razón que en la sección 4.3.")
    s += h2("6.2 La silueta exacta de cada moto: cv2.fillPoly")
    s += simple("Cada moto 3D es una malla de miles de **triangulitos**. Primero se proyectan sus vértices a la imagen con "
                "la misma cámara que usó Unreal (posición, giro y FOV): así se sabe en qué píxel cae cada punto. Pero "
                "puntos sueltos no sirven para contar píxeles: hay que rellenar. `cv2.fillPoly` **colorea cada triángulo "
                "proyectado**, como un libro de colorear: se le da el contorno y lo rellena por dentro. La unión de todos "
                "los triángulos rellenos es la **silueta**: los píxeles que la moto ocuparía si nada la tapara.")
    v = sil["visible"]
    s += figura(fila([("05_visible_a_foto.png", "a) imagen limpia"),
                      ("05_visible_b_vertices.png", f"b) {num(v['vertices'])} vértices proyectados"),
                      ("05_visible_c_silueta.png", f"c) silueta: {num(v['triangulos'])} triángulos con `fillPoly`")],
                     flechas=["proyección", "`fillPoly`"]),
                f"De la malla a la silueta: moto {v['id']} ({v['modelo']}), cámara A, escena 35.")
    s += codigo("""
uv, z = camara.proyectar(vertices)
t = triangulos[(z[triangulos] > PROFUNDIDAD_MIN).all(1)]
...
pts = uv[t] * escala - 0.5                        # (K, 3, 2); OpenCV pone el entero en el centro del píxel
...
lienzo = np.zeros((y1 - y0, x1 - x0), np.uint8)
cv2.fillPoly(lienzo, list(np.round((pts - (x0, y0)) * 4).astype(np.int32)), 1, cv2.LINE_8, 2)""",
                "`pipeline/anotacion.py`, función `silueta`, líneas 151-159")
    s += tecnico("Como en el concreto, el último argumento (**shift = 2**) pone las coordenadas en cuartos de píxel: los "
                 "triángulos diminutos de una moto lejana no se deforman al redondear. Los triángulos con algún vértice "
                 "detrás de la cámara se ignoran. El lienzo solo cubre la zona de la moto, no la imagen entera.")
    s += h2("6.3 Comparar la silueta con la máscara: cuánto se ve")
    s += simple("Ahora se comparan dos dibujos de la misma moto: la **silueta** (dónde debería estar) y la **máscara** "
                "(dónde Unreal la muestra). Se cuentan los píxeles de la silueta:",
                "• **visibles**: donde el canal rojo de la máscara tiene el número de esta moto;",
                "• **presentes**: donde el canal verde dice que hay alguna moto (se vea o no), más los que caen fuera de "
                "la imagen;",
                "• **fracción visible = visibles / presentes**.",
                "Si se ve **menos del 30 %**, la moto no se anota: queda como __descartada__ con el motivo. También se "
                "descartan las cajas de menos de 12 píxeles de lado y, de noche, las motos casi negras (brillo medio menor "
                "que 14 en la imagen en gris de `cv2.cvtColor`).")
    s.append(P("Cuatro casos reales. Colores de la comparación (d): **verde** = se ve; **rojo** = la tapa otra moto; "
               "**magenta** = la tapa el escenario; **gris** = borde de la silueta donde la máscara no tiene ninguna moto "
               "(diferencias de un píxel en el contorno; no cuentan)."))
    casos = [
        ("visible", "Caso 1 · se ve entera",
         f"{num(v['visibles'])} visibles de {num(v['visibles'])} presentes = **100 %** → **se anota**. Los "
         f"{num(v['borde'])} píxeles grises son solo el contorno."),
        ("otra_moto", "Caso 2 · tapada por otra moto",
         f"{num(sil['otra_moto']['visibles'])} visibles; {num(sil['otra_moto']['tapados_moto'])} tapados por otra moto "
         f"(rojo) → {pct(sil['otra_moto']['fraccion'], 0)} → **descartada** (\"{sil['otra_moto']['motivo']}\")."),
        ("escenario", "Caso 3 · tapada por un árbol",
         f"{num(sil['escenario']['visibles'])} visibles; {num(sil['escenario']['tapados_escenario'])} tapados por el "
         f"escenario (magenta) → {pct(sil['escenario']['fraccion'], 0)} → **descartada**. Solo el canal verde sabía "
         "que había una moto detrás del árbol."),
    ]
    for nombre, titulo, texto in casos:
        r = sil[nombre]
        s += figura(fila([(f"05_{nombre}_a_foto.png", "a) imagen"), (f"05_{nombre}_b_vertices.png", "b) vértices"),
                          (f"05_{nombre}_c_silueta.png", "c) silueta"), (f"05_{nombre}_d_comparacion.png", "d) comparación")]),
                    f"**{titulo}**: moto {r['id']} ({r['modelo']}), cámara {r['camara']}. {texto}")
    b = sil["borde"]
    presentes = b["visibles"] + b["fuera_imagen"]
    s += figura([fila([("05_borde_a_foto.png", "a) imagen"), ("05_borde_c_silueta.png", "c) silueta (sigue fuera de la imagen)")]),
                 Spacer(1, 4),
                 fila([("05_borde_b_vertices.png", "b) vértices"), ("05_borde_d_comparacion.png", "d) comparación")])],
                f"**Caso 4 · cortada por el borde**: moto {b['id']} ({b['modelo']}), cámara A. Dentro de la imagen se ven "
                f"{num(b['visibles'])} píxeles, pero {num(b['fuera_imagen'])} píxeles de su silueta caen fuera: "
                f"{num(b['visibles'])} / {num(presentes)} = {pct(b['visibles'] / presentes, 0)}. Además, el lente gran "
                f"angular la empuja un poco más fuera del cuadro, y queda en {pct(b['fraccion'], 0)} → **descartada**.")
    s += h2("6.4 El control con cv2.dilate")
    s += simple("¿Cómo se sabe que la silueta calculada en Python coincide con lo que dibujó Unreal (que las dos cámaras "
                "son la misma)? Con un control. `cv2.dilate` **engorda** la silueta 2 píxeles hacia afuera: con un "
                "cuadrado de 5 × 5, cada píxel se vuelve parte de la silueta si alguno de sus vecinos lo era. Luego se "
                "mira qué parte de los píxeles que Unreal pintó con el número de esta moto cae **dentro** de la silueta "
                "engordada. Eso es la **coincidencia**. Si la cámara de Python estuviera corrida o mal girada, muchos "
                "píxeles caerían afuera.")
    s += figura(fila([("05_visible_e_dilatada.png", "caso 1"), ("05_otra_moto_e_dilatada.png", "caso 2"),
                      ("05_escenario_e_dilatada.png", "caso 3")]),
                "**Naranja**: el anillo de 2 píxeles que agrega `cv2.dilate`. **Verde**: píxeles de la moto en la máscara de "
                "Unreal, todos dentro. **Gris**: silueta donde la moto está tapada. Si hubiera píxeles de la moto fuera "
                "del anillo saldrían en rojo: no hay ninguno (coincidencia 1,0 en los tres).")
    s += codigo("""
propios = visible[iy0:iy1, ix0:ix1] == s
if propios.any():
    ancha = cv2.dilate(lienzo, np.ones((5, 5), np.uint8))
    py, px = np.nonzero(propios)
    ...
    coincidencia = round(float(ancha[ly[ok], lx[ok]].sum()) / len(px), 3)""",
                "`pipeline/anotacion.py`, función `anotar`, líneas 212-218")
    c = D["coincidencia"]
    s += figura(fila([("08_coincidencia.png", "")]),
                f"La coincidencia de las {num(c['motos'])} motos anotadas en las 3000 imágenes del dataset (guardada en "
                f"`dataset/crudo/meta/*.json`): mediana {num(c['mediana'], 3)}, percentil 1 = {num(c['p1'], 3)}; todas por "
                "encima de 0,95. La cámara de Python y la de Unreal coinciden.")
    s += ojo("`cv2.dilate` **no decide** si una moto se ve: eso lo hace la comparación píxel a píxel de la sección 6.3. "
             "La dilatación es un **control de calidad**, que demuestra que la geometría está bien alineada; su resultado "
             "queda guardado junto a cada anotación.")
    k = D["caja_lente"]
    s += h2("6.5 La caja, con la misma distorsión del lente")
    s += simple("La caja de cada moto se obtiene con los puntos 3D de su malla proyectados: el mínimo y el máximo en x y en "
                "y. Pero la imagen final pasó por el lente gran angular (sección 5.1), que mueve las cosas, sobre todo "
                "cerca de los bordes. Por eso los puntos pasan por **la misma fórmula del lente** (`Lente.distorsionar`, "
                "con numpy) antes de tomar el mínimo y el máximo.")
    s += figura(fila([("06_caja_lente.png", "magenta: sin lente · verde: con lente")], alto_max=230),
                f"Moto {k['id']}, cerca del borde izquierdo de la cámara A: la caja sin lente queda corrida "
                f"{num(k['corrimiento_px'], 1)} píxeles respecto a la moto de la imagen final.")
    s += tecnico("La máscara **no** tiene lente, así que la visibilidad (6.3) se mide sin distorsión; solo la caja final se "
                 "lleva a la imagen con lente. Lo que el lente deja fuera del cuadro cuenta como no visible (caso 4).")
    s.append(P(f"La caja verde, en el formato de YOLO, es la línea `{' '.join(str(v) for v in k['yolo'])}`:"))
    yl = k["yolo"]
    s += tabla([["Valor", "Significado"],
                [str(yl[0]), "clase 0 = moto (la única clase)"],
                [str(yl[1]), f"centro x: {pct(yl[1])} del ancho (desde la izquierda)"],
                [str(yl[2]), f"centro y: {pct(yl[2])} del alto (desde arriba)"],
                [str(yl[3]), f"ancho de la caja: {pct(yl[3])} del ancho de la imagen"],
                [str(yl[4]), f"alto de la caja: {pct(yl[4])} del alto de la imagen"]], [80, UTIL - 80], centrar=(0,))
    a = D["anotacion"]
    s += h2("6.6 Resultado: la imagen anotada")
    s += figura(fila([("07_anotacion_final.jpg", "")]),
                f"Escena 35, cámara A: **{a['anotadas']} motos anotadas** (verde) y **{a['descartadas']} descartadas** por "
                f"verse poco (rojo). Es exactamente lo que tiene el dataset ({a['dataset_anotadas']} y "
                f"{a['dataset_descartadas']} en `dataset/crudo/meta/e00035_A.json`).")
    s += codigo("\n".join(a["lineas"]) + "\n...", f"`dataset/crudo/labels/e00035_A.txt` (primeras líneas de {a['anotadas']})")
    return s


def seccion_7():
    s = h1("7. Momento 6: revisar las anotaciones",
           "Antes de entrenar, las anotaciones se revisaron a ojo con `pipeline/dibujar_cajas.py`.")
    s += simple("El script lee cada imagen (`cv2.imread`) y su archivo .txt de YOLO, convierte cada línea de vuelta a "
                "píxeles y dibuja la caja (`cv2.rectangle`: verde las anotadas; en rojo las descartadas, con "
                "`--descartadas`). Escribe un título con `cv2.putText` sobre una franja negra y arma hojas de 4 imágenes "
                "que guarda con `cv2.imwrite`.",
                "Detalle importante: dibuja **desde los .txt**, no desde los cálculos. Así se revisa exactamente lo que va "
                "a leer YOLO, incluido el paso de píxeles a números entre 0 y 1 y de vuelta.")
    s += figura(fila([(RAIZ / "dataset" / "crudo" / "revision" / "hoja_01.jpg", "")]),
                "Primera hoja de revisión del dataset (`dataset/crudo/revision/hoja_01.jpg`).")
    s += codigo("""
img = cv2.imread(str(ruta))
...
cv2.rectangle(img, (round(x0), round(y0)), (round(x1), round(y1)), (0, 255, 0), 1)
...
cv2.rectangle(img, (0, 0), (ancho, 22), (0, 0, 0), -1)
cv2.putText(img, texto, (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
cv2.imwrite(str(salida / f"{ruta.stem}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 90])""",
                "`pipeline/dibujar_cajas.py`, líneas 36-68 (resumida)")
    return s


def seccion_8():
    ev = json.loads((FINAL / "evaluacion.json").read_text(encoding="utf-8"))
    y = D["yolo"]
    s = h1("8. YOLO: cuándo y cómo se usó",
           "Hasta aquí no ha intervenido ninguna red neuronal: el dataset completo (imágenes y etiquetas) salió de Unreal y "
           "de OpenCV. YOLO entra después, en dos momentos: se **entrena** una vez y después **detecta**.")
    s += h2("8.1 Cuándo entra YOLO (y cuándo no)")
    s += tabla([["Etapa", "Qué se hace", "YOLO", "OpenCV"],
                ["Construir y comprobar el nivel", "Texturas, materiales, verificación contra el plano", "No", "Sí (momentos 1 y 2)"],
                ["Fabricar el dataset", "1000 escenas → 3000 imágenes con sus etiquetas", "**No**: las etiquetas salen de "
                                                                                          "la geometría 3D y la máscara",
                 "Sí (momentos 3 a 6)"],
                ["Entrenar", "YOLO26s aprende con 2097 imágenes", "**Sí: aprende**", "Sí, dentro de Ultralytics (momento 7)"],
                ["Leer los puestos", "Evaluación, vigilancia en vivo y demostración", "**Sí: detecta**",
                 "Sí: de cajas a puestos (momentos 8 a 10)"]],
               [100, 160, 110, UTIL - 370])
    s += h2("8.2 El dataset que recibe YOLO")
    s.append(P("**3000 imágenes** de 1000 escenas (semillas 1 a 1000), tres cámaras por escena. Se separan **por escena** "
               "(las tres imágenes de una escena van al mismo grupo, para que YOLO no se evalúe con una vista de una escena "
               "que ya vio desde otra cámara): **2097** para entrenar (699 escenas), **603** para validar (201) y **300** "
               "para la prueba final (100). Cada imagen tiene su .txt con una línea por moto y una sola clase, `moto`."))
    s += h2("8.3 El entrenamiento")
    s += yolo_caja("**YOLO26s** ya sabía reconocer formas generales: viene **preentrenado** por Ultralytics con miles de "
                   "fotos de objetos comunes. El entrenamiento ajusta sus pesos a nuestra única clase. Durante **40 épocas** "
                   "(40 vueltas completas) ve las 2097 imágenes, compara sus cajas con las etiquetas, mide el error y "
                   "corrige sus pesos un poco. Al final de cada época se mide con las 603 de validación, y se guarda la "
                   "mejor versión: `best.pt`.", titulo="En palabras simples")
    s += codigo("""
modelo = YOLO(args.modelo)                      # yolo26s.pt
modelo.add_callback("on_fit_epoch_end", al_terminar_epoca)
modelo.train(data=str(DATASET / "data.yaml"), epochs=args.epocas, imgsz=args.imgsz, batch=args.batch,
             workers=HILOS, patience=PACIENCIA, seed=0, project=str(SALIDAS), name=args.nombre,
             exist_ok=args.sobrescribir)""", "`pipeline/entrenar.py`, líneas 96-101 (corrida `final`: epochs 40, "
                                             "imgsz 1280, batch 3, patience 12)")
    s.append(P("La corrida final tomó unas **2 horas** en la RTX 4060 (unos 3 minutos por época, a 1280 píxeles y de a 3 "
               "imágenes por lote)."))
    s += h2("8.4 OpenCV dentro de Ultralytics (momento 7)")
    s.append(P("Nuestro código solo llama a `modelo.train`, pero Ultralytics usa OpenCV por dentro para preparar cada "
               "imagen antes de dársela a la red. También cambia las imágenes al azar en cada época (**aumento de datos**), "
               "para que la red no memorice. Valores de `runs/motos/final/args.yaml`:"))
    s += tabla([["Qué hace", "Para qué", "OpenCV que usa"],
                ["Leer la imagen", "De .jpg a matriz", "`cv2.imread`"],
                ["__Letterbox__: escalar a 1280 sin deformar y rellenar con gris",
                 "La red trabaja con imágenes cuadradas de 1280 × 1280", "`cv2.resize`, `cv2.copyMakeBorder`"],
                ["Mosaico: 4 imágenes en una (`mosaic` 1,0; apagado en las últimas 10 épocas)",
                 "Más motos y contextos distintos por imagen", "`cv2.resize` y copia de bloques"],
                ["Cambiar tono, saturación y brillo (`hsv_h` 0,015, `hsv_s` 0,7, `hsv_v` 0,4)",
                 "Que no dependa de un color exacto", "`cv2.cvtColor` (a HSV y de vuelta), `cv2.LUT`"],
                ["Mover y escalar (`translate` 0,1, `scale` 0,5)", "Motos de muchos tamaños y posiciones", "`cv2.warpAffine`"],
                ["Espejo horizontal (`fliplr` 0,5)", "La mitad de las veces, la imagen al revés", "volteo de la matriz"]],
               [190, 160, UTIL - 350])
    s += figura(fila([("13_letterbox.jpg", "letterbox: 1280 × 720 → 1280 × 1280"),
                      (FINAL / "train_batch0.jpg", "un lote de entrenamiento con mosaico (`train_batch0.jpg`)")]),
                "Lo que realmente ve YOLO al entrenar. A la izquierda, una imagen con las franjas grises que agrega "
                "`cv2.copyMakeBorder`; a la derecha, imágenes en mosaico con colores alterados y sus etiquetas.")
    s += h2("8.5 Cómo aprendió")
    s += figura(fila([(FINAL / "results.png", "")]),
                "Curvas del entrenamiento (`runs/motos/final/results.png`). Arriba, los errores (__loss__) bajan época a "
                "época; abajo, la precisión, el recall y el mAP suben y se estabilizan. La caída brusca de las pérdidas de "
                "entrenamiento en la época 31 es el apagado del mosaico.")
    s += simple("**Precisión**: de las cajas que YOLO dibuja, cuántas son motos de verdad. **Recall**: de las motos que hay, "
                "cuántas encuentra. **mAP50**: combina las dos en un solo número de 0 a 1, contando como acierto una caja "
                "que se superpone al menos un 50 % con la real (IoU ≥ 0,5). **mAP50-95** exige además cajas más ajustadas "
                "(promedia exigencias de 50 % a 95 %).", titulo="Cómo leer las métricas")
    s += h2("8.6 Resultados en la prueba (300 imágenes que nunca vio)")
    filas = [["Grupo", "Imágenes", "mAP50", "mAP50-95", "Precisión", "Recall"]]
    nombres = [("todas", "Todas"), ("dia", "Día"), ("transicion", "Transición"), ("lluvia", "Con lluvia"),
               ("noche", "Noche"), ("camara_A", "Cámara A"), ("camara_B", "Cámara B"), ("camara_C", "Cámara C")]
    for clave, nombre in nombres:
        g = ev[clave]
        filas.append([nombre, str(g["imagenes"]), num(g["mAP50"], 3), num(g["mAP50_95"], 3), num(g["precision"], 3),
                      num(g["recall"], 3)])
    s += tabla(filas, [110, 70, 75, 75, 75, UTIL - 405], centrar=(1, 2, 3, 4, 5), resaltar=(1,))
    s += h2("8.7 Una detección de ejemplo")
    s += codigo("""
resultados = modelo.predict(imagenes, imgsz=IMGSZ, conf=CONF_GUARDADA, max_det=MAX_DET, verbose=False)
# IMGSZ = 1280, CONF_GUARDADA = 0.05 (el umbral real se aplica después), MAX_DET = 500""",
                "`pipeline/vigilar_puestos.py`, línea 91 (igual en `demo_ronda.py` y `evaluar_puestos.py`)")
    s += figura(fila([("13_yolo_prediccion.jpg", "")]),
                f"Imagen de prueba {y['imagen']} (escena 279, cámara A). En azul, las cajas de YOLO con confianza ≥ 0,25: "
                f"{y['detecciones']} detecciones frente a {y['etiquetas']} motos anotadas; {y['aciertos_iou50']} coinciden "
                f"con una etiqueta (IoU ≥ 0,5). Confianza media: {num(y['conf_media'], 2)}.")
    s += figura(fila([("13_yolo_zoom.png", "azul: YOLO · verde: etiqueta calculada en la sección 6")], alto_max=250),
                "Ampliación de la zona más lejana y apretada de la imagen, donde está lo más difícil.")
    s += ojo("Las cajas de YOLO son de motos **en la imagen**. YOLO no sabe nada de puestos, del plano del parqueadero ni "
             "de qué cámara es. Pasar de cajas a puestos libres es trabajo de geometría, y ahí vuelve OpenCV (sección 9).")
    return s


def seccion_9():
    pu = D["puestos"]
    lz = D["luz"]
    ie = D["integral_ejemplo"]
    s = h1("9. Momento 8: de cajas a puestos libres",
           "YOLO dice \"aquí hay una moto\" con una caja en píxeles. La pregunta del proyecto es otra: ¿cuáles de los 340 "
           "puestos están libres? Para responderla hay que relacionar la imagen con el piso del parqueadero "
           "(`pipeline/puestos.py`).")
    s += h2("9.1 Dónde debería verse una moto en cada puesto")
    s.append(P("Con la calibración de cada cámara (posición, giro, FOV y lente) se proyecta una moto típica parada en cada "
               "puesto. Su caja en la imagen es la **caja esperada**. Si YOLO detecta una caja que coincide con la "
               "esperada (IoU ≥ 0,3), es un voto para \"ocupado\". Antes de leer, cada cámara corrige su pequeño giro "
               "buscando el pitch y el yaw que más hacen coincidir detecciones y cajas esperadas; sin esa corrección el "
               "acierto cae de 96,3 % a 90,6 %."))
    s += figura(fila([("14_puestos_esperadas.jpg", "")]),
                "Cajas esperadas de la cámara A (cian) en la imagen de prueba e00279_A. Se calculan con la misma cámara y "
                "el mismo lente de la sección 5.")
    s += h2("9.2 La homografía: del piso a la imagen y de vuelta")
    s += simple("El piso del parqueadero es un **plano**. Entre un plano y su foto hay una relación exacta, la "
                "**homografía**: una matriz de 3 × 3 que convierte coordenadas del piso (en cm) en píxeles, y su inversa "
                "convierte píxeles en coordenadas del piso. Es lo que hace una aplicación de escáner cuando endereza una "
                "hoja fotografiada de lado (como la caseta, sección 2.3).",
                "`cv2.findHomography` la calcula a partir de pares de puntos: las **esquinas de los puestos** (en cm) y "
                "dónde caen en la imagen sin lente, igual que haría una persona marcando puntos del piso en la foto.")
    s += codigo("""
piso = np.array([[x, y] for p in self.puestos for x in p["rect"][::2] for y in p["rect"][1::2]], dtype=np.float64)
uv, z = self.camara.proyectar(np.column_stack([piso, np.zeros(len(piso))]))
adentro = (z > 10) & (uv[:, 0] >= 0) & (uv[:, 1] >= 0) & (uv[:, 0] < ANCHO) & (uv[:, 1] < ALTO)
h, _ = cv2.findHomography(piso[adentro], uv[adentro])
return h, np.linalg.inv(h)""", "`pipeline/puestos.py`, `Vista._homografias`, líneas 143-147")
    hm = D["homografia"]["H"]
    matriz = chr(10).join("  ".join(f"{v:>14.6f}" for v in fila_h) for fila_h in hm)
    s += codigo(matriz,
                "Matriz que calculó `cv2.findHomography` para la cámara A (piso en cm → píxeles sin lente)")
    s += figura(fila([("15_sin_lente.jpg", "imagen sin lente (`cv2.remap` inverso)"),
                      ("15_vista_pajaro.jpg", "el piso visto desde arriba")], flechas=["`warpPerspective`"]),
                "**Ilustración hecha para este documento** con la misma calibración: se quita el lente y se lleva la "
                "imagen al piso con la homografía (`cv2.warpPerspective`). Los puestos (cian) calzan con las líneas "
                "pintadas. Las motos se ven estiradas porque no están en el piso: la homografía solo es exacta para el "
                "plano del suelo.")
    s += ojo("`puestos.py` **no** endereza la imagen completa: le basta con convertir puntos sueltos. La vista de pájaro "
             "solo sirve para ver que la homografía es correcta.")
    s += h2("9.3 Las motos fuera de puesto: llevar sus pies al plano")
    s.append(P("Una moto que YOLO ve pero que no encaja con ningún puesto (por ejemplo, en un pasillo) se ubica en el plano: "
               "se toma un punto cerca de la base de su caja (el centro, a un 20 % de la altura desde abajo), se le quita "
               "el lente leyendo las tablas del lente con `cv2.remap` en ese punto con decimales, y se lleva al piso con la "
               "homografía inversa (`cv2.perspectiveTransform`). Solo se hace con cajas de 45 píxeles de alto o más: más "
               "lejos, el punto en el piso no es fiable."))
    s += figura(fila([("15_pies.jpg", "pies de las motos detectadas (rojo)"),
                      ("15_vista_pajaro.jpg", "los mismos puntos en el plano")], flechas=["`a_piso`"]),
                f"{num(D['homografia']['puntos'])} detecciones de la cámara A con confianza ≥ 0,5 llevadas al piso: caen "
                "dentro de los puestos.")
    s += codigo("""
p = np.asarray(puntos, dtype=np.float32).reshape(-1, 1, 2)
ux = cv2.remap(self.lente.mapas[0], p[..., 0] - 0.5, p[..., 1] - 0.5, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
uy = cv2.remap(self.lente.mapas[1], p[..., 0] - 0.5, p[..., 1] - 0.5, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
ideal = np.stack([ux + 0.5, uy + 0.5], -1).astype(np.float64).reshape(-1, 1, 2)
return cv2.perspectiveTransform(ideal, self.imagen_a_piso).reshape(-1, 2)""",
                "`pipeline/puestos.py`, `Vista.a_piso`, líneas 151-155")
    s += tecnico("Aquí `cv2.remap` no transforma una imagen: se usa para **leer una tabla en un punto con decimales**, "
                 "interpolando. Las tablas son las mismas del lente de la sección 5.1.")
    s += h2("9.4 ¿Hay luz suficiente? cv2.integral")
    s += simple("De noche, un puesto oscuro puede parecer libre solo porque no se ve nada. Por eso, antes de decir "
                "\"libre\", se mide el **brillo medio** dentro de la caja esperada de cada puesto. Son 340 puestos × 3 "
                "cámaras en cada lectura, y hay que hacerlo rápido.",
                "La **imagen integral** lo resuelve: es una tabla donde cada casilla guarda la suma de todos los píxeles "
                "de arriba y de la izquierda. Con ella, la suma de **cualquier rectángulo** sale con solo 4 lecturas, sin "
                "importar su tamaño: **D − B − C + A**.")
    s += figura(fila([("16_integral_ejemplo.png", "")], alto_max=200),
                f"Ejemplo: la suma del rectángulo rojo de la izquierda es 2 + 6 + 5 + 8 + 9 + 7 = {ie['suma']}. En la "
                f"integral: D − B − C + A = {ie['d']} − {ie['b']} − {ie['c']} + {ie['a']} = {ie['suma']}.")
    s += codigo("""
suma = cv2.integral(gris)
x0, y0, x1, y1 = vista.cajas.astype(int).T
area = np.maximum((x1 - x0) * (y1 - y0), 1)
return (suma[y1, x1] - suma[y0, x1] - suma[y1, x0] + suma[y0, x0]) / area""",
                "`pipeline/puestos.py`, `luz_cajas`, líneas 213-216")
    s += figura(fila([("16_noche.jpg", "imagen de prueba de noche"), ("16_luz_puestos.jpg", "brillo por puesto")],
                     flechas=["`integral`"]),
                f"Escena de prueba {lz['escena']}, cámara A, de noche. Verde: brillo ≥ 15; rojo: más oscuro. "
                f"{lz['oscuros']} de los {lz['cubiertos']} puestos que ve esta cámara están demasiado oscuros: nunca se "
                "darán por libres por lo que diga ella.")
    s += h2("9.5 La decisión")
    s.append(P("Cada cámara aporta rasgos por puesto: coincidencia con la caja esperada, confianza de YOLO, cuánto lo tapan "
               "motos más cercanas y luz. Una regresión logística los suma entre las tres cámaras y una segunda los corrige "
               "con la ocupación del lote y de los vecinos. Sale una **probabilidad** de ocupado: ≤ 0,2 y con luz → "
               "**libre**; ≥ 0,8 → **ocupado**; en medio → **sin confirmar**."))
    s += figura(fila([("14_puestos_lectura.jpg", "")]),
                "Lectura de la cámara A en la escena de prueba 279: contorno de cada puesto proyectado al piso "
                "(`cv2.polylines`) del color de su estado (verde libre, rojo ocupado, amarillo sin confirmar) y, en blanco, "
                "las cajas de YOLO.")
    s += figura(fila([("14_puestos_mapa.png", "lo que dice el sistema"), ("14_puestos_verdad.png", "la verdad de la escena")],
                     alto_max=330),
                f"Plano de los 340 puestos (Norte arriba). Sistema: {pu['libres']} libres, {pu['ocupados']} ocupados y "
                f"{pu['sin_confirmar']} sin confirmar; de los {pu['decididos']} que decidió, acertó {pu['aciertos']}. "
                f"Verdad: {pu['verdad_libres']} libres y {pu['verdad_ocupados'] + pu['verdad_invadidos']} ocupados.")
    s += tabla([["Prueba completa (100 escenas, 340 puestos cada una)", "Resultado"],
                ["Acierto obligado a decidir en todos los puestos", "96,34 %"],
                ["Puestos que deja sin confirmar", "6,75 %"],
                ["Cuando dice libre, acierta", "98,53 %"],
                ["Cuando dice ocupado, acierta", "98,34 %"],
                ["Por franja (decidiendo en todos): día / transición / noche", "97,33 % / 96,27 % / 94,55 %"]],
               [UTIL * 0.68, UTIL * 0.32], centrar=(1,))
    return s


def seccion_10():
    ronda = json.loads((DEMO / "ronda.json").read_text(encoding="utf-8"))
    r = ronda["respuestas"][0]
    lote = ronda["lote"]
    s = h1("10. Momentos 9 y 10: dibujar el resultado, en vivo y en la demostración")
    s += h2("10.1 Dibujar el resultado")
    s += tabla([["Función del proyecto", "Qué dibuja", "OpenCV"],
                ["`puestos.dibujar_mapa`", "Plano del lote: cada puesto del color de su estado, con su número, y un punto "
                                           "negro por cada moto fuera de puesto", "`rectangle`, `putText`, `circle`"],
                ["`puestos.dibujar_vista`", "Contorno de cada puesto proyectado sobre la imagen de una cámara", "`polylines`"],
                ["`demo_ronda.dibujar_lectura`", "Lo anterior más las cajas de YOLO (blanco) y el puesto que pidió el "
                                                 "profesor (magenta)", "`rectangle`, `polylines`"]],
               [130, 230, UTIL - 360])
    s += h2("10.2 Vigilancia en vivo")
    s.append(P("`pipeline/vigilar_puestos.py` abre una fuente por cámara con `cv2.VideoCapture`: un archivo de video o una "
               "dirección `rtsp://` de una cámara IP. En un archivo salta al instante que toca leer "
               "(`CAP_PROP_POS_FRAMES`); en una cámara lee sin parar en otro hilo para quedarse siempre con el cuadro más "
               "reciente. Cada cuadro se lleva a 1280 × 720 con `cv2.resize`, se pasa a gris para medir la luz y va a YOLO. "
               "Cada lectura de las tres cámaras tarda unos 0,27 s."))
    s += codigo("""
self.captura = cv2.VideoCapture(direccion)
...
if self.es_archivo:
    self.captura.set(cv2.CAP_PROP_POS_FRAMES, round(t * self.fps))
    _, imagen = self.captura.read()
else:
    imagen = self.ultimo
return None if imagen is None else cv2.resize(imagen, (ANCHO, ALTO))
...
grises = [cv2.cvtColor(i, cv2.COLOR_BGR2GRAY) for i in imagenes]
resultados = modelo.predict(imagenes, imgsz=IMGSZ, conf=CONF_GUARDADA, max_det=MAX_DET, verbose=False)
...
guardar_atomico(args.salida / "mapa.png", lambda r: cv2.imwrite(str(r), pu.dibujar_mapa(mapa, estados, fuera)))""",
                "`pipeline/vigilar_puestos.py`, líneas 39-99 (resumida)")
    s += tecnico("`guardar_atomico` escribe primero un archivo temporal y luego lo renombra: quien lea `mapa.png` nunca lo "
                 "encuentra a medio escribir. Un estado solo cambia cuando la mediana de 5 lecturas cambia: dos lecturas "
                 "equivocadas seguidas no mueven nada.")
    s += ojo("Con video de verdad no se ha medido, y `rtsp://` no se ha probado con una cámara física: el proyecto no tiene "
             "ninguna. Para otras cámaras habría que calibrar su posición y su lente con al menos una imagen de cada una.")
    s += h2("10.3 La demostración")
    s.append(P("En la demostración, el profesor pide hora, clima, ocupación y dónde poner una moto. Unreal arma la escena, "
               "captura las tres cámaras (sección 4), cada imagen pasa por el aspecto de cámara (sección 5) y se convierte "
               "en matriz con `cv2.imdecode`; YOLO detecta y `puestos.py` responde. Todo con el modelo final, sin "
               "reentrenar nada."))
    s += figura(fila([(DEMO / "B_lectura.jpg", "cámara B: en magenta, el puesto 237"),
                      (DEMO / "mapa.png", "mapa de la ronda")]),
                f"Una de las 30 rondas de comprobación (semilla {ronda['semilla']}, {ronda['clima']['hora']}, parcialmente "
                f"nublado, 50 % de ocupación). Se pidió poner una moto torcida en el puesto {r['puesto']}: el sistema dijo "
                f"**{r['estado']}** con probabilidad {num(r['prob'], 3)} (acierto). En el lote: {lote['libres']} libres y "
                f"{lote['sin_confirmar']} sin confirmar, {lote['libres_estimados']} libres estimados; en la verdad había "
                f"{lote['verdad']['libres']}.")
    s.append(P("En las 30 rondas de comprobación respondió las 30, con 14,3 s de media por ronda."))
    return s


def seccion_11():
    s = h1("11. Precisiones sobre la explicación anterior",
           "La explicación previa resumía bien la idea general. Al revisar el código aparecen algunos matices que conviene "
           "tener claros al presentarlo.")
    s += tabla([["Tema", "Lo que hace el código"],
                ["Cuántos momentos", "No son 5 sino **10** (tabla de la sección 1.4). Además de texturas, aspecto de cámara, "
                                     "revisión, puestos y vigilancia, OpenCV se usó para comprobar el nivel, recortar cada "
                                     "captura, anotar y, por dentro de Ultralytics, para entrenar."],
                ["`cv2.dilate` en la anotación", "**No** calcula qué parte de la moto se ve. Eso sale de comparar la silueta "
                                                 "de `cv2.fillPoly` con la máscara, píxel a píxel (6.3). La dilatación es "
                                                 "un control de calidad: la coincidencia (6.4)."],
                ["El modelo k1", "Es k1 **y** k2, con una escala s que deja las esquinas fijas (5.1). Se aplica con "
                                 "`cv2.remap`, y la misma fórmula (en numpy) mueve las cajas (6.5)."],
                ["`cv2.warpAffine`", "En el dataset solo escala y desplaza (4.2). Con giro aparece en "
                                     "`captura_cenital.py` (3.1, a partir de 3 puntos) y dentro de Ultralytics (8.4)."],
                ["La máscara", "Canal rojo = moto que se ve; canal verde = moto más cercana ignorando el escenario "
                               "(6.1). Se recorta con vecino más cercano y se captura sin antialiasing."],
                ["Texturas", "El concreto no es la foto filtrada: es una textura nueva dibujada con `cv2.ellipse` a partir "
                             "de medidas de la foto (2.1). Los charcos no usan OpenCV (2.4)."],
                ["Sobreimpresión", "Va en dos lugares: fecha y hora arriba a la izquierda, \"CAM 0N\" abajo a la derecha."],
                ["Cámaras", "A y C a 5,5 m de altura, B a 7,5 m."],
                ["Vista de pájaro", "`puestos.py` no endereza la imagen: convierte puntos con la homografía. La vista de "
                                    "pájaro de la sección 9.2 es una ilustración."],
                ["YOLO y las etiquetas", "YOLO no hizo ninguna etiqueta. Todas salen de la geometría 3D, la máscara y "
                                         "OpenCV. YOLO solo se entrena con ellas y luego detecta."]],
               [110, UTIL - 110])
    s += h2("Resumen en una frase")
    s += simple("**OpenCV** fabricó y corrigió las texturas, comprobó el nivel, convirtió cada captura de Unreal en una "
                "imagen de cámara de seguridad, calculó sin ayuda qué motos se ven y su caja exacta, preparó las imágenes "
                "para que YOLO aprendiera y, al final, convirtió lo que YOLO ve en puestos libres sobre el plano. **YOLO** "
                "es el que aprendió a encontrar las motos.", titulo="OpenCV y YOLO")
    s += h2("Funciones de OpenCV usadas")
    funciones = [
        ("`addWeighted`", "cuadrícula semitransparente de la vista superior", "3.2"),
        ("`arrowedLine`, `circle`, `line`, `rectangle`, `polylines`, `putText`", "hojas, mapas, revisión, sobreimpresión", "3, 5, 7, 10"),
        ("`bitwise_and`", "comparación de líneas contra el plano", "3.1"),
        ("`copyMakeBorder`", "margen de la vista superior; letterbox de Ultralytics", "3.2, 8.4"),
        ("`cvtColor`", "HSV para calibrar; gris para saturación, luz y brillo", "2.2, 5, 6.3, 9.4"),
        ("`dilate`", "control de la anotación; tolerancia de líneas; máscara de la caseta", "6.4, 3.1, 2.3"),
        ("`ellipse`", "piedras del concreto; gotas de lluvia", "2.1, 5.3"),
        ("`fillPoly`", "silueta de cada moto; zonas a borrar de la caseta", "6.2, 2.3"),
        ("`findHomography`, `perspectiveTransform`", "del piso a la imagen y de vuelta", "9.2, 9.3"),
        ("`GaussianBlur`", "manchas, desenfoque, lente sucio, gotas, enfoque digital", "2, 5"),
        ("`getAffineTransform`, `warpAffine`", "captura cenital; recorte; aumentos de Ultralytics", "3.1, 4.2, 8.4"),
        ("`getPerspectiveTransform`, `warpPerspective`", "enderezar las paredes de la caseta", "2.3"),
        ("`imdecode`, `imencode`, `imread`, `imwrite`", "leer y guardar imágenes; compresión JPEG", "4.1, 5, 7, 10"),
        ("`inpaint`", "borrar el letrero de la caseta", "2.3"),
        ("`integral`", "brillo de cada puesto", "9.4"),
        ("`remap`", "lente gran angular; mosaico de la vista superior; leer las tablas del lente", "5.1, 3.2, 9.3"),
        ("`resize`", "ruido de color, definición, texturas, hojas, video", "2, 5, 10"),
        ("`VideoCapture`", "video o cámaras IP en vivo", "10.2"),
    ]
    s += tabla([["Función", "Para qué", "Sección"]] + [list(f) for f in funciones], [175, 245, UTIL - 420], centrar=(2,))
    s += h2("Cómo se generó este documento")
    s += codigo("""
pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\opencv_capturar_pasos.py    (con Unreal abierto)
pipeline\\.venv\\Scripts\\python.exe -I -X utf8 Scripts\\generar_figuras_opencv.py
py -3.12 -X utf8 Scripts\\generar_pdf_opencv.py""", "Desde la carpeta del proyecto")
    return s


def main():
    doc = Documento(str(SALIDA), pagesize=A4, title="OpenCV y YOLO en el parqueadero de motos",
                    author="Proyecto ParqueaderoMotos", subject="Uso de OpenCV y YOLO en el proyecto, paso a paso",
                    leftMargin=MARGEN, rightMargin=MARGEN, topMargin=1.8 * cm, bottomMargin=1.6 * cm)
    marco = Frame(MARGEN, 1.5 * cm, UTIL, ALTO_PAG - 1.5 * cm - 1.65 * cm, id="normal", leftPadding=0, rightPadding=0,
                  topPadding=0, bottomPadding=0)
    marco_portada = Frame(MARGEN, 1.6 * cm, UTIL, ALTO_PAG - BANDA - 1.6 * cm - 0.9 * cm, id="portada", leftPadding=0,
                          rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate("portada", [marco_portada], onPage=pagina_portada),
                          PageTemplate("normal", [marco], onPage=pagina_normal)])
    shutil.rmtree(CACHE, ignore_errors=True)
    historia = portada() + contenido()
    for seccion in (seccion_1, seccion_2, seccion_3, seccion_4, seccion_5, seccion_6, seccion_7, seccion_8, seccion_9,
                    seccion_10, seccion_11):
        historia += seccion()
    doc.multiBuild(historia)
    print(f"{SALIDA} ({SALIDA.stat().st_size / 1e6:.1f} MB, {_figuras[0]} figuras)")


if __name__ == "__main__":
    main()
