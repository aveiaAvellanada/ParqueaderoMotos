# Asistente de voz del parqueadero — diseño (cuarta entrega: procesamiento de lenguaje natural)

Fecha: 2026-11-26. Revisión en clase: semana del 1 al 4 de diciembre de 2026.

## Intención

El tema de la cuarta entrega es procesamiento de lenguaje natural sobre el mismo proyecto. Hay que poder preguntarle
cosas al sistema por el micrófono y que responda hablando (transcripción del profesor, `transcripciones-bloque-6.md`).
El equipo pidió algo sencillo que se pueda mostrar desde un portátil de gama media, porque en la ciudad hay cortes y la
demostración remota al PC del proyecto no es confiable.

## Metas

- Entender por voz (y también escritas) unas 7 clases de pregunta en español sobre el lote.
- Responder hablando y mostrar el plano del lote desde arriba con lo que se respondió (por ejemplo, el puesto
  recomendado desde una entrada).
- Que se vean los pasos de lenguaje natural de la clase: tokenizar, quitar palabras de parada, lematizar, juntar
  sinónimos y clasificar la pregunta por sus palabras clave.

## No metas

Unreal, video en vivo, correr YOLO en el portátil, modelos de lenguaje grandes, mediciones nuevas, reentrenar.

## Anti-metas

- Que invente cifras: toda cifra sale de una lectura guardada del sistema.
- Que necesite internet o tarjeta gráfica durante la demostración.
- Que recomiende un puesto que el sistema no confirmó libre (sin confirmar o sin cámara).

## Restricciones

- Portátil con Windows de gama media (supuesto: Windows, por la voz en español de SAPI). Sin internet en clase.
- Todo se instala antes, con conexión; después funciona sin ella.
- Nada del texto ni del código menciona herramientas de asistencia.

## Enfoques

| Enfoque | Qué cambia | Decisión |
|---|---|---|
| A. Lenguaje natural clásico: voz a texto, limpieza (tokens, palabras de parada, lemas, sinónimos) y clasificación por palabras clave | Muestra lo de clase, sin internet, rápido, cifras siempre del sistema; entiende solo las preguntas diseñadas | **Elegido**, en su versión simple: palabras clave sobre lemas en lugar de un clasificador entrenado (es la definición de clasificar textos que dio el profesor) |
| B. Modelo de lenguaje grande con el estado del lote como contexto | Entiende cualquier frase, pero es caja negra, necesita internet o GPU y puede inventar cifras | Descartado |
| C. Palabras clave sobre el texto crudo, sin limpieza | Lo más rápido, pero se rompe con variaciones y no muestra lenguaje natural | Descartado |

## Lo decidido con el equipo

- No se usa Unreal: el lote se muestra como plano desde arriba dibujado por un script (364 puestos con su número,
  Norte arriba, colores del sistema: verde libre, rojo ocupado, amarillo sin confirmar, gris sin cámara).
- Datos: las tres lecturas del lote real del 2026-11-09 (07:01, 10:01 y 13:01; `runs/puestos/reales/clip1..3/estado.json`).
- Dos entradas (confirmadas sobre el boceto del plano):
  - **Entrada 1:** lado izquierdo (Oeste), en el pasillo 4, el de la mitad: x = 0, y de 21,54 a 23,74 m.
  - **Entrada 2:** lado derecho (Este), del borde de abajo del pasillo 6 al de arriba del pasillo 7, toda la fila
    doble 6: x = 26,40 m, y de 36,46 a 40,62 m (4,2 m).

## Cómo funciona (decisiones del constructor, se pueden corregir)

1. **Voz a texto:** Vosk con el modelo pequeño en español (sin internet). Se habla mientras se mantiene un botón
   («Hablar») o con la barra espaciadora.
2. **Limpieza:** spaCy con `es_core_news_sm`: minúsculas, tokens, palabras de parada, lemas. Un diccionario propio de
   sinónimos lleva todo a una palabra base (cupo, espacio, lugar, sitio → puesto; motocicleta → moto; parquear,
   estacionar, dejar → parquear). Números escritos con letras se pasan a cifras («ciento veinte» → 120).
3. **Clasificación de la pregunta** por palabras clave sobre los lemas, con un puntaje por intención:
   - `cupo`: cuántos puestos libres hay / ¿hay cupo?
   - `puesto`: ¿el puesto N está libre?
   - `recomendar`: ¿dónde parqueo? (entrando por la entrada 1 o 2; si no dice, responde para las dos)
   - `motos`: ¿cuántas motos hay?
   - `zona`: ¿qué fila tiene más cupo?
   - `hora`: «¿cómo estaba a las diez?» cambia a la lectura de esa hora y la resume
   - `ayuda`: ¿qué te puedo preguntar?
   Si ninguna pasa el umbral: «No te entendí» y unos ejemplos.
4. **Respuesta:** frase armada con las cifras de la lectura activa; se dice en voz alta con la voz en español de
   Windows (pyttsx3 sobre SAPI) y se escribe en la conversación.
5. **Recomendación:** el puesto **libre** más cercano a la entrada caminando por los pasillos (distancia en L desde el
   centro de la entrada). Si los puestos más cercanos no los ve ninguna cámara, lo dice.
6. **Ventana** (Tkinter, viene con Python): plano a la izquierda; a la derecha la conversación, el botón «Hablar»,
   una caja para escribir la pregunta y un selector de hora (07:01, 10:01, 13:01). El plano resalta el puesto
   recomendado con una línea desde la entrada, o el puesto por el que se preguntó.
7. **Registro:** cada pregunta se guarda en un archivo de texto, para mostrar en el informe la frecuencia de palabras
   con y sin palabras de parada (como el ejemplo de clase).

## Dónde vive y cómo se lleva al portátil

- Carpeta autónoma `asistente_voz/` en la raíz: el programa, sus datos (las tres lecturas y la geometría de los 364
  puestos, exportadas una vez), `requirements.txt`, `Instalar.bat` (crea su entorno e instala; con internet) e
  `Iniciar.bat` (abre la ventana; sin internet). Su entorno (`.venv`) y el modelo de Vosk quedan fuera de git.
- Para llevarla: copiar la carpeta, correr `Instalar.bat` una vez con internet y después `Iniciar.bat`.

## Lo que hay que instalar y descargar (pide aprobación)

- Entorno nuevo `asistente_voz/.venv` con Python 3.11 (el del proyecto, `pipeline/.venv`, no se toca).
- Paquetes de pip: vosk, sounddevice, spacy, pyttsx3, pillow.
- Modelos: `vosk-model-small-es-0.42` (~39 MB, alphacephei.com) y `es_core_news_sm` (~13 MB, publicado por spaCy).

## Pruebas

- Frases de ejemplo (unas 30, con variaciones y sinónimos) → intención y datos correctos (número de puesto, entrada,
  hora).
- Recomendación: con la lectura de las 13:01, el puesto que da cada entrada es libre y es el más cercano entre los libres.
- Prueba a mano en este equipo con el micrófono y, antes de clase, en el portátil.

## Lo que queda al constructor

Textos exactos de las respuestas, tamaños y colores de la ventana, umbral de la clasificación y la lista completa de
sinónimos.
