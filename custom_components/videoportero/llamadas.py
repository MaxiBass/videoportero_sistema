"""Traduce las decisiones del motor a llamadas a servicios de Home Assistant.

No importa nada de HA: devuelve la lista de llamadas y otro módulo las hace
(`__init__.py`). Son, campo a campo, las que hacía la automatización que
sustituyó, para que paneles, tablets y móviles no notaran el cambio
(DECISIONES §6).
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from typing import Any

from .const import ACCION_ABRIR, ACCION_IGNORAR, ACCION_NOMBRE
from .motor import (
    AbrirPuerta,
    Avisar,
    AvisoMatricula,
    Banner,
    Decision,
    EmpiezaVisita,
    GuardarFoto,
    GuardarMatricula,
    PedirNombre,
    RetirarAviso,
    TerminaVisita,
)

TITULO = "Videoportero"


@dataclass(frozen=True)
class SalidaMovil:
    notify: str  # nombre del servicio, sin «notify.»
    vista: str  # la que abre al tocar el aviso
    boton_abrir: bool = True


@dataclass(frozen=True)
class SalidaHogar:
    # Scripts propios al empezar la visita; se lanzan con la variable
    # `origen: vto`, como hoy. Lo básico sin script (encender la pantalla,
    # ding dong, mostrar la cámara) y los scripts de fin están pendientes de
    # la fase 3 (DECISIONES §5).
    scripts_inicio: tuple[str, ...] = ()


@dataclass(frozen=True)
class Salidas:
    moviles: Mapping[str, SalidaMovil] = field(default_factory=dict)
    hogar: Mapping[str, SalidaHogar] = field(default_factory=dict)
    al_empezar: tuple[str, ...] = ()  # scripts al empezar la visita (zoom)
    # Script que silencia el altavoz al empezar la visita, salvo que alguien
    # esté hablando (DECISIONES §12).
    silenciar: str = ""
    al_timbre: tuple[str, ...] = ()  # scripts con cada timbre (foto HD)
    abrir_boton: str = ""  # lo que abre con el botón ABRIR
    abrir_automatica: str = ""  # lo que abre en la apertura automática
    banner: str = ""  # input_text del banner
    # input_text donde los scripts de contestar apuntan quién contestó. Se
    # vacía al empezar cada visita. Desaparece en la fase 3.
    marca_audio: str = ""


@dataclass(frozen=True)
class Llamada:
    dominio: str
    servicio: str
    datos: dict[str, Any]


def _encender(entidad: str, **datos: Any) -> Llamada:
    """`turn_on` del dominio de la entidad. Los formularios solo dejan elegir
    `script` (y `switch` o `script` para abrir), que lo tienen; `variables`
    solo se pasa a scripts."""
    return Llamada(entidad.split(".", 1)[0], "turn_on", {"entity_id": entidad, **datos})


def _texto(entidad: str, valor: str) -> Llamada:
    return Llamada("input_text", "set_value", {"entity_id": entidad, "value": valor})


def llamadas(decision: Decision, s: Salidas, apagados: Collection[str] = ()) -> list[Llamada]:
    """`apagados`: dispositivos con su interruptor de avisos apagado. Un móvil
    apagado no recibe nada; un dispositivo del hogar apagado no lanza sus
    scripts. Lo que decide el motor (quién atendió, el aviso de cierre) no
    cambia (DECISIONES §11)."""
    if isinstance(decision, EmpiezaVisita):
        res = []
        if s.banner:
            res.append(_texto(s.banner, ""))
        if s.marca_audio:
            res.append(_texto(s.marca_audio, ""))
        res += [_encender(script) for script in s.al_empezar]
        for ident, hogar in s.hogar.items():
            if ident in apagados:
                continue
            res += [_encender(script, variables={"origen": "vto"}) for script in hogar.scripts_inicio]
        if s.silenciar and decision.silenciar:
            res.append(_encender(s.silenciar))
        return res

    if isinstance(decision, Avisar):
        res = []
        for ident in decision.destinatarios:
            movil = s.moviles.get(ident)
            if movil is None or ident in apagados:
                continue
            datos: dict[str, Any] = {"image": decision.imagen, "clickAction": movil.vista}
            # Android enseña tres botones como mucho: justo estos.
            botones = []
            if movil.boton_abrir:
                botones.append({"action": ACCION_ABRIR, "title": decision.boton})
            if decision.clip:
                botones.append({"action": "URI", "title": "Ver clip", "uri": decision.clip})
            if decision.camaras:
                botones.append({"action": "URI", "title": "Cámaras", "uri": decision.camaras})
            if botones:
                datos["actions"] = botones
            datos.update(
                tag=decision.tag,
                alert_once=not decision.suena,
                sticky=True,
                notification_icon="mdi:doorbell-video",
                group="doorbell",
                channel="Doorbell",
                priority="high",
                importance="high",
                visibility="public",
                ttl=0,
                car_ui=True,
            )
            res.append(Llamada("notify", movil.notify, {"title": TITULO, "message": decision.mensaje, "data": datos}))
        return res

    if isinstance(decision, PedirNombre):
        res = []
        # Sin visita (la puerta ya estaba abierta) va por otro canal, de
        # importancia baja: en Android el sonido lo decide el canal, y el
        # canal «Matrícula» ya existe con sonido. En iOS y macOS, sin sonido.
        if decision.silenciosa:
            como = {"channel": "Matrícula sin sonido", "priority": "high", "importance": "low", "push": {"sound": "none"}}
        else:
            como = {"channel": "Matrícula", "priority": "high", "importance": "high"}
        for ident in decision.destinatarios:
            movil = s.moviles.get(ident)
            if movil is None or ident in apagados:
                continue
            res.append(
                Llamada(
                    "notify",
                    movil.notify,
                    {
                        "title": "\U0001f697 Nueva matrícula detectada",
                        "message": f"Matrícula: {decision.matricula} ¿Quién es el propietario?",
                        "data": {
                            "image": decision.imagen,
                            "clickAction": movil.vista,
                            "actions": [
                                {
                                    "action": ACCION_NOMBRE,
                                    "title": "✍️ Escribir nombre",
                                    "behavior": "textInput",
                                    "textInputButtonTitle": "Guardar",
                                    "textInputPlaceholder": "Nombre del propietario",
                                },
                                {"action": ACCION_IGNORAR, "title": "❌ Ignorar"},
                            ],
                            "tag": decision.tag,
                            # iOS y macOS no devuelven la etiqueta al contestar;
                            # esto sí (Android devuelve las dos cosas).
                            "action_data": {"matricula": decision.matricula},
                            "alert_once": True,
                            "group": "Matrícula",
                            "notification_icon": "mdi:car",
                            "sticky": True,
                            "ttl": 0,
                            **como,
                        },
                    },
                )
            )
        return res

    if isinstance(decision, RetirarAviso):
        return [
            Llamada("notify", s.moviles[i].notify, {"message": "clear_notification", "data": {"tag": decision.tag}})
            for i in decision.destinatarios
            if i in s.moviles and i not in apagados
        ]

    if isinstance(decision, AvisoMatricula):
        datos: dict[str, Any] = {
            "tag": decision.tag,
            "notification_icon": decision.icono,
            "channel": "Matrícula",
            "group": "Matrícula",
        }
        if decision.breve:
            datos["timeout"] = 5
        return [
            Llamada("notify", s.moviles[i].notify, {"title": decision.titulo, "message": decision.mensaje, "data": datos})
            for i in decision.destinatarios
            if i in s.moviles and i not in apagados
        ]

    if isinstance(decision, GuardarMatricula):
        # La hace el Sistema: lo que sigue depende de si se guardó (§15).
        return []

    if isinstance(decision, AbrirPuerta):
        entidad = s.abrir_automatica if decision.automatica else s.abrir_boton
        return [_encender(entidad)] if entidad else []

    if isinstance(decision, GuardarFoto):
        return [_encender(script) for script in s.al_timbre]

    if isinstance(decision, Banner):
        return [_texto(s.banner, decision.texto)] if s.banner else []

    if isinstance(decision, TerminaVisita):
        return []

    raise TypeError(decision)
