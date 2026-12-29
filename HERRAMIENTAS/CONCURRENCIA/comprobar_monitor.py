# -*- coding: utf-8 -*-
"""
COMPROBADOR DE MONITORES

    python comprobar_monitor.py GestorEventos_examen.py     revisa el código y lo prueba con hebras
    python comprobar_monitor.py monitor.py                  también el Monitor de IRIs (Enero 2025)
    python comprobar_monitor.py puente.py                   otros monitores: solo revisa el código
    python comprobar_monitor.py --programa Ej_09_Eventos.py [--espera 30]
                                                            ejecuta la práctica entera y avisa si se cuelga

Hace dos cosas:
  1. Lee el código y busca los fallos típicos: wait() sin while, estado sin mutex, autobloqueos,
     nadie que haga notify, hebras sin start(), un monitor distinto para cada hebra...
  2. Si es un GestorEventos o un Monitor de IRIs, lanza hebras de verdad y comprueba lo que piden los
     exámenes. Cada prueba va en un proceso aparte con tiempo límite: si algo se bloquea, lo dice.

Los métodos que no tengas se saltan. Solo usa la biblioteca estándar. Devuelve 1 si algo falla.
"""
import argparse
import ast
import importlib.util
import inspect
import io
import os
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from monitor_ayuda import ErrorMonitor, aviso, correcto, pinta, propio, titulo

__version__ = "1.0"
LIMITE = 15                 # segundos por prueba


# ---------------------------------------------------------------------------
# 1. REVISIÓN DEL CÓDIGO
# ---------------------------------------------------------------------------
def llamadas(nodo):
    return [n for n in ast.walk(nodo) if isinstance(n, ast.Call)]


def sincronizacion(init):
    """({cerrojo: tipo}, {condición: cerrojo que usa o None}) declarados en __init__."""
    cerrojos, condiciones = {}, {}
    for n in ast.walk(init):
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and propio(n.targets[0]):
            tipo = ast.unparse(n.value.func).split(".")[-1]
            if tipo in ("Lock", "RLock"):
                cerrojos[propio(n.targets[0])] = tipo
            elif tipo == "Condition":
                condiciones[propio(n.targets[0])] = propio(n.value.args[0]) if n.value.args else None
    return cerrojos, condiciones


def revisa_clase(clase):
    """[(línea, texto)] con los problemas de una clase que tiene Lock o Condition."""
    metodos = {m.name: m for m in clase.body if isinstance(m, ast.FunctionDef)}
    if "__init__" not in metodos:
        return []
    cerrojos, condiciones = sincronizacion(metodos["__init__"])
    if not cerrojos and not condiciones:
        return []
    guardas = set(cerrojos) | set(condiciones)
    estado = {propio(t) for n in ast.walk(metodos["__init__"]) if isinstance(n, (ast.Assign, ast.AnnAssign))
              for t in (n.targets if isinstance(n, ast.Assign) else [n.target])} - guardas - {None}
    problemas, modifica, notifican, esperan = [], {}, set(), {}
    dentro_de = {}                      # método -> coge el mutex

    # Atributos fijados en __init__ y nunca más tocados (aforo, n, temporizador...) no son estado
    MUTAN = {"append", "pop", "popitem", "remove", "insert", "extend", "clear", "add", "discard",
             "update", "popleft", "appendleft", "setdefault"}

    def cambios(metodo):
        salida = set()
        for n in ast.walk(metodo):
            destinos = []
            if isinstance(n, ast.Assign):
                destinos = n.targets
            elif isinstance(n, (ast.AugAssign, ast.AnnAssign)):
                destinos = [n.target]
            elif isinstance(n, ast.Delete):
                destinos = n.targets
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in MUTAN:
                destinos = [n.func.value]
            for d in destinos:
                for x in (d.elts if isinstance(d, ast.Tuple) else [d]):
                    x = x.value if isinstance(x, ast.Subscript) else x
                    if propio(x) in estado:
                        salida.add(propio(x))
        return salida
    for nombre, m in metodos.items():
        if nombre != "__init__":
            modifica[nombre] = cambios(m)
    variables = set().union(*modifica.values()) if modifica else set()

    def recorre(nodo, metodo, protegido, bucle, condicional):
        for hijo in ast.iter_child_nodes(nodo):
            prot, buc, cond = protegido, bucle, condicional
            if isinstance(hijo, ast.With) and any(propio(i.context_expr) in guardas for i in hijo.items):
                prot = True
                dentro_de[metodo] = True
            elif isinstance(hijo, ast.While):
                buc, cond = hijo, None
            elif isinstance(hijo, ast.If):
                cond = hijo
            if isinstance(hijo, ast.Call) and isinstance(hijo.func, ast.Attribute):
                quien, que = propio(hijo.func.value), hijo.func.attr
                if quien in guardas and que in ("wait", "wait_for"):
                    esperan.setdefault(quien, []).append((metodo, bucle, hijo.lineno))
                    if que == "wait" and bucle is None:
                        problemas.append((hijo.lineno, "%s: wait() %s. Tiene que ser while: al despertar hay que "
                                          "volver a mirar la condición" % (
                                              metodo, "dentro de un if" if condicional else "sin while")))
                    if not protegido:
                        problemas.append((hijo.lineno, "%s: wait() fuera del with (dará RuntimeError)" % metodo))
                elif quien in guardas and que in ("notify", "notify_all"):
                    notifican.add(metodo)
                    if not protegido:
                        problemas.append((hijo.lineno, "%s: %s() fuera del with (dará RuntimeError)" % (metodo, que)))
                    if que == "notify" and quien in condiciones:
                        sueltos.append((hijo.lineno, metodo, quien))
                elif quien in cerrojos and que == "acquire":
                    dentro_de[metodo] = manual[metodo] = True
                elif protegido and ast.unparse(hijo.func) in ("time.sleep", "sleep"):
                    problemas.append((hijo.lineno, "%s: sleep() con el mutex cogido: nadie más puede entrar" % metodo))
            if (propio(hijo) in variables and not protegido and metodo not in manual
                    and not metodo.startswith("_")):
                sin_mutex.setdefault((metodo, propio(hijo)), hijo.lineno)
            recorre(hijo, metodo, prot, buc, cond)
    sueltos, sin_mutex, manual = [], {}, {}
    for nombre, m in metodos.items():
        if nombre != "__init__":
            recorre(m, nombre, False, None, None)
    for (metodo, attr), linea in sin_mutex.items():
        problemas.append((linea, "%s: usa self.%s fuera del «with» del mutex" % (metodo, attr)))

    # Llamar a otro método que también coge el mismo Lock
    if "Lock" in cerrojos.values():
        for nombre, m in metodos.items():
            for w in [n for n in ast.walk(m) if isinstance(n, ast.With)
                      and any(propio(i.context_expr) in guardas for i in n.items)]:
                for c in llamadas(w):
                    otro = propio(c.func)
                    if otro in metodos and dentro_de.get(otro):
                        problemas.append((c.lineno, "%s: llama a self.%s() con el Lock cogido y %s lo vuelve a "
                                          "pedir: se bloquea a sí misma" % (nombre, otro, otro)))
                for otro in [n for n in ast.walk(w) if isinstance(n, ast.With) and n is not w
                             and any(propio(i.context_expr) in guardas for i in n.items)]:
                    problemas.append((otro.lineno, "%s: un with del mutex dentro de otro: se bloquea a sí misma" % nombre))

    # Condiciones que nadie puede hacer cambiar
    if esperan and not notifican:
        problemas.append((clase.lineno, "Hay wait() y nadie hace notify_all(): las hebras no despertarán"))
    elif esperan:
        for quien, lista in esperan.items():
            for metodo, bucle, linea in lista:
                if bucle is None:
                    continue
                # Basta con que avise uno: cambiar un atributo no siempre deja pasar a alguien
                mira = sorted({propio(x) for x in ast.walk(bucle.test)} & variables)
                autores = sorted({n for n, v in modifica.items() if v & set(mira)})
                if autores and not set(autores) & notifican:
                    problemas.append((linea, "%s espera por self.%s, pero quien lo cambia (%s) no hace "
                                      "notify_all()" % (metodo, ", self.".join(mira), ", ".join(autores))))
        for linea, metodo, quien in sueltos:
            distintos = {ast.dump(b.test) for _, b, _ in esperan.get(quien, []) if b is not None}
            if len(distintos) > 1:
                problemas.append((linea, "%s: notify() puede despertar a la hebra equivocada, porque en self.%s se "
                                  "espera por motivos distintos. Usa notify_all()" % (metodo, quien)))
    for c, mutex in condiciones.items():
        if mutex is None and "Lock" in cerrojos.values():
            problemas.append((metodos["__init__"].lineno, "self.%s = Condition() no usa tu Lock: pon Condition(self.%s)"
                              % (c, next(iter(cerrojos)))))
    return problemas


def revisa_programa(arbol):
    """Fallos al crear las hebras (Enero 2022): sin start() o con un monitor para cada una."""
    problemas = []
    hebras = {"Thread", "Process"} | {c.name for c in ast.walk(arbol) if isinstance(c, ast.ClassDef) and any(
        ast.unparse(b).split(".")[-1] in ("Thread", "Process") for b in c.bases)}
    crea = [c for c in llamadas(arbol) if ast.unparse(c.func).split(".")[-1] in hebras]
    arranca = any(isinstance(c.func, ast.Attribute) and c.func.attr == "start" for c in llamadas(arbol))
    if crea and not arranca:
        problemas.append((crea[0].lineno, "Se crean hebras y no se llama a start(): no se ejecutan nunca"))
    for bucle in [n for n in ast.walk(arbol) if isinstance(n, (ast.For, ast.ListComp))]:
        for c in llamadas(bucle):
            nombre = ast.unparse(c.func).split(".")[-1]
            if re.match(r"(Manager|Monitor|Gestor)", nombre) and nombre[0].isupper():
                problemas.append((c.lineno, "%s() dentro de un bucle: cada hebra tendría su propio monitor y no "
                                  "se sincronizarían. Créalo una vez, antes" % nombre))
            if isinstance(c.func, ast.Attribute) and c.func.attr == "join" and any(
                    isinstance(x.func, ast.Attribute) and x.func.attr == "start"
                    and ast.unparse(x.func.value) == ast.unparse(c.func.value) for x in llamadas(bucle)):
                problemas.append((c.lineno, "start() y join() en el mismo bucle: las hebras van de una en una"))
    return problemas


def revisa(texto, nombre="monitor.py"):
    try:
        arbol = ast.parse(texto, nombre)
    except SyntaxError as e:
        return [(e.lineno or 0, "Error de sintaxis: %s" % e.msg)]
    problemas = revisa_programa(arbol)
    for clase in [n for n in ast.walk(arbol) if isinstance(n, ast.ClassDef)]:
        problemas += revisa_clase(clase)
    return sorted(set(problemas))


# ---------------------------------------------------------------------------
# 2. PRUEBAS CON HEBRAS (cada una se ejecuta en un proceso aparte)
# ---------------------------------------------------------------------------
class Fallo(Exception):
    pass


class NoAplica(Exception):
    pass


def espera(condicion, segundos=3.0):
    limite = time.time() + segundos
    while time.time() < limite:
        if condicion():
            return True
        time.sleep(0.005)
    return condicion()


def lanza(f, *args):
    h = threading.Thread(target=f, args=args, daemon=True)
    h.start()
    return h


def carga(ruta):
    """Importa el fichero con su carpeta en el path, para que encuentre Eventos, Logger..."""
    carpeta = os.path.dirname(os.path.abspath(ruta))
    sys.path.insert(0, carpeta)
    os.chdir(carpeta)
    spec = importlib.util.spec_from_file_location("monitor_del_alumno", os.path.abspath(ruta))
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def eventos(modulo):
    """El Enum Evento, venga de «import Eventos» o de «from Eventos import Evento»."""
    for origen in [modulo, getattr(modulo, "Eventos", None), sys.modules.get("Eventos")]:
        ev = getattr(origen, "Evento", None)
        if ev is not None and hasattr(ev, "SEVERO"):
            return ev
    raise Fallo("No encuentro Evento.SEVERO: ¿está Eventos.py en la misma carpeta?")


class Banco(object):
    """Un GestorEventos y las operaciones para probarlo."""

    def __init__(self, modulo):
        clases = [c for c in vars(modulo).values() if inspect.isclass(c) and hasattr(c, "notificarEvento")]
        self.m, self.ev = clases[0](), eventos(modulo)

    def llama(self, metodo, *args):
        f = getattr(self.m, metodo)
        return f(*args[:len(inspect.signature(f).parameters)])

    def notifica(self, tipo, id="n"):
        """Lanza la hebra. Quien use el resultado mira is_alive() para saber si está bloqueada."""
        return lanza(self.llama, "notificarEvento", getattr(self.ev, tipo), id)

    def entra(self, tipo, id="n"):
        h = self.notifica(tipo, id)
        if not espera(lambda: not h.is_alive()):
            raise Fallo("notificarEvento(%s) se bloquea sin que nadie esté procesando" % tipo)

    def procesa(self, id="p"):
        return lanza(self.llama, "esperarEventos", id)

    def empieza(self):
        """Deja al monitor procesando un severo."""
        self.entra("SEVERO")
        h = self.procesa()
        if not espera(lambda: not h.is_alive()):
            raise Fallo("Hay un SEVERO y esperarEventos sigue bloqueado")

    def termina(self):
        self.llama("finComprobar", "p")

    def metodo(self, patron):
        for n in dir(self.m):
            if re.search(patron, n, re.I) and callable(getattr(self.m, n)) and not n.startswith("__"):
                if not inspect.signature(getattr(self.m, n)).parameters:
                    return n
        return None


def sigue(h, segundos=0.15):
    h.join(segundos)
    return h.is_alive()


def p_umbral(mod):
    "3 leves arrancan el procesado; 1 y 2, no"
    b = Banco(mod)
    h = b.procesa()
    for i in range(1, 11):
        if not sigue(h):
            break
        b.entra("LEVE")
        espera(lambda: not h.is_alive(), 0.2)
    if h.is_alive():
        raise Fallo("Ni con 10 LEVES despierta esperarEventos")
    return "" if i - 1 == 3 else "tu umbral es de %d leves" % (i - 1)


def p_severo(mod):
    "1 severo arranca el procesado"
    b = Banco(mod)
    h = b.procesa()
    if not sigue(h):
        raise Fallo("esperarEventos no espera aunque no haya eventos")
    b.entra("SEVERO")
    if not espera(lambda: not h.is_alive()):
        raise Fallo("Con un SEVERO, esperarEventos no despierta (¿falta notify_all?)")


def p_bloqueo(mod):
    "notificarEvento espera mientras se procesa y sigue al terminar"
    b = Banco(mod)
    b.empieza()
    hs = [b.notifica("LEVE", "n%d" % i) for i in range(4)]
    if not all(sigue(h, 0.05) for h in hs):
        raise Fallo("notificarEvento no se bloquea mientras se procesa")
    b.termina()
    if not espera(lambda: not any(h.is_alive() for h in hs)):
        raise Fallo("Después de finComprobar quedan %d de 4 hebras dormidas: usa notify_all()" % sum(
            h.is_alive() for h in hs))


def p_reinicio(mod):
    "al procesar un severo se reinician los leves"
    b = Banco(mod)
    b.entra("LEVE")
    b.entra("LEVE")
    b.empieza()
    b.termina()
    b.entra("LEVE")
    if not sigue(b.procesa()):
        raise Fallo("Tras un severo quedan leves de antes: con uno más ya procesa")


def p_aviso(mod):
    "AVISO: se cuentan todos, no arrancan el procesado y nEventosAviso reinicia"
    b = Banco(mod)
    if not hasattr(b.ev, "AVISO"):
        raise NoAplica("Eventos.py no tiene AVISO" if b.metodo("aviso") else "")
    metodo = b.metodo("aviso")
    if not metodo and "AVISO" not in inspect.getsource(mod):
        raise NoAplica("")
    if not metodo:
        raise Fallo("Tu monitor trata el AVISO, pero ningún método sin argumentos con «aviso» en el nombre")
    h = b.procesa()
    hs = [lanza(lambda: [b.llama("notificarEvento", b.ev.AVISO, "a") for _ in range(50)]) for _ in range(8)]
    if not espera(lambda: not any(x.is_alive() for x in hs), 8):
        raise Fallo("Las hebras que notifican AVISO se quedan bloqueadas")
    nota = "" if sigue(h, 0.1) else "tus avisos arrancan el procesado: bien solo si lo pide el enunciado"
    n = getattr(b.m, metodo)()
    if n != 400:
        raise Fallo("%s() devuelve %r y se han notificado 400" % (metodo, n))
    n = getattr(b.m, metodo)()
    if n != 0:
        raise Fallo("La segunda llamada a %s() devuelve %r: no reinicia el contador" % (metodo, n))
    return nota


def p_pendientes(mod):
    "pendientes: cuenta los severos y leves bloqueados"
    b = Banco(mod)
    sev, lev, todos = b.metodo(r"sever.*pend|pend.*sever"), b.metodo(r"lev.*pend|pend.*lev"), None
    if not sev and not lev:
        todos = b.metodo("pend")
        if not todos:
            raise NoAplica("")
    b.empieza()
    hs = [b.notifica(t, "n%d" % i) for i, t in enumerate(["LEVE", "SEVERO", "LEVE", "LEVE", "SEVERO"])]
    time.sleep(0.2)
    if not all(h.is_alive() for h in hs):
        raise Fallo("Mientras se procesa hay hebras que no se bloquean")

    def mira(cuando, severos, leves):
        for nombre, bien in ((sev, severos), (lev, leves)):
            if nombre and getattr(b.m, nombre)() != bien:
                raise Fallo("%s: %s() devuelve %r y son %d" % (cuando, nombre, getattr(b.m, nombre)(), bien))
        if todos:
            r = getattr(b.m, todos)()
            if r not in (severos + leves, (severos, leves), [severos, leves]) and not (
                    isinstance(r, dict) and sorted(r.values()) == sorted((severos, leves))):
                raise Fallo("%s: %s() devuelve %r y son %d severos y %d leves" % (cuando, todos, r, severos, leves))
    mira("Con 2 severos y 3 leves esperando", 2, 3)
    b.termina()
    espera(lambda: not any(h.is_alive() for h in hs))
    p = b.procesa()                             # si cuenta lo acumulado, al procesar queda a 0
    if not espera(lambda: not p.is_alive()):
        raise Fallo("Al terminar quedan eventos registrados y nadie los puede procesar")
    mira("Cuando ya no espera nadie", 0, 0)


class CerrojoVigilado(object):
    """Lock que apunta quién lo suelta. La última vez que una hebra lo suelta es cuando sale del monitor."""

    def __init__(self, real, registro):
        self.real, self.registro = real, registro

    def acquire(self, *a, **k):
        return self.real.acquire(*a, **k)

    def release(self):
        self.registro.append(threading.current_thread())
        self.real.release()

    def locked(self):
        return self.real.locked()

    def __enter__(self):
        return self.acquire()

    def __exit__(self, *a):
        self.release()


class CerrojoVigiladoR(CerrojoVigilado):
    def _release_save(self):
        self.registro.append(threading.current_thread())
        return self.real._release_save()

    def _acquire_restore(self, x):
        self.real._acquire_restore(x)

    def _is_owned(self):
        return self.real._is_owned()


def p_prioridad(ruta):
    "prioridad: los severos pendientes entran antes que los leves"
    registro, lock, rlock = [], threading.Lock, threading.RLock
    threading.Lock = lambda: CerrojoVigilado(lock(), registro)
    threading.RLock = lambda: CerrojoVigiladoR(rlock(), registro)
    try:
        mod = carga(ruta)
        gestores = [Banco(mod) for _ in range(12)]
    finally:
        threading.Lock, threading.RLock = lock, rlock
    for vuelta, b in enumerate(gestores):
        b.empieza()
        tipos = ["LEVE", "LEVE", "SEVERO", "LEVE", "SEVERO"] if vuelta % 2 else ["LEVE", "SEVERO", "LEVE"]
        hs = []
        for i, t in enumerate(tipos):               # de una en una: los leves llegan antes
            antes = len(registro)
            hs.append((t, b.notifica(t, "n%d" % i)))
            espera(lambda: len(registro) > antes)
        time.sleep(0.02)
        b.termina()
        if not espera(lambda: not any(h.is_alive() for _, h in hs)):
            raise Fallo("Quedan hebras dormidas (%s): el severo tiene que hacer notify_all() al entrar" % ", ".join(
                t for t, h in hs if h.is_alive()))
        ultima = {id(h): i for i, h in enumerate(registro)}
        orden = [t for t, h in sorted(hs, key=lambda x: ultima[id(x[1])])]
        if "SEVERO" in orden[orden.index("LEVE"):]:
            raise Fallo("Con %s esperando, entran en este orden: %s" % (", ".join(tipos), ", ".join(orden)))


def p_fin(mod):
    "fin de sistema: despierta al procesador"
    b = Banco(mod)
    metodo = b.metodo(r"^(fin|finaliz|termin|acab).*sist")
    if not metodo:
        raise NoAplica("")
    h = b.procesa()
    if not sigue(h):
        raise Fallo("esperarEventos no espera aunque no haya eventos")
    getattr(b.m, metodo)()
    if not espera(lambda: not h.is_alive()):
        raise Fallo("%s() no despierta al procesador" % metodo)


def p_carga(mod):
    "20 hebras a la vez, sin bloqueos"
    b, fin = Banco(mod), threading.Event()

    def procesador():
        while not fin.is_set():
            b.llama("esperarEventos", "p")
            time.sleep(0.001)
            b.llama("finComprobar", "p")
    lanza(procesador)

    def notificador(i):
        for k in range(25):
            b.llama("notificarEvento", b.ev.SEVERO if (i + k) % 5 == 0 else b.ev.LEVE, "n%d" % i)
    hs = [lanza(notificador, i) for i in range(20)]
    if not espera(lambda: not any(h.is_alive() for h in hs), 10):
        raise Fallo("%d de 20 hebras no terminan: hay un interbloqueo" % sum(h.is_alive() for h in hs))
    fin.set()


def monitor_iris(mod):
    clases = [c for c in vars(mod).values() if inspect.isclass(c) and hasattr(c, "set_iri")]
    return clases[0]()


def p_iris(mod):
    "get_pendiente: False si es nueva y True si ya se recibió"
    m = monitor_iris(mod)
    if not hasattr(m, "get_pendiente"):
        raise Fallo("Falta el método get_pendiente")
    antes = m.get_pendiente("ex:a")
    m.set_iri("ex:a")
    if (antes, m.get_pendiente("ex:a"), m.get_pendiente("ex:b")) != (False, True, False):
        raise Fallo("get_pendiente da %s antes de recibirla, %s después y %s con otra distinta" % (
            antes, m.get_pendiente("ex:a"), m.get_pendiente("ex:b")))
    if not any("iris_recibido" in a for a in vars(m)):
        return "el enunciado pide que la variable se llame iris_recibido"


def saca_iri(m):
    f = m.get_iri
    return f(*["w"] * len([p for p in inspect.signature(f).parameters.values() if p.default is p.empty]))


def p_iris_repetidas(mod):
    "una IRI repetida no se procesa dos veces, tampoco si llega a la vez"
    m = monitor_iris(mod)
    if not hasattr(m, "get_iri"):
        raise NoAplica("no hay get_iri")
    hs = [lanza(lambda: [m.set_iri("ex:%d" % i) for i in range(50)]) for _ in range(8)]
    if not espera(lambda: not any(h.is_alive() for h in hs)):
        raise Fallo("set_iri se bloquea (¿llama a get_pendiente con el Lock cogido?)")
    sacadas = []

    def saca():
        while True:
            sacadas.append(saca_iri(m))
    lanza(saca)
    espera(lambda: len(sacadas) > 50, 1)
    if len(sacadas) != 50:
        raise Fallo("Se envían 50 IRIs distintas, repetidas por 8 hebras, y los workers reciben %d%s" % (
            len(sacadas), ": set_iri encola también las repetidas" if len(sacadas) > 50 else ""))


GESTOR = [p_severo, p_umbral, p_bloqueo, p_reinicio, p_aviso, p_pendientes, p_prioridad, p_fin, p_carga]
IRIS = [p_iris, p_iris_repetidas]


def interno(nombre, ruta):
    """Se ejecuta en el proceso hijo. Protocolo: última línea  ESTADO|texto."""
    prueba, salida = globals()[nombre], sys.stdout
    sys.stdout = io.StringIO()                  # los print del alumno no interesan aquí
    try:
        r = "BIEN|" + (prueba(ruta if nombre == "p_prioridad" else carga(ruta)) or "")
    except NoAplica as e:
        r = "NO|" + str(e)
    except Fallo as e:
        r = "MAL|" + str(e)
    except ModuleNotFoundError as e:
        r = "MAL|Falta el módulo %s: pon %s.py en la misma carpeta (o instálalo con pip)" % (e.name, e.name)
    except Exception as e:
        r = "MAL|%s: %s" % (type(e).__name__, e)
    salida.write("\n" + r.replace("\n", " ") + "\n")
    salida.flush()
    os._exit(0)                                 # sin esperar a las hebras que hayan quedado dormidas


def ejecuta(prueba, ruta):
    try:
        p = subprocess.run([sys.executable, "-X", "utf8", os.path.abspath(__file__), "--interno", prueba.__name__,
                            os.path.abspath(ruta)], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=LIMITE)
    except subprocess.TimeoutExpired:
        return "MAL", "Se queda bloqueado (más de %d s): hay un interbloqueo" % LIMITE
    lineas = [l for l in p.stdout.split("\n") if re.match(r"(BIEN|MAL|NO)\|", l)]
    if not lineas:
        return "MAL", "No se pudo ejecutar: " + (p.stderr.strip().split("\n") or [""])[-1]
    return tuple(lineas[-1].split("|", 1))


def comprueba(ruta):
    """Número de fallos. Escribe el informe."""
    with open(ruta, encoding="utf-8-sig") as f:
        texto = f.read()
    titulo("CÓDIGO DE " + os.path.basename(ruta))
    problemas = revisa(texto, ruta)
    for linea, p in problemas:
        aviso("Línea %d. %s" % (linea, p))
    if not problemas:
        correcto("Sin fallos conocidos")
    if any("Error de sintaxis" in p for _, p in problemas):
        return 1
    metodos = {m.name for n in ast.walk(ast.parse(texto)) if isinstance(n, ast.ClassDef)
               for m in n.body if isinstance(m, ast.FunctionDef)}
    pruebas = GESTOR if "notificarEvento" in metodos else IRIS if "set_iri" in metodos else []
    fallos, saltadas = len(problemas), []
    if not pruebas:
        print("   No es un GestorEventos ni un Monitor de IRIs: no hay pruebas con hebras para él.")
        return fallos
    titulo("PRUEBAS CON HEBRAS")
    with ThreadPoolExecutor(3) as ex:
        resultados = list(ex.map(lambda p: ejecuta(p, ruta), pruebas))
    for prueba, (estado, detalle) in zip(pruebas, resultados):
        if prueba is p_prioridad and estado == "MAL" and "prioridad" not in texto.lower() and not re.search(
                r"sever\w*(pend|esper)|(pend|esper)\w*sever", texto, re.I):
            estado, detalle = "NO", ""          # la práctica normal no tiene por qué dar prioridad
        if estado == "NO":
            saltadas.append(prueba.__doc__.split(":")[0] + (" (%s)" % detalle if detalle else ""))
            continue
        fallos += estado == "MAL"
        marca = pinta("[OK]   ", "32") if estado == "BIEN" else pinta("[FALLO]", "31")
        print("   %s %s" % (marca, prueba.__doc__))
        if detalle:
            print("           " + detalle)
    if saltadas:
        print("   Sin probar, porque no lo tienes: " + "; ".join(saltadas))
    return fallos


def programa(ruta, segundos):
    """Ejecuta el programa principal y avisa si no termina."""
    titulo("EJECUTANDO %s (como mucho %d s)" % (os.path.basename(ruta), segundos))
    carpeta = os.path.dirname(os.path.abspath(ruta))
    p = subprocess.Popen([sys.executable, "-X", "utf8", "-u", os.path.basename(ruta)], cwd=carpeta,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                         errors="replace")
    colgado, inicio = False, time.time()
    try:
        salida, errores = p.communicate(timeout=segundos)
    except subprocess.TimeoutExpired:
        colgado = True
        p.kill()
        salida, errores = p.communicate()
    for linea in salida.strip().split("\n")[-6:]:
        print("   | " + linea)
    if errores.strip():
        aviso("Hay errores: " + errores.strip().split("\n")[-1])
    if colgado:
        aviso("No termina: alguna hebra sigue dormida en un wait(). Lo normal es que sea el procesador, "
              "esperando eventos que ya no van a llegar. Se arregla con:  monitor_ayuda.py --fin")
        return 1
    if p.returncode or errores.strip():
        return 1
    correcto("Termina solo en %.1f s" % (time.time() - inicio))
    return 0


def main(argumentos=None):
    p = argparse.ArgumentParser(description="Comprobador de monitores")
    p.add_argument("fichero", nargs="?", help="el .py con el monitor")
    p.add_argument("--programa", help="programa principal: comprueba que termina")
    p.add_argument("--espera", type=int, default=30, help="segundos para --programa (30)")
    p.add_argument("--interno", nargs=2, help=argparse.SUPPRESS)
    a = p.parse_args(argumentos)
    if a.interno:
        interno(*a.interno)
    try:
        for ruta in (a.fichero, a.programa):
            if ruta and not os.path.isfile(ruta):
                raise ErrorMonitor("No existe el fichero %s" % ruta)
        if not a.fichero and not a.programa:
            raise ErrorMonitor("Indica el fichero del monitor. Por ejemplo:  python comprobar_monitor.py "
                               "GestorEventos.py")
        fallos = comprueba(a.fichero) if a.fichero else 0
        if a.programa:
            fallos += programa(a.programa, a.espera)
        return 1 if fallos else 0
    except ErrorMonitor as e:
        aviso(str(e))
        return 2


if __name__ == "__main__":
    sys.exit(main())
