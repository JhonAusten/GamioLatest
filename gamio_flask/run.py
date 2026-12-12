"""Start the Gamio server:  python run.py"""
from app import app
from config import Config

if __name__ == "__main__":
    print(f"\n  Gamio is starting at http://127.0.0.1:{Config.PORT}\n")
    app.run(host=Config.HOST, port=Config.PORT, debug=Config.DEBUG)
