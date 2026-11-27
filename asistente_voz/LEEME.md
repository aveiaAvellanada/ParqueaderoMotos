# Asistente de voz del parqueadero de motos

Cuarta entrega (procesamiento de lenguaje natural). Se le pregunta al parqueadero **por voz o por escrito** y responde
**hablando**, con el plano del lote visto desde arriba. Funciona **sin internet** y en un portátil normal: no usa
Unreal, ni la tarjeta de video, ni modelos grandes.

Las respuestas salen de las tres lecturas del lote real del 9 de noviembre de 2026 (07:01, 10:01 y 13:01), hechas por
el sistema de puestos libres con las cámaras reales 1 y 3. El asistente nunca inventa cifras: todo lo que dice sale de
la lectura de esa hora.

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
| Ayuda | «¿qué te puedo preguntar?» |

El lote tiene dos entradas: la **1**, por la izquierda, en el pasillo 4 (el de la mitad), y la **2**, por la derecha,
frente a la fila doble 6. Para recomendar, el asistente busca el puesto **libre** más cercano a la entrada. Nunca
recomienda un puesto sin confirmar, y dice cuántos de esos quedan más cerca.

## Cómo funciona

```
voz ──► texto ──► palabras ──► sin las de parada ──► lemas ──► entidades y conceptos ──► intención ──► respuesta ──► voz + plano
       (Vosk)        (spaCy)        (spaCy)          (spaCy)      (lenguaje.py)        (puntajes)   (respuestas.py)  (SAPI, lote.py)
```

1. **Voz a texto** (`voz.py`): Vosk con el modelo pequeño de español, sin internet. El reconocedor queda limitado a
   las ~470 palabras que usa el asistente (sacadas del vocabulario del propio modelo). Así no confunde «hay cupo» con
   «hay chupa», y lo que se diga fuera de ese vocabulario sale como desconocido.
2. **Tokens, palabras de parada y lemas** (`lenguaje.py`, con spaCy `es_core_news_sm`): se ven en el panel «Cómo lo
   entendí».
3. **Entidades**: número de puesto («ciento veinte» → 120), entrada («entrada dos», «la segunda», «por la
   izquierda»), hora («a la una» → 13:00) y fila. Se buscan **antes** de quitar las palabras de parada, porque spaCy
   cuenta como palabras de parada «dónde», «cuántos» y los números («dos», «diez»).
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
| `app.py` | La ventana (Tkinter) |
| `lenguaje.py` | Entender la pregunta: tokens, palabras de parada, lemas, entidades, conceptos e intención |
| `respuestas.py` | Armar la respuesta con los datos de la lectura |
| `lote.py` | Cargar las lecturas, recomendar el puesto más cercano a cada entrada y dibujar el plano |
| `voz.py` | Micrófono → texto (Vosk) y texto → voz (SAPI) |
| `datos/` | Geometría de los 364 puestos y las tres lecturas |
| `exportar_datos.py` | Vuelve a sacar `datos/` del proyecto (solo en el equipo del proyecto; el portátil no lo necesita) |
| `tests/` | Pruebas: `.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"` |

## Si algo falla

- **«No encuentro un micrófono que funcione»**: conectar el micrófono y volver a abrir. Mientras tanto se puede
  escribir.
- **«Falta el modelo de voz»**: correr `Instalar.bat` con internet.
- **No suena**: revisar el volumen y que «Leer respuestas en voz alta» esté marcado.
- **Otros errores**: quedan en `registro/errores.txt` y la ventana sigue funcionando.
