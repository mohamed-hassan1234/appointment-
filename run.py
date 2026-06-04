from backend import create_app
from backend.extensions import socketio

app = create_app()

if __name__ == "__main__":
    if socketio:
        socketio.run(app, host="0.0.0.0", port=5000, debug=True)
    else:
        app.run(host="0.0.0.0", port=5000, debug=True)
