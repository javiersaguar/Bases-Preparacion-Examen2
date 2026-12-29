import json
import time
from sparql import query


def get_sensors_by_type(sensor_type) -> list:
    """
    Ejercicio 2 (3 puntos): Consulta SPARQL sobre el grafo de sensores IoT

    Dado un tipo de sensor (ej. "Temperature", "AirQuality"), devuelve una lista
    de diccionarios con los sensores de ese tipo y el edificio donde están ubicados.

    Cada resultado debe contener las claves:
        - 'sensorUri': IRI del sensor
        - 'buildingName': nombre del edificio (OBLIGATORIO)
        - 'zoneName': nombre de la zona urbana (OPCIONAL, puede no existir)
    """
    txt = f'''
    Escriba aquí su consulta SPARQL. No modifique el resto del código.
    '''
    q = query(txt)
    return q



# ============================================
# PRUEBAS. NO MODIFICAR ESTA SECCIÓN
# ============================================

print("=" * 80)
print("EJERCICIO 2: SENSORES IoT CON SPARQL Y LINKED DATA")
print("=" * 80)

# ============================================
# Test 1: Sensores de tipo Temperature
# ============================================
print("\n--- Test 1: Sensores de tipo Temperature ---")
results = get_sensors_by_type("Temperature")
print(f"Resultados obtenidos: {len(results)}")
for r in results:
    print(f"  Sensor: {r.get('sensorUri', 'N/A')}")
    print(f"    Edificio: {r.get('buildingName', 'N/A')}")
    print(f"    Zona: {r.get('zoneName', 'N/A')}")

# ============================================
# Test 2: Sensores de tipo AirQuality
# ============================================
print("\n--- Test 2: Sensores de tipo AirQuality ---")
results = get_sensors_by_type("AirQuality")
print(f"Resultados obtenidos: {len(results)}")
for r in results:
    print(f"  Sensor: {r.get('sensorUri', 'N/A')}")
    print(f"    Edificio: {r.get('buildingName', 'N/A')}")
    print(f"    Zona: {r.get('zoneName', 'N/A')}")

# ============================================
# Test 3: Verificar campos obligatorios
# ============================================
print("\n--- Test 3: Verificación de campos ---")
results = get_sensors_by_type("Temperature")
if results:
    first = results[0]
    required_keys = {'sensorUri', 'buildingName', 'zoneName'}
    present_keys = set(first.keys())
    missing = required_keys - present_keys
    if missing:
        print(f"FALTAN CAMPOS: {missing}")
    else:
        print("Todos los campos requeridos están presentes.")
else:
    print("No se obtuvieron resultados para verificar.")
