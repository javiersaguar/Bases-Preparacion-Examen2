import inspect
from mongoengine import GeoPointField, EmbeddedDocumentField, ListField
from flaskr.models import DeviceStation
from flaskr import deviceController

def check_connection():
    """
    Intenta interactuar con MongoDB para ver si la conexión en models.py
    está correctamente configurada y el servidor está en marcha.
    """
    try:
        # Intentamos obtener la base de datos y hacer ping
        db = DeviceStation._get_db()
        db.command('ping')
        return {"ok": True, "error": None}
    except Exception as e:
        return {"ok": False, "error": str(e)}

def check_models():
    """
    Inspecciona si el alumno ha declarado de forma correcta y tipada
    los atributos del modelo en models.py.
    """
    missing_fields = []
    incorrect_types = []
    
    # Estructura esperada de campos específicos y sus clases de MongoEngine
    expected_fields = {
        'hardware': EmbeddedDocumentField,
        'coordinates': GeoPointField,
        'maintenance_logs': ListField,
        'metrics_summary': EmbeddedDocumentField
    }
    
    # Obtenemos los campos definidos en la clase
    defined_fields = DeviceStation._fields
    
    for field_name, expected_type in expected_fields.items():
        if field_name not in defined_fields:
            missing_fields.append(field_name)
        else:
            # Comprobamos que el tipo coincida con el esperado
            field_obj = defined_fields[field_name]
            if not isinstance(field_obj, expected_type):
                incorrect_types.append(field_name)
            
            # Validación adicional para la lista de logs de mantenimiento
            if field_name == 'maintenance_logs' and isinstance(field_obj, ListField):
                # Comprobamos si el tipo del elemento interno de la lista es un EmbeddedDocumentField
                if not isinstance(field_obj.field, EmbeddedDocumentField):
                    incorrect_types.append('maintenance_logs_element')

    ok = len(missing_fields) == 0 and len(incorrect_types) == 0
    return {
        "ok": ok,
        "missing_fields": missing_fields,
        "incorrect_types": incorrect_types
    }

def check_controllers():
    """
    Comprueba si las funciones del controlador del alumno han sido implementadas
    (no lanzan NotImplementedError).
    """
    status = {
        "read_all": "not_implemented",
        "get_by_id": "not_implemented",
        "filter": "not_implemented"
    }
    
    # 1. Verificar read_all_stations
    try:
        deviceController.read_all_stations()
        status["read_all"] = "implemented"
    except NotImplementedError:
        status["read_all"] = "not_implemented"
    except Exception:
        # Si lanza otra excepción (ej. de base de datos o de validación),
        # significa que al menos ya no lanza NotImplementedError
        status["read_all"] = "implemented"

    # 2. Verificar get_station_by_id
    try:
        deviceController.get_station_by_id("ST-TEST-NONEXIST")
        status["get_by_id"] = "implemented"
    except NotImplementedError:
        status["get_by_id"] = "not_implemented"
    except Exception:
        status["get_by_id"] = "implemented"

    # 3. Verificar filter_stations_by_maintenance_and_sensors
    # Necesitamos simular un request context de Flask para que no rompa al consultar request.args
    try:
        from flask import Flask
        app = Flask("status_test")
        with app.test_request_context('/?sensor=CO2&min_cost=10'):
            deviceController.filter_stations_by_maintenance_and_sensors()
        status["filter"] = "implemented"
    except NotImplementedError:
        status["filter"] = "not_implemented"
    except Exception:
        status["filter"] = "implemented"

    ok = all(v == "implemented" for v in status.values())
    return {
        "ok": ok,
        "details": status
    }

def get_system_status():
    """
    Retorna el estado de diagnóstico de todo el entorno del alumno.
    """
    connection_status = check_connection()
    
    # Si la conexión no funciona, es difícil evaluar los modelos y controladores
    # de forma segura sin disparar timeouts constantes, pero lo intentamos.
    models_status = check_models()
    controllers_status = check_controllers()
    
    return {
        "connection": connection_status,
        "models": models_status,
        "controllers": controllers_status
    }
