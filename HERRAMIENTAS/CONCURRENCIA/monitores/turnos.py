# -*- coding: utf-8 -*-
"""
TURNOS ROTATORIOS
n hebras numeradas de 0 a n-1 entran siempre en orden: 0, 1, 2, 0, 1, 2...

Quién espera:  la hebra id -> mientras turno != id
"""
import threading


class MonitorTurnos():

    def __init__(self, n):
        self.mutex = threading.Lock()
        self.cond = threading.Condition(self.mutex)
        self.n = n
        self.turno = 0

    def entrar(self, id):
        with self.mutex:
            while self.turno != id:
                self.cond.wait()

    def salir(self):
        with self.mutex:
            self.turno = (self.turno + 1) % self.n
            self.cond.notify_all()          # con notify() podría despertar a la que no le toca


if __name__ == "__main__":
    monitor, orden = MonitorTurnos(3), []

    def hebra(id):
        for _ in range(3):
            monitor.entrar(id)
            orden.append(id)
            monitor.salir()

    hebras = [threading.Thread(target=hebra, args=(i,)) for i in range(3)]
    for h in hebras:
        h.start()
    for h in hebras:
        h.join()
    print(orden, "Correcto" if orden == [0, 1, 2] * 3 else "MAL")
