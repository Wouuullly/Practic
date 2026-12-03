import os
from datetime import datetime
from typing import List

from docx import Document
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


def _find_cyrillic_fonts():
    regular_candidates = [
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibri.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    bold_candidates = [
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/calibrib.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    italic_candidates = [
        "C:/Windows/Fonts/ariali.ttf",
        "C:/Windows/Fonts/calibrii.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf",
    ]
    reg = next((p for p in regular_candidates if os.path.exists(p)), None)
    bld = next((p for p in bold_candidates if os.path.exists(p)), reg)
    itl = next((p for p in italic_candidates if os.path.exists(p)), reg)
    return reg, bld, itl


class ReportGenerator:
    @staticmethod
    def ensure_ticket_template(template_path: str = "ticket_template.docx") -> str:
        if not os.path.exists(template_path):
            doc = Document()
            doc.add_heading("ТАЛОН НА ПРИЁМ К ВРАЧУ", level=1)
            doc.add_paragraph("Номер талона: {{ticket_number}}")
            doc.add_paragraph("Пациент: {{patient_name}} (Полис ОМС: {{patient_oms}})")
            doc.add_paragraph("Врач: {{doctor_name}} — {{specialization}}")
            doc.add_paragraph("Кабинет: {{cabinet_number}}")
            doc.add_paragraph("Дата и время приёма: {{appointment_date}} в {{appointment_time}}")
            doc.add_paragraph("Статус: {{status}}")
            doc.add_paragraph("Примечание: {{notes}}")
            doc.save(template_path)
        return template_path

    @staticmethod
    def generate_ticket_docx(appointment: dict, output_path: str, template_path: str = "ticket_template.docx") -> str:
        ReportGenerator.ensure_ticket_template(template_path)
        doc = Document(template_path)
        replacements = {
            "{{ticket_number}}": str(appointment.get("ticket_number", "")),
            "{{patient_name}}": str(appointment.get("patient_name", "")),
            "{{patient_oms}}": str(appointment.get("patient_oms", "")),
            "{{doctor_name}}": str(appointment.get("doctor_name", "")),
            "{{specialization}}": str(appointment.get("specialization", "")),
            "{{cabinet_number}}": str(appointment.get("cabinet_number", "")),
            "{{appointment_date}}": str(appointment.get("appointment_date", "")),
            "{{appointment_time}}": str(appointment.get("appointment_time", "")),
            "{{status}}": str(appointment.get("status", "")),
            "{{notes}}": str(appointment.get("notes") or "—"),
        }
        for paragraph in doc.paragraphs:
            for key, val in replacements.items():
                if key in paragraph.text:
                    paragraph.text = paragraph.text.replace(key, val)
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for key, val in replacements.items():
                        if key in cell.text:
                            cell.text = cell.text.replace(key, val)
        doc.save(output_path)
        return output_path

    @staticmethod
    def generate_schedule_xlsx(doctors: List[dict], appointments: List[dict], output_path: str) -> str:
        wb = Workbook()
        ws = wb.active
        ws.title = "Расписание врачей"

        headers = ["ID врача", "ФИО врача", "Специальность", "Кабинет", "График работы", "Записей в системе"]
        ws.append(headers)

        header_fill = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.font = Font(bold=True)
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center", vertical="center")

        for doc_item in doctors:
            doc_id = doc_item.get("doctor_id")
            active_count = sum(
                1 for a in appointments if a.get("doctor_id") == doc_id and a.get("status") != "Отменён"
            )
            ws.append(
                [
                    doc_id,
                    doc_item.get("full_name", ""),
                    doc_item.get("specialization", ""),
                    doc_item.get("cabinet_number", ""),
                    doc_item.get("work_schedule", ""),
                    active_count,
                ]
            )

        for column_cells in ws.columns:
            max_len = max(len(str(c.value or "")) for c in column_cells)
            ws.column_dimensions[column_cells[0].column_letter].width = max(max_len + 4, 14)

        wb.save(output_path)
        return output_path

    @staticmethod
    def generate_visit_certificate_pdf(appointment: dict, output_path: str) -> str:
        """Формирует медицинскую справку о посещении поликлиники в стиле официального бланка."""
        width, height = A4
        c = canvas.Canvas(output_path, pagesize=A4)

        reg_path, bold_path, italic_path = _find_cyrillic_fonts()
        if reg_path:
            pdfmetrics.registerFont(TTFont("MedReg", reg_path))
            pdfmetrics.registerFont(TTFont("MedBold", bold_path))
            pdfmetrics.registerFont(TTFont("MedItalic", italic_path))
            f_reg, f_bold, f_ital = "MedReg", "MedBold", "MedItalic"
        else:
            f_reg, f_bold, f_ital = "Helvetica", "Helvetica-Bold", "Helvetica-Oblique"

        margin_x = 45
        box_w = width - 2 * margin_x
        navy = colors.HexColor("#1B365D")
        slate = colors.HexColor("#334155")
        border_col = colors.HexColor("#64748B")
        tint_bg = colors.HexColor("#F8FAFC")

        # Внешняя рамка официального бланка
        c.setStrokeColor(navy)
        c.setLineWidth(1.5)
        c.rect(margin_x - 8, 35, box_w + 16, height - 70, stroke=1, fill=0)

        # Шапка медицинского учреждения (угловой штамп)
        y = height - 62
        c.setFillColor(navy)
        c.setFont(f_bold, 10)
        c.drawCentredString(width / 2, y, "ГОРОДСКАЯ ПОЛИКЛИНИКА № 5 (АРМ РЕГИСТРАТУРЫ)")
        y -= 14
        c.setFillColor(slate)
        c.setFont(f_reg, 8.5)
        c.drawCentredString(
            width / 2,
            y,
            "Медицинская документация • Учётная форма № 027/у (справка о факте обращения / посещения)",
        )
        y -= 10
        c.setStrokeColor(navy)
        c.setLineWidth(1.0)
        c.line(margin_x, y, width - margin_x, y)

        # Заголовок документа и номер талона
        y -= 24
        c.setFillColor(navy)
        c.setFont(f_bold, 14)
        c.drawCentredString(width / 2, y, "МЕДИЦИНСКАЯ СПРАВКА")
        y -= 16
        c.setFont(f_bold, 10)
        c.drawCentredString(width / 2, y, "о посещении врача / факте обращения в медицинскую организацию")

        ticket_no = str(appointment.get("ticket_number") or "—")
        issue_date = datetime.now().strftime("%d.%m.%Y %H:%M")
        y -= 18
        c.setFillColor(slate)
        c.setFont(f_reg, 9.5)
        c.drawString(margin_x, y, f"Регистрационный № талона: {ticket_no}")
        c.drawRightString(width - margin_x, y, f"Дата выдачи: {issue_date}")

        # Блок сведений о пациенте и приёме
        y -= 14
        block_top = y
        block_h = 225
        c.setFillColor(tint_bg)
        c.setStrokeColor(border_col)
        c.setLineWidth(0.8)
        c.rect(margin_x, block_top - block_h, box_w, block_h, stroke=1, fill=1)

        patient_name = str(appointment.get("patient_name") or "—")
        birth_date = str(appointment.get("patient_birth_date") or "—")
        oms_policy = str(appointment.get("patient_oms") or "—")
        doctor_name = str(appointment.get("doctor_name") or "—")
        specialization = str(appointment.get("specialization") or "—")
        cabinet_no = str(appointment.get("cabinet_number") or "—")
        appt_date = str(appointment.get("appointment_date") or "—")
        appt_time = str(appointment.get("appointment_time") or "—")
        status = str(appointment.get("status") or "—")
        notes = str(appointment.get("notes") or "Жалобы и особые отметки не зафиксированы")

        rows = [
            ("1. ФИО пациента:", patient_name),
            ("2. Дата рождения:", birth_date),
            ("3. Полис ОМС:", oms_policy),
            ("4. Лечащий врач:", f"{doctor_name} — {specialization}"),
            ("5. Кабинет приёма:", f"№ {cabinet_no}"),
            ("6. Дата и время приёма:", f"{appt_date} в {appt_time}"),
            ("7. Статус посещения:", status),
        ]

        cur_y = block_top - 22
        label_x = margin_x + 12
        val_x = margin_x + 185
        for lbl, val in rows:
            c.setFillColor(slate)
            c.setFont(f_bold, 10)
            c.drawString(label_x, cur_y, lbl)
            c.setFillColor(colors.black)
            c.setFont(f_reg, 10)
            c.drawString(val_x, cur_y, val[:62])
            c.setStrokeColor(colors.HexColor("#E2E8F0"))
            c.setLineWidth(0.5)
            c.line(margin_x + 10, cur_y - 6, width - margin_x - 10, cur_y - 6)
            cur_y -= 24

        c.setFillColor(slate)
        c.setFont(f_bold, 10)
        c.drawString(label_x, cur_y, "8. Заключение / примечание:")
        c.setFillColor(colors.black)
        c.setFont(f_reg, 9.5)
        c.drawString(val_x, cur_y, notes[:62])
        if len(notes) > 62:
            c.drawString(val_x, cur_y - 14, notes[62:124])

        # Текст официального подтверждения
        y = block_top - block_h - 26
        c.setFillColor(colors.black)
        c.setFont(f_reg, 9.5)
        c.drawString(
            margin_x,
            y,
            "Настоящая справка выдана для предъявления по месту требования и подтверждает факт обращения в поликлинику.",
        )

        # Подписи врача, заведующего отделением и место печати (МП)
        y -= 48
        c.setFillColor(slate)
        c.setFont(f_reg, 9.5)
        c.drawString(margin_x, y, "Лечащий врач:")
        c.line(margin_x + 105, y - 2, margin_x + 255, y - 2)
        c.setFont(f_ital, 8)
        c.drawCentredString(margin_x + 180, y - 13, "(подпись / расшифровка)")

        c.setFont(f_reg, 9.5)
        c.drawRightString(width - margin_x - 150, y, "Зав. отделением:")
        c.line(width - margin_x - 142, y - 2, width - margin_x, y - 2)
        c.setFont(f_ital, 8)
        c.drawCentredString(width - margin_x - 71, y - 13, "(подпись)")

        # Круглая отметка «М.П.» (Место печати)
        seal_x = margin_x + 95
        seal_y = y - 55
        c.setStrokeColor(navy)
        c.setLineWidth(1.2)
        c.circle(seal_x, seal_y, 28, stroke=1, fill=0)
        c.setLineWidth(0.6)
        c.circle(seal_x, seal_y, 24, stroke=1, fill=0)
        c.setFillColor(navy)
        c.setFont(f_bold, 9)
        c.drawCentredString(seal_x, seal_y + 4, "М.П.")
        c.setFont(f_reg, 6.5)
        c.drawCentredString(seal_x, seal_y - 7, "ПОЛИКЛИНИКА № 5")

        c.setFillColor(slate)
        c.setFont(f_reg, 8.5)
        c.drawRightString(width - margin_x, seal_y + 4, "Документ сформирован автоматически в АИС «Регистратура поликлиники»")

        c.save()
        return output_path
