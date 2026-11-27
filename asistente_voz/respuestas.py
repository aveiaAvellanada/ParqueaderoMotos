"""Armar la respuesta con los datos de la lectura. Nunca inventa cifras: todo sale de la lectura de esa hora."""
from dataclasses import dataclass, field

import lote
from lenguaje import sin_tildes

TOTAL_PUESTOS = 364
HORA_TEXTO = {"07:01": "las 7 de la mañana", "10:01": "las 10 de la mañana", "13:01": "la 1 de la tarde"}
LADO = {1: "por la izquierda", 2: "por la derecha"}
FRASE_ESTADO = {
    "libre": "está libre",
    "ocupado": "está ocupado",
    "sin_confirmar": "no lo pude confirmar",
    "sin_camara": "no lo ve ninguna cámara",
}
# filas del lote: nombre hablado -> comienzo de la zona en los datos
FILAS = [(f"fila doble {k}", f"Doble_{k}_") for k in range(1, 7)] + [
    ("fila sencilla norte", "Sencillo_N"), ("fila sencilla sur", "Sencillo_S")]

AYUDA = ("Puedes preguntarme si hay cupo, cómo está un puesto, por ejemplo el puesto 120, dónde parquear si "
         "entras por la entrada 1 o por la 2, cuántas motos hay, qué fila tiene más espacio, o cómo estaba el lote "
         "a las 7, a las 10 o a la 1.")
NO_ENTENDI = ("No entendí la pregunta. Puedes preguntarme, por ejemplo, si hay cupo, cómo está el puesto 120 o "
              "dónde parquear si entras por la entrada 1.")
NO_ESCUCHE = "No te escuché. Intenta otra vez, un poco más cerca del micrófono."


@dataclass
class Respuesta:
    texto: str
    hora: str                                    # lectura que se muestra
    resaltar: list = field(default_factory=list)  # puestos que se marcan en el plano
    rutas: list = field(default_factory=list)     # (entrada, puesto) que se unen con una línea


def hora_dicha(h):
    """13 -> «la 1 de la tarde», 8 -> «las 8 de la mañana»."""
    if h in (0, 24):
        return "las 12 de la noche"
    if h == 12:
        return "las 12 del día"
    doce = h if h < 12 else h - 12
    articulo = "la" if doce == 1 else "las"
    periodo = "de la mañana" if h < 12 else "de la tarde" if h < 19 else "de la noche"
    return f"{articulo} {doce} {periodo}"


def _plural(n, singular, plural):
    return f"{n} {singular if n == 1 else plural}"


def _resumen(L):
    r = L.resumen
    return (f"hay {r['libres']} puestos libres, {r['ocupados']} ocupados y {r['sin_confirmar']} sin confirmar, "
            f"de los {r['vistos']} que ven las cámaras")


def _cupo(c, L):
    r = L.resumen
    return (f"A {HORA_TEXTO[L.hora]} {_resumen(L)}. Contando la mitad de los que no pude confirmar, calculo unos "
            f"{r['libres_estimados']} libres. Los otros {r['sin_camara']} puestos no los ve ninguna cámara."), []


def _puesto(c, L):
    n = c.puesto
    if not 1 <= n <= TOTAL_PUESTOS:
        return f"El lote tiene puestos del 1 al {TOTAL_PUESTOS}; el {n} no existe.", []
    p = L.puesto(n)
    texto = f"El puesto {n}, en la {lote.nombre_fila(p['zona'])}, {FRASE_ESTADO[p['estado']]}"
    if p["estado"] == "sin_confirmar":
        texto += ": algo lo tapa o la cámara no lo ve bien"
    elif p["estado"] == "sin_camara":
        texto += ", así que no sé cómo está"
    if c.hora:
        texto = f"A {HORA_TEXTO[L.hora]}, e" + texto[1:]
    return texto + ".", [n]


def _recomendar(c, L):
    partes, resaltar, rutas = [], [], []
    entradas = [c.entrada] if c.entrada in (1, 2) else [1, 2]
    if c.entrada not in (None, 1, 2):
        partes.append("El lote tiene dos entradas: la 1, por la izquierda, y la 2, por la derecha.")
    for e in entradas:
        r = lote.recomendar(L, e)
        if r is None:
            partes.append("No hay ningún puesto libre confirmado.")
            break
        donde = ("justo al lado de la entrada" if r["distancia_m"] < 1.5
                 else f"a unos {round(r['distancia_m'])} metros")
        frase = (f"Si entras por la entrada {e}, {LADO[e]}, el puesto libre más cercano es el {r['id']}, en la "
                 f"{lote.nombre_fila(r['zona'])}, {donde}.")
        k = r["mas_cerca_sin_confirmar"]
        if k:
            frase += f" Hay {_plural(k, 'puesto', 'puestos')} más cerca que no pude confirmar."
        partes.append(frase)
        resaltar.append(r["id"])
        rutas.append((e, r["id"]))
    return " ".join(partes), resaltar, rutas


def _motos(c, L):
    r = L.resumen
    fuera = r["motos_fuera_de_puesto"]
    texto = f"A {HORA_TEXTO[L.hora]} cuento {_plural(r['motos'], 'moto', 'motos')}"
    texto += (f": {r['ocupados']} en puestos y {fuera} fuera de puesto." if fuera
              else ", todas en su puesto.")
    if r["sin_confirmar"]:
        texto += (f" Podrían ser hasta {r['motos_max']} si están ocupados los {r['sin_confirmar']} puestos que no "
                  f"pude confirmar.")
    return texto + f" No cuento los {r['sin_camara']} puestos que no ve ninguna cámara.", []


def _de_fila(L, comienzo, estado):
    return [p["id"] for p in L.puestos if p["zona"].startswith(comienzo) and p["estado"] == estado]


def _zona(c, L):
    if c.fila is not None:
        if not 1 <= c.fila <= 6:
            return "Las filas dobles van de la 1 a la 6; además están las filas sencillas norte y sur.", []
        comienzo = f"Doble_{c.fila}_"
        vistos = [p for p in L.puestos if p["zona"].startswith(comienzo) and p["estado"] != "sin_camara"]
        if not vistos:
            return f"Las cámaras no ven la fila doble {c.fila}, así que no sé cuántos libres tiene.", []
        norte = len(_de_fila(L, comienzo + "N", "libre"))
        sur = len(_de_fila(L, comienzo + "S", "libre"))
        dudosos = len(_de_fila(L, comienzo, "sin_confirmar"))
        texto = (f"A {HORA_TEXTO[L.hora]}, en la fila doble {c.fila} hay "
                 f"{_plural(norte + sur, 'puesto libre', 'puestos libres')}: {norte} del lado norte y {sur} del "
                 f"lado sur")
        texto += f", y {dudosos} sin confirmar." if dudosos else "."
        return texto, _de_fila(L, comienzo, "libre")
    orden = sorted(FILAS, key=lambda f: -len(_de_fila(L, f[1], "libre")))
    (nombre1, zona1), (nombre2, zona2) = orden[:2]
    n1, n2 = len(_de_fila(L, zona1, "libre")), len(_de_fila(L, zona2, "libre"))
    if n1 == 0:
        return "No hay ninguna fila con puestos libres confirmados.", []
    texto = f"A {HORA_TEXTO[L.hora]}, la fila con más puestos libres es la {nombre1}, con {n1}."
    if n2:
        texto += f" Le sigue la {nombre2}, con {n2}."
    return texto, _de_fila(L, zona1, "libre")


def _comparar_horas(c, lecturas):
    """«¿A qué hora hay más motos?» o «… más libres?»: compara las lecturas guardadas."""
    campo, cosa = ("libres", "puestos libres") if {"LIBRE", "PUESTO"} & set(c.conceptos) else ("motos", "motos")
    menos = "menos" in (sin_tildes(t) for t in c.tokens)
    valores = {h: lecturas[h].resumen[campo] for h in lecturas}
    elegida = (min if menos else max)(valores, key=valores.get)
    lista = ", ".join(f"a {HORA_TEXTO[h]}, {v}" for h, v in valores.items())
    texto = (f"Tengo {len(valores)} lecturas del lote. {cosa.capitalize()}: {lista}. La de "
             f"{'menos' if menos else 'más'} {cosa} es la de {HORA_TEXTO[elegida]}; te la muestro.")
    return texto, elegida


def responder(c, lecturas, hora_activa):
    if hora_activa not in lecturas:
        hora_activa = list(lecturas)[-1]
    if not c.texto.strip():
        return Respuesta(NO_ESCUCHE, hora_activa)
    if c.intencion == "ayuda":
        return Respuesta(AYUDA, hora_activa)
    if c.intencion == "desconocida":
        return Respuesta(NO_ENTENDI, hora_activa)
    if c.intencion == "hora" and c.hora is None:
        texto, hora = _comparar_horas(c, lecturas)
        return Respuesta(texto, hora)

    hora = c.hora if c.hora in lecturas else hora_activa
    L = lecturas[hora]
    prefijo = ""
    if c.hora_aproximada:
        prefijo = (f"No tengo lectura a {hora_dicha(c.hora_pedida)}; uso la más cercana, la de "
                   f"{HORA_TEXTO[hora]}. ")
    rutas = []
    if c.intencion == "hora":
        r = L.resumen
        texto = (f"Te muestro el lote a {HORA_TEXTO[hora]}: {_resumen(L)}. Cuento "
                 f"{_plural(r['motos'], 'moto', 'motos')}.")
        resaltar = []
    elif c.intencion == "recomendar":
        texto, resaltar, rutas = _recomendar(c, L)
    else:
        texto, resaltar = {"cupo": _cupo, "puesto": _puesto, "motos": _motos, "zona": _zona}[c.intencion](c, L)
    return Respuesta(prefijo + texto, hora, resaltar, rutas)
