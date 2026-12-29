from flask import Blueprint, render_template, jsonify
from flaskr import deviceController
from flaskr.status_checker import get_system_status

bp = Blueprint('main', __name__)

# ==============================================================================
# DIAGNÓSTICO DE PROGRESO DEL ALUMNO
# ==============================================================================

@bp.route('/api/status', methods=['GET'])
def system_status_route():
    """
    Retorna un JSON con el estado actual de la resolución incremental
    (conexión, definición de modelos, implementación de controladores).
    """
    return jsonify(get_system_status()), 200


# ==============================================================================
# VISTAS HTML (FRONTEND)
# ==============================================================================

@bp.route('/')
def index_view():
    """
    Renderiza la página principal que lista los dispositivos activos.
    """
    return render_template('index.html')


@bp.route('/device/<device_id>')
def detail_view(device_id):
    """
    Renderiza la vista detallada de una estación de monitoreo ambiental específica.
    """
    return render_template('detail.html', device_id=device_id)


# ==============================================================================
# ENDPOINTS DE LA API REST (BACKEND)
# ==============================================================================

@bp.route('/api/devices', methods=['GET'])
def read_all_stations_route():
    """
    Endpoint para obtener todas las estaciones activas.
    """
    return deviceController.read_all_stations()


@bp.route('/api/devices/filter', methods=['GET'])
def filter_stations_route():
    """
    Endpoint para filtrar estaciones por sensor y coste mínimo de mantenimiento.
    """
    return deviceController.filter_stations_by_maintenance_and_sensors()


@bp.route('/api/devices/<device_id>', methods=['GET'])
def get_station_by_id_route(device_id):
    """
    Endpoint para buscar un dispositivo específico por su identificador único.
    """
    return deviceController.get_station_by_id(device_id)
