# -*- coding: utf-8 -*-
"""
SALA DE UN MUSEO (aforo con prioridad)
Caben n personas y los jubilados pasan antes que el resto.

Quién espera:  normal -> sala llena O hay jubilados esperando
               jubilado -> sala llena
Patrón para cualquier PRIORIDAD: contar a los preferentes que esperan y que los demás
miren ese contador en su while.
"""
import threading


class Manager():

    def __init__(self, aforo):
        self.mutex = threading.Lock()
        self.cond = threading.Condition(self.mutex)
        self.aforo = aforo
        self.nPersonas = 0
        self.jubiladosEsperando = 0

    def entrarSala(self):
        with self.mutex:
            while self.nPersonas >= self.aforo or self.jubiladosEsperando > 0:
                self.cond.wait()
            self.nPersonas += 1

    def entrarSalaJubilado(self):
        with self.mutex:
            self.jubiladosEsperando += 1        # antes del while: los demás tienen que verlo
            while self.nPersonas >= self.aforo:
                self.cond.wait()
            self.jubiladosEsperando -= 1        # después del while: ya no espera
            self.nPersonas += 1
            # Si aún cabe gente, los normales que esperaban por este jubilado ya pueden pasar
            self.cond.notify_all()

    def salirSala(self):
        with self.mutex:
            self.nPersonas -= 1
            self.cond.notify_all()              # notify() podría despertar a uno que no puede entrar


if __name__ == "__main__":
    import time
    sala = Manager(2)

    def persona(id, jubilado):
        (sala.entrarSalaJubilado if jubilado else sala.entrarSala)()
        print("Entra %s %d" % ("JUBILADO" if jubilado else "persona ", id))
        time.sleep(0.1)
        sala.salirSala()

    hebras = [threading.Thread(target=persona, args=(i, i >= 5)) for i in range(8)]
    for h in hebras:
        h.start()
    for h in hebras:
        h.join()
    print("Fin")
