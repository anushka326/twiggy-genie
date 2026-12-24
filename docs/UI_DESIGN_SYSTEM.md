# Visual and interaction design

Twiggy Genie's mark combines a smiling orange bowl, a chat tail and two sparks. The warm public pages introduce the product with a food photograph. Inside the workspace, text, recommendations and the current cart take priority.

| Choice | Implementation |
| --- | --- |
| Typography | Locally bundled Plus Jakarta Sans Variable for controls and body text. DM Serif Display italic for the main accent line |
| Colours | Ink `#231e1a`, cream `#fffbf5`, action `#cb410a`, decorative orange `#e84e0b`, success `#167044`. Explanatory text accompanies colours and symbols |
| Spacing | 8–16 px between related elements, 20–32 px inside large panels. Reading area capped near 760 px |
| Shape | Softly rounded cards and form fields. Pill-shaped primary actions on public pages. Original [SVG mark](../frontend/public/genie.svg) |
| Feedback | Focus outline, native validation, status regions, named dialogs, operation-specific loaders and elapsed time. Respect reduced-motion preferences |
| Desktop | Conversation sidebar, chat and shared cart above 1110 px. The public page has a two-column hero |
| Tablet | Collapsible navigation and conversations, cart drawer, wider chat, two-column catalogue |
| Mobile | Single-column results, compact preferences, full-width conversation and a composer outside the scrolling feed. Dynamic viewport height and a safe-area inset protect the bottom controls |

Use visible labels, text descriptions of diet and availability, and explicit warning text for the second approval. Never use animation to imply fabricated progress. The user can navigate away from pending work. An interrupted turn can be checked in saved history. Keyboard focus belongs inside the active native dialog, which supports Escape. A real mobile keyboard and screen reader still need device-level verification.

## Representative imagery

The dataset provides no restaurant photography. In Phase 5C [Food and RestaurantImage](../frontend/src/ui.tsx) use a shared [registry](../frontend/src/imagery.ts) with separate local WebP collections for dishes and venues. See the [inventory](DISH_IMAGE_INVENTORY.md) and [source prompts](IMAGE_PROMPTS.md). Exact dish identities require the correct dietary class. Missing or failed assets show a neutral bowl. Venue photos are representative interiors and storefronts. No business branding or partnership is implied. Catalogue images load lazily beside text labels. The hero remains eager-loaded.

## Original Phase 5B assets

The built-in image generation tool produced a square hero and a single nine-panel editorial contact sheet. Sharp was used locally to export optimized WebP assets, without a runtime dependency. The final assets live under [frontend/public/food](../frontend/public/food/). The hero is `feast.webp`. In reading order the gallery contains `dosa.webp`, `curry.webp`, `noodles.webp`, `chaat.webp`, `salad.webp`, `dessert.webp`, `prawn.webp`, `idli.webp` and `rice.webp`.

<details><summary>Original generation prompts</summary>

```text
Create a square premium food magazine photograph as an original landing-page hero. Close, directly overhead view of an extraordinary Indian biryani feast on a pale apricot-peach matte tabletop with warm directional daylight and soft shadows. At center a single very large round ivory handmade ceramic bowl full of textured long-grain saffron-orange and white rice, reddish chargrilled paneer cubes, crispy deep brown fried onion strands, a few fresh bright green mint sprigs, thin rings of red onion, a glossy lime wedge. Very appetizing. Main bowl occupies 80% of total image width, stays in frame. Peripheral accents only: small white cucumber raita bowl partially cropped at upper right, a crumpled terracotta linen napkin under bowl entering from lower left and a few fresh coriander leaves scattered. Crisp real photographic details and vivid food colors, sunny hard-edged shadows, styled like a modern Indian restaurant cookbook. No words, no graphics, no hands, no cutlery, no packaging, no logos, no borders.
```

```text
Generate a single square editorial photo contact sheet for a food website, a precisely regular 3 by 3 grid of NINE DIFFERENT photos, 3 columns and 3 rows of equal size squares edge to edge without borders or gutters, no type, no typography, no graphics. Each square is its own stunning warm-daylight, vibrant, lifelike food photograph of a distinct Indian dish, art directed from a high angle with close-up textures, on different pastel, rustic or warmly lit simple backgrounds. Focus on food at the center of each shot, matching a premium restaurant editorial. Top row left to right: 1. Long golden crispy rolled South Indian masala dosa on green banana leaf with chutneys, 2. Indian butter paneer masala orange curry garnished with cream and a piece of naan in a small copper bowl, 3. Stir-fried colorful Hakka noodles with vegetables in a bowl. Middle row: 4. Platter of pani puri chaat with colorful chutneys, 5. Fresh grain salad bowl with cucumber, tomato, lettuce and chickpeas, 6. Shiny round gulab jamuns in syrup garnished pistachio. Bottom row: 7. Spicy grilled prawns on a black plate with lime and coriander, 8. White fluffy idli and coconut chutney with sambar, 9. golden Indian vegetable rice pilaf with green peas in an ivory bowl. Grid goes all the way to image edges.
```

</details>

See [browser screenshots](BROWSER_TEST_REPORT.md) for the actual renders.
