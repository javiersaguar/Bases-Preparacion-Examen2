# -*- coding: utf-8 -*-
"""
BARRERA
Nadie sigue hasta que han llegado n hebras. Después se puede volver a usar.

Quién espera:  todas menos la última, mientras no cambie la vuelta
La vuelta hace falta para reutilizarla: con solo el contador, la primera hebra de la ronda
siguiente podría atrapar a las que aún no habían despertado de la anterior.
"""
import threading


class Barrera():

    def __init__(self, n):
        self.mutex = threading.Lock()
        self.cond = threading.Condition(self.mutex)
        self.n = n
        self.llegadas = 0
        self.vuelta = 0

    def esperar(self):
        with self.mutex:
            self.llegadas += 1
            if self.llegadas == self.n:
                self.llegadas = 0
                self.vuelta += 1
                self.cond.notify_all()
                return
            miVuelta = self.vuelta
            while self.vuelta == miVuelta:
                self.cond.wait()


if __name__ == "__main__":
    barrera = Barrera(3)

    def hebra(id):
        for fase in range(3):
            print("Hebra %d llega a la fase %d" % (id, fase))
            barrera.esperar()

    hebras = [threading.Thread(target=hebra, args=(i,)) for i in range(3)]
    for h in hebras:
        h.start()
    for h in hebras:
        h.join()
    print("Fin")
