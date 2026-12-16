"""Production and local development WSGI entry point."""

import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    # Runs with host='0.0.0.0' to permit container and EC2 port forwarding
    app.run(host="0.0.0.0", port=port, debug=False)
