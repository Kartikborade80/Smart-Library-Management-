"""Flask Application Factory for Enterprise Smart Library Management Platform."""

from flask import Flask, jsonify, request


def create_app() -> Flask:
    """Create and configure the Flask application instance."""
    app = Flask(__name__)
    app.json.sort_keys = False

    from app.routes import web_bp
    from app.routes.api import api_bp

    app.register_blueprint(web_bp)
    app.register_blueprint(api_bp, url_prefix="/api")

    @app.errorhandler(404)
    def handle_not_found(error):
        if request.path.startswith("/api"):
            return jsonify({"error": "Endpoint not found"}), 404
        return jsonify({"error": "Resource not found"}), 404

    @app.errorhandler(405)
    def handle_method_not_allowed(error):
        if request.path.startswith("/api"):
            return jsonify({"error": "Method not allowed"}), 405
        return jsonify({"error": "Method not allowed"}), 405

    return app
