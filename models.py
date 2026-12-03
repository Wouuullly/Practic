from dataclasses import dataclass
from typing import Optional


@dataclass
class Patient:
    full_name: str
    birth_date: str
    oms_policy: str
    phone: Optional[str] = None
    address: Optional[str] = None
    patient_id: Optional[int] = None


@dataclass
class Doctor:
    full_name: str
    specialization: str
    cabinet_number: str
    work_schedule: str
    phone: Optional[str] = None
    doctor_id: Optional[int] = None


@dataclass
class Appointment:
    ticket_number: str
    patient_id: int
    doctor_id: int
    appointment_date: str
    appointment_time: str
    status: str = "Запланирован"
    notes: Optional[str] = None
    appointment_id: Optional[int] = None
    patient_name: Optional[str] = None
    doctor_name: Optional[str] = None
    specialization: Optional[str] = None
    cabinet_number: Optional[str] = None
