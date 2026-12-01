"""Voz: escuchar del micrófono con Vosk (sin internet) y hablar con la voz de Windows (SAPI)."""
import json
import queue
import struct
from pathlib import Path

MODELO = Path(__file__).resolve().parent / "modelos" / "vosk-model-small-es-0.42"
TASA = 16000            # Vosk trabaja a 16 kHz; si el micrófono no la acepta se usa la suya y Vosk la convierte
MAGIA_TABLA = 2125658996  # comienzo de una tabla de símbolos de OpenFst


class SinMicrofono(Exception):
    """No hay micrófono que funcione (o falta el modelo de voz): se puede seguir preguntando por escrito."""


def palabras_del_modelo(carpeta=MODELO):
    """Las ~100 000 palabras que conoce el modelo de Vosk, leídas de la tabla de símbolos de graph/Gr.fst."""
    datos = (Path(carpeta) / "graph" / "Gr.fst").read_bytes()
    i = datos.find(struct.pack("<i", MAGIA_TABLA))
    if i < 0:
        return []
    j = i + 4
    largo = struct.unpack_from("<i", datos, j)[0]
    j += 4 + largo                                   # nombre de la tabla
    _, cuantas = struct.unpack_from("<qq", datos, j)
    j += 16
    palabras = []
    for _ in range(cuantas):
        largo = struct.unpack_from("<i", datos, j)[0]
        palabras.append(datos[j + 4:j + 4 + largo].decode("utf-8", "replace"))
        j += 4 + largo + 8                           # palabra y su número
    return palabras


def vocabulario(carpeta=MODELO):
    """Las palabras del modelo que usa el asistente (con las tildes que tenga el modelo) más «[unk]».

    Limitar al reconocedor a estas palabras evita confusiones como «hay cupo» -> «hay chupa»; lo que se diga fuera
    del vocabulario sale como [unk] y la pregunta queda «desconocida»."""
    from lenguaje import palabras_conocidas, sin_tildes
    conocidas, comienzos, con_tilde = palabras_conocidas()

    def vale(w):
        base = sin_tildes(w)
        if base.startswith(comienzos):
            return True                                   # parqueo, estacionar, recomiéndame...
        bien_escrita = w.replace("ñ", "n") == base or w in con_tilde
        return base in conocidas and bien_escrita

    elegidas = sorted({w for w in palabras_del_modelo(carpeta) if w.isalpha() and vale(w)})
    return elegidas + ["[unk]"]


class Oyente:
    """Graba mientras se mantiene el botón y al soltarlo convierte la grabación en texto."""

    def __init__(self, carpeta_modelo=MODELO, limitar_vocabulario=True):
        import vosk
        vosk.SetLogLevel(-2)
        if not (Path(carpeta_modelo) / "graph").is_dir():
            raise SinMicrofono("Falta el modelo de voz en modelos/. Corre Instalar.bat con internet.")
        self.modelo = vosk.Model(str(carpeta_modelo))
        self.gramatica = json.dumps(vocabulario(carpeta_modelo), ensure_ascii=False) if limitar_vocabulario else None
        self._cola = queue.Queue()
        self._flujo = None
        self._tasa = TASA
        self._sesion = 0        # cada escucha continua tiene su número; al detenerla, el hilo viejo termina

    def empezar(self):
        import sounddevice as sd
        self._cola = queue.Queue()
        try:
            try:
                sd.check_input_settings(samplerate=TASA, channels=1, dtype="int16")
                self._tasa = TASA
            except Exception:
                self._tasa = int(sd.query_devices(kind="input")["default_samplerate"])
            self._flujo = sd.RawInputStream(samplerate=self._tasa, blocksize=self._tasa // 4, dtype="int16",
                                            channels=1, callback=self._llega)
            self._flujo.start()
        except Exception as e:
            self._flujo = None
            raise SinMicrofono(f"No encuentro un micrófono que funcione ({e}). Puedes escribir la pregunta.") from e

    def _llega(self, datos, cuadros, tiempo, estado):
        self._cola.put(bytes(datos))

    @property
    def grabando(self):
        return self._flujo is not None

    def terminar(self):
        """Detiene la grabación y devuelve el texto reconocido («» si no se oyó nada)."""
        if self._flujo is None:
            return ""
        self._flujo.stop()
        self._flujo.close()
        self._flujo = None
        trozos = []
        while not self._cola.empty():
            trozos.append(self._cola.get())
        return self.transcribir(b"".join(trozos), self._tasa)

    def _reconocedor(self, tasa):
        import vosk
        if self.gramatica:
            return vosk.KaldiRecognizer(self.modelo, tasa, self.gramatica)
        return vosk.KaldiRecognizer(self.modelo, tasa)

    def transcribir(self, audio, tasa):
        """Audio PCM de 16 bits mono -> texto, sin las palabras que no reconoció."""
        reconocedor = self._reconocedor(tasa)
        partes = []
        paso = tasa // 2 * 2                             # medio segundo de audio (2 bytes por muestra)
        for i in range(0, len(audio), paso):
            if reconocedor.AcceptWaveform(audio[i:i + paso]):
                partes.append(json.loads(reconocedor.Result())["text"])
        partes.append(json.loads(reconocedor.FinalResult())["text"])
        return _limpiar(" ".join(partes))

    # --- conversación continua: sin mantener el botón ------------------------------------------------------------
    def frases(self, trozos, tasa, callado=lambda: False):
        """Recibe trozos de audio PCM y entrega el texto de cada frase en cuanto termina: Vosk marca el final de una
        frase cuando le sigue un silencio. Mientras callado() sea True (el asistente está hablando por los parlantes)
        el audio se descarta y el reconocedor se reinicia, para que el asistente no se oiga a sí mismo."""
        reconocedor = self._reconocedor(tasa)
        for trozo in trozos:
            if callado():
                reconocedor.Reset()
                continue
            if reconocedor.AcceptWaveform(trozo):
                texto = _limpiar(json.loads(reconocedor.Result())["text"])
                if texto:
                    yield texto
        texto = _limpiar(json.loads(reconocedor.FinalResult())["text"])
        if texto:
            yield texto

    def escuchar_siempre(self, al_oir, callado, al_fallar=None):
        """Abre el micrófono y escucha sin parar en un hilo: al_oir(texto) recibe cada frase (desde ese hilo).
        detener_siempre() lo cierra."""
        import threading
        self.empezar()
        self._sesion += 1
        sesion = self._sesion

        def trozos():
            while self._sesion == sesion:
                try:
                    yield self._cola.get(timeout=0.3)
                except queue.Empty:
                    continue

        def correr():
            try:
                for texto in self.frases(trozos(), self._tasa, callado):
                    if self._sesion == sesion:
                        al_oir(texto)
            except Exception as e:      # noqa: BLE001 - se avisa en la ventana
                if al_fallar:
                    al_fallar(e)

        threading.Thread(target=correr, daemon=True).start()

    def detener_siempre(self):
        self._sesion += 1
        if self._flujo is not None:
            self._flujo.stop()
            self._flujo.close()
            self._flujo = None


def _limpiar(texto):
    """Quita las palabras que el reconocedor no entendió ([unk]) y los espacios de sobra."""
    return " ".join(texto.replace("[unk]", " ").split())


class Voz:
    """Lee las respuestas en voz alta sin detener la ventana; una respuesta nueva corta la anterior."""
    ASINCRONO, CORTAR = 1, 2     # SVSFlagsAsync, SVSFPurgeBeforeSpeak

    def __init__(self):
        import comtypes.client
        self._sapi = comtypes.client.CreateObject("SAPI.SpVoice")
        voces = self._sapi.GetVoices()
        self.nombre = self._sapi.Voice.GetDescription()
        self.en_espanol = False
        for i in range(voces.Count):
            voz = voces.Item(i)
            idiomas = [int(x, 16) for x in voz.GetAttribute("Language").split(";") if x]
            if any(lcid & 0x3FF == 0x0A for lcid in idiomas):       # 0x0A: español, de cualquier país
                self._sapi.Voice = voz
                self.nombre = voz.GetDescription()
                self.en_espanol = True
                break

    def hablar(self, texto):
        self._sapi.Speak(texto, self.ASINCRONO | self.CORTAR)

    def hablando(self):
        """True mientras la voz está leyendo (SpeechRunState 2: SRSEIsSpeaking). Se llama desde la ventana."""
        try:
            return self._sapi.Status.RunningState == 2
        except Exception:       # noqa: BLE001
            return False

    def callar(self):
        self._sapi.Speak("", self.ASINCRONO | self.CORTAR)
