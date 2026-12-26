from flask import Flask, request, jsonify
import psycopg2
import os
import time
from datetime import date

app = Flask(__name__)

DB_HOST = os.getenv("DB_HOST", "db")
DB_NAME = os.getenv("DB_NAME", "schooldb")
DB_USER = os.getenv("DB_USER", "schooluser")
DB_PASSWORD = os.getenv("DB_PASSWORD", "schoolpass")


def get_connection():
    return psycopg2.connect(
        host=DB_HOST,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD
    )


def initialize_database():
    for attempt in range(30):
        try:
            with get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        CREATE TABLE IF NOT EXISTS students (
                            id SERIAL PRIMARY KEY,
                            name VARCHAR(100) NOT NULL,
                            class_name VARCHAR(50) NOT NULL,
                            admission_date DATE NOT NULL
                        )
                    """)
            print("Database connected successfully")
            return
        except psycopg2.OperationalError:
            print("Waiting for database...")
            time.sleep(2)

    raise RuntimeError("Could not connect to database")


@app.route("/api/students", methods=["GET"])
def get_students():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, name, class_name, admission_date
                FROM students ORDER BY id DESC
            """)
            rows = cur.fetchall()

    return jsonify([
        {
            "id": row[0],
            "name": row[1],
            "class_name": row[2],
            "admission_date": row[3].isoformat()
        }
        for row in rows
    ])


@app.route("/api/students", methods=["POST"])
def add_student():
    data = request.get_json(silent=True) or {}

    name = data.get("name", "").strip()
    class_name = data.get("class_name", "").strip()
    admission_date = data.get("admission_date", "")

    if not name or not class_name or not admission_date:
        return jsonify({"error": "All fields are required"}), 400

    try:
        parsed_date = date.fromisoformat(admission_date)
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid admission date"}), 400

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO students
                (name, class_name, admission_date)
                VALUES (%s, %s, %s)
                RETURNING id
            """, (name, class_name, parsed_date))

            student_id = cur.fetchone()[0]

    return jsonify({
        "message": "Student saved",
        "id": student_id
    }), 201


@app.route("/api/students/<int:student_id>", methods=["DELETE"])
def delete_student(student_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM students WHERE id = %s RETURNING id",
                (student_id,)
            )
            deleted = cur.fetchone()

    if not deleted:
        return jsonify({"error": "Student not found"}), 404

    return jsonify({"message": "Student deleted"})


if __name__ == "__main__":
    initialize_database()
    app.run(host="0.0.0.0", port=5000)