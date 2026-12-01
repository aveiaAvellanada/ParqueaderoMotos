# Demostración de la entrega final: diseño

Fecha: 2026-11-02. Estado: aprobado por Camilo el 2026-11-02.

## 1. Qué es y para qué

En la entrega, la pantalla del PC de Camilo se ve de forma remota con Chrome Remote Desktop y el profesor pide escenas: una hora, un clima, una ocupación, una moto en un lugar, bien o mal puesta. El sistema arma esa escena en Unreal, toma las 3 cámaras, le pregunta al modelo y muestra qué respondió junto a la verdad.

Sirve para demostrar el sistema en marcha con escenas que el profesor elige y que el modelo nunca vio, no solo con números de una tabla.

Camilo no maneja bien Unreal, así que todo se hace desde un panel. Unreal queda como la vista del parqueadero.

Palabras que usa este documento:

- **Panel:** página web local, abierta en una ventana sin barra de navegador, desde la que se maneja todo.
- **Ronda:** una pregunta completa. Se arma la escena, se capturan las 3 cámaras, leen YOLO y la etapa de puestos, y se muestra el resultado.
- **Verdad:** lo que realmente hay en la escena. Se sabe porque el plan de la escena lo dice.
- **Moto mal puesta:** torcida, sobre la línea o salida hacia el pasillo, los tres casos de `motos.poner_torcida`.
- **Puesto invadido:** puesto sin moto propia donde ya no cabe otra, porque la vecina se le metió (sección 5.5).

## 2. Cómo se ve la demostración

1. Se conecta la sesión de Chrome Remote Desktop. Después, Camilo hace doble clic en `AbrirDemo.bat` y espera a que el panel diga "Listo".
2. Unreal ocupa la pantalla, en vista de juego. El panel flota encima, a la derecha, con el mapa de 340 puestos y los controles. Antes de preguntar, el mapa muestra qué puestos tienen moto.
3. Con un clic en el mapa, Unreal salta a ese puesto. Con botones salta a la vista general o a las cámaras A, B y C. Para mostrar solo el parqueadero, el panel se encoge a un mapa pequeño en la esquina.
4. El profesor dice, por ejemplo, "8:30 de la noche, con lluvia, medio lleno". Camilo lo pone en el panel y pulsa **Aplicar escena**. Se ve el cambio en Unreal.
5. El profesor elige un puesto y cómo poner la moto. Camilo hace clic en el puesto, elige la colocación y pulsa **Poner moto**. La moto aparece en Unreal.
6. Camilo pulsa **Preguntar al modelo**. Se ve pasar la vista por las cámaras A, B y C, y el panel muestra el avance.
7. El panel se agranda y muestra lo que vio cada cámara, el voto de cada una sobre ese puesto, el mapa completo, la respuesta y la verdad.
8. Camilo vuelve al parqueadero y sigue con otro pedido. El panel lleva un historial de aciertos, fallas y dudas de la sesión.

## 3. Alcance

### Imprescindible

- Elegir hora, clima y ocupación, y pedir una escena nueva.
- Poner una moto en cualquier puesto, elegido con clic en el mapa o por número, con 4 colocaciones: bien puesta, torcida, sobre la línea o salida hacia el pasillo.
- Quitar una moto de un puesto.
- Poner una moto en un pasillo, con clic en el mapa fuera de los puestos.
- Saltar con la vista de Unreal desde el panel: general, cámaras A, B y C, y puesto elegido.
- Preguntar al modelo y ver respuesta, verdad y las 3 cámaras.
- Historial de la sesión, y abrir rondas guardadas aunque Unreal esté cerrado.
- Arranque con un doble clic y guía de una página para Camilo.
- Video grabado de rondas completas, como respaldo.

### Deseable, solo si sobra tiempo

- Fecha, personas sí o no, desorden del lote sí o no, cantidad de hojas, modelo y color de la moto.
- Apagar una cámara y volver a leer la misma ronda, sin capturar de nuevo (medido en la sección 6).
- Comparar con la ronda anterior de la misma escena: qué puestos cambiaron.

### Fuera de este trabajo

- Reentrenar o reajustar cualquier cosa: YOLO y `pipeline/pesos_puestos.json` no se tocan.
- Generar más imágenes.
- Pixel Streaming, ngrok, servidores TURN, galería pública o publicar el panel en internet.
- Rehacer el parqueadero en 3D para navegador.
- Caminar por el lote con controles propios o recorridos animados. La vista salta por puntos desde el panel. Quien quiera moverse libremente usa clic derecho y WASD en Unreal.
- Que varias personas usen el panel. Lo opera solo Camilo.
- Video en tiempo real. Cada ronda es una foto de cada cámara, no `vigilar_puestos.py`.

### Sería un fracaso si

- El panel esconde o maquilla una falla del modelo. Las fallas y las dudas se muestran tal cual.
- Se presentan como reales datos sintéticos. El panel dice "imágenes sintéticas, medido solo en simulación".
- Camilo tiene que entrar a los menús de Unreal durante la demostración.
- La ruta de captura de la demostración produce imágenes distintas a las del dataset, y el modelo se evalúa en condiciones que nunca se midieron.

## 4. Restricciones

- Todo corre en el PC de Camilo: RTX 4060 con 8 GB, Ryzen 5 3600, 16 GB de RAM. Tiene una sola pantalla de 1920×1080, que Windows presenta como 1536×864 por su escala.
- Se ve por Chrome Remote Desktop, que ya está instalado y con su servicio activo en el PC. Según la [guía de red de Google](https://support.google.com/chrome/a/answer/16364503), la red debe permitir la salida por los puertos 443 y 3478. Prefiere UDP y pasa a TCP si UDP está bloqueado.
- La sesión remota se conecta antes de abrir la demostración, porque el visor se prepara al arrancar. La opción de ajustar el escritorio a la ventana remota queda apagada.
- Python 3.11 de `pipeline/.venv`. No se instala nada nuevo: el servidor usa `http.server` de Python y la ventana se maneja con `ctypes`.
- La página no carga nada de internet, para que funcione aunque falle la red.
- El editor no puede minimizarse, porque el SlateInspector deja de verlo y la exposición se desajusta.
- Unreal se usa por MCP (`Scripts/unreal_mcp.py`, `http://127.0.0.1:8000/mcp`). No se usa el Python del editor. Durante la demostración no hace falta Claude.
- Las horas se limitan a 05:30-22:30, el rango con el que se generó el dataset.
- Semillas desde la 1001: las 1-1000 son el dataset.
- Las mallas de varias motos no se pueden redistribuir (`docs/CREDITOS.md`). Se pueden mostrar en imagen y en pantalla, pero no publicar como archivos.
- Si se publica el video de respaldo, debe llevar los créditos que exigen las licencias.

## 5. Cómo funciona

### 5.1 Piezas

| Archivo nuevo | Qué hace | ¿Necesita Unreal? |
|---|---|---|
| `pipeline/demo_escena.py` | Arma y edita el plan de la escena, y calcula la verdad | No |
| `pipeline/demo_ronda.py` | Aplica el plan, captura, lee y guarda la ronda | Sí, salvo la lectura |
| `pipeline/panel_demo.py` | Servidor local en `127.0.0.1`, ventana del panel, vigilancia del editor | Para las rondas |
| `pipeline/panel/index.html` | La página, en un solo archivo | No |
| `pipeline/verificar_demo.py` | Comprobaciones de la sección 8 | Parte |
| `AbrirDemo.bat` | Abre Unreal si hace falta, el servidor y el panel | Sí |
| `docs/GUIA_DEMO.md` | Guía de una página para Camilo | No |

Se reutiliza, sin copiar:

- `motos.plan_escena`, `motos.poligono_moto`, `motos.separados`, `motos.huella`, `motos.poner_torcida` (sus rangos) e `inclinar`.
- `personas.plan_completo`, `clima.plan_clima`, `clima.aplicar_clima`, `generar_hojas.capas_hojas`.
- `poblar_motos.poblar`, `poblar_personas.poblar_personas`, `generar_hojas.poblar_hojas`.
- `aspecto_camara.degradar`, `anotacion.recortar_captura`, `visor.py`.
- `puestos.leer_puestos`, `puestos.clasificar`, `puestos.motos_fuera`, `puestos.asignar`, `puestos.dibujar_vista`, `puestos.informe`.
- Los parámetros de `evaluar_puestos`: `IMGSZ`, `CONF_GUARDADA`, `MAX_DET`, `PESOS`.

Dos funciones hay que separar, sin cambiar su resultado:

- La captura por cámara de `capturar_dataset.una_escena` (jitter, exposición, mover visor, esperar, capturar, recortar) pasa a una función importable. `capturar_dataset.py` debe seguir haciendo exactamente lo mismo.
- `puestos.leer_puestos` no devuelve los rasgos de cada cámara, y el panel los necesita para mostrar sus votos.

### 5.2 Una ronda

**Aplicar escena** (se ve en Unreal):

1. `demo_escena` parte de `plan_completo(semilla, ocupacion, catalogo)` y le aplica las motos editadas.
2. Se aplican `poblar`, `poblar_personas`, `poblar_hojas` y `aplicar_clima`.

**Preguntar al modelo:**

1. Si la escena cambió desde la última aplicación, se aplica.
2. Espera `ESPERA_ESCENA`, igual que el dataset.
3. Por cada cámara, igual que el dataset y sin máscaras: jitter de ±1° y exposición de ±0,3 EV sorteados con `camara-{semilla}-{c}`, mover el visor, esperar `ESPERA_CAMARA`, capturar y recortar a 1280×720.
4. `aspecto_camara.degradar` y decodificar ese JPEG, para que el modelo reciba lo mismo que recibió en el dataset.
5. YOLO con `IMGSZ` 1280, `CONF_GUARDADA` 0,05 y `MAX_DET` 500.
6. `leer_puestos` y `clasificar`. No se usa `Seguimiento`: una ronda es una sola lectura.
7. `motos_fuera` para las motos fuera de puesto.
8. `demo_escena` calcula la verdad y la calificación.
9. Se guarda todo en `runs/demo/<fecha-hora>_s<semilla>/`: `ronda.json`, las 3 imágenes tal como las vio el modelo, las 3 con cajas y puestos dibujados, y `mapa.png`. `runs/` no va en git.
10. La vista vuelve a la última elegida en el panel. Nada en el código actual lee la posición del visor, así que si Camilo se movió con el ratón, esa posición se pierde.

Solo hay una operación a la vez. Mientras corre, el panel bloquea los botones y muestra los pasos: escena, cámara A, B, C, YOLO, puestos, listo.

### 5.3 Parámetros de la escena

| Control | Va a | Nota |
|---|---|---|
| Nueva escena | semilla siguiente, desde la 1001 | Cambia motos, personas y hojas |
| Hora | `plan_clima(semilla, hora=...)` | 05:30-22:30 |
| Clima | `plan_clima(semilla, clima=...)` | Los 5 de `CLIMAS` |
| Ocupación | `plan_escena(semilla, ocupacion)` | 0-100 %. Cambiarla rehace las motos, y el panel lo avisa si hay motos puestas a mano |
| Fecha | `plan_clima(semilla, fecha=...)` | Deseable |

Cambiar hora o clima no cambia las motos, porque cada plan tiene su propio sorteo. Eso permite repetir la misma escena de día y de noche.

Las motos hechas a mano se guardan aparte, como una lista de cambios sobre el plan base. Se conservan al cambiar hora o clima y se borran con **Nueva escena** o al cambiar la ocupación.

### 5.4 Poner una moto

La colocación usa valores fijos, dentro de los rangos que el modelo vio en el dataset (`poner_torcida`):

| Colocación | Estado en el plan | A lo largo | A lo ancho | Giro |
|---|---|---|---|---|
| Bien puesta | `puesto` | 0 | 0 | 0 |
| Torcida | `mal_puesta`, `torcida` | 0 | 0 | ±22°, a elegir |
| Salida hacia el pasillo | `mal_puesta`, `afuera` | −75 cm | 0 | 0 |
| Sobre la línea | `mal_puesta`, `sobre_linea` | 0 | ±40 cm, lado a elegir | 0 |
| En el pasillo | `pasillo` | clic en el mapa | | según el pasillo o la franja oeste |

Reglas:

- La moto toma el actor de su puesto (`id` = número de puesto). En un pasillo toma un actor libre de `ACTORES_LIBRES`, y si no hay ninguno se libera uno quitando una moto de esos puestos, como hace `agregar_desorden`.
- Si el puesto ya tenía moto, se reemplaza.
- Si la moto nueva choca con otra (se comprueba con `poligono_moto` y `separados`), se quita la otra y el panel lo dice: "se quitó la moto del puesto 124 para que cupiera".
- Modelo, color e inclinación salen al azar con la semilla, salvo que el panel los elija (deseable).
- Las personas no se recalculan. Solo se quitan la que choque con la moto nueva y la que estuviera con una moto que se quitó.

### 5.5 Calificación

`evaluar_puestos.py` no cambia, y sus números siguen siendo comparables. Esta regla existe solo para calificar en el panel.

Hoy, la verdad dice que una moto ocupa solo su propio puesto. Una moto sobre la línea tapa además parte del vecino, y eso importa si la pregunta es cuántos puestos sirven de verdad. Por eso cada puesto tiene una de tres verdades:

- **Ocupado:** tiene su moto (estado `puesto` o `mal_puesta`).
- **Invadido:** no tiene moto, pero ya no cabe otra.
- **Libre:** no tiene moto y cabe otra.

Para saber si cabe, se prueba una moto de referencia de 195×65 cm en varias posiciones dentro del puesto, con las holguras de `motos.cabe` (5 cm a los lados y 10 cm adelante y atrás). Si no hay ninguna posición sin chocar con la caja completa de otra moto, no cabe.

Se eligió 195×65 porque, en las 201 escenas de validación:

- Deja ocupado el puesto de las 1858 motos mal puestas, en los 3 tipos. Con 180×50 quedaban 36 motos sobre la línea cuyo puesto parecía libre.
- Solo 6 de los 234 puestos invadidos tienen una moto bien puesta como la más cercana. Con 200×75 eran 22 de 376: motos normales con espejos anchos marcando al vecino.

Calificación de cada puesto:

| Verdad | Dice ocupado | Sin confirmar | Dice libre |
|---|---|---|---|
| Ocupado o invadido | Acierto | Duda | Falla |
| Libre | Falla | Duda | Acierto |

Una duda no cuenta como acierto ni como falla, y el historial la cuenta aparte.

Una moto puesta en el pasillo se califica con `motos_fuera`: acierto si dice que hay una moto a 3 m o menos (`CERCA_FUERA`), y falla si no.

### 5.6 Qué muestra el panel

Antes de preguntar, el mapa muestra la verdad: qué puestos tienen moto y cuáles de ellas se pusieron a mano. Hace falta para elegir dónde poner o quitar. Queda claro en pantalla que ese mapa es el plan, no lo que dijo el modelo.

Después de preguntar, el resultado muestra:

- **Respuesta sobre el puesto elegido:** dice ocupado, libre o sin confirmar, con su probabilidad, la verdad y la calificación.
- **Vecinos:** si hay puestos invadidos, su lectura y su calificación.
- **Cada cámara:** imagen con cajas y puestos dibujados, y su voto sobre ese puesto. El voto sale de `rasgos[k] @ pesos["votos"][1:]`: positivo apunta a ocupado y negativo a libre. Si la cámara no cubre el puesto, se dice.
- **Lote:** libres estimados, seguros y sin confirmar, motos y motos fuera de puesto (`puestos.informe`), con la verdad al lado.
- **Mapa:** colores y orientación iguales a `puestos.dibujar_mapa`, que es el mapa que Camilo mostró, con los fallos marcados.
- **Cuántas cámaras ven cada puesto:** se ve al pasar sobre el puesto. Con la calibración fija, 55 puestos los ve una sola cámara, 116 dos y 169 las tres.
- **Aviso fijo:** "imágenes sintéticas; escena nueva, nunca usada para entrenar".

### 5.7 La vista de Unreal y las ventanas

El panel no puede ir al lado de Unreal. Encoger el visor reduce la captura: `recortar_captura` la reescala a 1280×720, y con un visor de la mitad de ancho el aumento sería cerca de 1,8×, cuando en el dataset estuvo cerca de 1×. Por eso:

- Unreal queda maximizado.
- La ventana del panel flota encima con `SetWindowPos(HWND_TOPMOST)` por `ctypes`. Se abre con Edge en modo app (`--app=...`), que ya está instalado en el PC.
- Chrome Remote Desktop muestra el escritorio completo, así que se ven Unreal y el panel juntos.

El lote mide 26,4 × 45,3 m, así que el mapa es alto y angosto. A toda la altura de la pantalla mide cerca de 480 px de ancho, y cada puesto queda de unos 18 × 38 px. Por eso el panel tiene tres tamaños:

| Tamaño | Cuándo | Contenido |
|---|---|---|
| Mapa pequeño | Mostrar el parqueadero | Mapa en la esquina, como lo pidió Camilo. Sus puestos son muy pequeños para elegir con precisión |
| Preparación | Armar la escena | Mapa grande y controles al lado, cubriendo cerca del 40 % derecho de la pantalla |
| Resultado | Después de preguntar | Casi toda la pantalla |

El editor muestra sus propios paneles alrededor del visor. Hay que probar el modo inmersivo (F11 en el visor; `visor.alternar_vista_juego` ya envía teclas así), que deja solo la vista. Si cambia la lectura o no se puede activar, se mantiene el editor normal y el panel tapa los paneles laterales.

Al empezar, el servidor deja el visor en vista de juego, FOV 102°, 100 % de pantalla y tiempo real, y oculta los marcadores de puestos, como hace `preparar_visor`. Al cerrar, devuelve la vista normal y los marcadores.

Como `vigilar_editor.ps1` solo corre mientras hay una captura, el servidor hace lo mismo por su cuenta: restaura el editor si se minimiza y evita que el equipo se suspenda.

### 5.8 Cuando algo falla

| Qué falla | Qué hace el panel |
|---|---|
| Unreal no responde al arrancar | Dice "Unreal no responde". Si Unreal muestra "Restaurar paquetes", indica omitirlo |
| Unreal se cae en una ronda | Dice que la ronda no terminó y no muestra resultado parcial. Las rondas guardadas siguen disponibles |
| No hay memoria de video | Reintenta YOLO en el procesador y avisa |
| Se corta Chrome Remote Desktop | Unreal y el panel siguen corriendo en el PC. Se vuelve a conectar, y si no se puede, queda el video de respaldo |
| Se abre sin Unreal | Modo historial: abre rondas guardadas |

Las rondas del ensayo quedan guardadas y sirven como respaldo adicional.

## 6. Qué se puede esperar del modelo

Medido el 2026-11-02 en las 201 escenas de validación, con el modelo y los pesos actuales, sin tocar el conjunto de prueba. Las escenas de validación traen su propio desorden: el caso exacto de "una sola moto en un lote vacío" no está medido por separado.

| Ocupación del lote | Caso | Dice ocupado | Sin confirmar | Dice libre |
|---|---|---:|---:|---:|
| Casi vacío, menos de 15 % | Bien puesta | 91,0 % | 6,6 % | 2,4 % |
| | Mal puesta | 47,8 % | 25,6 % | 26,7 % |
| | Puesto vacío | 0,1 % | 3,4 % | 96,5 % |
| Intermedio | Bien puesta | 92,8 % | 6,4 % | 0,8 % |
| | Mal puesta | 64,1 % | 22,8 % | 13,2 % |
| | Puesto vacío | 1,6 % | 7,7 % | 90,6 % |
| Casi lleno, 85 % o más | Bien puesta | 96,9 % | 2,9 % | 0,1 % |
| | Mal puesta | 84,2 % | 14,4 % | 1,5 % |
| | Puesto vacío | 12,4 % | 31,6 % | 56,0 % |

Puestos invadidos: 234 casos, 1,16 por escena. Hoy se leen 14,1 % ocupados, 22,2 % sin confirmar y 63,7 % libres.

Por tipo de moto mal puesta, en todas las ocupaciones, dice ocupado: torcida 86,1 %, sobre la línea 72,8 %, salida hacia el pasillo 67,1 %.

Motos parqueadas en un pasillo: encuentra el 67,1 % a 3 m o menos. Es un promedio de dos zonas muy distintas: 233 de 257 (90,7 %) con y entre 5 y 35 m, y 32 de 138 (23 %) en los extremos del lote. Ver la comprobación final en la sección 7.

Con una cámara apagada:

| Cámaras | Acierto decidiendo en todos | Sin confirmar | Puestos sin ninguna cámara |
|---|---:|---:|---:|
| A, B y C | 96,80 % | 6,28 % | 0 |
| Sin A | 92,30 % | 15,13 % | 25 |
| Sin B | 92,18 % | 17,67 % | 32 |
| Sin C | 96,45 % | 6,95 % | 0 |

Qué significa esto para la demostración:

- **Bien puesta** es el caso fuerte en cualquier ocupación.
- **Mal puesta en un lote casi vacío** es el caso débil: cerca de una de cada cuatro sale libre. Como no se reentrena nada, seguirá así.
- **Sacar una moto de un lote casi lleno** también es débil: el puesto vacío sale libre solo el 56 % de las veces.
- **Un puesto invadido** normalmente se lee libre. Esa falla se verá si el profesor pone una moto sobre la línea.
- **Guion recomendado:** empezar con ocupación de 40 a 70 %, una moto bien puesta y después una torcida. Dejar el caso difícil para el final y decir antes que el sistema puede responder "sin confirmar". El panel no bloquea ningún caso.

## 7. Prueba de factibilidad, antes de construir

Con el editor abierto y scripts temporales. Es el primer trabajo, porque estas respuestas pueden cambiar el diseño.

| # | Pregunta | Cómo se mide | Pasa si | Si no pasa |
|---|---|---|---|---|
| 1 | ¿Cuánto tarda una ronda? | 5 escenas, con cada paso cronometrado | 30 s o menos | Hasta 45 s se acepta con barra de avance. Más que eso, se replantea el guion |
| 2 | ¿Alcanza la memoria de video? | Pico de `nvidia-smi` con Unreal en tiempo real, YOLO y Chrome Remote Desktop conectado. Hoy, sin Unreal, ya hay 1,8 GB en uso | Sin errores de memoria y sin que Unreal se caiga | YOLO en el procesador, midiendo cuánto tarda |
| 3 | ¿Afecta la ventana encima? | Misma escena con y sin el panel encima | Misma imagen, salvo el ruido del render | Ocultar el panel mientras se captura |
| 4 | ¿Las imágenes son iguales a las del dataset? | 10 semillas de validación, por la ruta nueva y empezando desde una vista libre, no desde la cámara C. Con el editor normal y con el modo inmersivo | La lectura no difiere en más de 1 punto de acierto del resultado sobre las imágenes del dataset de esas semillas | Revisar la exposición automática al saltar de vista y el tamaño del visor |
| 5 | ¿Aguanta? | 10 rondas seguidas | Sin intervenir a mano | Corregir antes de seguir |
| 6 | ¿Afecta la conexión remota? | Sesión conectada desde otro equipo o celular: se repite la prueba 4, y se corta y reconecta en plena ronda | Mismo tamaño del visor que sin conexión, diferencia de 1 punto o menos, y la ronda termina aunque se corte | Revisar la opción de ajustar el escritorio. Si el tamaño sigue cambiando, fijarlo antes de arrancar |

La prueba 4 importa porque el dataset siempre pasó de una cámara a otra, y en la demostración se llega desde cualquier vista: la exposición automática podría no alcanzar a ajustarse con la misma espera.

La prueba 6 importa porque Chrome Remote Desktop tiene una opción para ajustar el escritorio al tamaño de la ventana remota. No encontré confirmación de si cambia la resolución en un PC con Windows. Si la cambia, también cambian el tamaño del visor y la nitidez de las capturas.

### Resultados del 2026-11-02

| # | Resultado | ¿Pasa? |
|---|---|---|
| 1 | 14,4 s de media en modo inmersivo (14,3 con el editor normal): aplicar 6,0, espera 2,5, cámaras 4,7, YOLO 0,9 y puestos 0,3 | Sí |
| 2 | Pico de 4776 MiB de 8188 en modo inmersivo, sin sesión remota (4016 con el editor normal) | Falta repetirla con la sesión remota |
| 3 | `d0` = 0,437 y `d1` = 0,501 | Sí |
| 4 | Editor normal, visor 1523×808 y FOV 102: 95,53 % frente a 95,38 % del dataset, 0,15 puntos. Modo inmersivo, visor 1920×980 y FOV 104: 95,71 % frente a 95,38 %, 0,32 puntos | Sí, las dos |
| 5 | 10 de 10 rondas en modo inmersivo, de 12 a 17 s cada una | Sí |
| 6 | Sin medir: necesita a Camilo conectado | Pendiente |

La demostración usa el modo inmersivo (`INMERSIVO = True`). Tres cosas salieron de esta prueba:

- El modo inmersivo esconde la consola del editor, que `preparar_visor` y `restaurar_visor` necesitan. Por eso se entra después de preparar el visor y se sale antes de restaurarlo.
- El visor queda en 1920×980, y con FOV 102 no cabe el recorte 16:9 de 98°. Hay que subirlo a 104 (`ajustar_fov`). Solo cambia la holgura: la imagen sigue recortada a 98°.
- Dentro del modo inmersivo el visor no tiene un panel donde hacer clic, así que F11 no sirve para salir. Se sale con la casilla del extremo derecho de su barra.

### Comprobación final del 2026-11-02

Con el código terminado y Unreal real, sin sesión remota:

| Prueba | Resultado | ¿Pasa? |
|---|---|---|
| Equivalencia, 10 semillas de validación, modo inmersivo | 95,24 % frente a 95,38 % del dataset, 0,15 puntos | Sí |
| 30 rondas con hora, clima, ocupación y colocación sorteadas | 30 de 30, 14,3 s de media | Sí |
| Pesos y validación | SHA-256 iguales, y `evaluacion_val.json` igual a la línea base salvo `segundos_por_lectura` | Sí |
| Captura del dataset, semilla 3 | Misma variación, 184 motos en escena, 1 moto anotada de diferencia por cámara | Sí |

Por colocación, en esas 30 rondas: bien puesta 2 aciertos, torcida 9 aciertos y 1 duda, sobre la línea 6 aciertos, salida hacia el pasillo 3 aciertos, 3 dudas y 1 falla. Son pocas rondas por caso: sirven para ver que la cadena aguanta, no para medir acierto.

Las 5 rondas con la moto en un pasillo fallaron, todas en el pasillo de y = 3,56 m. Por eso se midió cada pasillo con `verificar_demo.py pasillos` (2 rondas por pasillo):

| Pasillo | Entre las filas de los puestos | Encontrada |
|---|---|---|
| y = 3,56 m | 1-26 y 27-50 | 0 de 2 |
| y = 9,92 m | 51-74 y 75-98 | 2 de 2 |
| y = 16,28 m | 99-122 y 123-146 | 2 de 2 |
| y = 22,64 m | 147-170 y 171-194 | 2 de 2 |
| y = 29,00 m | 195-218 y 219-242 | 2 de 2 |
| y = 35,36 m | 243-266 y 267-290 | 0 de 2 |
| y = 41,72 m | 291-314 y 315-340 | 0 de 2 |

No es una falla del panel ni de la calificación. YOLO sí detecta la moto: en las imágenes de esas rondas, la cámara B la ve a 27-36 px de alto con confianza de 0,80 a 0,88 y su punto en el piso cae a menos de 1 m. `motos_fuera` descarta las cajas de menos de `ALTO_FUERA` (45 px), porque a esa distancia el punto en el piso deja de ser fiable, y en los pasillos de los extremos ninguna cámara la ve más grande. No se tocó `puestos.py`: la guía indica usar los cuatro pasillos del medio.

## 8. Orden de construcción

Cada paso deja algo que funciona. Si falta tiempo, se corta por lo deseable, no por el orden.

1. Prueba de factibilidad (sección 7).
2. `demo_escena.py` y su verificación sin Unreal: planes editados, choques, las 4 colocaciones, verdad y calificación.
3. Sacar la función de captura de `capturar_dataset.py`, y `demo_ronda.py` por línea de comandos.
4. `panel_demo.py` y la página.
5. Manejo de ventanas, arranque con `AbrirDemo.bat` y modo historial.
6. Deseables, según el tiempo.
7. `docs/GUIA_DEMO.md`, video de respaldo y ensayo por Chrome Remote Desktop, desde la red y el equipo de ese día.

### Terminado significa

- Con un doble clic el panel queda listo, sin tocar menús de Unreal.
- 30 rondas seguidas sin fallar, mezclando hora, clima, ocupación y colocación.
- La prueba 4 de la sección 7 sigue pasando con el código final.
- `pipeline/pesos_puestos.json` y `runs/motos/final/weights/best.pt` no cambiaron (comprobado por hash).
- `evaluar_puestos.py --conjunto val` da los mismos números que antes. El conjunto de prueba no se vuelve a medir.
- `capturar_dataset.py` sigue generando lo mismo en una escena ya conocida.
- Video de respaldo grabado y ensayo hecho por Chrome Remote Desktop.
- `CLAUDE.md` actualizado.

## 9. Decisiones de Camilo

- Se muestra desde su PC, con pantalla remota por Chrome Remote Desktop, no compartiendo pantalla en una llamada.
- Unreal va en modo vista, y los datos se ponen desde un panel o entrada aparte.
- El profesor elige hora, clima, moto, lugar y si queda mal puesta. El modelo determina si se ocupó el espacio.
- No se reentrena nada.

## 10. Decisiones que tomé yo

Para que Camilo las revise:

1. Panel como página local, no consola de texto ni programa de escritorio.
2. Panel flotando encima de Unreal, por la pantalla única, con tres tamaños.
3. **Aplicar escena** y **Preguntar al modelo** son pasos separados, para que el profesor vea la escena antes.
4. Valores fijos para cada colocación, en vez de deslizadores.
5. Si una moto choca, se quita la otra y se avisa.
6. Regla de **puesto invadido**, con moto de referencia de 195×65 cm, solo para calificar.
7. Las dudas no cuentan como acierto ni como falla.
8. Las rondas conservan el jitter de la cámara y la degradación del dataset, para seguir en las condiciones medidas.
9. Todo el desorden del lote sigue activo por defecto.
10. Metas de 30 y 45 s por ronda, y 1 punto de diferencia en la prueba de equivalencia.
11. No se bloquea ningún caso difícil. Solo se recomienda un guion.
12. La sesión remota se conecta antes de abrir la demostración, con la opción de ajustar el escritorio apagada.

## 11. Lo que queda a quien construya

- Cómo se organizan las llamadas entre la página y el servidor.
- El diseño visual, respetando los colores del mapa.
- El punto exacto de la vista al saltar a un puesto y la vista general.
- Si YOLO queda cargado todo el tiempo o se carga por ronda, según la prueba 2.
- El tamaño exacto de las ventanas.
- La rama de trabajo. Debe ser propia y salir de `fase-7-puestos-libres`, que aún no está fusionada en `main`.

## 12. Lo que no se sabe todavía

- La fecha de la entrega. Define cuánto de lo deseable entra.
- Quién se conecta y desde dónde. Si el PC queda solo, debe estar encendido, con la sesión de Windows abierta y sin reinicios pendientes. El plan de energía es Equilibrado, y el panel solo evita la suspensión una vez abierto.
- Si el profesor va a manejar el panel con su propio ratón. Chrome Remote Desktop podría permitirlo, pero este diseño supone que lo opera Camilo.
- Si la red del día de la entrega permite Chrome Remote Desktop.
- Si el profesor exige que la detección corra dentro de OpenCV. Hoy YOLO corre en Ultralytics y OpenCV hace la parte de geometría, imagen y dibujo.
- Si el tiempo real del visor sostenido durante la demostración calienta la GPU más de lo visto. En la captura llegó a 76-87 °C sin problemas de hardware.
