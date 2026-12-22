from flask import Flask

from .config import Config, DevelopmentConfig, TestingConfig, ProductionConfig
from .extensions import db, migrate


config_by_name = {
    'default': Config,
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
}


def create_app(config_name):
    app = Flask(__name__)
    app.config.from_object(config_by_name[config_name])
    db.init_app(app)
    from . import models

    migrate.init_app(app, db)

    from .auth.routes import auth_bp
    from .main.routes import main_bp
    from .subscriptions.routes import subscriptions_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(subscriptions_bp)

    return app
