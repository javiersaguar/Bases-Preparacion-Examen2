# -*- coding: utf-8 -*-
"""
ASISTENTE DE MONITORES (ejercicio 3 del examen práctico y problemas de concurrencia)

    python monitor_ayuda.py                              menú
    python monitor_ayuda.py --base p5/GestorEventos.py   usa los nombres de TU práctica

Sin preguntas:
    python monitor_ayuda.py --base GestorEventos.py --aviso                       Enero 2026
    python monitor_ayuda.py --base GestorEventos.py --pendientes --prioridad      Julio 2026
    python monitor_ayuda.py --ver puente                 enseña un monitor del catálogo

Genera un GestorEventos completo con lo que pida el enunciado, marcando cada cambio con # NUEVO.
Escribe en un fichero aparte (GestorEventos_examen.py): el enunciado pide entregar la práctica
original y un fichero adicional. Nunca pisa el tuyo.
Después, pásale  comprobar_monitor.py  para ver que funciona.

En cualquier pregunta:  <  cancela y vuelve al menú,  q  sale.
Solo usa la biblioteca estándar.
"""
import argparse
import ast
import glob
import os
import re
import sys

__version__ = "1.0"
AQUI = os.path.dirname(os.path.abspath(__file__))
CATALOGO = os.path.join(AQUI, "monitores")
SALIDA = "GestorEventos_examen.py"

for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(encoding="utf-8", errors="replace")
COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
if COLOR and os.name == "nt":
    os.system("")


class ErrorMonitor(Exception):
    """Problema que se le explica al usuario, sin traza de Python."""


class Salir(Exception):
    pass


class Volver(Exception):
    pass


def pinta(texto, codigo):
    return "\033[%sm%s\033[0m" % (codigo, texto) if COLOR else texto


def titulo(texto):
    print("\n " + pinta(texto, "1;36"))


def aviso(texto):
    print("   " + pinta("[AVISO] " + texto, "33"))


def correcto(texto):
    print(" " + pinta("[OK] " + texto, "1;32"))


# ---------------------------------------------------------------------------
# NOMBRES DE LA PRÁCTICA DEL ALUMNO
# ---------------------------------------------------------------------------
class Estilo(object):
    """Cómo se llaman las cosas en la práctica. Los valores por defecto sirven si no hay base."""

    def __init__(self):
        self.mutex, self.cond = "_mutex", "_cond"
        self.leves, self.severo, self.procesando = "_nLeves", "_haySevero", "_procesando"
        self.evento = "Eventos.Evento"
        self.importa = ["import threading, Eventos"]
        self.clase = "GestorEventos"
        self.args = {"notificarEvento": ["evento", "id"], "esperarEventos": ["id"], "finComprobar": ["id"]}
        self.umbral = 3
        self.fin = None             # (método, atributo) si la práctica ya tiene fin de sistema
        self.avisos = []

    @property
    def prefijo(self):
        return re.match(r"_*", self.leves).group(0)


def propio(nodo):
    """self.x -> 'x'"""
    if isinstance(nodo, ast.Attribute) and isinstance(nodo.value, ast.Name) and nodo.value.id == "self":
        return nodo.attr
    return None


def lee_estilo(ruta):
    """Saca los nombres del GestorEventos de la práctica."""
    if os.path.isdir(ruta):
        ruta = os.path.join(ruta, "GestorEventos.py")
    if not os.path.exists(ruta):
        raise ErrorMonitor("No existe %s" % ruta)
    with open(ruta, encoding="utf-8-sig") as f:
        texto = f.read()
    try:
        arbol = ast.parse(texto, ruta)
    except SyntaxError as e:
        raise ErrorMonitor("%s tiene un error de sintaxis en la línea %s: %s" % (ruta, e.lineno, e.msg))
    clases = [n for n in arbol.body if isinstance(n, ast.ClassDef)
              and any(isinstance(m, ast.FunctionDef) and m.name == "notificarEvento" for m in n.body)]
    if not clases:
        raise ErrorMonitor("En %s no hay ninguna clase con el método notificarEvento" % ruta)
    e, clase = Estilo(), clases[0]
    e.clase = clase.name
    metodos = {m.name: m for m in clase.body if isinstance(m, ast.FunctionDef)}
    for nombre in e.args:
        if nombre in metodos:
            e.args[nombre] = [a.arg for a in metodos[nombre].args.args[1:]]
        else:
            e.avisos.append("Tu clase no tiene %s: uso el nombre de la plantilla" % nombre)
    hallados = {}
    for n in ast.walk(metodos.get("__init__", clase)):
        if not isinstance(n, (ast.Assign, ast.AnnAssign)):
            continue
        destino = propio(n.targets[0] if isinstance(n, ast.Assign) else n.target)
        if not destino or n.value is None:
            continue
        bajo = destino.lower()
        if isinstance(n.value, ast.Call):
            llamada = ast.unparse(n.value.func).split(".")[-1]
            if llamada in ("Lock", "RLock"):
                hallados.setdefault("mutex", destino)
            elif llamada == "Condition":
                hallados.setdefault("cond", destino)
        elif isinstance(n.value, ast.Constant):
            if n.value.value is False or n.value.value == 0:
                for clave, patron in (("leves", "lev"), ("severo", "sever"), ("procesando", "proces")):
                    if patron in bajo:
                        hallados.setdefault(clave, destino)
    for clave in ("mutex", "cond", "leves", "severo", "procesando"):
        if clave in hallados:
            setattr(e, clave, hallados[clave])
        else:
            e.avisos.append("No encuentro el atributo de «%s»: lo llamo self.%s" % (clave, getattr(e, clave)))
    for nombre, metodo in metodos.items():
        if re.match(r"(fin|finaliz|termin|acab)\w*sist", nombre, re.I):
            for n in ast.walk(metodo):
                if isinstance(n, ast.Assign) and propio(n.targets[0]) and ast.unparse(n.value) == "True":
                    e.fin = (nombre, propio(n.targets[0]))
    m = re.search(r"\b((?:\w+\.)*\w+)\.SEVERO\b", texto)
    if m:
        e.evento = m.group(1)
    importa = [ast.get_source_segment(texto, n) for n in arbol.body if isinstance(n, (ast.Import, ast.ImportFrom))]
    if importa:
        e.importa = importa
        if not any(re.search(r"^import .*\bthreading\b", i) for i in importa):
            e.importa = ["import threading"] + importa
    m = re.search(r"%s\s*>=\s*(\d+)" % re.escape(e.leves), texto)
    if m:
        e.umbral = int(m.group(1))
    if hallados.get("mutex") and "RLock" not in texto and re.search(r"Condition\(\s*\)", texto):
        e.avisos.append("Tu Condition() no usa el mutex: en la versión nueva va Condition(self.%s)" % e.mutex)
    return e


# ---------------------------------------------------------------------------
# GENERADOR
# ---------------------------------------------------------------------------
class Opciones(object):
    def __init__(self, **k):
        self.contadores = []        # [(TIPO, metodo, reinicia)]
        self.peso = {}              # TIPO -> cuántos leves vale
        self.sin_bloqueo = []       # tipos que no esperan aunque se esté procesando
        self.pendientes = False     # hebras bloqueadas en notificarEvento
        self.acumulados = False     # ... contando además lo registrado y aún sin procesar
        self.prioridad = False
        self.umbral = None
        self.ultimo = False
        self.maximo = False
        self.historial = False
        self.reiniciar = False
        self.fin = False
        self.__dict__.update(k)

    def tipos_nuevos(self):
        nuevos = []
        for t in [c[0] for c in self.contadores] + list(self.peso) + self.sin_bloqueo:
            if t not in ("SEVERO", "LEVE") and t not in nuevos:
                nuevos.append(t)
        return nuevos


def plural(tipo):
    t = tipo.lower()
    return (t + ("s" if t[-1] in "aeiou" else "es")).capitalize()


def metodo_de(tipo):
    return "nEventos" + tipo.lower().capitalize()


def genera(o, e=None):
    """Código del GestorEventos con las opciones pedidas."""
    e = e or Estilo()
    umbral, pre = o.umbral or e.umbral, e.prefijo
    ev, quien = e.args["notificarEvento"][0], (e.args["notificarEvento"] + ["None"])[1]
    esp = (e.args["esperarEventos"] + ["None"])[0]
    fin_c = (e.args["finComprobar"] + ["None"])[0]
    sev, lev = "%s.SEVERO" % e.evento, "%s.LEVE" % e.evento
    N = "   # NUEVO"
    fin = o.fin or e.fin                    # si la práctica ya lo tiene, se conserva
    metodo_fin, attr_fin = e.fin or ("finalizarSistema", pre + "finSistema")
    NF = "" if e.fin else N
    L = list(e.importa) + ["", "", "class %s():" % e.clase, ""]

    contadores, usados = [], set()
    for tipo, metodo, reinicia in o.contadores:
        attr = pre + ("n" if reinicia and tipo not in ("SEVERO", "LEVE") else "total") + plural(tipo)
        while attr in usados:
            attr += "2"
        usados.add(attr)
        contadores.append((tipo, metodo, reinicia, attr))
    necesita_pend = o.pendientes or o.prioridad
    pSev, pLev = pre + "severosPendientes", pre + "levesPendientes"
    regSev = pre + "severosRegistrados"

    # --- __init__ ---
    L += ["    def __init__(self):",
          "        self.%s = threading.Lock()" % e.mutex,
          "        self.%s = threading.Condition(self.%s)" % (e.cond, e.mutex),
          "",
          "        self.%s = 0" % e.leves,
          "        self.%s = False" % e.severo,
          "        self.%s = False" % e.procesando]
    estado = [(e.leves, "0"), (e.severo, "False")]          # lo que borra reiniciarTodo
    nuevos = []
    for tipo, metodo, reinicia, attr in contadores:
        nuevos.append((attr, "0", "%s notificados%s" % (tipo, "" if reinicia else ", nunca se reinicia")))
    if necesita_pend:
        nuevos.append((pSev, "0", "hebras con un SEVERO esperando en notificarEvento"))
    if o.pendientes:
        nuevos.append((pLev, "0", "hebras con un LEVE esperando en notificarEvento"))
    if o.acumulados:
        nuevos.append((regSev, "0", "SEVEROS registrados y aún sin procesar"))
    if o.maximo:
        nuevos.append((pre + "maxLeves", "0", "máximo de leves que se han llegado a acumular"))
    if o.ultimo:
        nuevos.append((pre + "ultimoProcesador", "None", "última hebra que empezó a procesar"))
    if o.historial:
        nuevos.append((pre + "historial", "[]", "(quién, tipo) en orden de llegada"))
    if fin and not e.fin:
        nuevos.append((attr_fin, "False", "ya no van a llegar más eventos"))
    if e.fin:
        L.append("        self.%s = False" % attr_fin)
    L += ["        self.%s = %s%s: %s" % (a, v, N, texto) for a, v, texto in nuevos]
    estado += [(a, v) for a, v, _ in nuevos if a not in (pSev, pLev, attr_fin)]

    # --- notificarEvento ---
    L += ["", "    def notificarEvento(self, %s):" % ", ".join(e.args["notificarEvento"]),
          "        with self.%s:" % e.mutex]
    if necesita_pend:
        L += ["            if %s == %s:%s: se cuenta ANTES de esperar" % (ev, sev, N),
              "                self.%s += 1" % pSev]
        if o.pendientes:
            L += ["            elif %s == %s:" % (ev, lev), "                self.%s += 1" % pLev]
        L.append("")
    cond = "self.%s" % e.procesando
    if o.prioridad:
        cond += " or (%s != %s and self.%s > 0)" % (ev, sev, pSev)
    if o.sin_bloqueo:
        libres = " and ".join("%s != %s.%s" % (ev, e.evento, t) for t in o.sin_bloqueo)
        cond = "%s and %s" % (libres, "(%s)" % cond if o.prioridad else cond)
    marca = N + (": un no severo cede el paso" if o.prioridad else "") if o.prioridad or o.sin_bloqueo else ""
    L += ["            while %s:%s" % (cond, marca), "                self.%s.wait()" % e.cond, ""]
    if necesita_pend:
        L += ["            if %s == %s:%s: ya no está esperando" % (ev, sev, N),
              "                self.%s -= 1" % pSev]
        if o.pendientes:
            L += ["            elif %s == %s:" % (ev, lev), "                self.%s -= 1" % pLev]
        L.append("")
    if o.historial:
        L.append("            self.%shistorial.append((%s, %s.name))%s" % (pre, quien, ev, N))

    def suma(tipo):
        return ["                self.%s += 1%s" % (c[3], N) for c in contadores if c[0] == tipo]
    maximo = ["                self.%smaxLeves = max(self.%smaxLeves, self.%s)%s" % (pre, pre, e.leves, N)]
    L += ["            if %s == %s:" % (ev, sev), "                self.%s = True" % e.severo]
    if o.acumulados:
        L.append("                self.%s += 1%s" % (regSev, N))
    L += suma("SEVERO") + ['                print(f"--- {%s} notifica: SEVERO")' % quien]
    for t in o.tipos_nuevos():
        L += ["            elif %s == %s.%s:%s" % (ev, e.evento, t, N)] + suma(t)
        if o.peso.get(t):
            L.append("                self.%s += %d%s: vale por %d leves" % (e.leves, o.peso[t], N, o.peso[t]))
            L += maximo if o.maximo else []
        L.append('                print(f"--- {%s} notifica: %s")' % (quien, t))
    L += ["            else:", "                self.%s += 1" % e.leves] + suma("LEVE")
    L += maximo if o.maximo else []
    L += ['                print(f"--- {%s} notifica: LEVE (acumulados: {self.%s})")' % (quien, e.leves), "",
          "            if self.%s or self.%s >= %d:%s" % (e.severo, e.leves, umbral,
                                                         N if umbral != e.umbral else ""),
          "                self.%s.notify_all()" % e.cond]
    if o.prioridad:
        L[-1] += "       # también despierta a los que cedían el paso al severo"

    # --- esperarEventos ---
    listo = "self.%s or self.%s >= %d" % (e.severo, e.leves, umbral)
    L += ["", "    def esperarEventos(self, %s):" % ", ".join(e.args["esperarEventos"]),
          "        with self.%s:" % e.mutex]
    if fin:
        L += ["            while not (%s or self.%s):%s" % (listo, attr_fin, NF),
              "                self.%s.wait()" % e.cond,
              "            if not (%s):%s" % (listo, "      # despertó porque se acaba el sistema" if e.fin
                                             else N + ": despertó porque se acaba el sistema"),
              "                return False", ""]
    else:
        L += ["            while not (%s):" % listo, "                self.%s.wait()" % e.cond, ""]
    L += ["            self.%s = True" % e.procesando,
          '            print(f">>> {%s} empieza a procesar (severo: {self.%s}, leves: {self.%s})")'
          % (esp, e.severo, e.leves),
          "            self.%s = 0" % e.leves, "            self.%s = False" % e.severo]
    if o.acumulados:
        L.append("            self.%s = 0%s" % (regSev, N))
    if o.ultimo:
        L.append("            self.%sultimoProcesador = %s%s" % (pre, esp, N))
    if fin:
        L.append("            return True%s" % NF)

    # --- finComprobar ---
    L += ["", "    def finComprobar(self, %s):" % ", ".join(e.args["finComprobar"]),
          "        with self.%s:" % e.mutex,
          '            print(f"<<< {%s} termina de procesar")' % fin_c,
          "            self.%s = False" % e.procesando,
          "            self.%s.notify_all()" % e.cond]

    # --- métodos nuevos ---
    def metodo(nombre, lineas, marca=N):
        return ["", "    def %s(self):%s" % (nombre, marca), "        with self.%s:" % e.mutex] + [
            "            " + l for l in lineas]
    for tipo, nombre, reinicia, attr in contadores:
        if reinicia:
            L += metodo(nombre, ["n = self.%s        # se guarda antes de ponerlo a 0" % attr,
                                 "self.%s = 0" % attr, "return n"])
        else:
            L += metodo(nombre, ["return self.%s" % attr])
    if o.pendientes:
        masS = " + self.%s" % regSev if o.acumulados else ""
        masL = " + self.%s" % e.leves if o.acumulados else ""
        L += metodo("nSeverosPendientes", ["return self.%s%s" % (pSev, masS)])
        L += metodo("nLevesPendientes", ["return self.%s%s" % (pLev, masL)])
        L += metodo("nEventosPendientes", ["# No llama a los otros dos: el Lock ya está cogido y se bloquearía",
                                           "return self.%s + self.%s%s%s" % (pSev, pLev, masS, masL)])
    if o.maximo:
        L += metodo("maxLevesAcumulados", ["return self.%smaxLeves" % pre])
    if o.ultimo:
        L += metodo("getUltimoProcesador", ["return self.%sultimoProcesador" % pre])
    if o.historial:
        L += metodo("getHistorial", ["return list(self.%shistorial)     # una copia: la lista sigue cambiando" % pre])
    if o.reiniciar:
        # Los pendientes no se tocan: esas hebras siguen dentro y descontarán al despertar
        L += metodo("reiniciarTodo", ["self.%s = %s" % x for x in estado])
    if fin:
        L += metodo(metodo_fin, ["self.%s = True" % attr_fin, "self.%s.notify_all()" % e.cond], NF)
    return "\n".join(L) + "\n"


def otros_ficheros(o, e=None):
    """Lo que hay que cambiar fuera del monitor: [(fichero, texto)]."""
    e, cambios = e or Estilo(), []
    if o.tipos_nuevos():
        lineas = ["class Evento(Enum):", "    SEVERO = 1", "    LEVE   = 2"]
        lineas += ["    %-6s = %d      # NUEVO" % (t, i) for i, t in enumerate(o.tipos_nuevos(), 3)]
        cambios.append(("Eventos.py", "\n".join(lineas)))
        lineas = ["nEvento = random.uniform(0, 5)", "if nEvento <= 1:", "    unEvento = Eventos.Evento.SEVERO"]
        for i, t in enumerate(o.tipos_nuevos(), 2):
            lineas += ["elif nEvento <= %d:      # NUEVO" % i, "    unEvento = Eventos.Evento.%s" % t]
        cambios.append(("NotificarEventos.py, dentro de run()",
                        "\n".join(lineas + ["else:", "    unEvento = Eventos.Evento.LEVE"])))
    if o.fin and not e.fin:
        cambios.append(("ProcesarEventos.py, en run(): en lugar del for", """\
while self.__monitor.esperarEventos(self.__name):      # NUEVO: False cuando acaba el sistema
    print(f"*** {self.__name} analizando sistema...")
    time.sleep(random.uniform(0, self.__retardo))
    self.__monitor.finComprobar(self.__name)"""))
        cambios.append(("Programa principal, después del join de los notificadores", """\
monitor.finalizarSistema()      # NUEVO: sin esto, el procesador se queda dormido y no termina
for t in procesar:
    t.join()"""))
    return cambios


def notas(o, e=None):
    """Lo que conviene escribir en la memoria o tener claro si preguntan."""
    n = []
    if o.pendientes and not o.acumulados:
        n.append("Pendiente = hebra bloqueada en notificarEvento mientras se procesa, que es lo que recuerda "
                 "el enunciado. Si quieren contar también lo ya registrado sin procesar, usa --acumulados.")
    if o.prioridad:
        n.append("Un LEVE no se queda dormido: el SEVERO, al entrar, siempre hace notify_all().")
        n.append("Si llegan severos sin parar, los leves pueden esperar mucho (inanición). Es lo que se pide.")
    if any(c[2] for c in o.contadores):
        n.append("Leer y reiniciar va en el mismo «with»: por separado se perderían los que lleguen en medio.")
    if any(c[0] not in ("SEVERO", "LEVE") for c in o.contadores) and not o.peso:
        n.append("El tipo nuevo solo se cuenta: no despierta al procesador ni suma como leve.")
    if not o.fin and not (e and e.fin):
        n.append("Si tu programa no termina nunca (el procesador se queda esperando), añade --fin.")
    return n


# ---------------------------------------------------------------------------
# «¿QUÉ IMPRIME ESTE PROGRAMA?»
# ---------------------------------------------------------------------------
def que_imprime(procesos, vueltas, hebras=False, compartido=False, cerrojo=False, join=True, inicial=0):
    """Resultado de n procesos o hebras que hacen contador += 1. Devuelve (padre, explicación)."""
    total = inicial + procesos * vueltas
    if not hebras and not compartido:
        return str(inicial), ("Cada proceso tiene su propia copia de la memoria: en cada hijo el contador llega "
                              "a %d, pero el padre sigue viendo %d. Hace falta multiprocessing.Value." % (
                                  inicial + vueltas, inicial))
    if not join:
        return "entre %d y %d" % (inicial, total), ("Sin join() el padre imprime sin esperar: puede salir "
                                                    "cualquier valor intermedio.")
    if cerrojo or procesos == 1:
        return str(total), "%d x %d incrementos%s. Con exclusión mutua no se pierde ninguno." % (
            procesos, vueltas, " + %d inicial" % inicial if inicial else "")
    minimo = inicial + min(vueltas, 2)
    return "como mucho %d" % total, (
        "contador += 1 es leer, sumar y escribir: dos a la vez pueden leer el mismo valor y se pierde un "
        "incremento. En el peor caso teórico queda en %d. Se arregla con un Lock%s." % (
            minimo, "" if hebras else " (o value.get_lock())"))


# ---------------------------------------------------------------------------
# CATÁLOGO
# ---------------------------------------------------------------------------
def catalogo():
    """{nombre: (título, ruta)} de los monitores resueltos."""
    salida = {}
    for ruta in sorted(glob.glob(os.path.join(CATALOGO, "*.py"))):
        with open(ruta, encoding="utf-8") as f:
            doc = ast.get_docstring(ast.parse(f.read())) or ""
        salida[os.path.splitext(os.path.basename(ruta))[0]] = (doc.split("\n")[0], ruta)
    return salida


def ver(nombre):
    monitores = catalogo()
    if nombre not in monitores:
        raise ErrorMonitor("No hay «%s». Hay: %s" % (nombre, ", ".join(monitores)))
    with open(monitores[nombre][1], encoding="utf-8") as f:
        print("\n" + f.read())
    print(" Está en %s: ábrelo o ejecútalo tal cual." % monitores[nombre][1])


RECETA = """
 CÓMO SE HACE CUALQUIER MONITOR
   1. Un atributo por cada cosa que haya que recordar (ocupado, cuántos hay, cuántos esperan, a quién le toca).
   2. Un Lock y una Condition(self.mutex). Todo método empieza por  with self.mutex:
   3. Por cada método que bloquea, escribe la frase «espera MIENTRAS ...» y cópiala en un  while ...: wait()
   4. Después del while, cambia el estado (ya tienes permiso).
   5. Quien cambie algo que otra hebra mira en su while, hace notify_all() antes de salir.
   Prioridad: contador de los preferentes que esperan (+1 antes del while, -1 después) y los demás lo miran.
   Alternancia: atributo con el último que pasó; solo importa si hay alguien esperando en el otro lado.
   Fin del sistema: un booleano en el while + notify_all(), y devolver False o None al salir por ese motivo.
"""


# ---------------------------------------------------------------------------
# MENÚ
# ---------------------------------------------------------------------------
def leer(mensaje, defecto=""):
    try:
        r = input("   %s%s: " % (mensaje, " [%s]" % defecto if defecto != "" else "")).strip()
    except (EOFError, KeyboardInterrupt):
        raise Salir()
    if r == "<":
        raise Volver()
    if r.lower() == "q":
        raise Salir()
    return r or str(defecto)


def si_no(mensaje, defecto=True):
    r = leer(mensaje + (" (S/n)" if defecto else " (s/N)")).lower()
    return defecto if not r else r[0] in "sy1"


def elige(mensaje, opciones, defecto=1):
    for i, o in enumerate(opciones, 1):
        print("     %2d) %s" % (i, o))
    while True:
        r = leer(mensaje, defecto)
        if r.isdigit() and 1 <= int(r) <= len(opciones):
            return int(r) - 1
        print("     Escribe un número del 1 al %d" % len(opciones))


def numero(mensaje, defecto):
    while True:
        r = leer(mensaje, defecto)
        if r.isdigit():
            return int(r)
        print("     Escribe un número")


PETICIONES = [
    "Tipo de evento AVISO con nEventosAviso(), que devuelve y reinicia   (Enero 2026)",
    "Otro tipo de evento nuevo, con su contador",
    "Contador total de SEVERO o LEVE",
    "Saber cuántos severos y leves están pendientes                      (Julio 2026 a)",
    "Prioridad a los severos pendientes                                  (Julio 2026 b)",
    "Cambiar cuántos leves hacen falta para procesar",
    "Que el procesador termine (fin de sistema)",
    "Máximo de leves acumulados",
    "Última hebra que procesó",
    "Historial de eventos",
    "Reiniciar todo el estado",
]


def pide_opciones(e):
    for i, p in enumerate(PETICIONES, 1):
        print("     %2d) %s" % (i, p))
    elegidas = [int(n) for n in re.findall(r"\d+", leer("¿Qué pide el enunciado? (varios: 4,5)"))]
    if not elegidas:
        raise Volver()
    o = Opciones()
    if 1 in elegidas:
        o.contadores.append(("AVISO", "nEventosAviso", True))
    if 2 in elegidas:
        tipo = re.sub(r"\W", "", leer("Nombre del tipo", "INFO")).upper()
        metodo = leer("Nombre del método", metodo_de(tipo))
        o.contadores.append((tipo, metodo, si_no("¿Ese método pone el contador a 0?")))
        peso = numero("¿Cuántos leves vale? (0 = solo se cuenta)", 0)
        if peso:
            o.peso[tipo] = peso
        if si_no("¿Entra aunque se esté procesando, sin bloquearse?", False):
            o.sin_bloqueo.append(tipo)
    if 3 in elegidas:
        tipo = ["SEVERO", "LEVE"][elige("¿Cuál?", ["SEVERO", "LEVE"])]
        o.contadores.append((tipo, leer("Nombre del método", metodo_de(tipo)),
                             si_no("¿Ese método pone el contador a 0?", False)))
    if 4 in elegidas:
        o.pendientes = True
        o.acumulados = si_no("¿Contar también los ya registrados que aún no se han procesado?", False)
    if 6 in elegidas:
        o.umbral = numero("¿Cuántos leves?", e.umbral)
    o.prioridad, o.fin, o.maximo = 5 in elegidas, 7 in elegidas, 8 in elegidas
    o.ultimo, o.historial, o.reiniciar = 9 in elegidas, 10 in elegidas, 11 in elegidas
    return o


def entrega(o, e, salida, forzar=False):
    codigo = genera(o, e)
    ast.parse(codigo)
    if os.path.exists(salida) and not forzar:
        raise ErrorMonitor("%s ya existe y no lo piso. Usa otro nombre con -o, o --forzar." % salida)
    with open(salida, "w", encoding="utf-8", newline="\n") as f:
        f.write(codigo)
    titulo("GESTOR DE EVENTOS")
    for linea in codigo.split("\n"):
        print(pinta(linea, "32") if "# NUEVO" in linea else linea)
    for fichero, texto in otros_ficheros(o, e):
        titulo("CAMBIA TAMBIÉN: " + fichero)
        print("\n".join("   " + l for l in texto.split("\n")))
    titulo("TEN EN CUENTA")
    for n in notas(o, e):
        print("   - " + n)
    correcto("Guardado en %s" % salida)
    print("   Compruébalo:  python %s %s" % (os.path.join(AQUI, "comprobar_monitor.py"), salida))


def op_gestor(base):
    e = Estilo()
    if not base:
        candidatos = [f for p in ("GestorEventos.py", "*/GestorEventos.py", "*/*/GestorEventos.py")
                      for f in sorted(glob.glob(p))]
        base = leer("Tu GestorEventos.py (vacío = nombres de la plantilla)", candidatos[0] if candidatos else "")
    if base:
        e = lee_estilo(base)
        for a in e.avisos:
            aviso(a)
        print("   Uso tus nombres: self.%s, self.%s, self.%s, self.%s, self.%s" % (
            e.mutex, e.cond, e.leves, e.severo, e.procesando))
    o = pide_opciones(e)
    salida = leer("Fichero de salida", SALIDA)
    entrega(o, e, salida, os.path.exists(salida) and si_no("%s ya existe. ¿Lo sustituyo?" % salida, False))


def op_catalogo():
    monitores = catalogo()
    nombres = list(monitores)
    ver(nombres[elige("¿Cuál?", ["%-22s %s" % (n, monitores[n][0]) for n in nombres])])


def op_imprime():
    hebras = elige("¿Qué crea el programa?", ["Procesos (multiprocessing)", "Hebras (threading)"]) == 1
    n = numero("¿Cuántos?", 4)
    vueltas = numero("¿Cuántos incrementos hace cada uno?", 100)
    inicial = numero("Valor inicial", 0)
    compartido = True if hebras else si_no("¿El contador es un Value o Array compartido?", False)
    cerrojo = si_no("¿Hay un Lock alrededor del incremento?", False) if compartido else False
    join = si_no("¿Hace join() antes de imprimir?")
    valor, explicacion = que_imprime(n, vueltas, hebras, compartido, cerrojo, join, inicial)
    correcto("Imprime: " + valor)
    print("   " + explicacion)


def menu(base=None):
    opciones = [("Modificar GestorEventos  (lo que cae en el examen)", lambda: op_gestor(base)),
                ("Catálogo de monitores resueltos  (puente, museo, lectores, IRIs...)", op_catalogo),
                ("Receta para hacer cualquier monitor", lambda: print(RECETA)),
                ("¿Qué imprime este programa?  (contador con procesos o hebras)", op_imprime)]
    while True:
        titulo("MENÚ DE CONCURRENCIA")
        try:
            opciones[elige("Opción  (< vuelve, q sale)", [o[0] for o in opciones])][1]()
        except Volver:
            continue
        except ErrorMonitor as e:
            aviso(str(e))
        except Salir:
            print()
            return


def main(argumentos=None):
    p = argparse.ArgumentParser(description="Asistente de monitores")
    p.add_argument("--base", help="tu GestorEventos.py, para usar sus nombres")
    p.add_argument("--aviso", action="store_true", help="tipo AVISO y nEventosAviso() (Enero 2026)")
    p.add_argument("--tipo", action="append", default=[], metavar="NOMBRE", help="otro tipo de evento con contador")
    p.add_argument("--total", action="append", default=[], metavar="TIPO", help="contador que no se reinicia")
    p.add_argument("--peso", action="append", default=[], metavar="TIPO=N", help="ese tipo vale por N leves")
    p.add_argument("--sin-bloqueo", action="append", default=[], metavar="TIPO")
    p.add_argument("--pendientes", action="store_true", help="severos y leves pendientes (Julio 2026 a)")
    p.add_argument("--acumulados", action="store_true", help="los pendientes incluyen lo registrado sin procesar")
    p.add_argument("--prioridad", action="store_true", help="los severos pasan antes (Julio 2026 b)")
    p.add_argument("--umbral", type=int, help="leves necesarios para procesar")
    for nombre, texto in (("maximo", "máximo de leves acumulados"), ("ultimo", "última hebra que procesó"),
                          ("historial", "lista de eventos"), ("reiniciar", "método reiniciarTodo"),
                          ("fin", "fin de sistema, para que el programa termine")):
        p.add_argument("--" + nombre, action="store_true", help=texto)
    p.add_argument("-o", "--salida", default=SALIDA)
    p.add_argument("--forzar", action="store_true", help="sustituye el fichero de salida si existe")
    p.add_argument("--ver", metavar="MONITOR", help="enseña un monitor del catálogo")
    p.add_argument("--lista", action="store_true", help="lista el catálogo")
    a = p.parse_args(argumentos)
    try:
        if a.lista:
            for n, (t, _) in catalogo().items():
                print("   %-22s %s" % (n, t))
            return 0
        if a.ver:
            ver(a.ver)
            return 0
        cont = [("AVISO", "nEventosAviso", True)] if a.aviso else []
        cont += [(t.upper(), metodo_de(t), True) for t in a.tipo]
        cont += [(t.upper(), "total" + plural(t), False) for t in a.total]
        o = Opciones(contadores=cont, peso={x.split("=")[0].upper(): int(x.split("=")[1]) for x in a.peso},
                     sin_bloqueo=[t.upper() for t in a.sin_bloqueo], umbral=a.umbral,
                     pendientes=a.pendientes or a.acumulados, acumulados=a.acumulados, prioridad=a.prioridad,
                     maximo=a.maximo, ultimo=a.ultimo, historial=a.historial, reiniciar=a.reiniciar, fin=a.fin)
        if not any(v for v in vars(o).values()):
            menu(a.base)
            return 0
        e = lee_estilo(a.base) if a.base else Estilo()
        for x in e.avisos:
            aviso(x)
        entrega(o, e, a.salida, a.forzar)
        return 0
    except (ErrorMonitor, ValueError, IndexError) as e:
        aviso(str(e))
        return 2


if __name__ == "__main__":
    sys.exit(main())
