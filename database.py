import os
from contextlib import contextmanager
import psycopg2
from psycopg2.extras import RealDictCursor

PG_HOST = os.getenv("PGHOST", "10.115.0.125")
PG_PORT = int(os.getenv("PGPORT", "5433"))
PG_DB = os.getenv("PGDATABASE", "UP01_user5")
PG_USER = os.getenv("PGUSER", "user_isp231_05")
PG_PASSWORD = os.getenv("PGPASSWORD", "1605d779e49f")


def get_connection():
    return psycopg2.connect(
        host=PG_HOST,
        port=PG_PORT,
        dbname=PG_DB,
        user=PG_USER,
        password=PG_PASSWORD,
        cursor_factory=RealDictCursor,
    )


@contextmanager
def db_session():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with db_session() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS patients (
                patient_id SERIAL PRIMARY KEY,
                full_name VARCHAR(150) NOT NULL,
                birth_date DATE NOT NULL,
                oms_policy VARCHAR(16) NOT NULL UNIQUE,
                phone VARCHAR(30),
                address VARCHAR(250)
            );

            CREATE TABLE IF NOT EXISTS doctors (
                doctor_id SERIAL PRIMARY KEY,
                full_name VARCHAR(150) NOT NULL,
                specialization VARCHAR(100) NOT NULL,
                cabinet_number VARCHAR(20) NOT NULL,
                work_schedule VARCHAR(100) NOT NULL,
                phone VARCHAR(30)
            );

            CREATE TABLE IF NOT EXISTS appointments (
                appointment_id SERIAL PRIMARY KEY,
                ticket_number VARCHAR(30) NOT NULL UNIQUE,
                patient_id INTEGER NOT NULL,
                doctor_id INTEGER NOT NULL,
                appointment_date DATE NOT NULL,
                appointment_time VARCHAR(10) NOT NULL,
                status VARCHAR(30) NOT NULL DEFAULT 'Запланирован',
                notes TEXT,
                FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE RESTRICT,
                FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id) ON DELETE RESTRICT
            );
            """
        )

        cur.execute("SELECT COUNT(*) AS cnt FROM doctors;")
        if cur.fetchone()["cnt"] == 0:
            cur.executemany(
                """
                INSERT INTO doctors (full_name, specialization, cabinet_number, work_schedule, phone)
                VALUES (%s, %s, %s, %s, %s)
                """,
                [
                    ("Иванова Елена Сергеевна", "Терапевт", "101", "08:00-14:00", "+7 (900) 111-22-33"),
                    ("Смирнов Алексей Викторович", "Хирург", "205", "09:00-15:00", "+7 (900) 222-33-44"),
                    ("Петрова Ольга Николаевна", "Офтальмолог", "302", "10:00-16:00", "+7 (900) 333-44-55"),
                ],
            )

        cur.execute("SELECT COUNT(*) AS cnt FROM patients;")
        if cur.fetchone()["cnt"] == 0:
            cur.executemany(
                """
                INSERT INTO patients (full_name, birth_date, oms_policy, phone, address)
                VALUES (%s, %s, %s, %s, %s)
                """,
                [
                    ("Соколов Дмитрий Андреевич", "1992-05-14", "1234567890123456", "+7 (911) 444-55-66", "ул. Ленина, д. 12, кв. 4"),
                    ("Морозова Анна Павловна", "1988-11-23", "6543210987654321", "+7 (911) 555-66-77", "пр. Мира, д. 8, кв. 19"),
                ],
            )

        cur.execute("SELECT COUNT(*) AS cnt FROM appointments;")
        if cur.fetchone()["cnt"] == 0:
            cur.execute(
                """
                INSERT INTO appointments (ticket_number, patient_id, doctor_id, appointment_date, appointment_time, status, notes)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                ("Т-2026-001", 1, 1, "2026-12-01", "09:00", "Запланирован", "Плановый осмотр"),
            )