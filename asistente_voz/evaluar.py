"""Evaluación del entendimiento con frases nuevas, que no están en las pruebas ni se usaron para escribir las reglas.

Cada frase se evalúa dos veces:
  1. escrita: el texto va directo a lenguaje.entender;
  2. dicha: la voz de Windows (SAPI) la lee a un archivo de audio de 16 kHz, Vosk la convierte en texto con el
     vocabulario limitado del asistente y ese texto va a lenguaje.entender.

La voz de Windows es más clara que una persona en un parqueadero: la parte dicha mide la cadena completa en
condiciones buenas, no el desempeño con gente real. Uso:

    .venv\\Scripts\\python.exe evaluar.py          (deja el resultado en evaluacion.json)
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import lenguaje
import voz

AQUI = Path(__file__).resolve().parent
SALIDA = AQUI / "evaluacion.json"

# (frase, intención esperada). Escritas el 2026-11-30, después de fijar las reglas, y no se cambiaron al ver el
# resultado.
FRASES = [
    ("¿Todavía queda algún espacio libre?", "cupo"),
    ("¿Está lleno el parqueadero?", "cupo"),
    ("Necesito saber si hay lugar", "cupo"),
    ("¿Cuántos cupos quedan?", "cupo"),
    ("¿El ciento cincuenta y siete está ocupado?", "puesto"),
    ("¿Me dices cómo está el puesto doscientos tres?", "puesto"),
    ("¿El trescientos doce está libre?", "puesto"),
    ("Voy entrando por la puerta uno, ¿dónde me ubico?", "recomendar"),
    ("¿Cuál puesto me recomiendas?", "recomendar"),
    ("¿Dónde hay espacio cerca de la entrada dos?", "recomendar"),
    ("¿En qué lugar dejo la moto?", "recomendar"),
    ("¿Cuántas motos hay en este momento?", "motos"),
    ("¿Cuántas motocicletas hay parqueadas?", "motos"),
    ("¿Hay alguna moto atravesada en el pasillo?", "motos"),
    ("¿Qué zona está más vacía?", "zona"),
    ("¿Cuántos libres tiene la fila doble cuatro?", "zona"),
    ("¿Cuál es el sector con más cupos?", "zona"),
    ("¿Cómo estaba el lote a las siete de la mañana?", "hora"),
    ("Muéstrame cómo estaba a mediodía", "hora"),
    ("¿A qué hora había menos motos?", "hora"),
    ("¿Qué cosas te puedo preguntar?", "ayuda"),
    ("Dame las instrucciones", "ayuda"),
    ("Ya dejé la moto en el ciento veinte", "llegada"),
    ("Acaba de llegar una moto al puesto noventa", "llegada"),
    ("Ya estacioné", "llegada"),
    ("Se acaba de ir la moto del doscientos", "salida"),
    ("Saca la moto del puesto ciento veinte", "salida"),
    ("Ya me fui del trescientos doce", "salida"),
    ("¿Está despejado?", "clima"),
    ("¿Cómo se ve el lote con aguacero?", "clima"),
    ("Simula una tormenta", "clima"),
    ("¿Cómo sabes cuáles están libres?", "explicar"),
    ("¿Qué tan confiable es lo que dices?", "explicar"),
    ("¿Cuántas cámaras miran el lote?", "explicar"),
    ("Explícame cómo funciona el sistema", "explicar"),
    ("¿Qué hora es?", "desconocida"),
    ("Buenos días", "desconocida"),
    ("¿Quién ganó el partido?", "desconocida"),
    ("Pon música", "desconocida"),
    ("Gracias", "desconocida"),
]


def normal(texto):
    """Sin tildes, sin signos y en minúsculas, para comparar lo dicho con lo reconocido."""
    return " ".join("".join(c if c.isalnum() or c.isspace() else " " for c in lenguaje.sin_tildes(texto)).split())


def dicho(texto):
    """PCM de 16 kHz, 16 bits y mono con la frase leída por la voz en español de Windows."""
    import tempfile
    import wave

    import comtypes.client
    hablante = comtypes.client.CreateObject("SAPI.SpVoice")
    for i in range(hablante.GetVoices().Count):
        v = hablante.GetVoices().Item(i)
        if any(int(x, 16) & 0x3FF == 0x0A for x in v.GetAttribute("Language").split(";") if x):
            hablante.Voice = v
            break
    formato = comtypes.client.CreateObject("SAPI.SpAudioFormat")
    formato.Type = 18                                   # SAFT16kHz16BitMono
    archivo = comtypes.client.CreateObject("SAPI.SpFileStream")
    archivo.Format = formato
    ruta = Path(tempfile.mkdtemp()) / "frase.wav"
    archivo.Open(str(ruta), 3)
    hablante.AudioOutputStream = archivo
    hablante.Speak(texto)
    archivo.Close()
    with wave.open(str(ruta)) as w:
        return w.readframes(w.getnframes())


def main():
    oyente = voz.Oyente()
    filas = []
    for frase, esperada in FRASES:
        escrita = lenguaje.entender(frase)
        reconocido = oyente.transcribir(dicho(frase), voz.TASA)
        hablada = lenguaje.entender(reconocido)
        filas.append(dict(frase=frase, esperada=esperada, escrita=escrita.intencion, reconocido=reconocido,
                          igual=normal(reconocido) == normal(frase), hablada=hablada.intencion))
    n = len(filas)
    por_intencion = defaultdict(lambda: Counter())
    for f in filas:
        c = por_intencion[f["esperada"]]
        c["frases"] += 1
        c["escrita"] += f["escrita"] == f["esperada"]
        c["hablada"] += f["hablada"] == f["esperada"]
    resumen = dict(
        frases=n,
        acierto_escrita=sum(f["escrita"] == f["esperada"] for f in filas),
        acierto_hablada=sum(f["hablada"] == f["esperada"] for f in filas),
        transcripcion_exacta=sum(f["igual"] for f in filas),
        por_intencion={k: dict(v) for k, v in por_intencion.items()},
    )
    SALIDA.write_text(json.dumps(dict(resumen=resumen, frases=filas), ensure_ascii=False, indent=1),
                      encoding="utf-8")
    for f in filas:
        marca = ("sí" if f["escrita"] == f["esperada"] else "no") + "/" + ("sí" if f["hablada"] == f["esperada"] else "no")
        print(f"{marca} {f['esperada']:11s} escrita={f['escrita']:11s} hablada={f['hablada']:11s} "
              f"«{f['reconocido']}»")
    print(f"\nEscritas: {resumen['acierto_escrita']} de {n}. Dichas: {resumen['acierto_hablada']} de {n}. "
          f"Transcripción exacta: {resumen['transcripcion_exacta']} de {n}.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
