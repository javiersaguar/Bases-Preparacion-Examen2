# -*- coding: utf-8 -*-
"""
MEDIA DE SENSORES POR INTERVALOS
Cada sensor entrega UN valor por intervalo y se queda bloqueado hasta que el intervalo acaba.

Quién espera:  InsertarValor -> mientras siga abierto SU intervalo
Se guarda el número de intervalo: si solo se mirase «activo», una hebra lenta en despertar vería
ya abierto el intervalo siguiente y volvería a dormirse.
"""
import threading


class MonitorValores():

    def __init__(self):
        self.mutex = threading.Lock()
        self.cond = threading.Condition(self.mutex)
        self.activo = False
        self.intervalo = 0
        self.valores = []
        self.fin = False

    def InicioIntervalo(self):
        with self.mutex:
            if self.activo:                 # ya había uno abierto: se descarta la llamada
                return
            self.activo = True
            self.intervalo += 1
            self.valores = []

    def FinIntervalo(self):
        with self.mutex:
            if not self.activo:
                return 0
            self.activo = False
            self.cond.notify_all()
            if not self.valores:            # nadie ha insertado: evita dividir entre cero
                return 0
            return sum(self.valores) / len(self.valores)

    def InsertarValor(self, valor):
        with self.mutex:
            if not self.activo:             # fuera de intervalo: se descarta el valor
                return
            self.valores.append(valor)
            miIntervalo = self.intervalo
            while self.activo and self.intervalo == miIntervalo and not self.fin:
                self.cond.wait()

    def FinSistema(self):
        with self.mutex:
            self.fin = True
            self.cond.notify_all()          # para que ningún sensor se quede dormido

    def EsFinSistema(self):
        with self.mutex:
            return self.fin


if __name__ == "__main__":
    import time
    monitor = MonitorValores()

    def sensor(valor):
        while not monitor.EsFinSistema():
            monitor.InsertarValor(valor)
            time.sleep(0.01)

    hebras = [threading.Thread(target=sensor, args=(v,)) for v in (10, 20, 30)]
    for h in hebras:
        h.start()
    for _ in range(3):
        monitor.InicioIntervalo()
        time.sleep(0.1)
        print("Media:", monitor.FinIntervalo(), "(tiene que ser 20.0)")
    monitor.FinSistema()
    for h in hebras:
        h.join()
    print("Fin")
