"""A bounded tool loop. The model can select operations, never grant permission."""
import asyncio
import json
import re
import time
from datetime import UTC, datetime
from uuid import uuid5

from app.agent import checkout, language, nlu, policy, prompt, recall, tools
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
        self.nlu_plan = None
        self.last_total_matches = 0
        self.exact_restaurant_id = None
        self.required_terms = []
        self.excluded_terms = []
        self.active_dish_category = None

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
            self.say(f"{prefix}{len(self.rendered)}. {item['name']} at {item['restaurant']} "
                     f"— ₹{item['price']}, about {item['eta_minutes']} min, spice {item['spice_level']}/5.")

    def _explain_no_match(self):
        state = self.work.state
        city = self.work.profile["city"]
        cuisines = list(getattr(self.work, "city_cuisines", None) or [])
        included = list(state.get("include_cuisines", [])) or ([self.requested_cuisine] if self.requested_cuisine else [])
        excluded = state.get("exclude_cuisines", [])
        limits = state.get("limits", {})
        state.pop("pending_question", None)

        # Specific dish/category unavailable (e.g., shawarma, roti, thali, biryani, pav)
        if self.active_dish_category in ("shawarma", "roti", "thali", "pav", "biryani", "starter") or self.required_terms:
            label = " ".join(self.required_terms) if self.required_terms else self.active_dish_category
            if self.active_dish_category == "shawarma":
                state["pending_question"] = {"kind": "suggest_rolls"}
                return (f"I couldn't find {label} in the available {city} catalogue. "
                        "Would you like to see similar rolls or wraps instead?")
            if self.active_dish_category == "roti":
                return (f"I couldn't find {label} (roti, naan, or chapati) in the available {city} catalogue "
                        "matching your current filters. I won't substitute unrelated rice or noodles — "
                        "would you like to see available main dishes instead?")
            if self.active_dish_category == "thali":
                return (f"I couldn't find a {label} matching your filters in the available {city} catalogue. "
                        "Would you like to browse North Indian or South Indian main dishes instead?")
            return (f"I couldn't find {label} in the available {city} catalogue matching your current filters "
                    "(including any dietary, allergy, spice, budget, or delivery limits). "
                    "Would you like to relax a filter or try another dish?")

        parts = []
        missing = [c for c in included if cuisines and c not in cuisines]
        if missing:
            state.pop("last_cuisine", None)
            state["include_cuisines"] = [c for c in included if c not in missing]
            avail = [c for c in cuisines if c not in excluded]
            msg = f"I don't see {', '.join(missing)} restaurants in the official {city} catalogue."
            if excluded:
                msg += f" I kept {', '.join(excluded)} excluded as you asked."
            if avail:
                msg += f" Available options in {city}: {', '.join(avail)}."
                state["pending_question"] = {"kind": "browse_city_cuisines"}
            return msg + " Would you like to browse one of those instead?"
        if self.want_more and state.get("shown_ids"):
            reasons = []
            if excluded:
                reasons.append(f"excluding {', '.join(excluded)}")
            if limits.get("max_eta_minutes"):
                reasons.append(f"{limits['max_eta_minutes']}-minute delivery limit")
            if limits.get("max_total"):
                reasons.append(f"₹{limits['max_total']} budget")
            if self.work.profile.get("allergens") or limits.get("exclude_allergens"):
                tags = sorted(set(self.work.profile.get("allergens", [])) | set(limits.get("exclude_allergens", [])))
                reasons.append(f"{', '.join(tags)} restriction")
            reason_txt = f" with your {', '.join(reasons)}" if reasons else ""
            parts.append(f"I couldn't find any additional dishes beyond the {len(state['shown_ids'])} I already showed{reason_txt}.")
            if limits.get("max_eta_minutes"):
                next_eta = min(120, limits["max_eta_minutes"] + 15)
                state["pending_question"] = {"kind": "extend_eta", "next_eta": next_eta}
                parts.append(f"Would you like me to extend the delivery limit beyond {limits['max_eta_minutes']} minutes?")
            elif limits.get("max_total"):
                state["pending_question"] = {"kind": "raise_budget_or_cuisine"}
                parts.append("Would you like to raise your budget or pick another cuisine?")
            else:
                parts.append("Would you like to try a different cuisine or relax a filter?")
            return " ".join(parts)
        constraints = []
        if included:
            constraints.append(f"cuisine {', '.join(included)}")
        if excluded:
            constraints.append(f"excluding {', '.join(excluded)}")
        if limits.get("max_eta_minutes"):
            constraints.append(f"under {limits['max_eta_minutes']} min")
        if limits.get("max_total"):
            constraints.append(f"under ₹{limits['max_total']}")
        if self.work.profile.get("allergens"):
            constraints.append(f"avoiding {', '.join(self.work.profile['allergens'])}")
        detail = f" ({', '.join(constraints)})" if constraints else ""
        return (f"No eligible dishes matched your request{detail}. "
                "Would you like to adjust the delivery time, budget, or cuisine?")

    def recommendations(self):
        state = self.work.state
        if not self.rendered:
            ordered = sorted(
                self.candidates.keys(),
                key=lambda k: nlu.meal_score(self.candidates[k], state.get("meal_type")),
            )
            for key in ordered:
                self.show(key)
        if not self.rendered:
            state["options"] = []
            self.outcome = "no_match"
            return self._explain_no_match()
        state["options"] = [self.candidates[k] for k in self.rendered]
        shown = list(dict.fromkeys([*state.get("shown_ids", []), *self.rendered]))[-24:]
        state["shown_ids"] = shown
        history = list(state.get("shown_history", []))
        known = {h["id"] for h in history}
        for item in state["options"]:
            if item["id"] not in known:
                history.append(item)
                known.add(item["id"])
        state["shown_history"] = history[-18:]
        if len(state["options"]) == 1:
            state["restaurant"] = state["options"][0]["restaurant_id"]
        self.outcome = "recommended"
        allergens = set(self.work.profile.get("allergens", [])) | set(state.get("limits", {}).get("exclude_allergens", []))
        if allergens:
            return ("\nEstimates and allergen tags come from the catalogue and do not guarantee "
                    "absence of cross-contamination.")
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
            pq = state.get("pending_question")
            if pq and not re.search(r"\b(?:confirm|approve|place)\b", text):
                return await self._handle_pending_yes(pq)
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
        # Hybrid LLM-first NLP path when real Groq provider is active.
        if isinstance(self.provider, Groq) and self.config.groq_api_key:
            return await self.route_nlu(text)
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

    async def edit(self, args, suffix=""):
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
            args["request_id"] = str(uuid5(self.work.run_id, f"edit:{suffix}" if suffix else "edit"))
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
        # Shared authoritative hard-constraint gate (Phase 12)
        seen_ids = set(self.work.state.get("shown_ids", [])) if self.want_more else set()
        profile_dict = self.work.profile
        for restaurant, dish in rows:
            if venue and venue not in restaurant["name"].casefold():
                continue
            if not nlu.validate_candidate(
                restaurant,
                dish,
                self.work.state,
                profile_dict,
                effective_diet=self.effective.diet,
                exclude_ids=seen_ids,
                exact_restaurant_id=self.exact_restaurant_id,
                required_terms=self.required_terms or None,
                excluded_terms=self.excluded_terms or None,
                dish_category=self.active_dish_category,
            ):
                continue
            card = policy.clean({**dish, "restaurant": restaurant["name"], "cuisine": restaurant["cuisine"],
                                 "city": restaurant.get("city", profile_dict["city"]),
                                 "approximate_location": result.get("approximate_location"),
                                 "profile_version": profile_dict["version"]})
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

    async def _handle_pending_yes(self, pq):
        state = self.work.state
        state.pop("pending_question", None)
        kind = pq.get("kind")
        self.text = ""
        self.action = "read"
        profile = self.work.profile
        limits = Limits(**state.get("limits", {}))
        self.effective = tighten(limits, Limits(diet=profile["diet"], max_total=profile["budget"],
                                                exclude_allergens=profile["allergens"]))
        if kind == "extend_eta":
            new_eta = pq.get("next_eta", 45)
            state.setdefault("limits", {})["max_eta_minutes"] = new_eta
            state["shown_ids"] = []
            self.say(f"Sure, extending the delivery limit to {new_eta} minutes.\n")
            return await self._discover_nlu(nlu.Plan(intent="discovery", max_eta_minutes=new_eta, eta_op="set"))
        if kind == "browse_city_cuisines":
            state["include_cuisines"] = []
            state.pop("last_cuisine", None)
            state["shown_ids"] = []
            return await self._discover_nlu(nlu.Plan(intent="discovery"))
        if kind == "suggest_rolls":
            state["shown_ids"] = []
            plan = nlu.Plan(intent="discovery", dish_terms=["roll"])
            self.required_terms = ["roll"]
            return await self._discover_nlu(plan)
        if kind == "raise_budget_or_cuisine":
            return self.ask("Would you like to raise your budget, or switch to a different cuisine?")
        return self.ask("What would you like me to adjust?")

    async def route_nlu(self, text):
        work, state = self.work, self.work.state
        state.pop("pending_question", None)
        norm_text = nlu.normalize_dish_spelling(text)
        plan, meta = await nlu.plan_turn(self.config, self.provider, work, norm_text, hinglish=self.hinglish)
        self.nlu_plan = plan
        self.metrics["nlu_source"] = meta["nlu_source"]
        self.metrics["llm_requests"] += meta["llm_requests"]
        self.metrics["provider_ms"] = round(self.metrics["provider_ms"] + meta["provider_ms"], 1)
        if meta["provider_errors"]:
            self.metrics["provider_errors"].extend(meta["provider_errors"])
        if meta.get("input_tokens") is not None:
            self.measured += 1
            self.metrics["input_tokens"] = (self.metrics["input_tokens"] or 0) + meta["input_tokens"]
            self.metrics["output_tokens"] = (self.metrics["output_tokens"] or 0) + (meta.get("output_tokens") or 0)
        if plan.language in ("hi", "hinglish"):
            self.hinglish = True
            self.metrics["language"] = "hi-IN"
        # Belt-and-suspenders allergy extraction: never miss declared allergies even if LLM drops one.
        det_allergens = set()
        for tag, words in policy.TAGS.items():
            if re.search(rf"(?:allerg\w*|without|no|avoid|exclude|free of)\b[^.;!?]{{0,50}}\b(?:{words})\b"
                         rf"|\b(?:{words})[ -](?:free|allerg\w*)", norm_text):
                det_allergens.add(tag)
        if re.search(r"\b(?:no|without|avoid|allergic to)\s+nuts?\b|\bnut allergy\b", norm_text):
            det_allergens.update(["tree_nut", "peanut"])
        if det_allergens:
            plan.exclude_allergens = sorted(set(plan.exclude_allergens) | det_allergens)
        nlu.apply_plan_state(state, plan, work.profile)
        # If the user just declared allergies with no search intent, confirm & store safely.
        if (det_allergens and re.search(r"\ballerg\w*\b", norm_text)
                and not re.search(r"\b(?:find|show|suggest|give|search|under|dinner|lunch|breakfast|starter|biryani|order|add)\b", norm_text)):
            tags = ", ".join(sorted(set(state.get("limits", {}).get("exclude_allergens", []))))
            return (f"I've recorded your allergy restriction ({tags}) for this conversation. "
                    "All future recommendations here will exclude tagged dishes — note that catalogue allergen tags "
                    "do not guarantee absence of cross-contamination. What would you like to eat?")
        profile = work.profile
        limits = Limits(**state.get("limits", {}))
        effective = tighten(limits, Limits(diet=profile["diet"], max_total=profile["budget"],
                                             exclude_allergens=profile["allergens"]))
        self.effective = effective
        self.text = norm_text
        self.action = "read"
        self.requested = plan.quantity
        self.want_more = plan.exclude_previous or plan.intent == "more_options"
        self.required_terms = list(plan.dish_terms)
        self.excluded_terms = list(plan.exclude_dish_terms)
        self.active_dish_category = plan.dish_category or state.get("dish_category")
        # Detect explicit non-veg / meat keywords safely
        if (re.search(r"\b(?:non[- ]?veg(?:etarian)?)\b", norm_text)
                and not re.search(r"\b(?:no|without|avoid)\s+non[- ]?veg\b", norm_text)
                and effective.diet == "nonveg"):
            state["require_nonveg"] = True
        if state.get("include_cuisines"):
            self.requested_cuisine = state["include_cuisines"][0]

        if (re.search(r"\b(chicken|mutton|beef|prawn|fish|meat|non[- ]?veg)\b", text)
                and effective.diet != "nonveg"
                and not re.search(r"\b(no|without|avoid|allerg\w*)\b", text)):
            raise Stop("DIET_CONFLICT", "That conflicts with your diet. Try a compatible vegetarian option.")
        if re.search(r"\b(?:prawns?|shrimp|crab)\b", text) and "shellfish" in effective.exclude_allergens:
            raise Stop("ALLERGEN_CONFLICT", "That conflicts with your shellfish exclusion. Try another dish.")
        if (re.search(r"\beggs?\b", text) and "egg" in effective.exclude_allergens
                and not re.search(r"\b(?:no|without|avoid|free|allerg\w*)\b", text)):
            raise Stop("ALLERGEN_CONFLICT", "That conflicts with your egg exclusion. Try another dish.")

        if plan.intent == "preview_order" or policy.natural_preview(text):
            return await checkout.preview(self)
        if plan.intent == "cancel_order" or re.fullmatch(
                r"(?:please )?cancel (?:my |the |this |latest |last )?(?:order|it)"
                r"(?: [a-f0-9-]{36})?(?: please)?[.!]*", text):
            return await checkout.track(self, text, True)
        if plan.intent == "track_order" or re.search(
                r"\b(?:where is|where's|track|status|out for delivery|can i cancel|delivered)\b", text):
            return await checkout.track(self, text, False)
        if plan.intent == "cart_view":
            cart = (await tools.call(self, "view_cart", {}))["cart"]
            return self.cart_reply(cart)
        if plan.intent == "cart_clear":
            self.action = "clear"
            return await self.edit({"action": "clear"})
        if plan.intent == "preparation_note":
            note = plan.preparation_note or "freshly prepared"
            return (f"Got it — I've noted your preference for {note}. "
                    "Since this is a simulated ordering app, I can't guarantee kitchen preparation or temperature, "
                    "and I've kept your current cart and recommendations as they are.")
        if plan.intent == "question_about_shown":
            return self._answer_shown(plan)
        if plan.intent == "compare_or_combine":
            return await self._compare_or_combine(plan)
        if plan.intent == "cart_add":
            return await self._cart_add_nlu(plan, text)
        if plan.intent in ("cart_remove", "cart_replace"):
            return await self._cart_modify_nlu(plan, text)
        if plan.intent == "general_help":
            return (plan.acknowledgement or
                    "I can help you discover meals, exclude cuisines or allergens, compare options within your budget, "
                    "manage your cart, preview your order, and track simulated deliveries. What are you craving?")
        if plan.intent == "clarification" and not (
                state.get("include_cuisines") or state.get("exclude_cuisines")
                or plan.meal_type or plan.dish_terms):
            return self.ask(plan.acknowledgement or "What kind of food, cuisine, or budget would you like?")
        return await self._discover_nlu(plan)

    def _resolve_refs(self, refs, text):
        state = self.work.state
        pool = list(state.get("options", [])) + [
            h for h in state.get("shown_history", [])
            if h["id"] not in {o["id"] for o in state.get("options", [])}
        ]
        found = []
        seen = set()
        low = text.casefold()
        if re.search(r"\b(?:both|all of (?:them|those))\b", low) and len(state.get("options", [])) >= 2:
            return list(state["options"][:2])
        ordinal_idx = policy.ordinal(low)
        if ordinal_idx is not None and 0 <= ordinal_idx < len(state.get("options", [])):
            opt = state["options"][ordinal_idx]
            found.append(opt)
            seen.add(opt["id"])
        for ref in [*refs, low]:
            token = ref.casefold().strip()
            if not token:
                continue
            for item in pool:
                if item["id"] in seen:
                    continue
                name = item["name"].casefold()
                if (item["id"].casefold() == token or token in name or name in token
                        or any(w in name for w in re.findall(r"[a-z]{4,}", token)
                               if w not in {"food", "dish", "have", "shown", "with", "both", "from", "make", "sure", "fresh", "freshly", "served", "want", "more", "some", "that", "this", "them", "above", "please", "order", "item"})):
                    found.append(item)
                    seen.add(item["id"])
        return found

    def _answer_shown(self, plan):
        matches = self._resolve_refs(plan.dish_references, self.text)
        if not matches:
            options = self.work.state.get("options", [])
            if not options:
                return self.ask("I don't have previous recommendations in this chat yet. What would you like me to look for?")
            matches = options[:3]
        note_text = ""
        if plan.preparation_note:
            note_text = (f" I've also noted your preference for {plan.preparation_note} "
                         "(simulated orders cannot guarantee kitchen acceptance or freshness).")
        if len(matches) == 1:
            m = matches[0]
            return (f"Yes, {m['name']} is available from {m['restaurant']} for ₹{m['price']} "
                    f"(estimated {m['eta_minutes']} min).{note_text} Would you like to add it to your cart?")
        rests = {m["restaurant_id"] for m in matches}
        names = ", ".join(f"{m['name']} ({m['restaurant']}, ₹{m['price']})" for m in matches[:3])
        if len(rests) == 1:
            return (f"Yes, those are from the same restaurant: {names}.{note_text} "
                    "Would you like me to add them to your cart?")
        return (f"I did show those items — {names} — but they're from separate restaurants. "
                "Your cart can hold items from one restaurant per order, so you can pick one restaurant to start."
                + note_text)

    async def _compare_or_combine(self, plan):
        cart = (await tools.call(self, "view_cart", {}))["cart"]
        cap = min(self.work.profile["budget"], self.work.state.get("limits", {}).get("max_total", 2**31))
        if cart["items"]:
            remaining = cap - cart["total"]
            rid = cart["restaurant_id"]
            base_msg = f"Your cart total is ₹{cart['total']}, leaving ₹{max(0, remaining)} under your ₹{cap} limit."
        elif self.work.state.get("options"):
            first = self.work.state["options"][0]
            remaining = cap - first["price"]
            rid = first["restaurant_id"]
            base_msg = f"Pairing with {first['name']} (₹{first['price']}) leaves ₹{max(0, remaining)} under your ₹{cap} limit at {first['restaurant']}."
        else:
            return await self._discover_nlu(plan)
        if remaining <= 0:
            return f"{base_msg} There's no remaining budget for another item unless you raise your budget."
        await self.read("get_menu", {"restaurant_id": rid, "max_price": remaining})
        existing_ids = {i["dish_id"] for i in cart["items"]} | (
            {self.work.state["options"][0]["id"]} if not cart["items"] and self.work.state.get("options") else set()
        )
        for did in list(self.candidates.keys()):
            if did in existing_ids:
                del self.candidates[did]
        if not self.candidates:
            return f"{base_msg} I didn't find another compatible dish from that restaurant within ₹{remaining}."
        self.say(base_msg + "\n")
        return self.recommendations()

    async def _cart_add_nlu(self, plan, text):
        matches = self._resolve_refs(plan.dish_references, text)
        if not matches:
            return self.ask("Which displayed dish should I add to your cart?")
        rests = {m["restaurant_id"] for m in matches}
        if len(rests) > 1:
            names = ", ".join(f"{m['name']} ({m['restaurant']})" for m in matches[:2])
            return (f"Those items are from different restaurants ({names}). "
                    "A single order can only include one restaurant — which one should I add first?")
        self.action = "add"
        qty = plan.quantity or 1
        last_reply = ""
        for idx, item in enumerate(matches[:3]):
            self.target = item["id"]
            self.requested = qty
            last_reply = await self.edit({"action": "add", "dish_id": item["id"], "quantity": qty}, suffix=str(idx))
        return last_reply

    async def _cart_modify_nlu(self, plan, text):
        cart = (await tools.call(self, "view_cart", {}))["cart"]
        if not cart["items"]:
            return "Your cart is currently empty."
        ordinal_idx = policy.ordinal(text)
        chosen = None
        if ordinal_idx is not None and 0 <= ordinal_idx < len(cart["items"]):
            chosen = cart["items"][ordinal_idx]
        else:
            choices = policy.cart_choices(cart["items"], " ".join([*plan.dish_references, text]))
            if len(choices) == 1:
                chosen = choices[0]
        if not chosen:
            return self.ask("Which cart item would you like to change?")
        self.old = chosen
        self.action = "remove" if plan.intent == "cart_remove" else "replace"
        if self.action == "remove":
            self.target = chosen["dish_id"]
            return await self.edit({"action": "remove", "dish_id": chosen["dish_id"]})
        return await self.swap(cart, text)

    async def _browse_exact_restaurant(self, plan):
        state = self.work.state
        target_name = (plan.restaurant_name or state.get("exact_restaurant_name") or "").strip()
        rid = None
        if plan.same_restaurant and not plan.restaurant_name:
            rid = state.get("exact_restaurant_id") or state.get("restaurant")
            if not rid and state.get("options"):
                rid = state["options"][0]["restaurant_id"]
        if not rid and target_name:
            for item in [*state.get("options", []), *state.get("shown_history", [])]:
                if item.get("restaurant", "").casefold() == target_name.casefold():
                    rid = item["restaurant_id"]
                    break
        if not rid and target_name:
            # Resolve via real MCP search_restaurants and enforce EXACT restaurant name match.
            raw = await tools.call(self, "search_restaurants", {"restaurant_name": target_name, "limit": 5})
            matches = [r["restaurant"] for r in raw.get("restaurants", [])]
            exact = [r for r in matches if r["name"].casefold() == target_name.casefold()]
            if exact:
                rid = exact[0]["id"]
            elif len(matches) == 1 and target_name.casefold() in matches[0]["name"].casefold():
                rid = matches[0]["id"]
        if not rid:
            self.outcome = "no_match"
            return (f"I couldn't find an exact match for {target_name or 'that restaurant'} "
                    f"in {self.work.profile['city']}. Please check the restaurant name so I don't "
                    "substitute a different place.")
        self.exact_restaurant_id = rid
        state["exact_restaurant_id"] = rid
        state["restaurant"] = rid
        if plan.acknowledgement:
            self.say(plan.acknowledgement + "\n")
        menu_args = {"restaurant_id": rid}
        if self.effective.min_spice is not None:
            menu_args["min_spice"] = self.effective.min_spice
        if self.effective.max_total is not None and self.effective.max_total < 2**31:
            menu_args["max_price"] = self.effective.max_total
        await self.read("get_menu", menu_args)
        return self.recommendations()

    async def _discover_nlu(self, plan):
        state = self.work.state
        if plan.same_restaurant or plan.restaurant_name:
            return await self._browse_exact_restaurant(plan)
        city_cuisines = list(getattr(self.work, "city_cuisines", None) or [])
        included = list(state.get("include_cuisines", []))
        excluded = set(state.get("exclude_cuisines", []))
        if plan.acknowledgement:
            self.say(plan.acknowledgement + "\n")
        if plan.meal_type == "beverage":
            self.outcome = "no_match"
            return ("Drinks and beverages aren't listed as separate items in the official competition catalogue. "
                    "Would you like to browse Desserts or another cuisine instead?")

        # If searching for a specific dish/category (e.g. biryani, shawarma, pav, roti, thali, starter),
        # search actual dish names across ALL eligible restaurants — never assume cuisine-only!
        dish_mode = bool(
            self.required_terms
            or (self.active_dish_category and self.active_dish_category != "dessert")
        )
        if dish_mode:
            terms_to_try = list(self.required_terms)
            if not terms_to_try and self.active_dish_category in ("pav", "thali", "shawarma", "biryani", "roti"):
                terms_to_try = [self.active_dish_category]
            if self.active_dish_category == "starter":
                terms_to_try = ["manchurian", "chilli paneer", "kathi roll", "fish fry", "medu vada", "dabeli"]
            for term in terms_to_try:
                if self.metrics["tool_calls"] >= self.config.agent_max_tool_calls:
                    break
                # Keep dish_name concise; validate_candidate verifies every word in dish name.
                args = {"open_only": True, "dish_name": term, "limit": 5}
                if self.effective.min_spice:
                    args["min_spice"] = self.effective.min_spice
                await self.read("search_restaurants", args)
                # For explicit non-veg multi-word requests (e.g. "chicken biryani"), search full phrase first.
            # NEVER silently drop dish_name and return unrelated food (Phase 12).
            return self.recommendations()

        if included:
            available = [c for c in included if not city_cuisines or c in city_cuisines]
            if not available:
                state["options"] = []
                self.outcome = "no_match"
                return self._explain_no_match()
            query_cuisines = [c for c in available if c not in excluded]
        elif excluded and city_cuisines:
            allowed = [c for c in city_cuisines if c not in excluded]
            if state.get("meal_type") == "dinner":
                allowed.sort(key=lambda c: 0 if c in nlu.DINNER_MAIN_CUISINES else 1)
            query_cuisines = allowed[:5]
        elif state.get("meal_type") == "dinner" and city_cuisines:
            allowed = [c for c in city_cuisines if c in nlu.DINNER_MAIN_CUISINES]
            query_cuisines = (allowed or city_cuisines)[:4]
        else:
            query_cuisines = [None]

        base_args = {"open_only": True}
        if self.effective.min_spice:
            base_args["min_spice"] = self.effective.min_spice
        if re.search(r"\b(?:cheapest|lowest price)\b", self.text):
            base_args["sort"] = "price"

        found_rests = []
        for cuisine in query_cuisines:
            if self.metrics["tool_calls"] >= self.config.agent_max_tool_calls:
                break
            args = dict(base_args)
            if cuisine:
                args["cuisine"] = cuisine
            res = await self.read("search_restaurants", args)
            for opt in res.get("options", []):
                if opt["restaurant_id"] not in found_rests:
                    found_rests.append(opt["restaurant_id"])
            if len(self.candidates) >= 6 and not excluded:
                break

        # If explicit non-veg yielded 0 from search_restaurants' single cheapest example_dish,
        # inspect actual menus of top open restaurants in non-excluded cuisines via real MCP!
        if not self.candidates and state.get("require_nonveg") and self.metrics["tool_calls"] < self.config.agent_max_tool_calls:
            probe_rids = list(found_rests)
            if not probe_rids:
                for cuisine in query_cuisines[:3]:
                    if self.metrics["tool_calls"] >= self.config.agent_max_tool_calls:
                        break
                    raw = await tools.call(self, "search_restaurants", {"open_only": True, "limit": 5, **({"cuisine": cuisine} if cuisine else {})})
                    for r in raw.get("restaurants", []):
                        rid = r["restaurant"]["id"]
                        if rid not in probe_rids:
                            probe_rids.append(rid)
            for rid in probe_rids[:4]:
                if self.metrics["tool_calls"] >= self.config.agent_max_tool_calls or len(self.candidates) >= 3:
                    break
                margs = {"restaurant_id": rid}
                if self.effective.min_spice:
                    margs["min_spice"] = self.effective.min_spice
                await self.read("get_menu", margs)

        return self.recommendations()
