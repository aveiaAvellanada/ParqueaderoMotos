"""Entender la pregunta: tokens, palabras de parada, lemas, entidades (puesto, entrada, hora, fila) e intención.

La intención sale de una clasificación por puntajes: cada palabra se lleva a un concepto (sinónimos y formas del
verbo), y cada intención suma los puntos de las reglas que se cumplen. Gana la de más puntos; con menos de
UMBRAL puntos la pregunta queda como «desconocida». Las entidades se buscan antes de quitar las palabras de
parada, porque spaCy cuenta como palabras de parada «dónde», «cuántos» y los números («dos», «diez»).
"""
import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache

from lote import HORAS

UMBRAL = 2
# orden de desempate; llegada y salida van después de puesto y recomendar porque son órdenes, no preguntas
INTENCIONES = ("puesto", "recomendar", "llegada", "salida", "clima", "explicar", "zona", "motos", "cupo", "hora",
               "ayuda")

# --- números ---------------------------------------------------------------------------------------------------
UNIDADES = {"cero": 0, "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6,
            "siete": 7, "ocho": 8, "nueve": 9}
ESPECIALES = {"diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15, "dieciseis": 16,
              "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veintiun": 21, "veintiuno": 21,
              "veintiuna": 21, "veintidos": 22, "veintitres": 23, "veinticuatro": 24, "veinticinco": 25,
              "veintiseis": 26, "veintisiete": 27, "veintiocho": 28, "veintinueve": 29}
DECENAS = {"treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80,
           "noventa": 90}
CENTENAS = {"cien": 100, "ciento": 100, "doscientos": 200, "doscientas": 200, "trescientos": 300,
            "trescientas": 300, "cuatrocientos": 400, "cuatrocientas": 400, "quinientos": 500, "quinientas": 500,
            "seiscientos": 600, "seiscientas": 600, "setecientos": 700, "setecientas": 700, "ochocientos": 800,
            "ochocientas": 800, "novecientos": 900, "novecientas": 900}
# «un», «una», «uno» sueltos solo son número después de estas palabras («a la una», «puesto uno»), no en «una moto»
CONTEXTO_UNO = {"la", "las", "el", "puesto", "numero", "entrada", "puerta", "fila", "doble", "cupo", "espacio",
                "lugar", "sitio"}

# --- palabras que anuncian una entidad ---------------------------------------------------------------------------
ANTES_ENTRADA = {"entrada", "puerta", "acceso", "ingreso"}
ANTES_PUESTO = {"puesto", "puestos", "cupo", "espacio", "lugar", "sitio", "celda", "numero"}
ANTES_FILA = {"fila", "doble", "zona", "bloque", "sector"}
ORDINALES = {"primera": 1, "primer": 1, "primero": 1, "segunda": 2, "segundo": 2, "tercera": 3, "tercer": 3}
LADOS = {"izquierda": 1, "occidente": 1, "oeste": 1, "derecha": 2, "oriente": 2}
PERIODOS = {"manana", "tarde", "noche"}
MINUTOS = {"media": 30, "cuarto": 15}

# --- clima: palabra dicha -> clima del simulador (Scripts/clima.py, CLIMAS) ---------------------------------------
CLIMA_PALABRAS = {
    "despejado": {"despejado", "despejada", "sol", "soleado", "soleada", "seco"},
    "parcialmente_nublado": {"parcialmente"},
    "nublado": {"nublado", "nublada", "nubes", "nube", "nuboso", "gris"},
    "lluvia_ligera": {"llovizna", "lloviznando", "ligera", "poca", "suave"},
    "lluvia_fuerte": {"aguacero", "tormenta", "fuerte", "mucha", "diluvio"},
}
LLUVIA = ("lluv", "llov", "llue")                # lluvia, llueve, lloviendo, llover: sin otra palabra, lluvia fuerte
# lo que convierte una mención del clima en una orden para el simulador: «pon lluvia», «¿y si llueve?», «con niebla»
CAMBIAR_CLIMA = {"pon", "ponle", "ponga", "pongas", "cambia", "cambiale", "cambiar", "cambie", "haz", "hagamos",
                 "simula", "simular", "simulemos", "quiero", "muestrame", "mostrar", "veamos", "ver", "si", "con"}

# --- conceptos: palabras (texto o lema, sin tildes) y comienzos de palabra -----------------------------------------
CONCEPTOS = {
    "PUESTO": ({"puesto", "puestos", "cupo", "cupos", "espacio", "espacios", "lugar", "lugares", "sitio", "sitios",
                "celda", "celdas"}, ()),
    "LIBRE": ({"libre", "libres", "disponible", "disponibles", "vacio", "vacios", "vacia", "vacias", "desocupado",
               "desocupados", "desocupada", "quedar", "queda", "quedan", "sobra", "sobran"}, ()),
    "OCUPADO": ({"ocupado", "ocupados", "ocupada", "ocupadas", "lleno", "llena", "llenos"}, ()),
    "MOTO": ({"moto", "motos", "motocicleta", "motocicletas"}, ()),
    "LOTE": ({"parqueadero", "lote", "estacionamiento"}, ()),
    "PARQUEAR": ({"dejar", "dejo", "poner", "pongo", "meter", "meto", "guardar", "guardo", "ubicar", "ubico",
                  "acomodar", "acomodo"}, ("parque", "estacion", "aparc")),
    "RECOMENDAR": ({"mejor", "cerca", "cercano", "cercana", "conviene", "convenir"},
                   ("recomiend", "recomend", "sugier", "suger", "aconsej")),
    "DONDE": ({"donde", "adonde"}, ()),
    "CUANTO": ({"cuanto", "cuantos", "cuanta", "cuantas"}, ()),
    "HAY": ({"hay", "habia", "habian", "haber"}, ()),
    "FILA": ({"fila", "filas", "zona", "zonas", "sector", "sectores", "bloque", "bloques", "hilera", "hileras"}, ()),
    "MAS": ({"mas", "menos"}, ()),
    "ENTRADA": ({"entrada", "entradas", "puerta", "acceso", "ingreso", "entrar", "entro", "venir", "vengo",
                 "llegar", "llego", "ingresar"}, ()),
    "HORA": ({"hora", "horas"}, ()),
    "VERBO_HORA": ({"estaba", "estaban", "era", "habia", "habian", "cambia", "cambiar", "pon", "mostrar", "ver",
                    "veamos"}, ("muestr",)),
    "COMO": ({"como"}, ()),
    "AYUDA": ({"ayuda", "ayudame", "ayudarme", "ayudar", "opciones", "instrucciones", "sirves", "funciona", "funcionas",
               "preguntar", "preguntarte"}, ()),
    "PUEDES": ({"puedes", "sabes"}, ()),
    "HACER": ({"hacer"}, ()),
    # órdenes para el simulador: una moto que llega a un puesto o que sale de él (pasado o imperativo)
    "YA": ({"ya"}, ()),
    "LLEGA": ({"llega", "llegan", "llego", "llegue", "llegaron", "entra", "entran", "entro", "entraron", "pon",
               "ponga", "ponle", "parquea", "parquee", "parqueaste", "estaciona", "estacione", "deje", "agrega",
               "mete"}, ()),
    "SALE": ({"sale", "salen", "salio", "sali", "salieron", "fue", "fueron", "quita", "quite", "saca", "saque",
              "retira", "retire", "libera", "desocupa", "desocupo", "desocupe"}, ()),
    # el clima de la escena, cómo sabe lo que dice y las motos fuera de su puesto
    "CLIMA": ({"clima", "lluvia", "llueve", "lloviendo", "llover", "llovizna", "lloviznando", "nublado", "nublada",
               "nubes", "despejado", "despejada", "sol", "soleado", "soleada", "aguacero", "tormenta", "diluvio"},
              LLUVIA),
    "EXPLICAR": ({"seguro", "segura", "seguros", "confianza", "confias", "confiable", "confirmar", "confirmas",
                  "confirmaste", "confirmado", "confirmados", "confirmada", "explica", "explicame", "explicar",
                  "detectas", "detecta", "reconoces", "porque", "modelo", "equivocas", "equivocaste", "fallas"}, ()),
    "SABER": ({"sabes", "sabe"}, ()),
    "CAMARA": ({"camara", "camaras"}, ()),
    "FUERA": ({"fuera", "afuera", "mal", "pasillo", "pasillos", "atravesada", "atravesadas", "atravesado",
               "atravesados", "invade", "invaden", "invadiendo"}, ()),
}
NO_PARQUEAR = ("parqueadero", "estacionamiento")

# palabras de relleno que también se dejan oír al reconocedor de voz (ver palabras_conocidas)
RELLENO = set("""y o a al la las el los lo de del en por para con sin si no me mi mis te tu un una unos unas hay ahi
alli aqui que como cual cuantos cuantas donde esta estan estaba estaban estoy es son era hola tal buenos buenas
dias tardes noches gracias favor ahora hoy tiene tienen tengo puedo puede podria podrias quiero quisiera necesito busco
buscar dime decir di dame dar dejo deja dejar dejas voy ir llego entro vengo vienes fila doble dobles sencilla
sencillas norte sur lado lados cerca mejor numero media cuarto punto ese esa este esta eso hay todavia aun alguno
alguna algun ninguno ninguna nada todo todos se""".split())


# las palabras de arriba que se escriben con tilde (el modelo de voz trae también variantes falsas como «lá» o «pór»)
CON_TILDE = set("""dónde adónde cómo qué cuál cuánto cuánta cuántos cuántas está están estás más ahí allí aquí
día días había habían número vacío vacía vacíos vacías aún todavía algún ningún dieciséis veintidós
veintitrés veintiséis veintiún llegó llegué parqueé estacioné dejé salió salí""".split())


def palabras_conocidas():
    """Las palabras que este módulo sabe usar (sin tildes), los comienzos de palabra de sus conceptos y las formas
    con tilde que valen."""
    palabras = set(RELLENO) | PERIODOS | ANTES_ENTRADA | ANTES_PUESTO | ANTES_FILA | CONTEXTO_UNO | CAMBIAR_CLIMA
    for tabla in (UNIDADES, ESPECIALES, DECENAS, CENTENAS, ORDINALES, LADOS):
        palabras |= set(tabla)
    for conjunto in CLIMA_PALABRAS.values():
        palabras |= conjunto
    comienzos = set()
    for conjunto, prefijos in CONCEPTOS.values():
        palabras |= conjunto
        comienzos |= set(prefijos)
    return palabras, tuple(sorted(comienzos)), CON_TILDE

# Reglas de cada intención: (conceptos que deben estar todos, puntos). Los que empiezan con # son entidades.
REGLAS = {
    "cupo": [({"LIBRE"}, 2), ({"PUESTO"}, 1), ({"HAY"}, 1), ({"CUANTO", "PUESTO"}, 1), ({"CUANTO", "LIBRE"}, 1),
             ({"COMO", "LOTE"}, 2), ({"LOTE", "OCUPADO"}, 2)],
    "puesto": [({"#PUESTO"}, 2), ({"#PUESTO", "PUESTO"}, 2), ({"#PUESTO", "LIBRE"}, 1),
               ({"#PUESTO", "OCUPADO"}, 1)],
    "recomendar": [({"PARQUEAR"}, 2), ({"RECOMENDAR"}, 3), ({"DONDE"}, 1), ({"DONDE", "PARQUEAR"}, 2),
                   ({"DONDE", "PUESTO"}, 2), ({"DONDE", "LIBRE"}, 2), ({"ENTRADA"}, 1), ({"#ENTRADA"}, 1)],
    "motos": [({"MOTO"}, 1), ({"MOTO", "CUANTO"}, 2), ({"MOTO", "HAY"}, 1), ({"MOTO", "PUESTO"}, -1),
              ({"OCUPADO"}, 1), ({"OCUPADO", "CUANTO"}, 2)],
    "zona": [({"FILA"}, 3), ({"#FILA"}, 2), ({"FILA", "MAS"}, 1), ({"FILA", "LIBRE"}, 1)],
    "hora": [({"#HORA"}, 2), ({"#HORA", "VERBO_HORA"}, 1), ({"HORA"}, 2), ({"HORA", "MAS"}, 1)],
    "ayuda": [({"AYUDA"}, 3), ({"PUEDES", "HACER"}, 3)],
    "llegada": [({"LLEGA", "#PUESTO"}, 3), ({"LLEGA", "MOTO"}, 2), ({"YA", "PARQUEAR"}, 3), ({"YA", "LLEGA"}, 2)],
    "salida": [({"SALE", "#PUESTO"}, 3), ({"SALE", "MOTO"}, 2), ({"YA", "SALE"}, 2)],
    "clima": [({"CLIMA"}, 3), ({"#CLIMA"}, 1)],
    "explicar": [({"EXPLICAR"}, 3), ({"EXPLICAR", "#PUESTO"}, 2), ({"COMO", "SABER"}, 3), ({"CAMARA"}, 2)],
}
# las motos fuera de su puesto («¿hay motos mal parqueadas?», «¿hay motos en el pasillo?») son de la intención motos
REGLAS["motos"] += [({"FUERA", "MOTO"}, 3), ({"FUERA"}, 1)]


@dataclass
class Consulta:
    texto: str
    tokens: list = field(default_factory=list)       # palabras tal como llegaron (sin signos)
    sin_parada: list = field(default_factory=list)   # sin palabras de parada
    lemas: list = field(default_factory=list)        # lema de cada palabra que quedó
    conceptos: list = field(default_factory=list)    # conceptos y entidades encontrados
    puntajes: dict = field(default_factory=dict)     # puntos de cada intención
    intencion: str = "desconocida"
    puesto: int | None = None
    entrada: int | None = None
    hora: str | None = None          # una de HORAS
    hora_pedida: int | None = None   # la hora que se dijo (0-24)
    minutos: int = 0                 # minutos de esa hora («a las diez y media» -> 30)
    hora_aproximada: bool = False    # True si no hay lectura a esa hora y se tomó la más cercana
    fila: int | None = None
    clima: str | None = None         # clima del simulador que se nombró («lluvia_fuerte», «nublado»...)
    cambiar_clima: bool = False      # True si se pide ver el lote con ese clima («pon lluvia», «¿y si llueve?»)


def sin_tildes(texto):
    texto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


@lru_cache(maxsize=1)
def _nlp():
    import spacy
    return spacy.load("es_core_news_sm")


def _leer_numero(p, i):
    """Lee un número escrito en palabras desde p[i]; devuelve (valor, índice siguiente)."""
    total, j, n = 0, i, len(p)
    if j < n and p[j] in CENTENAS:
        total += CENTENAS[p[j]]
        j += 1
    if j < n and p[j] in DECENAS:
        total += DECENAS[p[j]]
        j += 1
        if j + 1 < n and p[j] == "y" and p[j + 1] in UNIDADES:
            total += UNIDADES[p[j + 1]]
            j += 2
    elif j < n and p[j] in ESPECIALES:
        total += ESPECIALES[p[j]]
        j += 1
    elif j < n and p[j] in UNIDADES:
        total += UNIDADES[p[j]]
        j += 1
    return total, j


def _tramos(p):
    """(inicio, fin, valor) de cada número de la lista de palabras ya sin tildes."""
    tramos, i = [], 0
    while i < len(p):
        if p[i].isdigit():
            tramos.append((i, i + 1, int(p[i])))
            i += 1
            continue
        if p[i] in ("un", "una", "uno") and (i == 0 or p[i - 1] not in CONTEXTO_UNO):
            i += 1
            continue
        valor, j = _leer_numero(p, i)
        if j > i:
            tramos.append((i, j, valor))
            i = j
        else:
            i += 1
    return tramos


def numero_de_palabras(palabras):
    """Los números de una lista de palabras: «ciento veinte» -> [120], «120» -> [120]."""
    return [v for _, _, v in _tramos([sin_tildes(w) for w in palabras])]


def hora_de_lectura(h):
    """Hora dicha (0-24) -> (lectura, aproximada). De 1 a 6 sin «de la mañana» se toma como de la tarde."""
    disponibles = {int(x[:2]): x for x in HORAS}
    if h in disponibles:
        return disponibles[h], False
    cercana = min(disponibles, key=lambda d: abs(d - h))
    return disponibles[cercana], True


def _conceptos(textos, lemas):
    encontrados = set()
    for t, l in zip(textos, lemas):
        for nombre, (palabras, comienzos) in CONCEPTOS.items():
            if t in palabras or l in palabras:
                encontrados.add(nombre)
            elif comienzos and t.startswith(comienzos) and not t.startswith(NO_PARQUEAR):
                encontrados.add(nombre)
    return encontrados


def _periodo(p, j, siguiente):
    """«de la mañana / tarde / noche» justo después de la hora que termina en p[j], aunque antes vengan los minutos
    («a las siete y cuarto de la noche»). siguiente es el tramo de número que sigue, si hay."""
    if j + 1 < len(p) and p[j] == "y":
        if p[j + 1] in MINUTOS:
            j += 2
        elif siguiente is not None and siguiente[0] == j + 1:
            j = siguiente[1]
    tramo = p[j:j + 3]
    return tramo[2] if len(tramo) == 3 and tramo[:2] == ["de", "la"] and tramo[2] in PERIODOS else None


def _entidades(c, p, conceptos):
    """Busca puesto, entrada, hora y fila en las palabras sin tildes p (antes de quitar las de parada)."""
    tramos = _tramos(p)
    usados = set()
    puesto_explicito = puesto_suelto = None
    for k, (i, j, v) in enumerate(tramos):
        if k in usados:
            continue
        antes = p[i - 1] if i else ""
        antes2 = p[i - 2] if i > 1 else ""
        periodo = _periodo(p, j, tramos[k + 1] if k + 1 < len(tramos) else None)
        if antes in ANTES_ENTRADA:
            c.entrada = c.entrada or v
        elif antes in ANTES_PUESTO:
            puesto_explicito = puesto_explicito or v
        elif antes in ANTES_FILA:
            c.fila = c.fila or v
        elif antes in ("la", "las") and antes2 == "por" and "ENTRADA" in conceptos:
            c.entrada = c.entrada or v                      # «vengo por la dos»
        elif (antes in ("la", "las") or periodo) and v <= 24 and c.hora_pedida is None:
            h = v
            if periodo in ("tarde", "noche") and h < 12:
                h += 12
            elif periodo is None and 1 <= h <= 6:
                h += 12                                     # «a la una», «a las dos»: de la tarde
            c.hora_pedida = h
            c.hora, c.hora_aproximada = hora_de_lectura(h)
            # «a las diez y media», «a las diez y cinco»: los minutos no son otro número
            if k + 1 < len(tramos) and j < len(p) and p[j] == "y" and tramos[k + 1][0] == j + 1:
                usados.add(k + 1)
                c.minutos = min(tramos[k + 1][2], 59)
            elif j + 1 < len(p) and p[j] == "y" and p[j + 1] in MINUTOS:
                c.minutos = MINUTOS[p[j + 1]]
        else:
            puesto_suelto = puesto_suelto if puesto_suelto is not None else v
    c.puesto = puesto_explicito if puesto_explicito is not None else puesto_suelto

    # horas escritas con cifras: «13:00», «10:30»
    if c.hora_pedida is None:
        for w in p:
            m = re.fullmatch(r"(\d{1,2}):(\d{2})", w)
            if m and int(m.group(1)) <= 24 and int(m.group(2)) <= 59:
                c.hora_pedida, c.minutos = int(m.group(1)), int(m.group(2))
                c.hora, c.hora_aproximada = hora_de_lectura(c.hora_pedida)
                break
    if c.hora_pedida is None and ("mediodia" in p):
        c.hora_pedida = 12
        c.hora, c.hora_aproximada = hora_de_lectura(12)

    if c.entrada is None and "ENTRADA" in conceptos:
        c.entrada = next((ORDINALES[w] for w in p if w in ORDINALES), None)
    if c.entrada is None:
        c.entrada = next((LADOS[w] for w in p if w in LADOS), None)
    c.clima = clima_nombrado(p)
    c.cambiar_clima = c.clima is not None and any(w in CAMBIAR_CLIMA for w in p)


def clima_nombrado(p):
    """El clima del simulador que nombran las palabras sin tildes p, o None. La lluvia es fuerte salvo que se diga
    llovizna, ligera, poca o suave; «parcialmente» va antes que «nublado»."""
    palabras = set(p)
    if any(w.startswith(LLUVIA) for w in p) or palabras & (CLIMA_PALABRAS["lluvia_ligera"] |
                                                         CLIMA_PALABRAS["lluvia_fuerte"]) & {
            "llovizna", "lloviznando", "aguacero", "tormenta", "diluvio"}:
        return "lluvia_ligera" if palabras & CLIMA_PALABRAS["lluvia_ligera"] else "lluvia_fuerte"
    for nombre in ("parcialmente_nublado", "nublado", "despejado"):
        if palabras & CLIMA_PALABRAS[nombre]:
            return nombre
    return None


def entender(texto):
    c = Consulta(texto=texto)
    doc = _nlp()(texto.strip())
    palabras = [t for t in doc if not t.is_punct and not t.is_space]
    c.tokens = [t.text for t in palabras]
    c.sin_parada = [t.text for t in palabras if not t.is_stop]
    c.lemas = [t.lemma_.lower() for t in palabras if not t.is_stop]

    p = [sin_tildes(t.text) for t in palabras]
    conceptos = _conceptos(p, [sin_tildes(t.lemma_) for t in palabras])
    _entidades(c, p, conceptos)
    for nombre, valor in (("#PUESTO", c.puesto), ("#ENTRADA", c.entrada), ("#HORA", c.hora), ("#FILA", c.fila),
                          ("#CLIMA", c.clima)):
        if valor is not None:
            conceptos.add(nombre)
    c.conceptos = sorted(conceptos)

    c.puntajes = {intencion: sum(puntos for requisito, puntos in REGLAS[intencion] if requisito <= conceptos)
                  for intencion in INTENCIONES}
    mejor = max(INTENCIONES, key=lambda i: c.puntajes[i])   # en empate gana la primera de INTENCIONES
    c.intencion = mejor if c.puntajes[mejor] >= UMBRAL else "desconocida"
    return c
