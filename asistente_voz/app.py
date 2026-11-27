"""Asistente de voz del parqueadero de motos: preguntas por voz o escritas, respuestas habladas y el plano del lote.

    .venv\\Scripts\\pythonw.exe app.py      (o Iniciar.bat)
"""
import queue
import threading
import tkinter as tk
import traceback
from datetime import datetime
from pathlib import Path
from tkinter import ttk

from PIL import ImageTk

import lenguaje
import lote
import respuestas
import voz

AQUI = Path(__file__).resolve().parent
REGISTRO = AQUI / "registro"
FUENTE = ("Segoe UI", 10)
SALUDO = ("Hola. Pregúntame por el parqueadero: si hay cupo, cómo está un puesto, dónde parquear si entras por la "
          "entrada 1 o la 2, cuántas motos hay o cómo estaba a otra hora. Mantén presionado «Hablar» (o la barra "
          "espaciadora) mientras preguntas, o escribe abajo.")
EJEMPLOS = "Prueba: «¿hay cupo?» · «¿dónde parqueo si entro por la entrada 2?» · «¿cómo está el puesto 120?»"


def registrar(archivo, linea):
    try:
        REGISTRO.mkdir(exist_ok=True)
        with open(REGISTRO / archivo, "a", encoding="utf-8") as f:
            f.write(linea.rstrip("\n") + "\n")
    except OSError:
        pass


class Ventana:
    def __init__(self, raiz):
        self.raiz = raiz
        self.lecturas = lote.cargar()
        self.hora = tk.StringVar(value=lote.HORAS[-1])
        self.leer_en_voz = tk.BooleanVar(value=True)
        self.oyente = None
        self.voz = None
        self.resultados = queue.Queue()      # lo que mandan los hilos: (función, argumentos)
        self.ultima = None                   # última respuesta, para redibujar si cambia la hora a mano
        self.alto_plano = max(520, min(880, raiz.winfo_screenheight() - 130))

        raiz.title("Asistente del parqueadero de motos")
        raiz.configure(bg="#fafaf8")
        raiz.report_callback_exception = self.error
        estilo = ttk.Style()
        estilo.configure(".", font=FUENTE)
        estilo.configure("Hablar.TButton", font=("Segoe UI", 12, "bold"), padding=10)

        self.plano = tk.Label(raiz, bg="#fafaf8")
        self.plano.pack(side="left", anchor="n", padx=(8, 0), pady=8)
        derecha = ttk.Frame(raiz, padding=10)
        derecha.pack(side="left", fill="both", expand=True)

        fila = ttk.Frame(derecha)
        fila.pack(fill="x")
        ttk.Label(fila, text="Lectura del lote:").pack(side="left")
        for h in lote.HORAS:
            ttk.Radiobutton(fila, text=h, value=h, variable=self.hora, command=self.cambio_hora,
                            takefocus=0).pack(side="left", padx=4)
        ttk.Checkbutton(fila, text="Leer respuestas en voz alta", variable=self.leer_en_voz,
                        takefocus=0).pack(side="right")

        ttk.Label(derecha, text="Conversación", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(10, 2))
        self.charla = tk.Text(derecha, wrap="word", height=14, font=("Segoe UI", 11), relief="flat",
                              bg="white", padx=8, pady=6, state="disabled", takefocus=0)
        self.charla.pack(fill="both", expand=True)
        self.charla.tag_configure("tu", foreground="#1e5adc", font=("Segoe UI", 11, "bold"))
        self.charla.tag_configure("asistente", foreground="#16222b")
        self.charla.tag_configure("quien", font=("Segoe UI", 9), foreground="#5a646e")

        ttk.Label(derecha, text="Cómo lo entendí", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(10, 2))
        self.pasos = tk.Text(derecha, wrap="word", height=8, font=("Consolas", 10), relief="flat", bg="#f0f3f6",
                             padx=8, pady=6, state="disabled", takefocus=0)
        self.pasos.pack(fill="x")

        abajo = ttk.Frame(derecha)
        abajo.pack(fill="x", pady=(10, 0))
        self.hablar = ttk.Button(abajo, text="Mantén para hablar", style="Hablar.TButton", takefocus=0)
        self.hablar.pack(side="left")
        self.hablar.bind("<ButtonPress-1>", lambda e: self.empezar_a_oir())
        self.hablar.bind("<ButtonRelease-1>", lambda e: self.terminar_de_oir())
        self.caja = ttk.Entry(abajo, font=("Segoe UI", 12))
        self.caja.pack(side="left", fill="x", expand=True, padx=8, ipady=4)
        self.caja.bind("<Return>", lambda e: self.preguntar_escrito())
        self.caja.bind("<Escape>", lambda e: self.raiz.focus_set())
        ttk.Button(abajo, text="Preguntar", command=self.preguntar_escrito, takefocus=0).pack(side="left")
        self.estado = ttk.Label(derecha, text="Cargando el reconocimiento de voz…", foreground="#5a646e")
        self.estado.pack(anchor="w", pady=(6, 0))
        ttk.Label(derecha, text=EJEMPLOS, foreground="#5a646e").pack(anchor="w")

        raiz.bind_all("<KeyPress-space>", self.tecla_espacio, add="+")
        raiz.bind_all("<KeyRelease-space>", self.soltar_espacio, add="+")

        self.mostrar_plano(lote.HORAS[-1])
        self.decir("asistente", SALUDO, hablar=False)
        self.preparar_voz()
        threading.Thread(target=self.cargar_en_fondo, daemon=True).start()
        self.raiz.after(100, self.revisar_resultados)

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
        self.raiz.after(100, self.revisar_resultados)

    # --- escuchar ----------------------------------------------------------------------------------------------
    def tecla_espacio(self, evento):
        if isinstance(evento.widget, (tk.Entry, ttk.Entry)):
            return None
        if self.oyente is not None and not self.oyente.grabando:   # Windows repite la tecla mientras se mantiene
            self.empezar_a_oir()
        return "break"

    def soltar_espacio(self, evento):
        if isinstance(evento.widget, (tk.Entry, ttk.Entry)):
            return None
        self.terminar_de_oir()
        return "break"

    def empezar_a_oir(self):
        if self.oyente is None:
            self.avisar("El reconocimiento de voz no está listo; puedes escribir la pregunta.")
            return
        if self.oyente.grabando:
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
        r = respuestas.responder(consulta, self.lecturas, self.hora.get())
        self.decir("tu", texto if texto else "(no se oyó nada)")
        self.decir("asistente", r.texto)
        self.hora.set(r.hora)
        self.ultima = r
        self.mostrar_plano(r.hora, r.resaltar, r.rutas)
        self.mostrar_pasos(consulta)
        self.avisar("Listo.")
        momento = datetime.now().isoformat(timespec="seconds")
        registrar("preguntas.txt", f"{momento}\t{origen}\t{consulta.intencion}\t{texto}")

    def cambio_hora(self):
        self.ultima = None
        self.mostrar_plano(self.hora.get())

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
            return " · ".join(xs) if xs else "—"
        puntos = sorted(((p, i) for i, p in c.puntajes.items() if p > 0), reverse=True)
        datos = [f"{nombre}: {valor}" for nombre, valor in (("puesto", c.puesto), ("entrada", c.entrada),
                                                             ("hora", c.hora), ("fila", c.fila)) if valor is not None]
        lineas = [
            f"1. Palabras:         {lista(c.tokens)}",
            f"2. Sin las de parada: {lista(c.sin_parada)}",
            f"3. Lemas:            {lista(c.lemas)}",
            f"4. Conceptos:        {lista(c.conceptos)}",
            f"5. Puntajes:         {lista([f'{i} {p}' for p, i in puntos])}",
            f"6. Intención:        {c.intencion}" + (f"   ({', '.join(datos)})" if datos else ""),
        ]
        if c.hora_aproximada:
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
    raiz = tk.Tk()
    try:
        raiz.state("zoomed")
    except tk.TclError:
        pass
    Ventana(raiz)
    raiz.mainloop()


if __name__ == "__main__":
    main()
