# Monitor político

Lo que deciden cada día el Gobierno, el Congreso y el Senado y las comunidades autónomas, contado sin jerga y con enlace a la fuente de cada dato.

Línea editorial: web progresista declarada (lema de la portada y del pie). La información (resumen del día, votaciones, gobiernos, presupuestos, economía y redes) cuenta hechos con su fuente y sin adjetivos; la opinión va solo en el blog, etiquetada como “Análisis y opinión”. Las cifras se comprueban y los bulos se desmienten afecten a quien afecten.

Web: https://monitorpolitico.github.io/monitor-politico-datos/ (proyecto en pruebas).

Comillas: en todos los textos (web, blog, carrusel, vídeo y textos de Instagram y TikTok) se usan comillas “ ”, nunca « », también al copiar títulos oficiales. `scripts/validar.py` y `scripts/redes/render.py --validar` dan error si encuentran « ».

## La web

- `docs/index.html`: la página. No contiene datos; los carga de `docs/datos/`.
- `docs/datos/barridos.json`: un barrido por día (titular, resumen y noticias con su “Qué significa” y su fuente).
- `docs/datos/presupuestos.json`: situación de los presupuestos del Estado y de las 17 comunidades.
- `docs/datos/fechas.json`: próximas fechas.
- `docs/datos/glosario.json`: los términos que la página enlaza y explica.
- `docs/datos/gobiernos.json`: quién preside cada comunidad, con qué socios y escaños, y quién preside cada diputación, cabildo y consell, con la población oficial (INE, 1 de enero de 2025).
- `docs/datos/bulos.json`: bulos ya desmentidos por verificadores (Maldita.es, Newtral, EFE Verifica o Verificat), resumidos y enlazados.
- `docs/datos/balance.json`: balance de legislaturas. `anterior`: promesas de la XV legislatura con su estado (`cumplida`, `a-medias`, `no`), qué pasó, por qué y la fuente. `actual`: propuestas de PP y Vox por temas; cada propuesta puede llevar `estado` (`programa`, `acuerdo`, `en-marcha`, `aprobada`, `descartada`) para seguir su cumplimiento.
- `docs/datos/internacional.json`: sección Internacional. `indicadores` (precios que se notan en España: gasolina, diésel, Brent, rebajas de impuestos), `noticias` (lo que pasa fuera y cómo afecta a España, con `tema`: energia, seguridad, ue, comercio, migracion u otros), `cadenas` (explicaciones de cómo llega a tu bolsillo) y `vigilar` (fechas y asuntos pendientes).
- `docs/datos/blog.json`: entradas del blog, una por día (la escribe la tarea diaria). Cada una: `fecha`, `titulo` (una pregunta), `entradilla`, `temas`, `secciones` (`h` subtítulo y `p` lista de párrafos) y `fuentes` (`t` y `url`). Entre 300 y 800 palabras. Explica datos: qué se sabe, qué no y por qué; no opina sobre partidos ni personas.
- `docs/datos/ceutamelilla.json`: sección Ceuta y Melilla. `intro` y `claves` (contexto fijo: qué son, frontera, entrada masiva de julio de 2026, devoluciones en caliente, menores, Marruecos y aduanas, partidos), cada clave con `fuentes`. Las noticias de la sección salen solas de `barridos.json` e `internacional.json` cuando llevan `ccaa` ceuta o melilla o las nombran. Ceuta y Melilla son territorios como las comunidades (ids `ceuta` y `melilla` en noticias, presupuestos y boletines), y hay un tema de noticias `migracion`.
- `docs/datos/economia.json`: sección “La economía en gráficos”. Lo genera `scripts/economia.py` con la acción “Datos económicos (INE y Eurostat)”, los días 4 y 19 de cada mes; no se edita a mano. Cada serie tiene título (`t`), unidad (`u`), periodicidad (`per`: A anual o T trimestral), fuente con enlace y los datos en `s` como `[periodo, valor]` (el periodo es un año o “AAAA-Tn”). Si una fuente falla, se conservan los datos anteriores y se anota en `avisos`. Fuentes: Eurostat (PIB, renta por habitante en poder de compra, IPC armonizado con el alquiler, precio de la vivienda, salario mínimo, sueldo medio, deuda y déficit) e INE (paro de la EPA e índice de precios de vivienda en alquiler).
- `docs/datos/votaciones-xv.json`: todas las votaciones del Pleno de la XV legislatura (2023-2026), generado desde los datos abiertos del Congreso. No se edita a mano. Cada votación: `[id, fecha, tipo, texto, detalle, resultado (a/r/e), [sí, no, abst., no vota], votos por partido en el orden de “partidos” (o null si fue por llamamiento)]`.
- `docs/mapa-ccaa.json` y `docs/mapa-provincias.json`: mapas del IGN (CC BY 4.0) vía es-atlas.

Antes de subir cambios a los datos: `python scripts/validar.py` (comprueba el formato y los ordena).

## Encargos

`data/encargos.json`: encargos puntuales para un día concreto (por ejemplo, una noticia que tiene que ir de titular o el retrato que debe llevar la portada de redes). Es una lista; cada encargo lleva `fecha` (AAAA-MM-DD), `web` y/o `redes` con el texto ya preparado e `instrucciones`. La tarea diaria lo lee y cumple el de su fecha, comprobando antes que los datos siguen siendo correctos. No se publica en la web.

## Sumario del BOE

Cada mañana de lunes a sábado, un proceso de GitHub Actions descarga el sumario del Boletín Oficial del Estado desde su [API de datos abiertos](https://www.boe.es/datosabiertos/) y lo guarda en `data/boe/`:

- `AAAA-MM-DD.json`: el sumario completo, tal como lo da la API.
- `AAAA-MM-DD-resumen.json`: solo las disposiciones generales (sección I), con título, identificador y enlaces.
- `ultimo-resumen.json`: el resumen más reciente.

Los textos del BOE son disposiciones oficiales sin derechos de autor (art. 13 de la Ley de Propiedad Intelectual). El texto que vale es siempre el publicado en boe.es.

Para descargar un día concreto: pestaña *Actions* → *Sumario diario del BOE* → *Run workflow* y escribe la fecha.

## Redes sociales

- `docs/redes/AAAA-MM-DD/spec.json`: contenido de la publicación del día para Instagram y TikTok. Campos: `fecha` (texto, por ejemplo “Miércoles, 2 de diciembre”), `variante` (`claro`, `color` u `oscuro`; claro y color se alternan para que el feed haga damero, oscuro es el resumen del sábado), `portada` {titular, sub, grafico opcional}, `claves` (3 a 6, cada una con icono, etq, titular, txt o lista, claro opcional con claro_t, fuente), `cierre` {titular, txt, web, aviso}, `instagram` {texto, alt: un texto por imagen} y `tiktok` {titulo, texto}. Límites de longitud en `scripts/redes/render.py`.
- `portada.grafico` (opcional) dibuja un gráfico de la noticia principal en la portada, en lugar de los arcos. No se usan fotos de personas; la única excepción son los retratos ilustrados hechos con IA de `scripts/redes/retratos/`. Cuatro tipos, definidos en `scripts/redes/grafico.py`:
  - `{"tipo":"hemiciclo","si":179,"no":171,"abst":0,"novota":0,"mayoria":176}`: resultado de una votación con las cifras oficiales exactas. `total` es opcional (350 por defecto; otro número para el Senado o un parlamento autonómico). `"mayoria": 0` quita la línea y la cifra de mayoría, para votaciones que salen con más síes que noes (la mayoría de leyes y decretos).
  - `{"tipo":"mapa","ccaa":"galicia"}`: comunidad autónoma destacada (identificadores de `docs/mapa-ccaa.json`; Ceuta y Melilla se marcan con un punto).
  - `{"tipo":"cifra","valor":"20","unidad":"céntimos por litro","texto":"…"}`: una cifra clave sacada de una fuente oficial (valor de 6 caracteres como mucho, unidad de 30, texto de 70).
  - `{"tipo":"retrato","id":"abascal"}`: retrato ilustrado (hecho con IA) de un político, cuando la noticia de la portada trata de él o ella. Se amplía como fondo de la portada (en el carrusel y en el vídeo), con el texto abajo sobre un degradado. Los retratos disponibles están en `scripts/redes/retratos.json` (id, nombre y archivo en `scripts/redes/retratos/`).
  - `{"tipo":"imagen","url":"https://…","fuente":"Maldita.es","sello":"Falso"}`: la imagen concreta de la que habla la publicación (el mapa, la captura o el montaje de un bulo, por ejemplo), para que se vea cuando el texto dice “este mapa” o “esta imagen”. `url` es la dirección directa del archivo de imagen (jpg, png, webp, gif o avif), normalmente la del artículo del verificador; la acción la descarga como `imagen-portada.*` y, si no puede, lo dice en `errores.txt`. `fuente` sale debajo (“Imagen: Maldita.es”) y `sello` (opcional, máx. 14) se pone encima en rojo, abajo a la izquierda, para que la imagen no se pueda volver a compartir como si fuera verdad. Con imagen, el título de la portada sale algo más pequeño y en el vídeo no sale el subtítulo. No se usan fotos de personas reales. Si la publicación habla de una imagen y no se puede poner, el texto no dice “este mapa” ni “esta imagen”.
- Al subir un `spec.json`, la acción “Imágenes y vídeos de redes” genera `carrusel-NN.png` (1080x1350) y `video.mp4` (1080x1920) en la misma carpeta. Se publican en `https://monitorpolitico.github.io/monitor-politico-datos/redes/AAAA-MM-DD/`.
- `python scripts/redes/render.py --validar AAAA-MM-DD` comprueba un spec sin generar nada.
- `video` (obligatorio): el vídeo de TikTok y del Reel es más corto que el carrusel (15-25 s) y trata un solo tema; lo genera `scripts/redes/video.py`. Campos: `busqueda` (máx. 40, la frase que alguien escribiría en el buscador de TikTok; sale en la primera pantalla, visible desde el primer fotograma, y tiene que estar al principio de `tiktok.texto`), `gancho` (opcional, máx. 80, sustituye a `portada.titular` en el vídeo), `sub` (opcional, máx. 90, sustituye a `portada.sub`), `claves` (lista de claves que salen, 1 = la primera, o `"todas"`; por defecto `[1]`), `breve` (`true`: de cada clave solo titular y fuente, para series de cifras), `completo` (`true`: txt y “Qué significa”; por defecto solo “Qué significa”, o txt si no lo hay) y `compartir` (opcional, máx. 60, frase final para animar a compartir). La duración se calcula por el texto (4 palabras por segundo); si pasa de 28 s se quitan claves del final. `maximo` (opcional, entre 15 y 60) sube ese tope para piezas propias más largas que el vídeo diario, como las de votaciones. `--validar` dice cuánto dura.
- Voz (locución con ElevenLabs): si `scripts/redes/locucion.json` tiene `"activa": true` y el repositorio tiene el secreto `ELEVENLABS_API_KEY`, la acción pone voz al vídeo con `scripts/redes/locucion.py` (voz “Max - Elegant Narration”, modelo y ajustes en `locucion.json`; `tempo` 1.1 la acelera un 10 % sin cambiar el tono). Por defecto la voz lee lo que sale escrito en cada pantalla, sin la fuente: el gancho (o `portada.titular`), de cada clave el titular y el texto que se ve, y en el cierre la frase de `compartir` y “Enlace en la biografía”. Cada pantalla dura lo que dura su audio, así que el vídeo con voz es más largo que sin ella (Max va a unas 2,4 palabras por segundo, unas 2,6 con el tempo 1.1): `--validar` ya estima la duración con voz. Dos campos opcionales en `video`: `narracion`, una lista con lo que dice la voz en cada pantalla (portada, cada clave del vídeo en orden y cierre; útil para que suene natural, por ejemplo “veintinueve de noviembre” en vez de “29N”), y `voz: false` para un vídeo sin voz. El resultado queda en `docs/redes/AAAA-MM-DD/voz.json` (`estado`: `ok`, `desactivada`, `sin_clave` o `error`, con el `mensaje` del fallo) y los audios en `voz/`, que se reutilizan si el texto no cambia para no gastar créditos. Si la locución falla, el vídeo sale sin voz y no se bloquea la publicación. Para regenerar una carpeta a mano: Actions → “Imágenes y vídeos de redes” → Run workflow, con la carpeta en “carpetas”.
- `tiktok.texto` (máx. 300): empieza por la frase de `video.busqueda`, trata solo el tema del vídeo, 3 o 4 hashtags concretos y nunca genéricos (#política, #España, #actualidad, #noticias), y sin “Hecho con IA” (TikTok ya pone su etiqueta de contenido con IA). `tiktok.titulo`: máx. 90.
- `docs/redes/publicaciones.json`: registro de lo publicado (fecha, tipo y variante), para alternar las portadas. `tipo` es `diario`, `semana` (sábados), `bulo` (con el id del bulo en `bulo`) o `naciste` (con el año en `anio`).
- Calendario: de martes a viernes, el resumen del día; los sábados, el de la semana; los lunes, una serie que alterna “El bulo de la semana” (de `docs/datos/bulos.json`) y “Si naciste en…”.
- `python scripts/redes/naciste.py --fecha AAAA-MM-DD --variante claro|color` escribe el spec de “Si naciste en…” con los datos de `docs/datos/economia.json` (los mismos cálculos que la calculadora de la web) y elige el siguiente año de la rotación.
- Publicación: la tarea diaria genera el carrusel y el vídeo pero no publica nada (desde el 7 de diciembre de 2026). En su mensaje final deja los enlaces a los archivos y los textos de Instagram y TikTok para copiar, y Almudena los publica a mano: carrusel y TikTok por la mañana, Reel por la tarde, con la etiqueta de contenido hecho con IA activada y el Reel sin compartir en el feed para no romper la cuadrícula de portadas.

