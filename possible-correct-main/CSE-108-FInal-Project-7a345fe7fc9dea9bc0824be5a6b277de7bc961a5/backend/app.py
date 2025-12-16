from flask import Flask, request, redirect, session, jsonify
from flask_cors import CORS, cross_origin
from models import db, User
import os
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

# ===============================
# Environment
# ===============================
FRONTEND_URL = os.environ.get("FRONTEND_URL", "")

# ===============================
# Config
# ===============================
app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY",
    "dev-secret-change-me"
)

app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Cookies (Render uses HTTPS)
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = True

# ===============================
# CORS
# ===============================
CORS(
    app,
    supports_credentials=True,
    resources={
        r"/*": {
            "origins": FRONTEND_URL or "*",
            "methods": ["GET", "POST", "OPTIONS"],
            "allow_headers": ["Content-Type"]
        }
    }
)

# ===============================
# DB Init
# ===============================
db.init_app(app)

with app.app_context():
    db.create_all()

# ===============================
# Routes
# ===============================

@app.route("/")
def home():
    return redirect(f"{FRONTEND_URL}/login")


@app.route("/signup", methods=["POST", "OPTIONS"])
@cross_origin(supports_credentials=True)
def signup():
    data = request.get_json()

    username = data.get("username")
    password = data.get("password")

    if not username or not password:
        return jsonify({"error": "Username and password required"}), 400

    if User.query.filter_by(username=username).first():
        return jsonify({"error": "Username already exists"}), 400

    user = User(username=username)
    user.set_password(password)
    user.inventory = "jack_o_lantern"
    user.character = "jack_o_lantern"

    db.session.add(user)
    db.session.commit()

    session["user_id"] = user.id

    return jsonify({"status": "success"})


@app.route("/login", methods=["POST", "OPTIONS"])
@cross_origin(supports_credentials=True)
def login():
    data = request.get_json()

    username = data.get("username")
    password = data.get("password")

    if not username or not password:
        return jsonify({"error": "Username and password required"}), 400

    user = User.query.filter_by(username=username).first()

    if not user or not user.check_password(password):
        return jsonify({"error": "Invalid username or password"}), 401

    session["user_id"] = user.id
    return jsonify({"status": "success"})


@app.route("/logout")
def logout():
    session.clear()
    return redirect(f"{FRONTEND_URL}/login")


# ===============================
# API
# ===============================

@app.route("/api/user", methods=["GET"])
def api_get_user():
    if "user_id" not in session:
        return jsonify({"error": "Not logged in"}), 401

    user = User.query.get(session["user_id"])

    return jsonify({
        "id": user.id,
        "username": user.username,
        "tokens": user.tokens,
        "inventory": user.inventory.split(",") if user.inventory else [],
        "character": user.character
    })


@app.route("/api/complete-maze", methods=["POST"])
def api_complete_maze():
    if "user_id" not in session:
        return jsonify({"error": "Not logged in"}), 401

    data = request.get_json()
    tokens = data.get("tokens", 10)

    user = User.query.get(session["user_id"])
    user.tokens += tokens
    db.session.commit()

    return jsonify({
        "status": "success",
        "tokens": user.tokens
    })


@app.route("/api/user/character", methods=["POST"])
def api_set_character():
    if "user_id" not in session:
        return jsonify({"error": "Not logged in"}), 401

    data = request.get_json()
    character_id = data.get("character")

    user = User.query.get(session["user_id"])

    owned = user.inventory.split(",") if user.inventory else []
    if character_id != "jack_o_lantern" and character_id not in owned:
        return jsonify({"error": "Character not owned"}), 400

    user.character = character_id
    db.session.commit()

    return jsonify({"status": "success", "character": user.character})


@app.route("/api/store/items", methods=["GET"])
def api_store_items():
    return jsonify([
        {"id": "jack_o_lantern", "price": 100, "type": "character"},
        {"id": "snowman", "price": 100, "type": "character"},
        {"id": "santa_claus", "price": 50, "type": "character"},
        {"id": "reindeer", "price": 75, "type": "character"},
        {"id": "scarecrow", "price": 100, "type": "character"},
        {"id": "orange_ghost", "price": 100, "type": "character"},
    ])


@app.route("/api/store/buy", methods=["POST"])
def api_store_buy():
    if "user_id" not in session:
        return jsonify({"error": "Not logged in"}), 401

    data = request.get_json()
    item = data.get("item")
    price = int(data.get("price", 0))

    user = User.query.get(session["user_id"])

    if user.tokens < price:
        return jsonify({"error": "Not enough tokens"}), 400

    user.tokens -= price
    user.inventory = f"{user.inventory},{item}" if user.inventory else item
    db.session.commit()

    return jsonify({
        "status": "success",
        "tokens": user.tokens,
        "inventory": user.inventory.split(",")
    })


# ===============================
# Entry (Gunicorn will use app:app)
# ===============================
if __name__ == "__main__":
    app.run()
