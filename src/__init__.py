import logging
from flask import Flask
from src.config.settings import Config

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(config_class.LOG_FILE, encoding='utf-8'),
            logging.StreamHandler()
        ]
    )

    # Register Blueprints
    from src.modules.whatsapp.routes import whatsapp_bp
    app.register_blueprint(whatsapp_bp)

    return app
