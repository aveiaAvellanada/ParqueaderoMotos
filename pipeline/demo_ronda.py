"""Una ronda de la demostración: aplica la escena en Unreal, captura las cámaras por la misma ruta del dataset y lee
los puestos con YOLO y la etapa de puestos, sin tocar nada de lo entrenado.

Desde el 2026-11-11 las cámaras son A y C, las que existen en el lote real (pu.CAMARAS_LOTE). Los puestos que no ve
ninguna (86 de 364) quedan sin cámara: no se califican ni entran en las cuentas del lote.
"""
import argparse
import json
import math
import re
import socket
import sys
import time
from collections import Counter
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime
from http.client import HTTPException
from pathlib import Path
from urllib.parse import urlsplit

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "Scripts"))
sys.path.insert(0, str(RAIZ / "pipeline"))
import aspecto_camara as aspecto  # noqa: E402
import demo_escena as ds  # noqa: E402
import puestos as pu  # noqa: E402
import visor  # noqa: E402
from capturar_dataset import (ESPERA_ESCENA, SUPERMUESTREO, ajustar_fov, capturar_imagenes, cargar_recursos,  # noqa: E402
                              mover_visor, preparar_visor, restaurar_visor, variar_camaras)
from capturar_vistas import marcadores_visibles  # noqa: E402
from clima import aplicar_clima  # noqa: E402
from evaluar_puestos import CONF_GUARDADA, IMGSZ, MAX_DET, PESOS  # noqa: E402
from generar_hojas import poblar_hojas  # noqa: E402
from poblar_motos import poblar  # noqa: E402
from poblar_personas import poblar_personas  # noqa: E402
from unreal_mcp import NIVEL, SCENE, URL, ErrorUnreal, Unreal, rotacion_hacia  # noqa: E402
from vigilar_puestos import guardar_atomico  # noqa: E402

CARPETA = RAIZ / "runs" / "demo"
CAMARAS = pu.CAMARAS_LOTE
TIMEOUT_UNREAL = 120            # s: una llamada al editor no tarda tanto salvo que esté detenido
AVISO_PROCESADOR = "YOLO corre en el procesador: falta memoria de video"
INMERSIVO = True            # solo la vista: 0,32 puntos de diferencia con el dataset, con el FOV en 104 (visor 1920x980)
FOV_NORMAL = 102            # FOV del visor con el editor normal, como en el dataset
ORIGEN_GENERAL = (1320.0, -900.0, 1500.0)
CENTRO_LOTE = (1320.0, 2264.0, 0.0)
CONF_CAJA = 0.25            # las cajas de YOLO con menos confianza casi no pesan y ensucian la imagen
COLOR_CAJA, COLOR_ELEGIDO = (255, 255, 255), (255, 0, 255)
PATRON_RONDA = r"\d{8}-\d{6}_s(\d+)"
DISTANCIA_PUESTO, ALTURA_PUESTO, ALTURA_MIRADA = 600.0, 260.0, 60.0     # cm: la vista de un puesto, desde su pasillo
FALLOS_UNREAL = (OSError, HTTPException, ErrorUnreal, visor.ErrorVisor)


def vista_general():
    """Pose (ubicación, rotación) del visor con todo el lote a la vista."""
    return ORIGEN_GENERAL, rotacion_hacia(ORIGEN_GENERAL, CENTRO_LOTE)


def aplicar_escena(r, armado):
    """Deja en Unreal las motos, las personas, las hojas, la hora y el clima del armado."""
    poblar(r.u, armado["escena"], r.refs, r.catalogo)
    poblar_personas(r.u, armado["gente"], r.refs_gente)
    poblar_hojas(r.u, armado["hojas"], r.refs_capas)
    aplicar_clima(r.u, armado["clima"], r.pp, r.comp_lluvia, r.luces)


def capturar_escena(r, armado):
    """{cámara: imagen BGR}, tal como la vio el modelo: decodificada del JPEG de aspecto.degradar."""
    grupos = r.toma.grupos(CAMARAS)
    # En el dataset, la exposición se adaptaba desde la última cámara de la escena anterior.
    r.toma.mover(grupos[-1][-1], r.poses[grupos[-1][-1]])
    time.sleep(ESPERA_ESCENA)
    var = variar_camaras(armado["semilla"], CAMARAS, r.poses)
    crudas = {}
    for grupo in grupos:
        # El porcentaje de pantalla ya está en SUPERMUESTREO desde conectar (en inmersivo no se ve la consola).
        crudas.update(capturar_imagenes(r.u, r.pp, armado["clima"], {c: var[c] for c in grupo}, r.toma,
                                        supermuestreo=False))
    imagenes = {}
    for c in CAMARAS:
        lente, mancha = r.lentes[c]
        jpg, _ = aspecto.degradar(crudas[c], var[c]["rng"], c, armado["clima"], lente, mancha)
        imagenes[c] = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
    return imagenes


def detector_yolo(pesos=PESOS, modelo=None):
    """Función que recibe imágenes BGR y devuelve, por cada una, (N, 5): x0, y0, x1, y1 y confianza.

    Si falta memoria de video sigue en el procesador y lo deja dicho en su atributo aviso.
    """
    if modelo is None:
        from ultralytics import YOLO
        modelo = YOLO(str(pesos))
    opciones = dict(imgsz=IMGSZ, conf=CONF_GUARDADA, max_det=MAX_DET, verbose=False)

    def detectar(imagenes):
        try:
            resultados = modelo.predict(imagenes, **opciones)
        except RuntimeError as e:
            if "out of memory" not in str(e).lower() or detectar.aviso:
                raise
            import torch
            torch.cuda.empty_cache()
            opciones["device"] = "cpu"
            detectar.aviso = AVISO_PROCESADOR
            resultados = modelo.predict(imagenes, **opciones)
        return [np.column_stack([r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy()]) for r in resultados]

    detectar.aviso = None
    return detectar


class Lector:
    """YOLO y la etapa de puestos sobre una foto de cada cámara. Una ronda es una sola lectura: no usa Seguimiento."""

    def __init__(self, detector, camaras=CAMARAS):
        self.detector, self.camaras = detector, camaras
        self.mapa = pu.mapa_puestos()
        self.vistas = list(pu.vistas_fijas(self.mapa, camaras).values())
        self.pesos = pu.cargar_pesos()

    def leer(self, imagenes, avance=lambda paso: None):
        lista = [imagenes[c] for c in self.camaras]
        grises = [cv2.cvtColor(i, cv2.COLOR_BGR2GRAY) for i in lista]
        avance("yolo")
        detecciones = self.detector(lista)
        avance("puestos")
        rasgos = pu.rasgos_camaras(self.vistas, detecciones, grises)
        prob = pu.probabilidad(rasgos, self.pesos, self.mapa)
        luz = pu.luz_puestos(self.vistas, grises)
        visto = pu.vistos(self.vistas)
        return dict(prob=prob, luz=luz, visto=visto, estados=pu.clasificar(prob, luz, visto),
                    fuera=pu.motos_fuera(self.vistas, detecciones), detecciones=detecciones, rasgos=rasgos, grises=grises)


def armar_resultado(pedido, armado, lectura, mapa, catalogo, vistas, pesos, puestos_elegidos=()):
    """Lo que muestra el panel de una ronda y se guarda en el historial. Solo tipos de Python: va a JSON."""
    motos = armado["escena"]["motos"]
    verdad = ds.verdad_puestos(armado["escena"], mapa, catalogo)
    filas = [dict(puesto=p["id"], estado=str(e), prob=round(float(q), 3), verdad=str(v), calificacion=ds.calificar(str(v), str(e)))
             for p, e, q, v in zip(mapa, lectura["estados"], lectura["prob"], verdad)]
    indice = {p["id"]: k for k, p in enumerate(mapa)}
    respuestas = []
    for ident in dict.fromkeys(list(puestos_elegidos) + [c["puesto"] for c in pedido.cambios if "puesto" in c]):
        k = indice[ident]
        votos = pu.votos(lectura["rasgos"], pesos, k)
        respuestas.append(dict(filas[k], camaras={v.nombre: dict(cubre=bool(v.cubre[k]), voto=round(voto, 2))
                                                  for v, voto in zip(vistas, votos)}))
    manuales = armado.get("manuales", ())
    pasillo = [dict(x_m=round(m["x"] / 100, 2), y_m=round(m["y"] / 100, 2), calificacion=ds.calificar_pasillo(m, lectura["fuera"]))
               for m in motos if m["id"] in manuales and m["estado"] == "pasillo"]
    informe = pu.informe(mapa, lectura["estados"], lectura["prob"], lectura["fuera"])
    fuera = informe.pop("fuera_de_puesto")
    informe.pop("puestos")
    # La escena, en los puestos que ve alguna cámara: los demás no los puede leer el modelo.
    visto = np.array([e != pu.SIN_CAMARA for e in lectura["estados"]])
    ids_vistos = {p["id"] for p, v in zip(mapa, visto) if v}
    fuera_reales = sum(m["estado"] not in ds.EN_PUESTO for m in motos)
    informe["verdad"] = dict(libres=int((verdad[visto] == "libre").sum()), ocupados=int((verdad[visto] == "ocupado").sum()),
                             invadidos=int((verdad[visto] == "invadido").sum()), fuera_de_puesto=fuera_reales,
                             motos=sum(m["estado"] in ds.EN_PUESTO and m["id"] in ids_vistos for m in motos) + fuera_reales,
                             sin_camara=int((~visto).sum()), libres_sin_camara=int((verdad[~visto] == "libre").sum()))
    calificaciones = Counter(f["calificacion"] for f in filas)
    return dict(id=f"{datetime.now():%Y%m%d-%H%M%S}_s{pedido.semilla}", semilla=pedido.semilla, pedido=asdict(pedido),
                clima={k: armado["clima"][k] for k in ("hora", "clima", "franja")}, avisos=list(armado["avisos"]),
                respuestas=respuestas, vecinos=[f for f in filas if f["verdad"] == "invadido"], pasillo=pasillo, lote=informe,
                puestos=[{"id" if k == "puesto" else k: v for k, v in f.items()} for f in filas], fuera_de_puesto=fuera,
                conteo=dict(aciertos=calificaciones["acierto"], fallas=calificaciones["falla"], dudas=calificaciones["duda"],
                            sin_camara=calificaciones["sin_camara"], vistos=int(visto.sum())),
                tiempos={})


def _contorno(vista, puesto):
    x0, y0, x1, y1 = puesto["rect"]
    uv, _ = vista._a_imagen(np.array([[x0, y0, 0.0], [x1, y0, 0.0], [x1, y1, 0.0], [x0, y1, 0.0]]))
    return uv.round().astype(np.int32)


def dibujar_lectura(vista, imagen, estados, detecciones, elegidos=()):
    """dibujar_vista con las cajas de YOLO y los puestos elegidos resaltados."""
    salida = pu.dibujar_vista(vista, imagen, estados)
    for x0, y0, x1, y1, _ in detecciones[detecciones[:, 4] >= CONF_CAJA]:
        cv2.rectangle(salida, (round(x0), round(y0)), (round(x1), round(y1)), COLOR_CAJA, 1, cv2.LINE_AA)
    for p, cubre in zip(vista.puestos, vista.cubre):
        if cubre and p["id"] in elegidos:
            cv2.polylines(salida, [_contorno(vista, p)], True, COLOR_ELEGIDO, 3, cv2.LINE_AA)
    return salida


def guardar_ronda(carpeta, resultado, imagenes, lectura, mapa, vistas):
    """Guarda las imágenes y, de último, ronda.json: una ronda sin ese archivo no entra al historial."""
    salida = Path(carpeta) / resultado["id"]
    salida.mkdir(parents=True, exist_ok=True)
    elegidos = {r["puesto"] for r in resultado["respuestas"]}
    for vista, det in zip(vistas, lectura["detecciones"]):
        imagen = imagenes[vista.nombre]
        cv2.imwrite(str(salida / f"{vista.nombre}.jpg"), imagen)
        cv2.imwrite(str(salida / f"{vista.nombre}_lectura.jpg"), dibujar_lectura(vista, imagen, lectura["estados"], det, elegidos))
    cv2.imwrite(str(salida / "mapa.png"), pu.dibujar_mapa(mapa, lectura["estados"], lectura["fuera"]))
    texto = json.dumps(resultado, ensure_ascii=False, indent=1)
    guardar_atomico(salida / "ronda.json", lambda ruta: ruta.write_text(texto, encoding="utf-8"))
    return salida


def leer_ronda(carpeta, ident):
    """La ronda guardada con ese id, o None si no existe, no está completa o el id no es de una ronda."""
    if not re.fullmatch(PATRON_RONDA, str(ident)):
        return None
    try:
        ronda = json.loads((Path(carpeta) / ident / "ronda.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return ronda if isinstance(ronda, dict) and ronda.get("id") == ident else None


def listar_rondas(carpeta):
    """Las rondas completas, las más recientes primero."""
    carpeta = Path(carpeta)
    if not carpeta.is_dir():
        return []
    rondas = (leer_ronda(carpeta, d.name) for d in sorted(carpeta.iterdir(), key=lambda d: d.name, reverse=True))
    return [r for r in rondas if r]


def siguiente_semilla(carpeta):
    """La semilla que sigue a la mayor ya usada: mira el nombre de las carpetas, así cuentan también las rondas a medias."""
    carpeta = Path(carpeta)
    nombres = [d.name for d in carpeta.iterdir()] if carpeta.is_dir() else []
    usadas = [int(m[1]) for m in map(lambda n: re.fullmatch(PATRON_RONDA, n), nombres) if m]
    return max([ds.SEMILLA_INICIAL - 1, *usadas]) + 1


def puesto_de_vista(vista):
    """El puesto de una vista "puesto:124", o None si es la general o una cámara. Lanza ErrorEscena si no existe."""
    if vista == "general" or vista in CAMARAS:
        return None
    m = re.fullmatch(r"puesto:(\d+)", str(vista))
    p = ds._por_id().get(int(m[1])) if m else None
    if p is None:
        raise ds.ErrorEscena(f"Vista desconocida: {vista!r}")
    return p


class SinUnreal(RuntimeError):
    """Unreal no responde. Su mensaje se muestra en el panel."""


def puerto_abierto(url=URL, espera=1.0):
    """True si hay quien escuche en el puerto del servidor MCP."""
    partes = urlsplit(url)
    try:
        with socket.create_connection((partes.hostname, partes.port), espera):
            return True
    except OSError:
        return False


class Sesion:
    """El editor abierto y listo para rondas. Todo lo que le pasa a Unreal se vuelve SinUnreal: basta con conectar otra vez."""

    def __init__(self, lector=None, fabrica_unreal=None, carpeta=CARPETA):
        self.lector, self.carpeta = lector, carpeta
        self.fabrica = fabrica_unreal or (lambda: Unreal(timeout=TIMEOUT_UNREAL))
        self.avance = lambda paso: None
        self.r = self.aplicado = self.armado = None
        self.vista = "general"

    @property
    def conectada(self):
        return self.r is not None

    def _perder(self):
        self.r = self.aplicado = self.armado = None
        visor._ref_consola.clear()

    def comprobar(self):
        """False si Unreal se cerró. Solo mira el puerto: una llamada se quedaría esperando detrás de un cuadro modal."""
        if self.conectada and not puerto_abierto():
            self._perder()
        return self.conectada

    def _con_unreal(self, funcion):
        if self.r is None:
            raise SinUnreal("Unreal no está conectado")
        try:
            return funcion()
        except FALLOS_UNREAL as e:
            self._perder()
            raise SinUnreal(f"Unreal dejó de responder: {str(e)[:200]}") from e

    def conectar(self):
        try:
            u = self.fabrica()
            if u.herramienta(SCENE, "get_current_level") != NIVEL:
                raise SinUnreal(f"Abre {NIVEL} en Unreal")
            r = cargar_recursos(u, CAMARAS)
            visor.inmersivo(u, False)       # la consola que usa preparar_visor no se ve en inmersivo
            marcadores_visibles(u, False)
            r.toma = preparar_visor(u, r.pp_mascara, r.poses, CAMARAS)
            # Las imágenes van con supermuestreo, como el dataset. Se pone por la consola, que en inmersivo no se ve:
            # queda puesto toda la sesión y cerrar lo devuelve al 100 %.
            visor.porcentaje(u, SUPERMUESTREO)
            if INMERSIVO:
                visor.inmersivo(u, True)
            r.toma = ajustar_fov(u, r.poses, CAMARAS)
        except FALLOS_UNREAL as e:
            self._perder()
            raise SinUnreal("Unreal no responde") from e
        self.lector = self.lector or Lector(detector_yolo())
        self.r = r
        self._con_unreal(lambda: mover_visor(u, *self._pose(self.vista)))

    def _aplicar(self, pedido):
        """Armar el plan puede rechazar el pedido: entonces no se toca Unreal."""
        if self.r is None:
            raise SinUnreal("Unreal no está conectado")
        armado = ds.armar_plan(pedido, self.r.catalogo)
        self.aplicado = None
        self._con_unreal(lambda: aplicar_escena(self.r, armado))
        self.aplicado, self.armado = deepcopy(pedido), armado
        return armado

    def aplicar(self, pedido):
        self.avance("escena")
        return self._aplicar(pedido)

    def preguntar(self, pedido, puestos_elegidos=()):
        """Una ronda completa. Solo se guarda si llega al final: si falla, en el historial no queda nada."""
        marcas = []

        def paso(nombre):
            marcas.append((nombre, time.perf_counter()))
            self.avance(nombre)

        def camaras():
            self.r.toma = ajustar_fov(self.r.u, self.r.poses, CAMARAS)  # el escritorio pudo cambiar de tamaño
            return capturar_escena(self.r, self.armado)

        paso("escena")
        if self.r is None or pedido != self.aplicado:
            self._aplicar(pedido)
        paso("camaras")
        imagenes = self._con_unreal(camaras)
        lectura = self.lector.leer(imagenes, paso)
        resultado = armar_resultado(pedido, self.armado, lectura, self.lector.mapa, self.r.catalogo, self.lector.vistas,
                                    self.lector.pesos, puestos_elegidos)
        paso("listo")
        resultado["tiempos"] = {a[0]: round(b[1] - a[1], 2) for a, b in zip(marcas, marcas[1:])}
        aviso = getattr(self.lector.detector, "aviso", None)
        if aviso:
            resultado["avisos"].append(aviso)
        guardar_ronda(self.carpeta, resultado, imagenes, lectura, self.lector.mapa, self.lector.vistas)
        try:
            self._ir(self.vista)
        except SinUnreal:
            pass                                    # la ronda ya terminó: el panel verá que se perdió Unreal
        return resultado

    def _pose(self, vista):
        p = puesto_de_vista(vista)
        if vista == "general":
            return vista_general()
        if p is None:
            return self.r.poses[vista]
        c, s = math.cos(math.radians(p["yaw"])), math.sin(math.radians(p["yaw"]))
        origen = (p["cx"] - DISTANCIA_PUESTO * c, p["cy"] - DISTANCIA_PUESTO * s, ALTURA_PUESTO)
        return origen, rotacion_hacia(origen, (p["cx"], p["cy"], ALTURA_MIRADA))

    def _ir(self, vista):
        pose = self._pose(vista) if self.r else None
        self._con_unreal(lambda: mover_visor(self.r.u, *pose))

    def ir_a(self, vista):
        """Lleva el visor a "general", una cámara ("A", "C") o "puesto:124". Una ronda termina volviendo a esta vista."""
        self._ir(vista)
        self.vista = vista

    def cerrar(self):
        """Devuelve el editor a como estaba y apaga el tiempo real del visor, para no dejar la GPU cargada."""
        def devolver():
            u = self.r.u
            visor.inmersivo(u, False)
            visor.porcentaje(u, 100)
            visor.fijar_fov(u, FOV_NORMAL)
            restaurar_visor(u)
            visor._poner_casilla(u, 2, "Visor en tiempo real", False)

        if self.r is None:
            return
        # Con la GPU cargada la interfaz puede tardar más de lo que espera visor (el 2026-11-12 el editor se quedó en
        # inmersivo, al 200 % y en tiempo real): un fallo de la interfaz se reintenta una vez, y si sigue, se avisa.
        fallo = None
        for _ in range(2):
            try:
                devolver()
                fallo = None
                break
            except FALLOS_UNREAL as e:
                fallo = e
                if not isinstance(e, visor.ErrorVisor):
                    break       # Unreal no responde: otro intento solo alargaría la espera
        if fallo is not None:
            print(f"Aviso: no pude dejar el editor como estaba ({type(fallo).__name__}: {str(fallo)[:200]}). Revisa en "
                  "Unreal el modo inmersivo, el porcentaje de pantalla y el tiempo real del visor.", file=sys.stderr,
                  flush=True)
        self._perder()


def main():
    ap = argparse.ArgumentParser(description="Una ronda de la demostración por línea de comandos. Unreal debe estar abierto.")
    ap.add_argument("--semilla", type=int, required=True)
    ap.add_argument("--hora")
    ap.add_argument("--clima")
    ap.add_argument("--ocupacion", type=float)
    ap.add_argument("--poner", action="append", default=[], metavar="P:COLOCACION:LADO")
    ap.add_argument("--quitar", action="append", type=int, default=[], metavar="P")
    args = ap.parse_args()
    cambios = [dict(tipo="quitar", puesto=p) for p in args.quitar]
    for texto in args.poner:
        p, colocacion, lado = texto.split(":")
        cambios.append(dict(tipo="poner", puesto=int(p), colocacion=colocacion, lado=int(lado)))
    pedido = ds.Pedido(semilla=args.semilla, ocupacion=args.ocupacion, hora=args.hora, clima=args.clima, cambios=cambios)
    sesion = Sesion()
    sesion.avance = lambda paso: print(f"[{paso}]", flush=True)
    sesion.conectar()
    try:
        r = sesion.preguntar(pedido)
    finally:
        sesion.cerrar()
    for a in r["respuestas"]:
        print(f"Puesto {a['puesto']}: dice {a['estado']} (prob {a['prob']}), verdad {a['verdad']}: {a['calificacion']}\n  {a['camaras']}")
    print(f"Lote: {r['lote']}\nConteo: {r['conteo']}\nTiempos: {r['tiempos']}\nAvisos: {r['avisos']}\nCarpeta: {sesion.carpeta / r['id']}")


if __name__ == "__main__":
    main()
