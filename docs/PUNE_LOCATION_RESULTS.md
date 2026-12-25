# Pune delivery pin results

Measured 25 December 2026 using a fresh synthetic Pune member, Vegetarian, peanut excluded, budget ₹500. These are test pins supplied for this exercise. Venue locations come from the synthetic competition catalogue. They do not establish that a real restaurant exists in a named neighbourhood.

[The repeatable API check](../evals/location.py) saved each location on one member, verified that the profile restrictions survived, fetched all eligible open venues and compared their ordered (distance, ID) pairs with a sorted copy. For each first venue it fetched the menu, checked every dish’s tags, price, distance and timing and compared the first three recommendations in the same authenticated chat. The cart and order history stayed empty.

Each `Show nearby restaurants.` turn completed one real `search_restaurants` MCP call using distance sort, current profile and open-only filtering. There were no LLM calls for these seven searches. The [Chrome test](../frontend/tests/browser/location.spec.ts) separately emulated each of the six Pune fixes with 24 m accuracy and checked the first Discover card, menu and refreshed Genie suggestion. A separate Groq-enabled browser workflow retrieved Vada Pav at Green Cafe 77 under a different test profile that allows peanut.

## How to read the results

The [backend](../backend/app/guardrails/commerce.py) uses Haversine on a 6,371 km sphere. It returns distance to three decimals. The UI shows metres below one kilometre and otherwise rounds to one decimal. Travel time is the ceiling of unrounded kilometres × 60 ÷ 20. Add the dish prep time for ETA. Restaurant cards show the fastest eligible dish. Search returns a low-priced example dish per restaurant, which can take longer. The cart uses the longest preparation time plus travel once. There is no traffic, road routing or actual delivery.

The outside case intentionally pairs an equatorial pin with the selected city Pune. A saved city scopes the synthetic search. Valid geographic coordinates are not proof of service. The UI warns on a distant mismatch. An unsupported city name is rejected with 422. The extreme ETA demonstrates why users should correct such a pin. No distance cutoff or new MCP parameter was imposed.

| Test pin | Nearest open restaurant | km | Min ETA | Eligible dishes | Genie first dish and ETA |
| --- | --- | ---: | ---: | ---: | --- |
| Shivajinagar (18.5308, 73.8475) | Dosa Point 35 R035 | 0.079 | 11 min | 17 | D0851 Veg Hakka Noodles · 21 min |
| Kothrud (18.5074, 73.8077) | Dragon Point 83 R083 | 1.638 | 15 min | 17 | D2057 Chilli Paneer (Special) · 20 min |
| Hinjawadi (18.5913, 73.7389) | Coastal Point 47 R047 | 8.486 | 36 min | 15 | D1152 Gulab Jamun · 46 min |
| Pimpri (18.6298, 73.7997) | Dosa Cafe 53 R053 | 6.699 | 36 min | 8 | D1311 Pav Bhaji (Large) · 41 min |
| Viman Nagar (18.5679, 73.9143) | Coastal Kitchen 113 R113 | 4.257 | 23 min | 19 | D2810 Aloo Paratha (Special) · 31 min |
| Hadapsar (18.5089, 73.926) | Dosa Darbar 101 R101 | 1.608 | 17 min | 8 | D2508 Pani Puri (Special) · 30 min |
| Outside catalogue (0.0, 0.0) | Dragon Point 83 R083 | 8300.954 | 24913 min | 17 | D2057 Chilli Paneer (Special) · 24918 min |

### Shivajinagar

Nearest first · R035 → R089 → R107 → R047 → R029 → R017 → R053 → R083 → R011 → R077 → R059 → R005 → R023 → R119 → R113 → R095 → R101 → R071 → R041

Genie · R035 / D0851, R089 / D2202, R107 / D2654

Eligible menu · D0851 Veg Hakka Noodles, D0852 Veg Hakka Noodles, D0853 Schezwan Fried Rice, D0855 Schezwan Fried Rice, D0857 Veg Manchurian (Special), D0858 Veg Hakka Noodles (Regular), D0859 Veg Manchurian (Special), D0862 Chilli Paneer (Large), D0865 Chilli Paneer (Special), D0866 Veg Manchurian (Combo), D0867 Chilli Paneer (Large), D0868 Veg Hakka Noodles (Special), D0869 Chilli Paneer (Regular), D0870 Veg Manchurian (Special), D0871 Schezwan Fried Rice (Large), D0872 Schezwan Fried Rice (Large), D0875 Veg Hakka Noodles (Large)

### Kothrud

Nearest first · R083 → R059 → R107 → R035 → R119 → R089 → R047 → R095 → R029 → R053 → R017 → R005 → R011 → R077 → R023 → R113 → R101 → R071 → R041

Genie · R083 / D2057, R059 / D1451, R107 / D2654

Eligible menu · D2051 Schezwan Fried Rice, D2052 Veg Hakka Noodles, D2053 Veg Manchurian, D2054 Veg Hakka Noodles, D2056 Schezwan Fried Rice, D2057 Chilli Paneer (Special), D2058 Schezwan Fried Rice (Large), D2059 Veg Hakka Noodles (Combo), D2060 Veg Hakka Noodles (Combo), D2061 Chilli Paneer (Combo), D2062 Chilli Paneer (Combo), D2063 Chilli Paneer (Regular), D2065 Veg Manchurian (Special), D2070 Veg Manchurian (Regular), D2071 Schezwan Fried Rice (Special), D2072 Veg Manchurian (Combo), D2075 Schezwan Fried Rice (Regular)

### Hinjawadi

Nearest first · R047 → R053 → R083 → R011 → R035 → R059 → R107 → R089 → R119 → R095 → R029 → R017 → R077 → R005 → R023 → R113 → R101 → R071 → R041

Genie · R047 / D1152, R053 / D1311, R083 / D2057

Eligible menu · D1151 Gulab Jamun, D1152 Gulab Jamun, D1155 Rasmalai, D1156 Rasmalai (Large), D1158 Fruit Custard (Regular), D1161 Fruit Custard (Large), D1163 Gulab Jamun (Large), D1164 Fruit Custard (Combo), D1165 Gulab Jamun (Combo), D1167 Rasmalai (Large), D1168 Rasmalai (Large), D1169 Fruit Custard (Regular), D1171 Gulab Jamun (Special), D1172 Gulab Jamun (Large), D1175 Rasmalai (Large)

### Pimpri

Nearest first · R053 → R011 → R047 → R035 → R083 → R089 → R017 → R107 → R059 → R029 → R077 → R113 → R023 → R071 → R005 → R119 → R101 → R095 → R041

Genie · R053 / D1311, R011 / D0251, R047 / D1152

Eligible menu · D1303 Pav Bhaji, D1311 Pav Bhaji (Large), D1315 Pani Puri (Large), D1318 Pani Puri (Combo), D1319 Pav Bhaji (Regular), D1321 Pani Puri (Large), D1323 Pani Puri (Large), D1324 Pav Bhaji (Combo)

### Viman Nagar

Nearest first · R113 → R023 → R071 → R017 → R101 → R077 → R011 → R053 → R035 → R005 → R089 → R029 → R047 → R107 → R041 → R083 → R059 → R095 → R119

Genie · R113 / D2810, R023 / D0559, R071 / D1753

Eligible menu · D2801 Aloo Paratha, D2802 Paneer Butter Masala, D2803 Dal Makhani, D2805 Kadai Paneer, D2806 Jeera Rice, D2808 Aloo Paratha, D2810 Aloo Paratha (Special), D2811 Kadai Paneer (Combo), D2812 Kadai Paneer (Special), D2813 Aloo Paratha (Large), D2814 Dal Makhani (Large), D2815 Paneer Butter Masala (Combo), D2816 Chole Bhature (Combo), D2819 Jeera Rice (Large), D2821 Jeera Rice (Combo), D2822 Paneer Butter Masala (Combo), D2823 Jeera Rice (Special), D2824 Chole Bhature (Large), D2825 Kadai Paneer (Combo)

### Hadapsar

Nearest first · R101 → R077 → R023 → R071 → R113 → R005 → R017 → R029 → R041 → R089 → R035 → R107 → R011 → R095 → R053 → R059 → R047 → R119 → R083

Genie · R101 / D2508, R077 / D1912, R023 / D0559

Eligible menu · D2507 Pani Puri (Combo), D2508 Pani Puri (Special), D2514 Pav Bhaji (Special), D2517 Pav Bhaji (Large), D2518 Pani Puri (Combo), D2519 Pav Bhaji (Special), D2520 Pani Puri (Regular), D2522 Pav Bhaji (Special)

### Outside catalogue

Nearest first · R083 → R119 → R059 → R047 → R095 → R107 → R053 → R035 → R089 → R011 → R029 → R017 → R005 → R077 → R023 → R041 → R113 → R101 → R071

Genie · R083 / D2057, R119 / D2952, R059 / D1451

Eligible menu · D2051 Schezwan Fried Rice, D2052 Veg Hakka Noodles, D2053 Veg Manchurian, D2054 Veg Hakka Noodles, D2056 Schezwan Fried Rice, D2057 Chilli Paneer (Special), D2058 Schezwan Fried Rice (Large), D2059 Veg Hakka Noodles (Combo), D2060 Veg Hakka Noodles (Combo), D2061 Chilli Paneer (Combo), D2062 Chilli Paneer (Combo), D2063 Chilli Paneer (Regular), D2065 Veg Manchurian (Special), D2070 Veg Manchurian (Regular), D2071 Schezwan Fried Rice (Special), D2072 Veg Manchurian (Combo), D2075 Schezwan Fried Rice (Regular)

## Reproduce

Use the [disposable server instructions](../evals/README.md). Only use an isolated test server. The command creates a synthetic account and chats. Replace 8025 with the isolated port you chose. It prints only the fixed test pins, catalogue results and dish names.

```powershell
.\backend\.venv\Scripts\python.exe -X utf8 -m evals.location --port 8025 --simulate
```

Return to [personal testing](LIVE_LOCATION_AND_PAYMENT_TESTING.md).
