"""Booking errors. Each has a stable code; the dialogue layer turns codes into patient-friendly text."""
from __future__ import annotations


class BookingError(Exception):
    code = "booking_error"

    def __init__(self, message: str = "", **info: object):
        super().__init__(message or self.code)
        self.info = info


class UnknownService(BookingError):
    code = "unknown_service"


class UnknownProvider(BookingError):
    code = "unknown_provider"


class ServiceNotOffered(BookingError):
    """This provider does not do this kind of appointment."""
    code = "service_not_offered"


class OffGrid(BookingError):
    code = "off_grid"


class InPast(BookingError):
    """Start is in the past or earlier than the minimum lead time."""
    code = "too_soon"


class BeyondWindow(BookingError):
    code = "beyond_window"


class ClinicClosed(BookingError):
    """Holiday, Sunday, or the provider does not work at that time."""
    code = "closed"


class ProviderAbsent(BookingError):
    code = "provider_absent"


class SlotTaken(BookingError):
    code = "slot_taken"


class PatientBusy(BookingError):
    """The patient already has an appointment overlapping this time."""
    code = "patient_busy"


class TooManyAppointments(BookingError):
    code = "too_many_appointments"


class NotFound(BookingError):
    code = "not_found"


class NotAllowed(BookingError):
    """The actor may not act on this appointment / patient."""
    code = "not_allowed"


class NotUpcoming(BookingError):
    """Already cancelled, completed, or in the past."""
    code = "not_upcoming"


class TooLateToChange(BookingError):
    code = "too_late_to_change"
