# -*- coding: utf-8 -*-
"""
PUENTE DE UN SOLO COCHE (alternancia)  +  bloquearNorte / desbloquearNorte (Julio 2023)
Si hay coches esperando en los dos lados, se alterna. Si en el otro lado no hay nadie, se pasa.

Quién espera:  norte -> ocupado O (hay coches en el sur Y el último fue del norte) O norte bloqueado
               sur   -> ocupado O (hay coches en el norte Y el último fue del sur)
"""
import threading


class MonitorPuente():

    def __init__(self):
        self.mutex = threading.Lock()
        self.cond = threading.Condition(self.mutex)
        self.ocupado = False
        self.ultimo = None                  # "norte" o "sur"
        self.norteEsperando = 0
        self.surEsperando = 0
        self.norteBloqueado = False         # NUEVO (Julio 2023)

    def entrarNorte(self):
        with self.mutex:
            self.norteEsperando += 1
            while (self.ocupado or self.norteBloqueado
                   or (self.surEsperando > 0 and self.ultimo == "norte")):
                self.cond.wait()
            self.norteEsperando -= 1
            self.ocupado = True
            self.ultimo = "norte"

    def entrarSur(self):
        with self.mutex:
            self.surEsperando += 1
            # Con el norte bloqueado no hay que cederle el turno: si no, se pararían los dos lados
            while self.ocupado or (self.norteEsperando > 0 and self.ultimo == "sur"
                                   and not self.norteBloqueado):
                self.cond.wait()
            self.surEsperando -= 1
            self.ocupado = True
            self.ultimo = "sur"

    def salirPuente(self):
        with self.mutex:
            self.ocupado = False
            self.cond.notify_all()

    def bloquearNorte(self):
        # Quien llama no espera: solo cambia el estado. Los que se paran son los coches del norte.
        with self.mutex:
            self.norteBloqueado = True
            self.cond.notify_all()          # el sur puede estar esperando a que pase uno del norte

    def desbloquearNorte(self):
        with self.mutex:
            self.norteBloqueado = False
            self.cond.notify_all()


if __name__ == "__main__":
    import time
    puente = MonitorPuente()

    def coche(id, lado):
        (puente.entrarNorte if lado == "norte" else puente.entrarSur)()
        print("Pasa el coche %d del %s" % (id, lado))
        time.sleep(0.05)
        puente.salirPuente()

    hebras = [threading.Thread(target=coche, args=(i, "norte" if i < 4 else "sur")) for i in range(8)]
    for h in hebras:
        h.start()
    for h in hebras:
        h.join()
    print("Fin")
