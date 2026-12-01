import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lenguaje  # noqa: E402

# (frase, intención, entidades esperadas)
FRASES = [
    ("¿hay cupo?", "cupo", {}),
    ("cuántos puestos libres hay", "cupo", {}),
    ("hay puestos disponibles", "cupo", {}),
    ("cuántos espacios quedan", "cupo", {}),
    ("cómo está el parqueadero", "cupo", {}),
    ("hay espacio para mi moto", "cupo", {"puesto": None}),
    ("el puesto ciento veinte está libre", "puesto", {"puesto": 120}),
    ("está ocupado el 45", "puesto", {"puesto": 45}),
    ("puesto cuatrocientos", "puesto", {"puesto": 400}),
    ("el puesto trescientos sesenta y cuatro", "puesto", {"puesto": 364}),
    ("dónde está el puesto doce", "puesto", {"puesto": 12}),
    ("dónde parqueo si entro por la entrada dos", "recomendar", {"entrada": 2, "puesto": None}),
    ("dónde dejo la moto, vengo por la izquierda", "recomendar", {"entrada": 1}),
    ("recomiéndame un puesto cerca de la entrada uno", "recomendar", {"entrada": 1, "puesto": None}),
    ("cuál es el mejor lugar si entro por la derecha", "recomendar", {"entrada": 2}),
    ("dónde me estaciono", "recomendar", {"entrada": None}),
    ("dónde hay un puesto libre", "recomendar", {"puesto": None}),
    ("vengo por la segunda entrada, dónde parqueo", "recomendar", {"entrada": 2}),
    ("dónde dejo una moto", "recomendar", {"puesto": None}),
    ("y la entrada dos", "recomendar", {"entrada": 2}),
    ("cuántas motos hay", "motos", {"hora": None}),
    ("cuántas motos había a la una", "motos", {"hora": "13:01", "hora_aproximada": False, "puesto": None}),
    ("cuántos ocupados hay", "motos", {}),
    ("a las dos de la tarde cuántas motos había", "motos", {"hora": "13:01", "hora_aproximada": True}),
    ("qué fila tiene más espacio", "zona", {"fila": None}),
    ("cuántos libres hay en la fila tres", "zona", {"fila": 3, "puesto": None}),
    ("cómo estaba a las diez", "hora", {"hora": "10:01", "hora_aproximada": False}),
    ("muéstrame las siete", "hora", {"hora": "07:01"}),
    ("y a las ocho", "hora", {"hora": "07:01", "hora_aproximada": True, "hora_pedida": 8}),
    ("cómo estaba a las 13:00", "hora", {"hora": "13:01"}),
    ("cómo estaba a las diez y media", "hora", {"hora": "10:01", "puesto": None}),
    ("a qué hora hay más motos", "hora", {"hora": None}),
    ("qué te puedo preguntar", "ayuda", {}),
    ("ayuda", "ayuda", {}),
    ("¿está lloviendo?", "clima", {"clima": "lluvia_fuerte", "cambiar_clima": False}),
    ("pon lluvia", "clima", {"clima": "lluvia_fuerte", "cambiar_clima": True}),
    ("¿y si llueve a las siete de la noche?", "clima", {"clima": "lluvia_fuerte", "cambiar_clima": True,
                                                       "hora_pedida": 19}),
    ("¿cómo se ve con llovizna?", "clima", {"clima": "lluvia_ligera", "cambiar_clima": True}),
    ("¿cómo está el clima?", "clima", {"clima": None, "cambiar_clima": False}),
    ("pon el cielo despejado", "clima", {"clima": "despejado", "cambiar_clima": True}),
    ("¿hay cupo si llueve?", "clima", {"clima": "lluvia_fuerte", "cambiar_clima": True}),
    ("¿qué tan seguro estás?", "explicar", {"puesto": None}),
    ("¿cómo sabes que está libre?", "explicar", {}),
    ("¿por qué no confirmaste el puesto 120?", "explicar", {"puesto": 120}),
    ("¿qué puestos no ven las cámaras?", "explicar", {}),
    ("¿hay motos mal parqueadas?", "motos", {}),
    ("¿hay motos en el pasillo?", "motos", {}),
    ("¿cómo puedes ayudarme?", "ayuda", {}),
    ("hola qué tal", "desconocida", {}),
    ("", "desconocida", {}),
]


class PruebasNumeros(unittest.TestCase):
    def test_numeros_en_palabras(self):
        casos = {
            "ciento veinte": [120], "trescientos sesenta y cuatro": [364], "doce": [12], "120": [120],
            "veintiuno": [21], "cien": [100], "doscientos uno": [201], "treinta y una": [31],
            "noventa y nueve": [99], "dieciséis": [16],
        }
        for texto, esperado in casos.items():
            with self.subTest(texto=texto):
                self.assertEqual(lenguaje.numero_de_palabras(texto.split()), esperado)

    def test_un_suelto_no_es_numero(self):
        self.assertEqual(lenguaje.numero_de_palabras("dejo una moto".split()), [])
        self.assertEqual(lenguaje.numero_de_palabras("a la una".split()), [1])


class PruebasEntender(unittest.TestCase):
    def test_frases(self):
        for frase, intencion, campos in FRASES:
            with self.subTest(frase=frase):
                c = lenguaje.entender(frase)
                self.assertEqual(c.intencion, intencion, f"puntajes: {c.puntajes}")
                for campo, valor in campos.items():
                    self.assertEqual(getattr(c, campo), valor, campo)

    def test_pasos_visibles(self):
        c = lenguaje.entender("¿Dónde dejo la moto?")
        self.assertEqual(c.tokens, ["Dónde", "dejo", "la", "moto"])
        self.assertNotIn("la", c.sin_parada)
        self.assertIn("dejar", c.lemas)
        self.assertIn("DONDE", c.conceptos)
        self.assertIn("PARQUEAR", c.conceptos)


if __name__ == "__main__":
    unittest.main()
