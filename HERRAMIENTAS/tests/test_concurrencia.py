# -*- coding: utf-8 -*-
"""El generador da código correcto y el comprobador detecta los errores (con mutantes)."""
import contextlib
import glob
import io
import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

from comun import RAIZ
import comprobar_monitor as c
import monitor_ayuda as m

EVENTOS = "from enum import Enum\n\nclass Evento(Enum):\n    SEVERO = 1\n    LEVE = 2\n    AVISO = 3\n"
ENERO = m.Opciones(contadores=[("AVISO", "nEventosAviso", True)])
JULIO = m.Opciones(pendientes=True, prioridad=True)
TODO = m.Opciones(contadores=[("AVISO", "nEventosAviso", True), ("SEVERO", "totalSeveros", False)], fin=True,
                  pendientes=True, acumulados=True, prioridad=True, ultimo=True, maximo=True, historial=True,
                  reiniciar=True)


def iris():
    with open(os.path.join(m.CATALOGO, "iris.py"), encoding="utf-8") as f:
        return f.read()


class ConCarpeta(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        with open(os.path.join(self.tmp.name, "Eventos.py"), "w", encoding="utf-8") as f:
            f.write(EVENTOS)

    def fichero(self, codigo, nombre="monitor_prueba.py"):
        ruta = os.path.join(self.tmp.name, nombre)
        with open(ruta, "w", encoding="utf-8") as f:
            f.write(codigo)
        return ruta


class Generador(ConCarpeta):
    def test_soluciones_de_examen_correctas(self):
        casos = [(ENERO, {"p_pendientes", "p_fin"}), (JULIO, {"p_aviso", "p_fin"}), (TODO, set())]
        for i, (o, saltadas) in enumerate(casos):
            with self.subTest(opciones=vars(o)):
                codigo = m.genera(o)
                self.assertEqual(c.revisa(codigo), [])
                ruta = self.fichero(codigo, "g%d.py" % i)
                with ThreadPoolExecutor(3) as ex:
                    r = dict(zip([p.__name__ for p in c.GESTOR], ex.map(lambda p: c.ejecuta(p, ruta), c.GESTOR)))
                if o is ENERO:                  # la práctica sin prioridad deja pasar antes a los leves
                    self.assertEqual(r.pop("p_prioridad")[0], "MAL")
                self.assertEqual({k: v for k, v in r.items() if v[0] == "MAL"}, {})
                self.assertEqual({k for k, v in r.items() if v[0] == "NO"}, saltadas)

    def test_usa_los_nombres_de_la_practica(self):
        base = m.genera(m.Opciones()).replace("_mutex", "__cerrojo").replace("_cond", "__cv").replace(
            "_nLeves", "__leves").replace("_haySevero", "__severo").replace("_procesando", "__procesando").replace(
            "import threading, Eventos", "import threading\nfrom Eventos import Evento").replace(
            "Eventos.Evento", "Evento").replace(">= 3", ">= 5").replace("evento, id", "ev, quien").replace(
            "evento ==", "ev ==").replace("{id} notifica", "{quien} notifica")
        e = m.lee_estilo(self.fichero(base, "GestorEventos.py"))
        self.assertEqual((e.mutex, e.cond, e.leves, e.severo, e.procesando, e.evento, e.umbral, e.avisos),
                         ("__cerrojo", "__cv", "__leves", "__severo", "__procesando", "Evento", 5, []))
        nuevo = m.genera(JULIO, e)
        self.assertIn("self.__severosPendientes", nuevo)
        ruta = self.fichero(nuevo)
        for p in (c.p_umbral, c.p_pendientes, c.p_prioridad):
            self.assertEqual(c.ejecuta(p, ruta)[0], "BIEN", c.ejecuta(p, ruta))

    def test_conserva_el_fin_de_sistema_de_la_practica(self):
        base = m.genera(m.Opciones(fin=True)).replace("finalizarSistema", "terminarSistema").replace(
            "_finSistema", "_acabado").replace("# NUEVO", "#")
        e = m.lee_estilo(self.fichero(base, "GestorEventos.py"))
        self.assertEqual(e.fin, ("terminarSistema", "_acabado"))
        self.assertNotIn("# NUEVO", m.genera(m.Opciones(), e), "lo que ya estaba no es nuevo")
        nuevo = m.genera(JULIO, e)
        self.assertEqual(c.revisa(nuevo), [])
        self.assertEqual(m.otros_ficheros(JULIO, e), [])
        ruta = self.fichero(nuevo)
        for p in (c.p_fin, c.p_prioridad, c.p_carga):
            self.assertEqual(c.ejecuta(p, ruta)[0], "BIEN", c.ejecuta(p, ruta))

    def test_no_pisa_ficheros(self):
        ruta = self.fichero("mío")
        with self.assertRaises(m.ErrorMonitor), contextlib.redirect_stdout(io.StringIO()):
            m.entrega(ENERO, m.Estilo(), ruta)
        with open(ruta, encoding="utf-8") as f:
            self.assertEqual(f.read(), "mío")

    def test_peso_y_sin_bloqueo(self):
        o = m.Opciones(contadores=[("CRITICO", "nEventosCritico", True)], peso={"CRITICO": 2}, sin_bloqueo=["CRITICO"])
        codigo = m.genera(o)
        self.assertIn("while evento != Eventos.Evento.CRITICO and self._procesando:", codigo)
        self.assertIn("self._nLeves += 2", codigo)
        self.assertEqual(c.revisa(codigo), [])

    def test_menu(self):
        salida = os.path.join(self.tmp.name, "x.py")
        base = self.fichero(m.genera(m.Opciones()), "GestorEventos.py")
        with mock.patch("builtins.input", side_effect=["1", base, "4,5", "n", salida, "4", "1", "4", "100", "0", "n",
                                                       "s", "2", "3", "q"]), \
                contextlib.redirect_stdout(io.StringIO()) as texto:
            m.menu()
        with open(salida, encoding="utf-8") as f:
            self.assertEqual(f.read(), m.genera(JULIO))
        self.assertIn("Imprime: 0", texto.getvalue())


class Mutantes(ConCarpeta):
    """Cada error típico, metido a propósito, lo tiene que cazar su prueba."""

    def test_pruebas_con_hebras(self):
        ene, jul, iri = m.genera(ENERO), m.genera(JULIO), iris()
        fin = "            self._procesando = False\n            self._cond.notify_all()"
        casos = [
            ("finComprobar con notify", ene, fin, fin.replace("notify_all", "notify"), c.p_bloqueo),
            ("sin notify al llegar", ene, "self._nLeves >= 3:\n                self._cond.notify_all()",
             "self._nLeves >= 3:\n                pass", c.p_severo),
            ("notificar no espera", ene, "while self._procesando:\n                self._cond.wait()", "pass", c.p_bloqueo),
            ("no reinicia leves", ene, "            self._nLeves = 0\n            self._haySevero = False\n\n",
             "            self._haySevero = False\n\n", c.p_reinicio),
            ("aviso no reinicia", ene, "            self._nAvisos = 0\n            return n", "            return n", c.p_aviso),
            ("reinicia antes de leer", ene, "return n", "return self._nAvisos", c.p_aviso),
            ("pendientes tras el while", jul, "self._levesPendientes += 1", "pass", c.p_pendientes),
            ("no descuenta", jul, "self._levesPendientes -= 1", "pass", c.p_pendientes),
            ("sin prioridad", jul, " or (evento != Eventos.Evento.SEVERO and self._severosPendientes > 0)", "", c.p_prioridad),
            ("el severo no avisa", jul, "if self._haySevero or self._nLeves >= 3:", "if self._nLeves >= 3:", c.p_prioridad),
            ("getter que se autobloquea", jul, "return self._severosPendientes + self._levesPendientes",
             "return self.nSeverosPendientes() + self.nLevesPendientes()", None),
            ("encola repetidas", iri, "                return\n", "                pass\n", c.p_iris_repetidas),
            ("comprueba con otro método", iri, "if iri in self.iris_recibido:           #",
             "if self.get_pendiente(iri):           #", c.p_iris_repetidas),
            ("get_pendiente al revés", iri, "return iri in self.iris_recibido", "return iri not in self.iris_recibido", c.p_iris),
        ]
        encargos = []
        for i, (nombre, codigo, viejo, nuevo, prueba) in enumerate(casos):
            self.assertIn(viejo, codigo, nombre)
            mutado = codigo.replace(viejo, nuevo)
            if prueba is None:
                self.assertTrue(any("se bloquea a sí misma" in p for _, p in c.revisa(mutado)), nombre)
            else:
                encargos.append((nombre, prueba, self.fichero(mutado, "mut%d.py" % i)))
        with ThreadPoolExecutor(4) as ex:
            for (nombre, prueba, _), r in zip(encargos, ex.map(lambda x: c.ejecuta(x[1], x[2]), encargos)):
                with self.subTest(mutante=nombre):
                    self.assertEqual(r[0], "MAL", r)

    def test_revision_del_codigo(self):
        ene, iri = m.genera(ENERO), iris()
        for codigo, viejo, nuevo, pista in [
                (ene, "while self._procesando:", "if self._procesando:", "dentro de un if"),
                (ene, "notify_all()", "set()", "nadie hace notify_all"),
                (ene, "        with self._mutex:\n            n = self._nAvisos", "        if True:\n            n = self._nAvisos",
                 "fuera del «with»"),
                (ene, "threading.Condition(self._mutex)", "threading.Condition()", "no usa tu Lock"),
                (ene, "            self._procesando = True", "            time.sleep(1)\n            self._procesando = True", "sleep()"),
                (iri, "if iri in self.iris_recibido:           #", "if self.get_pendiente(iri):           #", "se bloquea a sí misma"),
                (iri, "            self.finalizado = True\n            self.hayIris.notify_all()",
                 "            self.finalizado = True\n        self.hayIris.notify_all()", "fuera del with"),
                ("import threading\nh = []\nfor i in range(3):\n    m = Manager()\n    h.append(threading.Thread(target=m.f))\n",
                 "", "", "su propio monitor"),
                ("import threading\nh = threading.Thread(target=print)\n", "", "", "start()"),
                ("for h in hs:\n    h.start()\n    h.join()\n", "", "", "de una en una")]:
            with self.subTest(pista=pista):
                self.assertIn(viejo, codigo)
                r = c.revisa(codigo.replace(viejo, nuevo) if viejo else codigo)
                self.assertTrue(any(pista in p for _, p in r), r)


class Catalogo(unittest.TestCase):
    def test_sin_avisos_y_terminan(self):
        rutas = sorted(glob.glob(os.path.join(m.CATALOGO, "*.py")))
        self.assertEqual(len(rutas), len(m.catalogo()))

        def corre(ruta):
            return subprocess.run([sys.executable, "-X", "utf8", ruta], capture_output=True, text=True,
                                  encoding="utf-8", timeout=20)
        with ThreadPoolExecutor(4) as ex:
            for ruta, r in zip(rutas, ex.map(corre, rutas)):
                with self.subTest(monitor=os.path.basename(ruta)):
                    self.assertEqual((r.returncode, r.stderr), (0, ""))
                    self.assertNotIn("MAL", r.stdout)
                    with open(ruta, encoding="utf-8") as f:
                        self.assertEqual(c.revisa(f.read()), [])

    def modulo(self, nombre):
        return c.carga(os.path.join(m.CATALOGO, nombre + ".py"))

    def test_museo_prioridad_y_aforo(self):
        sala, orden = self.modulo("museo").Manager(1), []
        sala.entrarSala()

        def entra(f, quien):
            f()
            orden.append(quien)
            sala.salirSala()
        normales = [c.lanza(entra, sala.entrarSala, "n") for _ in range(3)]
        c.time.sleep(0.05)
        jubilado = c.lanza(entra, sala.entrarSalaJubilado, "J")
        self.assertTrue(c.espera(lambda: sala.jubiladosEsperando == 1))
        self.assertEqual(orden, [])
        sala.salirSala()
        self.assertTrue(c.espera(lambda: not any(h.is_alive() for h in normales + [jubilado])))
        self.assertEqual(orden[0], "J")

    def test_museo_el_jubilado_no_deja_dormidos_a_los_demas(self):
        """Dos salen a la vez: entra el jubilado y tiene que avisar de que aún cabe otro."""
        for _ in range(20):
            sala = self.modulo("museo").Manager(2)
            sala.entrarSala()
            sala.entrarSala()
            hs = [c.lanza(sala.entrarSala), c.lanza(sala.entrarSalaJubilado)]
            self.assertTrue(c.espera(lambda: sala.jubiladosEsperando == 1))
            sala.salirSala()
            sala.salirSala()
            self.assertTrue(c.espera(lambda: not any(h.is_alive() for h in hs)))

    def test_puente_bloquear_norte(self):
        p = self.modulo("puente").MonitorPuente()
        p.entrarSur()
        p.bloquearNorte()
        norte = c.lanza(p.entrarNorte)
        self.assertTrue(c.espera(lambda: p.norteEsperando == 1))
        p.salirPuente()
        self.assertTrue(c.sigue(norte, 0.05))
        sur = c.lanza(p.entrarSur)              # dos seguidos del sur: el norte no cuenta, está bloqueado
        self.assertFalse(c.sigue(sur, 1))
        p.salirPuente()
        p.desbloquearNorte()
        self.assertFalse(c.sigue(norte, 1))

    def test_despegue_vip_sin_acaparar(self):
        g, orden = self.modulo("despegue").GestorDespegue(0.02), []

        def vuela(f, tipo):
            f()
            orden.append(tipo)
        hs = [c.lanza(vuela, f, t) for f, t in [(g.despegarAvion, "n")] * 3 + [(g.despegarAvionVIP, "V")] * 3]
        self.assertTrue(c.espera(lambda: not any(h.is_alive() for h in hs)))
        self.assertNotIn("VV", "".join(orden)[:-1])


class QueImprime(unittest.TestCase):
    def test_casos(self):
        self.assertEqual(m.que_imprime(4, 100)[0], "0")
        self.assertEqual(m.que_imprime(4, 100, compartido=True, cerrojo=True, inicial=5)[0], "405")
        self.assertEqual(m.que_imprime(4, 100, hebras=True, compartido=True)[0], "como mucho 400")
        self.assertEqual(m.que_imprime(2, 10, compartido=True, join=False)[0], "entre 0 y 20")


if __name__ == "__main__":
    unittest.main()
