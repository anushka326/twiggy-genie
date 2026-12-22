"""The vocabulary shared by the v1 import, profile validation and database checks."""
from typing import Literal, get_args

City = Literal["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"]
Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
Allergen = Literal["dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"]
VegType = Literal["veg", "egg", "nonveg"]


def sql_values(vocabulary) -> str:
    # Only the hard-coded Literal definitions above can be used here.
    return ", ".join(repr(value) for value in get_args(vocabulary))
