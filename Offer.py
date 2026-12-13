#Author: Yusuf Mekias
from dataclasses import dataclass

# A dataclass creates the constructor automatically from these attributes.
@dataclass
class Offer:

    # NOTE!!!!!: None represents an empty value. zero and False remain meaningful values.
    Company_name: str | None
    Base_pay: int | None
    Bonus: int | None
    Health_coverage: bool | None
    PTO_days: int | None
    Role: str | None
    Remote_policy: str | None
    Equity_value: int | None = None
    Benefits_notes: str | None = None
    Growth_notes: str | None = None
