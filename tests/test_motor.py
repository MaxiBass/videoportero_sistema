"""Pruebas del motor de la visita. Python puro, sin Home Assistant ni pytest:

    python3 tests/test_motor.py

Cada bloque prueba una regla de la automatización que se sustituye (o uno de
los cambios deliberados, marcados [CAMBIO]). Todos los nombres y matrículas
son inventados: este repositorio es público.
"""

from __future__ import annotations

import sys
import types
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

# El paquete sin su __init__ (que importa Home Assistant): los módulos que se
# prueban aquí son Python puro y no deben necesitar HA.
_paquete = types.ModuleType("custom_components.videoportero")
_paquete.__path__ = [str(RAIZ / "custom_components" / "videoportero")]
sys.modules.setdefault("custom_components.videoportero", _paquete)

from custom_components.videoportero import traduccion as tr  # noqa: E402
from custom_components.videoportero.llamadas import (  # noqa: E402
    Llamada,
    SalidaHogar,
    SalidaMovil,
    Salidas,
    llamadas,
)
from custom_components.videoportero.motor import (  # noqa: E402
    ABIERTA,
    ATENDIDA,
    HOGAR,
    POR_APP,
    POR_AUDIO,
    POR_PANEL,
    SIN_RESPUESTA,
    Abrir,
    AbrirPuerta,
    Ajustes,
    AperturaAutomatica,
    Atendido,
    Audio,
    Avisar,
    AvisoMatricula,
    AvisoQuitado,
    Banner,
    Cara,
    Dispositivo,
    EmpiezaVisita,
    GuardarFoto,
    GuardarMatricula,
    Matricula,
    Motor,
    PedirNombre,
    Puerta,
    RespuestaMatricula,
    RetirarAviso,
    TerminaVisita,
    Tick,
    Timbre,
)

fallos: list[str] = []


def comprobar(condicion: bool, etiqueta: str) -> None:
    print(f"  {'OK   ' if condicion else 'FALLO'} {etiqueta}")
    if not condicion:
        fallos.append(etiqueta)


T0 = datetime(2026, 10, 3, 10, 0, 0, tzinfo=ZoneInfo("Europe/Madrid"))


def t(segundos: float) -> datetime:
    return T0 + timedelta(seconds=segundos)


ANA = Dispositivo("ana", "Ana", pide_nombre_matricula=True)
LUIS = Dispositivo("luis", "Luis")
TABLETA = Dispositivo("tableta", "Tableta", personal=False)  # móvil sin dueño (como un iPad)
SALON = Dispositivo("salon", "Tablet salón", tipo=HOGAR, personal=False)
TODOS = (ANA, LUIS, TABLETA, SALON)
MOVILES = ("ana", "luis", "tableta")
AJUSTES = Ajustes(imagen_camara="/camara")


def motor(**kw) -> Motor:
    return Motor(TODOS, AJUSTES, **kw)


def de(tipo, decisiones):
    return [d for d in decisiones if isinstance(d, tipo)]


def aviso(decisiones) -> Avisar | None:
    a = de(Avisar, decisiones)
    return a[0] if len(a) == 1 else None


def placa(tipo="conocida", matricula="1111BBB", nombre="Familia", avisar=True, abrir=False, frigate_id="f1"):
    return {
        "matricula": matricula,
        "tipo": tipo,
        "nombre": nombre,
        "avisar": avisar,
        "abrir": abrir,
        "frigate_id": frigate_id,
    }


# ── Timbre y fin por tiempo ──────────────────────────────────────────


def test_timbre():
    print("\nTimbre sin que nadie conteste")
    m = motor()
    d = m.procesar(Timbre(t(0)))
    comprobar([type(x) for x in d] == [EmpiezaVisita, GuardarFoto, Avisar], f"empieza, foto y aviso: {d}")
    a = aviso(d)
    comprobar(a.mensaje == "\U0001f514 Alguien está llamando al timbre (10:00)", a.mensaje)
    comprobar(a.destinatarios == MOVILES, f"a los tres móviles, no al hogar: {a.destinatarios}")
    comprobar(a.suena and a.boton == "ABRE LA PUERTA" and a.imagen == "/camara", "suena, botón ABRE y foto de la cámara")
    comprobar(d[0].tag == "visita-20261003100000", d[0].tag)
    comprobar(m.proximo_tick() == t(180), "pide tick a los 3 min")
    comprobar(m.procesar(Tick(t(179))) == [], "a los 2:59 no pasa nada")
    d = m.procesar(Tick(t(180)))
    fin = de(TerminaVisita, d)
    comprobar(len(fin) == 1 and fin[0].visita.estado == SIN_RESPUESTA, "a los 3 min termina sin respuesta")
    comprobar(not de(Banner, d) and m.visita is None and m.proximo_tick() is None, "sin banner ni nada pendiente")


def test_espera_se_reinicia():
    print("\nCada evento de la visita reinicia los 3 min")
    m = motor()
    m.procesar(Timbre(t(0)))
    m.procesar(Cara(t(120), "", 0.5, "c1"))
    comprobar(m.procesar(Tick(t(200))) == [] and m.visita is not None, "a los 3:20 sigue abierta")
    comprobar(m.proximo_tick() == t(300), "y termina a los 3 min de la cara")
    d = m.procesar(Timbre(t(400)))
    fin = de(TerminaVisita, d)
    comprobar(len(fin) == 1 and fin[0].visita.fin == t(300), "un evento tardío cierra la anterior a su hora...")
    comprobar(len(de(EmpiezaVisita, d)) == 1, "...y empieza otra")


def test_avisos_siguientes_no_suenan():
    print("\nSolo suena el primer aviso de la visita")
    m = motor()
    a1 = aviso(m.procesar(Cara(t(0), "", 0.3, "c1")))
    a2 = aviso(m.procesar(Timbre(t(3))))
    comprobar(a1.suena and not a2.suena and a1.tag == a2.tag, "mismo tag; un timbre a los 3 s, en silencio")
    comprobar(a1.mensaje == "Alguien desconocido en la puerta (10:00)", a1.mensaje)
    comprobar(a2.mensaje == "\U0001f514 Alguien desconocido está llamando al timbre (10:00)", a2.mensaje)


def test_timbre_vuelve_a_sonar():
    print("\n[CAMBIO] El timbre vuelve a sonar pasados 5 s del último aviso que sonó")
    # 11/12/2026: la visita sonó por la cara, el aviso del buzón cortó la
    # melodía y el timbre de 5 s después llegó en silencio.
    m = motor()
    a1 = aviso(m.procesar(Cara(t(0), "", 0.3, "c1")))
    a2 = aviso(m.procesar(Timbre(t(5))))
    comprobar(a1.suena and a2.suena and a2.tag == a1.tag, "un timbre a los 5 s suena, en el mismo aviso")
    comprobar(not aviso(m.procesar(Timbre(t(8)))).suena, "otro a los 3 s de ese, en silencio")
    comprobar(aviso(m.procesar(Timbre(t(30)))).suena, "otro a los 25 s, suena")
    comprobar(not aviso(m.procesar(Cara(t(40), "Ana", 0.99, "c2"))).suena, "una cara nunca vuelve a sonar")
    m = motor()
    m.procesar(Matricula(t(0), placa()))
    comprobar(aviso(m.procesar(Timbre(t(10)))).suena, "también tras una matrícula")
    m = motor(apertura_automatica=True)
    m.procesar(Matricula(t(0), placa(abrir=False)))
    a = aviso(m.procesar(Timbre(t(10))))
    comprobar(a.mensaje.startswith("He abierto") and not a.suena, "si el timbre abre solo la puerta, no suena")
    m = Motor(TODOS, Ajustes(imagen_camara="/camara", resonar_timbre=None))
    m.procesar(Cara(t(0), "", 0.3, "c1"))
    comprobar(not aviso(m.procesar(Timbre(t(30)))).suena, "con resonar_timbre=None, como antes")


# ── Inicio ───────────────────────────────────────────────────────────


def test_inicio():
    print("\nQué empieza una visita")
    m = motor()
    comprobar(m.procesar(Matricula(t(0), placa(avisar=False))) == [], "un coche que no avisa, no")
    comprobar(m.visita is None, "ni deja visita abierta")
    m = motor(puerta_abierta=True)
    comprobar(m.procesar(Cara(t(0), "Ana", 0.99, "c1")) == [], "con la puerta abierta, una cara no")
    comprobar(m.procesar(Matricula(t(1), placa())) == [], "ni una matrícula")
    comprobar(de(EmpiezaVisita, m.procesar(Timbre(t(2)))), "el timbre sí")
    m = motor()
    m.procesar(Puerta(t(0), True))
    m.procesar(Puerta(t(1), False))
    comprobar(not m.procesar(Cara(t(2), "", 0.2, "c1")), "recién cerrada, la cara aún no (pausa de 1 min)")
    comprobar(de(EmpiezaVisita, m.procesar(Cara(t(61), "", 0.2, "c1"))), "cerrada hace 1 min, la cara sí")


def test_dentro_todo_cuenta():
    print("\nDentro de una visita cuenta todo, aunque no avise")
    m = motor()
    m.procesar(Timbre(t(0)))
    d = m.procesar(Matricula(t(5), placa(avisar=False, nombre="Vecina")))
    comprobar(not de(Avisar, d) and m.visita.coche == "Vecina", "la matrícula que no avisa fija el coche sin avisar")
    a = aviso(m.procesar(Timbre(t(10))))
    comprobar(a.mensaje == "\U0001f514 Coche de Vecina está llamando al timbre (10:00)", a.mensaje)


def test_puerta_abierta_dentro():
    print("\nCon la puerta abierta, matrícula y cara no avisan")
    m = motor()
    m.procesar(Timbre(t(0)))
    m.puerta_abierta = True  # abierta sin evento (p. ej. ya lo estaba)
    comprobar(not de(Avisar, m.procesar(Cara(t(5), "Ana", 0.99, "c1"))), "cara: no")
    comprobar(not de(Avisar, m.procesar(Matricula(t(6), placa()))), "matrícula: no")
    comprobar(m.visita.persona == "Ana" and m.visita.coche == "Familia", "pero las apunta")


# ── Matrículas ───────────────────────────────────────────────────────


def test_matricula_conocida():
    print("\nMatrícula conocida")
    m = motor()
    d = m.procesar(Matricula(t(0), placa()))
    a = aviso(d)
    comprobar(a.mensaje == "Coche de Familia en la puerta (10:00)", a.mensaje)
    comprobar(a.imagen == "/api/frigate/notifications/f1/snapshot.jpg", a.imagen)
    comprobar(not de(AbrirPuerta, d), "sin apertura automática, no abre")
    comprobar(not de(Avisar, m.procesar(Matricula(t(3), placa()))), "la misma matrícula otra vez: nada")


def test_matricula_abre():
    print("\nMatrícula con «puede abrir» y apertura automática")
    m = motor(apertura_automatica=True)
    d = m.procesar(Matricula(t(0), placa(abrir=True)))
    comprobar(de(AbrirPuerta, d) == [AbrirPuerta(automatica=True)], "abre")
    comprobar(aviso(d).mensaje == "He abierto la puerta al coche de Familia (10:00)", aviso(d).mensaje)
    comprobar(aviso(d).boton == "ABRIR / CERRAR", "botón ABRIR / CERRAR")
    fin = de(TerminaVisita, d)
    comprobar(len(fin) == 1 and fin[0].visita.estado == ABIERTA, "y termina como abierta")
    comprobar(de(Banner, d) == [Banner("Puerta abierta automáticamente")], "con su banner")
    comprobar(m.procesar(Tick(t(179))) == [] and m.procesar(Tick(t(180))) == [Banner("")], "que se borra a los 3 min")
    m = motor(apertura_automatica=True)
    d = m.procesar(Matricula(t(0), placa(abrir=False)))
    comprobar(not de(AbrirPuerta, d), "sin «puede abrir», no abre")
    m = motor()
    m.procesar(AperturaAutomatica(t(0), True))
    comprobar(de(AbrirPuerta, m.procesar(Matricula(t(1), placa(abrir=True)))), "la apertura automática se activa por evento")


def test_matricula_caducada():
    print("\nMatrícula caducada")
    m = motor(apertura_automatica=True)
    d = m.procesar(Matricula(t(0), placa(tipo="caducada", abrir=True)))
    comprobar(aviso(d).mensaje == "Coche de Familia (autorización caducada) en la puerta (10:00)", aviso(d).mensaje)
    comprobar(not de(AbrirPuerta, d), "no abre aunque tuviera «puede abrir»")


def test_matricula_desconocida():
    print("\nMatrícula desconocida")
    m = motor()
    d = m.procesar(Matricula(t(0), placa(tipo="desconocida", matricula="2222CCC", nombre="", frigate_id="f9")))
    p = de(PedirNombre, d)
    comprobar(len(p) == 1 and p[0].destinatarios == ("ana",), f"pide el nombre solo a quien lo tiene activado: {p}")
    comprobar(p[0].tag == "lpr-2222CCC" and p[0].imagen.endswith("/f9/snapshot.jpg"), p[0].tag)
    comprobar(aviso(d).mensaje == "Coche desconocido en la puerta (10:00)", aviso(d).mensaje)
    # El mismo coche de Frigate, leído mejor
    d = m.procesar(Matricula(t(4), placa(tipo="desconocida", matricula="2222CCD", nombre="", frigate_id="f9")))
    comprobar(de(RetirarAviso, d) == [RetirarAviso("lpr-2222CCC", ("ana",))], "retira la petición anterior")
    comprobar([x.tag for x in de(PedirNombre, d)] == ["lpr-2222CCD"], "y pide el nombre de la nueva lectura")
    # Leído como conocida
    d = m.procesar(Matricula(t(8), placa(matricula="2222CCE", frigate_id="f9")))
    comprobar(de(RetirarAviso, d) == [RetirarAviso("lpr-2222CCD", ("ana",))], "si resulta conocida, también la retira")
    comprobar(m.visita.coche == "Familia" and m.visita.coche_desconocido, "y fija el coche")
    # Otro coche no retira nada
    m = motor()
    m.procesar(Matricula(t(0), placa(tipo="desconocida", matricula="2222CCC", frigate_id="f9")))
    d = m.procesar(Matricula(t(4), placa(tipo="desconocida", matricula="3333DDD", frigate_id="f10")))
    comprobar(not de(RetirarAviso, d) and len(de(PedirNombre, d)) == 1, "otro coche no retira la petición anterior")


def test_nombre_con_puerta_abierta():
    print("\nMatrícula desconocida con la puerta ya abierta (cambio 7)")
    desconocida = lambda mat="2222CCC", fid="f9": placa(tipo="desconocida", matricula=mat, nombre="", frigate_id=fid)  # noqa: E731
    m = motor(puerta_abierta=True)
    d = m.procesar(Matricula(t(0), desconocida()))
    p = de(PedirNombre, d)
    comprobar(m.visita is None and not de(EmpiezaVisita, d) and aviso(d) is None, "no empieza visita ni avisa")
    comprobar(len(p) == 1 and p[0].silenciosa and p[0].tag == "lpr-2222CCC" and p[0].destinatarios == ("ana",)
              and p[0].imagen.endswith("/f9/snapshot.jpg"), f"pero pregunta el nombre, sin sonido: {p}")
    d = m.procesar(Matricula(t(40), desconocida(fid="f10")))
    comprobar(not de(PedirNombre, d), "la misma matrícula no se vuelve a preguntar enseguida")
    d = m.procesar(Matricula(t(50), desconocida(mat="3333DDD", fid="f11")))
    comprobar(len(de(PedirNombre, d)) == 1, "otra matrícula sí")
    d = m.procesar(Matricula(t(700), desconocida(fid="f12")))
    comprobar(len(de(PedirNombre, d)) == 1, "pasados 10 minutos, la primera se vuelve a preguntar")
    d = m.procesar(Matricula(t(1400), placa(matricula="1111BBB")))
    comprobar(d == [], "una conocida con la puerta abierta sigue sin hacer nada")
    d = m.procesar(Matricula(t(1410), placa(tipo="ignorada", matricula="4444FFF", nombre="", avisar=False)))
    comprobar(d == [], "y una ignorada tampoco")
    # Puerta no disponible: tampoco empieza visita, y se pregunta igual
    m = motor(puerta_abierta=None)
    comprobar(len(de(PedirNombre, m.procesar(Matricula(t(0), desconocida())))) == 1, "con la puerta no disponible, también")
    # Ya se preguntó dentro de una visita: al abrir la puerta no se repite
    m = motor()
    m.procesar(Matricula(t(0), desconocida()))
    m.procesar(Atendido(t(5), "ana", POR_APP))
    m.procesar(Puerta(t(20), True))
    d = m.procesar(Matricula(t(80), desconocida(fid="f10")))
    comprobar(m.visita is None and not de(PedirNombre, d), "preguntada en la visita, no se repite al pasar con la puerta abierta")
    # Puerta cerrada y recién contestado: sigue como antes, sin pregunta
    m = motor()
    m.procesar(Timbre(t(0)))
    m.procesar(Atendido(t(5), "ana", POR_APP))
    d = m.procesar(Matricula(t(20), desconocida()))
    comprobar(d == [], "con la puerta cerrada, la pausa tras contestar no cambia")
    # Desactivado
    m = Motor(TODOS, Ajustes(imagen_camara="/camara", repetir_nombre=timedelta(0)), puerta_abierta=True)
    comprobar(m.procesar(Matricula(t(0), desconocida())) == [], "con repetir_nombre a cero no se pregunta sin visita")
    # La llamada: otro canal, sin sonido
    normal = llamadas(PedirNombre("lpr-2222CCC", "2222CCC", "/img", ("ana",)), SALIDAS)[0].datos["data"]
    muda = llamadas(PedirNombre("lpr-2222CCC", "2222CCC", "/img", ("ana",), silenciosa=True), SALIDAS)[0].datos["data"]
    comprobar(normal["channel"] == "Matrícula" and normal["importance"] == "high" and "push" not in normal,
              "la pregunta de la visita va como siempre")
    comprobar(muda["channel"] == "Matrícula sin sonido" and muda["importance"] == "low" and muda["push"] == {"sound": "none"}
              and muda["actions"] == normal["actions"] and muda["tag"] == normal["tag"],
              "la de sin visita, por un canal sin sonido y con los mismos botones")


# ── Caras ────────────────────────────────────────────────────────────


def test_caras():
    print("\nCaras")
    m = motor()
    d = m.procesar(Cara(t(0), "Ana", 0.97, "c1"))
    comprobar(aviso(d).mensaje == "Ana está en la puerta (10:00)", aviso(d).mensaje)
    comprobar(aviso(d).imagen == "/api/frigate/notifications/c1/snapshot.jpg", aviso(d).imagen)
    comprobar(not de(Avisar, m.procesar(Cara(t(1), "Ana", 0.98, "c2"))), "el mismo nombre otra vez: no avisa")
    comprobar(not de(Avisar, m.procesar(Cara(t(2), "Luis", 0.96, "c2"))), "mismo objeto con peor score: no cuenta")
    comprobar(m.visita.persona == "Ana", "y la persona no cambia")
    a = aviso(m.procesar(Cara(t(3), "Luis", 0.99, "c2")))
    comprobar(a is not None and a.mensaje == "Luis está en la puerta (10:00)", "mismo objeto mejor score y otro nombre: avisa")
    comprobar(not de(Avisar, m.procesar(Cara(t(4), "", 0.2, "c3"))), "tras una conocida, una desconocida no avisa")

    m = motor()
    comprobar(aviso(m.procesar(Cara(t(0), "Ana", 0.95, "c1"))).mensaje == "Alguien desconocido en la puerta (10:00)",
              "0,95 justo no es conocida (umbral estricto)")
    comprobar(not de(Avisar, m.procesar(Cara(t(1), "", 0.1, "c2"))), "la desconocida avisa una sola vez por visita")
    comprobar(aviso(m.procesar(Cara(t(2), "Ana", 0.99, "c3"))).mensaje == "Ana está en la puerta (10:00)",
              "una conocida después sí avisa")


def test_apertura_por_cara_y_timbre():
    print("\nApertura automática por cara conocida o por timbre")
    m = motor(apertura_automatica=True)
    d = m.procesar(Cara(t(0), "Ana", 0.99, "c1"))
    comprobar(aviso(d).mensaje == "He abierto la puerta a Ana (10:00)", aviso(d).mensaje)
    m = motor(apertura_automatica=True)
    comprobar(not de(AbrirPuerta, m.procesar(Cara(t(0), "", 0.3, "c1"))), "cara desconocida: no abre")
    d = m.procesar(Timbre(t(5)))
    comprobar(de(AbrirPuerta, d) and aviso(d).mensaje == "He abierto la puerta (10:00)", "el timbre sí abre")
    m = motor(apertura_automatica=True)
    m.procesar(Timbre(t(0)))  # abre y termina
    m.procesar(Puerta(t(2), True))
    d = m.procesar(Timbre(t(10)))
    comprobar(de(EmpiezaVisita, d) and not de(AbrirPuerta, d), "otro timbre con la puerta abierta no vuelve a abrir")


# ── Atender ──────────────────────────────────────────────────────────


def test_atender_app():
    print("\nAlguien abre la app durante la visita")
    m = motor()
    m.procesar(Timbre(t(0)))
    d = m.procesar(Atendido(t(8), "luis", POR_APP))
    a = aviso(d)
    comprobar(a.destinatarios == ("ana", "tableta"), f"a Luis no le avisa: {a.destinatarios}")
    comprobar(a.mensaje == "Luis ha atendido (10:00)", f"[CAMBIO] dice quién: {a.mensaje}")
    comprobar(a.cierre and not a.suena and a.boton == "ABRIR / CERRAR", "aviso de cierre, en silencio, ABRIR / CERRAR")
    fin = de(TerminaVisita, d)[0].visita
    comprobar(fin.estado == ATENDIDA and fin.dispositivo_atendio == "luis" and fin.como == POR_APP, "termina atendida por Luis")
    comprobar(de(Banner, d) == [Banner("Llamada ya atendida")], "banner de atendida")
    comprobar(m.procesar(Atendido(t(20), "ana", POR_APP)) == [], "fuera de una visita, atender no hace nada")


def test_atender_hogar_y_desconocido():
    print("\nAtienden desde la tablet del salón, o no se sabe quién")
    m = motor()
    m.procesar(Cara(t(0), "Ana", 0.99, "c1"))
    a = aviso(m.procesar(Atendido(t(5), "salon", POR_PANEL)))
    comprobar(a.destinatarios == MOVILES, "avisa a todos los móviles")
    comprobar(a.mensaje == "Han atendido a Ana desde Tablet salón (10:00)", f"[CAMBIO] {a.mensaje}")
    m = motor()
    m.procesar(Timbre(t(0)))
    a = aviso(m.procesar(Atendido(t(5), None, POR_AUDIO)))
    comprobar(a.mensaje == "Alguien ha atendido (10:00)" and a.destinatarios == MOVILES, a.mensaje)


def test_abrir_desde_aviso():
    print("\nBotón ABRIR del aviso")
    m = motor()
    m.procesar(Timbre(t(0)))
    d = m.procesar(Abrir(t(10), "ana", tag="visita-20261003100000"))
    comprobar(d == [AbrirPuerta(automatica=False, quien="ana")], "abre")
    a, c = de(Avisar, m.procesar(Puerta(t(14), True)))
    comprobar(a.mensaje == "Ana ha abierto la puerta (10:00)", f"[CAMBIO] dice quién: {a.mensaje}")
    comprobar(a.destinatarios == ("luis", "tableta"), f"[CAMBIO] a quien pulsó no le llega el cierre: {a.destinatarios}")
    comprobar(c.destinatarios == ("ana",) and c.mensaje == "Has abierto la puerta (10:00)",
              f"[CAMBIO] a quien pulsó se le confirma que se ha abierto: {c.mensaje}")
    comprobar(c.tag == "visita-20261003100000" and not c.suena and c.boton == "ABRIR / CERRAR" and c.imagen == "/camara",
              "en su mismo aviso, sin sonar y con ABRIR / CERRAR")
    m = motor()
    m.procesar(Timbre(t(0)))
    m.procesar(Abrir(t(10), "ana"))
    a = aviso(m.procesar(Puerta(t(100), True)))
    comprobar(a.mensaje == "Alguien ha abierto la puerta (10:01)" and a.destinatarios == MOVILES,
              "si la puerta se abre más de 60 s después, no se atribuye")
    m = motor()
    m.procesar(Abrir(t(0), "ana"))
    m.procesar(Timbre(t(30)))
    a = de(Avisar, m.procesar(Puerta(t(40), True)))[0]
    comprobar(a.mensaje.startswith("Ana ha abierto"), "pulsado justo antes de empezar la visita, también")
    m = motor()
    m.procesar(Timbre(t(0)))
    m.procesar(Abrir(t(5), "tableta"))
    a = de(Avisar, m.procesar(Puerta(t(8), True)))[0]
    comprobar(a.mensaje == "Han abierto la puerta desde Tableta (10:00)", a.mensaje)
    comprobar(Motor(TODOS, AJUSTES).procesar(Abrir(t(0), None, tag="visita-20250101000000"))
              == [AbrirPuerta(automatica=False, quien=None)], "un aviso antiguo, sin visita, abre igual (no caduca)")
    m = motor()
    m.procesar(Timbre(t(0)))
    comprobar(m.procesar(Abrir(t(5), "luis", ejecutar=False)) == [], "el botón del panel no vuelve a abrir")
    comprobar(aviso(m.procesar(Puerta(t(7), True))).mensaje.startswith("Luis ha abierto"), "pero se sabe quién fue")


def test_confirmar_abrir():
    print("\n[CAMBIO] A quien pulsa ABRIR se le confirma cuando la puerta se abre")
    m = motor()
    m.procesar(Cara(t(0), "Ana", 0.99, "c1"))
    m.procesar(Abrir(t(5), "luis", tag="visita-20261003100000"))
    c = de(Avisar, m.procesar(Puerta(t(6), True)))[1]
    comprobar(c.mensaje == "Has abierto la puerta a Ana (10:00)" and c.imagen.endswith("c1/snapshot.jpg"),
              f"con el nombre y la foto de la visita: {c.mensaje}")
    # Sin visita: el botón de un aviso antiguo
    m = motor()
    m.procesar(Abrir(t(0), "ana", tag="visita-20250101000000"))
    d = m.procesar(Puerta(t(1), True))
    comprobar(len(d) == 1 and d[0].destinatarios == ("ana",) and d[0].tag == "visita-20250101000000"
              and d[0].mensaje == "Has abierto la puerta (10:00)", f"sin visita, en el aviso que pulsó: {d}")
    comprobar(m.procesar(Puerta(t(30), False)) == [], "que luego se cierre sola no dice nada")
    # Con la puerta abierta el sensor no dice qué hace el botón (la puerta se
    # cierra sola, y pulsar con ella en marcha invierte el sentido): nada.
    m = motor(puerta_abierta=True)
    m.procesar(Abrir(t(0), "ana", tag="visita-20250101000000"))
    comprobar(m.procesar(Puerta(t(20), False)) == [], "que se cierre tras pulsar con la puerta abierta no dice nada")
    # No se mueve, o tarda más de 60 s: nada
    m = motor()
    m.procesar(Abrir(t(0), "ana", tag="x"))
    comprobar(m.procesar(Puerta(t(61), True)) == [], "más de 60 s después no se le atribuye")
    # Quién no se sabe, o es del hogar, o lo abrió el panel: nada
    for quien, ejecutar in ((None, True), ("salon", True), ("ana", False)):
        m = motor()
        m.procesar(Abrir(t(0), quien, ejecutar=ejecutar, tag="x"))
        comprobar(m.procesar(Puerta(t(1), True)) == [], f"sin confirmación para {quien}, ejecutar={ejecutar}")
    # Sin etiqueta (iOS): la de la visita
    m = motor()
    m.procesar(Timbre(t(0)))
    m.procesar(Abrir(t(5), "ana"))
    comprobar(de(Avisar, m.procesar(Puerta(t(6), True)))[1].tag == "visita-20261003100000", "sin etiqueta, la de la visita")


def test_pausa_tras_contestar():
    print("\n[CAMBIO] Tras contestar, quien sigue delante no empieza otra visita")
    m = motor()
    m.procesar(Cara(t(0), "", 0.1, "c1"))
    m.procesar(Atendido(t(10), "ana", POR_APP))
    comprobar(m.procesar(Cara(t(12), "", 0.1, "c2")) == [], "una cara 2 s después no empieza visita")
    comprobar(m.procesar(Matricula(t(15), placa("desconocida", "9999ZZZ"))) == [], "ni una matrícula desconocida")
    d = m.procesar(Matricula(t(20), placa(matricula="2222CCC", abrir=True)))
    comprobar(bool(de(EmpiezaVisita, d)), "un coche conocido sí")
    m = motor()
    m.procesar(Cara(t(0), "", 0.1, "c1"))
    m.procesar(Atendido(t(10), "salon", POR_PANEL))
    comprobar(bool(de(EmpiezaVisita, m.procesar(Timbre(t(12))))), "el timbre siempre empieza")
    m = motor()
    m.procesar(Cara(t(0), "", 0.1, "c1"))
    m.procesar(Atendido(t(10), "ana", POR_APP))
    comprobar(bool(de(EmpiezaVisita, m.procesar(Cara(t(70), "", 0.1, "c3")))), "pasado el minuto, la cara vuelve a empezar")
    # La misma matrícula conocida que se acaba de atender
    m = motor()
    m.procesar(Matricula(t(0), placa()))
    m.procesar(Atendido(t(5), "ana", POR_APP))
    comprobar(m.procesar(Matricula(t(40), placa())) == [], "la misma matrícula no empieza otra")
    comprobar(bool(de(EmpiezaVisita, m.procesar(Matricula(t(66), placa())))), "pasado el minuto, sí")
    # Abrir la puerta no es contestar: manda la pausa de la puerta, como antes
    m = motor()
    m.procesar(Matricula(t(0), placa()))
    m.procesar(Puerta(t(5), True))
    m.procesar(Puerta(t(20), False))
    comprobar(bool(de(EmpiezaVisita, m.procesar(Matricula(t(30), placa("desconocida", "9999ZZZ"))))),
              "tras abrir (no contestar), las matrículas siguen como antes")
    m = Motor(TODOS, Ajustes(imagen_camara="/camara", pausa_contestar=timedelta(0)))
    m.procesar(Cara(t(0), "", 0.1, "c1"))
    m.procesar(Atendido(t(10), "ana", POR_APP))
    comprobar(bool(de(EmpiezaVisita, m.procesar(Cara(t(12), "", 0.1, "c2")))), "con la pausa a cero, como antes")


def test_puerta_cerrandose_no_cuenta():
    print("\nCerrarse la puerta no es un evento de la visita")
    m = motor(puerta_abierta=True)
    m.procesar(Timbre(t(0)))
    comprobar(m.procesar(Puerta(t(60), False)) == [] and m.visita.ultimo_evento == t(0), "ni avisa ni reinicia la espera")


def test_aviso_cierre_desactivado():
    print("\nMóvil sin aviso de cierre")
    m = Motor((ANA, Dispositivo("luis", "Luis", aviso_cierre=False)), AJUSTES)
    comprobar(aviso(m.procesar(Timbre(t(0)))).destinatarios == ("ana", "luis"), "recibe el aviso de la visita")
    comprobar(aviso(m.procesar(Atendido(t(5), "ana", POR_APP))).destinatarios == (), "pero no el de cierre")


def test_sin_ventana_ciega():
    print("\nUn timbre justo después de una visita atendida")
    m = motor()
    m.procesar(Timbre(t(0)))
    m.procesar(Puerta(t(10), True))
    m.procesar(Puerta(t(20), False))
    d = m.procesar(Timbre(t(30)))
    comprobar(de(EmpiezaVisita, d) and aviso(d).suena, "empieza otra visita y suena")
    comprobar(m.proximo_tick() == t(210), "el banner de la anterior ya no está pendiente (lo quita la nueva)")


def test_tope_eventos():
    print("\nTope de eventos por visita")
    m = Motor(TODOS, Ajustes(imagen_camara="/camara", max_eventos=3))
    for i in range(4):
        m.procesar(Cara(t(i), "", 0.1, f"c{i}"))
    comprobar(m.visita is not None and m.visita.eventos == 4, "procesa uno más que el tope, como la automatización")
    d = m.procesar(Timbre(t(10)))
    comprobar(de(TerminaVisita, d) and m.visita is None
              and all(not a.suena and "timbre" not in a.mensaje for a in de(Avisar, d)), "el siguiente cierra la visita y se pierde")


def test_dispositivos_en_caliente():
    print("\nAñadir un dispositivo con la visita en curso")
    m = Motor((ANA,), AJUSTES)
    m.procesar(Timbre(t(0)))
    m.cambiar_dispositivos((ANA, LUIS))
    a = aviso(m.procesar(Cara(t(5), "Ana", 0.99, "c1")))
    comprobar(a.destinatarios == ("ana", "luis"), "el nuevo recibe el siguiente aviso")


def test_historial():
    print("\nLo que queda para el historial")
    m = motor()
    m.procesar(Matricula(t(0), placa()))
    m.procesar(Cara(t(5), "Ana", 0.99, "c1"))
    m.procesar(Timbre(t(10)))
    v = de(TerminaVisita, m.procesar(Atendido(t(20), "ana", POR_APP)))[0].visita
    comprobar(v.motivo == "matricula" and v.matriculas == ["1111BBB"] and v.caras == ["Ana"], "cómo empezó, coche y cara")
    comprobar(v.timbres == [t(10)] and v.avisos == 4 and v.inicio == t(0) and v.fin == t(20), "timbres, avisos, inicio y fin")


def test_clip_y_camaras():
    print("\n[CAMBIO] «Ver clip» y «Cámaras» en el aviso que cierra la visita")
    aj = Ajustes(imagen_camara="/camara", clip_frigate="/clip/{}/Portal/clip.mp4", panel_camaras="/panel/puerta")

    def nuevo(**kw):
        return Motor(TODOS, aj, **kw)

    m = nuevo()
    a = aviso(m.procesar(Cara(t(0), "Ana", 0.99, "c1")))
    comprobar(a.clip == "" and a.camaras == "", "el primer aviso no los lleva: el clip aún no está completo")
    a = aviso(m.procesar(Timbre(t(3))))
    comprobar(a.clip == "" and a.imagen == "/camara", "un timbre tampoco, y cambia la foto")
    a = aviso(m.procesar(Atendido(t(8), "luis", POR_APP)))
    comprobar(a.clip == "/clip/c1/Portal/clip.mp4" and a.camaras == "/panel/puerta" and not a.suena and a.tag == "visita-20261003100000",
              f"al atender sí, del evento de la cara aunque el timbre cambiara la foto ({a})")

    # «Vista del clip» (v0.9.0): el evento va en la dirección de una vista de HA
    m = Motor(TODOS, Ajustes(clip_frigate="/panel/clip?kiosk&id={}"))
    m.procesar(Cara(t(0), "Ana", 0.99, "1790000000.123-ab1cd2"))
    comprobar(aviso(m.procesar(Atendido(t(8), "luis", POR_APP))).clip == "/panel/clip?kiosk&id=1790000000.123-ab1cd2",
              "con una vista para el clip, el evento va en su dirección")
    m = Motor(TODOS, Ajustes(clip_frigate="/panel/{mal?id={}"))
    m.procesar(Cara(t(0), "Ana", 0.99, "c1"))
    d = m.procesar(Atendido(t(8), "luis", POR_APP))
    comprobar(aviso(d).clip == "/panel/{mal?id=c1" and de(TerminaVisita, d), "una llave suelta en la ruta no impide cerrar la visita")

    m = nuevo()
    m.procesar(Timbre(t(0)))
    a = aviso(m.procesar(Atendido(t(8), "luis", POR_APP)))
    comprobar(a.clip == "" and a.camaras == "/panel/puerta", "solo timbre: sin clip, con Cámaras")

    m = nuevo()
    m.procesar(Timbre(t(0)))
    m.procesar(Cara(t(1), "", 0.0, "falsa", confirmada=False))
    comprobar(aviso(m.procesar(Atendido(t(8), "luis", POR_APP))).clip == "", "cara sin persona confirmada: sin clip")
    m = nuevo()
    m.procesar(Timbre(t(0)))
    m.procesar(Cara(t(1), "", 0.0, "c2", confirmada=False))
    m.procesar(Cara(t(2), "", 0.0, "c2"))
    comprobar("/c2/" in aviso(m.procesar(Atendido(t(8), "luis", POR_APP))).clip, "si se confirma después, con clip")

    m = nuevo(apertura_automatica=True)
    a = aviso(m.procesar(Matricula(t(0), placa(abrir=True, frigate_id="f9"))))
    comprobar("/f9/" in a.clip and a.camaras, "apertura automática: es el aviso de cierre y los lleva")

    # Sin respuesta: se actualiza el último aviso
    m = nuevo()
    previo = aviso(m.procesar(Cara(t(0), "Ana", 0.99, "c1")))
    d = m.procesar(Tick(t(180)))
    a = aviso(d)
    comprobar(a is not None and a.tag == previo.tag and a.mensaje == previo.mensaje and not a.suena and "/c1/" in a.clip and a.camaras
              and a.destinatarios == previo.destinatarios, f"sin respuesta: el mismo aviso, en silencio y con los botones ({a})")
    comprobar(de(TerminaVisita, d)[0].visita.estado == SIN_RESPUESTA, "y la visita termina igual")
    m = nuevo()
    m.procesar(Cara(t(0), "Ana", 0.99, "c1"))
    m.procesar(AvisoQuitado(t(100), "ana", previo.tag))
    m.procesar(AvisoQuitado(t(101), "luis", "visita-otra"))
    comprobar(m.proximo_tick() == t(180), "quitar el aviso no alarga la visita")
    comprobar(aviso(m.procesar(Tick(t(180)))).destinatarios == ("luis", "tableta"), "a quien ya lo quitó no le reaparece")
    m = nuevo()
    m.procesar(Cara(t(0), "Ana", 0.99, "c1"))
    m.procesar(AvisoQuitado(t(5), "ana", previo.tag))
    m.procesar(Timbre(t(10)))
    comprobar("ana" in aviso(m.procesar(Tick(t(190)))).destinatarios, "salvo que después le llegara otro")
    m = nuevo()
    m.procesar(Cara(t(0), "Ana", 0.99, "c1"))
    for q in MOVILES:
        m.procesar(AvisoQuitado(t(5), q, previo.tag))
    comprobar(de(Avisar, m.procesar(Tick(t(180)))) == [], "si nadie lo tiene, no se manda nada")
    m = motor()
    m.procesar(Timbre(t(0)))
    comprobar(de(Avisar, m.procesar(Tick(t(180)))) == [], "sin clip ni panel configurado, tampoco")

    # A quien pulsa ABRIR
    m = nuevo()
    m.procesar(Cara(t(0), "Ana", 0.99, "c1"))
    m.procesar(Abrir(t(5), "ana", tag=previo.tag))
    avisos = de(Avisar, m.procesar(Puerta(t(7), True)))
    comprobar(len(avisos) == 2 and all("/c1/" in x.clip and x.camaras for x in avisos), "quien abre también los tiene")
    m.procesar(Puerta(t(30), False))
    m.procesar(Abrir(t(40), "ana", tag=previo.tag))
    a = aviso(m.procesar(Puerta(t(42), True)))
    comprobar("/c1/" in a.clip, "y si vuelve a abrir con la visita ya terminada, no los pierde")

    ll = llamadas(Avisar("v", ("ana", "luis"), "Hola", "/img", False, "ABRIR / CERRAR", True, clip="/c.mp4", camaras="/p"), SALIDAS)
    uris = [{"action": "URI", "title": "Ver clip", "uri": "/c.mp4"}, {"action": "URI", "title": "Cámaras", "uri": "/p"}]
    comprobar(ll[0].datos["data"]["actions"] == [{"action": "ABRIR_PUERTA", "title": "ABRIR / CERRAR"}, *uris]
              and ll[0].datos["data"]["alert_once"] is True, "ABRIR, Ver clip y Cámaras: los tres que caben en Android")
    comprobar(ll[1].datos["data"]["actions"] == uris, "sin ABRIR, los otros dos")


def test_quitado_no_reaparece():
    print("\n[CAMBIO] Un aviso quitado no vuelve por una novedad muda")
    def con_quitado(**kw):
        m = motor(**kw)
        tag = aviso(m.procesar(Cara(t(0), "Ana", 0.99, "c1"))).tag
        m.procesar(AvisoQuitado(t(3), "ana", tag))
        return m

    m = con_quitado()
    a = aviso(m.procesar(Matricula(t(6), placa())))
    comprobar("ana" not in a.destinatarios and "luis" in a.destinatarios, f"una novedad muda no se lo devuelve ({a.destinatarios})")
    a = aviso(m.procesar(Atendido(t(9), "luis", POR_APP)))
    comprobar("ana" not in a.destinatarios and "tableta" in a.destinatarios, f"ni el cierre al atender otro ({a.destinatarios})")
    m = con_quitado()
    comprobar("ana" in aviso(m.procesar(Timbre(t(4)))).destinatarios, "un timbre sí")
    comprobar("ana" in aviso(m.procesar(Atendido(t(9), "luis", POR_APP))).destinatarios, "y desde ahí vuelve a tener las novedades")
    m = motor()
    tag = aviso(m.procesar(Cara(t(0), "Ana", 0.99, "c1"))).tag
    m.procesar(AvisoQuitado(t(3), "ana", tag))
    m.apertura_automatica = True
    d = m.procesar(Matricula(t(6), placa(abrir=True)))
    comprobar(de(AbrirPuerta, d) and "ana" in aviso(d).destinatarios, "que la puerta se abre sola, también")


def test_traduccion_aviso_quitado():
    print("\nTraducción: el aviso ya no está en el móvil")
    comprobar(tr.aviso_deslizado(E, t(0), {"device_id": "app-ana", "tag": "visita-1"}, None) == [AvisoQuitado(t(0), "ana", "visita-1")],
              "deslizado en el móvil")
    comprobar(tr.aviso_deslizado(E, t(0), {"device_id": "otro", "tag": "visita-1"}, None) == [], "de otro aparato: nada")
    av = {"mobile_app_ana": "ana"}
    ll = {"domain": "notify", "service": "mobile_app_ana", "service_data": {"message": "clear_notification", "data": {"tag": "visita-1"}}}
    comprobar(tr.aviso_retirado(av, t(0), ll) == [AvisoQuitado(t(0), "ana", "visita-1")], "retirado por una automatización")
    comprobar(tr.aviso_retirado(av, t(0), {**ll, "service": "mobile_app_x"}) == [], "a otro móvil: nada")
    comprobar(tr.aviso_retirado(av, t(0), {**ll, "service_data": {"message": "Hola", "data": {"tag": "visita-1"}}}) == []
              and tr.aviso_retirado(av, t(0), {"domain": "light", "service": "turn_on"}) == [], "otras llamadas: nada")


# ── Llamadas a HA ────────────────────────────────────────────────────


SALIDAS = Salidas(
    moviles={
        "ana": SalidaMovil("mobile_app_ana", "/llamada/ana?kiosk"),
        "luis": SalidaMovil("mobile_app_luis", "/llamada/luis?kiosk", boton_abrir=False),
    },
    hogar={"salon": SalidaHogar(("script.salon_timbre",))},
    al_empezar=("script.zoom",),
    silenciar="script.silencia",
    al_timbre=("script.foto",),
    abrir_boton="script.abrir",
    abrir_automatica="switch.motor",
    banner="input_text.estado",
    marca_audio="input_text.quien",
)


def test_llamadas():
    print("\nLlamadas a Home Assistant (las mismas que hace hoy la automatización)")
    ll = llamadas(EmpiezaVisita("visita-1", t(0), "timbre"), SALIDAS)
    comprobar(ll == [
        Llamada("input_text", "set_value", {"entity_id": "input_text.estado", "value": ""}),
        Llamada("input_text", "set_value", {"entity_id": "input_text.quien", "value": ""}),
        Llamada("script", "turn_on", {"entity_id": "script.zoom"}),
        Llamada("script", "turn_on", {"entity_id": "script.salon_timbre", "variables": {"origen": "vto"}}),
        Llamada("script", "turn_on", {"entity_id": "script.silencia"}),
    ], f"al empezar: {ll}")
    ll = llamadas(EmpiezaVisita("visita-1", t(0), "timbre", silenciar=False), SALIDAS)
    comprobar(not any(x.datos.get("entity_id") == "script.silencia" for x in ll) and len(ll) == 4,
              "al empezar con alguien hablando: todo menos silenciar")
    av = Avisar("visita-1", ("ana", "luis", "nadie"), "Hola", "/img", True, "ABRE LA PUERTA", False)
    ll = llamadas(av, SALIDAS)
    comprobar([x.servicio for x in ll] == ["mobile_app_ana", "mobile_app_luis"], "un notify por móvil conocido")
    datos = ll[0].datos["data"]
    comprobar(ll[0].datos["title"] == "Videoportero" and ll[0].datos["message"] == "Hola", "título y texto")
    comprobar(datos["actions"] == [{"action": "ABRIR_PUERTA", "title": "ABRE LA PUERTA"}], "botón ABRIR")
    comprobar(datos["alert_once"] is False and datos["tag"] == "visita-1" and datos["clickAction"] == "/llamada/ana?kiosk",
              "suena, tag y vista")
    comprobar("actions" not in ll[1].datos["data"], "sin botón si el móvil no lo quiere")
    comprobar(llamadas(AbrirPuerta(True), SALIDAS) == [Llamada("switch", "turn_on", {"entity_id": "switch.motor"})],
              "apertura automática")
    comprobar(llamadas(AbrirPuerta(False, "ana"), SALIDAS) == [Llamada("script", "turn_on", {"entity_id": "script.abrir"})],
              "botón ABRIR")
    comprobar(llamadas(GuardarFoto("visita-1"), SALIDAS) == [Llamada("script", "turn_on", {"entity_id": "script.foto"})],
              "foto con el timbre")
    ll = llamadas(PedirNombre("lpr-2222CCC", "2222CCC", "/img", ("ana",)), SALIDAS)
    comprobar(len(ll) == 1 and ll[0].datos["data"]["tag"] == "lpr-2222CCC"
              and [a["action"] for a in ll[0].datos["data"]["actions"]] == ["input_nombre_matricula", "ignorar_matricula"],
              "pedir el nombre")
    comprobar(llamadas(RetirarAviso("lpr-x", ("ana",)), SALIDAS)
              == [Llamada("notify", "mobile_app_ana", {"message": "clear_notification", "data": {"tag": "lpr-x"}})],
              "retirar")
    comprobar(llamadas(Banner("Llamada ya atendida"), SALIDAS)
              == [Llamada("input_text", "set_value", {"entity_id": "input_text.estado", "value": "Llamada ya atendida"})],
              "banner")


def test_puerta_no_disponible():
    print("\nPuerta no disponible")
    m = motor(puerta_abierta=None)
    comprobar(m.procesar(Cara(t(0), "Ana", 0.99, "c1")) == [], "ni abierta ni cerrada: una cara no empieza visita")
    m = motor(apertura_automatica=True)
    m.procesar(Puerta(t(0), None))
    d = m.procesar(Timbre(t(1)))
    comprobar(de(EmpiezaVisita, d) and not de(AbrirPuerta, d), "el timbre sí empieza, pero no abre sola")
    comprobar(not de(Avisar, m.procesar(Puerta(t(2), True))), "y pasar de no disponible a abierta no es atender")
    comprobar(de(Avisar, m.procesar(Cara(t(3), "Ana", 0.99, "c1"))) == [], "ya abierta, la cara no avisa")


def test_puerta_se_reconecta():
    print("\nPuerta que pasa por «no disponible» (v0.4.1)")
    m = motor()
    m.procesar(Puerta(t(0), None))
    m.procesar(Puerta(t(1), False))
    comprobar(m.puerta_cambio is None and de(EmpiezaVisita, m.procesar(Cara(t(2), "", 0.0, "c1"))),
              "Dahua se reconecta (no disponible → cerrada): no es cerrarse y la cara empieza visita al momento")
    m = motor()
    m.procesar(Puerta(t(0), True))
    m.procesar(Puerta(t(1), None))
    m.procesar(Puerta(t(2), False))
    comprobar(m.puerta_cambio == t(2) and m.procesar(Cara(t(3), "", 0.0, "c1")) == [],
              "abierta → no disponible → cerrada sí es cerrarse: la pausa de siempre")
    m = motor(puerta_abierta=None)
    m.procesar(Puerta(t(0), False))
    comprobar(m.puerta_cambio is None and de(EmpiezaVisita, m.procesar(Cara(t(1), "", 0.0, "c1"))),
              "sin saber cómo estaba (arranque), la primera lectura no es un cambio")
    m = motor()
    m.procesar(Puerta(t(0), True))
    comprobar(m.puerta_cambio == t(0), "abrirse sigue contando como cambio")


# ── Traducción de HA ─────────────────────────────────────────────────


E = tr.Entradas(
    timbre="binary_sensor.timbre",
    puerta="binary_sensor.puerta",
    camara_caras="Portal",
    apertura_automatica="input_boolean.auto",
    audio="input_boolean.audio",
    marca_audio="input_text.marca",
    marcas={"ana": "ana"},
    app={"sensor.ana_last_used_app": "ana"},
    panel={"sensor.salon_path": "salon"},
    aparatos={"app-ana": "ana"},
    usuarios={"u-luis": "luis"},
)


def test_traduccion():
    print("\nTraducción de lo que ve HA")
    nada = lambda e: None  # noqa: E731
    comprobar(tr.estado(E, t(0), "binary_sensor.timbre", "off", "on", nada) == [Timbre(t(0))], "timbre off → on")
    comprobar(tr.estado(E, t(0), "binary_sensor.timbre", "unavailable", "on", nada) == [], "unavailable → on no es timbre")
    comprobar(tr.estado(E, t(0), "binary_sensor.timbre", "on", "on", nada) == [], "solo atributos: nada")
    comprobar(tr.estado(E, t(0), "binary_sensor.puerta", "off", "unavailable", nada) == [Puerta(t(0), None)],
              "puerta no disponible")
    comprobar(tr.estado(E, t(0), "sensor.ana_last_used_app", "com.otra", tr.APP_HA, nada)
              == [Atendido(t(0), "ana", POR_APP)], "abrir la app de HA")
    comprobar(tr.estado(E, t(0), "sensor.ana_last_used_app", tr.APP_HA, "com.otra", nada) == [], "salir de ella no")
    comprobar(tr.estado(E, t(0), "sensor.salon_path", "/marco", "/videoportero/salon", nada)
              == [Atendido(t(0), "salon", POR_PANEL)], "entrar en la vista de llamada")
    comprobar(tr.estado(E, t(0), "sensor.salon_path", "/marco", "/videoportero/salon-ver", nada) == [],
              "la vista de solo ver no cuenta")
    comprobar(tr.estado(E, t(0), "sensor.salon_path", "/videoportero/a", "/videoportero/b", nada) == [],
              "moverse dentro de la vista de llamada no vuelve a contar")
    comprobar(tr.estado(E, t(0), "input_boolean.audio", "off", "on", {"input_text.marca": "ana"}.get)
              == [Audio(t(0), True), Atendido(t(0), "ana", POR_AUDIO)], "audio con la marca de quien contesta")
    comprobar(tr.estado(E, t(0), "input_boolean.audio", "off", "on", {"input_text.marca": ""}.get)
              == [Audio(t(0), True), Atendido(t(0), None, POR_AUDIO)], "audio sin marca: no se sabe quién")
    comprobar(tr.estado(E, t(0), "input_boolean.audio", "on", "off", nada) == [Audio(t(0), False)],
              "colgar: solo cuenta para saber que ya no se habla")
    comprobar(tr.estado(E, t(0), "input_boolean.audio", "off", "unavailable", nada) == [Audio(t(0), False)],
              "audio no disponible: no se está hablando")
    comprobar(tr.cara(E, t(0), {"type": "face", "camera": "Portal", "name": "Ana", "score": 0.97, "id": "x"})
              == [Cara(t(0), "Ana", 0.97, "x")], "cara de la cámara")
    comprobar(tr.cara(E, t(0), {"type": "face", "camera": "Otra", "name": "Ana", "score": 0.97, "id": "x"}) == [],
              "otra cámara no")
    comprobar(tr.cara(E, t(0), {"type": "lpr", "camera": "Portal"}) == [], "otro tipo no")
    comprobar(tr.cara(E, t(0), {"type": "face", "camera": "Portal", "name": None, "score": None, "id": "x"})
              == [Cara(t(0), "", 0.0, "x")], "sin nombre ni score")
    comprobar(tr.accion_aviso(E, t(0), {"action": "ABRIR_PUERTA", "device_id": "app-ana", "tag": "v"}, None)
              == [Abrir(t(0), "ana", ejecutar=True, tag="v")], "ABRIR: quién por el aparato")
    comprobar(tr.accion_aviso(E, t(0), {"action": "ABRIR_PUERTA"}, "u-luis")[0].quien == "luis",
              "ABRIR: si no, por el usuario")
    comprobar(tr.accion_aviso(E, t(0), {"action": "ignorar_matricula"}, None) == [], "otras acciones no")


def test_cara_sin_confirmar():
    print("\nCara de un objeto que Frigate aún no cuenta como persona")
    m = motor()
    comprobar(m.procesar(Cara(t(0), "", 0.0, "c1", confirmada=False)) == [], "no empieza visita (detección falsa)")
    comprobar(m.visita is None, "ni deja visita abierta")
    d = m.procesar(Cara(t(1), "", 0.0, "c1", confirmada=True))
    comprobar(de(EmpiezaVisita, d) and aviso(d).mensaje == "Alguien desconocido en la puerta (10:00)",
              "la siguiente, ya confirmada, sí")
    comprobar(de(EmpiezaVisita, m.procesar(Timbre(t(400)))), "el timbre empieza siempre")
    a = aviso(m.procesar(Cara(t(401), "Ana", 0.99, "c2", confirmada=False)))
    comprobar(a is not None and a.mensaje == "\U0001f514 Ana está llamando al timbre (10:06)",
              "dentro de una visita, una cara sin confirmar cuenta igual")


def test_traduccion_personas():
    print("\nTraducción: confirmación de Frigate")
    e = tr.Entradas(timbre="binary_sensor.timbre", puerta="binary_sensor.puerta", camara_caras="Portal",
                    personas="sensor.portal_person_count")
    msg = {"type": "face", "camera": "Portal", "name": None, "score": 0.0, "id": "x"}
    comprobar(tr.cara(e, t(0), msg, {"sensor.portal_person_count": "0"}.get)[0].confirmada is False, "0 personas: sin confirmar")
    comprobar(tr.cara(e, t(0), msg, {"sensor.portal_person_count": "1"}.get)[0].confirmada is True, "1 persona: confirmada")
    comprobar(tr.cara(e, t(0), msg, {"sensor.portal_person_count": "unavailable"}.get)[0].confirmada is False,
              "sensor no disponible: sin confirmar (como int(0))")
    comprobar(tr.cara(E, t(0), {**msg, "camera": "Portal"}, None)[0].confirmada is True,
              "sin sensor configurado, toda cara cuenta")


def test_traduccion_visibilidad():
    print("\nTraducción: la página de HA pasa a verse en el móvil")
    e = tr.Entradas(timbre="binary_sensor.timbre", puerta="binary_sensor.puerta",
                    visible={"sensor.browsermod_ana_browser_visibility": "ana"})
    nada = lambda x: None  # noqa: E731
    v = "sensor.browsermod_ana_browser_visibility"
    comprobar(tr.estado(e, t(0), v, "hidden", "visible", nada) == [Atendido(t(0), "ana", POR_APP)], "hidden → visible: atiende")
    comprobar(tr.estado(e, t(0), v, "unavailable", "visible", nada) == [Atendido(t(0), "ana", POR_APP)],
              "al reconectar BrowserMod ya visible: atiende")
    comprobar(tr.estado(e, t(0), v, "visible", "hidden", nada) == [], "dejar de verse: nada")
    comprobar(tr.estado(e, t(0), v, "visible", "visible", nada) == [], "ya se veía (solo atributos): nada")


def test_retirar_al_contestar():
    print("\n[CAMBIO] A quien contesta se le retira el aviso; a quien abre, no")
    for como, etiqueta in ((POR_APP, "abre la app"), (POR_PANEL, "entra en la vista de llamada"), (POR_AUDIO, "habla")):
        m = motor()
        m.procesar(Timbre(t(0)))
        d = m.procesar(Atendido(t(5), "ana", como))
        retirar = de(RetirarAviso, d)
        comprobar(len(retirar) == 1 and retirar[0].destinatarios == ("ana",) and retirar[0].tag.startswith("visita-"),
                  f"Ana {etiqueta}: se le retira el aviso de la visita")
        cierre = aviso(d)
        comprobar(cierre is not None and "ana" not in cierre.destinatarios, "y no le llega el de cierre (como antes)")
    m = motor()
    m.procesar(Timbre(t(0)))
    m.procesar(Abrir(t(3), "ana"))
    d = m.procesar(Puerta(t(4), True))
    comprobar(de(TerminaVisita, d) and not de(RetirarAviso, d), "Ana abre con ABRIR: el aviso se le queda")
    # 15/10, 17:14: abrió con ABRIR, la visita terminó, y a los 8 s contestó.
    d = m.procesar(Atendido(t(12), "ana", POR_PANEL))
    comprobar(de(RetirarAviso, d) == [RetirarAviso(m._anterior.tag, ("ana",))] and not de(Avisar, d),
              "si luego contesta, se le retira (sin más avisos)")
    comprobar(not de(RetirarAviso, m.procesar(Atendido(t(15), "ana", POR_AUDIO))), "una sola vez")
    comprobar(not de(RetirarAviso, m.procesar(Atendido(t(20), "luis", POR_APP))),
              "a otro que abre la app después, su aviso de cierre se le queda (como antes)")
    m = motor()
    m.procesar(Timbre(t(0)))
    m.procesar(Abrir(t(3), "ana"))
    m.procesar(Puerta(t(4), True))
    comprobar(not de(RetirarAviso, m.procesar(Atendido(t(185), "ana", POR_APP))), "pasados 3 min de terminar, ya no")
    m = motor()
    m.procesar(Timbre(t(0)))
    m.procesar(Atendido(t(5), "ana", POR_APP))
    comprobar(not de(RetirarAviso, m.procesar(Atendido(t(8), "ana", POR_AUDIO))),
              "si ya se le retiró al contestar en la visita, no se repite")
    m = motor()
    m.procesar(Timbre(t(0)))
    comprobar(not de(RetirarAviso, m.procesar(Atendido(t(5), None, POR_AUDIO))), "si no se sabe quién contesta, nada")
    m = motor()
    m.procesar(Timbre(t(0)))
    comprobar(not de(RetirarAviso, m.procesar(Atendido(t(5), "salon", POR_PANEL))),
              "un dispositivo del hogar no recibe avisos: nada que retirar")
    ll = llamadas(RetirarAviso("visita-1", ("ana",)), SALIDAS, {"ana"})
    comprobar(ll == [], "un móvil con los avisos apagados no lo recibió: no se le retira nada")


def test_conversacion():
    print("\nMientras se habla por el videoportero (DECISIONES §12)")
    m = motor()
    m.procesar(Cara(t(0), "", 0.0, "c1"))
    m.procesar(Audio(t(5), True))
    d = m.procesar(Atendido(t(5), "ana", POR_AUDIO))
    comprobar(de(TerminaVisita, d) and m.visita is None, "contestar con audio cierra la visita")
    comprobar(m.procesar(Cara(t(12), "", 0.0, "c2")) == [], "hablando, una cara no empieza otra visita")
    comprobar(not de(EmpiezaVisita, m.procesar(Cara(t(300), "Luis", 0.99, "c2"))) and m.visita is None,
              "ni aunque lleve mucho rato hablando")
    comprobar(m.procesar(Matricula(t(301), placa(avisar=True))) and m.visita is not None,
              "una matrícula sí")
    comprobar(m.procesar(Tick(t(600))) and m.visita is None, "(se cierra por tiempo)")
    d = m.procesar(Timbre(t(601)))
    empieza = de(EmpiezaVisita, d)
    comprobar(empieza and empieza[0].silenciar is False, "el timbre también, pero sin silenciar: no corta la conversación")
    comprobar(not any(x.datos.get("entity_id") == "script.silencia" for x in llamadas(empieza[0], SALIDAS)),
              "ni lanza el script de silenciar")
    m.procesar(Tick(t(900)))
    m.procesar(Audio(t(1000), False))
    comprobar(m.procesar(Cara(t(1001), "", 0.0, "c3")) == [], "recién colgado, la cara aún no")
    comprobar(m.procesar(Cara(t(1059.9), "", 0.0, "c3")) == [], "ni a los 59,9 s")
    d = m.procesar(Cara(t(1060), "", 0.0, "c3"))
    comprobar(de(EmpiezaVisita, d) and de(EmpiezaVisita, d)[0].silenciar is True, "al minuto de colgar, sí (y silencia)")
    m = motor(hablando=True)
    m.procesar(Timbre(t(0)))
    comprobar(m.procesar(Cara(t(1), "Ana", 0.99, "c1")) and m.visita.persona == "Ana",
              "dentro de una visita las caras cuentan igual, aunque se hable")


def test_conversacion_08_10():
    print("\nLa visita del 08/10 a las 12:37 (cada cara empezaba otra visita y cortaba el audio)")
    m = motor()
    inicios = []
    silencios = []

    def paso(ev):
        for d in m.procesar(ev):
            if isinstance(d, EmpiezaVisita):
                inicios.append(d.hora)
                silencios.append(d.silenciar)

    paso(Cara(t(0), "", 0.0, "a"))  # 12:37:27
    paso(Atendido(t(8), "ana", POR_APP))  # abre HA
    paso(Cara(t(15), "", 0.0, "b"))  # 12:37:42: acaba de abrir HA: ya no empieza visita [CAMBIO 5]
    paso(Timbre(t(17)))
    paso(Audio(t(22), True))
    paso(Atendido(t(22), "ana", POR_AUDIO))  # pulsa hablar
    for s in (29, 42, 53):  # las caras que cortaban el audio
        paso(Cara(t(s), "", 0.0, "b"))
    paso(Puerta(t(65), True))
    paso(Audio(t(79), False))  # cuelga
    paso(Puerta(t(93), False))
    paso(Cara(t(120), "", 0.0, "b"))  # sigue delante, 27 s tras cerrarse la puerta
    comprobar([round((h - T0).total_seconds()) for h in inicios] == [0, 17],
              f"solo la primera y la del timbre de las 12:37:44 (inicios: {[str(h.time()) for h in inicios]})")
    comprobar(all(silencios), "y ninguna corta el audio: las dos empiezan sin nadie hablando")


def test_llamadas_apagados():
    print("\nDispositivos con los avisos apagados")
    av = Avisar("visita-1", ("ana", "luis"), "Hola", "/img", True, "ABRE LA PUERTA", False)
    comprobar([x.servicio for x in llamadas(av, SALIDAS, {"luis"})] == ["mobile_app_ana"], "un móvil apagado no recibe el aviso")
    comprobar(llamadas(PedirNombre("lpr-x", "x", "/img", ("ana",)), SALIDAS, {"ana"}) == [], "ni la petición de nombre")
    comprobar(llamadas(RetirarAviso("lpr-x", ("ana",)), SALIDAS, {"ana"}) == [], "ni el retirar")
    ll = llamadas(EmpiezaVisita("visita-1", t(0), "timbre"), SALIDAS, {"salon"})
    comprobar(not any(x.datos.get("entity_id") == "script.salon_timbre" for x in ll), "un dispositivo del hogar apagado no lanza su script")
    comprobar(any(x.datos.get("entity_id") == "script.zoom" for x in ll), "lo demás de empezar la visita sigue igual")


def test_puerta_abriendose():
    print("\n[CAMBIO] Con la puerta abriéndose, una cara no empieza otra visita (18/10, 13:16)")
    m = motor(apertura_automatica=True)
    m.procesar(Cara(t(0), "", 0.0, "c1"))
    d = m.procesar(Timbre(t(3.68)))
    fin = de(TerminaVisita, d)
    comprobar(de(AbrirPuerta, d) == [AbrirPuerta(automatica=True)] and fin and fin[0].visita.estado == ABIERTA,
              "el timbre abre solo y termina la visita")
    comprobar(m.procesar(Cara(t(3.70), "", 0.0, "c1")) == [] and m.visita is None,
              "la cara de 20 ms después no empieza otra visita (la puerta aún no consta abierta)")
    comprobar(m.procesar(Matricula(t(3.8), placa(avisar=True))) == [], "ni una matrícula")
    comprobar(m.procesar(Puerta(t(4.04), True)) == [] and m.abriendo_hasta is None,
              "se abre la puerta: sin visita no pasa nada, y manda ya el sensor")
    comprobar(m.procesar(Cara(t(5), "", 0.0, "c1")) == [], "con la puerta abierta, como siempre, tampoco")
    m.procesar(Puerta(t(60), False))
    comprobar(m.procesar(Cara(t(100), "", 0.0, "c1")) == [], "recién cerrada, la pausa de siempre")
    comprobar(de(EmpiezaVisita, m.procesar(Cara(t(120), "", 0.0, "c1"))), "y pasada la pausa, sí")

    m = motor(apertura_automatica=True)
    m.procesar(Cara(t(0), "", 0.0, "c1"))
    m.procesar(Timbre(t(1)))
    comprobar(m.procesar(Cara(t(10.9), "", 0.0, "c1")) == [], "si la puerta no llega a abrirse: 10 s sin caras nuevas")
    comprobar(de(EmpiezaVisita, m.procesar(Cara(t(11), "", 0.0, "c1"))), "y a los 10 s ya empiezan")

    m = motor(apertura_automatica=True)
    m.procesar(Cara(t(0), "", 0.0, "c1"))
    m.procesar(Timbre(t(1)))
    d = m.procesar(Timbre(t(1.2)))
    comprobar(de(EmpiezaVisita, d), "el timbre sí empieza visita aunque se esté abriendo (como con la puerta abierta)")

    m = motor()
    d = m.procesar(Abrir(t(0), "ana"))
    comprobar(de(AbrirPuerta, d) and m.procesar(Cara(t(0.1), "Luis", 0.99, "c1")) == [],
              "también tras el botón ABRIR")

    from dataclasses import replace
    m = Motor(TODOS, replace(AJUSTES, abriendo=timedelta(0)), apertura_automatica=True)
    m.procesar(Cara(t(0), "", 0.0, "c1"))
    m.procesar(Timbre(t(3.68)))
    comprobar(de(EmpiezaVisita, m.procesar(Cara(t(3.70), "", 0.0, "c1"))),
              "con abriendo=0, como la automatización (para compararla)")


def test_respuesta_matricula():
    print("\nRespuestas al aviso de matrícula nueva (antes, dos automatizaciones)")
    from dataclasses import replace

    luis = replace(LUIS, pide_nombre_matricula=True)
    m = Motor((ANA, luis, TABLETA, SALON), AJUSTES)
    d = m.procesar(RespuestaMatricula(t(0), "ana", "2222CCC", "Vecina"))
    comprobar(d == [GuardarMatricula("2222CCC", "Vecina", "lpr-2222CCC", "ana", ("luis",))],
              f"Ana contesta con un nombre: se guarda; a Luis se le quitará la pregunta y a Ana se le confirma ({d})")
    d = m.procesar(RespuestaMatricula(t(1), "luis", "2222CCC", None))
    comprobar(de(RetirarAviso, d) == [RetirarAviso("lpr-2222CCC", ("ana",))]
              and [a.destinatarios for a in de(AvisoMatricula, d)] == [("luis",)]
              and de(AvisoMatricula, d)[0].mensaje == "2222CCC descartada" and not de(GuardarMatricula, d),
              "«Ignorar»: no guarda; se quita a los demás y a quien pulsa se le dice «descartada»")
    d = m.procesar(RespuestaMatricula(t(2), None, "2222CCC", None))
    comprobar(d == [RetirarAviso("lpr-2222CCC", ("ana", "luis"))], "si no se sabe quién, se quita a todos")
    d = m.procesar(RespuestaMatricula(t(3), None, "2222CCC", "Vecina"))
    comprobar(d == [GuardarMatricula("2222CCC", "Vecina", "lpr-2222CCC", None, ("ana", "luis"))],
              "guardar sin saber quién: se quita a todos, sin confirmación")
    d = m.procesar(RespuestaMatricula(t(4), "salon", "2222CCC", "Vecina"))
    comprobar(d and d[0].quien is None, "un dispositivo del hogar no recibe avisos: tampoco confirmación")
    comprobar(m.visita is None, "no toca la visita")

    s = SALIDAS
    ll = llamadas(AvisoMatricula("lpr-x", ("ana",), "✅ Matrícula guardada", "x → Ana", "mdi:check-circle"), s)
    comprobar(ll == [Llamada("notify", "mobile_app_ana", {"title": "✅ Matrícula guardada", "message": "x → Ana", "data": {
        "tag": "lpr-x", "notification_icon": "mdi:check-circle", "channel": "Matrícula", "group": "Matrícula", "timeout": 5}})],
        "la confirmación sustituye a la pregunta (misma etiqueta) y se borra a los 5 s, como la de la automatización")
    ll = llamadas(AvisoMatricula("lpr-x-error", ("ana",), "⚠️", "x", "mdi:alert-circle", breve=False), s)
    comprobar("timeout" not in ll[0].datos["data"], "el aviso de error se queda")
    comprobar(llamadas(GuardarMatricula("X", "Y", "lpr-X", "ana", ()), s) == [], "guardar lo hace el Sistema, no una llamada suelta")
    pide = llamadas(PedirNombre("lpr-2222CCC", "2222CCC", "/img", ("ana",)), s)[0]
    comprobar(pide.datos["data"]["action_data"] == {"matricula": "2222CCC"},
              "la pregunta lleva la matrícula también en action_data (iOS y macOS no devuelven la etiqueta)")


def test_traduccion_respuesta_matricula():
    print("\nTraducción: respuestas al aviso de matrícula")
    a = {"device_id": "app-ana"}
    r = tr.accion_aviso(E, t(0), {**a, "action": "input_nombre_matricula", "tag": "lpr-2222CCC", "reply_text": "  La  Vecina "}, None)
    comprobar(r == [RespuestaMatricula(t(0), "ana", "2222CCC", "La Vecina")], f"Android: matrícula de la etiqueta, nombre limpio ({r})")
    comprobar(tr.accion_aviso(E, t(0), {**a, "action": "input_nombre_matricula", "tag": "lpr-2222CCC", "reply_text": "  "}, None) == [],
              "respuesta vacía: nada")
    comprobar(tr.accion_aviso(E, t(0), {**a, "action": "ignorar_matricula", "tag": "lpr-2222CCC"}, None)
              == [RespuestaMatricula(t(0), "ana", "2222CCC", None)], "Ignorar")
    r = tr.accion_aviso(E, t(0), {"action": "input_nombre_matricula", "action_data": {"matricula": "2222CCC"}, "reply_text": "Vecina"}, "u-luis")
    comprobar(r == [RespuestaMatricula(t(0), "luis", "2222CCC", "Vecina")], f"iOS/macOS: de action_data, y quién por el usuario ({r})")
    r = tr.accion_aviso(E, t(0), {"action": "ignorar_matricula", "action_data": '{"matricula": "2222CCC"}'}, None)
    comprobar(r == [RespuestaMatricula(t(0), None, "2222CCC", None)], "action_data en texto también vale")
    comprobar(tr.accion_aviso(E, t(0), {"action": "ignorar_matricula", "tag": "visita-1"}, None) == [], "sin matrícula: nada")
    comprobar(tr.accion_aviso(E, t(0), {"action": "otra_cosa", "tag": "lpr-1"}, None) == [], "otras acciones: nada")


if __name__ == "__main__":
    for nombre, prueba in list(globals().items()):
        if nombre.startswith("test_") and callable(prueba):
            prueba()
    print(f"\n{'TODO BIEN' if not fallos else f'{len(fallos)} FALLOS'}")
    sys.exit(1 if fallos else 0)
