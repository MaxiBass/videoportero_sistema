# Decisiones de diseño

Por qué la integración es como es. Antes de cambiar algo, lee la sección que
toca. Repositorio público: aquí no van nombres, matrículas ni identificadores
de aparatos de casa.

## 1. Qué sustituye

La automatización «Visita unificada» de Maxi (una sola automatización de unos
22 KB con un bucle `repeat` y 8 disparadores en espera) y lo que cuelga de
ella: el borrado del banner, el mute de seguridad del altavoz, el botón ABRIR
de los avisos, los tres pasos de la apertura automática, guardar o ignorar una
matrícula nueva desde el aviso y mostrar la cámara en las pantallas al abrirse
la puerta. En total, 10 automatizaciones, 4 scripts y 6 ayudantes al acabar
todas las fases (§6).

**No sustituye** lo que habla con los aparatos: la integración Dahua (timbre y
puerta), Frigate (caras), la integración Matrículas, go2rtc y la tarjeta
WebRTC (vídeo y audio) ni los scripts propios de las tablets (ADB). La
integración los usa.

Es el «cerebro de la visita»: decide cuándo empieza y acaba, a quién se avisa
y con qué texto, cuándo se abre sola la puerta, quién ha atendido, y lo deja
registrado.

## 2. Por qué una integración

- La lógica estaba en plantillas Jinja de cientos de caracteres y alias de
  500, y añadir un dispositivo obligaba a tocar tres sitios.
- Tres fallos que se encontraron el 26/09/2026 venían de cómo funciona el
  YAML: un mute que vigilaba un script de 0,25 s, `mode: single` descartando
  timbres durante 3 min y las 30 trazas llenas de ejecuciones inútiles. Se
  arreglaron en YAML, pero el diseño invitaba a repetirlos.
- Se ganan dos cosas que no existían: pruebas automáticas y un historial de
  visitas.

## 3. El motor no sabe nada de Home Assistant

`motor.py`, `mensajes.py`, `llamadas.py` y `traduccion.py` no importan nada
de HA (como `coincidencia.py` en Matrículas):

- `traduccion.py` convierte lo que ve HA (un cambio de estado, un mensaje
  MQTT, un evento) en eventos del motor: `Timbre`, `Puerta`, `Cara`,
  `Matricula`, `Atendido`, `Abrir`...
- `motor.py` recibe esos eventos con su hora y devuelve decisiones:
  `EmpiezaVisita`, `Avisar`, `PedirNombre`, `AbrirPuerta`, `TerminaVisita`...
  El tiempo lo marca quien llama (`proximo_tick()`), así que una prueba puede
  simular tres minutos en microsegundos.
- `llamadas.py` convierte cada decisión en las llamadas a servicios que hacía
  la automatización, campo a campo.

Así se puede comparar el motor con la automatización real sobre los mismos
eventos (§8), y la parte de HA queda fina: suscribirse, llamar al motor y
hacer las llamadas.

## 4. Mismas reglas, y diez cambios aprobados

Las reglas se portan una a una y los campos de `Visita` se llaman como las
variables de la automatización. Resumen:

- Empieza por timbre, cara de la cámara del videoportero o matrícula con
  `avisar`. Con la puerta abierta (o no disponible) solo por timbre: las
  aperturas por voz llegan antes que la lectura de la matrícula.
- Dentro de la visita cuenta todo, también la matrícula que no avisa (fija el
  coche para los textos).
- Termina al atender, al abrirse sola o a los 3 min sin eventos (cada evento
  reinicia la cuenta). El cierre de la puerta no es un evento.
- El primer aviso suena; el resto lo sustituye en silencio (mismo tag),
  salvo el timbre pasados 5 s (cambio 8).
- Cara conocida: score **estrictamente** mayor que 0,95 y con nombre.
- Una cara solo **empieza** visita si Frigate ya cuenta alguna persona en la
  cámara (sensor de personas ≥ 1). Frigate manda caras de objetos que luego
  descarta como detección falsa (04/10/2026, 18:31: sonó la visita sin
  nadie). Las caras reales también llegan a veces sin nombre y con score 0, así
  que un umbral de score no sirve. Es una condición y no una espera, para no
  bloquear un timbre. Se aplicó igual en la automatización el mismo día, así
  que no es una diferencia entre las dos. Sin sensor configurado, toda cara
  cuenta.
- Tampoco empieza visita una cara mientras se habla por el videoportero ni
  en el minuto siguiente a colgar o a cerrarse la puerta, y empezar una
  visita no silencia si alguien está hablando (§12).
- Ni una cara ni una matrícula empiezan visita con la puerta **abriéndose**
  (cambio 4, abajo).
- Tope de 200 eventos por visita, como el `repeat`.
- **Cuándo un móvil cuenta como que atiende** (06/10/2026, también en la
  automatización, así que no es una diferencia entre las dos). Vale
  cualquiera de estas, solo si ocurre *durante* la visita:
  1. Su «Last used app» pasa a la app de HA. Es la más rápida y la única que
     no ha fallado nunca, pero solo salta al *cambiar*: si HA ya era la
     última app usada, abrirla no se ve.
  2. La visibilidad de BrowserMod de ese móvil pasa a `visible`: la página de
     HA se está viendo en pantalla. Cubre el caso anterior. Con la pantalla
     de bloqueo delante sigue en `hidden` (comprobado con una visita real).
  3. Su BrowserMod entra en la vista de llamada (la que no acaba en `-ver`).
     Es lo único que ve a quien ya estaba mirando HA al sonar el timbre, y lo
     único que sirve en las tablets, que tienen HA siempre delante.

  Se descartaron, con los datos de un mes: «Interactive» (pantalla
  encendida) junto a la última app, porque la pantalla de bloqueo también
  cuenta como encendida y daba «atendido» sin que nadie abriera HA; «Keyguard
  / Device locked», porque no se actualizan al momento; y dejar solo
  BrowserMod, porque se le escapó 1 de 14 aperturas y en las demás llegó una
  mediana de 6 s más tarde (hasta 43 s). La integración encuentra sola el
  sensor de visibilidad junto al de ruta de BrowserMod de cada móvil.

Cambios aprobados por Maxi, y los únicos (los dos primeros el 03/10/2026,
el tercero el 15/10/2026, el cuarto el 18/10/2026, del quinto al séptimo el
03/12/2026, el octavo el 12/12/2026 y el noveno el 20/12/2026, ya con la
integración mandando):

1. **Decir quién**: «Ana ha abierto la puerta» en vez de «Alguien ha abierto
   la puerta», y lo mismo al atender. Si el aparato no tiene dueño: «Han
   atendido desde Tablet salón». Si no se sabe, «Alguien», como antes.
2. **Quien pulsa ABRIR no recibe el aviso de cierre**, igual que ya pasaba con
   quien contestaba. Desde la v0.5.0 recibe su confirmación (cambio 6).
3. **A quien contesta se le retira el aviso de la visita** (abrir la app de
   HA, entrar en la vista de llamada o hablar): ya tiene HA delante y el aviso
   se quedaba en su móvil. A quien abre con ABRIR se le deja, por si quiere
   volver a pulsar «ABRIR / CERRAR». Si no se sabe quién contestó, no se
   retira nada. Abrir con ABRIR termina la visita, así que quien luego
   contesta lo hacía ya fuera de ella y el aviso se le quedaba (15/10, 17:14:
   ABRIR, y 5 s después entró en la vista de llamada y habló). Desde la
   v0.2.2, a quien atendió la visita se le retira también si contesta en los
   3 minutos siguientes a que termine (lo que dura el cartel). A los demás
   les queda su aviso de cierre, como antes.
4. **Con la puerta abriéndose, ni una cara ni una matrícula empiezan visita**
   (v0.2.3). «Abriéndose» va desde que la integración manda abrir (apertura
   automática o botón ABRIR) hasta que el sensor de la puerta cambia, o como
   mucho 10 s si no llega a abrirse. Después mandan las reglas de siempre: con
   la puerta abierta solo el timbre, y tras cerrarse, un minuto sin caras. El
   timbre sí puede empezar visita, como con la puerta abierta. El 18/10 a las
   13:16 el timbre abrió solo y terminó la visita; 20 ms después llegó otra
   cara de la misma persona, con la puerta aún sin constar abierta (el sensor
   cambió 0,35 s después de la orden), y empezó otra visita: otro aviso con
   sonido, otra vez el ding-dong de la tablet y, al abrirse la puerta,
   «Alguien ha abierto la puerta». El sensor de la puerta no sirve para esto
   porque cambia cuando la puerta ya se mueve, y la cara llegó antes incluso
   de que el motor arrancara. En la automatización no pasaba porque, con
   `mode: single`, lo que llegaba mientras terminaba la visita se perdía.

5. **Tras contestar, quien sigue delante no empieza otra visita** (v0.5.0).
   La visita termina en cuanto alguien contesta (abre la app de HA, entra en
   la vista de llamada o habla), pero la persona o el coche siguen delante de
   la cámara, y la siguiente cara o lectura de matrícula empezaba otra: otra
   vez el aviso con sonido y el ding-dong. Desde el 19/10 pasó en 6 de 38
   visitas (el 17/11, cuatro visitas en dos minutos: una cara y tres veces la
   misma matrícula desconocida). Durante el minuto siguiente a contestar no
   empiezan visita una cara, una matrícula desconocida ni la matrícula de la
   visita contestada. El timbre sí, siempre, y un coche conocido distinto
   también, para que la apertura automática no se pierda. Lo que se pierde:
   una matrícula desconocida leída en ese minuto no pide el nombre hasta que
   se vuelva a leer pasado el minuto, y otra persona que llegue en ese minuto
   sin llamar al timbre no avisa. Abrir la puerta no es contestar: ahí sigue
   mandando la pausa de las caras tras cerrarse (§12). En octubre se descartó
   una pausa de 3 minutos tras cualquier visita atendida (§12), cuando solo
   había pasado una vez.
6. **A quien pulsa ABRIR se le confirma en su aviso** (v0.5.0). Al pulsar el
   botón no se sabía si la puerta se había abierto. Cuando el sensor de la
   puerta dice que se ha abierto en los 60 s siguientes, el aviso de ese
   móvil cambia, sin sonar, a «Has abierto la puerta» (con «a Ana» o «al
   coche de…» si la visita lo sabía) y el botón pasa a «ABRIR / CERRAR». Si
   el aviso no cambia, la puerta no se ha abierto. Solo se confirma pasar de
   cerrada a abierta: la puerta es una corredera que se cierra sola al cabo
   de un tiempo, y el botón, con la puerta en marcha, invierte el sentido
   (la cierra si se estaba abriendo y la vuelve a abrir si se estaba
   cerrando). El sensor solo dice abierta o cerrada, así que pulsar con la
   puerta abierta no se puede confirmar: que luego se cierre puede ser el
   botón o el cierre automático. Vale también sin visita (el botón no
   caduca): se cambia el aviso que se pulsó, por su etiqueta; iOS y macOS no
   la devuelven, y ahí se usa la de la visita en curso o la última. Solo si
   se sabe quién pulsó y es un móvil dado de alta.
7. **Una matrícula desconocida pide el nombre aunque la puerta ya esté
   abierta** (v0.5.1; pedido por Maxi el 03/12/2026). Con la puerta abierta
   solo el timbre empieza visita, y eso se llevaba por delante también la
   pregunta del nombre: de 16 matrículas desconocidas distintas leídas entre
   octubre y noviembre, solo 7 llegaron a preguntarse; las demás pasaron
   cuando alguien ya había abierto. Ahora, sin visita y con la puerta abierta,
   abriéndose o no disponible, una desconocida manda solo la pregunta del
   nombre, a quien la tiene activada: sin aviso de visita, sin ding-dong y
   sin sonido. Va por un canal aparte de Android («Matrícula sin sonido», de
   importancia baja), porque el sonido lo decide el canal y «Matrícula» ya
   existe con sonido; en iOS y macOS, con `sound: none`. La misma matrícula
   no se vuelve a preguntar en 10 minutos (cuenta también la pregunta hecha
   dentro de una visita), para que el coche que entra tras abrirle no repita
   la que ya se contestó o se ignoró. Con la puerta cerrada no cambia nada:
   la pausa tras contestar (cambio 5) sigue sin preguntar.
8. **El timbre vuelve a sonar** (v0.6.0; aprobado por Maxi el 12/12/2026).
   Antes solo sonaba el primer aviso de la visita. El 11/12/2026 la visita
   empezó por la cara del repartidor (aviso con la melodía larga); 3 s
   después el aviso del buzón (otro canal, otro sonido) cortó la melodía,
   porque Android solo reproduce un sonido de aviso a la vez, y el timbre de
   5 s después solo cambió el texto, en silencio: no se vio que esperaban
   respuesta. Ahora un timbre suena si han pasado al menos 5 s desde el
   último aviso de la visita que sonó, salvo si ese timbre abre solo la
   puerta (apertura automática). Las caras y las matrículas siguen sin volver
   a sonar. El margen evita el doble sonido cuando la cara llega justo antes
   del timbre: de 72 visitas, 26 empezaron por cara o matrícula y luego
   llamaron, la mitad en los 3 s siguientes; con 5 s vuelve a sonar en 11 de
   las 26. Se descartó mandar el aviso como alarma (`alarm_stream`), que no
   lo corta nada pero suena aunque el móvil esté en silencio. En casa,
   además, el aviso del buzón va sin sonido mientras hay una visita en curso
   (automatización aparte).
9. **«Ver clip» y «Cámaras» en el aviso que cierra la visita** (v0.7.0;
   pedido por Maxi el 20/12/2026). «Ver clip» abre la grabación del último
   evento de Frigate de la visita (cara o matrícula) y «Cámaras», la «Vista
   de cámaras» de las opciones (vacía, sin botón). Van solo en el aviso de
   cierre, no en el primero, porque el clip no está completo hasta que acaba
   el evento. El enlace es fijo: si se toca con la persona aún delante, se ve
   lo grabado hasta ese momento. Sin evento de Frigate, o con una cara sin
   persona confirmada, no hay «Ver clip». El id se guarda aparte de la foto,
   porque un timbre la cambia por la de la cámara.
   - Si nadie responde no había aviso de cierre: ahora, a los 3 minutos, el
     último se repite igual (mismo texto y etiqueta, en silencio) con los
     botones. No se manda a los móviles donde ya no está, porque
     `alert_once` solo calla si el aviso sigue puesto: reaparecería, y
     sonando. Se sabe por `mobile_app_notification_cleared` (deslizado, en
     Android) y por las llamadas a `notify` con `clear_notification` (lo
     retira una automatización).
   - Quien contesta no los tiene: su aviso se retira (cambio 3). Quien abre
     con ABRIR, sí, en su confirmación (cambio 6).
   - Desde la v0.9.0, «Ver clip» puede abrir una vista de HA en vez del vídeo
     directo («Vista del clip», al final de este documento).
10. **Un aviso quitado no vuelve por una novedad muda** (v0.8.0; defecto de la
   auditoría del 22/12/2026, que Maxi mandó arreglar). El cambio 9 ya lo
   evitaba al cerrar sin respuesta; ahora tampoco lo devuelven una cara, una
   matrícula ni el cierre de una visita atendida. Un timbre sí lo devuelve, y
   también el aviso de que la puerta se ha abierto sola.

Saber quién pulsó ABRIR es posible porque el evento del botón trae el
`device_id` de la app y el usuario en el contexto (comprobado con los eventos
reales). La puerta abierta se atribuye a quien pulsó ABRIR si se abre en los
60 s siguientes.

Además desaparecen, sin que haya que decidir nada, la ventana en la que un
timbre se perdía (no hay `mode: single`) y la dependencia del mute de un
ayudante (fase 3).

## 5. Dispositivos: móvil y del hogar

Petición de Maxi (03/10): poder añadir dispositivos después, de dos tipos. Se
hace con **subentradas** de HA: en la página de la integración salen «Añadir
móvil» y «Añadir dispositivo del hogar», y cada uno se edita o se quita en
cualquier momento sin YAML ni reinicio.

El tipo lo da el papel, no el aparato (las tablets también tienen la app):

| | Móvil | Dispositivo del hogar |
|---|---|---|
| Es de | Una persona (o de nadie) | La casa |
| En una visita | Recibe el aviso: suena, foto, ABRIR | Ding dong, enciende la pantalla y muestra la cámara |
| Al terminar | Aviso de cierre, salvo si atendió él | Vuelve a su vista de inicio |
| Atiende cuando | Abre la app de HA o la vista de llamada, contesta o pulsa ABRIR | Entra en la vista de llamada o contesta |

- **Móvil:** se elige de la lista de aparatos con la app de HA; de ahí salen
  el servicio de aviso, el sensor `last_used_app` (Android) y el `device_id`
  del botón ABRIR. Opciones: vista al tocar el aviso, BrowserMod, aviso de
  cierre, petición de nombre de matrícula nueva y botón ABRIR.
- **Del hogar:** hoy solo lanza sus **scripts de inicio** al empezar la
  visita (con `origen: vto`), y su vista de llamada cuenta como atender.
  **Pendiente (fase 3):** que la integración haga sola lo básico con la app
  de HA en Android (encender pantalla, ding dong, mostrar la cámara, volver
  al terminar), para que una tablet nueva no necesite YAML, y los **scripts
  de fin** (no existen todavía: solo `scripts_inicio`). Cuando estén, un
  script propio de inicio o de fin se usará **en lugar de** lo básico, para
  que sigan las tablets que hacen cosas por ADB. Hasta entonces, una tablet
  sin script de inicio no hace nada en la visita (REQUISITOS).

## 6. Fases

| Fase | Qué | En casa |
|---|---|---|
| 0 | Motor y pruebas; comparación con la automatización y con el último mes | Nada |
| 1 | Sombra: instalada, escucha y anota lo que habría hecho (§9) | Solo se instala |
| 2 | Cambio: avisa, abre y escribe el banner con los mismos ayudantes y scripts; la automatización se desactiva, no se borra (14/10/2026; se borró el 19/10/2026, §14) | Con OK de Maxi |
| 3 | Apertura automática, audio, matrícula nueva y dispositivos del hogar integrados (respuestas a la matrícula nueva, hecho el 19/10/2026: §15) | Con OK de Maxi |
| 4 | Opcional: panel con historial; retirar lo antiguo (hecho el 19/10/2026: §14) | Con OK de Maxi |

## 7. Lo que no se discute (decisiones de Maxi)

- El botón ABRIR de los avisos **no caduca**: abre siempre, de cualquier
  visita (27/09/2026).
- Una matrícula **aproximada sí abre** (ver Matrículas, §4).
- Riesgo aceptado del botón ABRIR (anotado el 08/11/2026): abre **cualquier**
  evento `mobile_app_notification_action` con la acción `ABRIR_PUERTA`, venga
  del aviso que venga y de cualquier aparato o usuario con la app de HA, no
  solo de los dados de alta (quién fue solo sirve para los textos). Es lo
  que hacía la automatización y lo que pide que el botón no caduque. Quien
  pueda disparar ese evento (un usuario de HA, o el bus de eventos) puede
  abrir la puerta: no dar acceso a HA a quien no deba poder abrir.
- «Ignorar» en el aviso de matrícula nueva solo cierra el aviso.
- Que el mismo coche abra otra visita al volver a leerse se deja así: es cosa
  del detector de Matrículas.
- Con la puerta abierta solo el timbre empieza una visita.
- Historial de 90 días, sin guardar fotos nuevas (solo referencias a las que
  ya existen).

## 8. Cómo se comprueba

- `tests/test_motor.py`: una prueba por regla, con datos inventados. Python
  puro.
- Fuera del repo (privado, porque usa la configuración de casa):
  - comparación diferencial: los mismos eventos a la automatización real,
    corriendo en un HA local, y al motor; se comparan las llamadas a servicios
    una a una. Los cambios aprobados de §4 se normalizan antes de comparar. Se
    comprobó que la comparación detecta un error de umbral metido a propósito;
  - el último mes real del recorder pasado por el motor y comparado con los
    avisos que mandó de verdad la automatización.

Resultado de la fase 0 (03/10/2026): 452 escenarios iguales a la
automatización (52 fijos y 400 aleatorios), y las 7 visitas reales desde el
27/09 iguales a lo que avisó la automatización. Las diferencias de antes del
27/09 se explican por las versiones anteriores de la automatización.

Desde el 19/10/2026 la automatización ya no existe en casa: la comparación
diferencial usa sus copias guardadas (privadas), y `tests/test_ha.py` prueba
la integración en un HA real con sus llamadas de verdad (§14).

El 29/10/2026 se borraron también esas copias y la comparación (decisión de
Maxi): desde entonces las reglas solo se comprueban con `tests/test_motor.py`
y `tests/test_ha.py`.

Los datos reales nunca entran en el repositorio.

## 9. Fase 1: el modo sombra (retirado en la v0.3.0, §14)

La integración se instala y hace todo menos ejecutar: escucha lo mismo que la
automatización (estados, MQTT de caras, `matriculas_detectada`, el botón
ABRIR), decide con el motor, apunta en el historial y calcula las llamadas
que habría hecho. **No llama a ningún servicio.**

Para comparar, en las opciones se eligen las automatizaciones que hoy hacen
ese trabajo. Cada vez que una se dispara (`automation_triggered`), se guarda
el contexto de esa ejecución; las llamadas a servicios (`call_service`) con
ese contexto son «lo que hizo la automatización». Así no se mezclan las de
otras automatizaciones que tocan lo mismo (por ejemplo, el zoom al abrir la
puerta o los avisos de audio).

Solo cuentan las llamadas que haría la propia integración (`sombra.Alcance`):
avisos a los móviles dados de alta y los scripts, interruptores e
`input_text` que la integración llama. Un script lanzado con `script.turn_on`
hereda el contexto de quien lo lanza, así que lo que hace por dentro (los
avisos y el ADB de las tablets, sus scripts de restaurar, el motor que
enciende el script del botón ABRIR) llega con el contexto de la
automatización; la integración lanza esos scripts, pero no hace lo que ellos
hacen dentro. Visto en casa con la primera visita real (04/10, 12:21): las 7
diferencias que dejó la v0.1.0 son de esto y están explicadas; la v0.1.1 ya
no las cuenta.

Cada llamada se empareja con una igual del otro lado hecha a menos de 5 s.
Lo que pasa 20 s sin pareja es una diferencia: se guarda en el historial y la
cuenta el sensor `sensor.videoportero_diferencias`. Antes de comparar se
deshacen los cambios aprobados de §4, y se ignoran la hora del texto y el tag de la
visita, que lleva la hora de inicio.

Diferencias que se esperan y no son fallos de la integración:

- Un evento que llega mientras la automatización está procesando otro: ella
  lo pierde (`mode: single` sin espera activa), la integración no.
- Las dos tablets en la vista de llamada a la vez: la automatización las
  vigila con una sola plantilla (o una u otra), y la segunda no la ve.
- Un reinicio de HA en mitad de una visita.

Los dispositivos (subentradas) y las opciones se aplican sin recargar la
entrada, para no perder una visita en curso.

Comprobado antes de instalar (privado, con la configuración de casa, 03/10):
la integración dada de alta con sus formularios, junto a las automatizaciones
reales en un HA local: 219 escenarios (39 fijos y 180 aleatorios), 5.707
llamadas emparejadas y ninguna diferencia.

## 10. Icono (v0.1.3)

En `custom_components/videoportero/brand/` (`icon.png` 256×256 e
`icon@2x.png` 512×512): desde HA 2026.9 el componente `brands` sirve desde
esa carpeta las imágenes de una integración custom (en la raíz del repo no
las ve). Diseño propio, porque el repositorio es público: la placa de un
videoportero (cámara, rejilla del altavoz y pulsador) en blanco sobre un
cuadrado redondeado verde azulado. Se dibuja con `docs/icono/generar.py`
(Pillow, que ya trae HA).

## 11. Avisos por dispositivo, Reparaciones y el Mac (v0.1.5)

Petición de Maxi (06/10/2026).

- **Un interruptor «Avisos» por dispositivo** (`switch.videoportero_avisos_<título>`),
  dentro de la ficha de cada dispositivo. Apagado, un móvil no recibe ningún
  aviso (ni el de visita, ni el de cierre, ni la petición de nombre de
  matrícula) y un dispositivo del hogar no lanza sus scripts. Lo que decide
  la visita no cambia: si alguien abre HA en un móvil apagado, sigue contando
  como que atiende. Se recuerda tras reiniciar. Se eligió un interruptor y no
  un campo del formulario porque se cambia al momento, se puede poner en un
  panel y automatizar (por ejemplo, apagar los de alguien que está fuera).
  El `entity_id` se fija al crearlo con el título del dispositivo (no depende
  del idioma) y no cambia aunque luego se renombre el dispositivo. Hasta el
  19/10/2026 también lo consultaba la automatización, que avisaba igual si el
  interruptor no existía o no estaba disponible.
- **Lo que ha encontrado cada móvil** se ve en su formulario (servicio de
  avisos, «Last used app», BrowserMod con su visibilidad), y **Reparaciones**
  avisa si falta o se desactiva algo: el aparato de la app de HA (por
  ejemplo, tras reinstalarla), el servicio de avisos, «Last used app», el
  sensor de ruta o de visibilidad de BrowserMod, o un script de un
  dispositivo del hogar. Se revisa al arrancar, al cambiar la configuración y
  cada media hora. No se avisa de «no disponible»: el BrowserMod de un móvil
  lo está siempre que la app de HA no está delante.
- **El Mac** no tiene «Last used app», pero su app de HA puede tener
  BrowserMod: con el sensor de ruta elegido en su dispositivo, abrir HA en el
  Mac cuenta como atender, con las mismas reglas que un móvil (§4).

## 12. Conversación sin cortes (v0.1.6)

Petición de Maxi (12/10/2026), también en la automatización, así que no es
una diferencia entre las dos.

El 08/10/2026 la persona siguió delante de la cámara después de atenderla.
La visita termina en cuanto alguien atiende (para no perder un timbre), así
que cada cara nueva empezaba otra visita: aviso con sonido a todos y
«silenciar el altavoz», que cortaba la conversación. Hubo 4 visitas de más
en un minuto y hubo que volver a pulsar «hablar» tres veces.

- **Una cara no empieza visita mientras se habla** por el videoportero (el
  interruptor del audio encendido), **ni durante el minuto siguiente a colgar
  o a cerrarse la puerta** (con la puerta abierta ya no empezaba). Se cuenta
  desde el último cambio de esas entidades, como su `last_changed`. El timbre
  y las matrículas siguen empezando visita como siempre: un timbre nunca se
  pierde y un coche autorizado sigue abriendo.
- **Empezar una visita no silencia el altavoz si alguien está hablando.** El
  script de silenciar va en su propia opción («Script que silencia el
  altavoz») y no entre los de «al empezar», para poder saltarlo.
- En la automatización, el silenciado de seguridad pasa de 10 a 5 minutos:
  como empezar una visita ya no silencia mientras se habla, un audio olvidado
  solo lo cierra ese silenciado. Las conversaciones del último mes duraron
  24 s como mucho.

Se descartaron, con los datos de un mes (46 visitas):

- **3 minutos tras cualquier visita atendida.** Habría cubierto también
  atender solo mirando la app con la persona aún delante, pero Maxi prefirió
  no bloquear tanto. Ese caso solo se dio el 08/10 a las 12:37:42, y ahí el
  timbre sonó 2 s después, así que el aviso habría llegado igual.
- **El id del objeto de Frigate** (la misma persona no empieza otra visita).
  Frigate pierde a la persona unos segundos y la vuelve a ver con otro id en
  1 de cada 3 visitas, a menudo al acercarse a llamar: justo así empezó la
  segunda visita del 08/10.

En el último mes ninguna cara llegó a menos de un minuto de colgar o de
cerrarse la puerta (salvo las del 08/10), así que la pausa no habría
bloqueado ninguna visita real.

## 13. Fase 2: la integración manda (v0.2.0; desde la v0.3.0, siempre: §14)

Petición de Maxi (14/10/2026), tras 10 días en sombra: 10 visitas reales y
134 llamadas comparadas sin ninguna diferencia sin explicar.

- **Una opción, «La integración manda».** Al encenderla, la integración apaga
  (no borra) las automatizaciones de «Automatizaciones que sustituye» (las
  mismas con las que comparaba en sombra) y desde ese momento hace ella las
  llamadas que en sombra solo apuntaba: las mismas, con los cambios
  aprobados (§4). Al apagarla, vuelve a encenderlas y pasa a sombra. Con una
  visita en curso no deja cambiar, para no partirla entre las dos.
- **Orden de las llamadas (v0.2.1):** en orden por destino y en paralelo
  entre destinos. Los avisos a un mismo móvil van en orden (el primero suena y
  los siguientes lo sustituyen), y lo mismo las escrituras de un mismo
  ayudante; pero cada móvil, cada script y cada ayudante va por su lado. En la
  0.2.0 iban todas en una sola fila: el 15/10 un aviso al móvil tardó 10 s en
  dar error («Timeout sending notification») y el botón ABRIR, pulsado
  mientras tanto, esperó 2 s a que acabara. La automatización no tenía ese
  problema porque el ABRIR era otra automatización. Una llamada que falla o
  tarda más de 30 s no frena las demás: va al registro y se cuenta en el
  sensor de la visita (`llamadas_hechas`, `llamadas_fallidas`; el atributo
  `modo`, que decía quién mandaba, se quitó con el modo sombra en la v0.3.0).
  El aviso que tarda y acaba en «Timeout» no cuenta como fallida: la app de
  HA lo apunta en el registro sin devolver error. Desde la v0.4.1, un aviso
  que espera en la cola de un móvil se descarta si detrás llega otro con su
  misma etiqueta (§16).
- **Nunca avisan las dos** (hasta la v0.3.0, §14). Al arrancar mandando, la
  integración volvía a apagar las que sustituye si alguien las encendió; si se
  encendían mientras mandaba, salía un aviso en Reparaciones.
- **Red de seguridad, fuera de la integración.** Si la integración no carga o
  se cae, el timbre dejaría de avisar. Una automatización aparte (ejemplo en
  REQUISITOS) volvía a encender las antiguas si el sensor de la visita no
  estaba disponible y avisaba; cuando la integración volvía, las apagaba ella.
  Desde el 19/10/2026 solo avisa: ya no hay nada que encender (§14).
- **El banner tras un reinicio:** mandando, si al arrancar queda un banner
  escrito, se borra a los 3 min de escribirse, como si no hubiera habido
  reinicio (la automatización lo dejaba puesto).
- **Sigue en YAML hasta la fase 3:** los scripts de las tablets, contestar y
  colgar el audio y su silenciado de seguridad y lo que hacen las tablets al
  abrirse la puerta. Los botones Guardar/Ignorar de una matrícula nueva
  pasaron a la integración en la v0.4.0 (§15).
- **Pedir el nombre de una matrícula** es una opción de cada móvil. La
  automatización solo se lo pedía a un móvil; Maxi activó también el Mac
  (14/10). En sombra eso sale como diferencia («solo integración») cuando
  llega una matrícula desconocida; mandando, el Mac también la recibe.

## 14. Fin del modo sombra y de las automatizaciones antiguas (v0.3.0)

Decisión de Maxi (19/10/2026), tras cinco días mandando la integración: borrar
lo que quedaba del sistema antiguo y quitar el modo sombra.

- **En casa se borraron** «VTO - Visita unificada», «VTO - Borra el estado de
  la visita a los 3 min» y «Abrir puerta desde notificación», que estaban
  apagadas desde el 14/10. Todo lo que usaban (scripts, ayudantes, sensores)
  lo usa también la integración, así que no sobró nada más. Hubo copia privada
  hasta el 29/10.
- **La red de seguridad ya solo avisa** (Telegram y notificación de HA) si la
  integración no carga o se cae: no queda nada que encender en su lugar. Se
  acepta: hasta ahora no ha hecho falta nunca.
- **En la integración** se quitan el modo sombra (`sombra.py`, la
  comparación por contexto de automatización), las opciones «Automatizaciones
  que sustituye» y «La integración manda», el aviso de Reparaciones
  «automatización encendida» y `sensor.videoportero_diferencias`. La
  integración siempre hace las llamadas.
- **Migración 1.1 → 1.2** (`async_migrate_entry`): quita esas dos opciones de
  la entrada y el sensor de diferencias del registro de entidades. El
  historial guardado conserva las visitas; las diferencias se descartan al
  guardar.
- **Se mantuvo** la comparación privada del motor con la automatización
  (`fase0/diferencial.py`), con las copias guardadas de las automatizaciones,
  no las de casa; se borró el 29/10 (§8). Las pruebas que necesitaban el
  modo sombra (`sombra_local.py`, `activa_local.py`) quedan retiradas.

## 15. Respuestas al aviso de matrícula nueva (v0.4.0)

Decisión de Maxi (19/10/2026). El aviso «Nueva matrícula» con «✍️ Escribir
nombre» y «❌ Ignorar» lo mandaba ya la integración a cada móvil con «pedir
nombre», pero las respuestas las procesaban dos automatizaciones que solo
contestaban a un móvil puesto a mano: si se respondía desde ese, la pregunta
se quedaba en los demás (el Mac) aunque la matrícula ya estuviera guardada, y
un móvil nuevo con «pedir nombre» no se enteraba de nada. Ahora lo hace la
integración, que es quien manda el aviso y sabe a quién y con qué etiqueta.

- **«Escribir nombre»:** guarda con `matriculas.guardar`. Una matrícula nueva
  queda con avisar y abrir, como con la automatización, porque es lo que pone
  Matrículas por defecto. Desde la v0.7.1 no se le mandan los permisos: si
  alguien la había registrado ya en el panel con «no abre» y otro contestaba
  después la pregunta, la pasaba a «abre» sin decirlo. Si va bien, quita la pregunta de los demás
  dispositivos y a quien contestó se la sustituye por «✅ Matrícula guardada»,
  que se borra a los 5 s. Si falla, se lo dice con un aviso aparte que no se
  borra solo («⚠️ No se pudo guardar la matrícula», con el motivo) y la
  pregunta se queda donde estaba, para volver a intentarlo. Una respuesta
  vacía no hace nada, como antes.
- **«Ignorar»:** no guarda nada (§7); quita la pregunta de los demás y a
  quien pulsó le pone «ℹ️ Matrícula ignorada» 5 s.
- **Quién contesta** sale como en el botón ABRIR: del aparato que lo manda o,
  si no viene, del usuario (si solo tiene un aparato). Si no se sabe, se quita
  la pregunta de todos y no hay confirmación.
- **iOS y macOS no devuelven la etiqueta** del aviso al contestar (Android sí,
  con todos los datos del aviso). Por eso la pregunta lleva también la
  matrícula en `action_data`, que iOS sí devuelve.
- El motor solo decide (`RespuestaMatricula` → `GuardarMatricula`,
  `RetirarAviso`, `AvisoMatricula`); guardar lo hace el Sistema, porque lo
  siguiente depende de si Matrículas lo aceptó. Matrículas no cambia: sigue
  sin saber nada de avisos.
- En casa, las dos automatizaciones se apagan al instalar la v0.4.0 (si no,
  se guardaría dos veces) y se borran cuando se haya probado.

## 16. Revisión del 08/11/2026 (v0.4.1)

Arreglos de robustez sin cambio de comportamiento en una visita normal (las
reglas de §4 no cambian):

- **Se para bien si falla la carga.** El Sistema se para con
  `entry.async_on_unload`: si la carga de las plataformas falla después de
  suscribirse, HA reintenta sin dejar vivas las suscripciones ni el intervalo
  de 30 min del intento anterior.
- **Cambios de configuración seguidos.** Desuscribir y volver a suscribir va
  con un candado: dos cambios de opciones seguidos dejaban dos suscripciones
  a `frigate/tracked_object_update` (cada cara se procesaba dos veces).
- **Un fallo del motor** se apunta en el registro y no deja la visita «en
  curso» para siempre: el fin por tiempo se programa siempre.
- **La puerta que pasa por «no disponible».** Dahua se reconecta
  (`unavailable → off`) y eso contaba como cerrarse la puerta: las caras no
  empezaban visita durante un minuto. Ahora solo cuenta pasar de abierta a
  cerrada o al revés (el último estado conocido), y al arrancar HA no se
  usa el `last_changed` de la puerta ni del audio, que es la hora del
  arranque. Al recargar la integración con HA en marcha, sí.
- **Avisos desfasados.** Con un móvil que no responde, los avisos se
  encadenaban en su cola cada 30 s. Si en la cola hay otro posterior con la
  misma etiqueta (que lo sustituiría igual), el intermedio se descarta. El
  que suena (el primero de la visita) nunca se descarta.
- **Al borrar la integración** se quitan sus avisos de Reparaciones.
- El estado del sensor (`atendida`, `abierta_automaticamente`) sale de cómo
  terminó la visita y no del texto del banner; tras un reinicio, del
  historial.
- Un aparato repetido al añadir un dispositivo es un error del campo (se
  elige otro sin empezar de nuevo) en vez de cerrar el formulario.

**Reinicio con una visita en curso: no se recupera (decisión).** La visita
en curso y la anterior (para retirar el aviso a quien conteste en los 3 min
siguientes, §4 cambio 3) viven en memoria. Se valoró guardarlas en el Store
y recuperarlas al arrancar, y se descartó: un reinicio en mitad de una visita
es raro (la visita dura como mucho 3 min sin eventos), y recuperarla a
medias tiene más riesgo que perderla (relojes de fin vencidos durante el
reinicio, un aviso de cierre tardío, quién atendió sin saberse). Lo que sí se
hace desde la v0.4.1:

- La visita en curso **entra en el historial** como `interrumpida` al parar
  HA o recargar la integración (antes se perdía sin rastro). El sensor no
  tiene ese estado: tras el reinicio queda «sin visita».
- **Lo que no se arregla:** el aviso de esa visita se queda en los móviles
  (cada visita lleva su etiqueta, así que el siguiente no lo sustituye) hasta
  que se quite a mano, y quien conteste justo después del reinicio no ve
  retirado su aviso. Está anotado en REQUISITOS.

## DeviceInfo como dataclass (v0.5.2, 03/12/2026)

Desde HA 2026.12 `DeviceInfo` es un dataclass, y tratarlo como diccionario
(`**info`, `info[...]`, `.keys()`, `dict(info)`) da un aviso de obsoleto y
deja de funcionar en HA 2027.12. El único sitio era el alta del dispositivo
principal en `async_setup_entry`, que desempaquetaba un `DeviceInfo` en
`async_get_or_create`. Ahora los datos salen de un diccionario normal
(`_datos_principal`) con el que se da de alta el dispositivo y se construye
el `DeviceInfo` de las entidades: funciona igual en las versiones en las que
era un `TypedDict`. `tests/test_ha.py` falla si HA avisa de algo obsoleto de
la integración; las pruebas se pasan con HA 2026.12.0.

## El flujo, visible en el formulario (v0.5.3, 12/12/2026)

Maxi no encontraba en la configuración qué hace que una matrícula abra la
puerta. No hay opción: la integración escucha siempre el evento
`matriculas_detectada` de Matrículas, y lo que abre está en la segunda
pantalla de Configurar, que no se veía que existiera. Sin cambiar nada de lo
que hace, el formulario dice ahora que hay dos pantallas, de dónde llegan las
matrículas y, en cada campo de la segunda, qué hace (sobre todo el
interruptor de apertura automática: abre con timbre, cara conocida o coche
con «abrir», y apagado no abre nunca sola). El README tiene una sección con
el recorrido de cada evento.

## Los demás defectos de la auditoría (v0.8.0, 22/12/2026)

- **Reparaciones vigila lo de las opciones.** Solo miraba los móviles y los
  dispositivos del hogar: si el timbre, la puerta o un script desaparecían,
  nadie se enteraba. No se mira hasta que HA termina de arrancar. El aviso
  lleva la entidad en su identificador: antes, de dos scripts que faltaran en
  un dispositivo solo salía uno.
- **MQTT que no está listo al cargar** ya no deja sin caras hasta recargar: se
  reintenta con la revisión de cada media hora, y mientras hay un aviso.
- **Cambiar las opciones relee lo que se ha cambiado** (puerta, apertura
  automática y audio). Quitar el interruptor de apertura automática estando
  encendido no la apagaba hasta recargar, y el siguiente timbre abría.
- **El sensor de la visita pasa directo de `en_curso` a `atendida`.** Hacía un
  paso de 1 o 2 ms por `sin_visita` con los atributos de la visita anterior.
- Los textos dicen que un coche necesita «avisar» además de «abrir».
- Se dejan como están, por decisión de Maxi, que ABRIR no mire si la puerta ya
  está abierta y que «He abierto la puerta» se diga al mandar la orden.

## «Ver clip» dentro de la app (v0.9.0, 23/12/2026)

Al pulsar «Ver clip», la app de Android decía «No se ha podido conectar con
Home Assistant». El enlace iba directo al mp4: la app lo abre en su ventana de
HA y espera 10 s a que conteste el frontend, y un vídeo no contesta. Es un
fallo de la app desde la 2026.7.2
([home-assistant/android#7380](https://github.com/home-assistant/android/issues/7380)),
corregido después de la 2026.12.3; aun corregida, abrirá el vídeo en el
navegador, y Maxi lo quiere dentro de la app.

- **Opción nueva «Vista del clip»**: la ruta de una vista de HA, a la que la
  integración añade `id=` con el evento. Es una página del frontend, así que
  la app la abre sin error, y enseña el clip de esa visita. La tarjeta está en
  el README. Vacía, el enlace va directo al mp4, como antes.
- La tarjeta pide primero la lista HLS del evento (`master.m3u8`, por la misma
  ruta de avisos de la integración de Frigate): sabe cuánto dura y deja ir
  adelante y atrás. El mp4 llega de corrido y no deja; queda de reserva.
- button-card cancela los toques de lo que lleva dentro, y el vídeo no
  enseñaba sus controles. Por eso el vídeo para esos eventos antes de que le
  lleguen. Con ratón no se nota: hay que probarlo con el dedo.
- El evento se mete en la ruta con `replace` y no con `format`: la ruta la
  escribe el usuario, y una llave suelta habría impedido cerrar la visita.
- Descartado: el enlace con la dirección completa de fuera (funciona, pero en
  el navegador) y abrir la vista de cámaras en su último clip (no siempre es
  el de la visita).
