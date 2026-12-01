# Guía de la demostración

Para mostrar el parqueadero sin saber Unreal. Unreal se ve de fondo y todo se pide desde el panel.

## Antes de empezar

1. Cierra los programas pesados. Con 8 GB de video no sobra memoria.
2. Conecta Chrome Remote Desktop desde el otro equipo, con la opción de ajustar el escritorio apagada.
3. Doble clic en `AbrirDemo.bat`. Abre Unreal si hace falta y el panel encima, en la parte derecha de la pantalla.
4. Espera a que el panel diga **Unreal listo**. Con Unreal ya abierto tarda menos de un minuto. Si Unreal arranca desde cero, unos minutos.

**Si Unreal muestra "Restaurar paquetes":** omite la restauración. Mientras ese cuadro siga abierto Unreal queda detenido; a los 2 minutos el panel lo recuerda. Al omitirla, el panel se conecta solo.

## El panel

- **Mapa:** antes de preguntar muestra el plan de la escena, no lo que dijo el modelo. Clic en un puesto lo elige y lleva allá la vista de Unreal. Clic en un pasillo deja poner una moto ahí.
- **Escena:** hora, ocupación y clima, y luego **Aplicar escena**. **Nueva escena** sortea otra.
- **Moto:** elige el puesto y la colocación: bien puesta, torcida, salida hacia el pasillo o sobre la línea. Las torcidas y las de la línea usan la flecha **Mover hacia**. Luego **Poner moto** o **Quitar moto**.
- **Vista de Unreal:** todo el lote o cada cámara (A y C, las dos que hay en el lote real). **Ver Unreal** deja solo un mapa pequeño y **Abrir controles** lo devuelve.
- **Puestos sin cámara:** en el plan salen atenuados los 86 puestos que no ve ninguna cámara (la fila del Norte, Doble_1 y unos pocos de Doble_2), igual que en el lote real. Si eliges uno, el panel avisa. El modelo responde "Ninguna cámara lo ve" y no cuenta ni como acierto ni como falla.
- **Preguntar al modelo:** unos 15 segundos. Si hay un puesto elegido, responde sobre él.
- **Resultado:** qué dijo el modelo, qué había de verdad, lo que vio cada cámara y el mapa del lote con las fallas en borde negro.
- **Historial:** las rondas guardadas y la suma de aciertos, fallas y dudas de esta demostración. Las cuentas son de los puestos que ven las cámaras.

Cambiar la ocupación rehace las motos, así que borra las puestas a mano. El panel pregunta antes.

## Guion recomendado

Di antes de empezar que el sistema puede responder "sin confirmar", y que todo se midió solo en simulación.

1. Ocupación entre 40 y 70 %, una hora de día y clima despejado. Aplica la escena.
2. Una moto bien puesta en un puesto vacío que vean las cámaras (no atenuado en el plan). Pregunta. Es el caso fuerte.
3. La misma moto torcida. Pregunta.
4. Cambia a noche o lluvia y pregunta otra vez.
5. Una moto en un pasillo entre los puestos 51 y 242.
6. El profesor elige. Deja para el final los casos difíciles.

Qué esperar, medido en validación con las 3 cámaras y el modelo anterior (falta repetirlo con A y C y el modelo nuevo):

| Caso | Qué pasa |
|---|---|
| Moto bien puesta | Dice ocupado de 91 a 97 % de las veces |
| Mal puesta en un lote casi vacío | Caso débil: cerca de una de cada cuatro sale libre |
| Sacar una moto de un lote casi lleno | Caso débil: el puesto vacío sale libre el 56 % de las veces |
| Moto sobre la línea | El puesto vecino invadido normalmente se lee libre |
| Moto en un pasillo | Entre los puestos 51 y 242 la encuentra 9 de cada 10 veces. En los pasillos de los extremos casi nunca: se ve demasiado pequeña para ubicarla |

Si falla, es parte de lo que se muestra: el panel lo califica como falla y lo dice.

## Qué no hacer

- No minimices Unreal. Si pasa, vuelve solo en unos segundos.
- No muevas la vista de Unreal con el ratón durante una ronda.
- No cierres la consola negra de `AbrirDemo.bat`: es el servidor del panel.

## Si algo falla

| Qué pasa | Qué hacer |
|---|---|
| El panel dice "Unreal no responde" al arrancar | Espera. Si Unreal muestra "Restaurar paquetes", omítelo |
| Unreal se cae en una ronda | El panel dice que la ronda no terminó y no muestra resultado parcial. Abre Unreal y el panel se conecta solo. Las rondas guardadas siguen en el Historial |
| No hay memoria de video | YOLO reintenta en el procesador y el panel avisa. Tarda más |
| Se corta Chrome Remote Desktop | Unreal y el panel siguen corriendo en el PC. Vuelve a conectar. Si no se puede, usa el video de respaldo |
| Se cerró la ventana del panel | Doble clic en `AbrirDemo.bat` otra vez |
| Se abre sin Unreal | El panel queda en modo historial: deja abrir las rondas guardadas |

## Al terminar

1. Pulsa **Terminar demostración**. Unreal vuelve a la vista normal y el panel se cierra.
2. Cierra Unreal y en el cuadro "Guardar contenido" elige **No guardar**. Lo que pide guardar son solo las escenas de la demostración.

## Asistente de voz con el simulador

Para la cuarta entrega, el mismo servidor se puede manejar por voz: doble clic en `AbrirAsistenteSimulador.bat` en vez de `AbrirDemo.bat`. No se pueden abrir los dos a la vez. El asistente recomienda un puesto. Con «ya parqueé», la moto entra a ese puesto en Unreal, las cámaras A y C vuelven a mirar, y a la siguiente persona ya no se le ofrece ese puesto. Uso y detalles: `asistente_voz/LEEME.md`, sección «Con el simulador».
