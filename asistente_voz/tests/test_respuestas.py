import sys
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lenguaje  # noqa: E402
import lote  # noqa: E402
import respuestas  # noqa: E402


class PruebasRespuestas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lecturas = lote.cargar()

    def preguntar(self, texto, hora="13:01", lecturas=None):
        return respuestas.responder(lenguaje.entender(texto), lecturas or self.lecturas, hora)

    def test_cupo_usa_las_cifras_de_la_lectura(self):
        r = self.preguntar("hay cupo")
        self.assertEqual(r.hora, "13:01")
        for cifra in ("200 puestos libres", "18 ocupados", "60 sin confirmar", "278"):
            self.assertIn(cifra, r.texto)

    def test_puesto_fuera_del_lote(self):
        r = self.preguntar("puesto cuatrocientos")
        self.assertIn("del 1 al 364", r.texto)
        self.assertEqual(r.resaltar, [])

    def test_puesto_dice_su_estado(self):
        lectura = self.lecturas["13:01"]
        for n in (120, 157, 10):
            with self.subTest(puesto=n):
                r = self.preguntar(f"el puesto {n}")
                self.assertIn(f"puesto {n}", r.texto)
                self.assertIn(respuestas.FRASE_ESTADO[lectura.puesto(n)["estado"]], r.texto)
                self.assertEqual(r.resaltar, [n])

    def test_hora_sin_lectura_toma_la_mas_cercana_y_lo_dice(self):
        r = self.preguntar("y a las ocho")
        self.assertEqual(r.hora, "07:01")
        self.assertIn("No tengo lectura a las 8 de la mañana", r.texto)
        self.assertIn("255", r.texto)

    def test_recomendar_sin_entrada_da_las_dos(self):
        r = self.preguntar("dónde parqueo")
        self.assertIn("entrada 1", r.texto)
        self.assertIn("entrada 2", r.texto)
        self.assertEqual(len(r.resaltar), 2)
        self.assertEqual([e for e, _ in r.rutas], [1, 2])
        for n in r.resaltar:
            self.assertEqual(self.lecturas["13:01"].puesto(n)["estado"], "libre")

    def test_recomendar_por_una_entrada(self):
        r = self.preguntar("dónde dejo la moto si entro por la derecha")
        esperado = lote.recomendar(self.lecturas["13:01"], 2)["id"]
        self.assertEqual(r.resaltar, [esperado])
        self.assertEqual(r.rutas, [(2, esperado)])
        self.assertNotIn("entrada 1", r.texto)

    def test_entrada_que_no_existe(self):
        r = self.preguntar("dónde parqueo si entro por la entrada tres")
        self.assertIn("dos entradas", r.texto)
        self.assertEqual(len(r.rutas), 2)

    def test_lote_sin_libres(self):
        lectura = self.lecturas["13:01"]
        llena = replace(lectura, puestos=[{**p, "estado": "ocupado"} for p in lectura.puestos])
        r = self.preguntar("dónde parqueo", lecturas={**self.lecturas, "13:01": llena})
        self.assertIn("No hay ningún puesto libre confirmado", r.texto)
        self.assertEqual(r.resaltar, [])

    def test_motos_a_otra_hora(self):
        r = self.preguntar("cuántas motos había a las diez")
        self.assertEqual(r.hora, "10:01")
        self.assertIn("104 motos", r.texto)
        self.assertIn("2 fuera de puesto", r.texto)

    def test_zona_con_mas_libres(self):
        r = self.preguntar("qué fila tiene más espacio")
        self.assertIn("fila doble 3", r.texto)       # 23 + 26 = 49 libres a las 13:01
        self.assertIn("49", r.texto)

    def test_fila_sin_camara(self):
        r = self.preguntar("cuántos libres hay en la fila uno")
        self.assertIn("no ven", r.texto)

    def test_hora_de_mas_motos(self):
        r = self.preguntar("a qué hora hay más motos")
        self.assertEqual(r.hora, "10:01")

    def test_texto_vacio(self):
        r = self.preguntar("")
        self.assertIn("No te escuché", r.texto)
        self.assertEqual(r.hora, "13:01")

    def test_desconocida_y_ayuda(self):
        self.assertIn("No entendí", self.preguntar("hola qué tal").texto)
        self.assertIn("Puedes preguntarme", self.preguntar("qué te puedo preguntar").texto)

    def test_clima_con_lecturas_reales(self):
        r = self.preguntar("¿está lloviendo?")
        self.assertIn("9 de noviembre", r.texto)
        self.assertIn("simulador", r.texto)             # otro clima solo con el simulador
        self.assertNotIn("simulador", self.preguntar("¿cómo está el clima?").texto)

    def test_explicar_dice_como_decide_y_sus_cifras(self):
        r = self.preguntar("¿qué tan seguro estás?")
        for parte in ("cámaras 1 y 3", "YOLO", "60 sin confirmar", "86 puestos", "98 %", "nadie ha contado"):
            self.assertIn(parte, r.texto)

    def test_explicar_un_puesto(self):
        libre = next(p["id"] for p in self.lecturas["13:01"].puestos if p["estado"] == "libre")
        r = self.preguntar(f"¿por qué no confirmaste el puesto {libre}?")
        self.assertIn(f"El puesto {libre} está libre porque", r.texto)
        self.assertEqual(r.resaltar, [libre])

    def test_motos_fuera_de_puesto(self):
        L = self.lecturas["13:01"]
        r = self.preguntar("¿hay motos mal parqueadas?")
        fuera = L.resumen["motos_fuera_de_puesto"]
        self.assertIn(f"{fuera} moto" if fuera else "no veo motos fuera de puesto", r.texto)
        self.assertIn("menos de la mitad", r.texto)


if __name__ == "__main__":
    unittest.main()
