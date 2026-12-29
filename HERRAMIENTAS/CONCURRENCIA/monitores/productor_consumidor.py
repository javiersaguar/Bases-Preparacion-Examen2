# -*- coding: utf-8 -*-
"""
PRODUCTOR Y CONSUMIDOR
Cola con un número limitado de huecos.

Quién espera:  productor -> si la cola está llena
               consumidor -> si la cola está vacía
Dos condiciones sobre el MISMO mutex: así cada notify() despierta solo a quien le sirve.
"""
import threading


class MonitorTampones():

    def __init__(self, capacidad):
        self.mutex = threading.Lock()
        self.noLleno = threading.Condition(self.mutex)
        self.noVacio = threading.Condition(self.mutex)
        self.capacidad = capacidad
        self.tampones = []

    def insertar(self, dato):
        with self.mutex:
            while len(self.tampones) == self.capacidad:
                self.noLleno.wait()
            self.tampones.append(dato)
            self.noVacio.notify()

    def extraer(self):
        with self.mutex:
            while len(self.tampones) == 0:
                self.noVacio.wait()
            dato = self.tampones.pop(0)     # pop(0): sale el más antiguo
            self.noLleno.notify()
            return dato


if __name__ == "__main__":
    monitor = MonitorTampones(2)

    def productor(id):
        for i in range(4):
            monitor.insertar("P%d-%d" % (id, i))
            print("Productor %d inserta %d" % (id, i))

    def consumidor(id):
        for _ in range(4):                  # en total se consume lo mismo que se produce
            print("Consumidor %d saca %s" % (id, monitor.extraer()))

    hebras = [threading.Thread(target=f, args=(i,)) for i in range(2) for f in (productor, consumidor)]
    for h in hebras:
        h.start()
    for h in hebras:
        h.join()
    print("Fin")
