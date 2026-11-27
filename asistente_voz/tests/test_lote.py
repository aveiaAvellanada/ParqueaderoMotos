import math
import sys
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lote  # noqa: E402


class PruebasLote(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lecturas = lote.cargar()

    def test_carga_las_tres_horas(self):
        self.assertEqual(tuple(self.lecturas), lote.HORAS)
        for lectura in self.lecturas.values():
            self.assertEqual(len(lectura.puestos), 364)
        self.assertEqual(self.lecturas["13:01"].resumen["libres"], 200)
        self.assertEqual(self.lecturas["10:01"].resumen["ocupados"], 102)

    def test_recomienda_el_libre_mas_cercano(self):
        lectura = self.lecturas["13:01"]
        for entrada in (1, 2):
            r = lote.recomendar(lectura, entrada)
            self.assertIsNotNone(r)
            puesto = lectura.puesto(r["id"])
            self.assertEqual(puesto["estado"], "libre")
            libres = [lote.distancia(entrada, p) for p in lectura.puestos if p["estado"] == "libre"]
            self.assertTrue(math.isclose(r["distancia_m"], min(libres), abs_tol=1e-6))

    def test_sin_libres_no_recomienda(self):
        lectura = self.lecturas["13:01"]
        llena = replace(lectura, puestos=[{**p, "estado": "ocupado"} for p in lectura.puestos])
        self.assertIsNone(lote.recomendar(llena, 1))

    def test_nombre_fila(self):
        self.assertEqual(lote.nombre_fila("Doble_3_S"), "fila doble 3, lado sur")
        self.assertEqual(lote.nombre_fila("Doble_1_N"), "fila doble 1, lado norte")
        self.assertEqual(lote.nombre_fila("Sencillo_N"), "fila sencilla norte")


if __name__ == "__main__":
    unittest.main()
