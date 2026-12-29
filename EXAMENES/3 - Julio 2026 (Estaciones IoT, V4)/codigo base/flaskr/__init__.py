from flask import Flask

def create_app():
    """
    Función factoría de la aplicación Flask.
    """
    app = Flask(__name__)
    
    # Importación y registro de rutas
    from flaskr.routes import bp
    app.register_blueprint(bp)
    
    return app
