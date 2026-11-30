import hmac
import os

from flask import Flask, jsonify, request

from routes.build import build_routes
from routes.deployment import deployment_routes
from routes.namespace import namespace_routes
from routes.security import security_routes

app = Flask(__name__)
app.register_blueprint(build_routes)
app.register_blueprint(deployment_routes)
app.register_blueprint(namespace_routes)
app.register_blueprint(security_routes)

# Shared bearer token the backend sends with every request (the backend's
# KUBERNETES_DEPLOYER_TOKEN). The Falco webhook has its own token instead.
DEPLOYER_API_TOKEN = os.getenv("DEPLOYER_API_TOKEN", "")
_OWN_AUTH_PATHS = {"/api/security/falco-alert"}


@app.before_request
def require_api_token():
    if not request.path.startswith("/api/") or request.path in _OWN_AUTH_PATHS:
        return None
    if not DEPLOYER_API_TOKEN:
        # Fail closed: never serve the build/deploy API unauthenticated.
        return jsonify({"status": "error", "message": "API token is not configured."}), 503
    header = request.headers.get("Authorization", "")
    provided = header[7:] if header.startswith("Bearer ") else ""
    if not hmac.compare_digest(provided, DEPLOYER_API_TOKEN):
        return jsonify({"status": "error", "message": "Invalid or missing API token."}), 401
    return None


@app.route("/health", methods=["GET"])
def health_check():
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
