"""El lote: las lecturas guardadas del sistema de puestos, las dos entradas y la recomendación de puesto."""
import json
import math
from dataclasses import dataclass
from pathlib import Path

DATOS = Path(__file__).resolve().parent / "datos"
HORAS = ("07:01", "10:01", "13:01")

# Entradas: lado del lote (x en m) y tramo del borde que ocupan (de y0 a y1, en m; Norte arriba, y crece hacia el Sur).
ENTRADAS = {
    1: (0.0, 21.54, 23.74),     # lado izquierdo (Oeste), en el pasillo 4, el de la mitad
    2: (26.40, 36.46, 40.62),   # lado derecho (Este), del borde de abajo del pasillo 6 al de arriba del pasillo 7
}
ESTADOS = ("libre", "ocupado", "sin_confirmar", "sin_camara")


@dataclass(frozen=True)
class Lectura:
    hora: str
    resumen: dict       # cuentas del sistema: libres, ocupados, sin_confirmar, libres_estimados, motos, ...
    puestos: list       # un dict por puesto: id, zona, rect [x0, y0, x1, y1] en m, estado
    fuera: list         # motos fuera de puesto: dict x_m, y_m
    lote: tuple         # ancho y largo del lote en m
    escena: dict | None = None  # solo en el simulador: clima, franja, semilla, ronda y la verdad del simulador

    def puesto(self, id_):
        return self.puestos[id_ - 1]


def geometria(carpeta=DATOS):
    """El plano: tamaño del lote y, por puesto, id, zona y rectángulo en m (sale de layout_parqueadero)."""
    return json.loads((Path(carpeta) / "puestos.json").read_text(encoding="utf-8"))


def lectura_vacia(carpeta=DATOS):
    """Un lote sin leer todavía: todos los puestos sin cámara y las cuentas en cero."""
    g = geometria(carpeta)
    resumen = dict(libres=0, ocupados=0, sin_confirmar=0, sin_camara=len(g["puestos"]), libres_estimados=0,
                   motos=0, motos_max=0, motos_fuera_de_puesto=0, vistos=0)
    return Lectura("--:--", resumen, [{**p, "estado": "sin_camara"} for p in g["puestos"]], [], tuple(g["lote"]))


def cargar(carpeta=DATOS):
    """Las tres lecturas guardadas, por hora («07:01», «10:01», «13:01»)."""
    carpeta = Path(carpeta)
    geometria_ = geometria(carpeta)
    lecturas = {}
    for hora in HORAS:
        estado = json.loads((carpeta / "lecturas" / f"{hora.replace(':', '')}.json").read_text(encoding="utf-8"))
        por_id = {p["id"]: p["estado"] for p in estado["puestos"]}
        puestos = [{**p, "estado": por_id[p["id"]]} for p in geometria_["puestos"]]
        resumen = {k: v for k, v in estado.items() if k not in ("puestos", "fuera_de_puesto", "hora")}
        lecturas[hora] = Lectura(hora, resumen, puestos, estado.get("fuera_de_puesto", []), tuple(geometria_["lote"]))
    return lecturas


def nombre_fila(zona):
    """«Doble_3_S» -> «fila doble 3, lado sur»; «Sencillo_N» -> «fila sencilla norte»."""
    partes = zona.split("_")
    lado = {"N": "norte", "S": "sur"}[partes[-1]]
    if partes[0] == "Sencillo":
        return f"fila sencilla {lado}"
    return f"fila doble {partes[1]}, lado {lado}"


def centro(puesto):
    x0, y0, x1, y1 = puesto["rect"]
    return (x0 + x1) / 2, (y0 + y1) / 2


def punto_entrada(entrada, x, y):
    """El punto de la abertura de la entrada más cercano a (x, y)."""
    ex, y0, y1 = ENTRADAS[entrada]
    return ex, min(max(y, y0), y1)


def distancia(entrada, puesto):
    """Metros en línea recta desde la abertura de la entrada hasta el centro del puesto."""
    x, y = centro(puesto)
    ex, ey = punto_entrada(entrada, x, y)
    return math.hypot(x - ex, y - ey)


def recomendar(lectura, entrada):
    """El puesto libre más cercano a la entrada, o None si no hay ninguno libre.

    También dice cuántos puestos que no se pudieron confirmar (sin confirmar o sin cámara) están más cerca."""
    libres = [p for p in lectura.puestos if p["estado"] == "libre"]
    if not libres:
        return None
    mejor = min(libres, key=lambda p: distancia(entrada, p))
    d = distancia(entrada, mejor)
    dudosos = sum(1 for p in lectura.puestos
                  if p["estado"] in ("sin_confirmar", "sin_camara") and distancia(entrada, p) < d)
    return {"id": mejor["id"], "zona": mejor["zona"], "distancia_m": d, "mas_cerca_sin_confirmar": dudosos}


# --- plano ------------------------------------------------------------------------------------------------------
COLORES = {"libre": (70, 190, 90), "ocupado": (215, 60, 60), "sin_confirmar": (240, 190, 0),
           "sin_camara": (190, 190, 190)}
NOMBRE_ESTADO = {"libre": "libre", "ocupado": "ocupado", "sin_confirmar": "sin confirmar", "sin_camara": "sin cámara"}
COLOR_ENTRADA = {1: (11, 110, 103), 2: (196, 80, 31)}
AZUL = (30, 90, 220)
TINTA = (22, 34, 43)
GRIS = (90, 100, 110)
FONDO = (250, 250, 248)


def _fuente(tam, negrita=False):
    from PIL import ImageFont
    try:
        return ImageFont.truetype("segoeuib.ttf" if negrita else "segoeui.ttf", tam)
    except OSError:
        return ImageFont.load_default(tam)


def filas_y_pasillos(puestos):
    """Extensión en y de cada fila (zona) y los pasillos: los huecos de más de 1 m entre filas, de Norte a Sur."""
    filas = {}
    for p in puestos:
        a, b = filas.get(p["zona"], (p["rect"][1], p["rect"][3]))
        filas[p["zona"]] = (min(a, p["rect"][1]), max(b, p["rect"][3]))
    orden = sorted(filas.items(), key=lambda kv: kv[1][0])
    pasillos = [(fin, ini) for (_, (_, fin)), (_, (ini, _)) in zip(orden, orden[1:]) if ini - fin > 1.0]
    return orden, pasillos


MS, MB, MI, MD = 62, 40, 132, 118              # márgenes del plano: arriba (título), abajo (leyenda), izquierda, derecha


def escala(lote_m, alto):
    """Píxeles por metro del plano de ese alto."""
    return (alto - MS - MB) / lote_m[1]


def alto_para_ancho(lote_m, ancho):
    """El alto del plano que ocupa ese ancho en píxeles."""
    return round(MS + MB + lote_m[1] * (ancho - MI - MD) / lote_m[0])


def puesto_en(lectura, x_px, y_px, alto):
    """El id del puesto que está en ese punto del plano dibujado con ese alto, o None."""
    S = escala(lectura.lote, alto)
    x, y = (x_px - MI) / S, (y_px - MS) / S
    holgura = 0.15                                # m: los puestos son angostos y el clic puede caer en la línea
    cerca = [p for p in lectura.puestos
             if p["rect"][0] - holgura <= x <= p["rect"][2] + holgura and p["rect"][1] <= y <= p["rect"][3]]
    return min(cerca, key=lambda p: abs(x - centro(p)[0]))["id"] if cerca else None


def dibujar(lectura, resaltar=(), rutas=(), alto=720):
    """Plano del lote visto desde arriba (Norte arriba) con el estado de cada puesto.

    resaltar: puestos con borde azul; rutas: (entrada, puesto) unidos con una línea desde la entrada."""
    from PIL import Image, ImageDraw
    lx, ly = lectura.lote
    S = escala(lectura.lote, alto)             # píxeles por metro
    ancho = round(MI + lx * S + MD)
    img = Image.new("RGB", (ancho, alto), FONDO)
    d = ImageDraw.Draw(img)

    def px(x, y):
        return MI + x * S, MS + y * S

    orden, pasillos = filas_y_pasillos(lectura.puestos)
    d.rectangle([*px(0, 0), *px(lx, ly)], fill=(236, 238, 236))
    for n, (a, b) in enumerate(pasillos, 1):
        d.rectangle([*px(0, a), *px(lx, b)], fill=(222, 233, 244))
        d.text(px(lx / 2, (a + b) / 2), f"pasillo {n}", fill=(80, 105, 140), font=_fuente(10), anchor="mm")

    # puestos
    con_numero = 0.9 * S >= 16
    for p in lectura.puestos:
        x0, y0, x1, y1 = p["rect"]
        d.rectangle([*px(x0, y0), *px(x1, y1)], fill=COLORES[p["estado"]], outline=(255, 255, 255))
        if con_numero:
            d.text(px((x0 + x1) / 2, (y0 + y1) / 2), str(p["id"]), fill=(40, 40, 40), font=_fuente(8),
                   anchor="mm")

    # motos fuera de puesto
    r = max(3, S * 0.35)
    for m in lectura.fuera:
        cx, cy = px(m["x_m"], m["y_m"])
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=COLORES["ocupado"], outline=TINTA, width=2)

    # nombres de las filas, a la izquierda
    grupos = {}
    for zona, (a, b) in orden:
        base = zona.rsplit("_", 1)[0] if zona.startswith("Doble") else zona
        g = grupos.get(base, (a, b))
        grupos[base] = (min(g[0], a), max(g[1], b))
    for base, (a, b) in grupos.items():
        nombre = {"Sencillo_N": "Sencilla N", "Sencillo_S": "Sencilla S"}.get(base, base.replace("_", " "))
        x, y = px(0, (a + b) / 2)
        d.text((x - 8, y), nombre, fill=(70, 70, 70), font=_fuente(11), anchor="rm")
    d.rectangle([*px(0, 0), *px(lx, ly)], outline=(110, 110, 110), width=2)

    # entradas: hueco en el borde, flecha hacia adentro y nombre
    for e, (ex, y0, y1) in ENTRADAS.items():
        color = COLOR_ENTRADA[e]
        xa, ya = px(ex, y0)
        _, yb = px(ex, y1)
        d.line([xa, ya, xa, yb], fill=FONDO, width=4)
        d.line([xa, ya, xa, yb], fill=color, width=2)
        ym = (ya + yb) / 2
        s = -1 if e == 1 else 1                  # la flecha queda afuera del lote, del lado de la entrada
        largo, medio, punta = 44, 7, 13
        d.polygon([(xa + s * largo, ym - medio), (xa + s * 16, ym - medio), (xa + s * 16, ym - punta),
                   (xa + s * 2, ym), (xa + s * 16, ym + punta), (xa + s * 16, ym + medio),
                   (xa + s * largo, ym + medio)], fill=color)
        tx = xa + s * (largo + 6)
        lado = "izquierda" if e == 1 else "derecha"
        d.text((tx, ym - 2), f"Entrada {e}", fill=color, font=_fuente(14, True), anchor="rs" if e == 1 else "ls")
        d.text((tx, ym + 2), lado, fill=GRIS, font=_fuente(11), anchor="ra" if e == 1 else "la")

    # rutas y puestos resaltados
    for e, n in rutas:
        p = lectura.puesto(n)
        cx, cy = centro(p)
        ex, ey = punto_entrada(e, cx, cy)
        d.line([*px(ex, ey), *px(cx, cy)], fill=AZUL, width=4)
    for n in resaltar:
        x0, y0, x1, y1 = lectura.puesto(n)["rect"]
        a, b = px(x0, y0), px(x1, y1)
        d.rectangle([a[0] - 2, a[1] - 2, b[0] + 2, b[1] + 2], outline=AZUL, width=3)
    if len(resaltar) <= 3:
        for n in resaltar:
            p = lectura.puesto(n)
            x0, y0, x1, y1 = p["rect"]
            # la etiqueta va sobre el pasillo vecino al puesto, para no tapar la otra fila
            abajo = p["zona"] == "Sencillo_N" or (p["zona"].startswith("Doble") and p["zona"].endswith("_S"))
            cx, borde = px((x0 + x1) / 2, y1 if abajo else y0)
            punto, ancla = ((cx, borde + 6), "mt") if abajo else ((cx, borde - 6), "mb")
            caja = d.textbbox(punto, str(n), font=_fuente(13, True), anchor=ancla)
            d.rounded_rectangle([caja[0] - 5, caja[1] - 3, caja[2] + 5, caja[3] + 3], radius=4, fill=AZUL)
            d.text(punto, str(n), fill=(255, 255, 255), font=_fuente(13, True), anchor=ancla)

    # título, norte y leyenda
    res = lectura.resumen
    titulo = f"Lote a las {lectura.hora}"
    if lectura.escena:
        clima = lectura.escena.get("clima", "").replace("_", " ")
        titulo = f"Simulador: lote a las {lectura.hora}, {clima}".rstrip(", ")
    elif lectura.hora == "--:--":
        titulo = "Esperando la primera lectura de las cámaras"
    d.text((MI, 24), titulo, fill=TINTA, font=_fuente(18, True), anchor="ls")
    d.text((MI, 46), f"{res['libres']} libres · {res['ocupados']} ocupados · {res['sin_confirmar']} sin confirmar · "
                     f"{res['motos']} motos", fill=GRIS, font=_fuente(12), anchor="ls")
    nx, ny = ancho - 30, 30
    d.polygon([(nx, ny - 22), (nx - 9, ny + 2), (nx + 9, ny + 2)], fill=TINTA)
    d.text((nx, ny + 4), "N", fill=TINTA, font=_fuente(12, True), anchor="mt")
    x = MI
    for estado in COLORES:
        d.rectangle([x, alto - 26, x + 12, alto - 14], fill=COLORES[estado])
        d.text((x + 17, alto - 20), NOMBRE_ESTADO[estado], fill=GRIS, font=_fuente(11), anchor="lm")
        x += 30 + d.textlength(NOMBRE_ESTADO[estado], font=_fuente(11))
    return img
