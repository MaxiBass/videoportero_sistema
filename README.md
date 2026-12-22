# Videoportero

Integración para Home Assistant que lleva la visita a un videoportero: cuándo
empieza y acaba, a quién se avisa y con qué texto, cuándo se abre sola la
puerta, quién ha atendido, y un historial de visitas.

No habla con el videoportero: usa los sensores de timbre y puerta de la
integración Dahua, las caras de Frigate (MQTT) y las matrículas de la
integración Matrículas.

**Estado: en marcha.** Fase 2 hecha: avisa, abre y escribe el banner ella,
con los ayudantes y scripts de la casa, y las automatizaciones a las que
sustituyó ya no existen (v0.3.0, sin modo sombra). De la fase 3 está hecho
contestar al aviso de matrícula nueva (v0.4.0); siguen pendientes la apertura
automática y el audio integrados y, en los dispositivos del hogar, lo básico
sin script y los scripts de fin.
El diseño y las fases están en [`docs/DECISIONES.md`](docs/DECISIONES.md), y lo que hay que tener
instalado y activado (en Home Assistant y en la app de HA de cada dispositivo), en
[`docs/REQUISITOS.md`](docs/REQUISITOS.md).

## De dónde llega cada cosa y qué hace

La integración escucha; no hay automatizaciones en medio. Lo que escucha
llega solo, sin configurar nada más que los campos del formulario:

| Llega | De | Qué hace la integración |
|---|---|---|
| Timbre | el `binary_sensor` del pulsador (Dahua) | Empieza la visita (siempre, también con la puerta abierta) y avisa a los móviles |
| Cara | Frigate, por MQTT (`frigate/tracked_object_update`) | Empieza la visita si la puerta está cerrada y Frigate cuenta una persona; dice quién es si la conoce |
| Matrícula | la integración Matrículas, con su evento `matriculas_detectada` (no se configura: va siempre) | Empieza la visita si el coche tiene «avisar» y la puerta está cerrada; si es desconocida, pide el nombre a los móviles que lo tengan activado |
| Alguien atiende | la app de HA y BrowserMod de cada dispositivo, el audio | Termina la visita y avisa a los demás de quién atendió |
| Botón ABRIR | el aviso del móvil (`mobile_app_notification_action`) | Enciende lo de «Abrir con el botón ABRIR» y, cuando la puerta se abre, se lo confirma a quien pulsó |

**Apertura automática.** Con el «Interruptor de apertura automática»
encendido, la integración enciende lo de «Abrir en la apertura automática»
una vez por visita, con la puerta cerrada y sin que nadie haya atendido aún,
si llama el timbre, aparece una cara conocida o llega un coche con «avisar» y
«abrir» en Matrículas (sin «avisar» no empieza la visita, así que no abre). Con el interruptor apagado no se abre sola nunca, tampoco a esos
coches. Matrículas solo lee la placa y dice de quién es y si puede abrir: no
abre nada por su cuenta.

Las dos cosas («Abrir con el botón ABRIR», «Abrir en la apertura automática»,
el interruptor) están en la **segunda pantalla** de Configurar, «Lo que hay
hoy en casa», que sale al pulsar Enviar en la primera.

**Al cerrar la visita**, el aviso se actualiza en silencio con dos botones:
«Ver clip» (la grabación de Frigate, si la visita tiene un evento suyo) y
«Cámaras» (la «Vista de cámaras» de Configurar; vacía, sin botón).

### Que «Ver clip» se abra dentro de la app

Un enlace directo al vídeo no se abre bien en la app de Android: hasta la
2026.12.3 da un error de conexión, y las siguientes lo abrirán en el navegador.
Para verlo dentro de la app, el botón puede abrir una vista de Home Assistant
que enseña ese clip:

1. Crea una vista de tipo «Panel (una tarjeta)», por ejemplo `/panel/clip`,
   con esta tarjeta (necesita
   [button-card](https://github.com/custom-cards/button-card)):

```yaml
type: custom:button-card
show_icon: false
show_name: false
show_label: true
update_timer: 1s
tap_action:
  action: none
hold_action:
  action: none
double_tap_action:
  action: none
label: |
  [[[
    const id = new URLSearchParams(window.location.search).get('id') || '';
    if (!/^[0-9.]+-[0-9a-z]+$/i.test(id)) return 'Falta el clip que hay que enseñar';
    const ruta = `/api/frigate/notifications/${id}/`;
    // button-card cancela los toques: sin esto, al tocar no salen la pausa ni la barra
    const suelta = 'event.stopPropagation()';
    return `<video poster="${ruta}snapshot.jpg" controls autoplay muted playsinline
      ontouchstart="${suelta}" ontouchmove="${suelta}" ontouchend="${suelta}" onmousedown="${suelta}" onclick="${suelta}"
      style="display: block; width: 100%; height: 100%; object-fit: contain;">
      <source src="${ruta}master.m3u8" type="application/vnd.apple.mpegurl">
      <source src="${ruta}clip.mp4" type="video/mp4" onerror="this.parentElement.replaceWith('Este clip ya no está guardado')">
      </video>`;
  ]]]
styles:
  card:
    - height: 100svh
    - padding: '0'
    - border: none
    - border-radius: '0'
    - box-shadow: none
    - background: '#000'
    - color: '#fff'
    - pointer-events: auto
  grid:
    - grid-template-areas: '"l"'
    - grid-template-columns: 1fr
    - grid-template-rows: 1fr
    - height: 100%
  label:
    - width: 100%
    - height: 100%
    - padding: '0'
    - white-space: normal
    - align-content: center
```

2. En Configurar, primera pantalla, pon su ruta en «Vista del clip»:
   `/panel/clip`, o `/panel/clip?kiosk` si usas kiosk-mode. La integración le
   añade `id=` con el evento de Frigate.

La misma vista sirve para otros avisos de Frigate: enlaza a
`/panel/clip?id=<evento>`.

## Instalación

1. HACS → Repositorios personalizados → este repositorio, categoría
   Integración. Instalar «Videoportero» y reiniciar Home Assistant.
2. Ajustes → Dispositivos y servicios → Añadir integración → Videoportero.
3. En la página de la integración: «Añadir móvil» y «Añadir dispositivo del
   hogar», uno por aparato.

## Pruebas

```bash
python3 tests/test_motor.py
/tmp/hav/bin/python tests/test_ha.py   # necesita Home Assistant en un venv
```
