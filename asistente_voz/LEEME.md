# Asistente de voz del parqueadero de motos

Cuarta entrega (procesamiento de lenguaje natural). Se le pregunta al parqueadero **por voz o por escrito** y responde
**hablando**, con el plano del lote visto desde arriba. Funciona **sin internet** y en un portátil normal: no usa
Unreal, ni la tarjeta de video, ni modelos grandes.

Tiene dos modos:

- **Lecturas guardadas** (`Iniciar.bat`, el del portátil): las respuestas salen de las tres lecturas del lote real del
  9 de noviembre de 2026 (07:01, 10:01 y 13:01), hechas por el sistema de puestos libres con las cámaras reales 1 y 3.
- **Simulador** (`AbrirAsistenteSimulador.bat` en la raíz del proyecto, solo en el equipo con Unreal y GPU): el
  asistente es un módulo del simulador. Recomienda un puesto y, cuando la persona dice «ya parqueé», la moto entra a
  ese puesto en Unreal. Las cámaras A y C vuelven a mirar con el modelo de la tercera entrega, el puesto queda ocupado
  (o sin confirmar) y a la siguiente persona ya no se le ofrece. Ver «Con el simulador», más abajo.

El asistente nunca inventa cifras: todo lo que dice sale de lo que leyeron las cámaras.

## Instalar (una sola vez, con internet)

1. Instalar **Python 3.11** desde <https://www.python.org/downloads/release/python-3119/> (marcar
   «Add python.exe to PATH»).
2. Copiar la carpeta `asistente_voz` completa (con `datos/`) al portátil.
3. Doble clic en `Instalar.bat`. Crea el entorno `.venv`, instala los paquetes de `requirements.txt`, el modelo de
   español de spaCy (`es_core_news_sm`) y el modelo de voz de Vosk (`vosk-model-small-es-0.42`, unos 40 MB, en
   `modelos/`). Tarda unos minutos.

Hace falta una voz en español en Windows (por ejemplo, Helena o Sabina). Si no hay, se instala en Configuración → Hora e
idioma → Voz; mientras tanto el asistente lee con la voz que haya y lo avisa.

## Usar (sin internet)

Doble clic en `Iniciar.bat`.

- **Hablar:** mantener presionado «Mantén para hablar» (o la barra espaciadora) mientras se pregunta, y soltar.
- **Conversación continua:** con esa casilla marcada no hace falta el botón: el asistente escucha sin parar y contesta
  cada pregunta en cuanto la persona hace una pausa. Mientras habla no escucha (para no oírse por los parlantes), y la
  barra espaciadora lo hace callar. Lo que oye y no parece una pregunta (ruido, gente conversando cerca) no lo
  contesta: solo lo muestra abajo.
- **Escribir:** la caja de abajo y Enter. Esc saca el cursor de la caja para volver a usar la barra espaciadora.
- **Hora:** los botones 07:01, 10:01 y 13:01 cambian la lectura que se muestra; también cambia sola si la pregunta
  nombra una hora («¿cómo estaba a las diez?»).
- «Leer respuestas en voz alta» se puede apagar.

### Qué se le puede preguntar

| Intención | Ejemplos |
|---|---|
| Cupo | «¿hay cupo?», «¿cuántos puestos libres hay?», «¿cómo está el parqueadero?» |
| Un puesto | «¿el puesto 120 está libre?», «¿está ocupado el trescientos doce?» |
| Dónde parquear | «¿dónde parqueo si entro por la entrada 2?», «¿dónde dejo la moto?, vengo por la izquierda» |
| Motos | «¿cuántas motos hay?», «¿cuántas motos había a la una?» |
| Filas | «¿qué fila tiene más espacio?», «¿cuántos libres hay en la fila cinco?» |
| Hora | «¿cómo estaba a las diez?», «¿y a las ocho?», «¿a qué hora hay más motos?» |
| Motos mal parqueadas | «¿hay motos mal parqueadas?», «¿hay motos en el pasillo?» |
| Cómo lo sabe | «¿qué tan seguro estás?», «¿cómo sabes que está libre?», «¿por qué no confirmaste el puesto 120?», «¿qué puestos no ven las cámaras?» |
| Clima | «¿está lloviendo?», «¿cómo está el clima?»; en el simulador, «pon lluvia», «¿y si llueve?», «¿cómo se ve con llovizna?» |
| Ayuda | «¿qué te puedo preguntar?» |
| Llegada (solo simulador) | «ya parqueé», «ya parqueé en el 312», «llegó una moto al 120», «pon una moto en el puesto 120» |
| Salida (solo simulador) | «se fue la moto del 120», «quita la moto del 120», «ya salí del 312» |

El lote tiene dos entradas: la **1**, por la izquierda, en el pasillo 4 (el de la mitad), y la **2**, por la derecha,
frente a la fila doble 6. Para recomendar, el asistente busca el puesto **libre** más cercano a la entrada. Nunca
recomienda un puesto sin confirmar, y dice cuántos de esos quedan más cerca.

## Con el simulador (equipo del proyecto)

Necesita Unreal, la GPU y el entorno `pipeline\.venv` del proyecto, además del de este asistente. Doble clic en
`AbrirAsistenteSimulador.bat` (en la raíz del proyecto). Abre:

1. Unreal, si no está abierto. Si sale el cuadro «Restaurar paquetes», hay que omitir la restauración.
2. El servidor de la demostración (`pipeline\panel_demo.py --sin-ventana`, en una consola minimizada). Prepara el
   visor de Unreal y arma la escena.
3. El asistente en modo simulador (`app.py --simulador`), a la derecha de la pantalla y encima de Unreal. La casilla
   «Encima de Unreal» lo deja ver por detrás.

Al abrir, espera a que Unreal esté listo y mira el lote con las cámaras: la primera mirada tarda alrededor de un minuto
con el editor ya abierto. Después, cada mirada (escena, captura de A y C, detección y decisión por puesto) tarda de 30
a 60 segundos. Las preguntas se responden en unos 2 s con la última mirada. Solo se vuelve a mirar tras una llegada,
una salida o un cambio de escena, o con «Mirar otra vez».

- **Llega una moto** («ya parqueé» o el botón):
  1. El puesto es el que se dice, el que se toca en el plano o el último recomendado. Si se recomendaron dos, uno por
     cada entrada, el asistente pregunta en cuál se parqueó.
  2. Si en el simulador ese puesto ya tiene moto, o no cabe otra porque una vecina lo invade, lo dice y no hace nada.
  3. Pone la moto, lleva la vista de Unreal a ese puesto y mira con las cámaras.
  4. Dice cómo quedó el puesto: «ya lo ven ocupado», «no lo pueden confirmar» (tampoco se ofrece a nadie) o, si el
     modelo falla, «todavía lo ven libre».
- **Sale una moto** («se fue la moto del 120» o el botón): quita la moto y vuelve a mirar.
- **Otra hora:** «¿hay cupo a las 7 de la noche?» pone la escena a esa hora (de 05:30 a 22:30) y mira. Comparar horas
  no aplica: en el simulador hay una sola lectura, la de ahora.
- **Otro clima:** «pon lluvia», «¿y si llueve?» o «pon el cielo despejado» cambian el clima de la escena (despejado,
  parcialmente nublado, nublado, lluvia ligera o fuerte) y vuelve a mirar. «¿Está lloviendo?» solo pregunta: contesta
  sí o no con el clima de la escena. Lo que se pide por voz no cambia la ocupación, así que no borra las motos puestas a
  mano.
- **Escena del simulador:** la hora, el clima y la ocupación; «Escena nueva» cambia de semilla. Cambiar la ocupación o
  pedir una escena nueva borra las motos puestas a mano.
- **Ver cámaras:** abre lo que vieron las cámaras A y C en la última mirada, con el contorno de cada puesto del color
  de su estado.
- **Verdad del simulador** (en gris, no se dice en voz alta): lo que hay de verdad en la escena y los aciertos, fallas
  y dudas del modelo en esa mirada.

Al cerrar el asistente, el editor vuelve a como estaba (sale del modo inmersivo, quita el supermuestreo y apaga el
tiempo real del visor) y el servidor se apaga. Unreal queda abierto. Al cerrarlo pide «Guardar contenido»: hay que
elegir **No guardar**.

El asistente usa el mismo servidor que la página de la demostración (`AbrirDemo.bat`), así que no se pueden abrir los
dos a la vez.

## Cómo funciona

```
voz ──► texto ──► palabras ──► sin las de parada ──► lemas ──► entidades y conceptos ──► intención ──► respuesta ──► voz + plano
       (Vosk)        (spaCy)        (spaCy)          (spaCy)      (lenguaje.py)        (puntajes)   (respuestas.py)  (SAPI, lote.py)
```

1. **Voz a texto** (`voz.py`): Vosk con el modelo pequeño de español, sin internet. El reconocedor queda limitado a
   las 584 palabras que usa el asistente (sacadas del vocabulario del propio modelo). Así no confunde «hay cupo» con
   «hay chupa», y lo que se diga fuera de ese vocabulario sale como desconocido.
   Con la conversación continua, el audio entra al reconocedor sin parar y Vosk marca el final de cada frase cuando
   le sigue un silencio.
2. **Tokens, palabras de parada y lemas** (`lenguaje.py`, con spaCy `es_core_news_sm`): se ven en el panel «Cómo lo
   entendí».
3. **Entidades**: número de puesto («ciento veinte» → 120), entrada («entrada dos», «la segunda», «por la
   izquierda»), hora («a la una» → 13:00) y fila. Se buscan **antes** de quitar las palabras de parada, porque spaCy
   cuenta como palabras de parada «dónde», «cuántos» y los números («dos», «diez»). En el simulador también se busca
   el clima («lluvia», «llovizna», «nublado») y si se pide verlo («pon», «¿y si…?», «con…»).
4. **Intención** por clasificación de texto con palabras clave: cada palabra se lleva a un concepto (sinónimos y
   formas del verbo: cupo, espacio, lugar y sitio → PUESTO; parqueo, estaciono y dejo → PARQUEAR) y cada intención
   suma los puntos de sus reglas. Gana la de más puntos; con menos de 2 queda «desconocida».
5. **Respuesta** (`respuestas.py`) con las cifras de la lectura. **Voz** con la de Windows (SAPI). Una respuesta
   nueva corta la anterior, y la ventana no se congela mientras habla.
6. **Plano** (`lote.py`): los 364 puestos con su estado, las dos entradas y, en azul, el puesto recomendado con la
   línea desde la entrada.

Cada pregunta queda anotada en `registro/preguntas.txt` (fecha, voz o texto, intención y texto), para ver después
qué palabras usa la gente.

## Archivos

| Archivo | Qué hace |
|---|---|
| `app.py` | La ventana (Tkinter); con `--simulador`, conectada al simulador |
| `lenguaje.py` | Entender la pregunta: tokens, palabras de parada, lemas, entidades, conceptos e intención |
| `respuestas.py` | Armar la respuesta con los datos de la lectura (y, en el simulador, tras una llegada o salida) |
| `lote.py` | Cargar las lecturas, recomendar el puesto más cercano a cada entrada y dibujar el plano |
| `simulador.py` | Cliente del servidor de la demostración: escena, motos, vista de Unreal y lecturas (solo biblioteca estándar) |
| `voz.py` | Micrófono → texto (Vosk) y texto → voz (SAPI) |
| `datos/` | Geometría de los 364 puestos y las tres lecturas |
| `exportar_datos.py` | Vuelve a sacar `datos/` del proyecto (solo en el equipo del proyecto; el portátil no lo necesita) |
| `tests/` | 57 pruebas: `.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"` (unos 11 s, sin micrófono ni Unreal) |
| `evaluar.py` | Evaluación con 40 frases nuevas, escritas y dichas por la voz de Windows; escribe `evaluacion.json` |

## Si algo falla

- **«No encuentro un micrófono que funcione»**: conectar el micrófono y volver a abrir. Mientras tanto se puede
  escribir.
- **«Falta el modelo de voz»**: correr `Instalar.bat` con internet.
- **No suena**: revisar el volumen y que «Leer respuestas en voz alta» esté marcado.
- **Otros errores**: quedan en `registro/errores.txt` y la ventana sigue funcionando.
