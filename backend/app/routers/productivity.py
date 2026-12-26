from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel

from app.services import productivity_service

router = APIRouter(prefix="/productivity", tags=["Productivity Tools"])


class PasswordRequest(BaseModel):
    length: int = 16
    uppercase: bool = True
    lowercase: bool = True
    numbers: bool = True
    symbols: bool = True
    exclude_ambiguous: bool = False
    quantity: int = 1


class AgeRequest(BaseModel):
    birth_date: str
    reference_date: Optional[str] = None


class DateDiffRequest(BaseModel):
    start_date: str
    end_date: str
    include_end_day: bool = False


class DateAddRequest(BaseModel):
    start_date: str
    operation: str = "add"
    years: int = 0
    months: int = 0
    weeks: int = 0
    days: int = 0


class PercentageRequest(BaseModel):
    mode: str = "of"
    value_a: float
    value_b: float


class GstRequest(BaseModel):
    amount: float
    rate: float = 18.0
    mode: str = "exclusive"


class UnitConvertRequest(BaseModel):
    category: str
    value: float
    from_unit: str
    to_unit: str


@router.post("/password", summary="Generate cryptographically secure passwords")
async def password_endpoint(payload: PasswordRequest):
    return productivity_service.generate_password(
        length=payload.length,
        uppercase=payload.uppercase,
        lowercase=payload.lowercase,
        numbers=payload.numbers,
        symbols=payload.symbols,
        exclude_ambiguous=payload.exclude_ambiguous,
        quantity=payload.quantity,
    )


@router.post("/age", summary="Calculate exact age and next birthday countdown")
async def age_endpoint(payload: AgeRequest):
    return productivity_service.calculate_age(payload.birth_date, payload.reference_date)


@router.post("/date-diff", summary="Calculate exact difference between two dates")
async def date_diff_endpoint(payload: DateDiffRequest):
    return productivity_service.calculate_date_difference(
        payload.start_date, payload.end_date, include_end_day=payload.include_end_day
    )


@router.post("/date-add", summary="Add or subtract duration from a date")
async def date_add_endpoint(payload: DateAddRequest):
    return productivity_service.add_subtract_date(
        payload.start_date,
        operation=payload.operation,
        years=payload.years,
        months=payload.months,
        weeks=payload.weeks,
        days=payload.days,
    )


@router.post("/percentage", summary="Perform percentage calculations")
async def percentage_endpoint(payload: PercentageRequest):
    return productivity_service.calculate_percentage(
        payload.mode, payload.value_a, payload.value_b
    )


@router.post("/gst", summary="Calculate GST exclusive or inclusive tax breakdown")
async def gst_endpoint(payload: GstRequest):
    return productivity_service.calculate_gst(
        payload.amount, payload.rate, mode=payload.mode
    )


@router.get("/units", summary="List supported unit conversion categories and units")
async def list_units_endpoint():
    return productivity_service.get_unit_categories()


@router.post("/unit-convert", summary="Convert values between units")
async def unit_convert_endpoint(payload: UnitConvertRequest):
    return productivity_service.convert_unit(
        payload.category, payload.value, payload.from_unit, payload.to_unit
    )
