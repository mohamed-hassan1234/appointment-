from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_mail import Mail
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy

try:
    from flask_socketio import SocketIO
except ImportError:  # The REST APIs still work when Socket.IO is not installed.
    SocketIO = None

db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()
mail = Mail()
cors = CORS()
socketio = SocketIO(cors_allowed_origins="*") if SocketIO else None
