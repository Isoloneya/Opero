from decimal import Decimal
from typing import Annotated

from pydantic import Field, StringConstraints

# Кількості зберігаються як Numeric(12, 3): значення з більшою точністю або розміром
# інакше мовчки округлюються або падають з помилкою БД.
Quantity = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=3)]


def trimmed(min_length: int, max_length: int):
    """Рядок без пробілів по краях; рядок з самих пробілів не проходить min_length."""
    return Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=min_length, max_length=max_length),
    ]
