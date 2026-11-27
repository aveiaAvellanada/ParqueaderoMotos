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


if __name__ == "__main__":
    unittest.main()
