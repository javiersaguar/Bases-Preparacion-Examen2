# -*- coding: utf-8 -*-
"""
LECTORES Y ESCRITORES
Varios lectores a la vez; un escritor siempre solo.

Quién espera:  lector -> si hay un escritor dentro
               escritor -> si hay alguien dentro
Los datos están fuera del monitor: se pide permiso, se usan y se avisa al terminar.
"""
import threading


class MonitorLectoresEscritores():

    def __init__(self, prioridadEscritores=False):
        self.mutex = threading.Lock()
        self.cond = threading.Condition(self.mutex)
        self.nLectores = 0                  # lectores leyendo ahora
        self.escribiendo = False
        self.escritoresEsperando = 0
        # Sin prioridad, un flujo continuo de lectores puede dejar a los escritores sin entrar nunca
        self.prioridadEscritores = prioridadEscritores

    def EmpezarLeer(self):
        with self.mutex:
            while self.escribiendo or (self.prioridadEscritores and self.escritoresEsperando > 0):
                self.cond.wait()
            self.nLectores += 1

    def TerminarLeer(self):
        with self.mutex:
            self.nLectores -= 1
            if self.nLectores == 0:         # solo el último puede desbloquear a un escritor
                self.cond.notify_all()

    def EmpezarEscribir(self):
        with self.mutex:
            self.escritoresEsperando += 1
            while self.escribiendo or self.nLectores > 0:
                self.cond.wait()
            self.escritoresEsperando -= 1
            self.escribiendo = True

    def TerminarEscribir(self):
        with self.mutex:
            self.escribiendo = False
            self.cond.notify_all()


if __name__ == "__main__":
    monitor, datos = MonitorLectoresEscritores(), {"valor": 0}

    def lector(id):
        for _ in range(3):
            monitor.EmpezarLeer()
            print("Lector %d lee %d" % (id, datos["valor"]))
            monitor.TerminarLeer()

    def escritor(id):
        for _ in range(3):
            monitor.EmpezarEscribir()
            datos["valor"] += 1
            print("Escritor %d escribe %d" % (id, datos["valor"]))
            monitor.TerminarEscribir()

    hebras = [threading.Thread(target=lector, args=(i,)) for i in range(3)]
    hebras += [threading.Thread(target=escritor, args=(i,)) for i in range(2)]
    for h in hebras:
        h.start()
    for h in hebras:
        h.join()
    print("Valor final:", datos["valor"], "(tiene que ser 6)")
