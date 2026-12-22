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
    # Keep uncaught errors in the JSON handler even in debug/testing mode.
    app.config['PROPAGATE_EXCEPTIONS'] = False
    db.init_app(app)
    from . import models

    migrate.init_app(app, db)

    def json_error_response(error, code, message):
        response = error.get_response()
        response.set_data(app.json.dumps({
            'code': code,
            'message': message,
        }))
        response.content_type = 'application/json'
        return response

    error_codes = {
        400: 'BAD_REQUEST',
        401: 'UNAUTHORIZED',
        403: 'FORBIDDEN',
        404: 'NOT_FOUND',
        405: 'METHOD_NOT_ALLOWED',
    }

    def handle_http_error(error):
        return json_error_response(
            error, error_codes[error.code], error.description
        )

    for status in error_codes:
        app.register_error_handler(status, handle_http_error)

    @app.errorhandler(500)
    def handle_internal_server_error(error):
        db.session.rollback()
        return json_error_response(
            error,
            'INTERNAL_SERVER_ERROR',
            'An unexpected error occurred',
        )

    from .auth.routes import auth_bp
    from .main.routes import main_bp
    from .subscriptions.routes import subscriptions_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(subscriptions_bp)

    return app
