# Parqueadero de motos en Unreal Engine 5.8: especificación para Claude Code

> Lee este archivo completo antes de tocar nada. Reemplaza al prompt genérico anterior (el de "[LARGO] x [ANCHO]"): las medidas ya son reales y están definidas abajo.
> Si algo es ambiguo o se contradice, pregunta a Camilo en vez de inventar. Si una medida no está aquí, no la supongas en silencio: anótala en la sección 10.

## 0. Cómo trabajar

1. Trabaja por fases (sección 9), en orden. Fases 0, 1 y 2 van seguidas; al terminar la fase 2 haz una pausa para que Camilo revise las capturas. Después, una fase por vez.
2. Cierra cada fase con: capturas de pantalla, nivel guardado, commit en git y un reporte corto en español (qué hiciste, qué verificaste, qué falta).
3. Verifica con números, no solo a ojo: cuenta actores, mide bounds, compara con las cifras de este archivo. Un parqueadero que "se ve bien" pero tiene 338 puestos es un error.
4. Todo debe poder regenerarse: pon los scripts de construcción en `Scripts/` dentro de la carpeta del proyecto (por ejemplo `Scripts/generar_parqueadero.py`), con las medidas como constantes al inicio. El código del apéndice A es la fuente de verdad del layout.
5. Mantén todo ligero: la máquina tiene 16 GB de RAM. Usa instancias (ISM/HISM) para líneas, topes y árboles. En pruebas, calidad media y capturas de 1280×720.
6. Usa los toolsets de `unreal-mcp` que tengas. Si hace falta crear muchos actores en lote, ejecuta Python del editor a través del MCP. Si una herramienta falla, diagnostica una vez, explica qué pasó y qué propones; no reintentes en bucle.
7. Nombres en español, consistentes, y todo ordenado en carpetas del Outliner.

## 1. Contexto y objetivo

Camilo y su equipo hacen el proyecto de visión computacional de la asignatura Inteligencia Computacional 2: detectar motos en el parqueadero de motos de su universidad, en Florencia, Caquetá, Colombia. El profesor exige usar OpenCV.

La universidad no les da acceso a los videos de sus cámaras de seguridad, así que van a entrenar el modelo con imágenes sintéticas. Este proyecto de Unreal replica el parqueadero real, con sus 3 cámaras a 6 m de altura, y genera imágenes con motos en distintos puestos, horas del día y climas, ya anotadas.

Objetivo final: un dataset de imágenes (vista de esas cámaras) con anotaciones en formato YOLO, de la clase `moto`. Debe parecerse lo más posible a lo que verían las cámaras reales, porque el modelo entrenado con esto tiene que funcionar con video real.

Sobre ese detector, el trabajo debe decir en todo momento cuántos puestos hay libres, dónde están y cuántas motos hay, juntando las 3 cámaras (Camilo, 2026-11-02; fase 7).

## 2. Entorno técnico (ya configurado)

- Windows. Proyecto: `C:\Users\camil\Documents\ParqueaderoMotos`. Unreal Engine 5.8.
- El servidor MCP `unreal-mcp` ya está instalado y conectado, y el arranque automático del servidor está activado.
- Orden de arranque: primero Unreal (con `AbrirUnreal.bat`, o desde el Launcher), después Claude. El proyecto usa git.
- El nivel que está abierto hoy es un Open World con World Partition: demasiado pesado. No lo uses.
- Confirma que `.gitignore` excluye `Binaries/`, `Intermediate/`, `Saved/`, `DerivedDataCache/` y `.vs/`.

## 3. Unidades y sistema de coordenadas

- Unidades: centímetros. Todo a escala real.
- Origen `(0, 0, 0)` = esquina noroeste del lote (incluyendo márgenes), a nivel del pavimento. Z = 0 es la superficie del piso.
- **+X = Este, +Y = Sur, +Z = arriba.** En la vista Top del editor, +X va hacia la derecha y +Y hacia abajo, así que el plano se ve igual que la foto satelital, con el Norte arriba.
- Yaw: 0° mira al Este, 90° al Sur, 180° al Oeste, −90° al Norte.
- Ubicación geográfica (para el sol): Florencia, Caquetá, latitud ≈ 1,61° N, longitud ≈ −75,61° W, zona horaria UTC−5.

## 4. Geometría del lote

### 4.1 Medidas base (cm)

| Elemento | Valor |
|---|---|
| Lote completo | 2640 en X (26,40 m) × 4528 en Y (45,28 m) |
| Puesto (interior) | 90 en X × 200 en Y |
| Línea amarilla | 10 de ancho, compartida entre puestos vecinos (paso de 100 entre puestos) |
| Tope (tope de llanta) | 60 en X × 16 en Y; alto asumido 12 |
| Pasillo entre módulos | 200 |
| Márgenes | 30 en los extremos norte y sur; 15 en los costados este y oeste |

### 4.2 Tipos de módulo

- **Sencillo** (profundidad 226 = línea 10 + puesto 200 + tope 16): una fila de 26 puestos, con el tope contra el fondo del módulo y una línea de cierre del lado del pasillo. Hay dos: uno en cada extremo del lote.
- **Doble** (profundidad 436 = línea 10 + 200 + tope 16 + 200 + línea 10): dos filas de puestos espalda con espalda que comparten el tope del centro. Cada lado tiene 24 puestos, o sea 48 por módulo. Hay seis.
- Los dobles tienen 2 puestos menos que los sencillos. Esa franja libre de 2,00 m, del lado oeste (X de 0 a 215), es el pasillo de entrada que comunica todos los pasillos.

### 4.3 Módulos de norte a sur (rangos en Y)

| Módulo | Y inicio | Y fin |
|---|---|---|
| Sencillo_N | 30 | 256 |
| Pasillo_1 | 256 | 456 |
| Doble_1 | 456 | 892 |
| Pasillo_2 | 892 | 1092 |
| Doble_2 | 1092 | 1528 |
| Pasillo_3 | 1528 | 1728 |
| Doble_3 | 1728 | 2164 |
| Pasillo_4 | 2164 | 2364 |
| Doble_4 | 2364 | 2800 |
| Pasillo_5 | 2800 | 3000 |
| Doble_5 | 3000 | 3436 |
| Pasillo_6 | 3436 | 3636 |
| Doble_6 | 3636 | 4072 |
| Pasillo_7 | 4072 | 4272 |
| Sencillo_S | 4272 | 4498 |

(Quedan 30 de margen al final: 4498 + 30 = 4528.)

### 4.4 Grilla en X

Las líneas separadoras (10 de ancho, paralelas al eje Y) empiezan en `X = 15 + 100·i`, con `i = 0…26`. Los sencillos usan `i = 0…26` (26 puestos). Los dobles usan `i = 2…26` (24 puestos por lado). Las líneas de los dobles quedan alineadas con las de los sencillos.

### 4.5 Qué construir

- **Piso del lote:** caja de 2640 × 4528 y 10 de espesor, con la cara superior en Z = 0. Concreto gris (≈ #8E8E8A), rugoso.
- **Líneas amarillas** (≈ #F0C419): placas muy delgadas (0,3 cm) sobre el piso, para evitar z-fighting. Son 218 rectángulos; salen del código del apéndice A.
- **Topes:** 196 cajas de 60 × 16 × 12, gris claro (≈ #BDBDB8), salen del mismo código.
- **Puestos:** 340 actores marcador, uno por puesto, con un plano delgado de 90 × 200 visible solo en el editor (oculto en juego y en las capturas). Ahí se ubicarán las motos.
  - Nombres `Puesto_001` … `Puesto_340`. Numeración: Sencillo_N 1–26; después, cada doble en orden (primero los 24 del lado norte, luego los 24 del lado sur): Doble_1 27–74, Doble_2 75–122, …, Doble_6 267–314; Sencillo_S 315–340. Dentro de cada fila, de oeste a este.
  - Cada puesto lleva tags `modulo:<nombre>` e `indice:<i>`, y su yaw de estacionamiento (ver 6).
- **Carpetas del Outliner:** `Parqueadero/Piso`, `Parqueadero/Lineas`, `Parqueadero/Topes`, `Parqueadero/Puestos/<modulo>`.
- Instancia líneas y topes (ISM/HISM) en vez de cientos de actores sueltos.

## 5. Entorno

Todas las coordenadas vienen de una foto satelital a 7,2 px por metro y tienen un error de unos ±30 cm. Están en el mismo sistema de la sección 3.

### 5.1 Terreno exterior

Un plano grande (por ejemplo 20000 × 20000 cm, centrado en el lote) de tierra/afirmado, a Z = −2 para no pelear con el piso. Que no se vea el vacío desde ninguna cámara: más allá de los árboles, pon un anillo de vegetación o un fondo.

### 5.2 Caseta

Caja de **X −833 → −111, Y 792 → 1833** (722 × 1042 cm; queda a la izquierda del lote, mirando el plano desde arriba). Altura asumida: 280 cm. Gris claro, techo plano. Salió de un rectángulo trazado a mano sobre la foto satelital: las medidas son aproximadas.

### 5.3 Postes y cámaras de vigilancia

Hay 3 postes. Cada uno lleva una cámara de seguridad a 6 m de altura (Z = 600). Poste: cilindro de Ø 20 cm (alto asumido: hasta Z = 620). Cámara: `CineCamera` con un cuerpo pequeño (≈ 30 × 12 × 12 cm) en la punta.

| Poste | Posición (X, Y) | Nota | Cámara | Yaw inicial | Pitch inicial |
|---|---|---|---|---|---|
| Poste_A | (−285, 451) | al norte de la caseta | `CamaraVigilancia_A` | 48,5° | −13,9° |
| Poste_B | (−410, 3146) | al sur de la caseta | `CamaraVigilancia_B` | −27,0° | −17,2° |
| Poste_C | (2903, 562) | al otro lado del lote, al este | `CamaraVigilancia_C` | 132,9° | −14,5° |

- Yaw y pitch iniciales apuntan al centro del lote `(1320, 2264, 0)`. Es solo un punto de partida: después ajusta cada cámara para cubrir la mayor cantidad de puestos posible y deja constancia de qué cubre cada una.
- Cámara: FOV horizontal ≈ 90°, 16:9. 1280×720 en pruebas, 1920×1080 en la generación final.

### 5.4 Árboles

321 copas, medidas sobre la foto satelital (apéndice B). Cada elemento `[x, y, r]` es el centro de la copa y su radio, en cm (radios de 139 a 361).

- Cada árbol = tronco (cilindro Ø 30–40 cm) + copa (esfera o elipsoide de radio `r`).
- Centro de la copa a `Z = 450 + 0,6·r`; el tronco sube desde Z = 0 hasta ese centro. Así la parte baja de las copas queda a ≥ 3 m del piso y no tapa motos ni cámaras. La altura es una estimación; el árbol más alto llega a unos 10 m.
- 24 copas se meten sobre el lote: déjalas, proyectan sombra real. Solo el tronco no puede estar dentro del lote, la caseta ni a menos de 150 cm de un poste. Para los 13 árboles donde eso pasa, el apéndice B trae `troncos_movidos` con la posición del tronco ya corregida (la copa se queda donde está).
- Varía el verde entre 4–5 tonos (por ejemplo #3F7A3C, #356D36, #4B8A45, #2F6030, #5A9250) y la escala de cada árbol un ±5 %.
- Nombres `Arbol_001` … `Arbol_321` en la carpeta `Entorno/Arboles`.
- Más allá del área de la foto (a unos ±40 m del lote) no hay datos: complétalo con árboles sueltos o un fondo, para que no se vea el borde.

## 6. Motos

- Busca un modelo de moto en el contenido del proyecto. Si no hay, usa un placeholder de ≈ 200 × 75 × 110 cm (caja con dos cilindros como ruedas) y avísale a Camilo: puede importar un modelo real (Fab) más adelante, y todo debe quedar listo para cambiar el mesh sin rehacer nada.
- Una moto por puesto, centrada en el puesto, con el eje largo a lo largo de los 200 cm del puesto. Asumido: estacionada de frente contra el tope.

  | Zona | Yaw con el frente contra el tope |
  |---|---|
  | Sencillo_N | −90° |
  | Mitad norte de los dobles | 90° |
  | Mitad sur de los dobles | −90° |
  | Sencillo_S | 90° |

  El código del apéndice A ya devuelve ese yaw en cada puesto.
- Aleatorización por escena: ocupación de 0 a 100 % de los puestos (con una distribución que incluya parqueaderos casi vacíos y casi llenos), ruido de posición ±5 cm y de yaw ±5°, y algunas motos (10–15 %) en sentido inverso. Varía el color y, si hay varios modelos, el modelo.
- Los actores de moto se llaman `Moto_001`, … y llevan `Custom Depth Stencil Value = 1` y el tag `moto`, para poder sacar máscaras.

## 7. Cielo, clima y hora

- Cielo con sol y atmósfera (SunSky / Sky Atmosphere, nubes volumétricas, Exponential Height Fog), con la ubicación de la sección 3. Ajusta el "North Offset" para que el Norte geográfico sea −Y. Comprobación: a las 6:00 el sol sale por +X (Este) y a las 18:00 se oculta por el Oeste.
- Franja horaria inicial: 6:00 a 18:00 (día). La noche queda para una fase posterior, si Camilo la pide.
- Clima de Florencia: tropical húmedo, muy lluvioso (piedemonte amazónico). Categorías iniciales y pesos de partida (ajustables): despejado 25 %, parcialmente nublado 30 %, nublado 25 %, lluvia ligera 12 %, lluvia fuerte 8 %. Niebla matutina opcional.
- Lluvia: partículas (Niagara) más piso mojado (menos rugosidad y más oscuro) y menos contraste en general.
- Parámetros por escena que se guardan en los metadatos: hora, categoría de clima, intensidad de lluvia, nubosidad.

## 8. Captura y anotaciones

- Para cada escena (combinación de hora, clima y ocupación aleatoria), captura una imagen desde cada una de las 3 cámaras.
- Variación por cámara: yaw/pitch ±1°, exposición, ruido de sensor, algo de desenfoque y compresión JPEG, para parecerse a una cámara de seguridad real.
- Salida por imagen: la imagen, el archivo de etiquetas YOLO (`clase cx cy w h`, normalizado, `0 = moto`) y un JSON con los metadatos (cámara, hora, clima, ocupación, semilla).
- Cajas de las anotaciones: ajustadas a la moto (vértices reales del mesh proyectados a pantalla, no la caja global), recortadas al borde de la imagen, con filtro de oclusión (descartar o marcar la moto si se ve menos de ~30 %) y tamaño mínimo (por ejemplo ≥ 12 × 12 px). Se puede apoyar en la máscara de stencil.
- Verificación obligatoria: un script de Python con OpenCV que dibuje las cajas sobre las imágenes. Revisa 50 imágenes distintas antes de dar por buena la anotación.
- Separación entrenamiento/validación/prueba (70/20/10) por escena, no por imagen suelta, para evitar fugas entre conjuntos.
- Primera meta: ~1 000 imágenes para probar el flujo completo. El tamaño final lo decide Camilo (sugerido: 3 000 a 5 000).

## 9. Fases y criterios de aceptación

**Fase 0: nivel y base.** Confirmar conexión con `unreal-mcp`. Crear un nivel nuevo vacío (tipo Basic, sin World Partition) en `Content/Mapas/Parqueadero`, dejarlo como mapa por defecto del editor. Revisar `.gitignore`. Primer commit.

**Fase 1: lote (greybox).** Piso, líneas, topes y 340 puestos según la sección 4.
- Aceptación: 340 actores `Puesto_###`; 218 líneas; 196 topes; los bounds del lote miden 2640 × 4528; ningún puesto sale del lote ni se solapa con otro; captura cenital ortográfica comparable con el plano 2D de referencia.

**Fase 2: entorno y cámaras.** Terreno, caseta, 3 postes con cámara, árboles.
- Aceptación: 321 árboles; caseta y postes en sus coordenadas; una captura desde cada `CamaraVigilancia_*` y una vista cenital de todo. Pausa para que Camilo revise.

**Fase 3: motos.** Placeholder o modelo real, colocación por puesto, aleatorización, stencil.
- Aceptación: poblar al 100 % deja 340 motos sin cruzar líneas; poblar al 40 % con semilla fija es reproducible.

**Fase 4: cielo, clima y hora.**
- Aceptación: capturas de la misma escena a las 7:00, 12:00 y 17:00, y con tres climas distintos.

**Fase 5: captura y anotación automática.**
- Aceptación: 50 imágenes revisadas con cajas dibujadas por OpenCV, con las cajas bien puestas.

**Fase 6: dataset completo.** Generación en lote, separación 70/20/10 por escena, un `data.yaml` listo para entrenar (por ejemplo con YOLO) y un README corto del dataset.

**Fase 7: puestos libres.** Lectura de los 340 puestos juntando las 3 cámaras, en imágenes y en video, con conteo de libres, ocupados y motos, y la ubicación en metros de cada puesto.
- Aceptación: medir contra la verdad de cada escena de prueba, por franja y por ocupación. Resultado en la sección "Puestos libres" de `CLAUDE.md`.

## 10. Supuestos y por confirmar con Camilo

- Medidas del lote: salen de fotos del parqueadero y de decisiones de Camilo (largo del puesto 2,00 m exacto, pasillo 2,00 m, márgenes 30 y 15 cm). Se pueden cambiar en las constantes del apéndice A.
- La entrada queda por el borde oeste, entre el árbol 1 y la esquina noroeste (confirmado por Camilo el 2026-11-01; ver 10.1).
- La foto satelital sugiere que el pavimento real podría extenderse ≈ 1 m más hacia el este. No lo cambies sin que Camilo lo pida.
- Altura de la caseta (2,80 m), alto de los topes (12 cm), Ø de los postes (20 cm) y alturas de los árboles: estimaciones, sin medir.
- Posiciones de caseta, postes y árboles: ±30 cm (medidas sobre foto satelital).
- La noche se simula con los reflectores (Camilo, 2026-11-01). Falta saber si las cámaras reales tienen iluminación infrarroja.
- El modelo no se validará con fotos reales del parqueadero: Camilo confirmó el 2026-11-01 que no es posible. La evaluación se hace solo con el conjunto de prueba sintético.

### 10.1 Anotado durante la construcción (fases 0–2, 2026-10-30)

Pendiente de decidir con Camilo:

- **Python del editor (resuelto en la fase 5, 2026-10-31).** El modo automático de Claude Code bloqueó activar la ejecución remota de Python del editor. Al final no hizo falta: el stencil se fija con las herramientas del MCP, los vértices se proyectan en Python fuera del editor (desde los OBJ convertidos) y las imágenes salen de la captura del visor.

Decisiones tomadas (cambiables en las constantes de `Scripts/`):

- **Caseta, postes y árboles nuevos (2026-11-01, Camilo).** Camilo marcó sobre `docs/capturas/vista_superior.png` la caseta, los 3 postes y 12 árboles (`docs/referencias/plano_arboles_postes_camilo.webp`; las posiciones se leyeron de su imagen con ~10 cm de precisión) y dio sus medidas. Reemplazan lo de las secciones 5.2–5.4 y el apéndice B (los 321 árboles medidos, el relleno exterior, las copas subidas y `Scripts/datos/arboles.json` ya no se usan). Datos en `Scripts/entorno_parqueadero.py`:
  - **Caseta:** paredes de 4 m (Oeste–Este) × 5 m (Norte–Sur) desde (−1, 13) m, es decir x de −5 a −1 m e y de 13 a 18 m, como la de su foto (`docs/referencias/caseta_foto.webp`): techo de dos aguas de lámina ondulada con la cumbrera Norte–Sur, alero largo al Este (1,2 m) y de 40 cm en los otros lados, correas bajo la lámina, placa de concreto de 12 cm. Alturas estimadas en la foto (la puerta mide ~2/3 del alero): alero a 3,0 m y cumbrera a 3,8 m. Las caras Norte (puerta, ventana con persiana, rejilla) y Oeste (persiana con grafiti y mural del tigrillo) son la foto rectificada (homografía con 4 esquinas marcadas a mano; la silla y el aviso "Punto de encuentro" se borran); las caras Este y Sur no salen en la foto: pintura crema con zócalo gris (colores medidos en la foto). `Scripts/generar_caseta.py`.
  - **Postes:** poste 1 (A) en (−1, 12) m de 10 m; poste 2 (B) en (−1, 31) m de 12 m; poste 3 (C) en (28,07, 11,88) m de 10 m. En cada uno, 3 m bajo la punta un reflector y 1,5 m más abajo la cámara: cámaras a 5,5 / 7,5 / 5,5 m. Poste de concreto Ø 20 cm (no medido).
  - **Reflectores:** LED de 50 W ≈ 5000 lm, 6000 K, haz de ~120° (conos de 40° y 60°), con sombras. "Recto apuntando al parqueadero" se tomó como perpendicular al borde del lote (postes 1 y 2 hacia el Este, poste 3 hacia el Oeste) e inclinado 35° hacia abajo (el eje toca el piso a ~10 m): asumido, se cambia en `REFLECTOR_PITCH` / `yaw_reflector`. Tienen fotocelda: `clima.py` los enciende solo con el sol a menos de 3° de elevación (casi nunca en la franja 6:15–17:45; quedan listos para la noche) y los metadatos guardan `reflectores`.
  - **Árboles:** 12 `Arbol_NN` con mallas reales (5 modelos de Sketchfab descargados por Camilo, licencia estándar; créditos en `docs/CREDITOS.md`). Árboles 1 y 3: 12 m, copa de 4 m de radio; árbol 2: 8 m, 3 m de radio, podado del lado del poste 2 (se quitan hojas y ramas a menos de 80 cm de la cara del poste: la hoja más cercana queda a 1,4 m de la cámara B). En los tres, las primeras ramas a 3,5 m. Árboles 4–12: alturas distintas entre 6 y 12 m (semilla fija), primeras ramas a 3 m, modelo según la altura y radio de copa entre la proporción del modelo y 0,42 × alto de la copa (Camilo no lo dio), reducido si la copa llegaría a menos de 50 cm de un lente o un reflector (árbol 8, junto al poste 3: 1,8 m). Cada árbol tiene su propia malla (`Scripts/arboles_mallas.py`): escalado vertical por tramos (raíz–primeras ramas y ramas–punta) para que el tronco libre y el alto queden exactos, horizontal para el radio de la copa, tronco con un grosor natural para su alto (Ø ≈ 15 cm + 3,5 cm por metro) y giro distinto por árbol. Los modelos son de estilo anime: el material lleva un tinte que pasa el verde menta a verdes de follaje tropical (con variación por árbol) y el tronco a pardo grisáceo; hojas recortadas con el alfa de la textura y de dos caras.
  - **Franja de vegetación (2026-11-01, Camilo):** desde el borde del lote hasta 3 m afuera, piso de bosque (Forest Ground 01 de Poly Haven, CC0) y plantas de los modelos que bajó a `eco/` (paquete tropical CC-BY: palmas, bananos, helechos, monsteras; arbustos, juncos y un arbolito de Sketchfab con licencia estándar). `Scripts/generar_vegetacion.py`: el material `M_Terreno` mezcla la tierra de antes con el piso de bosque según la distancia al lote (borde irregular con ruido de ±45 cm y 60 cm de transición; también se moja con la lluvia) y 180 plantas por muestreo de Poisson con densidad en manchas de una misma especie: las bajas hacia el lote, las altas (palmas, bananos, arbolito) a más de 1,6–2 m del borde. Quedan libres la caseta y su placa, 1,2 m alrededor de cada poste (hasta 2,6 m solo plantas de menos de 1 m), los troncos y todo lo que taparía, desde alguna cámara, un punto de un puesto que esa cámara ve (rechazadas por eso: 0). Una ISM por tipo de planta en la carpeta "Vegetacion" del Outliner.
  - **Más realismo (2026-11-01, Camilo: "entre más realista mejor"):**
    - **Charcos:** `M_Concreto` y `M_PinturaLinea` tienen el parámetro `Charcos` (0..1): agua en las depresiones de un relieve fractal fijo (`T_Charcos`, se repite cada 30 m; hasta 25 % del piso con 1), con el agua oscura, lisa y espejada (refleja las motos) y una orilla mojada. `clima.py` lo pone en 0,55–1 según la intensidad de la lluvia y en 0,7 × humedad cuando el piso quedó mojado sin lluvia; los metadatos guardan `charcos`.
    - **Calcomanías** (`Scripts/generar_calcomanias.py`, carpeta "Calcomanias"): 174 manchas de aceite (en el 40 % de los puestos, donde queda el motor, y gotas sueltas en los pasillos), 28 huellas de llantas a lo largo de los pasillos y la franja oeste, y 80 parches de hojas caídas bajo las copas. Texturas procedurales (semilla fija) y un material de decal diferido. Las motos tienen `bReceivesDecals = false` para que no se manchen.
    - **Fondo** (`Scripts/generar_fondo.py`, carpeta "Fondo"): más allá de la franja el terreno es pasto verde opaco (`ColorTierra` de `MI_Terreno`, #58623A) y hay 145 árboles y plantas grandes en 34 bosquecillos entre 12 y 45 m del lote, con las mallas de los árboles de Camilo y del paquete tropical. A esa distancia no pueden tapar puestos desde las cámaras.
- **Más realismo, segunda tanda (2026-11-01, Camilo: "lo más realista posible"):**
    - **Entrada:** por el borde oeste, de la esquina noroeste al árbol 1 (y de 0 a 7,4 m, 30 cm antes del tronco). Es una carretera como `docs/referencias/carretera.webp`: asfalto de 7,4 m con línea ámbar en cada orilla y blanca discontinua al centro. Un ramal de 14 m sale hacia el Oeste y desemboca en T, con esquinas curvas de 3,5 m y línea de pare, en una vía Norte-Sur de 250 m que sale del cuadro de la cámara C por los dos lados (la vía es un supuesto: Camilo pidió que el ramal fuera corto y llevara a alguna parte). `M_Asfalto` usa una textura sintética de piedra y betún, sin variación a gran escala para que no se note la repetición, con humedad y charcos. La vegetación y el fondo dejan libre la calzada con 1,2 m de holgura. Solo la ve la cámara C. `Scripts/generar_entrada.py`.
    - **Flechas:** como en la foto `docs/referencias/flechas_pasillo.webp`: dos flechas blancas en sentidos contrarios en la mitad de cada pasillo, circulando por la derecha. Largo 1,70 m y cabeza de 60 cm (estimados en la foto y limitados por los 2,2 m de ancho del pasillo). Se agregó un par en la franja oeste a la altura de la tercera fila doble, porque en la mitad exacta cae el cruce con un pasillo. `Scripts/generar_flechas.py`.
    - **Hojas:** las calcomanías eran planas, con la sombra pintada, demasiado anaranjadas e iguales en todas las escenas (y al principio solo cubrían el 1,3 % del piso, porque los árboles quedan fuera del lote). Se reemplazaron por mallas 3D (`Scripts/generar_hojas.py`): cada hoja curvada y doblada por el nervio, de 5,5 a 15 cm, con atlas procedural en los cafés apagados de la foto, sombra real y material que se moja. 6 capas de ~1300 hojas en mallas únicas; cada escena muestra de 1 a 4 capas (de ~1 a ~4 hojas por m² de media). Más densas bajo las copas, en manchas y contra los topes.
    - **Motos en desorden:** cada escena tiene de 3 a 10 % de las motos en puesto mal puestas (torcidas 12-32°, salidas 35-115 cm hacia el pasillo o montadas sobre la línea) y unas pocas fuera de los puestos: parqueadas en mitad del pasillo, circulando por su carril con piloto o empujadas a mano. Nunca se solapan con otra moto más de lo que ya se tocaban las de filas dobles (hasta 2 cm de caja, punta con punta sobre el tope, en menos del 2 % de las escenas). Las que salen de su puesto usan actores 86-255, cuyo stencil no se repite.
    - **Personas:** 34 mallas horneadas de 6 modelos (`Scripts/personas_mallas.py`, créditos en `docs/CREDITOS.md`). `importar` solo acepta mallas estáticas, así que cada pose es una malla; las poses con moto salen de cinemática inversa sobre el esqueleto de Nathan y Sophia, con asiento, manubrio y posapiés medidos en los 11 modelos, y la altura se ajusta por modelo (`ASIENTO` en `personas.py`). Los pliegues son de piel lineal: sirven desde las cámaras, no de cerca. Una media de 7 personas por escena (hasta 16). Actividades: caminando, de pie junto a una moto o conversando en pareja, vigilante frente a la caseta (50 %), montado, a horcajadas, bajándose, empujando y sentado de lado. **No se anotan** (detector de una sola clase): sirven de distractor y para tapar motos; en la máscara son escenario. Probado: 2210 motos en 21 imágenes, coincidencia silueta-máscara mediana 1,000, mínima 0,991.
- **Más realismo, tercera tanda (2026-11-01, Camilo):**
    - **Pata lateral:** las motos parqueadas van recostadas 7-12° a su izquierda, girando sobre la línea de las ruedas; `colocacion` y `anotacion.al_mundo` usan la misma rotación (roll de Unreal, positivo = derecha abajo, con signo según `yaw_malla`). Derechas: las que se mueven, las que alguien sostiene, la mitad de los scooters y el 5 % del resto (soporte central). La pata no se modeló aparte: mide unos 3 cm de grueso y desde las cámaras ocupa 1-2 píxeles.
    - **Color:** solo cambia la pintura. `M_MotoPBR` reemplaza el tono donde el color está saturado y no es casi negro (saturación desde 0,22-0,42 y luminancia desde 0,012-0,03), conservando luces y sombras con `LuzPintura` medida por instancia (`Scripts/colores_motos.py`). Cada actor recibe el color por Custom Primitive Data, sin instancias nuevas. El 30 % conserva el color de fábrica y las demás usan los pesos de `COLORES_MOTO`. Sin datos el material no cambia nada, por eso las personas pueden seguir usándolo.
    - **Amanecer y atardecer (transición):** ~12 % de las escenas, de 5:30 a 6:15 y de 17:45 a 18:45. Primero se excluyeron por comodidad de la simulación; Camilo pidió incluirlos porque las cámaras reales graban esas horas, con su mala luz. Son lo más difícil para un detector (poca luz, poco contraste, contraluz, sombras largas, reflectores encendiéndose), así que pesan más que su duración. La luz direccional sigue siendo el sol hasta −10°: comprobado que bajo el horizonte la atmósfera corta su luz directa, sin iluminar desde abajo, y deja el resplandor. EV100 de −2 a 14. La cámara aplica balance automático de mundo gris (50-80 %), porque el cielo tiñe el piso de morado. Probado: como mucho 0,6 % de píxeles quemados.
    - **Noche:** ~28 % de las escenas, de 18:45 a 22:30 (hasta que terminan las clases, asumido). Encendidos los 3 reflectores; la luz direccional pasa a ser una luna de 0,02 a 0,3 lux en una posición al azar, porque la niebla (luminancia propia en 0) y la luz del cielo (captura en tiempo real) dependen de ella y se oscurecen solas. Exposición EV100 de −3 a 7 con −0,7 EV de sesgo. Una moto cuyo brillo medio visible baja de 14/255 se descarta: de noche, lejos de los reflectores, no se distingue y sería una etiqueta falsa. En la prueba fueron 45 en 9 imágenes nocturnas.
    - **Aspecto de cámara** (`pipeline/aspecto_camara.py`): reemplaza al desenfoque, ruido y JPEG de la fase 5. Distorsión de barril fija por cámara (k1 de −0,10 a −0,14). Como recorta la imagen, ahora se captura con FOV horizontal 98° y visor a 102°: el resultado ve 47,6-48,1° a cada lado y 29,5-30,5° en vertical, igual o más que los 90° originales (45° y 29,4°). Las cajas se calculan con la misma distorsión; la visibilidad se mide en la máscara sin distorsión y lo que el recorte deja fuera cuenta como no visible. Luego: desenfoque 0,45-1 px, balance por cámara, saturación 0,72-0,92 (0,6-0,85 de noche), negros levantados, viñeta, manchas fijas del lente, gotas con lluvia, ruido de 1,2-3,5 niveles (4,5-9 de noche), definición efectiva 70-95 %, enfoque digital, fecha, hora y nombre de cámara sobreimpresos y compresión en dos pasadas (calidad 32-60 y 78-92). Todos estos valores son estimados: no hay ningún cuadro real con el que calibrarlos.
- **Terreno:** 4 km de lado (en vez de 200 m) para que el borde no se vea desde ninguna vista.
- **Cámaras:** el lente queda 25 cm delante del eje del poste, hacia donde mira; filmback 23,76 × 13,365 mm y focal 11,88 mm (FOV horizontal 90°, 16:9), sin desenfoque. Poses ajustadas por `Scripts/cobertura_camaras.py` con oclusión por las copas (elipsoides medidos en las mallas, al 85 % del radio porque el follaje deja huecos), los troncos y la caseta (detalle en `docs/cobertura_camaras.md`). Con los postes del 2026-11-01: A yaw 43,8° / pitch −29° (265 puestos), B −39,5° / −36° (260), C 158,1° / −25° (245); entre las tres, los 340. La cámara A ve el alero de la caseta en la esquina inferior derecha y la C tiene hojas del árbol 8 en su borde izquierdo.
- **Puestos:** el tag `modulo:` y la carpeta usan el nombre del apéndice A (`Doble_1_N`, `Doble_1_S`, …). Plano marcador azul (#3D7FD9), oculto en juego, sin colisión ni sombra.
- **Colores no especificados:** tierra/afirmado #8A7B66, caseta #D2D2CC, poste #7F7F7B, cuerpo de cámara #E8E8E4, tronco #5A4433.
- **Motos reales (2026-10-31):** 11 modelos de Sketchfab descargados por Camilo (10 CC-BY 4.0 y 1 con licencia estándar de Sketchfab; créditos en `docs/CREDITOS.md`): AKT TT DS 200, Bajaj Pulsar 135, Naked 125cc, Yamaha DT 125, Honda NXR Bros, Derbi DS-50, scooter escaneado, Yamaha YZF-R3, cub con parabrisas, motocross y scooter eléctrico de domicilios. `StaticMeshTools.import_file` solo acepta FBX/OBJ, así que `Scripts/gltf_a_obj.py` convierte cada glTF a OBJ normalizado al largo real del modelo (tabla `MODELOS` de `motos.py`), centrado y apoyado en el piso; se descartan los pisos de presentación (la 125cc traía un disco de 294 m). Materiales `M_MotoPBR` con todos los mapas del glTF; los vidrios quedan opacos, oscuros y brillantes porque todas las motos usan Nanite (no admite translucidez). El frente de cada modelo se fijó mirando `docs/capturas/motos_orientacion.png` (`YAW_MODELO`). Cada moto de una escena sortea su modelo según su peso (más peso a las de calle y doble propósito comunes en Colombia). Los modelos reales conservan sus colores de fábrica: la variedad de color sale de la mezcla de modelos.
- **Regla de líneas con modelos reales:** con espejos, las motos miden hasta 95 cm de ancho (más que el puesto). La regla de "no cruzar líneas" se aplica a la huella en el suelo (lo que está por debajo de 40 cm: ruedas, bajos), que no puede salir más de media línea; la caja completa (con espejos y manubrio) solo tiene que quedarse en su mitad del espacio entre puestos, para que dos motos vecinas no se choquen.
- **Orientación confirmada (fase 4):** Camilo revisó en Google Maps que el lado angosto cercano a la caseta es el norte (Y = 0) y que la caseta queda al oeste: el sol sale por +X y se oculta detrás de la caseta.
- **Sol (fase 4):** no se usa el actor SunSky (plugin SunPosition, que pediría reiniciar el editor). `Scripts/sol.py` calcula elevación y azimut con el algoritmo de la NOAA para 1,61° N, −75,61° W, UTC−5 y gira la luz direccional (norte = −Y). Comprobado: sale por el este hacia las 6:00 y se pone por el oeste hacia las 18:00; a mediodía pasa cerca del cenit (al norte en junio, al sur en diciembre). Cada escena sortea un día del año.
- **Franja horaria:** al principio se muestreaba solo de 6:15 a 17:45; desde el 2026-11-01 hay día, transición y noche (ver "Más realismo, tercera tanda").
- **Exposición:** se activó el rango extendido de exposición automática del proyecto (EV100) y un PostProcessVolume global con histograma entre EV100 6 y 16, adaptación casi instantánea (reproducible) y sesgo por clima (−0,5 EV con sol, −0,8 EV cubierto o con lluvia). El sol vale 100 000 lux; la atmósfera y las nubes lo atenúan.
- **Concreto:** su albedo se bajó un 20 % respecto a la foto del celular (que aclara los medios tonos); con el sol de mediodía salía quemado.
- **Climas:** el material simple de nubes volumétricas solo produce cúmulos sueltos, nunca un cielo cerrado. Para nublado y lluvia, además de nubes densas, la atmósfera se vuelve blanquecina (Mie alto, Rayleigh bajo) y el sol directo se atenúa (15 % nublado, 6 % lluvia ligera, 3 % lluvia fuerte). Parámetros por clima en `CLIMAS` de `Scripts/clima.py`. Niebla matutina hasta las 8:30 con probabilidad 30 %; piso mojado sin lluvia (llovió hace poco) con probabilidad 25 % en días nublados. Cambiar parámetros de `MI_Nubes` no refresca las nubes: `clima.py` reasigna el material en cada escena.
- **Lluvia:** `NS_Lluvia` (Niagara, GPU) a partir de la plantilla HangingParticulates: caja sobre el lote, caída de 8,5 m/s, estelas alineadas con la velocidad; hasta 100 000 gotas por segundo (`User.TasaLluvia`). El toolset no deja editar el tamaño no uniforme del sprite, así que la estela es una línea dibujada por el material `M_GotaLluvia` dentro de un sprite cuadrado. Desde 6 m las gotas se ven como estelas tenues, más claras contra fondos oscuros; lo más visible de la lluvia es el piso mojado (más oscuro y con reflejos) y la bruma.
- **Lluvia en tiempo real (fase 5):** con el visor en tiempo real el sistema llega a su densidad completa y las gotas que pasaban junto al lente salían como manchas (parecía nieve). `M_GotaLluvia` las desvanece entre 3 y 9 m de la cámara; estelas de 25–45 cm, línea de 1/14 y opacidad 0,5.
- **Captura (fase 5):** sin Python del editor no hay forma de exportar un render target, así que las imágenes salen de `CaptureViewport` (el visor del editor) con estos ajustes del visor, hechos en sus menús con el SlateInspector del MCP (`pipeline/visor.py`, menús en español):
  - Vista de juego (G): sin íconos, ejes ni volúmenes del editor.
  - Campo de visión del visor 94°: el visor mide 1523 × 808 (más ancho que 16:9) y con 90° le faltaba alto. Se recorta el rectángulo central que ve exactamente 90° en horizontal con 16:9 y se escala a 1280 × 720 (`anotacion.recortar_captura`). El FOV necesario se recalcula si cambia el tamaño del visor.
  - Porcentaje de pantalla 100 (anulación del visor): el editor renderizaba al 88,8 % y reescalaba.
  - Visor en tiempo real y "Usar menos CPU en segundo plano" desactivado (preferencias del editor): sin eso, con el editor sin foco, la exposición, las nubes y la lluvia no avanzan.
- **Máscaras (fase 5):** cada `Moto_###` escribe en Custom Depth con stencil (### − 1) % 255 + 1. El material de postproceso `M_MascaraMotos` (reemplaza al tonemapper, en `Postproceso_Mascara`, apagado salvo durante la captura de la máscara) escribe en rojo el stencil donde la moto se ve (su Custom Depth coincide con la profundidad de la escena) y en verde el stencil de la moto más cercana aunque la tape el escenario. El antialiasing temporal mezcla esos valores en los bordes (incluso al 100 % de pantalla), así que la máscara se captura con el antialiasing apagado y la imagen con él encendido: `ShowFlag.AntiAliasing 0` / `1` escrito en la consola del editor (campo "Cmd", con el SlateInspector) y confirmado en el log; la casilla del menú Mostrar dejaba de funcionar si otra ventana del editor tapaba la barra del visor. Comprobado: 0 píxeles con valores mezclados (antes 20 792 de 79 223). Cada máscara se revisa al capturarla (sin superposiciones del editor ni stencils que no sean de motos de la escena).
- **Prueba de la fase 5 (semillas 1–17, `dataset/prueba_fase5/`, fuera de git):** 51 imágenes, 6208 motos anotadas (de 24 a 259 por imagen, mediana 125) y 1895 descartadas, todas por verse menos del 30 % (ninguna por tamaño: la caja más chica mide 16 × 19 px). Las 51 se revisaron con las cajas dibujadas por `pipeline/dibujar_cajas.py`: cajas ajustadas, motos detrás de troncos y copas o fuera del cuadro bien descartadas y ninguna moto visible sin caja en las escenas poco ocupadas. Unos 22 s por escena (3 imágenes). Hojas en `docs/capturas/fase5_*`.
- **Cajas (fase 5):** vértices reales del mesh (los OBJ de `Recursos/motos_obj`, agrupados en una rejilla de 1 cm; en el marco de Unreal Y se invierte) con la colocación de `poblar_motos.py`, proyectados con la pose de la cámara (más su variación de ±1°), FOV horizontal 90° y 1280 × 720, recortados al borde. Las cajas de los 11 modelos coinciden con las del editor con menos de 3 mm de diferencia y la silueta proyectada calza con la máscara (mediana del 99 % de los píxeles de la máscara dentro de la silueta). La caja cubre la moto entera aunque una parte esté tapada.
- **Filtro de visibilidad:** fracción visible = píxeles de la silueta proyectada donde la máscara muestra esa moto / píxeles de la silueta donde hay alguna moto (canal verde) o que quedan fuera de la imagen. Así cuenta igual lo que tapa otra moto, un árbol o la caseta y lo que queda fuera del cuadro, y no cuenta el borde de más de la silueta rasterizada. Se anota la moto si se ve al menos el 30 % y su caja recortada mide al menos 12 × 12 px; las demás quedan en `meta/*.json` con el motivo.
- **Variación por cámara:** yaw y pitch ±1°, exposición ±0,3 EV, desenfoque gaussiano de 0,3 a 1,0 px en el 60 % de las imágenes, ruido gaussiano de 1 a 4 niveles y JPEG de calidad 60 a 92. Todo determinista por semilla.
- **Moto placeholder (fase 3):** no hay modelo de moto en el proyecto. Desde que hay modelos reales, el placeholder solo se usa si `Scripts/datos/modelos_moto.json` no existe. `/Game/Motos/SM_Moto_Placeholder` mide 200 × 75 × 110 cm (cuerpo 130 × 35 × 45, ruedas Ø 60 × 12 a ±70 cm, horquilla y manubrio de 75 cm), frente en +X. Para usar un modelo real: importarlo, poner su ruta en `MALLA_MOTO` de `Scripts/motos.py` (y `YAW_MALLA` / `SLOT_COLOR` si hace falta) y ejecutar `generar_motos.py --solo-malla`; la colocación usa la caja medida del mesh, así que no importa dónde tenga el pivote.
- **Pool de motos:** 340 actores `Moto_###`, uno por puesto (`Moto_027` va en `Puesto_027`), con tag `moto` y `puesto:###`, Custom Depth con stencil 1, móviles y sin colisión. Cada escena solo cambia visibilidad, posición, giro y color (`poblar_motos.py`). Las motos sin puesto ocupado quedan ocultas en el centro de su puesto, para que el estado del nivel dependa solo de la semilla.
- **Aleatorización:** ocupación sorteada con una mezcla 20 % casi vacío (0–15 %), 60 % intermedio (15–85 %) y 20 % casi lleno (85–100 %); exactamente entre el 10 y el 15 % de las motos invertidas (fracción sorteada por escena); colores negro 30 %, rojo 15 %, azul 15 %, blanco 12 %, gris 10 %, plateado 8 %, naranja 5 %, verde 5 %.
- **Ruido sin cruzar líneas:** con ±5 cm y ±5° una moto de 200 × 75 podría pasar la línea; se descartan las combinaciones que sacan la huella más de 5 cm (media línea) fuera del puesto. Medido: como mucho 5,0 cm.
- **Custom Depth-Stencil:** el proyecto quedó en `EnabledWithStencil` (antes `Enabled`, sin stencil).
- **Editor minimizado:** con el editor minimizado Unreal reduce su actividad y los scripts por MCP van mucho más lentos. Conviene tenerlo visible (o desactivar "Usar menos CPU en segundo plano" en las preferencias) para la generación en lote.
- **Capturas de revisión:** salen del visor del editor (autoexposición del editor, sprites visibles). Si el visor es más ancho que 16:9, las vistas de cámara llevan franjas negras arriba y abajo para conservar el FOV horizontal de 90°. El `SM_SkySphere` de la plantilla sigue en el nivel; se revisa en la fase 4.

### 10.2 Lote real (2026-11-11)

Con el video de las cámaras reales 1 y 3 (2026-11-09) y su calibración (`pipeline/calibrar_reales.py`), varios supuestos de la sección 10 cambiaron. Lo que sigue manda sobre lo de arriba.

- Las cámaras A y C del simulador son las reales 1 y 3: tienen su pose, FOV, centro óptico y lente (`pipeline/modelo_camara.py`). La B sigue en su poste, con la óptica de la 1.
- Las filas dobles tienen 26 puestos por lado y llegan al borde Oeste como las sencillas: son 364 puestos.
- La pintura es amarilla en Doble_5, Doble_6 y Sencillo_S, blanco hueso en el lado Norte de Doble_3 y blanca en el resto. Está gastada a trozos, según el mapa medido en `Scripts/desgaste_lineas.py`.
- Los topes miden 10 cm de alto, tienen un costado casi vertical con una arista viva y el lomo redondeado, y son blancos enteros.
- La caseta y el poste de la cámara 1 tienen las medidas del video. El árbol 8 va 6 m al Este de donde se marcó, porque tapaba la cámara 3.
- Detrás del lote, cada cámara ve el fondo real de su video (`Scripts/generar_fondo_real.py`). La sombra de la mañana la dan árboles invisibles al Este (`Scripts/sombras_este.py`).
- El tono del piso por zonas, el color de la pintura y el procesado de la cámara (balance, nitidez, color, compresión) se igualaron con el video. Están en `Scripts/piso_lote.py`, `Scripts/generar_materiales.py` y `pipeline/aspecto_camara.py`.

## Apéndice A: código de referencia del layout (Python, verificado)

Genera 340 puestos, 218 líneas y 196 topes; ningún puesto sale del lote ni se solapa; ninguna línea ni tope cruza un puesto. Unidades en cm, origen y ejes según la sección 3. Cada rectángulo es `[x0, y0, x1, y1]`.

```python
# Generador de referencia del layout (cm, origen = esquina NO del lote, +X Este, +Y Sur)
W, LW, L, TD, TW = 90, 10, 200, 16, 60          # ancho interior puesto, linea, largo puesto, fondo tope, ancho tope
MX, MY, AISLE = 30, 15, 200                      # margen N/S, margen E/O, pasillo
N_S, N_D, N_DOBLES = 26, 24, 6                   # puestos sencillo, por lado en doble, cantidad de dobles
PITCH = W + LW

def build_layout():
    ws = L + TD + LW            # 226
    wd = 2*L + TD + 2*LW        # 436
    lote_x = 2*MY + N_S*W + (N_S+1)*LW                         # 2640 (E-O)
    lote_y = 2*MX + 2*ws + N_DOBLES*wd + (N_DOBLES+1)*AISLE    # 4528 (N-S)
    mods, y = [], MX
    mods.append(dict(nombre="Sencillo_N", tipo="S", y0=y, largo=ws)); y += ws
    for k in range(1, N_DOBLES+1):
        mods.append(dict(nombre=f"Pasillo_{k}", tipo="P", y0=y, largo=AISLE)); y += AISLE
        mods.append(dict(nombre=f"Doble_{k}", tipo="D", y0=y, largo=wd)); y += wd
    mods.append(dict(nombre=f"Pasillo_{N_DOBLES+1}", tipo="P", y0=y, largo=AISLE)); y += AISLE
    mods.append(dict(nombre="Sencillo_S", tipo="S", y0=y, largo=ws)); y += ws
    assert y + MX == lote_y

    def xl(i): return MY + PITCH*i      # inicio (X) de la linea separadora i, i=0..26; los dobles usan i=2..26
    slots, lines, topes = [], [], []    # rect = [x0, y0, x1, y1]
    n = 0
    for m in mods:
        y0 = m["y0"]
        if m["tipo"] == "S":
            norte = m["nombre"] == "Sencillo_N"
            for i in range(N_S+1):      # separadoras (paralelas a Y)
                lines.append([xl(i), y0, xl(i)+LW, y0+ws])
            cy = y0 + (ws-LW) if norte else y0                   # linea de cierre, lado del pasillo
            lines.append([MY, cy, MY+N_S*PITCH+LW, cy+LW])
            ty = y0 if norte else y0+ws-TD                       # tope al fondo (norte en Sencillo_N, sur en Sencillo_S)
            for i in range(N_S):
                topes.append([xl(i)+LW+(W-TW)/2, ty, xl(i)+LW+(W+TW)/2, ty+TD])
                s0 = y0+TD if norte else y0+LW
                n += 1
                slots.append(dict(id=n, modulo=m["nombre"], i=i, cx=xl(i)+LW+W/2, cy=s0+L/2,
                                  yaw=-90 if norte else 90, rect=[xl(i)+LW, s0, xl(i)+LW+W, s0+L]))
        elif m["tipo"] == "D":
            for lado in ("N", "S"):
                for i in range(N_D):
                    ii = i + 2
                    s0 = y0+LW if lado == "N" else y0+LW+L+TD
                    n += 1
                    slots.append(dict(id=n, modulo=f'{m["nombre"]}_{lado}', i=i, cx=xl(ii)+LW+W/2, cy=s0+L/2,
                                      yaw=90 if lado == "N" else -90, rect=[xl(ii)+LW, s0, xl(ii)+LW+W, s0+L]))
            for ii in range(2, N_D+2+1):
                lines.append([xl(ii), y0, xl(ii)+LW, y0+wd])
            x_a, x_b = xl(2), xl(N_D+2)+LW
            lines.append([x_a, y0, x_b, y0+LW])
            lines.append([x_a, y0+wd-LW, x_b, y0+wd])
            for i in range(N_D):
                ii = i+2
                topes.append([xl(ii)+LW+(W-TW)/2, y0+LW+L, xl(ii)+LW+(W+TW)/2, y0+LW+L+TD])
    return dict(lote=(lote_x, lote_y), modulos=mods, puestos=slots, lineas=lines, topes=topes)

if __name__ == "__main__":
    d = build_layout()
    print(d["lote"], len(d["puestos"]), len(d["lineas"]), len(d["topes"]))
```

## Apéndice B: árboles (cm, mismo sistema de la sección 3)

> Reemplazado el 2026-11-01 por los 12 árboles que marcó Camilo (sección 10.1). Se conserva como referencia.

`arboles` = lista de `[x, y, r]` (centro de la copa y radio), índice 0 = `Arbol_001`. `troncos_movidos` indica, por índice (base 0), la posición corregida del tronco cuando el centro de la copa caería dentro del lote, la caseta o muy cerca de un poste.

```json
{
  "unidades": "cm",
  "arboles": [
    [-2361,6361,361], [-2028,6361,361], [-2361,6028,361], [3819,-403,361], [4625,-417,361], [-1778,6139,361], [5500,-431,361], [4153,-458,361],
    [4958,-458,361], [-2361,5694,361], [-2042,5931,361], [3542,-611,361], [-1528,6361,361], [3653,-111,361], [5236,-653,361], [4417,-681,361],
    [-2361,5361,361], [5222,-236,361], [4375,-194,361], [-1528,5917,361], [3944,-722,361], [4028,-139,361], [4750,-736,361], [3236,-750,361],
    [4819,-139,361], [-2042,5597,361], [597,5278,361], [3514,194,361], [2417,-1028,361], [5500,-42,361], [-2361,-597,361], [2903,-875,361],
    [931,5319,361], [5500,-861,361], [-69,4889,361], [3375,-319,361], [-2361,5028,361], [1264,5361,361], [306,5111,361], [1597,5375,361],
    [3514,-944,361], [5028,-931,361], [-1278,6139,361], [4194,-944,361], [4569,83,361], [-1264,5708,361], [-1708,5625,361], [-139,4556,361],
    [2264,-1333,361], [3458,528,361], [3861,153,361], [2097,-1694,361], [-2042,5264,361], [1917,5514,361], [4528,-1000,361], [5083,69,361],
    [42,-917,361], [-2361,-264,361], [4236,125,361], [-417,-583,361], [-2361,-931,361], [3069,-458,361], [3833,-1042,361], [-2028,-639,361],
    [3236,-14,361], [2597,-736,361], [375,5528,361], [2194,-778,361], [2722,-1167,361], [736,5597,361], [3167,-1083,361], [-333,4264,361],
    [28,-1250,361], [792,5000,361], [3194,319,361], [-347,5083,361], [-2361,69,361], [3458,1681,361], [1792,-1833,361], [3431,861,361],
    [-1028,6361,361], [-2361,458,361], [-292,-1889,361], [5292,-1139,361], [2125,5778,361], [-1000,5486,361], [1875,5181,361], [5361,264,361],
    [250,4778,361], [3417,2014,361], [-14,5222,361], [1125,5042,361], [-2042,4931,361], [-750,-681,361], [-97,-1569,361], [4833,292,361],
    [3444,1194,361], [1069,5639,361], [-2361,4694,361], [-403,-250,361], [1403,5667,361], [-486,3917,361], [2361,6319,361], [4806,-1194,361],
    [1458,5069,361], [3792,486,361], [2042,-1083,361], [-1097,-819,361], [2292,-1972,361], [-1694,-722,361], [-1014,5931,361], [-1444,5417,361],
    [-417,4750,361], [3472,-1278,361], [-2361,-1264,361], [-653,5264,361], [4097,-1264,361], [69,4292,361], [-389,83,361], [-403,417,361],
    [-83,-597,361], [3417,2347,361], [-292,-903,361], [2569,-1472,361], [2208,5181,361], [-556,3583,361], [333,-1111,361], [-2028,-306,361],
    [-528,-2125,361], [4472,403,361], [1931,-1403,361], [1569,-2097,361], [2736,-431,361], [3153,667,361], [-1708,5208,361], [-625,2583,361],
    [292,-694,361], [4431,-1319,361], [1722,5792,361], [1847,-806,361], [181,5806,361], [583,4736,361], [-2028,-972,361], [4125,444,361],
    [-528,2944,361], [2931,-153,361], [2986,-1375,361], [750,5931,361], [2361,-486,361], [2389,5986,361], [-375,750,361], [-2042,4597,361],
    [-2361,792,361], [-597,-1750,361], [3764,819,361], [3583,2639,361], [3681,1431,361], [3222,1444,361], [5069,-1403,361], [-667,4208,361],
    [3778,1778,361], [-694,6361,361], [1500,-1667,361], [5500,569,361], [5500,-1403,361], [986,4722,361], [2319,5500,361], [-2028,28,361],
    [-1097,-1153,361], [2028,-486,361], [-722,-347,361], [-1375,-625,361], [2083,6125,361], [1986,-2111,361], [42,-1875,361], [-2056,597,361],
    [3792,-1403,361], [5111,486,361], [1736,4875,361], [-306,-1236,361], [-431,3264,361], [2889,181,361], [250,-1500,361], [-125,4000,361],
    [-292,5417,356], [4736,611,356], [3139,1819,350], [-2069,-1444,347], [-750,5708,347], [3139,1028,347], [-611,2250,344], [3694,4778,344],
    [-111,6361,344], [-194,-2208,336], [597,-1319,333], [2472,4972,333], [-1194,5194,333], [-1694,-389,333], [-1403,-958,333], [361,4458,331],
    [3486,5069,331], [2583,-2153,328], [3625,2972,325], [-1708,4875,325], [2847,514,319], [1208,5944,317], [-1028,-486,314], [3125,2181,314],
    [2583,-1806,311], [-1181,-1486,306], [-958,2500,306], [3125,2514,306], [-236,3681,306], [2694,6361,306], [-611,-1000,303], [1319,4764,303],
    [3708,2181,303], [-708,4931,300], [-681,4542,297], [3514,-1611,297], [-69,-264,292], [1250,-2194,289], [-2278,4361,283], [2069,4875,283],
    [4708,-1514,278], [2264,-2306,272], [-819,3903,269], [958,-1514,267], [-694,6028,264], [-875,3472,264], [-681,611,264], [-889,-1556,258],
    [5500,2861,258], [1708,-1111,253], [-694,250,253], [-1694,-1056,250], [583,-889,250], [-708,-14,250], [-2361,-1597,247], [-431,-2444,242],
    [4083,-1597,242], [1417,-2403,236], [264,4014,236], [750,6264,236], [-2361,1125,233], [181,-375,233], [2847,-1681,228], [-83,514,228],
    [1500,6042,225], [-56,14,222], [-97,250,222], [431,6028,222], [3875,2806,219], [-1444,-1597,214], [-306,2694,211], [-56,6042,208],
    [125,-2208,208], [-764,3250,208], [1597,-1347,206], [125,6139,206], [3556,3264,206], [1208,-1500,203], [-847,2833,203], [3389,5361,203],
    [3236,-1597,200], [3861,1139,197], [-792,-2333,197], [3500,-2139,197], [2583,5708,194], [1639,-2431,194], [2722,6069,194], [-861,-2153,192],
    [514,-444,186], [3208,5194,186], [-681,889,186], [-139,986,183], [2847,-2319,181], [3542,-1958,181], [4333,708,181], [3389,5556,181],
    [2597,-125,181], [4111,1736,181], [-194,2986,181], [1278,-1917,178], [4097,778,175], [5500,3958,175], [611,-597,172], [2861,833,172],
    [-319,2444,172], [-139,5708,172], [-694,1931,167], [-847,-1972,167], [-653,-2458,164], [1556,-639,164], [2917,1583,164], [2569,5264,164],
    [4472,806,161], [444,4153,158], [-2361,1347,158], [1028,-2042,156], [-347,1083,156], [-528,1944,156], [2181,-2542,153], [4764,-2319,153],
    [4306,-1639,153], [1542,-944,153], [1514,-792,153], [-389,6208,153], [1694,-500,153], [1750,6125,153], [-1431,4986,150], [4458,-1653,150],
    [-1194,2347,150], [2944,2736,150], [5333,2681,147], [722,4431,147], [-1819,-1653,139], [2194,-194,139], [-1861,319,139], [3472,4542,139],
    [-153,5875,139]
  ],
  "troncos_movidos": {
    "117": [-80, 4292],
    "119": [-429, 409],
    "150": [-375, 712],
    "180": [-436, 3294],
    "199": [361, 4608],
    "204": [2789, 464],
    "242": [-80, 4014],
    "249": [-80, 14],
    "274": [-681, 712],
    "275": [-31, 986],
    "297": [444, 4608],
    "300": [-31, 1083],
    "315": [722, 4608]
  }
}
```
