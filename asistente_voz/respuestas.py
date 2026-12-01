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
         "entras por la entrada 1 o por la 2, cuántas motos hay y si hay alguna mal parqueada, qué fila tiene más "
         "espacio, cómo estaba el lote a las 7, a las 10 o a la 1, o qué tan seguro estoy de lo que digo.")
NO_ENTENDI = ("No entendí la pregunta. Puedes preguntarme, por ejemplo, si hay cupo, cómo está el puesto 120 o "
              "dónde parquear si entras por la entrada 1.")
NO_ESCUCHE = "No te escuché. Intenta otra vez, un poco más cerca del micrófono."
SOLO_SIMULADOR = ("Eso solo lo puedo hacer con el simulador abierto. Aquí tengo las lecturas guardadas de las cámaras "
                  "reales: puedes preguntarme si hay cupo o dónde parquear.")
AYUDA_SIMULADOR = ("Puedes preguntarme si hay cupo, cómo está un puesto, dónde parquear si entras por la entrada 1 o "
                   "por la 2, cuántas motos hay o qué fila tiene más espacio. Cuando parquees, dime «ya parqueé» y "
                   "pongo la moto en el simulador; también puedes decir «llegó una moto al 120» o «se fue la moto "
                   "del 120». Si me pides otra hora u otro clima, por ejemplo «¿y a las 7 de la noche?» o «pon "
                   "lluvia», cambio la escena y vuelvo a mirar. También te explico cómo sé lo que digo.")
# el clima de la escena dicho en una frase; las familias sirven para contestar «¿está lloviendo?» con sí o no
CLIMA_DICHO = {"despejado": "el cielo está despejado", "parcialmente_nublado": "está parcialmente nublado",
               "nublado": "está nublado", "lluvia_ligera": "está lloviendo suave",
               "lluvia_fuerte": "está lloviendo fuerte"}
FAMILIA_CLIMA = {"despejado": "sol", "parcialmente_nublado": "nubes", "nublado": "nubes", "lluvia_ligera": "lluvia",
                 "lluvia_fuerte": "lluvia"}
ACIERTO_LIBRE = 98      # % de aciertos cuando dice libre, en las 100 escenas de prueba del simulador (A y C)
SIN_CAMARA_FILAS = "la fila sencilla norte, la doble 1 y parte de la doble 2"


@dataclass
class Respuesta:
    texto: str
    hora: str                                    # lectura que se muestra
    resaltar: list = field(default_factory=list)  # puestos que se marcan en el plano
    rutas: list = field(default_factory=list)     # (entrada, puesto) que se unen con una línea


def _partes_hora(h):
    if h in (0, 24):
        return "las", 12, "de la noche"
    if h == 12:
        return "las", 12, "del día"
    doce = h if h < 12 else h - 12
    periodo = "de la mañana" if h < 12 else "de la tarde" if h < 19 else "de la noche"
    return ("la" if doce == 1 else "las"), doce, periodo


def hora_dicha(h, minutos=0):
    """13 -> «la 1 de la tarde», 8 -> «las 8 de la mañana», (19, 30) -> «las 7 y media de la noche»."""
    articulo, doce, periodo = _partes_hora(h)
    resto = {0: "", 15: " y cuarto", 30: " y media"}.get(minutos, f" y {minutos}")
    return f"{articulo} {doce}{resto} {periodo}"


def hora_texto(hhmm):
    """La hora de una lectura dicha en palabras: «13:01» -> «la 1 de la tarde», «19:42» -> «las 7 y 42 de la noche».
    Las tres lecturas reales se rotularon a las HH:01 y se dicen en punto."""
    if hhmm in HORA_TEXTO:
        return HORA_TEXTO[hhmm]
    try:
        h, m = (int(x) for x in hhmm.split(":"))
    except ValueError:
        return hhmm
    return hora_dicha(h, m)


def _plural(n, singular, plural):
    return f"{n} {singular if n == 1 else plural}"


def _resumen(L):
    r = L.resumen
    return (f"hay {r['libres']} puestos libres, {r['ocupados']} ocupados y {r['sin_confirmar']} sin confirmar, "
            f"de los {r['vistos']} que ven las cámaras")


def _cupo(c, L):
    r = L.resumen
    return (f"A {hora_texto(L.hora)} {_resumen(L)}. Contando la mitad de los que no pude confirmar, calculo unos "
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
        texto = f"A {hora_texto(L.hora)}, e" + texto[1:]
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
    if "FUERA" in c.conceptos:
        texto = (f"A {hora_texto(L.hora)} veo {_plural(fuera, 'moto', 'motos')} fuera de puesto, en los pasillos o "
                 f"atravesadas; están marcadas en el plano." if fuera
                 else f"A {hora_texto(L.hora)} no veo motos fuera de puesto.")
        return texto + (" Ojo: son las más difíciles de ver. En las pruebas encuentro menos de la mitad, pero las "
                        "que digo casi siempre están."), []
    texto = f"A {hora_texto(L.hora)} cuento {_plural(r['motos'], 'moto', 'motos')}"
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
        texto = (f"A {hora_texto(L.hora)}, en la fila doble {c.fila} hay "
                 f"{_plural(norte + sur, 'puesto libre', 'puestos libres')}: {norte} del lado norte y {sur} del "
                 f"lado sur")
        texto += f", y {dudosos} sin confirmar." if dudosos else "."
        return texto, _de_fila(L, comienzo, "libre")
    orden = sorted(FILAS, key=lambda f: -len(_de_fila(L, f[1], "libre")))
    (nombre1, zona1), (nombre2, zona2) = orden[:2]
    n1, n2 = len(_de_fila(L, zona1, "libre")), len(_de_fila(L, zona2, "libre"))
    if n1 == 0:
        return "No hay ninguna fila con puestos libres confirmados.", []
    texto = f"A {hora_texto(L.hora)}, la fila con más puestos libres es la {nombre1}, con {n1}."
    if n2:
        texto += f" Le sigue la {nombre2}, con {n2}."
    return texto, _de_fila(L, zona1, "libre")


def _clima(c, L, simulador):
    if not simulador or not L.escena:
        texto = ("Las lecturas que tengo son de las grabaciones reales del 9 de noviembre de 2026, a las 7, a las 10 "
                 "y a la 1: un día con sol y sin lluvia.")
        if c.clima:
            texto += " Para ver el lote con otro clima hay que abrir el simulador."
        return texto, []
    actual = L.escena["clima"]
    texto = f"A {hora_texto(L.hora)}, en la escena del simulador {CLIMA_DICHO.get(actual, actual)}."
    if c.clima and not c.cambiar_clima:          # «¿está lloviendo?»: sí o no
        texto = ("Sí. " if FAMILIA_CLIMA.get(c.clima) == FAMILIA_CLIMA.get(actual) else "No. ") + texto
    texto += f" Con este clima las cámaras ven {L.resumen['libres']} libres, {L.resumen['ocupados']} ocupados y " \
             f"{L.resumen['sin_confirmar']} sin confirmar."
    if actual.startswith("lluvia"):
        texto += (" Con lluvia la imagen pierde contraste y caen gotas en el lente, por eso dejo más puestos sin "
                  "confirmar.")
    return texto, []


def _explicar(c, L, simulador):
    camaras = ("las cámaras A y C del simulador, puestas donde están las cámaras 1 y 3 del lote real" if simulador
               else "las cámaras 1 y 3 del lote")
    r = L.resumen
    if c.puesto is not None and 1 <= c.puesto <= TOTAL_PUESTOS:
        p = L.puesto(c.puesto)
        porque = {
            "libre": "una cámara ve el piso de ese puesto vacío y con luz, y ninguna ve una moto ahí",
            "ocupado": "al menos una cámara ve una moto dentro de ese puesto",
            "sin_confirmar": ("algo lo tapa o hay poca luz, y ninguna cámara lo ve con claridad; prefiero no "
                              "ofrecerlo antes que equivocarme"),
            "sin_camara": "ninguna cámara lo alcanza a ver",
        }[p["estado"]]
        return (f"El puesto {c.puesto} {FRASE_ESTADO[p['estado']]} porque {porque}. Lo miro con {camaras}: un "
                f"detector YOLO busca las motos en cada imagen y el puesto se proyecta sobre ella con la calibración "
                f"de la cámara."), [c.puesto]
    texto = (f"Miro el lote con {camaras}. En cada imagen un detector YOLO busca las motos, y cada puesto del plano "
             f"se proyecta sobre la imagen con la calibración de la cámara. Si una moto cae en el puesto, está "
             f"ocupado; si se ve el piso vacío y con luz, está libre; si algo lo tapa o hay poca luz, queda sin "
             f"confirmar y no lo ofrezco. A {hora_texto(L.hora)} quedaron {r['sin_confirmar']} sin confirmar, y "
             f"los {r['sin_camara']} puestos de {SIN_CAMARA_FILAS} no los ve ninguna cámara.")
    if simulador:
        texto += f" En las pruebas del simulador, cuando digo que un puesto está libre acierto el {ACIERTO_LIBRE} %."
    else:
        texto += (f" En el lote real nadie ha contado los puestos a mano para medir mi acierto; en las pruebas del "
                  f"simulador, cuando digo libre, acierto el {ACIERTO_LIBRE} %.")
    return texto, []


def _comparar_horas(c, lecturas):
    """«¿A qué hora hay más motos?» o «… más libres?»: compara las lecturas guardadas."""
    campo, cosa = ("libres", "puestos libres") if {"LIBRE", "PUESTO"} & set(c.conceptos) else ("motos", "motos")
    menos = "menos" in (sin_tildes(t) for t in c.tokens)
    valores = {h: lecturas[h].resumen[campo] for h in lecturas}
    elegida = (min if menos else max)(valores, key=valores.get)
    lista = ", ".join(f"a {hora_texto(h)}, {v}" for h, v in valores.items())
    texto = (f"Tengo {len(valores)} lecturas del lote. {cosa.capitalize()}: {lista}. La de "
             f"{'menos' if menos else 'más'} {cosa} es la de {hora_texto(elegida)}; te la muestro.")
    return texto, elegida


def responder(c, lecturas, hora_activa, simulador=False):
    """La respuesta a la consulta c con las lecturas {hora: Lectura}.

    Con simulador=True hay una sola lectura, la de la escena de ahora: si se pidió otra hora, quien llama ya cambió
    la escena a esa hora y volvió a leer antes de llamar. Las órdenes (llegada, salida) las atiende quien llama."""
    if hora_activa not in lecturas:
        hora_activa = list(lecturas)[-1]
    if not c.texto.strip():
        return Respuesta(NO_ESCUCHE, hora_activa)
    if c.intencion == "ayuda":
        return Respuesta(AYUDA_SIMULADOR if simulador else AYUDA, hora_activa)
    if c.intencion == "desconocida":
        return Respuesta(NO_ENTENDI, hora_activa)
    if c.intencion in ("llegada", "salida"):
        return Respuesta(SOLO_SIMULADOR, hora_activa)
    if c.intencion == "hora" and c.hora_pedida is None:
        if simulador:
            return Respuesta(f"En el simulador miro el lote de ahora, a {hora_texto(hora_activa)}. Si quieres ver "
                             "otra hora, pídemela; por ejemplo: ¿cómo está el lote a las 7 de la noche?", hora_activa)
        texto, hora = _comparar_horas(c, lecturas)
        return Respuesta(texto, hora)

    hora = hora_activa if simulador else c.hora if c.hora in lecturas else hora_activa
    L = lecturas[hora]
    prefijo = ""
    if c.hora_aproximada and not simulador:
        prefijo = (f"No tengo lectura a {hora_dicha(c.hora_pedida)}; uso la más cercana, la de "
                   f"{hora_texto(hora)}. ")
    rutas = []
    if c.intencion == "hora":
        r = L.resumen
        texto = (f"Te muestro el lote a {hora_texto(hora)}: {_resumen(L)}. Cuento "
                 f"{_plural(r['motos'], 'moto', 'motos')}.")
        resaltar = []
    elif c.intencion == "recomendar":
        texto, resaltar, rutas = _recomendar(c, L)
    elif c.intencion in ("clima", "explicar"):
        texto, resaltar = (_clima if c.intencion == "clima" else _explicar)(c, L, simulador)
    else:
        texto, resaltar = {"cupo": _cupo, "puesto": _puesto, "motos": _motos, "zona": _zona}[c.intencion](c, L)
    return Respuesta(prefijo + texto, hora, resaltar, rutas)


# --- el simulador: una moto que llega o sale ---------------------------------------------------------------------
def no_se_puede(orden, n, verdad):
    """Por qué no se puede poner («llegada») o quitar («salida») la moto del puesto n, o None si se puede.
    verdad es lo que hay en el simulador: «ocupado», «invadido» o «libre»."""
    if n is None:
        ejemplo = "ya parqueé en el 157" if orden == "llegada" else "se fue la moto del 120"
        return f"Dime en qué puesto; por ejemplo: «{ejemplo}»."
    if not 1 <= n <= TOTAL_PUESTOS:
        return f"El lote tiene puestos del 1 al {TOTAL_PUESTOS}; el {n} no existe."
    if orden == "llegada" and verdad == "ocupado":
        return f"En el simulador el puesto {n} ya tiene una moto. Elige otro."
    if orden == "llegada" and verdad == "invadido":
        return f"En el simulador no cabe otra moto en el puesto {n}: una moto vecina lo invade. Elige otro."
    if orden == "salida" and verdad != "ocupado":
        return f"En el simulador el puesto {n} no tiene moto."
    return None


def _quedan(L):
    return f"Quedan {_plural(L.resumen['libres'], 'puesto libre confirmado', 'puestos libres confirmados')}"


def tras_llegada(n, L):
    """Lo que leyeron las cámaras después de que una moto entró al puesto n."""
    p = L.puesto(n)
    inicio = f"La moto entró al puesto {n}, en la {lote.nombre_fila(p['zona'])}."
    medio = {
        "ocupado": " Las cámaras ya lo ven ocupado, así que no se lo ofreceré a nadie más.",
        "sin_confirmar": (" Las cámaras ven algo ahí, pero no lo pueden confirmar; como no está libre confirmado, "
                          "no se lo ofreceré a nadie."),
        "libre": " Pero las cámaras todavía lo ven libre: ahí se equivocó el modelo.",
        "sin_camara": " Ninguna cámara ve ese puesto, así que el sistema no se entera de que se ocupó.",
    }[p["estado"]]
    return f"{inicio}{medio} {_quedan(L)}."


def tras_salida(n, L):
    """Lo que leyeron las cámaras después de que salió la moto del puesto n."""
    medio = {
        "libre": " Las cámaras ya lo ven libre, así que se lo puedo ofrecer al siguiente.",
        "sin_confirmar": " Las cámaras todavía no lo pueden confirmar, así que no lo ofreceré hasta verlo libre.",
        "ocupado": " Pero las cámaras todavía lo ven ocupado: ahí se equivocó el modelo.",
        "sin_camara": " Ninguna cámara ve ese puesto, así que el sistema no se entera de que se desocupó.",
    }[L.puesto(n)["estado"]]
    return f"La moto salió del puesto {n}.{medio} {_quedan(L)}."


def nota_verdad(L):
    """Comparación con la verdad del simulador, para mostrar aparte (no se dice en voz alta)."""
    if not L.escena:
        return ""
    v, c = L.escena.get("verdad", {}), L.escena.get("conteo", {})
    texto = f"Verdad del simulador: {v.get('libres', '?')} libres, {v.get('ocupados', '?')} ocupados"
    if v.get("invadidos"):
        texto += f", {v['invadidos']} invadidos"
    texto += f" y {v.get('fuera_de_puesto', 0)} motos fuera de puesto, en los puestos que ven las cámaras."
    if c:
        texto += (f" El modelo, en esos {c.get('vistos', 0)} puestos: {c.get('aciertos', 0)} aciertos, "
                  f"{c.get('fallas', 0)} fallas y {c.get('dudas', 0)} sin confirmar.")
    fallas = [p["id"] for p in L.puestos if p.get("calificacion") == "falla"]
    if fallas:
        texto += " Fallas en los puestos " + ", ".join(map(str, fallas[:12])) + ("…" if len(fallas) > 12 else ".")
    return texto
