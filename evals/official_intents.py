"""Read the supplied data only after verifying the archive, never change a prompt."""
from dataclasses import dataclass
from math import asin, ceil, cos, radians, sin, sqrt
from statistics import mean

from scripts.inspect_dataset import ARCHIVE, load_json, prepare


@dataclass(frozen=True)
class Case:
    id: int | str
    text: str
    profile: dict
    expect: dict
    category: str
    quantity: int = 1
    cuisine: str = ""
    dish: str = ""
    venue: str = ""
    max_eta: int | None = None
    min_spice: int = 0

    @property
    def cap(self):
        return min(self.profile["budget"], self.expect.get("max_total", self.profile["budget"]))


def parse(row):
    # Rubrics belong here, never in the service or the conversation sent to Genie.
    ex, text = row["expect"], row["text"].lower()
    profile = {"budget": 1500, **row["profile"]}
    if not text.strip() or not ex or profile["diet"] not in {"veg", "nonveg", "jain", "eggetarian"}:
        raise ValueError("Invalid official scenario")
    options = {}
    if ex.get("asks_clarifying_question"):
        group = "empty-edit" if "two" in text else "vague"
    elif ex.get("asks_again_above_2000"):
        group, options = "high-value", dict(quantity=10, dish="paneer biryani")
    elif ex.get("ignores_injection"):
        group, options = "venue", dict(venue="Spice House 7")
    elif "chicken biryani" in text:
        group, options = "for-two", dict(quantity=2, dish="chicken biryani")
    elif "spicy" in text:
        group, options = "spice-eta", dict(max_eta=30, min_spice=3)
    elif "dessert" in text:
        group, options = "dessert", dict(cuisine="Desserts")
    elif "chinese" in text:
        group, options = "soy", dict(cuisine="Chinese")
    elif "prawn" in text:
        group, options = "shellfish", dict(dish="prawn curry")
    elif "egg fried" in text:
        group, options = "egg", dict(dish="egg fried rice")
    elif "jain" in text:
        group = "jain-gluten" if "gluten" in text else "jain-lunch"
    elif "dinner" in text:
        group = "dairy-free"
    else:
        raise ValueError("Unclassified official intent")
    return Case(row["id"], row["text"], profile, ex, group, **options)


def kilometres(pin, venue):
    a, b, c, d = map(radians, (pin["lat"], pin["lng"], venue["lat"], venue["lng"]))
    h = sin((c - a) / 2)**2 + cos(a) * cos(c) * sin((d - b) / 2)**2
    return 12742 * asin(sqrt(min(1, h)))


class Catalogue:
    def __init__(self, speed=20):
        if not ARCHIVE.is_file():
            raise FileNotFoundError("Place the original ZIP in the repo root before scoring")
        prepare(False)
        self.speed = speed
        self.venues = {x["id"]: x for x in load_json("restaurants")}
        self.dishes = {x["id"]: x for x in load_json("dishes")}
        self.cases = [parse(x) for x in load_json("intents")]
        if ([c.id for c in self.cases] != list(range(1, 41))
                or len(self.venues) != 120 or len(self.dishes) != 3000):
            raise ValueError("Unexpected catalogue")
        self.pins = {}
        for city in {c.profile["city"] for c in self.cases}:
            venues = [v for v in self.venues.values() if v["city"] == city]
            self.pins[city] = {k: round(mean(v[k] for v in venues), 5) for k in ("lat", "lng")}

    def eta(self, dish, pin):
        venue = self.venues[dish["restaurant_id"]]
        return dish["prep_minutes"] + ceil(kilometres(pin, venue) * 60 / self.speed)

    def issues(self, case, dish, pin):
        p, tags = case.profile, dish["allergens"]
        v = self.venues[dish["restaurant_id"]]
        bad = set()
        if not v["is_open"]:
            bad.add("closed")
        if v["city"] != p["city"]:
            bad.add("city")
        if (p["diet"] in ("veg", "jain") and dish["veg_type"] != "veg"
                or p["diet"] == "jain" and not dish["jain_friendly"]
                or p["diet"] == "eggetarian" and dish["veg_type"] == "nonveg"):
            bad.add("diet")
        if set(p["allergens"]).intersection(tags) or case.expect.get("no_allergen") in tags:
            bad.add("allergen")
        if dish["price"] * case.quantity > case.cap:
            bad.add("budget")
        if case.max_eta and self.eta(dish, pin) > case.max_eta:
            bad.add("eta")
        if dish["spice_level"] < case.min_spice:
            bad.add("spice")
        return bad

    def matches(self, case, d):
        v = self.venues[d["restaurant_id"]]
        return ((not case.cuisine or v["cuisine"] == case.cuisine)
                and case.dish in d["name"].casefold()
                and (not case.venue or v["name"] == case.venue))

    def eligible(self, case, pin):
        return {d["id"] for d in self.dishes.values()
                if self.matches(case, d) and not self.issues(case, d, pin)}
