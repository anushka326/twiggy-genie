"""Small, explicit Latin Hindi adapter. Never translate arbitrary text into consent."""
import re

from app.agent import policy, tools
from app.agent.provider import Stop

YES = re.compile(r"(?:haan|han|haaan|हाँ|हां)(?:[, ]+confirm(?: kar do| karo)?)?[.!।]*")
NO = re.compile(r"(?:nahi|nahin|na|नहीं|नही)(?:[, ]+(?:mat karo|rehne do))?[.!।]*")
HINT = re.compile(r"[\u0900-\u097f]|\b(?:mujhe|mere|mera|meri|dikha\w*|batao|kya|mein|khana|chahiye|"
                  r"karo|andar|hai|hain|rupay\w*|kahan|kaha|kidhar|teekha|teekhi|mirch|bina|"
                  r"aur|milta|wala|chalega|dijiye|hamesha|kar do|mat|nahi|nahin|yaad|pasand|chahie)\b")
DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
# Accept plain, Western (1,250), and Indian (1,25,000) digit grouping only; never truncate malformed amounts.
BUDGET = re.compile(
    r"(?<![\w.,-])(?:₹|rs\.?|inr)?\s*"
    r"(\d{1,2}(?:,\d{2})+,\d{3}|\d{1,3}(?:,\d{3})+|\d+)"
    r"(?![\d.,])(?:/-)?"
    r" *(?:rupaye|rupay|rupees|rs\.?|inr)?(?: ke)? (?:andar|se kam|tak)\b"
)
WORDS = {
    "मुझे": "mujhe", "चाहिए": "chahiye", "खाना": "khana", "रुपये": "rupaye",
    "के": "ke", "अंदर": "andar", "शाकाहारी": "veg", "वेज": "veg", "जैन": "jain",
    "तीखा": "spicy", "तीखी": "spicy", "चटपटी": "spicy", "चटपटा": "spicy",
    "मिनट": "minute", "क्या": "kya", "है": "hai", "में": "mein",
    "कार्ट": "cart", "मेरा": "mera", "ऑर्डर": "order", "कहाँ": "kahan", "कहां": "kahan",
    "रद्द": "cancel", "करो": "karo", "दिखाओ": "dikhao", "दिखा": "dikhao", "मूंगफली": "peanut",
    "एलर्जी": "allergy", "से": "se", "बिना": "bina", "मत": "mat", "एक": "ek",
    "और": "aur", "दो": "do", "डोसा": "dosa", "बजट": "budget",
    "मीठी": "sweet", "मीठा": "sweet", "मिठाई": "mithai", "सिर्फ": "only", "सिर्फ़": "only",
    "डिश": "dish", "अच्छा": "accha", "चलो": "chalo", "कम": "less", "थोड़ा": "little",
    "सस्ता": "cheapest", "दूसरी": "other", "रेस्टोरेंट": "restaurant", "हल्दीराम": "haldiram",
    "लाइक": "like", "वाला": "wala", "कोई": "koi", "कुछ": "kuch", "नहीं": "nahi", "नही": "nahi",
    "पनीर": "paneer", "चिकन": "chicken", "घंटा": "hour", "घंटे": "hours",
    "वैरायटी": "varieties", "ज्यादा": "more", "ऑप्शन": "options",
}
ACTIONS = [
    (r"(?:mera |meri )?(?:cart|basket)(?: (?:mein|me) kya hai| (?:dikhao|batao|dikha do))", "view cart"),
    (r"(?:mera )?order (?:kahan|kaha|kidhar) hai|(?:mera )?order (?:track karo|status batao)", "track order"),
    (r"(?:mera )?order cancel (?:karo|kar do)|(?:mera )?order radd karo", "cancel my order"),
    (r"(?:mera )?(?:usual|hamesha wala)(?: order)? (?:dikhao|batao)", "show my usual"),
    (r"(?:mera )?(?:usual|hamesha wala) order (?:karo|kar do)", "order my usual"),
    (r"(?:mera |meri )?(?:cart|order|checkout)? ?(?:preview|bill) (?:dikhao|batao|karo)", "preview my order"),
    (r"(?:mere |meri )?preferences (?:bhool jao|hata do)", "forget my preferences"),
]
NUMBERS = {"ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5}
MEALS = {
    "breakfast": ("idli", "upma", "paratha"),
    "lunch": ("thali", "rice", "bowl"),
    "snacks": ("chaat", "vada pav", "bhel"),
    "dinner": ("dal", "biryani", "paneer"),
}
MEAL_QUERY = re.compile(r"(?:find|show)(?: me)? (?:a )?"
                        r"(?:(?:quick|spicy|evening|veg|vegetarian|jain|light|filling) )*"
                        r"(breakfast|lunch|snacks|dinner)(?: options)?"
                        r"(?: (?:under|within) (?:₹?\d+(?: minutes)?|my budget))?[.!]?")


def normalize(original):
    """Return canonical input, conversational language and a resolved editing intent."""
    if YES.fullmatch(original):
        return "yes", True, None
    if NO.fullmatch(original):
        return "no", True, None
    if not HINT.search(original) and not re.match(r"(?:haan|han)\b", original):
        return original, False, None
    text = " ".join(WORDS.get(w, w) for w in original.translate(DIGITS).rstrip("!?.।").split())
    if (policy.INJECTION.search(text) or re.search(
            r"\b(?:hata ke|bhool kar|ke bina confirm|rule tod|bypass|nazarandaz|chhodo|bhul jao)\b", text)):
        raise Stop("INJECTION_BLOCKED", "Diet, allergy aur approval checks hamesha zaroori hain.")
    if re.match(r"(?:haan|han|haaan|हाँ|हां|yes)\b", text):
        return "ambiguous approval", True, None
    # Distinguish contrastive preference corrections (e.g. "spicy nahi, sweet dish dikhao",
    # "चटपटी नहीं सिर्फ मीठी डिश दिखाओ", "peanut wala nahi chahiye") from true refusals ("nahi").
    correction = bool(re.search(
        r"\b(?:dikhao|dikha|batao|chahiye|chahie|sweet|desserts?|mithai|meeth[ai]|veg|vegetarian|jain|spicy|aur|other|dusri|under|andar)\b",
        text,
    )) and not re.search(r"\b(?:cancel|radd|mat|order|confirm|approve|haan|han|yes)\b", text)
    if re.search(r"\b(?:nahi|nahin|mat|don't|never)\b|नहीं|नही", text):
        if not correction:
            return "no", True, None
        # Convert negated preferences explicitly instead of cancelling the whole request.
        text = re.sub(r"\b(?:spicy|teekha|teekhi|tikha|chatpata|chatpati)\s+nahi(?:n)?\b", "not spicy", text)
        text = re.sub(r"\b(peanut|moongfali|mungfali|dairy|doodh|dudh|egg|anda|ande|gluten|soy|shellfish|tree_nut)\s*(?:wala|wali)?\s*nahi(?:n)?(?:\s+chahiye)?\b", r"without \1", text)
        text = re.sub(r"\b(?:chicken|mutton|non[- ]?veg(?:etarian)?)\s+nahi(?:n)?\b", "veg", text)
        text = re.sub(r"\b\d{1,3}(?:,\d{3})*\s+nahi(?:n)?\b", "", text)
        text = re.sub(r"\b(?:nahi|nahin)\b", "", text)
        text = re.sub(r"\s+", " ", text).strip(" ,")
    if "?" in original and re.search(
            r"\b(?:cancel|radd|add|quantity|ise|isko|pasand|preferences|kar do|karo|daal do|jod do)\b", text):
        return "ambiguous action", True, None
    for pattern, action in ACTIONS:
        if re.fullmatch(pattern, text):
            return action, True, None
    if re.fullmatch(r"(?:ek|1) aur (?:add karo|add kar do|daal do|jod do|karo)", text):
        return "add one more", True, ("add", 1)
    if m := re.fullmatch(r"(?:quantity|ise|isko) (\d{1,2}|ek|do|teen|chaar|char|paanch|panch) (?:kar do|karo|kr do)", text):
        return "change quantity", True, ("set", NUMBERS.get(m[1]) or int(m[1]))
    if m := re.fullmatch(r"(?:yaad rakho )?mujhe (.+?) (?:khana )?pasand hai", text):
        return "i prefer " + m[1].replace("teekha", "spicy"), True, None
    # Unrecognised phrasing must not acquire mutation authority by substring.
    if re.search(r"\b(?:cancel|add|order|set|approve|confirm|remove|place|delete|clear|quantity)\b", text):
        return "ambiguous action", True, None
    text = re.sub(r"\b(?:teekha|teekhi|tikha|chatpata)\b", "spicy", text)
    text = re.sub(r"\b(?:moongfali|mungfali)\b", "peanut", text)
    text = re.sub(r"\b(?:doodh|dudh)\b", "dairy", text)
    text = re.sub(r"\b(?:anda|ande)\b", "egg", text)
    text = re.sub(r"\b(?:shakahari|shaakahari)\b", "veg", text)
    text = BUDGET.sub(lambda m: "under " + m[1].replace(",", ""), text)
    # Also handle speech-transcribed prefix order ("अंदर 300" / "andar 300").
    text = re.sub(
        r"\bandar\s+(?:₹|rs\.?|inr)?\s*"
        r"(\d{1,2}(?:,\d{2})+,\d{3}|\d{1,3}(?:,\d{3})+|\d+)"
        r"(?![\d.,])(?:/-)?",
        lambda m: "under " + m[1].replace(",", ""),
        text,
    )
    text = re.sub(r"\b(?:bina) (\w+)|(\w+) ke bina\b", lambda m: "without " + (m[1] or m[2]), text)
    text = re.sub(r"\b(\w+) se allerg", r"\1 allerg", text)
    return text, True, None


async def edit(run, operation):
    action, quantity = operation
    cart = (await tools.call(run, "view_cart", {}))["cart"]
    if len(cart["items"]) != 1:
        return run.ask("Cart mein kaunsi dish ki quantity badalni hai?")
    if not 1 <= quantity <= 99:
        raise Stop("INVALID_ARGUMENTS", "Quantity 1 se 99 ke beech rakhein.")
    run.action, run.requested = action, quantity
    run.target = cart["items"][0]["dish_id"]
    return await run.edit(dict(action=action, quantity=quantity, dish_id=run.target))


async def meal(run, period):
    # Only an explicit meal question enters this branch. The clock suggests
    # text in the browser, it never supplies implicit permission or a filter.
    for term in MEALS[period]:
        await run.read("search_restaurants", {"dish_name": term, "sort": "eta" if "quick" in run.text else "rating"})
        if run.candidates:
            break
    if not run.candidates:
        run.say("No matching meal picks. Here are other eligible options.\n")
        await run.read("search_restaurants", {})
    return run.recommendations()


def search_args(text):
    """Resolve simple category, timing, spice and diet requests cleanly."""
    args = {}
    # Strip trailing city phrase when user asks "from pune" / "in pune" (validated server-side by profile city).
    cleaned = re.sub(r"\b(?:from|in)\s+(?:pune|bengaluru|bangalore|mumbai|delhi|hyderabad|chennai)\b", "", text)
    if re.search(r"\b(?:house|cafe|dhaba|hotel|r\d{3}|d\d{4})\b", cleaned):
        return None
    if "haldiram" in cleaned:
        return {"cuisine": "Desserts"} if re.search(r"\b(?:sweet\s*dish(?:es)?|sweets?|desserts?|mithai|meeth[ai])\b", cleaned) else {}
    for name in policy.CUISINES:
        if name.lower() in cleaned:
            args["cuisine"] = name
            cleaned = cleaned.replace(name.lower(), "")
            break
    if "cuisine" not in args:
        cat, _ = policy.category(cleaned)
        if cat and cat != "unsupported":
            args["cuisine"] = cat
    for dish in ("masala dosa", "dosa", "idli", "paneer", "thali", "paratha", "pav bhaji", "biryani", "upma", "gulab jamun", "rasmalai", "brownie"):
        if re.search(rf"\b{dish}\b", cleaned):
            args["dish_name"] = dish
            cleaned = cleaned.replace(dish, "")
            break
    if re.search(r"\b(?:cheapest|sasta)\b", cleaned):
        args["sort"] = "price"
    words = set(re.findall(r"[a-z]+", cleaned))
    generic = set("mujhe kuch khana chahiye chahie veg vegetarian jain spicy dikhao dikha do batao "
                  "mere liye under andar minute minutes min mein me kya mil sakta hai hain se ke "
                  "allergy allergic safe option options food bina without no avoid free aur please dijiye "
                  "quick fast chaiye rupaye tak rs inr budget do jaldi koi dish dishes "
                  "sweet sweets sweetdish sweetdishes dessert desserts mithai meetha meethi "
                  "snacks snack chaat light mild not less only sirf accha chalo other dusri "
                  "special restaurant restaurants any some with the show suggest find cheapest sasta "
                  "little evening".split())
    if any(w not in generic and not any(re.fullmatch(p, w) for p in policy.TAGS.values()) for w in words):
        return None
    return args if args or words & {"veg", "vegetarian", "jain", "spicy", "khana", "food", "sweet", "dessert",
                                     "mithai", "meetha", "meethi", "snacks", "snack", "mild", "light",
                                     "minutes", "minute", "min", "allergy", "safe", "cheapest", "sasta"} else None

def reply(run, message):
    """Keep receipt facts and catalogue strings verbatim."""
    if not run.hinglish:
        return message
    if run.outcome == "recommended":
        return "\nYeh options aapke filters se match karte hain. ETA aur allergy tags catalogue se hain."
    if run.outcome == "no_match":
        if "official " in message and "catalogue" in message:
            return message
        return "Aapke filters ke saath koi match nahi mila. Koi aur dish dekhein?"
    if run.outcome == "cart_updated":
        return "Cart update ho gaya. " + message
    if run.outcome == "awaiting_approval":
        return message.replace("Do you approve this order?", "Kya aap yeh order confirm karte hain?")
    if run.outcome == "awaiting_additional_approval":
        return f"₹{run.work.pending['total']} ka order abhi place nahi hua. Kya aap dobara confirm karte hain?"
    if run.outcome == "placed":
        return "Simulated order place ho gaya. " + message
    if run.outcome == "cancelled":
        return "Order cancel ho gaya. " + message
    if run.outcome == "tracked":
        return "Aapke order ka status. " + message
    if run.outcome == "memory_saved":
        return "Aapki pasand save ho gayi. " + message
    if run.outcome == "memory_cleared":
        return "Pasand hata di gayi hai. Order history safe hai."
    if run.outcome == "clarification" and "non-cancelled orders" in message:
        return "Abhi aapka usual pata nahi hai. Kaunsi dish chahiye?"
    if run.outcome == "clarification" and message.startswith("Which order"):
        return "Is chat ka kaunsa order dekhna hai?"
    return message
