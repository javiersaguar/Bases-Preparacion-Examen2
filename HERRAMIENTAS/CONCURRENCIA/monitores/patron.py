# -*- coding: utf-8 -*-
"""
PATRÓN DE ACCESO H1, H1, H2, H1, H2
El recurso se da siguiendo un patrón fijo que se repite. Acaba tras un número de ciclos.

Quién espera:  H1 -> recurso ocupado O el patrón pide H2     (y al revés)
Vale para cualquier patrón: basta con cambiar la lista PATRON.
"""
import threading


class MonitorPatron():
    PATRON = ["H1", "H1", "H2", "H1", "H2"]

    def __init__(self, ciclos=3):
        self.mutex = threading.Lock()
        self.cond = threading.Condition(self.mutex)
        self.ocupado = False
        self.posicion = 0                   # a quién le toca dentro del patrón
        self.ciclosPendientes = ciclos
        self.fin = False

    def _solicitar(self, tipo):
        with self.mutex:
            while not self.fin and (self.ocupado or self.PATRON[self.posicion] != tipo):
                self.cond.wait()
            if self.fin:                    # despertada porque acaba el sistema: no tiene el recurso
                return False
            self.ocupado = True
            return True

    def solicitarH1(self):
        return self._solicitar("H1")

    def solicitarH2(self):
        return self._solicitar("H2")

    def liberar(self):
        with self.mutex:
            self.ocupado = False
            self.posicion += 1
            if self.posicion == len(self.PATRON):
                self.posicion = 0
                self.ciclosPendientes -= 1
                if self.ciclosPendientes == 0:
                    self.fin = True
            self.cond.notify_all()

    def EsFinSistema(self):
        with self.mutex:
            return self.fin


if __name__ == "__main__":
    monitor, orden = MonitorPatron(), []

    def hebra(tipo):
        solicitar = monitor.solicitarH1 if tipo == "H1" else monitor.solicitarH2
        while not monitor.EsFinSistema():
            if solicitar():
                orden.append(tipo)          # uso del recurso: aquí solo hay una hebra
                monitor.liberar()

    hebras = [threading.Thread(target=hebra, args=(t,)) for t in ("H1", "H1", "H2", "H2", "H2")]
    for h in hebras:
        h.start()
    for h in hebras:
        h.join()
    print(" ".join(orden))
    print("Correcto" if orden == MonitorPatron.PATRON * 3 else "MAL")
