import os
import tempfile
import unittest

from dal import ClinicDAL
from database import db_session, init_db
from models import Appointment
from reports import ReportGenerator


class TestClinicModule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()

    def tearDown(self):
        with db_session() as cur:
            cur.execute("DELETE FROM appointments WHERE ticket_number LIKE 'Т-TEST-%';")
            cur.execute("DELETE FROM doctors WHERE full_name = 'Сидоров Пётр Иванович';")

    # --- ПОЛОЖИТЕЛЬНЫЕ ТЕСТЫ ---
    def test_pos_create_complete_and_cancel_appointment(self):
        appt = ClinicDAL.create_appointment(
            Appointment(
                ticket_number="Т-TEST-POS-01",
                patient_id=1,
                doctor_id=1,
                appointment_date="2026-12-10",
                appointment_time="11:00",
                notes="Первичный приём",
            )
        )
        self.assertEqual(appt["status"], "Запланирован")

        completed = ClinicDAL.complete_appointment(appt["appointment_id"])
        self.assertEqual(completed["status"], "Завершён")

        cancelled = ClinicDAL.cancel_appointment(appt["appointment_id"])
        self.assertEqual(cancelled["status"], "Отменён")

    def test_pos_import_doctors_csv(self):
        csv_data = (
            "full_name;specialization;cabinet_number;work_schedule;phone\n"
            "Сидоров Пётр Иванович;Лор;115;09:00-14:00;+7 (900) 555-11-22\n"
        )
        res = ClinicDAL.import_doctors_from_csv(csv_data)
        self.assertEqual(res["imported"], 1)
        self.assertEqual(len(res["errors"]), 0)
        doctors = ClinicDAL.get_doctors(search="Сидоров")
        self.assertEqual(len(doctors), 1)

    def test_pos_generate_reports(self):
        appts = ClinicDAL.get_appointments()
        self.assertTrue(len(appts) > 0)
        sample_appt = appts[0]

        with tempfile.TemporaryDirectory() as tmp_dir:
            docx_out = os.path.join(tmp_dir, "ticket.docx")
            xlsx_out = os.path.join(tmp_dir, "schedule.xlsx")
            pdf_out = os.path.join(tmp_dir, "cert.pdf")

            ReportGenerator.generate_ticket_docx(sample_appt, docx_out, os.path.join(tmp_dir, "tpl.docx"))
            ReportGenerator.generate_schedule_xlsx(ClinicDAL.get_doctors(), appts, xlsx_out)
            ReportGenerator.generate_visit_certificate_pdf(sample_appt, pdf_out)

            self.assertTrue(os.path.exists(docx_out))
            self.assertTrue(os.path.exists(xlsx_out))
            self.assertTrue(os.path.exists(pdf_out))

    # --- ОТРИЦАТЕЛЬНЫЕ ТЕСТЫ ---
    def test_neg_prevent_double_booking(self):
        ClinicDAL.create_appointment(
            Appointment(
                ticket_number="Т-TEST-NEG-01",
                patient_id=1,
                doctor_id=2,
                appointment_date="2026-12-11",
                appointment_time="10:30",
            )
        )
        with self.assertRaises(ValueError):
            ClinicDAL.create_appointment(
                Appointment(
                    ticket_number="Т-TEST-NEG-02",
                    patient_id=2,
                    doctor_id=2,
                    appointment_date="2026-12-11",
                    appointment_time="10:30",
                )
            )

    def test_neg_outside_doctor_schedule(self):
        # Врач 1 работает 08:00-14:00, время 15:00 вне графика
        with self.assertRaises(ValueError):
            ClinicDAL.create_appointment(
                Appointment(
                    ticket_number="Т-TEST-NEG-03",
                    patient_id=1,
                    doctor_id=1,
                    appointment_date="2026-12-12",
                    appointment_time="15:00",
                )
            )

    def test_neg_invalid_date_or_time_format(self):
        with self.assertRaises(ValueError):
            ClinicDAL.create_appointment(
                Appointment(
                    ticket_number="Т-TEST-NEG-04",
                    patient_id=1,
                    doctor_id=1,
                    appointment_date="12.12.2026",
                    appointment_time="09:00",
                )
            )
        with self.assertRaises(ValueError):
            ClinicDAL.create_appointment(
                Appointment(
                    ticket_number="Т-TEST-NEG-05",
                    patient_id=1,
                    doctor_id=1,
                    appointment_date="2026-12-12",
                    appointment_time="25:99",
                )
            )

    # --- НЕЙТРАЛЬНЫЕ / ГРАНИЧНЫЕ ТЕСТЫ ---
    def test_neu_rebook_after_cancellation(self):
        first = ClinicDAL.create_appointment(
            Appointment(
                ticket_number="Т-TEST-NEU-01",
                patient_id=1,
                doctor_id=2,
                appointment_date="2026-12-14",
                appointment_time="11:30",
            )
        )
        ClinicDAL.cancel_appointment(first["appointment_id"])

        second = ClinicDAL.create_appointment(
            Appointment(
                ticket_number="Т-TEST-NEU-02",
                patient_id=2,
                doctor_id=2,
                appointment_date="2026-12-14",
                appointment_time="11:30",
            )
        )
        self.assertEqual(second["status"], "Запланирован")
        self.assertEqual(second["appointment_time"], "11:30")

    def test_neu_filter_nonexistent_search_returns_empty(self):
        found = ClinicDAL.get_appointments(search="НесуществующийПациентXYZ")
        self.assertEqual(found, [])

    def test_neu_auto_complete_past_appointments_no_crash(self):
        count = ClinicDAL.auto_complete_past_appointments()
        self.assertIsInstance(count, int)
        self.assertGreaterEqual(count, 0)


if __name__ == "__main__":
    unittest.main()
