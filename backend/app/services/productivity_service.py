import calendar
import math
import secrets
import string
from datetime import date, datetime, timedelta
from typing import Optional

from fastapi import HTTPException


AMBIGUOUS_CHARS = set("il1Lo0O")

ZODIAC_DATES = [
    ((1, 19), "Capricorn"),
    ((2, 18), "Aquarius"),
    ((3, 20), "Pisces"),
    ((4, 19), "Aries"),
    ((5, 20), "Taurus"),
    ((6, 20), "Gemini"),
    ((7, 22), "Cancer"),
    ((8, 22), "Leo"),
    ((9, 22), "Virgo"),
    ((10, 22), "Libra"),
    ((11, 21), "Scorpio"),
    ((12, 21), "Sagittarius"),
    ((12, 31), "Capricorn"),
]


def generate_password(
    length: int = 16,
    uppercase: bool = True,
    lowercase: bool = True,
    numbers: bool = True,
    symbols: bool = True,
    exclude_ambiguous: bool = False,
    quantity: int = 1,
) -> dict:
    length = max(4, min(128, int(length)))
    quantity = max(1, min(20, int(quantity)))

    pools = []
    if uppercase:
        pools.append(string.ascii_uppercase)
    if lowercase:
        pools.append(string.ascii_lowercase)
    if numbers:
        pools.append(string.digits)
    if symbols:
        pools.append("!@#$%^&*()-_=+[]{};:,.<>?")

    if not pools:
        raise HTTPException(
            status_code=400, detail="Select at least one character type."
        )

    if exclude_ambiguous:
        pools = ["".join(c for c in p if c not in AMBIGUOUS_CHARS) for p in pools]
        pools = [p for p in pools if p]

    alphabet = "".join(pools)
    if not alphabet:
        raise HTTPException(status_code=400, detail="No characters available with selected filters.")

    passwords = []
    for _ in range(quantity):
        chars = [secrets.choice(p) for p in pools if length >= len(pools)]
        while len(chars) < length:
            chars.append(secrets.choice(alphabet))
        # Fisher-Yates shuffle using secrets
        for i in range(len(chars) - 1, 0, -1):
            j = secrets.randbelow(i + 1)
            chars[i], chars[j] = chars[j], chars[i]
        passwords.append("".join(chars[:length]))

    entropy = round(length * math.log2(len(alphabet)), 1)
    if entropy < 40:
        strength = "Weak"
    elif entropy < 60:
        strength = "Fair"
    elif entropy < 80:
        strength = "Strong"
    else:
        strength = "Very Strong"

    return {
        "passwords": passwords,
        "length": length,
        "pool_size": len(alphabet),
        "entropy_bits": entropy,
        "strength": strength,
    }


def _parse_date(value: str, label: str = "date") -> date:
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError as exc:
        raise HTTPException(
            status_code=400, detail=f"Invalid {label} '{value}'. Use YYYY-MM-DD format."
        ) from exc


def _diff_ymd(start: date, end: date):
    if end < start:
        start, end = end, start
    years = end.year - start.year
    months = end.month - start.month
    days = end.day - start.day
    if days < 0:
        months -= 1
        prev_month = end.month - 1 or 12
        prev_year = end.year if end.month > 1 else end.year - 1
        days += calendar.monthrange(prev_year, prev_month)[1]
    if months < 0:
        years -= 1
        months += 12
    return years, months, days


def _get_zodiac(dob: date) -> str:
    md = (dob.month, dob.day)
    for cutoff, sign in ZODIAC_DATES:
        if md <= cutoff:
            return sign
    return "Capricorn"


def calculate_age(birth_date_str: str, reference_date_str: Optional[str] = None) -> dict:
    dob = _parse_date(birth_date_str, "birth date")
    ref = _parse_date(reference_date_str, "reference date") if reference_date_str else date.today()
    if dob > ref:
        raise HTTPException(status_code=400, detail="Birth date cannot be after the target date.")

    years, months, days = _diff_ymd(dob, ref)
    total_days = (ref - dob).days

    # Next birthday calculation
    try:
        next_bday = dob.replace(year=ref.year)
    except ValueError:
        next_bday = date(ref.year, 2, 28)
    if next_bday <= ref:
        try:
            next_bday = dob.replace(year=ref.year + 1)
        except ValueError:
            next_bday = date(ref.year + 1, 2, 28)
    days_until_next = (next_bday - ref).days

    return {
        "years": years,
        "months": months,
        "days": days,
        "total_months": years * 12 + months,
        "total_weeks": total_days // 7,
        "total_days": total_days,
        "total_hours": total_days * 24,
        "total_minutes": total_days * 24 * 60,
        "born_weekday": dob.strftime("%A"),
        "zodiac": _get_zodiac(dob),
        "next_birthday": next_bday.isoformat(),
        "next_birthday_weekday": next_bday.strftime("%A"),
        "days_until_next_birthday": days_until_next,
    }


def _add_months(d: date, months: int) -> date:
    total_m = (d.month - 1) + months
    year = d.year + total_m // 12
    month = (total_m % 12) + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def calculate_date_difference(
    start_date_str: str,
    end_date_str: str,
    include_end_day: bool = False,
) -> dict:
    start = _parse_date(start_date_str, "start date")
    end = _parse_date(end_date_str, "end date")
    ordered_start, ordered_end = (start, end) if start <= end else (end, start)
    adj_end = ordered_end + timedelta(days=1) if include_end_day else ordered_end

    years, months, days = _diff_ymd(ordered_start, adj_end)
    total_days = (adj_end - ordered_start).days

    # Count weekdays accurately
    cur = ordered_start
    end_for_count = ordered_end if include_end_day else ordered_end - timedelta(days=1)
    if end_for_count >= cur:
        full_weeks, rem = divmod((end_for_count - cur).days + 1, 7)
        weekdays = full_weeks * 5
        for i in range(rem):
            if (cur + timedelta(days=full_weeks * 7 + i)).weekday() < 5:
                weekdays += 1
        weekends = ((end_for_count - cur).days + 1) - weekdays
    else:
        weekdays = 0
        weekends = 0

    return {
        "years": years,
        "months": months,
        "days": days,
        "total_days": total_days,
        "total_weeks": round(total_days / 7, 2),
        "total_hours": total_days * 24,
        "weekdays": weekdays,
        "weekends": weekends,
        "is_reversed": start > end,
    }


def add_subtract_date(
    start_date_str: str,
    operation: str = "add",
    years: int = 0,
    months: int = 0,
    weeks: int = 0,
    days: int = 0,
) -> dict:
    base = _parse_date(start_date_str, "start date")
    sign = -1 if operation.lower() == "subtract" else 1
    total_months = sign * (int(years) * 12 + int(months))
    result = _add_months(base, total_months)
    result = result + timedelta(days=sign * (int(weeks) * 7 + int(days)))
    return {
        "result_date": result.isoformat(),
        "weekday": result.strftime("%A"),
        "formatted": result.strftime("%B %d, %Y"),
        "day_of_year": int(result.strftime("%j")),
        "week_number": int(result.isocalendar()[1]),
    }


def calculate_percentage(mode: str, value_a: float, value_b: float) -> dict:
    m = mode.lower().strip()
    if m == "of":
        # What is A% of B?
        res = (value_a / 100.0) * value_b
        formula = f"({value_a} / 100) × {value_b}"
        label = f"{value_a}% of {value_b}"
    elif m == "what_percent":
        # A is what % of B?
        if value_b == 0:
            raise HTTPException(status_code=400, detail="Value B cannot be zero.")
        res = (value_a / value_b) * 100.0
        formula = f"({value_a} / {value_b}) × 100"
        label = f"{value_a} is {round(res, 4)}% of {value_b}"
    elif m == "change":
        # % change from A to B
        if value_a == 0:
            raise HTTPException(status_code=400, detail="Initial value cannot be zero.")
        res = ((value_b - value_a) / abs(value_a)) * 100.0
        formula = f"(({value_b} - {value_a}) / |{value_a}|) × 100"
        label = f"Change from {value_a} to {value_b}"
    elif m == "increase":
        # B increased by A%
        res = value_b * (1 + value_a / 100.0)
        formula = f"{value_b} × (1 + {value_a}/100)"
        label = f"{value_b} + {value_a}%"
    elif m == "decrease":
        # B decreased by A%
        res = value_b * (1 - value_a / 100.0)
        formula = f"{value_b} × (1 - {value_a}/100)"
        label = f"{value_b} - {value_a}%"
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported calculation mode '{mode}'.")

    return {
        "result": round(res, 6),
        "formula": formula,
        "label": label,
        "mode": m,
    }


def calculate_gst(amount: float, rate: float, mode: str = "exclusive") -> dict:
    if amount < 0:
        raise HTTPException(status_code=400, detail="Amount cannot be negative.")
    if rate < 0 or rate > 100:
        raise HTTPException(status_code=400, detail="GST rate must be between 0% and 100%.")

    m = mode.lower().strip()
    if m == "inclusive":
        base_amount = amount * 100.0 / (100.0 + rate)
        gst_amount = amount - base_amount
        total_amount = amount
    else:
        base_amount = amount
        gst_amount = amount * rate / 100.0
        total_amount = amount + gst_amount

    return {
        "mode": m,
        "rate": rate,
        "base_amount": round(base_amount, 2),
        "gst_amount": round(gst_amount, 2),
        "cgst": round(gst_amount / 2, 2),
        "sgst": round(gst_amount / 2, 2),
        "igst": round(gst_amount, 2),
        "total_amount": round(total_amount, 2),
    }


# Unit factors relative to base unit for each category
UNIT_CATEGORIES = {
    "length": {
        "label": "Length",
        "units": {
            "mm": ("Millimeter (mm)", 0.001),
            "cm": ("Centimeter (cm)", 0.01),
            "m": ("Meter (m)", 1.0),
            "km": ("Kilometer (km)", 1000.0),
            "in": ("Inch (in)", 0.0254),
            "ft": ("Foot (ft)", 0.3048),
            "yd": ("Yard (yd)", 0.9144),
            "mi": ("Mile (mi)", 1609.344),
        },
    },
    "weight": {
        "label": "Weight / Mass",
        "units": {
            "mg": ("Milligram (mg)", 0.000001),
            "g": ("Gram (g)", 0.001),
            "kg": ("Kilogram (kg)", 1.0),
            "t": ("Metric Ton (t)", 1000.0),
            "oz": ("Ounce (oz)", 0.028349523125),
            "lb": ("Pound (lb)", 0.45359237),
            "st": ("Stone (st)", 6.35029318),
        },
    },
    "temperature": {
        "label": "Temperature",
        "units": {
            "c": ("Celsius (°C)", None),
            "f": ("Fahrenheit (°F)", None),
            "k": ("Kelvin (K)", None),
        },
    },
    "area": {
        "label": "Area",
        "units": {
            "sqm": ("Square Meter (m²)", 1.0),
            "sqkm": ("Square Kilometer (km²)", 1_000_000.0),
            "sqft": ("Square Foot (ft²)", 0.09290304),
            "sqyd": ("Square Yard (yd²)", 0.83612736),
            "acre": ("Acre", 4046.8564224),
            "ha": ("Hectare (ha)", 10_000.0),
        },
    },
    "volume": {
        "label": "Volume",
        "units": {
            "ml": ("Milliliter (mL)", 0.001),
            "l": ("Liter (L)", 1.0),
            "m3": ("Cubic Meter (m³)", 1000.0),
            "tsp": ("Teaspoon (US)", 0.00492892159375),
            "tbsp": ("Tablespoon (US)", 0.01478676478125),
            "cup": ("Cup (US)", 0.2365882365),
            "gal": ("Gallon (US)", 3.785411784),
        },
    },
    "speed": {
        "label": "Speed",
        "units": {
            "ms": ("Meters/sec (m/s)", 1.0),
            "kmh": ("Kilometers/hr (km/h)", 1 / 3.6),
            "mph": ("Miles/hr (mph)", 0.44704),
            "kt": ("Knot (kn)", 0.5144444444),
        },
    },
    "time": {
        "label": "Time",
        "units": {
            "ms": ("Millisecond (ms)", 0.001),
            "s": ("Second (s)", 1.0),
            "min": ("Minute (min)", 60.0),
            "hr": ("Hour (hr)", 3600.0),
            "day": ("Day", 86400.0),
            "wk": ("Week", 604800.0),
            "yr": ("Year (365d)", 31_536_000.0),
        },
    },
    "data": {
        "label": "Data Storage",
        "units": {
            "b": ("Byte (B)", 1.0),
            "kb": ("Kilobyte (KB)", 1000.0),
            "mb": ("Megabyte (MB)", 1_000_000.0),
            "gb": ("Gigabyte (GB)", 1_000_000_000.0),
            "tb": ("Terabyte (TB)", 1_000_000_000_000.0),
            "kib": ("Kibibyte (KiB)", 1024.0),
            "mib": ("Mebibyte (MiB)", 1024.0 ** 2),
            "gib": ("Gibibyte (GiB)", 1024.0 ** 3),
        },
    },
}


def get_unit_categories() -> dict:
    return {
        cat: {
            "label": info["label"],
            "units": [{"key": k, "label": label} for k, (label, _) in info["units"].items()],
        }
        for cat, info in UNIT_CATEGORIES.items()
    }


def convert_unit(category: str, value: float, from_unit: str, to_unit: str) -> dict:
    cat = category.lower().strip()
    fu = from_unit.lower().strip()
    tu = to_unit.lower().strip()
    if cat not in UNIT_CATEGORIES:
        raise HTTPException(status_code=400, detail=f"Unsupported unit category '{category}'.")
    units = UNIT_CATEGORIES[cat]["units"]
    if fu not in units or tu not in units:
        raise HTTPException(status_code=400, detail=f"Unsupported unit in category '{cat}'.")

    if cat == "temperature":
        # Convert to Celsius first
        if fu == "c":
            c = value
        elif fu == "f":
            c = (value - 32.0) * 5.0 / 9.0
        else:
            c = value - 273.15
        # Convert from Celsius to target
        if tu == "c":
            res = c
        elif tu == "f":
            res = c * 9.0 / 5.0 + 32.0
        else:
            res = c + 273.15
    else:
        base_val = value * units[fu][1]
        res = base_val / units[tu][1]

    return {
        "category": cat,
        "value": value,
        "from_unit": fu,
        "to_unit": tu,
        "result": round(res, 8),
        "from_label": units[fu][0],
        "to_label": units[tu][0],
    }
