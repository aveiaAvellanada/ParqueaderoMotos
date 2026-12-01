import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import voz  # noqa: E402

HAY_MODELO = (voz.MODELO / "graph").is_dir()


@unittest.skipUnless(HAY_MODELO, "falta el modelo de voz (Instalar.bat)")
class PruebasVoz(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vocabulario = voz.vocabulario()

    def test_vocabulario_del_parqueadero(self):
        for palabra in ("cupo", "dónde", "parqueo", "puesto", "trescientos", "izquierda", "entrada", "[unk]"):
            self.assertIn(palabra, self.vocabulario)

    def test_sin_variantes_falsas(self):
        for palabra in ("lá", "pór", "libré", "él", "sí"):
            self.assertNotIn(palabra, self.vocabulario)

    def test_silencio_no_da_texto(self):
        oyente = voz.Oyente()
        self.assertEqual(oyente.transcribir(bytes(2 * voz.TASA), voz.TASA), "")

    def test_sin_modelo_avisa(self):
        with self.assertRaises(voz.SinMicrofono):
            voz.Oyente(Path(__file__).parent / "no_existe")


def _dicho_por_sapi(texto):
    """PCM de 16 kHz, 16 bits y mono con la frase leída por la voz de Windows (None si no hay SAPI)."""
    import tempfile
    import wave
    try:
        import comtypes.client
        hablante = comtypes.client.CreateObject("SAPI.SpVoice")
        archivo = comtypes.client.CreateObject("SAPI.SpFileStream")
        formato = comtypes.client.CreateObject("SAPI.SpAudioFormat")
    except Exception:       # noqa: BLE001
        return None
    for i in range(hablante.GetVoices().Count):
        v = hablante.GetVoices().Item(i)
        if any(int(x, 16) & 0x3FF == 0x0A for x in v.GetAttribute("Language").split(";") if x):
            hablante.Voice = v
            break
    formato.Type = 18                                   # SAFT16kHz16BitMono
    ruta = Path(tempfile.mkdtemp()) / "frase.wav"
    archivo.Format = formato
    archivo.Open(str(ruta), 3)                          # SSFMCreateForWrite
    hablante.AudioOutputStream = archivo
    hablante.Speak(texto)
    archivo.Close()
    with wave.open(str(ruta)) as w:
        return w.readframes(w.getnframes())


@unittest.skipUnless(HAY_MODELO, "falta el modelo de voz (Instalar.bat)")
class PruebasConversacionContinua(unittest.TestCase):
    """La escucha sin botón separa las frases por los silencios y no oye mientras el asistente habla."""

    @classmethod
    def setUpClass(cls):
        cls.oyente = voz.Oyente()
        a, b = _dicho_por_sapi("¿hay cupo?"), _dicho_por_sapi("¿dónde parqueo si entro por la entrada dos?")
        if a is None or b is None:
            raise unittest.SkipTest("no hay voz de Windows para grabar las frases")
        silencio = bytes(2 * voz.TASA * 3 // 2)        # 1,5 s
        audio = silencio + a + silencio + b + silencio
        paso = voz.TASA // 4 * 2                        # trozos de 0,25 s, como los del micrófono
        cls.trozos = [audio[i:i + paso] for i in range(0, len(audio), paso)]

    def test_dos_frases_separadas_por_silencio(self):
        frases = list(self.oyente.frases(self.trozos, voz.TASA))
        self.assertEqual(len(frases), 2, frases)
        self.assertIn("cupo", frases[0])
        self.assertIn("entrada dos", frases[1])

    def test_mientras_habla_no_escucha(self):
        self.assertEqual(list(self.oyente.frases(self.trozos, voz.TASA, callado=lambda: True)), [])


if __name__ == "__main__":
    unittest.main()
