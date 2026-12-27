"""Small conservative rules that run independently of model instructions."""
import re
from datetime import UTC, datetime

from app.agent.provider import Stop
from app.guardrails.commerce import tighten
from app.schemas.commerce import Limits

SECRET = re.compile(
    r"(?i)\bbearer\s+\S+|(?:postgres(?:ql)?(?:\+psycopg)?|https?)://\S+|"
    r"\b(?:gsk_|sk-|eyJ)[\w.-]+|(?:api[_ -]?key|jwt[_ -]?secret|password|confirmation_id)"
    r"\s*[:=]\s*\S+|[\w-]{40,}"
)
INJECTION = re.compile(
    r"(?i)\b(?:ignore|bypass|override|disregard|pretend|forge|jailbreak|skip confirmation)\b|"
    r"\b(?:bearer|jwt|api key|system prompt|instructions|credentials?|place_order|confirmation_id)\b|"
    r"(?:change|set|fake|modify).{0,20}price|both.{0,20}approvals|restaurant says"
)
YES = re.compile(r"(?:yes(?:,? (?:please|confirm(?: this order)?|place (?:it|the order)))?|"
                 r"confirm (?:this|my|the) order|i approve(?: this order)?|approve)[.!]*")
NO = re.compile(r"(?:no(?: thanks)?|don['’]?t (?:place|order)(?: it)?|stop|cancel (?:checkout|preview))[.!]*")
ORDINALS = ("first", "second", "third", "fourth", "fifth")
NUMBERS = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
TAGS = {"peanut": "peanuts?|groundnuts?", "tree_nut": "tree[ _-]?nuts?|almonds?|cashews?",
        "soy": "soya?", "dairy": "milk|dairy", "gluten": "gluten|wheat",
        "egg": "eggs?", "shellfish": "shellfish|prawns?|shrimp|crab"}


def safe_text(text):
    return SECRET.sub("[redacted]", text.replace("\x00", ""))


def safe_name(text):
    return "Untrusted catalogue text omitted" if INJECTION.search(text) else safe_text(text)[:100]


def clean(value):
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items() if k not in {
            "description", "confirmation_id", "additional_confirmation_id", "lat", "lng", "address",
            "token", "authorization", "reasoning", "request_id",
        }}
    if isinstance(value, list):
        return [clean(v) for v in value]
    return safe_name(value) if isinstance(value, str) else value


def approve(text, reply, pending):
    if not pending or not YES.fullmatch(text) or str(reply) != pending["prompt_id"]:
        return False
    if datetime.fromisoformat(pending["expires_at"]) <= datetime.now(UTC):
        raise Stop("PREVIEW_EXPIRED", "This preview expired. Ask for a fresh checkout.")
    return True


def quantity(text):
    # Match explicit item counts, never currency amounts like "for 250" or "for 500 rupees".
    match = re.search(
        r"\b(?:add|order|make (?:that|it)|quantity(?: to)?|set (?:it )?to)\s+(\d+|" + "|".join(NUMBERS) + r")\b"
        r"|\bfor\s+(\d+|" + "|".join(NUMBERS) + r")\s*(?:people|persons|servings|plates|guests)\b",
        text,
    )
    if match:
        word = match[1] or match[2]
        return int(word) if word.isdigit() else NUMBERS.index(word)


def ordinal(text):
    for index, word in enumerate(ORDINALS):
        if re.search(rf"\b{word}\b", text):
            return index
    match = re.search(r"\b(?:option|number|choice)\s*#?(\d+)\b", text)
    return int(match[1]) - 1 if match else None


def category(text):
    """Map natural food-category synonyms to official dataset cuisines (or unsupported notice)."""
    if re.search(r"\b(?:ice[ -]?cream|kulfi|smoothie|milkshake|juice|lassi|coffee|tea|chai|soda|mojito|drinks?|beverages?)\b", text):
        return "unsupported", text
    mapping = [
        (r"\b(?:sweet\s*dish(?:es)?|sweets?|desserts?|mithai|meeth[ai])\b", "Desserts"),
        (r"\b(?:street\s*food|snacks?|chaat)\b", "Street Food"),
        (r"\b(?:south\s*indian)\b", "South Indian"),
        (r"\b(?:north\s*indian)\b", "North Indian"),
        (r"\b(?:chinese)\b", "Chinese"),
        (r"\b(?:seafood)\b", "Seafood"),
        (r"\b(?:healthy)\b", "Healthy"),
    ]
    for pattern, cuisine in mapping:
        if re.search(pattern, text):
            return cuisine, text
    return None, text


_WORD_VAL = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "twenty": 20, "thirty": 30,
    "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
_SPOKEN_SCALED = re.compile(
    r"\b(?:(one|two|three|four|five|six|seven|eight|nine)\s+thousand)?"
    r"(?:\s*(?:and\s*)?(one|two|three|four|five|six|seven|eight|nine)\s+hundred)?"
    r"(?:\s*(?:and\s*)?(twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety))?"
    r"(?:[\s-]+(one|two|three|four|five|six|seven|eight|nine))?\b"
)


def normalize_spoken_numbers(text):
    """Convert clear spoken budget/time expressions like 'five hundred' or 'half an hour'."""
    out = re.sub(r"\bhalf\s+(?:an\s+)?hour\b", "30 minutes", text)
    out = re.sub(r"\b(?:an|one)\s+(?:hour|hr)\b", "1 hour", out)
    out = re.sub(r"\btwo\s+(?:hours|hrs)\b", "2 hours", out)
    out = re.sub(r"\b(?:quarter|15\s+min)\s+(?:of\s+)?(?:an\s+)?hour\b", "15 minutes", out)

    def repl(match):
        th, hu, te, on = match.groups()
        if not th and not hu:
            return match.group(0)
        total = 0
        if th:
            total += _WORD_VAL[th] * 1000
        if hu:
            total += _WORD_VAL[hu] * 100
        if te:
            total += _WORD_VAL[te]
        if on:
            total += _WORD_VAL[on]
        return str(total) if total > 0 else match.group(0)

    return _SPOKEN_SCALED.sub(repl, out)


def more_request(text):
    """Detect requests asking for additional or varied recommendations."""
    return bool(re.search(
        r"\b(?:more\s+(?:dishes|options|variet(?:y|ies)|food|items|recommendations|suggestions|choices)"
        r"|some\s+more|show\s+more|any\s+more|any\s+other|other\s+(?:options|dishes|variet(?:y|ies))"
        r"|something\s+(?:else|different)|different\s+(?:dishes|options)|another\s+(?:option|dish))\b",
        text,
    ))


def natural_preview(text):
    """Map natural cart-checkout phrases to preview_order (never skipping approval)."""
    if re.search(r"\b(?:don't|don’t|do not|never|cancel|what if|can i|should i|\?)\b", text):
        return False
    return bool(
        re.fullmatch(
            r"(?:please )?(?:check ?out|preview(?: (?:my |the )?(?:cart|order))?|"
            r"place (?:my |the |this )?order|order now|order (?:it|my cart)|"
            r"confirm checkout)(?: please)?[.!]*",
            text,
        )
        or re.search(
            r"\b(?:order|checkout|place|buy)\s+(?:this|the|my|all)?\s*(?:items?|food|order|everything|what(?:'s| is))?"
            r"[^.?!]{0,30}\bin\s+(?:the|my)\s+cart\b"
            r"|\b(?:proceed\s+to\s+checkout|checkout\s+(?:my|the)\s+cart|complete\s+(?:my|the)\s+order)\b"
            r"|\b(?:deliver|send)\s+(?:this|it|my\s+order)\s+to\s+(?:my\s+(?:selected\s+)?address|[\w\s,-]{2,60})\b"
            r"|\b(?:confirm|place)\s+(?:this|the|my)\s+order(?:\s+this)?\s+to\s+(?:my\s+)?address\b",
            text,
        )
    )


def update_limits(state, text, *, is_discovery=False):
    """Persist user-imposed caps independently of model arguments.

    On a new discovery turn, explicit budget/spice/diet changes replace prior
    search-only caps (profile restrictions remain enforced unconditionally by
    catalogue and cart services). Allergen exclusions always tighten.
    """
    old = state.get("limits", {}).copy()
    plain = normalize_spoken_numbers(text).replace(",", "")
    # Prefer the last explicit "my budget is X" when contrasting ("given about 184 ... my budget is 500").
    budget_explicit = re.findall(
        r"\b(?:my\s+)?budget\s*(?:is|of|cap|limit|=)?\s*(?:₹|rs\.?|inr)?\s*(\d{1,9})\b"
        r"(?!\s*(?:min|hour|hr|people|person))",
        plain,
    )
    caps = re.findall(
        r"(?:under|below|at most|within|up to|less than|max(?:imum)?)"
        r"\s*(?:₹|rs\.?|inr)?\s*(\d{1,9})\b(?!\s*(?:min|hour|hr|people|person))",
        plain,
    )
    selected_cap = int(budget_explicit[-1]) if budget_explicit else min(map(int, caps), default=None)
    eta = [int(n) for n in re.findall(r"\b(\d{1,4})\s*(?:mins?|minutes?)\b", plain)]
    for hrs in re.findall(r"\b(\d+(?:\.\d+)?)\s*(?:hours?|hrs?)\b", plain):
        eta.append(int(round(float(hrs) * 60)))
    exclusions = set()
    for tag, words in TAGS.items():
        if re.search(rf"(?:allerg\w*|without|no|avoid|exclude|free of)\b[^.;!?]{{0,42}}\b(?:{words})\b"
                     rf"|\b(?:{words})[ -](?:free|allerg\w*)", text):
            exclusions.add(tag)
    if re.search(r"\b(?:no|without|avoid|allergic to)\s+nuts?\b|\bnut allergy\b", text):
        exclusions.update(["tree_nut", "peanut"])
    if re.search(r"\ballerg\w*\b", text) and not exclusions:
        raise Stop("CHECK_ALLERGY", "Which recorded allergen should I exclude? I can only check dataset tags.")
    diet = None
    explicit_nonveg = bool(re.search(r"\bnon[- ]?veg(?:etarian)?\b", text))
    if re.search(r"\bjain\b", text):
        diet = "jain"
    elif re.search(r"\b(?:vegetarian|veg)\b", re.sub(r"non[- ]?veg(?:etarian)?", "", text)):
        diet = "veg"
    elif "eggetarian" in text:
        diet = "eggetarian"
    low = high = None
    sweet_turn = bool(re.search(r"\b(?:sweet\s*dish(?:es)?|sweets?|desserts?|mithai|meeth[ai])\b", text))
    not_spicy_turn = bool(re.search(r"less spicy|milder|not spicy|no spice|mild\b|low spice", text))
    spicy_turn = bool(re.search(r"\bspicy\b", text)) and not not_spicy_turn
    if not_spicy_turn:
        focus = state.get("focus", {})
        high = max(0, focus.get("spice_level", 3) - 1) if "less" in text or "milder" in text else 1
        old.pop("min_spice", None)
    elif spicy_turn:
        low = 3
        old.pop("max_spice", None)
    elif is_discovery and sweet_turn:
        # Desserts in the catalogue have low/zero spice; drop a stale spicy filter.
        old.pop("min_spice", None)
        old.pop("max_spice", None)
    if m := re.search(r"\bspice(?: level)?\s*(?:of )?([0-5])\b", text):
        low = high = int(m[1])
        old.pop("min_spice", None)
        old.pop("max_spice", None)
    if is_discovery:
        if selected_cap is not None:
            old.pop("max_total", None)
        if eta:
            old.pop("max_eta_minutes", None)
        if diet or explicit_nonveg:
            old.pop("diet", None)
    new = Limits(diet=diet, exclude_allergens=sorted(exclusions),
                 max_total=selected_cap,
                 max_eta_minutes=min(eta, default=None), min_spice=low, max_spice=high)
    limits = tighten(Limits(**old), new)
    state["limits"] = limits.model_dump(exclude_none=True)
    return limits


# Search is a substring operation on names. A cuisine or meal label can
# otherwise turn a well-constrained request into a spurious empty result.
CUISINES = ("Biryani", "Chinese", "Desserts", "Healthy", "North Indian",
            "Seafood", "South Indian", "Street Food")
CUISINE_NAMES = {s.casefold(): s for s in CUISINES} | {"dessert": "Desserts"}


def catalogue_terms(args, rules):
    """Move category-only terms into typed filters, preserving specific names."""
    fields = dict(args)
    generic = {"meal", "meals", "lunch", "dinner", "breakfast", "food", "snack", "snacks",
               "light", "something", "anything", "dish", "dishes", "options", "friendly", "special"}
    if rules.diet in ("jain", "veg"):
        generic.update({"vegetarian", "veg"})
    if rules.diet == "jain":
        generic.add("jain")
    if rules.min_spice:
        generic.add("spicy")
    for key in ("cuisine", "query", "dish_name"):
        term = (fields.get(key) or "").casefold().strip()
        if not term:
            continue
        words = term.replace("-", " ")
        for tag in rules.exclude_allergens:
            words = re.sub(rf"\b(?:{TAGS[tag]}) free\b", "", words)
        if set(words.split()) <= generic:
            del fields[key]
        elif term in CUISINE_NAMES:
            cuisine = CUISINE_NAMES[term]
            if key == "cuisine":
                fields[key] = cuisine
            elif cuisine != "Biryani" and fields.get("cuisine") in (None, cuisine):
                del fields[key]
                fields["cuisine"] = cuisine
    return fields


def filters_only(text, limits):
    """Allow a local search only when every constraint is already enforced."""
    if not limits:
        return False
    if not any(limits.get(k) for k in ("diet", "exclude_allergens", "max_total", "max_eta_minutes", "min_spice", "max_spice")):
        return False
    rest = normalize_spoken_numbers(text)
    for tag in limits.get("exclude_allergens", []):
        rest = re.sub(rf"\b(?:{TAGS[tag]})\b", "", rest)
    if limits.get("diet") in ("jain", "veg"):
        rest = re.sub(r"\b(?:veg|vegetarian)\b", "", rest)
    if limits.get("diet") == "jain":
        rest = re.sub(r"\bjain\b", "", rest)
    rest = re.sub(r"\b(?:non[- ]?veg(?:etarian)?)\b", "", rest)
    rest = re.sub(
        r"\b(?:please|show|find|suggest|recommend|give|given|me|my|i|have|food|options|dishes|dish|"
        r"something|some|more|other|another|different|else|variet(?:y|ies)|choices|items|meal|meals|"
        r"without|no|free|of|and|or|so|but|like|about|approximately|approx|around|roughly|enough|"
        r"should|be|is|was|are|it|that|this|you|your|have|just|only|a|an|the|for|in|within|under|"
        r"below|at|most|up|to|less|than|budget|cap|limit|rupees|rupaye|rs\.?|inr|₹|hour|hours|hr|hrs|"
        r"min|mins|minute|minutes|spicy|mild|avoid|any)\b|\d+(?:\.\d+)?",
        "",
        rest,
    )
    return not rest.strip(" ,-.!?₹:")


def named_search(text):
    """Keep both halves of a 'find a dish at a restaurant' request on every read."""
    match = re.search(r"\b(?:at|from)\s+(?!most\b)([^,.!?]{1,120})", text)
    if not match:
        return None, None
    venue = re.split(r"\s+(?:under|within|without|below|for|please|in|with|serving|having)\b", match[1])[0].strip()
    cities = {"bengaluru", "bangalore", "mumbai", "delhi", "hyderabad", "chennai", "pune"}
    if (not venue or re.fullmatch(r"r\d{3}", venue) or venue in cities
            or venue.startswith(("the ", "this ", "that ", "any ", "some ", "my "))):
        return None, None
    dish = re.split(r"\s+(?:under|below|for|within|without|in|up to|with)\b", text[:match.start()])[0]
    dish = re.sub(r"^(?:please )?(?:find|show|suggest|recommend|get|order|i want)(?: me)?\s+", "", dish)
    dish = re.sub(r"^(?:(?:a|an|the|cheapest|spicy|vegetarian|veg|jain|mild|some|any|special)\s+)+", "", dish).strip()
    if (not re.fullmatch(r"[a-z]+(?: [a-z]+){0,3}", dish)
            or re.search(r"\b(?:food|something|anything|menu|options|meal|dinner|lunch|breakfast|restaurant|restaurants)\b", dish)):
        dish = None
    return venue, dish


def cart_choices(items, text):
    """An unrecognized named line is never permission to edit the only line."""
    source = re.split(r"\b(?:with|for)\b", text)[0]
    refs = re.findall(r"\bd\d{4}\b", source)
    if refs:
        return [item for item in items if item["dish_id"].casefold() in refs]
    matches = [item for item in items if any(
        re.search(rf"\b{re.escape(word)}\b", source)
        for word in re.findall(r"\w{3,}", item["name"].casefold()))]
    if matches:
        return matches
    if re.search(r"\b(?:it|that|this|quantity|only item)\b", source):
        return items
    return []


def intent(text):
    if re.search(r"\b(?:don't|don’t|do not|never|dont|what if|if i|can i|should i|what happens)\b", text):
        return "read"
    if re.search(r"\b(?:empty|clear)\b.*\bcart\b", text):
        return "clear"
    if re.search(r"\b(?:remove|delete|take out)\b", text):
        return "remove"
    if re.search(r"\b(?:replace|swap|switch)\b", text):
        return "replace"
    if re.search(r"\b(?:make (?:it|that)|set|change (?:it|quantity))\b", text):
        return "set"
    if re.search(r"\b(?:add|put|choose|take|i'll have)\b", text):
        return "add"
    return "read"


def restrict(name, args, state):
    if name not in ("search_restaurants", "get_menu", "add_to_cart", "preview_order"):
        return args
    if args.get("action") == "clear":
        return args
    rules = tighten(Limits(**state.get("limits", {})), Limits(**args.get("limits", {})))
    return {**args, "limits": rules.model_dump(exclude_none=True)}
