# Concurrencia

## monitor_ayuda.py

```powershell
python monitor_ayuda.py --base RUTA\GestorEventos.py
```

Lee tu `GestorEventos.py`, usa **tus nombres** de atributos y escribe el monitor modificado en
`GestorEventos_examen.py`. No toca el tuyo: el enunciado pide entregar el original y un fichero adicional.
Los cambios van marcados con `# NUEVO`, y al final dice qué hay que cambiar en los demás ficheros.

| Opción | Pide |
|---|---|
| `--aviso` | Evento `AVISO` y `nEventosAviso()`, que devuelve y reinicia (Enero 2026). |
| `--pendientes` | Cuántos severos y leves están esperando (Julio 2026 a). |
| `--prioridad` | Los severos pendientes entran antes (Julio 2026 b). |
| `--fin` | `finalizarSistema()`, para que el programa termine. |
| `--acumulados` | Los pendientes incluyen lo registrado y aún sin procesar. |
| `--tipo INFO` | Otro tipo de evento con su contador. |
| `--total LEVE` | Contador que no se reinicia. |
| `--peso AVISO=2` | Un aviso vale por dos leves. |
| `--sin-bloqueo CRITICO` | Ese tipo entra aunque se esté procesando. |
| `--umbral 5` | Leves necesarios para procesar. |
| `--maximo`, `--ultimo`, `--historial`, `--reiniciar` | Máximo de leves, última hebra que procesó, lista de eventos y reinicio total. |

Si tu práctica ya tiene fin de sistema, se conserva sin tener que pedirlo. Se pueden combinar. Sin opciones se abre el menú, que además tiene la receta para hacer cualquier monitor y
una ayuda para las preguntas de «¿qué imprime este programa?».

**Qué es «pendiente».** El enunciado de julio recuerda que `notificarEvento` se bloquea mientras se procesa,
así que se cuentan las hebras bloqueadas ahí. Si te lo piden de otra forma, usa `--acumulados`.

## Monitores resueltos

En `monitores/`. Cada uno se ejecuta solo y explica quién espera y por qué.

| Fichero | Problema |
|---|---|
| `lectores_escritores` | Varios lectores o un escritor, con prioridad opcional para escritores. |
| `productor_consumidor` | Cola limitada con dos condiciones. |
| `museo` | Aforo con prioridad para jubilados. |
| `puente` | Alternancia norte y sur, con `bloquearNorte` y `desbloquearNorte`. |
| `sensores` | Media por intervalos. |
| `patron` | Acceso H1, H1, H2, H1, H2. |
| `despegue` | Tiempo mínimo entre aviones y preferencia VIP sin acaparar. |
| `iris` | Monitor que descarta las IRIs repetidas (Enero 2025). |
| `barrera`, `turnos` | Esperar a que lleguen todas, y turnos rotatorios. |

```powershell
python monitor_ayuda.py --ver puente
```

## comprobar_monitor.py

```powershell
python comprobar_monitor.py GestorEventos_examen.py
```

Primero lee el código y avisa de los fallos típicos: `wait()` sin `while`, estado usado sin el mutex, un método
que llama a otro con el `Lock` cogido, falta de `notify_all()`, hebras sin `start()` o un monitor para cada hebra.

Después, si es un `GestorEventos` o el `Monitor` de IRIs, lo prueba con hebras. `Eventos.py` tiene que estar en
la misma carpeta y con los tipos nuevos ya añadidos. Las pruebas de lo que no tienes se saltan.

Para comprobar que la práctica entera termina:

```powershell
python comprobar_monitor.py --programa Ej_09_Eventos.py
```

Si se cuelga al final, el procesador está esperando eventos que ya no van a llegar. Se arregla con `--fin` y
los dos cambios que indica. Hazlo antes del examen: el enunciado avisa de que los errores de la práctica restan.
