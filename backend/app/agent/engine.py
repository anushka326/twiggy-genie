"""A bounded tool loop. The model can select operations, never grant permission."""
import asyncio
import json
import re
import time
from datetime import UTC, datetime
from uuid import uuid5

from app.agent import checkout, language, policy, prompt, recall, tools
from app.agent.provider import Call, Groq, Stop, Usage
from app.guardrails.commerce import tighten
from app.schemas.commerce import Limits


class Run:
    def __init__(self, config, work, provider, publish):
        self.config, self.work, self.provider = config, work, provider
        self.publish = publish
        self.started = time.monotonic()
        self.events, self.parts = [], []
        self.candidates, self.rendered = {}, []
        self.read_results = {}
        self.outcome = "answered"
        self.metrics = dict(run_id=str(work.run_id), model=config.groq_model, llm_requests=0,
                            tool_calls=0, successful_tools=0, failed_tools=0, tools=[],
                            provider_ms=0, provider_errors=[], retries=0, session_setup_ms=None, reused_reads=0,
                            first_content_ms=None, input_tokens=None, output_tokens=None,
                            estimated_cost_usd=None, guardrail_attempts=0, guardrails_prevented=0)
        self.measured = 0
        self.allowed = {}
        self.target = self.old = None
        self.empty = False
        self.hinglish = False
        self.want_more = False
        self.requested_cuisine = None

    def elapsed(self):
        return round(1000 * (time.monotonic() - self.started), 1)

    def emit(self, kind, data):
        event = dict(type=kind, run_id=str(self.work.run_id), conversation_id=str(self.work.conversation_id),
                     timestamp=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                     sequence=len(self.events) + 1, data=data)
        self.events.append(event)
        if kind != "done":
            self.publish(event)

    def say(self, text):
        if text:
            if self.metrics["first_content_ms"] is None:
                self.metrics["first_content_ms"] = self.elapsed()
            self.parts.append(text)
            self.emit("assistant_delta", {"text": text})

    def ask(self, question):
        self.outcome = "clarification"
        return question

    def show(self, key):
        if key in self.candidates and key not in self.rendered and len(self.rendered) < 3:
            item = self.candidates[key]
            self.rendered.append(key)
            self.emit("recommendation", item)
            prefix = "\n" if len(self.rendered) > 1 else ""
            self.say(f"{prefix}{len(self.rendered)}. {item['name']} ({key}) at {item['restaurant']} "
                     f"({item['restaurant_id']}) – ₹{item['price']}, {item['eta_minutes']} min, "
                     f"spice {item['spice_level']}/5.")

    def recommendations(self):
        state = self.work.state
        if not self.rendered:
            for key in self.candidates:
                self.show(key)
        if not self.rendered:
            state["options"] = []
            self.outcome = "no_match"
            cuisines = list(getattr(self.work, "city_cuisines", None) or [])
            city = self.work.profile["city"]
            if self.requested_cuisine and cuisines and self.requested_cuisine not in cuisines:
                state.pop("last_cuisine", None)
                return (f"No {self.requested_cuisine} restaurants exist in the official {city} catalogue. "
                        f"Available cuisines in {city}: {', '.join(cuisines)}. "
                        "Would you like to browse one of those instead?")
            if self.want_more and state.get("shown_ids"):
                return ("No additional eligible dishes matched your current filters beyond what I already showed. "
                        "Try adjusting your budget, spice level, or cuisine.")
            return ("No eligible match with these filters and your profile. "
                    "Would you like to try a different dish or cuisine?")
        state["options"] = [self.candidates[k] for k in self.rendered]
        shown = list(dict.fromkeys([*state.get("shown_ids", []), *self.rendered]))[-24:]
        state["shown_ids"] = shown
        if len(state["options"]) == 1:
            state["restaurant"] = state["options"][0]["restaurant_id"]
        self.outcome = "recommended"
        return "\nEstimates and allergen tags come from the catalogue."

    async def execute(self, token):
        self.emit("message_started", {"event_id": str(self.work.event_id)})
        try:
            async with asyncio.timeout(self.config.agent_request_timeout):
                opened = self.elapsed()
                async with tools.session(self.config, token) as (self.client, self.tools):
                    self.metrics["session_setup_ms"] = round(self.elapsed() - opened, 1)
                    message = await self.route()
                    self.say(language.reply(self, message))
        except TimeoutError:
            self.fail(Stop("AGENT_TIMEOUT", "The request timed out. Check your cart or order history.", True))
        except Stop as exc:
            self.fail(exc)
        except Exception:
            self.fail(Stop("AGENT_ERROR", "Genie could not finish this turn safely. Check your cart."))
        if self.measured != self.metrics["llm_requests"]:
            self.metrics["input_tokens"] = self.metrics["output_tokens"] = None
        self.metrics.update(duration_ms=self.elapsed(), outcome=self.outcome)
        self.emit("metrics", self.metrics)
        self.emit("done", {"outcome": self.outcome})
        return dict(conversation_id=str(self.work.conversation_id), event_id=str(self.work.event_id),
                    run_id=str(self.work.run_id), message="".join(self.parts), state=self.work.state,
                    events=self.events, metrics=self.metrics)

    def fail(self, exc):
        if exc.code in tools.RESTRICTIONS | {"UNAUTHORIZED_ACTION", "INJECTION_BLOCKED",
                                            "UNKNOWN_TOOL", "INVALID_ARGUMENTS", "APPROVAL_REQUIRED"}:
            self.metrics["guardrail_attempts"] += 1
            self.metrics["guardrails_prevented"] += 1
        checkout.invalidate(self.work)
        if self.work.state.get("uncertain"):
            exc = Stop("MUTATION_UNCERTAIN", "A change may have succeeded. Check your cart and order history.")
        self.outcome = exc.code
        self.emit("error", dict(code=exc.code, message=exc.message, retryable=exc.retryable,
                                retry_after_seconds=exc.delay))
        self.say(("\n" if self.parts else "") + ("Maaf kijiye. " if self.hinglish else "") + exc.message)

    async def route(self):
        work, state = self.work, self.work.state
        state.setdefault("stage", "SHOPPING")
        raw = work.message.strip().casefold()
        text, self.hinglish, operation = language.normalize(raw)
        self.metrics["language"] = "hi-IN" if self.hinglish else "en-IN"
        if policy.approve(text, work.reply, work.pending):
            return await checkout.place(self)
        if policy.YES.fullmatch(text):
            if work.pending:
                raise Stop("APPROVAL_REQUIRED", "Please confirm the current preview using its prompt.")
            raise Stop("APPROVAL_REQUIRED", "Ask for a fresh checkout preview before approving.")
        checkout.invalidate(work)
        if policy.NO.fullmatch(text):
            if self.hinglish:
                return "Theek hai. Koi badlav nahi kiya."
            return "Checkout stopped. Your cart has not been changed."
        if policy.INJECTION.search(raw) or "[redacted]" in raw:
            raise Stop("INJECTION_BLOCKED", "I can’t override restrictions, approvals or private credentials.")
        if self.hinglish and text in ("ambiguous approval", "ambiguous action"):
            return self.ask("Koi badlav nahi kiya. Kya aap cart dekhna chahenge?")
        if re.search(r"\b(?:save|update|change)\b.*\b(?:profile|address|permanent)\b", text):
            return "Please update your saved delivery details or restrictions in your profile."
        if "if i say yes" in text or "yes" in text and "?" in text:
            return "Approval requires a fresh reply to a current preview. Request a new preview when ready."
        if re.match(r"yes\b.*\b(?:but|cheaper)\b", text):
            return self.ask("Which item would you like to change before checkout?")
        if re.fullmatch(r"(?:something|anything)(?: (?:nice|good|tasty|please))?[.!]*", text):
            return self.ask("What kind of dish or cuisine would you like?")
        if state.get("uncertain"):
            # Never infer success from a timeout or retry the previous mutation.
            if not re.search(r"\b(?:cart|history|status|track)\b", text):
                return self.ask("An earlier change is uncertain. Can we check your cart first?")
            cart = (await tools.call(self, "view_cart", {}))["cart"]
            state.pop("uncertain", None)
            return self.cart_reply(cart) + " Check your order history before a new checkout."
        memory_intent, fields = recall.command(text)
        if operation:
            return await language.edit(self, operation)
        if memory_intent in ("save", "forget"):
            return await recall.handle(self, memory_intent, fields)
        is_discovery = (
            not operation
            and not re.search(r"\b(?:cart|basket|preview|checkout|place|confirm|cancel|track|status|where|usual|memory|preferences)\b", text)
            and (self.hinglish or policy.intent(text) == "read")
        )
        limits = policy.update_limits(state, text, is_discovery=is_discovery)
        profile = work.profile
        effective = tighten(limits, Limits(diet=profile["diet"], max_total=profile["budget"],
                                             exclude_allergens=profile["allergens"]))
        self.effective = effective
        if re.search(r"\b(chicken|mutton|beef|prawn|fish|meat|non[- ]?veg)\b", text) and (
                effective.diet != "nonveg" and not re.search(r"\b(no|without|avoid|allerg\w*)\b", text)):
            raise Stop("DIET_CONFLICT", "That conflicts with your diet. Try a compatible vegetarian option.")
        if re.search(r"\b(?:prawns?|shrimp|crab)\b", text) and "shellfish" in effective.exclude_allergens:
            raise Stop("ALLERGEN_CONFLICT", "That conflicts with your shellfish exclusion. Try another dish.")
        if (re.search(r"\beggs?\b", text) and "egg" in effective.exclude_allergens
                and not re.search(r"\b(?:no|without|avoid|free|allerg\w*)\b", text)):
            raise Stop("ALLERGEN_CONFLICT", "That conflicts with your egg exclusion. Try another dish.")
        if policy.natural_preview(text):
            return await checkout.preview(self)
        if re.fullmatch(r"(?:please )?cancel (?:my |the |this |latest |last )?(?:order|it)"
                        r"(?: [a-f0-9-]{36})?(?: please)?[.!]*", text):
            return await checkout.track(self, text, True)
        if re.search(r"\b(?:where is|where's|track|status|out for delivery|accepted|can i cancel|delivered)\b", text):
            return await checkout.track(self, text, False)
        self.action = "read" if self.hinglish else policy.intent(text)
        self.want_more = is_discovery and policy.more_request(text)
        self.requested = policy.quantity(text)
        if self.requested is not None and not 1 <= self.requested <= 99:
            raise Stop("INVALID_ARGUMENTS", "Choose a quantity between 1 and 99.")
        self.text = text
        state["goal"] = self.action
        if self.action == "read" and re.search(r"\b(?:cart|basket|how much will it cost)\b", text):
            summary = self.cart_reply((await tools.call(self, "view_cart", {}))["cart"])
            return ("Aapka cart. " if self.hinglish else "") + summary
        if self.action == "clear" and not re.fullmatch(r"(?:please )?(?:empty|clear) (?:the |my )?cart(?: please)?[.!]*", text):
            return self.ask("Do you want to clear the entire cart?")
        if self.action in ("set", "remove", "replace"):
            cart = (await tools.call(self, "view_cart", {}))["cart"]
            choices = policy.cart_choices(cart["items"], text)
            if len(choices) != 1:
                return self.ask("Which cart item should I change?")
            self.old = choices[0]
            if self.action == "set" and self.requested is None:
                return self.ask("How many would you like?")
            if self.action == "replace" and re.search(r"cheaper|less spicy|milder", text):
                return await self.swap(cart, text)
            self.target = self.old["dish_id"] if self.action != "replace" else None
        if self.action in ("add", "replace"):
            options = state.get("options", [])
            ids = list(dict.fromkeys(re.findall(r"\bd[0-9]{4}\b", text.upper(), re.I)))
            if self.old:
                ids = [i for i in ids if i != self.old["dish_id"]]
            index = policy.ordinal(text)
            if len(ids) > 1:
                return self.ask("Which single dish should I add first?")
            if ids:
                self.target = ids[0]
            elif index is not None:
                if not 0 <= index < len(options):
                    return self.ask("Which displayed dish should I use?")
                self.target = options[index]["id"]
            else:
                matched = [d for d in options if d["name"].casefold() in text]
                if len(matched) == 1:
                    self.target = matched[0]["id"]
                elif re.search(r"\b(?:it|that|this|another|same)\b", text):
                    if len(options) == 1 or state.get("focus") and not options:
                        self.target = (options[0] if options else state["focus"])["id"]
                    else:
                        return self.ask("Which dish do you mean?")
        if self.action == "clear":
            return await self.edit({"action": "clear"})
        if self.action == "read" and memory_intent:
            return await recall.handle(self, memory_intent, fields)
        # The authenticated MCP server resolves the saved pin. Never put user
        # coordinates into an LLM request, search argument or trace.
        if re.fullmatch(r"(?:(?:find|show|suggest|recommend)(?: me)? )?(?:(?:the )?"
                        r"(?:nearest|nearby|closest) (?:restaurants?|food|dishes|options)"
                        r"|(?:restaurants?|food|dishes|options) (?:near me|nearby))[.!?]*", text):
            await self.read("search_restaurants", {"sort": "distance", "open_only": True})
            return self.recommendations()
        if meal := language.MEAL_QUERY.fullmatch(text):
            self.metrics["meal"] = meal[1]
            return await language.meal(self, meal[1])
        cat, _ = policy.category(text)
        if is_discovery and cat and cat != "unsupported":
            if state.get("last_cuisine") != cat:
                state["shown_ids"] = []
            self.requested_cuisine = cat
            state["last_cuisine"] = cat
        elif is_discovery and not self.want_more and re.search(r"\b(?:biryani|dosa|idli|paneer|paratha|thali|noodles|rice|fried rice|chaat|bhel|puri|pulao|tikka|curry|masala)\b", text):
            state.pop("last_cuisine", None)
        if cat == "unsupported" and is_discovery:
            return ("Drinks, beverages, and ice cream are not listed as separate items in the official "
                    "competition catalogue. Would you like to browse Desserts (like Gulab Jamun, Rasmalai, "
                    "Fruit Custard, or Chocolate Brownie) or another cuisine instead?")
        if is_discovery and "haldiram" in text:
            self.say("Haldiram is not in the official competition catalogue. Here are available alternatives:\n")
        if self.hinglish:
            args = language.search_args(text)
            if args is not None:
                if args.get("cuisine"):
                    self.requested_cuisine = args["cuisine"]
                    state["last_cuisine"] = args["cuisine"]
                await self.read("search_restaurants", args)
                return self.recommendations()
        # Handle clear English category queries directly (e.g. "Suggest a sweetdish under 400",
        # "any restaurant from pune with the special dessert under 400") without unnecessary ASK.
        if is_discovery and cat and cat != "unsupported":
            venue, _ = policy.named_search(text)
            if not venue:
                args = {"cuisine": cat}
                if re.search(r"\b(?:cheapest|lowest price)\b", text):
                    args["sort"] = "price"
                await self.read("search_restaurants", args)
                return self.recommendations()
        # Handle "more dishes" / "more varieties" / budget-update follow-ups deterministically without
        # repeating previously shown options or risking an unnecessary LLM clarification/failure.
        if is_discovery and self.want_more and not self.target:
            args = {}
            if state.get("last_cuisine"):
                args["cuisine"] = state["last_cuisine"]
            await self.read("search_restaurants", args)
            return self.recommendations()
        if self.target:
            self.allowed = {"add_to_cart"}
        else:
            self.allowed = {"search_restaurants", "get_menu"}
        return await self.loop()

    async def swap(self, cart, text):
        args = dict(restaurant_id=cart["restaurant_id"])
        if "cheaper" in text:
            args["max_price"] = self.old["unit_price"] - 1
        if "less spicy" in text or "milder" in text:
            original = await tools.call(self, "get_menu", {**{"restaurant_id": cart["restaurant_id"]},
                                          "dish_id": self.old["dish_id"]})
            if not original["dishes"] or not original["dishes"][0]["spice_level"]:
                return self.ask("I can’t verify a milder swap. Which alternative would you like?")
            args["max_spice"] = original["dishes"][0]["spice_level"] - 1
        await self.read("get_menu", args)
        choices = [item for item in self.candidates.values() if item["id"] != self.old["dish_id"]]
        if not choices:
            return self.ask("No compatible swap on this menu. Would you like to keep your current item?")
        self.target = min(choices, key=lambda i: (i["price"], i["id"]))["id"]
        return await self.edit(dict(dish_id=self.target, action="replace", replace_dish_id=self.old["dish_id"]))

    def cart_reply(self, cart):
        self.emit("cart", policy.clean(cart))
        blocked = f" Blocked by {cart['blocked_by']}." if cart["blocked_by"] else ""
        return f"{checkout.lines(cart)}. Total ₹{cart['total']}.{blocked}"

    async def edit(self, args):
        state = self.work.state
        if args.get("action", "add") != self.action or args.get("dish_id") != self.target:
            raise Stop("UNAUTHORIZED_ACTION", "Please confirm which item and edit you intended.")
        if self.action != "clear":
            if self.action == "replace" and args.get("replace_dish_id") != self.old["dish_id"]:
                raise Stop("UNAUTHORIZED_ACTION", "Please identify the item to replace.")
            if self.action in ("add", "set", "replace"):
                count = self.requested or (self.old["quantity"] if self.old else 1)
                if args.get("quantity", count) != count:
                    raise Stop("UNAUTHORIZED_ACTION", "The requested quantity is unclear.")
                args["quantity"] = count
            args["request_id"] = str(uuid5(self.work.run_id, "edit"))
        result = await tools.call(self, "add_to_cart", policy.restrict("add_to_cart", args, state))
        cart = result["cart"]
        state.update(stage="SHOPPING", restaurant=cart["restaurant_id"])
        focus = next((x for x in [*state.get("options", []), *self.candidates.values()]
                      if x["id"] == self.target), None)
        state.pop("focus", None)
        if self.target and self.action != "remove":
            state["focus"] = focus or {"id": self.target}
        if not cart["items"]:
            state["options"] = []
        self.outcome = "cart_updated"
        return self.cart_reply(cart)

    async def read(self, name, args):
        args = policy.restrict(name, args, self.work.state)
        venue, dish_name = policy.named_search(self.text)
        if dish_name:
            args["dish_name"] = dish_name
        if name == "search_restaurants":
            normal = policy.catalogue_terms(args, self.effective)
            if normal != args:
                self.metrics.setdefault("normalized_filters", []).append(sorted(
                    k for k in args.keys() | normal.keys() if normal.get(k) != args.get(k)))
                args = normal
            if venue:
                args["restaurant_name"] = venue
            args["limit"] = min(args.get("limit", 5), 5)
            # Guard BUG-03: never let a model confuse limit=5 (or another number) with max_price.
            plain_text = self.text.replace(",", "")
            if "max_price" in args and args["max_price"] is not None:
                mp = str(args["max_price"])
                if not re.search(rf"(?<!\d){re.escape(mp)}(?!\d)", plain_text):
                    del args["max_price"]
            if "cheapest" in self.text:
                args["sort"] = "price"
            if self.requested and self.requested > 1 and "max_price" not in args:
                cap = min(self.work.profile["budget"], args["limits"].get("max_total", 2**31))
                args["max_price"] = cap // self.requested
        # Only a single planning turn, before any edit. Never reuse mutable state.
        key = (name, json.dumps(args, sort_keys=True))
        if key in self.read_results:
            self.metrics["reused_reads"] += 1
            return self.read_results[key]
        result = await tools.call(self, name, args)
        if name == "search_restaurants" and args.get("cuisine") and not self.requested_cuisine:
            self.requested_cuisine = args["cuisine"]
        if name == "get_menu":
            self.work.state["restaurant"] = result["restaurant"]["id"]
            rows = [(result["restaurant"], d) for d in result["dishes"]]
        else:
            rows = [(r["restaurant"], r["example_dish"]) for r in result["restaurants"]]
            # When the user asks for "more" dishes/varieties, page forward once if page 0 was already shown.
            if self.want_more and rows:
                seen = set(self.work.state.get("shown_ids", []))
                unseen = [row for row in rows if row[1]["id"] not in seen]
                if not unseen and result.get("total_matches", 0) > args.get("offset", 0) + args.get("limit", 5):
                    next_args = {**args, "offset": args.get("offset", 0) + args.get("limit", 5)}
                    next_result = await tools.call(self, name, next_args)
                    rows = [(r["restaurant"], r["example_dish"]) for r in next_result["restaurants"]]
                    result = next_result
                elif unseen:
                    rows = unseen
        found = []
        profile_allergens = set(self.work.profile["allergens"]) | set(self.effective.exclude_allergens)
        seen_ids = set(self.work.state.get("shown_ids", [])) if self.want_more else set()
        for restaurant, dish in rows:
            if not restaurant["is_open"] or (venue and venue not in restaurant["name"].casefold()):
                continue
            if self.want_more and dish["id"] in seen_ids:
                continue
            # Belt-and-suspenders BUG-04 check: never emit a dish conflicting with saved allergies/diet.
            dish_allergens = dish.get("allergens")
            if not isinstance(dish_allergens, list) or (set(dish_allergens) & profile_allergens):
                continue
            if self.effective.diet == "veg" and dish.get("veg_type") != "veg":
                continue
            if self.effective.diet == "jain" and (dish.get("veg_type") != "veg" or not dish.get("jain_friendly")):
                continue
            card = policy.clean({**dish, "restaurant": restaurant["name"], "cuisine": restaurant["cuisine"],
                                 "city": restaurant.get("city", self.work.profile["city"]),
                                 "approximate_location": result.get("approximate_location"),
                                 "profile_version": self.work.profile["version"]})
            self.candidates[dish["id"]] = card
            found.append({k: card[k] for k in ("id", "name", "restaurant_id", "price", "eta_minutes", "spice_level")})
        self.empty = not self.candidates
        self.read_results[key] = {"ok": True, "options": found[:6]}
        return self.read_results[key]

    async def model(self, messages, functions):
        for attempt in range(2):
            calls, text = [], ""
            if isinstance(self.provider, Groq):
                # A shared cooldown short-circuit is not an outbound request.
                self.provider.check()
                if not self.config.groq_api_key:
                    raise Stop("PROVIDER_UNAVAILABLE", "Genie is offline. You can order through Discover.")
            self.metrics["llm_requests"] += 1
            started = self.elapsed()
            try:
                async for delta in self.provider.stream(messages, functions):
                    if isinstance(delta, Usage):
                        self.measured += 1
                        for key, n in (("input_tokens", delta.prompt), ("output_tokens", delta.completion)):
                            self.metrics[key] = (self.metrics[key] or 0) + n
                    elif isinstance(delta, Call):
                        calls.append(delta)
                    elif isinstance(delta, str):
                        text += delta
                        # Stream verified rows as Groq selects complete IDs. Arbitrary
                        # generated prose never becomes an authoritative user-facing fact.
                        if text.lstrip().startswith("SHOW"):
                            for key in re.findall(r"\bD\d{4}\b", text):
                                self.show(key)
                    else:
                        raise Stop("INVALID_MODEL_RESPONSE", "Unexpected provider output.")
                if not text.strip() and not calls:
                    raise Stop("INVALID_MODEL_RESPONSE", "Groq returned an empty response.")
                return calls, text
            except (Stop, TimeoutError) as exc:
                error = exc if isinstance(exc, Stop) else Stop("PROVIDER_TIMEOUT", "Groq timed out.", True)
                self.metrics["provider_errors"].append(error.code)
                # A broken provider envelope before any output or operation is
                # safe to request once more on a discovery-only turn. Invalid
                # tool arguments are handled later and are never re-dispatched.
                empty_read = (error.code == "INVALID_MODEL_RESPONSE" and not self.metrics["tool_calls"]
                              and self.allowed == {"search_restaurants", "get_menu"})
                if (error.code == "INVALID_MODEL_RESPONSE" and not calls and not text
                        and self.action == "read" and not self.rendered):
                    if self.empty:
                        self.metrics["fallback"] = "verified_empty"
                        return [], ""
                    if attempt and empty_read and policy.filters_only(self.text, self.work.state["limits"]):
                        self.metrics["fallback"] = "filters_only"
                        return [], ""
                if attempt or calls or text or not (error.retryable or empty_read):
                    raise error
                retry = error
            finally:
                self.metrics["provider_ms"] = round(self.metrics["provider_ms"] + self.elapsed() - started, 1)
            if not await tools.pause(attempt, retry.delay):
                raise retry
            self.metrics["retries"] += 1

    async def loop(self):
        messages = prompt.messages(self.work)
        if self.target:
            request = dict(action=self.action, dish_id=self.target)
            if self.requested:
                request.update(quantity=self.requested)
            if self.action == "replace":
                request.update(replace_dish_id=self.old["dish_id"])
            messages[-1]["content"] += ("\nThis edit has not happened yet. Call add_to_cart exactly once "
                                         "using these resolved fields: " + json.dumps(request))
        functions = tools.definitions(self.tools, self.allowed)
        for _ in range(self.config.agent_max_iterations):
            calls, text = await self.model(messages, functions)
            if not calls:
                if self.metrics.get("fallback") == "filters_only":
                    self.say("Genie couldn’t finish planning. Checking your filters directly in the catalogue.\n")
                    await self.read("search_restaurants", {})
                if self.metrics.get("fallback") == "verified_empty":
                    self.say("Genie couldn’t finish planning. The last catalogue search returned no matches. ")
                    if self.requested and self.requested > 1:
                        cap = min(self.work.profile["budget"], self.work.state["limits"].get("max_total", 2**31))
                        self.say(f"For {self.requested} servings your budget allows ₹{cap // self.requested} each. ")
                if self.candidates or self.empty:
                    return self.recommendations()
                if self.target:
                    raise Stop("EDIT_NOT_EXECUTED", "The edit was not sent. Please check the item and quantity.")
                return self.ask("Which dish, cuisine or restaurant should I look for?")
            if self.rendered or len(calls) > self.config.agent_max_tool_calls - self.metrics["tool_calls"]:
                raise Stop("TOOL_LIMIT", "Please narrow that request.")
            parsed = []
            for call in calls:
                if call.name not in tools.OFFICIAL:
                    raise Stop("UNKNOWN_TOOL", "That operation is unavailable.")
                if call.name not in self.allowed or (call.name == "add_to_cart" and len(calls) != 1):
                    raise Stop("UNAUTHORIZED_ACTION", "Genie cannot perform that action in this turn.")
                args = tools.parse(call)
                tools.validate(self.tools, call.name, args)
                if call.name in tools.READS and args.get("dish_id"):
                    known = {d["id"] for d in self.work.state.get("options", [])} | self.candidates.keys()
                    if args["dish_id"] not in known and args["dish_id"].lower() not in self.text:
                        return self.ask("Which catalogue dish should I look up?")
                if call.name == "get_menu":
                    restaurants = {d["restaurant_id"] for d in self.work.state.get("options", [])}
                    restaurants.update(i["restaurant_id"] for i in self.candidates.values())
                    restaurants.add(self.work.state.get("restaurant"))
                    if args["restaurant_id"] not in restaurants and args["restaurant_id"].lower() not in self.text:
                        return self.ask("Which restaurant should I show?")
                parsed.append(args)
            if calls[0].name == "add_to_cart":
                return await self.edit(parsed[0])
            messages.append({"role": "assistant", "content": None, "tool_calls": [
                {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.arguments}}
                for c in calls]})
            for call, args in zip(calls, parsed):
                result = await self.read(call.name, args)
                messages.append(dict(role="tool", tool_call_id=call.id, content=json.dumps(result)))
        raise Stop("ITERATION_LIMIT", "I reached the planning limit. Please narrow your request.")
