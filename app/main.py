from prometheus_flask_exporter import PrometheusMetrics
from flask import Flask, jsonify
import socket

app = Flask(__name__)
metrics = PrometheusMetrics(app)

@app.get("/")
def index():
    return jsonify(message="Deployed by GitHub Actions", host=socket.gethostname())

@app.get("/health")
def health():
    return jsonify(status="ok")
