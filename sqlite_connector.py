from flask import Flask
import sqlite3

app = Flask(__name__)

DATABASE = "myacademics.db"

def check_db_connection():
    try:
        conn = sqlite3.connect(DATABASE) 
        conn.close()
        return True
    except Exception as e:
        return False


@app.route("/")
def home():
    return "Flask is working!"

@app.route("/test_db")
def test_db():
    if check_db_connection():
        return "Database connection to myacademics.db successful!"
    else:
        return "Database connection failed!", 500

if __name__ == "__main__":
    app.run(debug=True)