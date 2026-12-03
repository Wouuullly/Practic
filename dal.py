import csv
import io
import re
from datetime import datetime
from typing import List, Optional, Tuple

from database import db_session
from models import Appointment, Doctor, Patient


def _parse_time_hhmm(time_str: str) -> int:
    """Переводит строку времени 'ЧЧ:ММ' в минуты от начала суток."""
    cleaned = time_str.strip()
    match = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", cleaned)
    if not match:
        raise ValueError("Некорректный формат времени. Используйте ЧЧ:ММ (например, 09:30).")
    hours, minutes = int(match.group(1)), int(match.group(2))
    return hours * 60 + minutes


def _parse_work_schedule(schedule_str: str) -> Tuple[int, int]:
    """
    Парсит график работы врача вида '08:00-14:00' или '08:00–14:00'
    и возвращает (start_minutes, end_minutes).
    """
    if not schedule_str:
        raise ValueError("У врача не задан график работы.")
    parts = re.split(r"\s*[-–—]\s*", schedule_str.strip())
    if len(parts) != 2:
        raise ValueError(f"Не удалось распознать график работы врача: '{schedule_str}'.")
    start_min = _parse_time_hhmm(parts[0].replace(".", ":"))
    end_min = _parse_time_hhmm(parts[1].replace(".", ":"))
    if end_min <= start_min:
        raise ValueError(f"Некорректный интервал графика врача: '{schedule_str}'.")
    return start_min, end_min


def _validate_date_yyyy_mm_dd(date_str: str) -> str:
    cleaned = date_str.strip()
    try:
        datetime.strptime(cleaned, "%Y-%m-%d")
    except ValueError:
        raise ValueError("Некорректный формат даты. Используйте ГГГГ-ММ-ДД (например, 2026-12-05).")
    return cleaned


class ClinicDAL:
    # --- ПАЦИЕНТЫ ---
    @staticmethod
    def get_patients(search: Optional[str] = None) -> List[dict]:
        query = "SELECT * FROM patients WHERE TRUE"
        params = []
        if search:
            query += " AND (full_name ILIKE %s OR oms_policy ILIKE %s)"
            pattern = f"%{search.strip()}%"
            params.extend([pattern, pattern])
        query += " ORDER BY full_name"
        with db_session() as cur:
            cur.execute(query, params)
            return [dict(r) for r in cur.fetchall()]

    @staticmethod
    def create_patient(patient: Patient) -> dict:
        with db_session() as cur:
            cur.execute(
                """
                INSERT INTO patients (full_name, birth_date, oms_policy, phone, address)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING *
                """,
                (patient.full_name, patient.birth_date, patient.oms_policy, patient.phone, patient.address),
            )
            return dict(cur.fetchone())

    @staticmethod
    def update_patient(patient_id: int, patient: Patient) -> Optional[dict]:
        with db_session() as cur:
            cur.execute(
                """
                UPDATE patients
                SET full_name = %s, birth_date = %s, oms_policy = %s, phone = %s, address = %s
                WHERE patient_id = %s
                RETURNING *
                """,
                (patient.full_name, patient.birth_date, patient.oms_policy, patient.phone, patient.address, patient_id),
            )
            row = cur.fetchone()
            return dict(row) if row else None

    @staticmethod
    def delete_patient(patient_id: int) -> bool:
        with db_session() as cur:
            cur.execute("DELETE FROM patients WHERE patient_id = %s;", (patient_id,))
            return cur.rowcount > 0

    # --- ВРАЧИ ---
    @staticmethod
    def get_doctors(search: Optional[str] = None, specialization: Optional[str] = None) -> List[dict]:
        query = "SELECT * FROM doctors WHERE TRUE"
        params = []
        if search:
            query += " AND (full_name ILIKE %s OR cabinet_number ILIKE %s)"
            pattern = f"%{search.strip()}%"
            params.extend([pattern, pattern])
        if specialization and specialization != "Все":
            query += " AND LOWER(specialization) = LOWER(%s)"
            params.append(specialization.strip())
        query += " ORDER BY full_name"
        with db_session() as cur:
            cur.execute(query, params)
            return [dict(r) for r in cur.fetchall()]

    @staticmethod
    def create_doctor(doctor: Doctor) -> dict:
        with db_session() as cur:
            cur.execute(
                """
                INSERT INTO doctors (full_name, specialization, cabinet_number, work_schedule, phone)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING *
                """,
                (doctor.full_name, doctor.specialization, doctor.cabinet_number, doctor.work_schedule, doctor.phone),
            )
            return dict(cur.fetchone())

    @staticmethod
    def update_doctor(doctor_id: int, doctor: Doctor) -> Optional[dict]:
        with db_session() as cur:
            cur.execute(
                """
                UPDATE doctors
                SET full_name = %s, specialization = %s, cabinet_number = %s, work_schedule = %s, phone = %s
                WHERE doctor_id = %s
                RETURNING *
                """,
                (doctor.full_name, doctor.specialization, doctor.cabinet_number, doctor.work_schedule, doctor.phone, doctor_id),
            )
            row = cur.fetchone()
            return dict(row) if row else None

    @staticmethod
    def delete_doctor(doctor_id: int) -> bool:
        with db_session() as cur:
            cur.execute("DELETE FROM doctors WHERE doctor_id = %s;", (doctor_id,))
            return cur.rowcount > 0

    @staticmethod
    def import_doctors_from_csv(csv_content: str) -> dict:
        reader = csv.DictReader(io.StringIO(csv_content), delimiter=";")
        if reader.fieldnames and len(reader.fieldnames) == 1 and "," in reader.fieldnames[0]:
            reader = csv.DictReader(io.StringIO(csv_content), delimiter=",")

        imported = 0
        errors = []
        with db_session() as cur:
            for idx, row in enumerate(reader, start=2):
                full_name = (row.get("full_name") or "").strip()
                specialization = (row.get("specialization") or "").strip()
                cabinet = (row.get("cabinet_number") or "").strip()
                schedule = (row.get("work_schedule") or "08:00-14:00").strip()
                phone = (row.get("phone") or "").strip() or None

                if not full_name or not specialization or not cabinet:
                    errors.append(f"Строка {idx}: не заполнены обязательные поля (ФИО, специальность, кабинет)")
                    continue

                cur.execute(
                    """
                    INSERT INTO doctors (full_name, specialization, cabinet_number, work_schedule, phone)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (full_name, specialization, cabinet, schedule, phone),
                )
                imported += 1

        return {"imported": imported, "errors": errors}

    # --- ПРИЁМЫ (ТАЛОНЫ) ---
    @staticmethod
    def get_appointments(
        search: Optional[str] = None,
        doctor_id: Optional[int] = None,
        appointment_date: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[dict]:
        query = """
            SELECT
                a.appointment_id,
                a.ticket_number,
                a.patient_id,
                a.doctor_id,
                a.appointment_date,
                a.appointment_time,
                a.status,
                a.notes,
                p.full_name AS patient_name,
                p.oms_policy AS patient_oms,
                p.birth_date AS patient_birth_date,
                d.full_name AS doctor_name,
                d.specialization AS specialization,
                d.cabinet_number AS cabinet_number
            FROM appointments a
            JOIN patients p ON a.patient_id = p.patient_id
            JOIN doctors d ON a.doctor_id = d.doctor_id
            WHERE TRUE
        """
        params = []
        if search:
            query += " AND (p.full_name ILIKE %s OR a.ticket_number ILIKE %s OR d.full_name ILIKE %s)"
            pattern = f"%{search.strip()}%"
            params.extend([pattern, pattern, pattern])
        if doctor_id:
            query += " AND a.doctor_id = %s"
            params.append(doctor_id)
        if appointment_date:
            query += " AND a.appointment_date = %s"
            params.append(appointment_date)
        if status and status != "Все":
            query += " AND a.status = %s"
            params.append(status)

        query += " ORDER BY a.appointment_date DESC, a.appointment_time ASC"
        with db_session() as cur:
            cur.execute(query, params)
            rows = [dict(r) for r in cur.fetchall()]
            for r in rows:
                if r.get("appointment_date") is not None:
                    r["appointment_date"] = str(r["appointment_date"])
                if r.get("patient_birth_date") is not None:
                    r["patient_birth_date"] = str(r["patient_birth_date"])
            return rows

    @staticmethod
    def _validate_appointment_slot(
        cur,
        doctor_id: int,
        appointment_date: str,
        appointment_time: str,
        exclude_appointment_id: Optional[int] = None,
        slot_duration_minutes: int = 30,
    ) -> Tuple[str, str]:
        """Проверяет дату, время по графику врача и отсутствие двойной записи."""
        valid_date = _validate_date_yyyy_mm_dd(appointment_date)
        appt_minutes = _parse_time_hhmm(appointment_time)
        normalized_time = f"{appt_minutes // 60:02d}:{appt_minutes % 60:02d}"

        cur.execute(
            "SELECT full_name, work_schedule FROM doctors WHERE doctor_id = %s;",
            (doctor_id,),
        )
        doc_row = cur.fetchone()
        if not doc_row:
            raise ValueError("Выбранный врач не найден в базе данных.")

        start_min, end_min = _parse_work_schedule(doc_row["work_schedule"])
        # Время начала приёма должно быть не раньше начала смены и заканчиваться не позже конца смены
        if appt_minutes < start_min or (appt_minutes + slot_duration_minutes) > end_min:
            raise ValueError(
                f"Время {normalized_time} выходит за рамки графика врача "
                f"({doc_row['full_name']}: {doc_row['work_schedule']})."
            )

        conflict_query = """
            SELECT appointment_id, ticket_number FROM appointments
            WHERE doctor_id = %s
              AND appointment_date = %s
              AND appointment_time = %s
              AND status != 'Отменён'
        """
        params = [doctor_id, valid_date, normalized_time]
        if exclude_appointment_id is not None:
            conflict_query += " AND appointment_id != %s"
            params.append(exclude_appointment_id)

        cur.execute(conflict_query, params)
        if cur.fetchone():
            raise ValueError(
                f"На {valid_date} в {normalized_time} у врача {doc_row['full_name']} уже есть активная запись."
            )

        return valid_date, normalized_time

    @staticmethod
    def create_appointment(appt: Appointment) -> dict:
        with db_session() as cur:
            valid_date, normalized_time = ClinicDAL._validate_appointment_slot(
                cur=cur,
                doctor_id=appt.doctor_id,
                appointment_date=appt.appointment_date,
                appointment_time=appt.appointment_time,
            )

            ticket_num = appt.ticket_number or f"Т-{datetime.now().strftime('%Y%m%d%H%M%S')}"
            cur.execute(
                """
                INSERT INTO appointments
                    (ticket_number, patient_id, doctor_id, appointment_date, appointment_time, status, notes)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING appointment_id
                """,
                (
                    ticket_num,
                    appt.patient_id,
                    appt.doctor_id,
                    valid_date,
                    normalized_time,
                    appt.status or "Запланирован",
                    appt.notes,
                ),
            )
            new_id = cur.fetchone()["appointment_id"]

        for r in ClinicDAL.get_appointments():
            if r["appointment_id"] == new_id:
                return r
        return {"appointment_id": new_id}

    @staticmethod
    def update_appointment(appointment_id: int, appt: Appointment) -> Optional[dict]:
        with db_session() as cur:
            valid_date = _validate_date_yyyy_mm_dd(appt.appointment_date)
            appt_minutes = _parse_time_hhmm(appt.appointment_time)
            normalized_time = f"{appt_minutes // 60:02d}:{appt_minutes % 60:02d}"

            if appt.status != "Отменён":
                valid_date, normalized_time = ClinicDAL._validate_appointment_slot(
                    cur=cur,
                    doctor_id=appt.doctor_id,
                    appointment_date=appt.appointment_date,
                    appointment_time=appt.appointment_time,
                    exclude_appointment_id=appointment_id,
                )

            cur.execute(
                """
                UPDATE appointments
                SET ticket_number = %s, patient_id = %s, doctor_id = %s,
                    appointment_date = %s, appointment_time = %s, status = %s, notes = %s
                WHERE appointment_id = %s
                """,
                (
                    appt.ticket_number,
                    appt.patient_id,
                    appt.doctor_id,
                    valid_date,
                    normalized_time,
                    appt.status,
                    appt.notes,
                    appointment_id,
                ),
            )
            if cur.rowcount == 0:
                return None

        for r in ClinicDAL.get_appointments():
            if r["appointment_id"] == appointment_id:
                return r
        return None

    @staticmethod
    def cancel_appointment(appointment_id: int) -> Optional[dict]:
        with db_session() as cur:
            cur.execute(
                "UPDATE appointments SET status = 'Отменён' WHERE appointment_id = %s;",
                (appointment_id,),
            )
            if cur.rowcount == 0:
                return None

        for r in ClinicDAL.get_appointments():
            if r["appointment_id"] == appointment_id:
                return r
        return None

    @staticmethod
    def delete_appointment(appointment_id: int) -> bool:
        with db_session() as cur:
            cur.execute("DELETE FROM appointments WHERE appointment_id = %s;", (appointment_id,))
            return cur.rowcount > 0

    @staticmethod
    def complete_appointment(appointment_id: int) -> Optional[dict]:
        with db_session() as cur:
            cur.execute(
                "UPDATE appointments SET status = 'Завершён' WHERE appointment_id = %s;",
                (appointment_id,),
            )
            if cur.rowcount == 0:
                return None

        for r in ClinicDAL.get_appointments():
            if r["appointment_id"] == appointment_id:
                return r
        return None

    @staticmethod
    def auto_complete_past_appointments() -> int:
        """Переводит в статус 'Завершён' записи со статусом 'Запланирован', время которых уже прошло."""
        now = datetime.now()
        updated_total = 0
        with db_session() as cur:
            cur.execute(
                """
                SELECT appointment_id, appointment_date, appointment_time
                FROM appointments
                WHERE status = 'Запланирован';
                """
            )
            rows = cur.fetchall()
            for row in rows:
                appt_date_str = str(row["appointment_date"])
                appt_time_str = str(row["appointment_time"]).strip()
                try:
                    appt_dt = datetime.strptime(f"{appt_date_str} {appt_time_str}", "%Y-%m-%d %H:%M")
                except ValueError:
                    continue

                if appt_dt <= now:
                    cur.execute(
                        "UPDATE appointments SET status = 'Завершён' WHERE appointment_id = %s;",
                        (row["appointment_id"],),
                    )
                    updated_total += cur.rowcount

        return updated_total
