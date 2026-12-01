"""Panel de la demostración: servidor local que recibe lo que pide el profesor y lo lleva a Unreal, una operación a la vez.

Uso: pipeline\\.venv\\Scripts\\python.exe -I -X utf8 pipeline\\panel_demo.py [--falsa] [--puerto 8765]
Con --falsa no hace falta Unreal ni GPU, ni se abre ventana: sirve para ver la página en un navegador.
Con --sin-ventana tampoco se abre la ventana del panel: la usa el asistente de voz en modo simulador
(asistente_voz/app.py --simulador), que le habla a este mismo servidor.
"""
import argparse
import json
import re
import sys
import threading
import time
import traceback
from dataclasses import asdict, replace
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "Scripts"))
sys.path.insert(0, str(RAIZ / "pipeline"))
import demo_escena as ds  # noqa: E402
import demo_ronda as dr  # noqa: E402
import puestos as pu  # noqa: E402
import ventanas_demo as vd  # noqa: E402
from clima import CLIMAS  # noqa: E402
from motos import modelos  # noqa: E402
from sesion_falsa import SesionFalsa  # noqa: E402

PAGINA = RAIZ / "pipeline" / "panel" / "index.html"
PUERTO = 8765
TAMANOS = ("mapa", "preparacion", "resultado")
REINTENTO = 5           # s entre intentos de conectar con Unreal
ESPERA_AVISO = 115      # s sin Unreal antes de pensar en el cuadro "Restaurar paquetes": cabe en el primer TIMEOUT_UNREAL
AVISO_PAQUETES = 'Si Unreal muestra "Restaurar paquetes", omite la restauración'
ARCHIVOS = {**{f"{c}{fin}.jpg": "image/jpeg" for c in dr.CAMARAS for fin in ("", "_lectura")}, "mapa.png": "image/png"}


class Ocupado(RuntimeError):
    """Ya hay una operación en curso. Su mensaje se muestra en el panel."""

    def __init__(self):
        super().__init__("Hay una operación en curso: espera a que termine")


class Panel:
    """Lo que pidió el profesor y lo que está pasando. La validación corre en la solicitud y Unreal en un hilo aparte."""

    def __init__(self, sesion, carpeta, ventana=None):
        self.sesion, self.carpeta, self.ventana = sesion, Path(carpeta), ventana
        self.catalogo = modelos()
        self.mapa = pu.mapa_puestos()
        self.pedido = ds.Pedido(semilla=dr.siguiente_semilla(carpeta))
        self.candado = threading.Lock()         # una operación a la vez: Unreal no atiende dos
        self.conexion = "conectando"
        self.inicio = f"{datetime.now():%Y%m%d-%H%M%S}"     # las rondas desde aquí son las de esta demostración
        self.mensaje = self.operacion = self.paso = self.error = self.ultima_ronda = self.servidor = None
        self.terminando = False
        self.sesion.avance = self._avance
        self._candado_plan = threading.Lock()
        self._plan_de = self._plan_cache = self._camaras = None

    def _avance(self, paso):
        self.paso = paso

    def _plan(self):
        """Lo que hay en el plan del pedido actual, sin Unreal: el mapa funciona también en modo historial."""
        with self._candado_plan:
            pedido = self.pedido
            if self._plan_de is not pedido:
                armado = ds.armar_plan(pedido, self.catalogo)
                motos, manuales = armado["escena"]["motos"], armado["manuales"]
                self._plan_cache = dict(
                    verdad=[str(v) for v in ds.verdad_puestos(armado["escena"], self.mapa, self.catalogo)],
                    manuales=[m["id"] for m in motos if m["id"] in manuales and m["estado"] in ds.EN_PUESTO],
                    motos_pasillo=[dict(x=m["x"], y=m["y"], manual=m["id"] in manuales) for m in motos if m["estado"] not in ds.EN_PUESTO],
                    avisos=armado["avisos"], clima={k: armado["clima"][k] for k in ("hora", "clima", "franja")})
                self._plan_de = pedido
            return self._plan_cache

    def estado(self):
        plan = self._plan()
        return dict(unreal="listo" if self.sesion.conectada else self.conexion, mensaje=self.mensaje, ocupado=self.candado.locked(),
                    operacion=self.operacion, paso=self.paso, error=self.error, avisos=plan["avisos"], pedido=asdict(self.pedido),
                    opciones=dict(climas=list(CLIMAS), hora_min=ds.HORA_MIN, hora_max=ds.HORA_MAX), verdad=plan["verdad"],
                    manuales=plan["manuales"], motos_pasillo=plan["motos_pasillo"], clima=plan["clima"], ultima_ronda=self.ultima_ronda,
                    inicio=self.inicio)

    def plano(self):
        """El lote, las cámaras y los puestos, con cuántas cámaras ven cada uno. No cambia en toda la demostración."""
        if self._camaras is None:
            self._camaras = sum(v.cubre.astype(int) for v in pu.vistas_fijas(self.mapa, dr.CAMARAS).values())
        return dict(lote=ds._layout()["lote"], camaras=list(dr.CAMARAS), puestos=[dict(id=p["id"], rect=p["rect"], cx=p["cx"], cy=p["cy"], yaw=p["yaw"], modulo=p["modulo"],
                                                             camaras=int(n)) for p, n in zip(self.mapa, self._camaras)])

    def conectar(self, limite=None):
        """Un intento de dejar Unreal listo con la escena del plan. El motivo de un fallo va en mensaje: error sigue siendo
        el de la última operación que pidió el profesor. Si falla después de limite (time.monotonic), avisa del cuadro que
        detiene a Unreal: con él, el intento mismo tarda TIMEOUT_UNREAL."""
        if self.terminando or not self.candado.acquire(blocking=False):
            return
        self.operacion = "conectar"
        try:
            self.sesion.conectar()
            self.sesion.aplicar(self.pedido)
            self.conexion, self.mensaje = "listo", None
        except dr.SinUnreal as e:
            tarde = limite is not None and time.monotonic() >= limite
            self.conexion, self.mensaje = "sin_conexion", f"{e}. {AVISO_PAQUETES}" if tarde else str(e)
        except Exception as e:      # igual que en _correr: el panel debe seguir vivo
            traceback.print_exc()
            self.conexion, self.mensaje = "sin_conexion", f"No se pudo preparar Unreal: {str(e)[:200]}"
        finally:
            self.operacion = self.paso = None
            self.candado.release()

    def comprobar(self):
        """Con el panel en reposo nadie llama a Unreal: sin esto diría que está listo aunque se haya cerrado."""
        if self.terminando or not self.candado.acquire(blocking=False):
            return
        try:
            if not self.sesion.comprobar():
                self.conexion, self.mensaje = "sin_conexion", "Unreal no responde"
        finally:
            self.candado.release()

    def lanzar(self, nombre, funcion):
        """Corre la operación en un hilo. False si ya hay otra."""
        if not self.candado.acquire(blocking=False):
            return False
        self.error, self.operacion = None, nombre
        threading.Thread(target=self._correr, args=(nombre, funcion), daemon=True).start()
        return True

    def _correr(self, nombre, funcion):
        prefijo = "La ronda no terminó. " if nombre == "preguntar" else ""
        try:
            funcion()
        except dr.SinUnreal as e:
            self.conexion, self.error = "sin_conexion", f"{prefijo}{e}"
        except Exception as e:      # el panel debe seguir vivo: el error se muestra y queda en la consola
            traceback.print_exc()
            self.error = f"{prefijo}Falló {nombre}: {str(e)[:200]}"
        finally:
            self.operacion = self.paso = None
            self.candado.release()

    def _exigir(self, nombre, funcion):
        if not self.lanzar(nombre, funcion):
            raise Ocupado()

    def _aplicar(self, nuevo):
        """Comprueba en la solicitud que el pedido se puede armar y lo lleva a Unreal. Devuelve los avisos del plan."""
        if self.candado.locked():
            raise Ocupado()
        avisos = ds.armar_plan(nuevo, self.catalogo)["avisos"]
        self._exigir("aplicar", lambda: self.sesion.aplicar(nuevo))
        self.pedido = nuevo
        return avisos

    def cambiar_escena(self, datos):
        p = self.pedido
        nueva = bool(datos.get("nueva"))
        ocupacion = datos.get("ocupacion", p.ocupacion)
        borrar = nueva or ocupacion != p.ocupacion      # las motos a mano son cambios sobre las motos de ese plan
        semilla = max(dr.siguiente_semilla(self.carpeta), p.semilla + 1) if nueva else p.semilla
        cambios = [] if borrar else p.cambios
        avisos = self._aplicar(replace(p, semilla=semilla, ocupacion=ocupacion, hora=datos.get("hora", p.hora),
                                       clima=datos.get("clima", p.clima), cambios=cambios))
        return (["se borraron las motos puestas a mano"] if p.cambios and borrar else []) + avisos

    def cambiar_moto(self, datos):
        self._aplicar(replace(self.pedido, cambios=self.pedido.cambios + [datos]))

    def preguntar(self, datos):
        puestos = datos.get("puestos", [])
        if not isinstance(puestos, list) or not all(map(ds.es_puesto, puestos)):
            raise ds.ErrorEscena("Los puestos elegidos no son válidos")
        pedido = self.pedido

        def operacion():
            self.ultima_ronda = self.sesion.preguntar(pedido, puestos)["id"]

        self._exigir("preguntar", operacion)

    def ir_a(self, datos):
        vista = datos.get("vista")
        dr.puesto_de_vista(vista)
        self._exigir("vista", lambda: self.sesion.ir_a(vista))

    def cambiar_ventana(self, datos):
        tamano = datos.get("tamano")
        if tamano not in TAMANOS:
            raise ds.ErrorEscena(f"Tamaño desconocido: {tamano!r}")
        if self.ventana:
            self.ventana(tamano)

    def terminar(self):
        """Devuelve el editor a como estaba y apaga el servidor."""
        def operacion():
            try:
                self.sesion.cerrar()
            finally:
                if self.servidor:
                    self.servidor.shutdown()

        self._exigir("terminar", operacion)
        self.terminando = True


class Manejador(BaseHTTPRequestHandler):
    def log_message(self, formato, *args):
        pass

    def _enviar(self, codigo, cuerpo, tipo):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _json(self, codigo, datos):
        self._enviar(codigo, json.dumps(datos, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _archivo(self, ruta, tipo):
        try:
            self._enviar(200, ruta.read_bytes(), tipo)
        except OSError:
            self._json(404, dict(error="No existe"))

    def do_GET(self):
        panel, ruta = self.server.panel, urlsplit(self.path).path
        ronda = re.fullmatch(r"/api/rondas/([^/]+)", ruta)
        archivo = re.fullmatch(r"/rondas/([^/]+)/([^/]+)", ruta)
        if ruta == "/":
            self._archivo(PAGINA, "text/html; charset=utf-8")
        elif ruta == "/api/estado":
            self._json(200, panel.estado())
        elif ruta == "/api/mapa":
            self._json(200, panel.plano())
        elif ruta == "/api/rondas":
            self._json(200, dr.listar_rondas(panel.carpeta))
        elif ronda and (datos := dr.leer_ronda(panel.carpeta, ronda[1])):
            self._json(200, datos)
        elif archivo and re.fullmatch(dr.PATRON_RONDA, archivo[1]) and archivo[2] in ARCHIVOS:
            self._archivo(panel.carpeta / archivo[1] / archivo[2], ARCHIVOS[archivo[2]])
        else:
            self._json(404, dict(error="No existe"))

    def do_POST(self):
        panel = self.server.panel
        accion = {"/api/escena": (202, lambda d: dict(avisos=panel.cambiar_escena(d))), "/api/moto": (202, panel.cambiar_moto),
                  "/api/vista": (202, panel.ir_a), "/api/preguntar": (202, panel.preguntar), "/api/ventana": (200, panel.cambiar_ventana),
                  "/api/terminar": (200, lambda d: panel.terminar())}.get(urlsplit(self.path).path)
        if accion is None:
            return self._json(404, dict(error="No existe"))
        try:
            datos = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except ValueError:
            return self._json(400, dict(error="La solicitud no es JSON válido"))
        if not isinstance(datos, dict):
            return self._json(400, dict(error="La solicitud debe ser un objeto JSON"))
        codigo, funcion = accion
        try:
            self._json(codigo, funcion(datos) or {})
        except ds.ErrorEscena as e:
            self._json(400, dict(error=str(e)))
        except Ocupado as e:
            self._json(409, dict(error=str(e)))


class Servidor(ThreadingHTTPServer):
    """Sin reutilizar la dirección: en Windows dejaría abrir un segundo panel en el mismo puerto, con otra escena."""
    allow_reuse_address = False


def crear_servidor(panel, puerto=PUERTO):
    """Solo escucha en este equipo: al panel se llega por el escritorio remoto, no por la red."""
    servidor = Servidor(("127.0.0.1", puerto), Manejador)
    servidor.daemon_threads = True
    servidor.panel = panel
    panel.servidor = servidor
    return servidor


def mantener_conexion(panel, detener, cada=REINTENTO, espera=ESPERA_AVISO):
    """Hasta que detener se active, conecta cuando no hay Unreal: al arrancar o si se cae a mitad de la demostración."""
    limite = time.monotonic() + espera
    while not detener.is_set():
        if panel.sesion.conectada:
            panel.comprobar()
        else:
            panel.conectar(limite)
        detener.wait(cada)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--falsa", action="store_true")
    ap.add_argument("--puerto", type=int, default=PUERTO)
    ap.add_argument("--sin-ventana", action="store_true", help="no abre la ventana del panel (asistente de voz)")
    args = ap.parse_args()
    url = f"http://127.0.0.1:{args.puerto}"
    if args.falsa:
        carpeta = dr.CARPETA / "falsa"
        crear_servidor(Panel(SesionFalsa(carpeta=carpeta), carpeta), args.puerto).serve_forever()
        return
    panel = Panel(dr.Sesion(carpeta=dr.CARPETA), dr.CARPETA, None if args.sin_ventana else vd.colocador())
    try:
        servidor = crear_servidor(panel, args.puerto)
    except OSError:     # ya está corriendo y se cerró su ventana: basta con abrirla otra vez
        if not args.sin_ventana:
            vd.abrir_panel(url)
        return
    print(f"Panel en {url}", flush=True)
    detener = threading.Event()
    threading.Thread(target=vd.vigilar_editor, args=(detener,), daemon=True).start()
    threading.Thread(target=mantener_conexion, args=(panel, detener), daemon=True).start()
    ventana = None if args.sin_ventana else vd.abrir_panel(url)
    try:
        servidor.serve_forever()
    finally:
        detener.set()
        if ventana is not None:
            ventana.terminate()


if __name__ == "__main__":
    main()
