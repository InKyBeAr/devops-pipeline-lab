from flask import Flask, jsonify
import socket

app = Flask(__name__)

@app.get("/")
def index():
    return jsonify(message="Deployed by GitHub Actions", host=socket.gethostname())

@app.get("/health")
def health():
    return jsonify(status="ok")
