# -*- coding: utf-8 -*-
"""
DESPEGUE DE AVIONES (tiempo mínimo entre dos + preferencia VIP sin acaparar)

Quién espera:  todos -> mientras el temporizador esté en marcha
               normal -> hay VIP esperando Y el último no fue VIP
               VIP -> hay normales esperando Y el último fue VIP
El temporizador se arranca DENTRO del monitor, así que no puede dormir ahí: tiene que contar en
otra hebra. Si contara con sleep() en la misma, nadie podría entrar al monitor mientras tanto.
"""
import threading


class Temporizador():

    def __init__(self, monitor, segundos):
        self.monitor = monitor
        self.segundos = segundos

    def iniciarTemporizador(self):
        threading.Timer(self.segundos, self.monitor.finTemporizador).start()


class GestorDespegue():

    def __init__(self, segundos=1):
        self.mutex = threading.Lock()
        self.cond = threading.Condition(self.mutex)
        self.esperandoIntervalo = False
        self.normalesEsperando = 0
        self.vipEsperando = 0
        self.ultimoVip = False
        self.temporizador = Temporizador(self, segundos)

    def despegarAvion(self):
        with self.mutex:
            self.normalesEsperando += 1
            while self.esperandoIntervalo or (self.vipEsperando > 0 and not self.ultimoVip):
                self.cond.wait()
            self.normalesEsperando -= 1
            self._despega(False)

    def despegarAvionVIP(self):
        with self.mutex:
            self.vipEsperando += 1
            while self.esperandoIntervalo or (self.normalesEsperando > 0 and self.ultimoVip):
                self.cond.wait()
            self.vipEsperando -= 1
            self._despega(True)

    def _despega(self, vip):
        # Se llama con el mutex ya cogido: no lleva «with» (con Lock se bloquearía a sí misma)
        self.ultimoVip = vip
        self.esperandoIntervalo = True
        self.temporizador.iniciarTemporizador()

    def finTemporizador(self):
        with self.mutex:
            self.esperandoIntervalo = False
            self.cond.notify_all()


if __name__ == "__main__":
    gestor = GestorDespegue(0.1)

    def avion(id, vip):
        (gestor.despegarAvionVIP if vip else gestor.despegarAvion)()
        print("Despega el avión %d%s" % (id, " VIP" if vip else ""))

    hebras = [threading.Thread(target=avion, args=(i, i % 2 == 0)) for i in range(8)]
    for h in hebras:
        h.start()
    for h in hebras:
        h.join()
    print("Fin")
