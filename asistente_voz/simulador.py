"""Conexión con el simulador del parqueadero (Unreal), a través del servidor del panel de la demostración.

El servidor (pipeline/panel_demo.py, en 127.0.0.1:8765) arma la escena en Unreal, pone y quita motos, captura las
cámaras A y C y corre el modelo de puestos libres. Cada operación es asíncrona: se pide, el servidor responde 202 y
la operación queda en curso hasta que su campo «operacion» vuelve a estar vacío. Aquí solo se usa la biblioteca
estándar, para que el asistente no necesite el entorno de Unreal ni la GPU.
"""
import json
import time
import urllib.error
import urllib.request

import lote

URL = "http://127.0.0.1:8765"
ESPERA_OPERACION = 300      # s como máximo por operación: una ronda tarda de 15 a 50 s, y un cuadro de Unreal 120
ESPERA_OCUPADO = 60         # s esperando a que el servidor termine lo que esté haciendo antes de pedir algo
PASOS = {
    "conectar": "preparando Unreal",
    "aplicar": "armando la escena en Unreal",
    "escena": "armando la escena en Unreal",
    "camaras": "capturando las cámaras A y C",
    "yolo": "buscando motos en las imágenes",
    "puestos": "decidiendo puesto por puesto",
    "listo": "guardando la lectura",
    "vista": "moviendo la vista de Unreal",
    "preguntar": "leyendo las cámaras",
}


class SinSimulador(RuntimeError):
    """No responde el servidor del panel o no tiene Unreal."""


class ErrorSimulador(RuntimeError):
    """El servidor rechazó lo pedido o la operación falló. El mensaje es el del servidor."""

    def __init__(self, mensaje, codigo=None):
        super().__init__(mensaje)
        self.codigo = codigo        # código HTTP del rechazo (409: el servidor está ocupado con otra operación)


def lectura_de_ronda(ronda, geometria):
    """Convierte la ronda.json del servidor en una lote.Lectura con las mismas cuentas que las lecturas reales.

    `motos` son las seguras (puestos ocupados más motos fuera de puesto) y `motos_max` suma los sin confirmar, como
    en las cámaras reales. La verdad del simulador va aparte, en `escena`, y no entra en lo que se dice."""
    por_id = {p["id"]: p for p in ronda["puestos"]}
    puestos = [{**g, "estado": por_id[g["id"]]["estado"], "verdad": por_id[g["id"]].get("verdad"),
                "calificacion": por_id[g["id"]].get("calificacion")} for g in geometria["puestos"]]
    l = ronda["lote"]
    seguras = l["ocupados"] + l["motos_fuera_de_puesto"]
    resumen = {k: l[k] for k in ("libres", "ocupados", "sin_confirmar", "sin_camara", "libres_estimados",
                                 "motos_fuera_de_puesto")}
    resumen.update(vistos=ronda["conteo"]["vistos"], motos=seguras, motos_max=seguras + l["sin_confirmar"],
                   motos_estimadas=l["motos"])
    escena = dict(ronda=ronda["id"], semilla=ronda["semilla"], clima=ronda["clima"]["clima"],
                  franja=ronda["clima"]["franja"], verdad=l.get("verdad", {}), conteo=ronda["conteo"],
                  avisos=ronda.get("avisos", []), tiempos=ronda.get("tiempos", {}))
    return lote.Lectura(ronda["clima"]["hora"], resumen, puestos, ronda.get("fuera_de_puesto", []),
                        tuple(geometria["lote"]), escena)


def texto_paso(paso, operacion=None):
    return PASOS.get(paso) or PASOS.get(operacion) or (paso or operacion or "trabajando")


class Simulador:
    """Cliente del servidor del panel. avance(texto) recibe lo que va haciendo Unreal mientras se espera."""

    def __init__(self, url=URL, avance=None, cada=0.5, espera=ESPERA_OPERACION, espera_ocupado=ESPERA_OCUPADO):
        self.url = url.rstrip("/")
        self.avance = avance or (lambda texto: None)
        self.cada, self.espera, self.espera_ocupado = cada, espera, espera_ocupado
        self.geometria = lote.geometria()

    # --- HTTP ----------------------------------------------------------------------------------------------------
    def _pedir(self, metodo, ruta, datos=None, tiempo=15, crudo=False):
        cuerpo = None if datos is None else json.dumps(datos).encode("utf-8")
        pedido = urllib.request.Request(self.url + ruta, data=cuerpo, method=metodo,
                                        headers={"Content-Type": "application/json"} if cuerpo else {})
        try:
            with urllib.request.urlopen(pedido, timeout=tiempo) as r:
                contenido = r.read()
        except urllib.error.HTTPError as e:
            try:
                mensaje = json.loads(e.read() or b"{}").get("error") or str(e)
            except ValueError:
                mensaje = str(e)
            raise ErrorSimulador(mensaje, e.code) from None
        except (urllib.error.URLError, OSError) as e:
            raise SinSimulador("No encuentro el simulador: el servidor del panel no está abierto "
                               "(AbrirAsistenteSimulador.bat lo abre)") from e
        return contenido if crudo else json.loads(contenido or b"{}")

    def estado(self):
        return self._pedir("GET", "/api/estado")

    # --- esperar -------------------------------------------------------------------------------------------------
    def esperar_unreal(self, limite=None, cancelar=None):
        """Espera a que el servidor tenga Unreal listo y esté libre. limite en s (None: sin límite)."""
        fin = None if limite is None else time.monotonic() + limite
        while True:
            try:
                e = self.estado()
                if e["unreal"] == "listo" and not e["ocupado"]:
                    return e
                if e["operacion"]:
                    self.avance(f"Unreal: {texto_paso(e['paso'], e['operacion'])}…")
                else:
                    self.avance(f"Esperando a Unreal: {e.get('mensaje') or 'conectando'}")
            except SinSimulador:
                self.avance("Esperando el servidor del simulador…")
            if fin is not None and time.monotonic() > fin:
                raise SinSimulador("Unreal no quedó listo a tiempo")
            if cancelar is not None and cancelar():
                raise SinSimulador("Cancelado")
            time.sleep(self.cada)

    def _esperar_fin(self, nombre):
        """Espera a que termine la operación lanzada y lanza ErrorSimulador si falló."""
        inicio = time.monotonic()
        while True:
            e = self.estado()
            if not e["operacion"]:
                if e["error"]:
                    raise ErrorSimulador(e["error"])
                if e["unreal"] != "listo":
                    raise SinSimulador(e.get("mensaje") or "Se perdió la conexión con Unreal")
                return e
            segundos = round(time.monotonic() - inicio)
            self.avance(f"Unreal: {texto_paso(e['paso'], e['operacion'])}… ({segundos} s)")
            if time.monotonic() - inicio > self.espera:
                raise ErrorSimulador(f"La operación {nombre} tardó más de {self.espera} s")
            time.sleep(self.cada)

    def _operar(self, ruta, datos, nombre):
        """Pide una operación (esperando si el servidor está ocupado con otra) y espera a que termine.
        Devuelve la respuesta a la solicitud y el estado del servidor al terminar."""
        limite = time.monotonic() + self.espera_ocupado
        while True:
            try:
                respuesta = self._pedir("POST", ruta, datos)
                break
            except ErrorSimulador as e:
                if e.codigo != 409 or time.monotonic() > limite:
                    raise
                self.avance("Unreal está ocupado; espero a que termine…")
                time.sleep(self.cada)
        return respuesta, self._esperar_fin(nombre)

    # --- operaciones ---------------------------------------------------------------------------------------------
    def aplicar_escena(self, hora=None, clima=None, ocupacion=None, nueva=False):
        """Cambia la escena. ocupacion en fracción (0 a 1). Cambiar la ocupación o pedir una escena nueva borra las
        motos puestas a mano. Devuelve los avisos del servidor."""
        datos = {"nueva": bool(nueva)}
        for clave, valor in (("hora", hora), ("clima", clima), ("ocupacion", ocupacion)):
            if valor is not None:
                datos[clave] = valor
        return self._operar("/api/escena", datos, "escena")[0].get("avisos", [])

    def _cambiar_moto(self, cambio, nombre):
        """Pone o quita una moto. Un rechazo del pedido (puesto que no existe, moto que no cabe) se lanza. Si lo que
        falla es Unreal al armar la escena, se sigue: el cambio ya quedó en el pedido del servidor y la próxima
        lectura vuelve a armar la escena con él (Sesion.preguntar aplica el pedido si cambió)."""
        try:
            self._operar("/api/moto", cambio, nombre)
        except ErrorSimulador as e:
            if e.codigo is not None:
                raise
            self.avance(f"Unreal tropezó al armar la escena ({e}); la lectura la vuelve a armar.")
        except SinSimulador as e:
            self.avance(f"Se perdió Unreal al armar la escena ({e}); espero a que vuelva.")

    def poner_moto(self, puesto, colocacion="bien", lado=1):
        self._cambiar_moto({"tipo": "poner", "puesto": int(puesto), "colocacion": colocacion, "lado": lado},
                           "poner moto")

    def quitar_moto(self, puesto):
        self._cambiar_moto({"tipo": "quitar", "puesto": int(puesto)}, "quitar moto")

    def ir_a(self, vista, obligatorio=False):
        """«general», una cámara («A», «C») o «puesto:124». La vista es solo para mirar: si Unreal falla al moverla,
        no se detiene nada (salvo con obligatorio=True)."""
        try:
            self._operar("/api/vista", {"vista": vista}, "vista")
        except (ErrorSimulador, SinSimulador) as e:
            if obligatorio or getattr(e, "codigo", None) is not None:
                raise
            self.avance(f"No pude mover la vista de Unreal ({e}); sigo.")

    def leer(self, puestos=(), reintentos=1):
        """Captura las cámaras, corre el modelo y devuelve (Lectura, ronda). Si la ronda falla por Unreal (la interfaz
        del visor a veces tarda con la GPU cargada), espera a que el servidor lo recupere y la repite."""
        for intento in range(reintentos + 1):
            try:
                if intento:
                    self.esperar_unreal(limite=self.espera)
                _, estado = self._operar("/api/preguntar", {"puestos": [int(p) for p in puestos]}, "leer")
                break
            except (ErrorSimulador, SinSimulador) as e:
                if getattr(e, "codigo", None) is not None or intento == reintentos:
                    raise
                self.avance(f"La lectura falló ({str(e)[:120]}); espero a Unreal y la repito…")
        ronda = self._pedir("GET", f"/api/rondas/{estado['ultima_ronda']}")
        return lectura_de_ronda(ronda, self.geometria), ronda

    def verdad(self):
        """Lo que hay de verdad en cada puesto en la escena pedida: «ocupado», «invadido» o «libre» (índice id - 1)."""
        return self.estado()["verdad"]

    def imagen(self, ronda_id, nombre):
        """Bytes de una imagen de la ronda: «A_lectura.jpg», «C_lectura.jpg», «A.jpg», «C.jpg» o «mapa.png»."""
        return self._pedir("GET", f"/rondas/{ronda_id}/{nombre}", tiempo=30, crudo=True)

    def terminar(self):
        """Deja el editor como estaba y apaga el servidor."""
        self._pedir("POST", "/api/terminar", {})
