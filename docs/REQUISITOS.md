# Requisitos

Qué tiene que estar instalado y activado en Home Assistant y en la app de HA
(Companion) para que la integración funcione, y qué deja de funcionar si
falta algo. Consúltalo al añadir un dispositivo o antes de desinstalar algo.

Estado: versión 0.9.0 (la integración manda; el aviso que cierra la visita lleva «Ver clip», que puede abrir una vista de HA, y «Cámaras»; el timbre vuelve a sonar pasados 5 s; contesta al aviso de matrícula nueva; confirma a quien pulsa ABRIR que la puerta se ha abierto). Este documento se actualiza con
cada cambio de lo que se necesita.

## Home Assistant

| Qué | Para qué | Si falta |
|---|---|---|
| Home Assistant 2026.10 o posterior | Subentradas (dispositivos), icono propio y enlace entre dispositivos | HACS no la instala |
| HACS | Instalar y actualizar la integración | Habría que copiarla a mano |
| Una integración del videoportero (por ejemplo Dahua) con un `binary_sensor` del **pulsador** (se enciende al pulsar) y otro de la **puerta** (encendido = abierta) | Empezar la visita con el timbre; saber que se ha abierto | Sin pulsador no hay visitas por timbre; sin puerta no se detecta la apertura |
| Una **cámara** (`camera.*`) del videoportero | Foto de los avisos cuando no hay una de Frigate | Los avisos salen sin foto |
| **MQTT** configurado | Recibir las caras de Frigate | No hay visitas por cara |
| **Frigate** (complemento + integración) con **reconocimiento facial** activado en la cámara del videoportero | Publica las caras en `frigate/tracked_object_update` | No hay visitas por cara |
| El **sensor de personas** de esa cámara que crea la integración de Frigate (`sensor.<cámara>_person_count`) | Una cara solo empieza visita si Frigate cuenta una persona (evita detecciones falsas) | Sin configurarlo, cualquier cara empieza visita |
| **Grabación** de Frigate activada en esa cámara (`record`, con alertas y detecciones) | El botón «Ver clip» del aviso que cierra la visita | El botón sale, pero no hay vídeo |
| Una **vista de cámaras** (opcional; su ruta, en la primera pantalla de Configurar) | El botón «Cámaras» de ese aviso | No sale el botón |
| Una **vista para el clip** con la tarjeta del README (opcional; su ruta, en la primera pantalla de Configurar) y **button-card** | Que «Ver clip» se abra dentro de la app | El botón va directo al vídeo: la app de Android da un error de conexión (de la 2026.7.2 a la 2026.12.3) o, en las siguientes, lo abrirá en el navegador |
| **Matrículas** (opcional) | Visitas por matrícula (evento `matriculas_detectada`) y guardar desde el aviso de matrícula nueva (`matriculas.guardar`) | No hay visitas por matrícula, y «Escribir nombre» avisa de que no se pudo guardar |
| **BrowserMod** (opcional, recomendado) | Saber que alguien entra en la vista de llamada, también con la app de HA ya abierta | Se pierde esa forma de detectar que alguien atiende |
| La **app de HA** en cada móvil y tablet | Avisos, botón ABRIR y detectar quién atiende | Ese dispositivo no recibe avisos ni cuenta como atendido |

Hasta la fase 3, la integración usa además los ayudantes y scripts que ya
hay en casa (abrir, apertura automática, audio, banner, scripts al empezar
la visita y con cada timbre, y el que silencia el altavoz). Se eligen en las
opciones de la integración; si se borra alguno, hay que quitarlo también de
ahí. El que silencia el altavoz va en su propio campo, no entre los de «al
empezar»: así no se lanza si alguien está hablando (DECISIONES §12).

Las respuestas al aviso de matrícula nueva («Escribir nombre» e «Ignorar»)
las procesa la integración desde la v0.4.0 (DECISIONES §15). Si tenías
automatizaciones que las procesaban, apágalas o bórralas: si no, la matrícula
se guardaría dos veces.

## En la app de HA de cada dispositivo

En la app: Ajustes → Aplicación complementaria → Gestionar sensores.

### Móvil Android

| Qué | Para qué | Si falta |
|---|---|---|
| Notificaciones permitidas | Recibir los avisos | No recibe nada |
| Sensor **«Last used app»** (pide el permiso de acceso al uso de aplicaciones) | Abrir la app de HA durante una visita cuenta como atender. Es la forma más rápida | Solo se detecta por BrowserMod, más tarde y no siempre |
| **BrowserMod** registrado en la app (recomendado), con sus sensores de **ruta** y de **visibilidad** (los crea BrowserMod; en el formulario del móvil se elige el de ruta y la integración encuentra sola el de visibilidad) | La página de HA que pasa a verse en pantalla cuenta como atender, también si HA ya era la última app usada. Entrar en la vista de llamada, también | Si HA ya era la última app usada, abrirla no se detecta |

No hace falta activar «Interactive» ni «Keyguard locked»: no se usan (ver
DECISIONES §4).

Al darlo de alta, la integración saca sola el servicio de avisos, el sensor
«Last used app» y el identificador del botón ABRIR a partir del aparato
elegido. Si se reinstala la app de HA, el aparato cambia: hay que editar el
móvil en la integración y elegir el aparato nuevo.

### iPhone, iPad o Mac

| Qué | Para qué | Si falta |
|---|---|---|
| Notificaciones permitidas | Recibir los avisos y el botón ABRIR | No recibe nada |
| **BrowserMod** registrado en la app (opcional), con sus sensores de ruta y visibilidad | Abrir HA cuenta como atender, igual que en un móvil Android | Abrir la app no cuenta como atender (sí pulsar ABRIR) |

La app de HA para Apple no tiene «Last used app».

### Dispositivo del hogar (tablet Android)

| Qué | Para qué | Si falta |
|---|---|---|
| App de HA abierta y con la sesión iniciada | Mostrar la cámara y el ding dong | No se ve ni suena |
| **BrowserMod** registrado y su sensor de ruta | Entrar en la vista de llamada desde la tablet cuenta como atender | No se detecta que se atiende desde ahí |
| Scripts propios de inicio (opcional), con ADB si hacen falta | Despertar la pantalla, volúmenes, mostrar la cámara | Hasta la fase 3, la tablet no hace nada en la visita |

Lo básico sin script (encender la pantalla, ding dong, mostrar la cámara) y
los scripts de fin (volver a la vista de inicio al terminar) son de la fase 3
y aún no existen: hoy solo se lanzan los scripts de inicio (DECISIONES §5).

Ojo: si un script cierra la app de HA a la fuerza, Android no le entrega
avisos hasta que se vuelve a abrir.

## Interruptores «Avisos»

Cada dispositivo tiene un interruptor `switch.videoportero_avisos_<título>`
en su ficha (Ajustes → Dispositivos y servicios → Videoportero → el
dispositivo). Apagado, un móvil no recibe avisos y un dispositivo del hogar
no hace nada en la visita.

## Avisos en Reparaciones

Si falta o se desactiva algo de lo de arriba, sale un aviso en Ajustes →
Reparaciones con el dispositivo y lo que falta, y se quita solo al
arreglarlo. Desde la v0.8.0 también vigila el timbre, la puerta y todo lo
elegido en las dos pantallas de Configurar, y avisa si MQTT no estaba listo. El formulario de cada móvil dice qué ha encontrado.

## Si la integración no funciona

La integración avisa, abre y escribe el banner ella; no hay nada más que lo
haga. Si no carga, el timbre no avisa a nadie. Conviene una red de seguridad
fuera de ella: una automatización que, si el sensor de la visita no está
disponible, te avise por otro camino. Por ejemplo (cambiando el aviso por el
tuyo):

```yaml
alias: Videoportero - red de seguridad
triggers:
  - trigger: homeassistant
    event: start
    id: arranque
  - trigger: state
    entity_id: sensor.videoportero_visita
    to: unavailable
    for: {minutes: 2}
actions:
  - if: [{condition: trigger, id: arranque}]
    then: [{delay: {minutes: 3}}]
  - condition: template
    value_template: "{{ states('sensor.videoportero_visita') in ['unavailable', 'unknown'] }}"
  - action: persistent_notification.create
    data:
      title: Videoportero
      message: La integración Videoportero no funciona; el timbre no avisa a nadie.
      notification_id: videoportero_red_seguridad
mode: single
```

Hasta la v0.3.0 había un modo sombra y la red de seguridad volvía a encender
las automatizaciones antiguas; ya no hay nada que encender.

## Reinicios

Si Home Assistant se reinicia (o se recarga la integración) con una visita
en curso, la visita no se recupera: queda en el historial como
`interrumpida`, y su aviso se queda en los móviles hasta quitarlo a mano
(DECISIONES §16).

## Comprobar que todo va

- `sensor.videoportero_visita`: la visita en curso o la última;
  `llamadas_fallidas` debe quedarse en 0.
- Ajustes → Sistema → Registros, filtrando por `videoportero`.


## Canal «Matrícula sin sonido» (v0.5.1)

No hay que crear nada: la app de HA de Android crea el canal con el primer
aviso que lo usa (la pregunta del nombre de una matrícula desconocida que
llega con la puerta ya abierta), con importancia baja: aparece en la lista de
notificaciones sin sonar ni saltar en pantalla. Si se quiere que suene, se
cambia en los ajustes de notificaciones de la app, canal a canal.
