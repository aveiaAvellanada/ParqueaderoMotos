"""Asistente de voz del parqueadero de motos: preguntas por voz o escritas, respuestas habladas y el plano del lote.

    .venv\\Scripts\\pythonw.exe app.py                (o Iniciar.bat): con las lecturas guardadas de las cámaras reales
    .venv\\Scripts\\pythonw.exe app.py --simulador    (o AbrirAsistenteSimulador.bat en la raíz): conectado al
                                                     simulador de Unreal, donde las motos llegan y salen
"""
import argparse
import io
import queue
import re
import threading
import time
import tkinter as tk
import traceback
from datetime import datetime
from pathlib import Path
from tkinter import ttk

from PIL import Image, ImageTk

import lenguaje
import lote
import respuestas
import voz

AQUI = Path(__file__).resolve().parent
REGISTRO = AQUI / "registro"
FUENTE = ("Segoe UI", 10)
SALUDO = ("Hola. Pregúntame por el parqueadero: si hay cupo, cómo está un puesto, dónde parquear si entras por la "
          "entrada 1 o la 2, cuántas motos hay o cómo estaba a otra hora. Mantén presionado «Mantén para hablar» (o "
          "la barra espaciadora) mientras preguntas, marca «Conversación continua» para hablar sin botón, o "
          "escribe abajo.")
EJEMPLOS = "Prueba: «¿hay cupo?» · «¿dónde parqueo si entro por la entrada 2?» · «¿cómo está el puesto 120?»"
SALUDO_SIM = ("Hola. Estoy conectado al simulador del parqueadero: las cámaras A y C miran el lote y el modelo decide "
              "qué puestos están libres. Pregúntame dónde parquear y, cuando parquees, dime «ya parqueé»: la moto "
              "entra en el simulador, las cámaras vuelven a mirar y ese puesto ya no se le ofrece al siguiente.")
EJEMPLOS_SIM = ("Prueba: «¿dónde parqueo si entro por la entrada 2?» · «ya parqueé» · «¿hay cupo a las 7 de la "
                "noche?» · «pon lluvia» · «¿qué tan seguro estás?»")
HORA_MIN, HORA_MAX = "05:30", "22:30"   # las de la escena del simulador (demo_escena.HORA_MIN / HORA_MAX)
# intenciones que en el simulador cambian la hora o el clima de la escena antes de contestar
CON_HORA = ("hora", "cupo", "puesto", "motos", "zona", "recomendar", "clima", "explicar")
CLIMA_CON = {"despejado": "con el cielo despejado", "parcialmente_nublado": "parcialmente nublada",
             "nublado": "nublada", "lluvia_ligera": "con lluvia ligera", "lluvia_fuerte": "con lluvia fuerte"}
MARGEN_VOZ = 0.6        # s que se sigue sin escuchar después de que la voz termina (lo que queda en los parlantes)
ANCHO_DERECHA = 480     # px de la columna de la conversación en modo simulador


def registrar(archivo, linea):
    try:
        REGISTRO.mkdir(exist_ok=True)
        with open(REGISTRO / archivo, "a", encoding="utf-8") as f:
            f.write(linea.rstrip("\n") + "\n")
    except OSError:
        pass


class Ventana:
    def __init__(self, raiz, sim=None):
        self.raiz = raiz
        self.sim = sim                       # simulador.Simulador, o None con las lecturas guardadas
        if sim is None:
            self.lecturas = lote.cargar()
        else:
            vacia = lote.lectura_vacia()
            self.lecturas = {vacia.hora: vacia}
            sim.avance = lambda texto: self.resultados.put((self.avisar, (texto,)))
        self.hora = tk.StringVar(value=list(self.lecturas)[-1])
        self.leer_en_voz = tk.BooleanVar(value=True)
        self.continua = tk.BooleanVar(value=False)   # conversación continua: escucha sin mantener el botón
        self.callado_hasta = 0.0                     # hasta cuándo no se escucha (la voz está hablando)
        self.oyente = None
        self.voz = None
        self.resultados = queue.Queue()      # lo que mandan los hilos: (función, argumentos)
        self.ultima = None                   # última respuesta, para redibujar si cambia la hora a mano
        self.trabajando = None               # lo que está haciendo el simulador, o None
        self.recomendados = []               # (entrada, puesto) de la última recomendación
        self.puesto = tk.StringVar()         # puesto elegido (simulador): clic en el plano, número o recomendado

        raiz.title("Asistente del parqueadero de motos" + (" · simulador" if sim else ""))
        raiz.configure(bg="#fafaf8")
        raiz.report_callback_exception = self.error
        estilo = ttk.Style()
        estilo.configure(".", font=FUENTE)
        estilo.configure("Hablar.TButton", font=("Segoe UI", 12, "bold"), padding=10)
        estilo.configure("Accion.TButton", font=("Segoe UI", 10, "bold"), padding=6)

        if sim is None:
            self.alto_plano = max(520, min(880, raiz.winfo_screenheight() - 130))
            izquierda = raiz
        else:
            self.alto_plano = self._colocar_ventana()
            izquierda = ttk.Frame(raiz)
            izquierda.pack(side="left", anchor="n", fill="y")
        self.plano = tk.Label(izquierda, bg="#fafaf8", bd=0, highlightthickness=0, cursor="hand2")
        self.plano.pack(side="top" if sim else "left", anchor="n", padx=(8, 0), pady=8)
        self.plano.bind("<Button-1>", self.clic_plano)
        if sim is not None:
            self._controles_simulador(izquierda)

        derecha = ttk.Frame(raiz, padding=10)
        derecha.pack(side="left", fill="both", expand=True)

        fila = ttk.Frame(derecha)
        fila.pack(fill="x")
        if sim is None:
            ttk.Label(fila, text="Lectura del lote:").pack(side="left")
            for h in lote.HORAS:
                ttk.Radiobutton(fila, text=h, value=h, variable=self.hora, command=self.cambio_hora,
                                takefocus=0).pack(side="left", padx=4)
        else:
            self.encima = tk.BooleanVar(value=True)
            ttk.Checkbutton(fila, text="Encima de Unreal", variable=self.encima, takefocus=0,
                            command=lambda: raiz.attributes("-topmost", self.encima.get())).pack(side="left")
        ttk.Checkbutton(fila, text="Leer respuestas en voz alta", variable=self.leer_en_voz,
                        takefocus=0).pack(side="right")
        if sim is None:
            ttk.Checkbutton(fila, text="Conversación continua", variable=self.continua, takefocus=0,
                            command=self.cambio_continua).pack(side="right", padx=8)
        else:                                       # la columna es angosta: va en una segunda fila
            fila2 = ttk.Frame(derecha)
            fila2.pack(fill="x", pady=(2, 0))
            ttk.Checkbutton(fila2, text="Conversación continua", variable=self.continua, takefocus=0,
                            command=self.cambio_continua).pack(side="left")

        ttk.Label(derecha, text="Conversación", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(10, 2))
        self.charla = tk.Text(derecha, wrap="word", height=14 if sim is None else 10, font=("Segoe UI", 11),
                              relief="flat",
                              bg="white", padx=8, pady=6, state="disabled", takefocus=0)
        self.charla.pack(fill="both", expand=True)
        self.charla.tag_configure("tu", foreground="#1e5adc", font=("Segoe UI", 11, "bold"))
        self.charla.tag_configure("asistente", foreground="#16222b")
        self.charla.tag_configure("quien", font=("Segoe UI", 9), foreground="#5a646e")

        ttk.Label(derecha, text="Cómo lo entendí", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(10, 2))
        self.pasos = tk.Text(derecha, wrap="word", height=8 if sim is None else 9,
                             font=("Consolas", 10 if sim is None else 9),
                             relief="flat", bg="#f0f3f6", padx=8, pady=6, state="disabled", takefocus=0)
        self.pasos.pack(fill="x")
        if sim is not None:
            ttk.Label(derecha, text="Verdad del simulador (no se dice en voz alta)",
                      font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(8, 0))
            self.nota = ttk.Label(derecha, text="Todavía no hay lectura.", foreground="#6b7480",
                                  wraplength=ANCHO_DERECHA - 30, justify="left")
            self.nota.pack(anchor="w")

        abajo = ttk.Frame(derecha)
        abajo.pack(fill="x", pady=(10, 0))
        self.hablar = ttk.Button(abajo, text="Mantén para hablar", style="Hablar.TButton", takefocus=0)
        self.hablar.pack(side="left")
        self.hablar.bind("<ButtonPress-1>", lambda e: self.empezar_a_oir())
        self.hablar.bind("<ButtonRelease-1>", lambda e: self.terminar_de_oir())
        self.caja = ttk.Entry(abajo, font=("Segoe UI", 12), width=8)   # crece con la ventana; así cabe «Preguntar»
        self.caja.pack(side="left", fill="x", expand=True, padx=8, ipady=4)
        self.caja.bind("<Return>", lambda e: self.preguntar_escrito())
        self.caja.bind("<Escape>", lambda e: self.raiz.focus_set())
        ttk.Button(abajo, text="Preguntar", command=self.preguntar_escrito, takefocus=0).pack(side="left")
        self.estado = ttk.Label(derecha, text="Cargando el reconocimiento de voz…", foreground="#5a646e",
                                wraplength=ANCHO_DERECHA - 30 if sim else 0)
        self.estado.pack(anchor="w", pady=(6, 0))
        ttk.Label(derecha, text=EJEMPLOS_SIM if sim else EJEMPLOS, foreground="#5a646e",
                  wraplength=ANCHO_DERECHA - 30 if sim else 0).pack(anchor="w")

        raiz.bind_all("<KeyPress-space>", self.tecla_espacio, add="+")
        raiz.bind_all("<KeyRelease-space>", self.soltar_espacio, add="+")

        self.mostrar_plano(self.hora.get())
        self.decir("asistente", SALUDO_SIM if sim else SALUDO, hablar=False)
        self.preparar_voz()
        threading.Thread(target=self.cargar_en_fondo, daemon=True).start()
        if sim is not None:
            raiz.protocol("WM_DELETE_WINDOW", self.cerrar)
            self.en_simulador("preparando el simulador", self._primera_lectura, self._lectura_inicial)
        self.raiz.after(100, self.revisar_resultados)

    # --- simulador: ventana y controles -------------------------------------------------------------------------
    def _colocar_ventana(self):
        """A la derecha de la pantalla y encima de Unreal, para que se vea el visor. Devuelve el alto del plano."""
        ancho_pantalla, alto_pantalla = self.raiz.winfo_screenwidth(), self.raiz.winfo_screenheight()
        alto = alto_pantalla - 90                               # barra de tareas y título
        alto_plano = max(420, min(760, alto - 200))             # debajo van la escena y las motos
        tamano_lote = self.lectura().lote
        self.ancho_plano = round(lote.MI + lote.MD + tamano_lote[0] * lote.escala(tamano_lote, alto_plano))
        ancho = min(ancho_pantalla, self.ancho_plano + ANCHO_DERECHA)
        self.raiz.geometry(f"{ancho}x{alto}+{ancho_pantalla - ancho - 8}+0")
        self.raiz.attributes("-topmost", True)
        return alto_plano

    def _controles_simulador(self, marco):
        escena = ttk.LabelFrame(marco, text="Escena del simulador", padding=(8, 4))
        escena.pack(fill="x", padx=(8, 0))
        self.hora_escena = tk.StringVar()
        self.clima = tk.StringVar()
        self.ocupacion = tk.StringVar()
        ttk.Label(escena, text="Hora").pack(side="left")
        ttk.Entry(escena, textvariable=self.hora_escena, width=6).pack(side="left", padx=(3, 8))
        ttk.Label(escena, text="Clima").pack(side="left")
        self.climas = ttk.Combobox(escena, textvariable=self.clima, width=21, state="readonly")
        self.climas.pack(side="left", padx=(3, 8))
        ttk.Label(escena, text="Ocupación %").pack(side="left")
        ttk.Spinbox(escena, textvariable=self.ocupacion, from_=0, to=100, increment=5, width=4).pack(side="left",
                                                                                                padx=3)
        botones = ttk.Frame(marco)
        botones.pack(fill="x", padx=(8, 0), pady=(4, 0))
        ttk.Button(botones, text="Aplicar y mirar", command=self.aplicar_escena, takefocus=0).pack(side="left")
        ttk.Button(botones, text="Escena nueva", command=lambda: self.aplicar_escena(nueva=True),
                   takefocus=0).pack(side="left", padx=4)
        ttk.Button(botones, text="Mirar otra vez", command=self.mirar, takefocus=0).pack(side="left")
        ttk.Button(botones, text="Ver cámaras", command=self.ver_camaras, takefocus=0).pack(side="left", padx=4)

        motos = ttk.LabelFrame(marco, text="Motos", padding=(8, 4))
        motos.pack(fill="x", padx=(8, 0), pady=(4, 0))
        ttk.Label(motos, text="Puesto").pack(side="left")
        ttk.Spinbox(motos, textvariable=self.puesto, from_=1, to=respuestas.TOTAL_PUESTOS, width=5).pack(side="left",
                                                                                                    padx=(3, 8))
        ttk.Button(motos, text="Llega una moto", style="Accion.TButton", takefocus=0,
                   command=lambda: self.orden_moto("llegada", self._puesto_elegido())).pack(side="left")
        ttk.Button(motos, text="Sale una moto", style="Accion.TButton", takefocus=0,
                   command=lambda: self.orden_moto("salida", self._puesto_elegido())).pack(side="left", padx=4)

    def _puesto_elegido(self):
        texto = self.puesto.get().strip()
        return int(texto) if texto.isdigit() else None

    def en_simulador(self, que, funcion, al_terminar):
        """Corre funcion() en un hilo, una a la vez, y al terminar llama al_terminar(resultado) en la ventana.
        que dice lo que se está haciendo, en gerundio («poniendo una moto»)."""
        if self.trabajando:
            self.avisar(f"Espera: estoy {self.trabajando}.")
            return False
        self.trabajando = que

        def correr():
            try:
                resultado = funcion()
            except Exception as e:      # noqa: BLE001 - se le cuenta al usuario y queda anotado
                registrar("errores.txt", traceback.format_exc())
                self.resultados.put((self._fallo_simulador, (que, e)))
            else:
                self.resultados.put((self._fin_simulador, (al_terminar, resultado)))

        threading.Thread(target=correr, daemon=True).start()
        return True

    def _fin_simulador(self, al_terminar, resultado):
        self.trabajando = None
        al_terminar(resultado)

    def _fallo_simulador(self, que, error):
        self.trabajando = None
        self.decir("asistente", f"Algo salió mal mientras estaba {que}: {error}")
        self.avisar("El detalle quedó en registro/errores.txt.")

    def lectura(self):
        return self.lecturas[self.hora.get()]

    def nueva_lectura(self, L):
        self.lecturas = {L.hora: L}
        self.hora.set(L.hora)
        self.hora_escena.set(L.hora)
        self.clima.set(L.escena["clima"].replace("_", " "))
        franja = {"dia": "día", "transicion": "amanecer o atardecer", "noche": "noche"}.get(L.escena["franja"], "")
        self.nota.configure(text=respuestas.nota_verdad(L) + f" Ronda {L.escena['ronda']}, {franja}.")

    def _primera_lectura(self):
        estado = self.sim.esperar_unreal()
        self.resultados.put((self._llenar_escena, (estado,)))
        return self.sim.leer()[0]

    def _llenar_escena(self, estado):
        self.climas.configure(values=[c.replace("_", " ") for c in estado["opciones"]["climas"]])
        self.hora_escena.set(estado["clima"]["hora"])
        self.clima.set(estado["clima"]["clima"].replace("_", " "))
        ocupacion = estado["pedido"]["ocupacion"]
        self.ocupacion.set("" if ocupacion is None else str(round(ocupacion * 100)))
        self.avisar("Unreal está listo. Miro el lote con las cámaras…")

    def _lectura_inicial(self, L):
        self.nueva_lectura(L)
        r = L.resumen
        self.mostrar_plano(L.hora)
        self.decir("asistente", f"Ya miré el lote del simulador, a {respuestas.hora_texto(L.hora)}: hay {r['libres']} "
                                f"puestos libres, {r['ocupados']} ocupados y {r['sin_confirmar']} sin confirmar.")
        self.avisar("Listo. Pregunta dónde parquear, o pon y quita motos.")

    def aplicar_escena(self, nueva=False, hora=None, clima=None, al_terminar=None):
        """Con los campos de la escena (botones), o solo con la hora y el clima pedidos por voz: en ese caso no se
        manda la ocupación, porque cambiarla borra las motos puestas a mano."""
        por_voz = al_terminar is not None
        hora = hora or self.hora_escena.get().strip()
        if not re.fullmatch(r"\d\d:\d\d", hora) or not HORA_MIN <= hora <= HORA_MAX or int(hora[3:]) > 59:
            self.avisar(f"La hora va como HH:MM, entre {HORA_MIN} y {HORA_MAX}.")
            return
        ocupacion = "" if por_voz else self.ocupacion.get().strip()
        if ocupacion and not (ocupacion.isdigit() and 0 <= int(ocupacion) <= 100):
            self.avisar("La ocupación va de 0 a 100 %.")
            return
        clima = clima or self.clima.get().replace(" ", "_") or None

        def operar():
            avisos = self.sim.aplicar_escena(hora=hora, clima=clima, nueva=nueva,
                                             ocupacion=int(ocupacion) / 100 if ocupacion else None)
            return self.sim.leer()[0], avisos

        def listo(resultado):
            L, avisos = resultado
            self.nueva_lectura(L)
            self.mostrar_plano(L.hora)
            self.puesto.set("")
            self.recomendados = []
            if al_terminar:
                al_terminar(L)
                return
            texto = (f"Escena {'nueva ' if nueva else ''}a {respuestas.hora_texto(L.hora)}: "
                     f"{respuestas._resumen(L)}.")
            if avisos:
                texto += " Ojo: " + "; ".join(avisos) + "."
            self.decir("asistente", texto)
            self.avisar("Listo.")

        if self.en_simulador("cambiando la escena", operar, listo):
            self.avisar("Cambio la escena en Unreal y miro con las cámaras…")

    def mirar(self):
        def listo(L):
            self.nueva_lectura(L)
            self.mostrar_plano(L.hora)
            self.decir("asistente", f"Volví a mirar: {respuestas._resumen(L)}.")
            self.avisar("Listo.")

        self.en_simulador("mirando con las cámaras", lambda: self.sim.leer()[0], listo)

    def orden_moto(self, orden, n):
        """Una moto que llega a un puesto o sale de él, en el simulador; después las cámaras vuelven a mirar."""
        if n is None and orden == "llegada" and len(self.recomendados) == 1:
            n = self.recomendados[0][1]
        if n is None and orden == "llegada" and len(self.recomendados) > 1:
            opciones = " y ".join(f"el {p} por la entrada {e}" for e, p in self.recomendados)
            self.decir("asistente", f"¿En cuál parqueaste? Te recomendé {opciones}. Dime, por ejemplo: «ya parqueé "
                                    f"en el {self.recomendados[0][1]}».")
            return
        motivo = respuestas.no_se_puede(orden, n, None if n is None else "libre" if orden == "llegada" else "ocupado")
        if motivo:
            self.decir("asistente", motivo)
            return

        def operar():
            verdad = self.sim.verdad()[n - 1]
            motivo = respuestas.no_se_puede(orden, n, verdad)
            if motivo:
                return motivo, None
            accion = "Pongo la moto en el" if orden == "llegada" else "Quito la moto del"
            self.resultados.put((self.decir, ("asistente", f"{accion} puesto {n} y miro con las cámaras; tarda "
                                                           f"unos segundos.")))
            if orden == "llegada":
                self.sim.poner_moto(n)
            else:
                self.sim.quitar_moto(n)
            self.sim.ir_a(f"puesto:{n}")
            return None, self.sim.leer([n])[0]

        def listo(resultado):
            motivo, L = resultado
            if motivo:
                self.decir("asistente", motivo)
                self.avisar("Listo.")
                return
            self.nueva_lectura(L)
            self.recomendados = []
            self.puesto.set("")
            texto = respuestas.tras_llegada(n, L) if orden == "llegada" else respuestas.tras_salida(n, L)
            self.decir("asistente", texto)
            self.ultima = respuestas.Respuesta(texto, L.hora, [n])
            self.mostrar_plano(L.hora, [n])
            self.avisar("Listo. En Unreal la vista quedó en ese puesto.")

        self.en_simulador("poniendo una moto" if orden == "llegada" else "quitando una moto", operar, listo)

    def ver_camaras(self):
        L = self.lectura()
        if not L.escena:
            self.avisar("Todavía no hay ninguna lectura de las cámaras.")
            return
        try:
            imagenes = [Image.open(io.BytesIO(self.sim.imagen(L.escena["ronda"], f"{c}_lectura.jpg")))
                        for c in ("A", "C")]
        except Exception as e:      # noqa: BLE001
            self.avisar(f"No pude traer las imágenes: {e}")
            return
        ventana = tk.Toplevel(self.raiz)
        ventana.title(f"Lo que vieron las cámaras A y C · {L.escena['ronda']}")
        ventana.attributes("-topmost", True)
        ancho = (self.raiz.winfo_screenwidth() - 40) // 2
        self._fotos_camaras = []
        for nombre, img in zip(("Cámara A", "Cámara C"), imagenes):
            marco = ttk.Frame(ventana, padding=4)
            marco.pack(side="left")
            ttk.Label(marco, text=nombre, font=("Segoe UI", 10, "bold")).pack(anchor="w")
            img.thumbnail((ancho, ancho))
            foto = ImageTk.PhotoImage(img)
            self._fotos_camaras.append(foto)
            tk.Label(marco, image=foto, bd=0).pack()
        ttk.Label(ventana, text="Contorno verde: libre · rojo: ocupado · amarillo: sin confirmar",
                  foreground="#5a646e").pack(side="bottom")

    def cerrar(self):
        if self.trabajando:
            self.avisar(f"Espera a que termine: estoy {self.trabajando}.")
            return
        try:
            self.sim.terminar()     # deja el editor como estaba y apaga el servidor del panel
        except Exception:           # noqa: BLE001 - sin servidor no hay nada que devolver
            pass
        self.raiz.destroy()

    # --- carga -------------------------------------------------------------------------------------------------
    def preparar_voz(self):
        try:
            self.voz = voz.Voz()
            if not self.voz.en_espanol:
                self.avisar(f"No hay una voz en español en Windows; leo con {self.voz.nombre}. "
                            "Se instala en Configuración > Hora e idioma > Voz.")
        except Exception as e:
            self.voz = None
            self.avisar(f"No pude usar la voz de Windows ({e}); las respuestas solo se escriben.")

    def cargar_en_fondo(self):
        lenguaje.entender("hola")             # carga spaCy antes de la primera pregunta
        try:
            oyente, mensaje = voz.Oyente(), None
        except Exception as e:
            oyente, mensaje = None, str(e)
        self.resultados.put((self.voz_lista, (oyente, mensaje)))

    def voz_lista(self, oyente, mensaje):
        self.oyente = oyente
        if oyente is None:
            self.avisar(f"Sin reconocimiento de voz: {mensaje} Puedes escribir la pregunta.")
        elif self.estado.cget("text").startswith("Cargando"):
            nombre = self.voz.nombre.split(" - ")[0] if self.voz else "sin voz"
            self.avisar(f"Listo. Voz: {nombre}. Barra espaciadora: hablar (fuera de la caja de texto; Esc sale de ella).")

    def revisar_resultados(self):
        try:
            while True:
                funcion, argumentos = self.resultados.get_nowait()
                funcion(*argumentos)
        except queue.Empty:
            pass
        if self.voz and self.voz.hablando():
            self.callado_hasta = time.monotonic() + MARGEN_VOZ
        self.raiz.after(100, self.revisar_resultados)

    # --- conversación continua ---------------------------------------------------------------------------------
    def cambio_continua(self):
        if not self.continua.get():
            if self.oyente is not None:
                self.oyente.detener_siempre()
            self.hablar.state(["!disabled"])
            self.hablar.configure(text="Mantén para hablar")
            self.avisar("Conversación continua apagada: mantén «Hablar» o la barra espaciadora para preguntar.")
            return
        if self.oyente is None:
            self.continua.set(False)
            self.avisar("El reconocimiento de voz no está listo; prueba en un momento.")
            return
        try:
            self.oyente.escuchar_siempre(
                al_oir=lambda texto: self.resultados.put((self.oido_continuo, (texto,))),
                callado=lambda: time.monotonic() < self.callado_hasta,
                al_fallar=lambda e: self.resultados.put((self.fallo_continua, (e,))))
        except voz.SinMicrofono as e:
            self.continua.set(False)
            self.avisar(str(e))
            return
        self.hablar.configure(text="Escucho sin parar")
        self.hablar.state(["disabled"])
        self.avisar("Conversación continua: pregunta cuando quieras. Mientras hablo no escucho; la barra espaciadora "
                    "me hace callar.")

    def oido_continuo(self, texto):
        """Una frase oída en la conversación continua. Lo que no parece una pregunta (ruido, gente hablando cerca)
        no se contesta: solo se muestra abajo."""
        if not self.continua.get():
            return
        if lenguaje.entender(texto).intencion == "desconocida":
            self.avisar(f"Oí «{texto}», pero no parece una pregunta para mí.")
            registrar("preguntas.txt", f"{datetime.now().isoformat(timespec='seconds')}\tvoz continua (ignorada)\t"
                                       f"desconocida\t{texto}")
            return
        self.preguntar(texto, "voz continua")

    def fallo_continua(self, error):
        self.continua.set(False)
        self.cambio_continua()
        self.avisar(f"Se cortó la escucha continua ({error}). Puedes volver a encenderla.")

    # --- escuchar ----------------------------------------------------------------------------------------------
    def tecla_espacio(self, evento):
        if isinstance(evento.widget, (tk.Entry, ttk.Entry)):
            return None
        if self.continua.get():                 # en la conversación continua la barra solo hace callar a la voz
            if self.voz:
                self.voz.callar()
            return "break"
        if self.oyente is not None and not self.oyente.grabando:   # Windows repite la tecla mientras se mantiene
            self.empezar_a_oir()
        return "break"

    def soltar_espacio(self, evento):
        if isinstance(evento.widget, (tk.Entry, ttk.Entry)):
            return None
        if not self.continua.get():
            self.terminar_de_oir()
        return "break"

    def empezar_a_oir(self):
        if self.oyente is None:
            self.avisar("El reconocimiento de voz no está listo; puedes escribir la pregunta.")
            return
        if self.oyente.grabando or self.continua.get():
            return
        if self.voz:
            self.voz.callar()
        try:
            self.oyente.empezar()
        except voz.SinMicrofono as e:
            self.avisar(str(e))
            return
        self.hablar.configure(text="Escuchando… suelta para preguntar")
        self.avisar("Escuchando…")

    def terminar_de_oir(self):
        if self.oyente is None or not self.oyente.grabando:
            return
        self.hablar.configure(text="Mantén para hablar")
        self.avisar("Entendiendo…")
        threading.Thread(target=self._transcribir, daemon=True).start()

    def _transcribir(self):
        try:
            texto = self.oyente.terminar()
        except Exception as e:
            texto = ""
            self.resultados.put((self.avisar, (f"Falló el reconocimiento: {e}",)))
        self.resultados.put((self.preguntar, (texto, "voz")))

    # --- preguntar y responder ---------------------------------------------------------------------------------
    def preguntar_escrito(self):
        texto = self.caja.get().strip()
        if texto:
            self.caja.delete(0, "end")
            self.preguntar(texto, "texto")

    def preguntar(self, texto, origen):
        consulta = lenguaje.entender(texto)
        self.decir("tu", texto if texto else "(no se oyó nada)")
        self.mostrar_pasos(consulta)
        momento = datetime.now().isoformat(timespec="seconds")
        registrar("preguntas.txt", f"{momento}\t{origen}{'/simulador' if self.sim else ''}\t{consulta.intencion}\t"
                                   f"{texto}")
        if self.sim is not None and texto.strip() and self._atender_en_simulador(consulta):
            return
        self.responder(consulta)

    def responder(self, consulta):
        r = respuestas.responder(consulta, self.lecturas, self.hora.get(), simulador=self.sim is not None)
        self.decir("asistente", r.texto)
        self.hora.set(r.hora)
        self.ultima = r
        self.mostrar_plano(r.hora, r.resaltar, r.rutas)
        if consulta.intencion == "recomendar" and r.rutas:
            self.recomendados = list(r.rutas)
            if self.sim is not None:
                self.puesto.set(str(r.rutas[0][1]) if len(r.rutas) == 1 else "")
        self.avisar("Listo.")

    def _atender_en_simulador(self, c):
        """Lo que en el simulador necesita a Unreal: llegadas, salidas y otra hora. True si ya quedó atendido."""
        if c.intencion in ("llegada", "salida"):
            self.orden_moto(c.intencion, c.puesto if c.puesto is not None else self._puesto_elegido())
            return True
        if self.lectura().hora == "--:--":
            self.decir("asistente", "Todavía no he mirado el lote con las cámaras; dame un momento.")
            return True
        if c.intencion not in CON_HORA:
            return False
        hora = clima = None
        if c.hora_pedida is not None:
            hora = f"{c.hora_pedida % 24:02d}:{c.minutos:02d}"
            if not HORA_MIN <= hora <= HORA_MAX:
                self.decir("asistente", "En el simulador la escena va de las 5 y media de la mañana a las 10 y media "
                                        "de la noche.")
                return True
            if hora == self.lectura().hora:
                hora = None
        if c.cambiar_clima and c.clima and c.clima != self.lectura().escena["clima"]:
            clima = c.clima
        if hora is None and clima is None:
            return False
        if self.trabajando:
            self.avisar(f"Espera: estoy {self.trabajando}.")
            return True
        cambio = " y ".join(([f"a {respuestas.hora_texto(hora)}"] if hora else []) +
                            ([CLIMA_CON[clima]] if clima else []))
        self.decir("asistente", f"Pongo la escena {cambio} y miro con las cámaras.")
        self.aplicar_escena(hora=hora or self.lectura().hora, clima=clima,
                            al_terminar=lambda L: self.responder(c))
        return True

    def cambio_hora(self):
        self.ultima = None
        self.mostrar_plano(self.hora.get())

    def clic_plano(self, evento):
        n = lote.puesto_en(self.lectura(), evento.x, evento.y, self.alto_plano)
        if n is None:
            return
        p = self.lectura().puesto(n)
        if self.sim is not None:
            self.puesto.set(str(n))
        self.mostrar_plano(self.hora.get(), [n])
        self.avisar(f"Puesto {n}, {lote.nombre_fila(p['zona'])}: {lote.NOMBRE_ESTADO[p['estado']]}.")

    # --- mostrar -----------------------------------------------------------------------------------------------
    def mostrar_plano(self, hora, resaltar=(), rutas=()):
        imagen = lote.dibujar(self.lecturas[hora], resaltar, rutas, alto=self.alto_plano)
        self._foto = ImageTk.PhotoImage(imagen)
        self.plano.configure(image=self._foto)

    def decir(self, quien, texto, hablar=True):
        self.charla.configure(state="normal")
        self.charla.insert("end", ("Tú" if quien == "tu" else "Asistente") + "\n", "quien")
        self.charla.insert("end", texto + "\n\n", quien)
        self.charla.configure(state="disabled")
        self.charla.see("end")
        if quien == "asistente" and hablar and self.voz and self.leer_en_voz.get():
            self.voz.hablar(texto)

    def mostrar_pasos(self, c):
        def lista(xs):
            return " · ".join(xs) if xs else "-"
        puntos = sorted(((p, i) for i, p in c.puntajes.items() if p > 0), reverse=True)
        datos = [f"{nombre}: {valor}" for nombre, valor in (("puesto", c.puesto), ("entrada", c.entrada),
                                                             ("hora", c.hora), ("fila", c.fila)) if valor is not None]
        if self.sim is not None and c.hora_pedida is not None:
            datos = [d for d in datos if not d.startswith("hora")] + [f"hora: {c.hora_pedida:02d}:{c.minutos:02d}"]
        lineas = [
            f"1. Palabras:         {lista(c.tokens)}",
            f"2. Sin las de parada: {lista(c.sin_parada)}",
            f"3. Lemas:            {lista(c.lemas)}",
            f"4. Conceptos:        {lista(c.conceptos)}",
            f"5. Puntajes:         {lista([f'{i} {p}' for p, i in puntos])}",
            f"6. Intención:        {c.intencion}" + (f"   ({', '.join(datos)})" if datos else ""),
        ]
        if c.hora_aproximada and self.sim is None:
            lineas.append(f"   No hay lectura a las {c.hora_pedida}; se usó la de las {c.hora}.")
        self.pasos.configure(state="normal")
        self.pasos.delete("1.0", "end")
        self.pasos.insert("1.0", "\n".join(lineas))
        self.pasos.configure(state="disabled")

    def avisar(self, texto):
        self.estado.configure(text=texto)

    def error(self, tipo, valor, rastro):
        registrar("errores.txt", "".join(traceback.format_exception(tipo, valor, rastro)))
        self.avisar(f"Algo falló ({valor}). Quedó anotado en registro/errores.txt; puedes seguir preguntando.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--simulador", action="store_true", help="conectado al simulador de Unreal (panel_demo.py)")
    ap.add_argument("--url", default=None, help="dirección del servidor del panel (por defecto, 127.0.0.1:8765)")
    args = ap.parse_args()
    sim = None
    if args.simulador:
        import simulador
        sim = simulador.Simulador(args.url or simulador.URL)
    raiz = tk.Tk()
    if sim is None:
        try:
            raiz.state("zoomed")
        except tk.TclError:
            pass
    Ventana(raiz, sim)
    raiz.mainloop()


if __name__ == "__main__":
    main()
