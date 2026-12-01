"""El modo simulador sin Unreal: la conversión de una ronda guardada, el cliente contra un servidor de prueba que
imita al del panel (pipeline/panel_demo.py) y las respuestas a llegadas y salidas."""
import json
import re
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lenguaje  # noqa: E402
import lote  # noqa: E402
import respuestas  # noqa: E402
import simulador  # noqa: E402

RONDA = json.loads((Path(__file__).parent / "datos" / "ronda_s5009.json").read_text(encoding="utf-8"))


class PruebasLectura(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.L = simulador.lectura_de_ronda(RONDA, lote.geometria())

    def test_cuentas_iguales_a_las_de_la_ronda(self):
        r = self.L.resumen
        self.assertEqual((r["libres"], r["ocupados"], r["sin_confirmar"], r["sin_camara"]), (125, 133, 20, 86))
        self.assertEqual(r["vistos"], 278)
        self.assertEqual(r["motos"], 133 + 2)              # seguras: ocupados más fuera de puesto
        self.assertEqual(r["motos_max"], 133 + 2 + 20)     # más los sin confirmar, como en las cámaras reales
        self.assertEqual(self.L.hora, "11:42")

    def test_estado_por_puesto_y_geometria(self):
        por_id = {p["id"]: p["estado"] for p in RONDA["puestos"]}
        self.assertEqual(len(self.L.puestos), 364)
        for p in self.L.puestos:
            self.assertEqual(p["estado"], por_id[p["id"]])
            self.assertEqual(len(p["rect"]), 4)
        self.assertEqual(sum(p["estado"] == "libre" for p in self.L.puestos), 125)

    def test_la_verdad_va_aparte(self):
        self.assertEqual(self.L.escena["ronda"], RONDA["id"])
        self.assertEqual(self.L.escena["conteo"]["fallas"], 4)
        nota = respuestas.nota_verdad(self.L)
        self.assertIn("4 fallas", nota)
        self.assertIn("Fallas en los puestos", nota)

    def test_responder_con_la_lectura_del_simulador(self):
        lecturas = {self.L.hora: self.L}
        r = respuestas.responder(lenguaje.entender("hay cupo"), lecturas, self.L.hora, simulador=True)
        for cifra in ("las 11 y 42 de la mañana", "125 puestos libres", "133 ocupados", "20 sin confirmar", "278"):
            self.assertIn(cifra, r.texto)
        r = respuestas.responder(lenguaje.entender("dónde parqueo si entro por la entrada 2"), lecturas,
                                 self.L.hora, simulador=True)
        self.assertEqual(len(r.rutas), 1)
        self.assertEqual(self.L.puesto(r.resaltar[0])["estado"], "libre")

    def test_otra_hora_en_el_simulador_no_usa_las_lecturas_guardadas(self):
        lecturas = {self.L.hora: self.L}
        r = respuestas.responder(lenguaje.entender("cómo estaba a las diez"), lecturas, self.L.hora, simulador=True)
        self.assertEqual(r.hora, "11:42")
        self.assertNotIn("No tengo lectura", r.texto)
        r = respuestas.responder(lenguaje.entender("a qué hora hay más motos"), lecturas, self.L.hora,
                                 simulador=True)
        self.assertIn("lote de ahora", r.texto)

    def test_puesto_en_el_plano(self):
        alto = 600
        S = lote.escala(self.L.lote, alto)
        for n in (1, 120, 312, 364):
            x, y = lote.centro(self.L.puesto(n))
            self.assertEqual(lote.puesto_en(self.L, lote.MI + x * S, lote.MS + y * S, alto), n)
        self.assertIsNone(lote.puesto_en(self.L, 2, 2, alto))


class PruebasTextos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.L = simulador.lectura_de_ronda(RONDA, lote.geometria())

    def _uno(self, estado):
        return next(p["id"] for p in self.L.puestos if p["estado"] == estado)

    def test_llegada_segun_lo_que_ven_las_camaras(self):
        self.assertIn("ya lo ven ocupado", respuestas.tras_llegada(self._uno("ocupado"), self.L))
        self.assertIn("no lo pueden confirmar", respuestas.tras_llegada(self._uno("sin_confirmar"), self.L))
        self.assertIn("se equivocó", respuestas.tras_llegada(self._uno("libre"), self.L))
        self.assertIn("Ninguna cámara", respuestas.tras_llegada(self._uno("sin_camara"), self.L))
        self.assertIn("Quedan 125 puestos libres confirmados", respuestas.tras_llegada(self._uno("ocupado"), self.L))

    def test_clima_de_la_escena(self):
        lecturas = {self.L.hora: self.L}
        r = respuestas.responder(lenguaje.entender("¿está lloviendo?"), lecturas, self.L.hora, simulador=True)
        self.assertTrue(r.texto.startswith("No."), r.texto)                 # la escena está parcialmente nublada
        self.assertIn("parcialmente nublado", r.texto)
        self.assertIn("125 libres", r.texto)
        r = respuestas.responder(lenguaje.entender("¿hay nubes?"), lecturas, self.L.hora, simulador=True)
        self.assertTrue(r.texto.startswith("Sí."), r.texto)

    def test_explicar_en_el_simulador(self):
        r = respuestas.responder(lenguaje.entender("¿cómo sabes que está libre?"), {self.L.hora: self.L},
                                 self.L.hora, simulador=True)
        self.assertIn("cámaras A y C", r.texto)
        self.assertIn("20 sin confirmar", r.texto)
        self.assertNotIn("nadie ha contado", r.texto)

    def test_salida_segun_lo_que_ven_las_camaras(self):
        self.assertIn("ya lo ven libre", respuestas.tras_salida(self._uno("libre"), self.L))
        self.assertIn("se equivocó", respuestas.tras_salida(self._uno("ocupado"), self.L))

    def test_no_se_puede(self):
        self.assertIn("en qué puesto", respuestas.no_se_puede("llegada", None, None))
        self.assertIn("no existe", respuestas.no_se_puede("llegada", 400, None))
        self.assertIn("ya tiene una moto", respuestas.no_se_puede("llegada", 12, "ocupado"))
        self.assertIn("invade", respuestas.no_se_puede("llegada", 12, "invadido"))
        self.assertIn("no tiene moto", respuestas.no_se_puede("salida", 12, "libre"))
        self.assertIsNone(respuestas.no_se_puede("llegada", 12, "libre"))
        self.assertIsNone(respuestas.no_se_puede("salida", 12, "ocupado"))

    def test_sin_simulador_las_ordenes_se_explican(self):
        lecturas = lote.cargar()
        r = respuestas.responder(lenguaje.entender("ya parqueé en el 157"), lecturas, "13:01")
        self.assertIn("simulador", r.texto)

    def test_hora_en_palabras(self):
        self.assertEqual(respuestas.hora_texto("13:01"), "la 1 de la tarde")
        self.assertEqual(respuestas.hora_texto("13:43"), "la 1 y 43 de la tarde")
        self.assertEqual(respuestas.hora_texto("19:30"), "las 7 y media de la noche")
        self.assertEqual(respuestas.hora_texto("05:30"), "las 5 y media de la mañana")


class ServidorDePrueba(ThreadingHTTPServer):
    """Imita las rutas del panel: cada operación queda en curso durante dos consultas de /api/estado."""
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Manejador)
        self.pedidos = []           # (ruta, datos) de cada POST
        self.en_curso = 0           # consultas de estado que faltan para que termine la operación
        self.operacion = self.error = None
        self.rechazar = 0           # cuántos POST seguidos responden 409 (ocupado)
        self.fallar = None          # ruta cuya operación termina con error
        self.veces = 99             # cuántas veces falla esa ruta
        self.verdad = ["libre"] * 364
        self.verdad[11] = "ocupado"


class Manejador(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _json(self, codigo, datos):
        cuerpo = json.dumps(datos).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_GET(self):
        s = self.server
        if self.path == "/api/estado":
            if s.en_curso:
                s.en_curso -= 1
                if not s.en_curso:
                    s.operacion = None
            self._json(200, dict(unreal="listo", ocupado=bool(s.operacion), operacion=s.operacion,
                                 paso="camaras" if s.operacion else None, error=s.error, mensaje=None,
                                 ultima_ronda=RONDA["id"], verdad=s.verdad,
                                 pedido=dict(semilla=5009, ocupacion=None, hora=None, clima=None, cambios=[]),
                                 clima=dict(hora="11:42", clima="parcialmente_nublado", franja="dia"),
                                 opciones=dict(climas=["despejado", "nublado"], hora_min="05:30", hora_max="22:30")))
        elif re.fullmatch(r"/api/rondas/[^/]+", self.path):
            self._json(200, RONDA)
        else:
            self._json(404, dict(error="No existe"))

    def do_POST(self):
        s = self.server
        datos = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if s.rechazar:
            s.rechazar -= 1
            return self._json(409, dict(error="Hay una operación en curso: espera a que termine"))
        if self.path == "/api/moto" and datos.get("puesto") == 999:
            return self._json(400, dict(error="Ese puesto no existe"))
        s.pedidos.append((self.path, datos))
        s.operacion, s.en_curso = self.path, 2
        s.error = None
        if self.path == s.fallar and s.veces > 0:
            s.veces -= 1
            s.error = "La ronda no terminó. Unreal dejó de responder: prueba"
        self._json(202, dict(avisos=["aviso de prueba"]) if self.path == "/api/escena" else {})


class PruebasCliente(unittest.TestCase):
    def setUp(self):
        self.servidor = ServidorDePrueba()
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()
        self.avances = []
        url = f"http://127.0.0.1:{self.servidor.server_address[1]}"
        self.sim = simulador.Simulador(url, avance=self.avances.append, cada=0.01, espera_ocupado=2)

    def tearDown(self):
        self.servidor.shutdown()
        self.servidor.server_close()

    def test_llegada_pone_mueve_y_lee(self):
        self.sim.poner_moto(157)
        self.sim.ir_a("puesto:157")
        L, ronda = self.sim.leer([157])
        self.assertEqual([r for r, _ in self.servidor.pedidos], ["/api/moto", "/api/vista", "/api/preguntar"])
        self.assertEqual(self.servidor.pedidos[0][1], {"tipo": "poner", "puesto": 157, "colocacion": "bien", "lado": 1})
        self.assertEqual(self.servidor.pedidos[2][1], {"puestos": [157]})
        self.assertEqual(L.resumen["libres"], 125)
        self.assertTrue(any("capturando" in a for a in self.avances))

    def test_quitar_y_escena(self):
        self.sim.quitar_moto(12)
        avisos = self.sim.aplicar_escena(hora="19:30", ocupacion=0.5)
        self.assertEqual(self.servidor.pedidos[0][1], {"tipo": "quitar", "puesto": 12})
        self.assertEqual(self.servidor.pedidos[1][1], {"nueva": False, "hora": "19:30", "ocupacion": 0.5})
        self.assertEqual(avisos, ["aviso de prueba"])

    def test_espera_si_esta_ocupado(self):
        self.servidor.rechazar = 3
        self.sim.poner_moto(157)
        self.assertEqual(len(self.servidor.pedidos), 1)
        self.assertTrue(any("ocupado" in a for a in self.avances))

    def test_rechazo_y_fallo(self):
        with self.assertRaises(simulador.ErrorSimulador) as e:
            self.sim.poner_moto(999)
        self.assertEqual(e.exception.codigo, 400)
        self.assertIn("no existe", str(e.exception))
        self.servidor.fallar = "/api/preguntar"
        with self.assertRaises(simulador.ErrorSimulador) as e:
            self.sim.leer()
        self.assertIn("prueba", str(e.exception))

    def test_lectura_que_falla_una_vez_se_repite(self):
        self.servidor.fallar, self.servidor.veces = "/api/preguntar", 1
        L, _ = self.sim.leer([157])
        self.assertEqual(L.resumen["libres"], 125)
        self.assertEqual([r for r, _ in self.servidor.pedidos], ["/api/preguntar", "/api/preguntar"])
        self.assertTrue(any("la repito" in a for a in self.avances))

    def test_si_unreal_falla_al_poner_la_moto_se_sigue(self):
        self.servidor.fallar = "/api/moto"
        self.sim.poner_moto(157)                    # el cambio quedó en el pedido: la lectura arma la escena
        self.assertTrue(any("tropezó" in a for a in self.avances))
        self.servidor.fallar = "/api/vista"
        self.sim.ir_a("puesto:157")                 # la vista es solo para mirar
        with self.assertRaises(simulador.ErrorSimulador):
            self.sim.ir_a("puesto:157", obligatorio=True)

    def test_verdad(self):
        self.assertEqual(self.sim.verdad()[11], "ocupado")

    def test_sin_servidor(self):
        sim = simulador.Simulador("http://127.0.0.1:9", cada=0.01)
        with self.assertRaises(simulador.SinSimulador):
            sim.estado()


class PruebasOrdenes(unittest.TestCase):
    def test_llegadas(self):
        for texto, puesto in (("ya parqueé", None), ("ya parqueé en el 312", 312), ("llegó una moto al 120", 120),
                              ("pon una moto en el puesto 120", 120), ("dejé la moto en el 157", 157),
                              ("ya llegué", None)):
            c = lenguaje.entender(texto)
            self.assertEqual((c.intencion, c.puesto), ("llegada", puesto), texto)

    def test_salidas(self):
        for texto, puesto in (("se fue la moto del 120", 120), ("quita la moto del 120", 120),
                              ("ya salí del 312", 312), ("salió una moto del puesto 40", 40)):
            c = lenguaje.entender(texto)
            self.assertEqual((c.intencion, c.puesto), ("salida", puesto), texto)

    def test_preguntas_que_no_son_ordenes(self):
        for texto, intencion in (("¿puedo parquear en el 120?", "puesto"),
                                 ("¿dónde parqueo si entro por la entrada 2?", "recomendar"),
                                 ("si entro en moto por la entrada 2", "recomendar"),
                                 ("dónde dejo la moto", "recomendar"),
                                 ("cuántas motos llegaron", "motos"), ("cuántas motos salieron", "motos")):
            self.assertEqual(lenguaje.entender(texto).intencion, intencion, texto)

    def test_minutos_y_periodo(self):
        for texto, hora in (("a las siete y cuarto de la noche", (19, 15)), ("hay cupo a las diez y media", (10, 30)),
                            ("hay cupo a las 3 y 20 de la tarde", (15, 20)), ("cómo estaba a las 7:45", (7, 45))):
            c = lenguaje.entender(texto)
            self.assertEqual((c.hora_pedida, c.minutos), hora, texto)


if __name__ == "__main__":
    unittest.main()
