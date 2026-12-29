# -*- coding: utf-8 -*-
"""
MONITOR DE IRIS SIN REPETIDAS (Enero 2025)
El manager entrega IRIs, los workers las recogen y ninguna se procesa dos veces.

a) iris_recibido guarda todas las que han llegado por set_iri (también las ya procesadas).
b) get_pendiente(iri) -> True si ya se había recibido.
c) set_iri comprueba y apunta en el MISMO «with». Si llamase a self.get_pendiente() se bloquearía
   a sí mismo (Lock no es reentrante); y si comprobase fuera, dos hebras podrían colar la misma.
"""
import threading


class Monitor():

    def __init__(self):
        self.mutex = threading.Lock()
        self.hayIris = threading.Condition(self.mutex)
        self.pendientes = []
        self.iris_recibido = []             # NUEVO a)
        self.finalizado = False

    def get_pendiente(self, iri: str) -> bool:      # NUEVO b)
        with self.mutex:
            return iri in self.iris_recibido

    def set_iri(self, iri: str):
        with self.mutex:
            if iri in self.iris_recibido:           # NUEVO c)
                return
            self.iris_recibido.append(iri)          # NUEVO c)
            self.pendientes.append(iri)
            self.hayIris.notify()

    def get_iri(self):
        """Devuelve None cuando ya no quedan y el sistema ha terminado."""
        with self.mutex:
            while not self.pendientes and not self.finalizado:
                self.hayIris.wait()
            return self.pendientes.pop(0) if self.pendientes else None

    def finish(self):
        with self.mutex:
            self.finalizado = True
            self.hayIris.notify_all()


if __name__ == "__main__":
    monitor = Monitor()

    def worker(id):
        iri = monitor.get_iri()
        while iri is not None:
            print("Worker %d procesa %s" % (id, iri))
            iri = monitor.get_iri()

    hebras = [threading.Thread(target=worker, args=(i,)) for i in range(3)]
    for h in hebras:
        h.start()
    for iri in ["ex:a", "ex:b", "ex:a", "ex:c", "ex:b"]:
        monitor.set_iri(iri)
    monitor.finish()
    for h in hebras:
        h.join()
    print("¿Recibida ex:a?", monitor.get_pendiente("ex:a"), " ¿Y ex:z?", monitor.get_pendiente("ex:z"))
