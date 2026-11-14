from decimal import Decimal

from fastapi.templating import Jinja2Templates


def format_brl(value: Decimal | float | int) -> str:
    quantized = Decimal(value).quantize(Decimal("0.01"))
    negative = quantized < 0
    quantized = abs(quantized)
    int_part, _, dec_part = f"{quantized:.2f}".partition(".")
    reversed_groups = [int_part[::-1][i : i + 3] for i in range(0, len(int_part), 3)]
    grouped = ".".join(reversed_groups)[::-1]
    sign = "-" if negative else ""
    return f"{sign}R$ {grouped},{dec_part}"


templates = Jinja2Templates(directory="app/templates")
templates.env.filters["brl"] = format_brl
