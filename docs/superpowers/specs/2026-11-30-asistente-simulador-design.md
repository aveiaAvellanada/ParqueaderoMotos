# Asistente de voz como módulo del simulador (2026-11-30)

## Para qué

El asistente de voz (cuarta entrega) es la parte del sistema que habla con el estudiante que llega en moto. Hasta hoy
respondía con tres lecturas guardadas de las cámaras reales. Lo que se busca es cerrar el ciclo dentro del
simulador: una persona pregunta dónde parquear, el asistente le da un puesto libre y la moto entra a ese puesto en
Unreal. Las cámaras A y C vuelven a leer el lote con el modelo de la tercera entrega, que lo marca ocupado (o sin
confirmar), y a la siguiente persona ya no se le ofrece ese puesto.

## Metas y lo que no se busca

- Funciona en este PC, con Unreal y la GPU, usando lo que ya existe para la demostración (`panel_demo.py`,
  `demo_ronda.Sesion`, `best.pt`, `pesos_puestos.json`). No se reentrena nada ni se tocan los pesos.
- El modo de lecturas guardadas sigue igual (`Iniciar.bat`): es el que va en el portátil, sin Unreal.
- No se reemplaza el panel web de la demostración; los dos usan el mismo servidor.
- Las cifras que dice el asistente salen siempre de lo que leen las cámaras, nunca de la verdad del simulador. La
  verdad del simulador solo se muestra aparte, en gris, para comparar.

## Opciones consideradas

1. **Cliente del servidor del panel (elegida).** El asistente le habla por HTTP a `panel_demo.py` (127.0.0.1:8765),
   que ya sabe poner y quitar motos, cambiar hora, clima y ocupación, leer las cámaras y guardar cada ronda. El
   asistente sigue en su propio entorno de Python (sin torch ni Unreal) y solo usa `urllib`.
2. Importar `demo_ronda` dentro del asistente. Obligaría a que el entorno del asistente tenga torch, ultralytics y el
   cliente MCP, y duplicaría la lógica de una operación a la vez que ya tiene el panel.
3. Agregar el lenguaje natural a la página web del panel. Habría que reescribir en JavaScript el reconocimiento de voz
   sin internet, spaCy y la voz de Windows.

## Cómo funciona

- `asistente_voz/simulador.py`: cliente del panel. Aplica la escena (hora, clima, ocupación, escena nueva), pone y
  quita motos, mueve la vista de Unreal y pide una lectura. Cada operación del panel es asíncrona: el cliente espera a
  que `operacion` quede vacía (mostrando el `paso`), revisa `error` y, para la lectura, baja `ronda.json`. Convierte la
  ronda en una `lote.Lectura`, con las mismas cuentas que las lecturas reales: `motos` son las seguras (ocupados más
  fuera de puesto) y `motos_max` suma los sin confirmar.
- `pipeline/panel_demo.py --sin-ventana`: el mismo servidor, sin abrir la ventana de Edge.
- `app.py --simulador`: la misma ventana, a la derecha de la pantalla y encima de Unreal, con:
  - una barra de escena (hora, clima, ocupación; «Aplicar» y «Escena nueva»);
  - los botones «Llega una moto», «Sale una moto», «Mirar otra vez» y «Ver cámaras»;
  - el plano, donde un clic elige el puesto;
  - una nota gris con la verdad del simulador y los aciertos de esa lectura.
- Llegada de una moto (botón o voz: «ya parqueé», «llegó una moto al 120», «pon una moto en el 120»):
  1. El puesto es el dicho, el elegido en el plano o el último recomendado.
  2. Si en el simulador ya tiene moto o no cabe, se dice y no se hace nada.
  3. Se pone la moto, la vista de Unreal va a ese puesto y las cámaras leen el lote.
  4. El asistente dice cómo lo ven las cámaras (ocupado, sin confirmar o, si fallan, libre) y cuántos libres quedan.
- Salida («se fue la moto del 120», «sale la moto del 120»): se quita la moto y se vuelve a leer.
- Hora: en modo simulador, «¿cómo está el lote a las 7 de la noche?» pone esa hora en la escena (de 05:30 a 22:30)
  y lee. Comparar horas no aplica: hay una sola lectura, la de ahora.
- Sin el simulador, las órdenes de llegada y salida reciben una respuesta que explica que solo funcionan con el
  simulador abierto.
- `AbrirAsistenteSimulador.bat` (raíz): abre Unreal si hace falta, el servidor sin ventana y el asistente en modo
  simulador. Al cerrar el asistente se llama a `/api/terminar`, que deja el editor como estaba y apaga el servidor.

## Decisiones tomadas al construir

- Cada pregunta se responde con la última lectura y dice de qué hora es la escena; una ronda tarda de 15 a 40 s, así
  que solo se lee de nuevo tras una llegada, una salida, un cambio de escena o con «Mirar otra vez».
- Una llegada sin puesto, cuando la última recomendación dio dos puestos (uno por entrada), pide que se diga cuál.
- La moto se pone «bien» colocada (`colocacion` "bien", `lado` 1).
- Pruebas sin Unreal: la conversión de rondas con una ronda guardada, el cliente contra un servidor de prueba y
  contra `panel_demo.py --falsa`, y las nuevas intenciones en `test_lenguaje.py`.
