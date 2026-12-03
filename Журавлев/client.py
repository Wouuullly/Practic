import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from dal import ClinicDAL
from database import init_db
from models import Appointment
from reports import ReportGenerator


class ClinicClientApp:
    
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Регистратура поликлиники — АРМ регистратора (Вариант 5)")
        self.root.geometry("1150x680")

        init_db()

        self.appointments_cache = []
        self.doctors_cache = []
        self.patients_cache = []

        self._build_toolbar()
        self._build_tabs()
        self.refresh_all()

    def _build_toolbar(self):
        toolbar = ttk.Frame(self.root, padding=6)
        toolbar.pack(fill=tk.X)

        ttk.Button(toolbar, text="Записать на приём", command=self.open_new_appointment_dialog).pack(side=tk.LEFT, padx=3)
        ttk.Button(toolbar, text="Завершить запись", command=self.complete_selected_appointment).pack(side=tk.LEFT, padx=3)
        ttk.Button(toolbar, text="Отменить запись", command=self.cancel_selected_appointment).pack(side=tk.LEFT, padx=3)
        ttk.Button(toolbar, text="Импорт врачей (.csv)", command=self.import_doctors_csv).pack(side=tk.LEFT, padx=3)
        ttk.Separator(toolbar, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=6)
        ttk.Button(toolbar, text="Талон (.docx)", command=self.export_ticket_docx).pack(side=tk.LEFT, padx=3)
        ttk.Button(toolbar, text="Расписание (.xlsx)", command=self.export_schedule_xlsx).pack(side=tk.LEFT, padx=3)
        ttk.Button(toolbar, text="Справка (.pdf)", command=self.export_certificate_pdf).pack(side=tk.LEFT, padx=3)
        ttk.Button(toolbar, text="Обновить", command=self.refresh_all).pack(side=tk.RIGHT, padx=3)

    def _build_tabs(self):
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=6, pady=4)

        # Вкладка 1: Записи на приём
        self.tab_appts = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(self.tab_appts, text="Записи на приём")

        filter_bar = ttk.Frame(self.tab_appts)
        filter_bar.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(filter_bar, text="Поиск:").pack(side=tk.LEFT)
        self.search_var = tk.StringVar()
        ttk.Entry(filter_bar, textvariable=self.search_var, width=25).pack(side=tk.LEFT, padx=4)

        ttk.Label(filter_bar, text="Дата:").pack(side=tk.LEFT)
        self.date_filter_var = tk.StringVar()
        ttk.Entry(filter_bar, textvariable=self.date_filter_var, width=12).pack(side=tk.LEFT, padx=4)

        ttk.Label(filter_bar, text="Статус:").pack(side=tk.LEFT)
        self.status_filter_var = tk.StringVar(value="Все")
        ttk.Combobox(
            filter_bar,
            textvariable=self.status_filter_var,
            values=["Все", "Запланирован", "Завершён", "Отменён"],
            width=14,
            state="readonly",
        ).pack(side=tk.LEFT, padx=4)

        ttk.Button(filter_bar, text="Найти / Фильтр", command=self.load_appointments).pack(side=tk.LEFT, padx=4)

        cols_a = ("id", "ticket", "date", "time", "patient", "doctor", "spec", "cab", "status")
        self.tree_appts = ttk.Treeview(self.tab_appts, columns=cols_a, show="headings", height=18)
        headings_a = {
            "id": "ID",
            "ticket": "№ талона",
            "date": "Дата",
            "time": "Время",
            "patient": "Пациент",
            "doctor": "Врач",
            "spec": "Специальность",
            "cab": "Каб.",
            "status": "Статус",
        }
        for col, title in headings_a.items():
            self.tree_appts.heading(col, text=title)
            self.tree_appts.column(col, width=110 if col not in ("patient", "doctor") else 180)
        self.tree_appts.pack(fill=tk.BOTH, expand=True)

        # Вкладка 2: Расписание и справочник врачей
        self.tab_doctors = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(self.tab_doctors, text="Расписание и врачи")
        cols_d = ("id", "name", "spec", "cab", "schedule", "phone")
        self.tree_doctors = ttk.Treeview(self.tab_doctors, columns=cols_d, show="headings", height=18)
        for col, title in zip(cols_d, ["ID", "ФИО врача", "Специальность", "Кабинет", "График работы", "Телефон"]):
            self.tree_doctors.heading(col, text=title)
            self.tree_doctors.column(col, width=160)
        self.tree_doctors.pack(fill=tk.BOTH, expand=True)

        # Вкладка 3: Пациенты
        self.tab_patients = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(self.tab_patients, text="Пациенты")
        cols_p = ("id", "name", "birth", "oms", "phone", "address")
        self.tree_patients = ttk.Treeview(self.tab_patients, columns=cols_p, show="headings", height=18)
        for col, title in zip(cols_p, ["ID", "ФИО пациента", "Дата рождения", "Полис ОМС", "Телефон", "Адрес"]):
            self.tree_patients.heading(col, text=title)
            self.tree_patients.column(col, width=160)
        self.tree_patients.pack(fill=tk.BOTH, expand=True)

    def refresh_all(self):
        ClinicDAL.auto_complete_past_appointments()
        self.load_patients()
        self.load_doctors()
        self.load_appointments()

    def load_patients(self):
        try:
            self.patients_cache = ClinicDAL.get_patients()
            self.tree_patients.delete(*self.tree_patients.get_children())
            for p in self.patients_cache:
                self.tree_patients.insert(
                    "",
                    tk.END,
                    values=(
                        p["patient_id"],
                        p["full_name"],
                        str(p["birth_date"]),
                        p["oms_policy"],
                        p.get("phone") or "",
                        p.get("address") or "",
                    ),
                )
        except Exception as e:
            messagebox.showerror("Ошибка БД", f"Не удалось загрузить пациентов:\n{e}")

    def load_doctors(self):
        try:
            self.doctors_cache = ClinicDAL.get_doctors()
            self.tree_doctors.delete(*self.tree_doctors.get_children())
            for d in self.doctors_cache:
                self.tree_doctors.insert(
                    "",
                    tk.END,
                    values=(
                        d["doctor_id"],
                        d["full_name"],
                        d["specialization"],
                        d["cabinet_number"],
                        d["work_schedule"],
                        d.get("phone") or "",
                    ),
                )
        except Exception as e:
            messagebox.showerror("Ошибка БД", f"Не удалось загрузить врачей:\n{e}")

    def load_appointments(self):
        ClinicDAL.auto_complete_past_appointments()
        search = self.search_var.get().strip() or None
        appt_date = self.date_filter_var.get().strip() or None
        status = self.status_filter_var.get()
        status = None if status == "Все" else status

        try:
            self.appointments_cache = ClinicDAL.get_appointments(
                search=search,
                appointment_date=appt_date,
                status=status,
            )
            self.tree_appts.delete(*self.tree_appts.get_children())
            for a in self.appointments_cache:
                self.tree_appts.insert(
                    "",
                    tk.END,
                    values=(
                        a["appointment_id"],
                        a["ticket_number"],
                        a["appointment_date"],
                        a["appointment_time"],
                        a["patient_name"],
                        a["doctor_name"],
                        a["specialization"],
                        a["cabinet_number"],
                        a["status"],
                    ),
                )
        except Exception as e:
            messagebox.showerror("Ошибка БД", f"Не удалось загрузить записи:\n{e}")

    def _get_selected_appointment(self):
        sel = self.tree_appts.selection()
        if not sel:
            messagebox.showwarning("Внимание", "Выберите запись в таблице «Записи на приём».")
            return None
        appt_id = int(self.tree_appts.item(sel[0], "values")[0])
        for a in self.appointments_cache:
            if a["appointment_id"] == appt_id:
                return a
        return None
    
    def open_new_appointment_dialog(self):
        if not self.patients_cache or not self.doctors_cache:
            messagebox.showwarning("Внимание", "Сначала убедитесь, что в базе есть пациенты и врачи.")
            return

        win = tk.Toplevel(self.root)
        win.title("Новая запись на приём")
        win.geometry("440x350")

        patient_map = {f"{p['full_name']} ({p['oms_policy']})": p["patient_id"] for p in self.patients_cache}
        doctor_map = {
            f"{d['full_name']} — {d['specialization']} (каб. {d['cabinet_number']})": d for d in self.doctors_cache
        }

        ttk.Label(win, text="Пациент:").pack(anchor="w", padx=12, pady=(10, 2))
        cb_patient = ttk.Combobox(win, values=list(patient_map.keys()), width=52, state="readonly")
        cb_patient.current(0)
        cb_patient.pack(padx=12)

        ttk.Label(win, text="Врач:").pack(anchor="w", padx=12, pady=(8, 2))
        cb_doctor = ttk.Combobox(win, values=list(doctor_map.keys()), width=52, state="readonly")
        cb_doctor.current(0)
        cb_doctor.pack(padx=12)

        schedule_lbl = ttk.Label(win, text="", foreground="#1F4E79")
        schedule_lbl.pack(anchor="w", padx=12, pady=(4, 0))

        def update_schedule_hint(_event=None):
            doc = doctor_map[cb_doctor.get()]
            schedule_lbl.config(text=f"График приёма: {doc['work_schedule']} (каб. {doc['cabinet_number']})")

        cb_doctor.bind("<<ComboboxSelected>>", update_schedule_hint)
        update_schedule_hint()

        ttk.Label(win, text="Дата приёма (ГГГГ-ММ-ДД):").pack(anchor="w", padx=12, pady=(8, 2))
        ent_date = ttk.Entry(win, width=25)
        ent_date.insert(0, "2026-12-05")
        ent_date.pack(anchor="w", padx=12)

        ttk.Label(win, text="Время (ЧЧ:ММ):").pack(anchor="w", padx=12, pady=(8, 2))
        ent_time = ttk.Entry(win, width=25)
        ent_time.insert(0, "10:00")
        ent_time.pack(anchor="w", padx=12)

        ttk.Label(win, text="Примечание:").pack(anchor="w", padx=12, pady=(8, 2))
        ent_notes = ttk.Entry(win, width=52)
        ent_notes.pack(anchor="w", padx=12)

        def submit():
            appt_date = ent_date.get().strip()
            appt_time = ent_time.get().strip()
            if not appt_date or not appt_time:
                messagebox.showwarning("Внимание", "Укажите дату и время приёма.")
                return
            selected_doc = doctor_map[cb_doctor.get()]
            try:
                ClinicDAL.create_appointment(
                    Appointment(
                        ticket_number="",
                        patient_id=patient_map[cb_patient.get()],
                        doctor_id=selected_doc["doctor_id"],
                        appointment_date=appt_date,
                        appointment_time=appt_time,
                        status="Запланирован",
                        notes=ent_notes.get().strip() or None,
                    )
                )
                messagebox.showinfo("Успешно", "Пациент записан на приём.")
                win.destroy()
                self.load_appointments()
            except ValueError as e:
                messagebox.showerror("Ошибка записи", str(e))
            except Exception as e:
                messagebox.showerror("Ошибка БД", f"Не удалось создать запись:\n{e}")

        ttk.Button(win, text="Сохранить запись", command=submit).pack(pady=14)


    def cancel_selected_appointment(self):
        appt = self._get_selected_appointment()
        if not appt:
            return
        try:
            ClinicDAL.cancel_appointment(appt["appointment_id"])
            messagebox.showinfo("Отменено", f"Запись {appt['ticket_number']} отменена.")
            self.load_appointments()
        except Exception as e:
            messagebox.showerror("Ошибка БД", f"Не удалось отменить запись:\n{e}")

    def import_doctors_csv(self):
        path = filedialog.askopenfilename(title="Выберите CSV-файл со списком врачей", filetypes=[("CSV files", "*.csv")])
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8-sig") as f:
                content = f.read()
            res = ClinicDAL.import_doctors_from_csv(content)
            messagebox.showinfo(
                "Импорт завершён",
                f"Загружено врачей: {res.get('imported', 0)}\nОшибок: {len(res.get('errors', []))}",
            )
            self.load_doctors()
        except Exception as e:
            messagebox.showerror("Ошибка импорта", f"Не удалось импортировать файл:\n{e}")

    def export_ticket_docx(self):
        appt = self._get_selected_appointment()
        if not appt:
            return
        path = filedialog.asksaveasfilename(defaultextension=".docx", initialfile=f"talon_{appt['ticket_number']}.docx")
        if path:
            ReportGenerator.generate_ticket_docx(appt, path)
            messagebox.showinfo("Готово", f"Талон сохранён:\n{path}")

    def export_schedule_xlsx(self):
        path = filedialog.asksaveasfilename(defaultextension=".xlsx", initialfile="raspisanie_vrachey.xlsx")
        if path:
            ReportGenerator.generate_schedule_xlsx(self.doctors_cache, self.appointments_cache, path)
            messagebox.showinfo("Готово", f"Расписание сохранено:\n{path}")

    def export_certificate_pdf(self):
        appt = self._get_selected_appointment()
        if not appt:
            return
        path = filedialog.asksaveasfilename(defaultextension=".pdf", initialfile=f"spravka_{appt['ticket_number']}.pdf")
        if path:
            ReportGenerator.generate_visit_certificate_pdf(appt, path)
            messagebox.showinfo("Готово", f"Справка сохранена:\n{path}")

    def complete_selected_appointment(self):
        appt = self._get_selected_appointment()
        if not appt:
            return
        if appt["status"] == "Отменён":
            messagebox.showwarning("Внимание", "Нельзя завершить отменённую запись.")
            return
        if appt["status"] == "Завершён":
            messagebox.showinfo("Информация", f"Запись {appt['ticket_number']} уже завершена.")
            return
        try:
            ClinicDAL.complete_appointment(appt["appointment_id"])
            messagebox.showinfo("Завершено", f"Запись {appt['ticket_number']} отмечена как «Завершён».")
            self.load_appointments()
        except Exception as e:
            messagebox.showerror("Ошибка БД", f"Не удалось завершить запись:\n{e}")


if __name__ == "__main__":
    root = tk.Tk()
    app = ClinicClientApp(root)
    root.mainloop()
