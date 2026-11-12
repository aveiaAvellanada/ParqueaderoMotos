---
name: demo-entrega-final
description: "La entrega final se muestra desde el PC de Camilo por Chrome Remote Desktop, con Unreal en vista de juego y un panel local, sin reentrenar nada; construida el 2026-11-02 en la rama fase-8-demo, faltan las pruebas remotas"
metadata:
  node_type: memory
  type: project
  originSessionId: 94071e0d-29b7-40ab-970b-b4838730bf49
  modified: 2026-11-12T19:17:40.968Z
---

Camilo decidió el 2026-11-02 mostrar la entrega final desde su PC por Chrome Remote Desktop, no compartiendo pantalla en una llamada: Unreal en vista de juego y un panel para elegir hora, clima, ocupación y poner motos bien o mal puestas, y después preguntarle al modelo si el puesto quedó ocupado. Se descartaron Pixel Streaming, ngrok, la galería pública y el visor 3D en la web.

Construida el 2026-11-02 en la rama local `fase-8-demo` (sin push ni fusión al escribir esto). Quedan cosas que solo puede hacer Camilo: cerrar Unreal eligiendo "No guardar" y probar `AbrirDemo.bat` desde cero, conectarse por Chrome Remote Desktop para las pruebas `--etiqueta remoto` (pruebas 2 y 6 de la sección 7 del diseño), grabar el video de respaldo y ensayar. La fecha de la entrega no se conoce.

2026-11-11: Camilo pidió usar solo las cámaras A y C, las del lote real ([[simulador-igual-real]]). La demostración ya se pasó a A y C; los 86 puestos que no ve ninguna quedan "sin cámara" y no se califican (sin commit). Para que vuelva a funcionar con Unreal falta: el modelo nuevo (`runs/motos/final`, lo entrena la cadena), volver a aprender `pesos_puestos.json` con A y C (medir puestos: pedirle permiso a Camilo, [[pedir-antes-dataset-reentrenar]]), `verificar_demo.py fijar` y repetir las comprobaciones.

**Why:** Camilo no maneja bien Unreal y dijo "no debemos reentrenar nada"; esto evita los problemas de red y deja corriendo lo que ya está medido en [[objetivo-puestos-libres]].

**How to apply:** el panel debe hacerlo todo sin que Camilo toque Unreal. Ni YOLO ni `pipeline/pesos_puestos.json` se modifican; una regla de ocupación solo puede servir para calificar el resultado. El panel va flotando encima de Unreal, porque encoger el visor baja la resolución de las capturas. Hacer clic en "No guardar" al cerrar Unreal por script lo negó el sistema de permisos: ese clic es de Camilo. Sin fotos reales ([[sin-fotos-reales]]).

2026-11-12: ya hay modelo nuevo y pesos de puestos de A y C, la línea base de `integridad` está fijada y `test_demo.py` pasa entero (121). Las comprobaciones con Unreal ya se repitieron ese día: la equivalencia pasa (0,54 puntos), pero las rondas tardan 39,9 s de media, contra 14,3 s el 2026-11-02. La causa probable es el supermuestreo al 200 % más la GPU caliente, sin medir. Las cifras están en CLAUDE.md. Ese día el editor quedó en inmersivo y al 200 % sin aviso; desde entonces `Sesion.cerrar` reintenta y avisa.
