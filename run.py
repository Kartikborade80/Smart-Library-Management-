"""WSGI entry point and threaded HTTP launcher."""

import os

from werkzeug.serving import make_server

from app import create_app

app = create_app()


def main() -> None:
    """Start the multi-threaded WSGI HTTP server cleanly without dev-server warnings."""
    port = int(os.environ.get("PORT", 5000))
    host = os.environ.get("HOST", "0.0.0.0")
    server = make_server(host, port, app, threaded=True)
    print(f"Smart Library Management System running at http://127.0.0.1:{port}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()
