"""Puestos ocupados en el video real sin reconocer motos: homografía al piso y "algo encima" contra el lote limpio.

Propuesta del profesor (clase del 2026-11-12): la visión computacional no es solo modelos. Con procesamiento de imagen
puro (OpenCV) se corrige la perspectiva de cada cámara para ver el piso desde arriba, se marca una vez el espacio de
trabajo (los puestos) y se mira si encima de cada puesto hay algo que no estaba en la imagen del lote limpio, sea lo
que sea. Las dos cámaras son clave: por perspectiva, una moto tapa en la imagen el piso de los puestos de detrás.

Pasos:
1. Lienzo: se quita la distorsión del lente (la calibración de camaras_reales.json).
2. Vista desde arriba: homografía del piso (z = 0) al lienzo, con cv2.findHomography sobre las esquinas de los
   puestos (puestos.Vista._homografias, como quien marca puntos del piso con el mouse) y cv2.warpPerspective.
   La homografía solo corrige el piso: lo que tiene altura (una moto) queda estirado y "acostado" lejos de la cámara.
3. Algo encima (algo_encima): lo que cambió respecto al lote limpio (la mediana de las 07:00) y además se aparta de su
   entorno ahora, con la luz suave quitada (cada imagen dividida por su versión borrosa).
4. Cada puesto: la parte de su interior con algo encima. 0,4 o más es ocupado y 0,15 o menos, libre.
5. Dos cámaras: cuenta la que menos marca. Si una ve el piso limpio, está libre.
6. Sombra de perspectiva (sombras, leer_camara): del puesto más cercano a la cámara al más lejano, lo que tapa una moto
   ya encontrada no se cuenta en los de detrás, y un puesto que queda casi entero detrás no tiene opinión de esa cámara.
7. Junto con el detector (juntar, --juntar): el método sin modelo solo confirma libres; el resto lo decide el detector.

Uso: pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\ocupacion_clasica.py [--horas 3 2] [--limpio 1] [--video]
     [--juntar]
Salida en runs/clasica/: <HHMM>/estado.json (con las lecturas del video en "video"), pasos.jpg, mapas.jpg y, con
--juntar, juntos.jpg; y resumen.json.
"""
import sys
from pathlib import Path

import cv2
import numpy as np

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(RAIZ / "Scripts"))
import puestos as pu  # noqa: E402
import puestos_reales as pr  # noqa: E402
from layout_parqueadero import build_layout  # noqa: E402

CM_PX = 4.0                     # resolución de la vista desde arriba
FONDOS = RAIZ / "runs" / "reales" / "calibracion"      # medianas de cuadros sanos de cada clip (calibrar_reales.py)
HORAS = {1: "07:00", 2: "10:00", 3: "13:00"}


def lote():
    """(ancho, largo) del lote en cm."""
    return build_layout()["lote"]


def tamano_superior(cm_px=CM_PX):
    ancho, largo = lote()
    return int(np.ceil(ancho / cm_px)), int(np.ceil(largo / cm_px))


def piso_de_pixel(cm_px=CM_PX):
    """Matriz 3x3 que lleva un píxel de la vista desde arriba (u, v) al piso (x, y) en cm."""
    return np.array([[cm_px, 0, 0], [0, cm_px, 0], [0, 0, 1]], dtype=np.float64)


class Rectificador:
    """Lleva la imagen de una cámara real (1280x720, como la ve puestos_reales) a la vista desde arriba del piso."""

    def __init__(self, vista, cm_px=CM_PX):
        self.vista, self.cm_px = vista, cm_px
        lente = vista.lente
        self.lienzo = tuple(int(v) for v in lente.lienzo)
        uu, vv = np.meshgrid(np.arange(self.lienzo[0]) + 0.5, np.arange(self.lienzo[1]) + 0.5)
        final = lente.distorsionar(np.column_stack([uu.ravel(), vv.ravel()])).reshape(self.lienzo[1], self.lienzo[0], 2)
        self.mapa_lienzo = (np.float32(final[..., 0] - 0.5), np.float32(final[..., 1] - 0.5))
        # píxel de la vista desde arriba -> píxel del lienzo: la homografía del piso compuesta con la escala
        self.H = vista.piso_a_imagen @ piso_de_pixel(cm_px)
        self.tamano = tamano_superior(cm_px)
        self.valida = self._valida()

    def a_lienzo(self, imagen, interpolacion=cv2.INTER_LINEAR):
        """Imagen de la cámara -> lienzo sin distorsión (fuera de la imagen queda negro)."""
        return cv2.remap(imagen, *self.mapa_lienzo, interpolacion, borderMode=cv2.BORDER_CONSTANT)

    def superior(self, imagen, interpolacion=cv2.INTER_LINEAR):
        """Imagen de la cámara -> vista desde arriba del piso."""
        return cv2.warpPerspective(self.a_lienzo(imagen, interpolacion), self.H, self.tamano,
                                   flags=interpolacion | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_CONSTANT)

    def _valida(self):
        """Píxeles de la vista desde arriba que la cámara ve de verdad: delante de ella, dentro de la imagen y fuera de
        la zona tapada (el techo de la caseta en cam1)."""
        unos = np.full((720, 1280), 255, np.uint8)
        unos[self.vista.tapada > 0] = 0
        m = self.superior(unos, cv2.INTER_NEAREST) > 0
        w, h = self.tamano
        uu, vv = np.meshgrid(np.arange(w) + 0.5, np.arange(h) + 0.5)
        xy = np.column_stack([uu.ravel() * self.cm_px, vv.ravel() * self.cm_px, np.zeros(uu.size)])
        _, z = self.vista.camara.proyectar(xy)
        return m & (z.reshape(h, w) > 10)


def rectificadores(cm_px=CM_PX):
    return {nombre: Rectificador(v, cm_px) for nombre, v in pr.vistas_reales().items()}


def fondo(camara, clip):
    """Mediana de cuadros sanos del clip (1: 07:00, 2: 10:00, 3: 13:00) de esa cámara, a 1280x720."""
    img = cv2.imread(str(FONDOS / f"fondo_{camara}_{clip}.png"))
    if img is None:
        raise FileNotFoundError(f"Falta {FONDOS / f'fondo_{camara}_{clip}.png'}")
    return img


def dibujar_puestos(superior, puestos, cm_px=CM_PX, color=(0, 255, 255), numeros=False):
    d = superior.copy()
    for p in puestos:
        x0, y0, x1, y1 = (np.array(p["rect"]) / cm_px).round().astype(int)
        cv2.rectangle(d, (x0, y0), (x1, y1), color, 1)
        if numeros:
            cv2.putText(d, str(p["id"]), (x0 + 2, (y0 + y1) // 2), cv2.FONT_HERSHEY_PLAIN, 0.8, color, 1, cv2.LINE_AA)
    return d


# ---------------------------------------------------------------- algo encima, sin modelo
SIGMA_LUZ = 12          # px de la vista desde arriba (48 cm): la luz suave (sombras grandes) se quita dividiendo por esto
UMBRAL_CAMBIO = 0.25    # diferencia mínima con el lote limpio, en la imagen sin luz suave
UMBRAL_RARO = 0.20      # cuánto se aparta el píxel de su entorno ahora (lo que no es raro ahora no está encima)
AREA_MIN = 40           # px: manchas más chicas se descartan (bordes de sombra, ruido)
MARGEN_X, MARGEN_Y = 10, 15     # cm que se quitan a cada lado del puesto: sin líneas pintadas ni topes


def plano(superior):
    """La imagen en gris dividida por su versión muy borrosa: queda la textura y se va la luz suave (sombras grandes,
    hora del día). Vale 1 donde el píxel es como su entorno."""
    g = cv2.cvtColor(superior, cv2.COLOR_BGR2GRAY).astype(np.float32)
    return g / (cv2.GaussianBlur(g, (0, 0), SIGMA_LUZ) + 5.0)


def algo_encima(actual, limpio, valida):
    """Máscara de la vista desde arriba con lo que hay ahora y no había en el lote limpio. Solo cuenta lo que es raro
    ahora: si algo estaba en la imagen limpia (una sombra, una moto) y ya no está, no se marca."""
    p1, p0 = plano(actual), plano(limpio)
    cambio = cv2.GaussianBlur(np.abs(p1 - p0), (0, 0), 1.5)
    raro = cv2.GaussianBlur(np.abs(p1 - 1.0), (0, 0), 1.5)
    m = ((cambio > UMBRAL_CAMBIO) & (raro > UMBRAL_RARO) & valida).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, etiquetas, st, _ = cv2.connectedComponentsWithStats(m)
    grande = np.zeros(n, bool)
    grande[1:] = st[1:, cv2.CC_STAT_AREA] >= AREA_MIN
    return grande[etiquetas]


def interiores(puestos, cm_px=CM_PX):
    """Rectángulo interior de cada puesto en la vista desde arriba (sin líneas ni tope): (x0, y0, x1, y1) en px."""
    r = np.array([p["rect"] for p in puestos], dtype=np.float64)
    r += (MARGEN_X, MARGEN_Y, -MARGEN_X, -MARGEN_Y)
    return np.round(r / cm_px).astype(int)


def por_puesto(mascara, valida, cajas):
    """(parte del interior de cada puesto marcada, parte que la cámara ve)."""
    im = cv2.integral(mascara.astype(np.uint8))
    iv = cv2.integral(valida.astype(np.uint8))
    x0, y0, x1, y1 = cajas.T

    def suma(s):
        return s[y1, x1] - s[y0, x1] - s[y1, x0] + s[y0, x0]
    area = np.maximum((x1 - x0) * (y1 - y0), 1)
    vistos = suma(iv) / area
    return suma(im) / np.maximum(suma(iv), 1), vistos


# ---------------------------------------------------------------- las dos cámaras juntas
VE_MIN = 0.8            # parte del interior del puesto que una cámara debe ver para opinar
OCUPADO_MIN = 0.4       # parte del puesto con algo encima para darlo ocupado
LIBRE_MAX = 0.15        # y a lo sumo esto para darlo libre
VISIBLE_MIN = 0.5       # con sombras: parte del puesto que debe quedar fuera de la sombra de otra moto para opinar
SOMBRA_CRECER = 4       # px que se agranda la sombra de una moto (las motos no se paran justo en el centro)
COLORES = {"libre": (80, 200, 60), "ocupado": (40, 40, 230), "sin_confirmar": (0, 200, 255), "sin_camara": (140, 140, 140)}


def sombras(rect, puestos=None, moto=pu.MOTO, crecer=None):
    """Lo que tapa en el piso, visto por esta cámara, una moto típica parada en cada puesto: la moto proyectada a la
    imagen y llevada de vuelta al piso con la homografía (su base y todo lo que queda "acostado" detrás de ella).
    Devuelve una lista de polígonos en píxeles de la vista desde arriba (None si la cámara no la ve delante)."""
    puestos = puestos or pr.mapa_puestos_reales()
    crecer = SOMBRA_CRECER if crecer is None else crecer
    a_superior = np.linalg.inv(rect.H)
    salida = []
    for p in puestos:
        uv, z = rect.vista.camara.proyectar(pu.caja_moto(p, moto))
        if (z <= 10).any():
            salida.append(None)
            continue
        q = cv2.perspectiveTransform(np.float64(uv).reshape(-1, 1, 2), a_superior).reshape(-1, 2)
        q = np.clip(q, -4000, 4000)
        h = cv2.convexHull(np.float32(q)).reshape(-1, 2)
        salida.append(_crecer(h, crecer) if crecer else h)
    return salida


def _crecer(poligono, px):
    centro = poligono.mean(0)
    d = poligono - centro
    largo = np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
    return poligono + d / largo * px


def leer_camara(mascara, rect, cajas, sombras_camara=None):
    """Opinión de una cámara sobre cada puesto: (fracción con algo encima, parte vista, tapado, piso detrás de motos).

    Sin sombras, la fracción es la de todo el interior. Con sombras, los puestos se recorren del más cercano a la cámara
    al más lejano y, cada vez que uno queda ocupado, lo que tapa su moto se descuenta de los que siguen: de cada puesto
    solo cuenta el piso que no queda detrás de una moto ya encontrada. Si casi todo queda detrás, la cámara no opina
    (tapado)."""
    n = len(cajas)
    x0, y0, x1, y1 = cajas.T
    valida = rect.valida
    area = np.maximum((x1 - x0) * (y1 - y0), 1)
    frac, vistos, tapado = np.zeros(n), np.zeros(n), np.zeros(n, bool)
    detras = np.zeros(valida.shape, np.uint8)
    cam = np.array(rect.vista.ubicacion[:2]) / rect.cm_px
    centros = np.column_stack([(x0 + x1) / 2, (y0 + y1) / 2])
    for i in np.argsort(np.linalg.norm(centros - cam, axis=1)):
        v = valida[y0[i]:y1[i], x0[i]:x1[i]]
        vistos[i] = v.sum() / area[i]
        if v.sum() == 0:
            continue
        libre_de_sombra = v & (detras[y0[i]:y1[i], x0[i]:x1[i]] == 0)
        if sombras_camara is not None and libre_de_sombra.sum() < VISIBLE_MIN * v.sum():
            tapado[i] = True
            continue
        m = mascara[y0[i]:y1[i], x0[i]:x1[i]]
        frac[i] = (m & libre_de_sombra).sum() / max(libre_de_sombra.sum(), 1)
        if sombras_camara is not None and frac[i] >= OCUPADO_MIN and sombras_camara[i] is not None:
            cv2.fillPoly(detras, [np.int32(np.round(sombras_camara[i]))], 1)
    return frac, vistos, tapado, detras > 0


def leer(actual, limpio, rects=None, puestos=None, con_sombras=True, camaras=None):
    """Estado de cada puesto juntando las cámaras. actual y limpio: {cámara: imagen 1280x720}.

    Por perspectiva, una moto tapa en la imagen el piso de los puestos que tiene detrás (lejos de la cámara), y cada
    cámara la "acuesta" hacia un lado distinto. Si alguna cámara ve limpio el puesto, está libre: por eso, entre las que
    opinan, cuenta la que menos marca (el mínimo). Si ninguna opina porque todas lo ven detrás de otra moto, queda sin
    confirmar."""
    rects = rects or rectificadores()
    puestos = puestos or pr.mapa_puestos_reales()
    camaras = camaras or list(rects)
    cajas = interiores(puestos)
    extras, frac, vistos, tapado = {}, {}, {}, {}
    for c in camaras:
        r = rects[c]
        m = algo_encima(r.superior(actual[c]), r.superior(limpio[c]), r.valida)
        frac[c], vistos[c], tapado[c], detras = leer_camara(m, r, cajas, sombras(r, puestos) if con_sombras else None)
        extras[c] = {"mascara": m, "detras": detras}
    F = np.stack([frac[c] for c in camaras])
    V = np.stack([vistos[c] for c in camaras]) >= VE_MIN
    T = np.stack([tapado[c] for c in camaras])
    opina = V & ~T
    n_vistas, n_opinan = V.sum(0), opina.sum(0)
    fusion = np.where(opina, F, np.inf).min(0)
    estados = np.where(n_vistas == 0, "sin_camara",
                       np.where(n_opinan == 0, "sin_confirmar",
                                np.where(fusion >= OCUPADO_MIN, "ocupado",
                                         np.where(fusion <= LIBRE_MAX, "libre", "sin_confirmar"))))
    lectura = []
    for i, p in enumerate(puestos):
        lectura.append({"id": int(p["id"]), "zona": p.get("zona"), "estado": str(estados[i]),
                        "fraccion": None if n_opinan[i] == 0 else round(float(fusion[i]), 3),
                        "vistas": int(n_vistas[i]), "tapado": bool(n_vistas[i] > 0 and n_opinan[i] == 0),
                        "por_camara": {c: (None if not V[j, i] else "tapado" if T[j, i] else round(float(F[j, i]), 3))
                                       for j, c in enumerate(camaras)}})
    return lectura, extras


def conteo(lectura):
    cuenta = {e: 0 for e in COLORES}
    for p in lectura:
        cuenta[p["estado"]] += 1
    cuenta["una_vista"] = sum(1 for p in lectura if p["vistas"] == 1)
    return cuenta


def mapa(fondo_superior, lectura, puestos=None, cm_px=CM_PX, referencia=None, marcar=()):
    """Los puestos pintados por estado sobre una vista desde arriba. Con `referencia` ({id: estado} de otra lectura),
    el puesto en que dicen libre y ocupado al revés lleva borde blanco grueso; también los de `marcar`."""
    puestos = {p["id"]: p for p in (puestos or pr.mapa_puestos_reales())}
    capa = fondo_superior.copy()
    for p in lectura:
        x0, y0, x1, y1 = (np.array(puestos[p["id"]]["rect"]) / cm_px).round().astype(int)
        cv2.rectangle(capa, (x0 + 1, y0 + 1), (x1 - 1, y1 - 1), COLORES[p["estado"]], -1)
    d = cv2.addWeighted(fondo_superior, 0.45, capa, 0.55, 0)
    for p in lectura:
        x0, y0, x1, y1 = (np.array(puestos[p["id"]]["rect"]) / cm_px).round().astype(int)
        distinto = referencia is not None and _decide(referencia.get(p["id"])) and _decide(p["estado"]) \
            and referencia[p["id"]] != p["estado"] or p["id"] in marcar
        cv2.rectangle(d, (x0, y0), (x1, y1), (255, 255, 255) if distinto else (30, 30, 30), 3 if distinto else 1)
        if p["vistas"] == 1 and p["estado"] != "sin_camara":
            cv2.circle(d, ((x0 + x1) // 2, (y0 + y1) // 2), 3, (255, 255, 255), -1)
    return d


def _decide(estado):
    return estado in ("libre", "ocupado")


def mezcla_superior(imagenes, rects):
    """Vista desde arriba de todas las cámaras juntas: el promedio donde la ven varias."""
    suma = np.zeros(rects[next(iter(rects))].tamano[::-1] + (3,), np.float32)
    peso = np.zeros(suma.shape[:2], np.float32)
    for c, r in rects.items():
        s = r.superior(imagenes[c]).astype(np.float32)
        suma += s * r.valida[..., None]
        peso += r.valida
    return np.uint8(suma / np.maximum(peso, 1)[..., None])


# ---------------------------------------------------------------- hojas y uso desde la consola
DETECTOR = RAIZ / "runs" / "puestos" / "reales"         # lecturas de vigilar_reales.py (YOLO + regla), para comparar
SALIDA = RAIZ / "runs" / "clasica"
VIDEOS = RAIZ / "grabacionesReales"
ESTADOS = ("libre", "ocupado", "sin_confirmar", "sin_camara")
NOMBRES = {"libre": "libre", "ocupado": "ocupado", "sin_confirmar": "sin confirmar", "sin_camara": "sin cámara"}


def _fuente(tam):
    from PIL import ImageFont
    for nombre in ("segoeui.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(str(Path("C:/Windows/Fonts") / nombre), tam)
        except OSError:
            pass
    return ImageFont.load_default()


def rotulo(img, texto, alto=44, tam=26):
    """La imagen con una franja arriba y el texto (con tildes: se dibuja con Pillow)."""
    from PIL import Image, ImageDraw
    franja = Image.new("RGB", (img.shape[1], alto), (24, 24, 24))
    ImageDraw.Draw(franja).text((10, (alto - tam) // 2 - 2), texto, font=_fuente(tam), fill=(240, 240, 240))
    return np.vstack([cv2.cvtColor(np.array(franja), cv2.COLOR_RGB2BGR), img])


def leyenda(ancho, alto=40, tam=22):
    from PIL import Image, ImageDraw
    lienzo = Image.new("RGB", (ancho, alto), (24, 24, 24))
    d = ImageDraw.Draw(lienzo)
    f = _fuente(tam)
    x = 10
    for e in ESTADOS:
        b, g, r = COLORES[e]
        d.rectangle([x, 10, x + 22, 30], fill=(r, g, b))
        d.text((x + 30, 6), NOMBRES[e], font=f, fill=(240, 240, 240))
        x += 60 + int(d.textlength(NOMBRES[e], font=f))
    d.ellipse([x, 15, x + 10, 25], fill=(255, 255, 255))
    d.text((x + 18, 6), "una sola cámara", font=f, fill=(240, 240, 240))
    x += 40 + int(d.textlength("una sola cámara", font=f))
    d.rectangle([x, 10, x + 22, 30], outline=(255, 255, 255), width=3)
    d.text((x + 30, 6), "no coincide con el detector", font=f, fill=(240, 240, 240))
    return cv2.cvtColor(np.array(lienzo), cv2.COLOR_RGB2BGR)


def lectura_detector(clip):
    ruta = DETECTOR / f"clip{clip}" / "estado.json"
    if not ruta.exists():
        return None
    import json
    return {p["id"]: p["estado"] for p in json.loads(ruta.read_text(encoding="utf-8"))["puestos"]}


def comparar(lectura, detector):
    """Matriz detector x clásico y cuántos coinciden donde los dos deciden libre u ocupado."""
    matriz = {d: {c: 0 for c in ESTADOS} for d in ESTADOS}
    for p in lectura:
        matriz[detector[p["id"]]][p["estado"]] += 1
    decididos = sum(matriz[a][b] for a in ("libre", "ocupado") for b in ("libre", "ocupado"))
    coinciden = matriz["libre"]["libre"] + matriz["ocupado"]["ocupado"]
    return {"matriz_detector_x_clasico": matriz, "decididos_por_ambos": decididos, "coinciden": coinciden}


def hoja_pasos(actual, extras, lectura, rects, puestos, alto=566):
    """Por cámara: la imagen con los puestos que ve, la vista desde arriba, lo que hay encima y el piso que queda
    detrás de las motos encontradas."""
    filas = []
    for c, r in rects.items():
        img = actual[c].copy()
        for p in puestos:
            x0, y0, x1, y1 = p["rect"]
            uv, z = r.vista._a_imagen(np.array([[x0, y0, 0], [x1, y0, 0], [x1, y1, 0], [x0, y1, 0]], float))
            if (z > 10).all():
                cv2.polylines(img, [np.int32(uv)], True, (0, 255, 255), 1, cv2.LINE_AA)
        sup = r.superior(actual[c])
        sup[~r.valida] //= 3
        con_puestos = dibujar_puestos(sup, puestos)
        encima = sup.copy()
        m = extras[c]["mascara"]
        encima[m] = (0.4 * encima[m] + (0, 0, 153)).astype(np.uint8)
        detras = encima.copy()
        zona = extras[c]["detras"] & r.valida
        detras[zona] = (0.5 * detras[zona] + (128, 64, 0)).astype(np.uint8)
        esc = alto / img.shape[0]
        partes = [rotulo(cv2.resize(img, None, fx=esc, fy=esc, interpolation=cv2.INTER_AREA),
                         f"{c}: imagen de la cámara y los puestos")]
        for im, texto in ((con_puestos, "1. desde arriba"), (encima, "2. algo encima"), (detras, "3. detrás de motos")):
            e = alto / im.shape[0]
            partes.append(rotulo(cv2.resize(im, None, fx=e, fy=e, interpolation=cv2.INTER_AREA), texto, tam=22))
        sep = np.full((partes[0].shape[0], 6, 3), 255, np.uint8)
        filas.append(np.hstack(sum(([p, sep] for p in partes), [])[:-1]))
    return np.vstack([filas[0], np.full((6, filas[0].shape[1], 3), 255, np.uint8), filas[1]])


def hoja_mapas(actual, rects, lecturas, puestos, detector=None):
    """Los mapas desde arriba lado a lado: [(título, lectura), ...] y, si hay, la lectura del detector."""
    base = mezcla_superior(actual, rects)
    partes = []
    for titulo, lectura in lecturas:
        partes.append(rotulo(mapa(base, lectura, puestos, referencia=detector), titulo))
    if detector is not None:
        vistas = {p["id"]: p["vistas"] for p in lecturas[-1][1]}
        ref = [{"id": i, "estado": e, "vistas": vistas.get(i, 2)} for i, e in detector.items()]
        partes.append(rotulo(mapa(base, ref, puestos), "Detector YOLO + regla"))
    sep = np.full((partes[0].shape[0], 8, 3), 255, np.uint8)
    cuerpo = np.hstack(sum(([p, sep] for p in partes), [])[:-1])
    return np.vstack([cuerpo, leyenda(cuerpo.shape[1])])


# ---------------------------------------------------------------- junto con el detector
PESOS_REALES = RAIZ / "runs" / "reales" / "reales_v1" / "weights" / "best.pt"


class Detector:
    """El detector real (YOLO + la regla de puestos_reales) sobre las mismas imágenes que el método sin modelo. Usa sus
    propias vistas: alinear las cámaras con las detecciones no debe mover las del método sin modelo."""

    def __init__(self, pesos=PESOS_REALES):
        from ultralytics import YOLO
        from evaluar_puestos import CONF_GUARDADA, IMGSZ, MAX_DET
        self.modelo = YOLO(str(pesos))
        self.args = dict(imgsz=IMGSZ, conf=CONF_GUARDADA, max_det=MAX_DET, verbose=False)
        self.vistas = list(pr.vistas_reales().values())

    def leer(self, imagenes, seguimiento=None):
        """{id: estado}. Con `seguimiento` (puestos.Seguimiento) filtra en el tiempo como vigilar_reales.py."""
        imgs = [imagenes[v.nombre] for v in self.vistas]
        res = self.modelo.predict(imgs, **self.args)
        det = [np.column_stack([r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy()]) for r in res]
        grises = [cv2.cvtColor(i, cv2.COLOR_BGR2GRAY) for i in imgs]
        prob, luz, vistos = pr.leer_puestos(self.vistas, det, grises)
        est = pr.estados(seguimiento or pu.Seguimiento(), prob, luz, vistos)
        return {p["id"]: str(e) for p, e in zip(self.vistas[0].puestos, est)}


def juntar(lectura, detector):
    """Los dos métodos juntos: el sin modelo solo confirma libres, y el resto lo decide el detector.

    El detector deja sin confirmar un puesto vacío si en alguna cámara la moto vecina se le monta en la caja; el método
    sin modelo mira el piso y le basta con que una cámara lo vea limpio. Al revés no sirve: «algo encima» no distingue
    una moto de lo que se acuesta encima desde la moto de adelante (revisado a ojo el 2026-11-12: de 24 puestos que
    solo él daba ocupados, 5 lo estaban). Si él dice libre y el detector ve una moto, queda sin confirmar."""
    salida = {}
    for p in lectura:
        d = detector[p["id"]]
        if p["estado"] == "libre":
            salida[p["id"]] = "sin_confirmar" if d == "ocupado" else "libre"
        else:
            salida[p["id"]] = d
    return salida


def como_lectura(estados, base):
    """{id: estado} con la forma de una lectura (para dibujarla con `mapa`)."""
    vistas = {p["id"]: p["vistas"] for p in base}
    return [{"id": i, "estado": e, "vistas": vistas.get(i, 2)} for i, e in estados.items()]


def cuenta(estados):
    return {e: sum(1 for v in estados.values() if v == e) for e in ESTADOS}


def leer_videos(clip, limpio, rects, puestos, cada=10.0, detector=None):
    """Lee los dos videos del clip de corrido y aplica el método a un cuadro sano cada `cada` segundos (no la mediana).
    Las dos cámaras se toman a la misma distancia del inicio de su video: unos segundos de desfase no importan con
    motos estacionadas. Con `detector`, también lo corre en los mismos cuadros (filtrado en el tiempo, como
    vigilar_reales.py) y junta los dos."""
    from vigilar_reales import FIN, Grabacion
    grab = {c: Grabacion(VIDEOS / f"{c} ({clip}).mp4", 0.0) for c in rects}
    seguimiento = pu.Seguimiento()
    salida, t = [], 0.0
    while True:
        cuadros = {c: g.cuadro_desde(t, 3.0) for c, g in grab.items()}
        if any(q is FIN for q in cuadros.values()):
            break
        if all(q is not None for q in cuadros.values()):
            imgs = {c: cv2.resize(q, (1280, 720), interpolation=cv2.INTER_AREA) for c, q in cuadros.items()}
            lectura, _ = leer(imgs, limpio, rects, puestos)
            fila = {"t": t, **conteo(lectura)}
            if detector is not None:
                det = detector.leer(imgs, seguimiento)
                fila["detector"] = cuenta(det)
                fila["juntos"] = cuenta(juntar(lectura, det))
            salida.append(fila)
        t += cada
    return salida


def main():
    import argparse
    import json
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--horas", type=int, nargs="+", default=[3, 2], help="clips a leer (1: 07:00, 2: 10:00, 3: 13:00)")
    ap.add_argument("--limpio", type=int, default=1, help="clip del lote limpio (la referencia)")
    ap.add_argument("--salida", type=Path, default=SALIDA)
    ap.add_argument("--video", action="store_true", help="además, leer los videos cuadro a cuadro (sin la mediana)")
    ap.add_argument("--cada", type=float, default=10.0, help="segundos entre lecturas con --video")
    ap.add_argument("--juntar", action="store_true",
                    help="correr también el detector real en las mismas imágenes y juntar los dos métodos (usa la GPU)")
    args = ap.parse_args()
    yolo = Detector() if args.juntar else None

    rects, puestos = rectificadores(), pr.mapa_puestos_reales()
    limpio = {c: fondo(c, args.limpio) for c in rects}
    resumen = {"limpio": HORAS[args.limpio], "parametros": {
        "cm_px": CM_PX, "umbral_cambio": UMBRAL_CAMBIO, "umbral_raro": UMBRAL_RARO, "ocupado_min": OCUPADO_MIN,
        "libre_max": LIBRE_MAX, "ve_min": VE_MIN, "visible_min": VISIBLE_MIN}, "horas": {}}
    for k in args.horas:
        hora = HORAS[k]
        carpeta = args.salida / hora.replace(":", "")
        carpeta.mkdir(parents=True, exist_ok=True)
        actual = {c: fondo(c, k) for c in rects}
        detector = lectura_detector(k)
        variantes = {}
        for nombre, kw in (("solo_cam1", dict(con_sombras=False, camaras=["cam1"])),
                           ("solo_cam3", dict(con_sombras=False, camaras=["cam3"])),
                           ("dos_camaras", dict(con_sombras=False)), ("dos_camaras_sombras", dict(con_sombras=True))):
            variantes[nombre] = leer(actual, limpio, rects, puestos, **kw)
        lectura, extras = variantes["dos_camaras_sombras"]
        info = {"hora": hora, "limpio": HORAS[args.limpio]}
        for nombre, (lec, _) in variantes.items():
            info[nombre] = {"conteo": conteo(lec), "tapados": sum(p["tapado"] for p in lec)}
            if detector:
                info[nombre].update(comparar(lec, detector))
        if detector:
            info["detector"] = {e: sum(1 for v in detector.values() if v == e) for e in ESTADOS}
        if yolo is not None:
            det = yolo.leer(actual)
            juntos = juntar(lectura, det)
            cambian = sorted(i for i in juntos if juntos[i] != det[i])
            info["juntos"] = {"detector_misma_imagen": cuenta(det), "juntos": cuenta(juntos), "cambian": cambian}
            base = mezcla_superior(actual, rects)
            partes = [rotulo(mapa(base, como_lectura(det, lectura), puestos), "Detector YOLO + regla"),
                      rotulo(mapa(base, lectura, puestos), "Sin modelo (dos cámaras + sombras)"),
                      rotulo(mapa(base, como_lectura(juntos, lectura), puestos, marcar=set(cambian)),
                             "Juntos: el sin modelo confirma libres")]
            sep = np.full((partes[0].shape[0], 8, 3), 255, np.uint8)
            cuerpo = np.hstack(sum(([q, sep] for q in partes), [])[:-1])
            cv2.imwrite(str(carpeta / "juntos.jpg"), np.vstack([cuerpo, leyenda(cuerpo.shape[1])]),
                        [cv2.IMWRITE_JPEG_QUALITY, 90])
            for p in lectura:
                p["detector"], p["juntos"] = det[p["id"]], juntos[p["id"]]
        if args.video:
            info["video"] = leer_videos(k, limpio, rects, puestos, args.cada, yolo)
        resumen["horas"][hora] = info
        (carpeta / "estado.json").write_text(json.dumps({**info, "puestos": lectura}, ensure_ascii=False, indent=1),
                                             encoding="utf-8")
        cv2.imwrite(str(carpeta / "pasos.jpg"), hoja_pasos(actual, extras, lectura, rects, puestos),
                    [cv2.IMWRITE_JPEG_QUALITY, 90])
        cv2.imwrite(str(carpeta / "mapas.jpg"), hoja_mapas(actual, rects, [
            ("Dos cámaras (mínimo)", variantes["dos_camaras"][0]),
            ("Dos cámaras + sombras", lectura)], puestos, detector), [cv2.IMWRITE_JPEG_QUALITY, 90])
        s = info["dos_camaras_sombras"]
        c = s["conteo"]
        texto = (f"{hora}: {c['libre']} libres, {c['ocupado']} ocupados, {c['sin_confirmar']} sin confirmar "
                 f"({s['tapados']} tapados), {c['sin_camara']} sin cámara")
        if detector:
            d = info["detector"]
            texto += (f"; detector: {d['libre']} libres, {d['ocupado']} ocupados, {d['sin_confirmar']} sin confirmar; "
                      f"coinciden {s['coinciden']} de {s['decididos_por_ambos']}")
        print(texto, flush=True)
        if yolo is not None:
            j = info["juntos"]
            print(f"  juntos: {j['juntos']['libre']} libres, {j['juntos']['ocupado']} ocupados, "
                  f"{j['juntos']['sin_confirmar']} sin confirmar (detector en la misma imagen: "
                  f"{j['detector_misma_imagen']['libre']}, {j['detector_misma_imagen']['ocupado']} y "
                  f"{j['detector_misma_imagen']['sin_confirmar']}); cambian {len(j['cambian'])}", flush=True)
        if args.video:
            serie = info["video"]
            print(f"  video: {len(serie)} lecturas, ocupados {min(x['ocupado'] for x in serie)}-"
                  f"{max(x['ocupado'] for x in serie)}, libres {min(x['libre'] for x in serie)}-"
                  f"{max(x['libre'] for x in serie)}", flush=True)
            if yolo is not None:
                for nombre in ("detector", "juntos"):
                    print(f"  video, {nombre}: sin confirmar " + ", ".join(str(x[nombre]["sin_confirmar"]) for x in serie)
                          + "; libres " + ", ".join(str(x[nombre]["libre"]) for x in serie), flush=True)
    (args.salida / "resumen.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
