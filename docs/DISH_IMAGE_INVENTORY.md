# Catalogue image inventory

The read-only inventory covers 3,000 rows and 230 unique names. Each of the 46 identities below appears with all five spellings. The base name occurs 696 times, followed by 609 Combo, 571 Large, 564 Regular and 560 Special rows. Variants append the parenthesized suffix to the full name. The catalogue includes 2,032 vegetarian, 193 egg and 775 non-vegetarian records. Preserve the regional qualifier in Veg Thali (Coastal).

The [registry](../frontend/src/imagery.ts) resolves each entry by exact normalized name and diet. The following table is also the asset manifest. All new files are generated with built-in ImageGen, cropped to local WebP, with no external licensing dependency. The final column identifies the [source sheet](IMAGE_PROMPTS.md) and tile numbered from 1 in reading order. These are visual examples of the named dish, with no guarantee of ingredients, sizes, regional presentation or extra combo items. The thali uses a compatible vegetarian platter. The [paneer roll](../frontend/public/food/dishes/paneer-kathi-roll.webp) from sheet 1 tile 16 is an extra supported example with zero official records. It must never represent a chicken roll.

The previous column names the original file stem under [food](../frontend/public/food/). The nine plausible matches below are a visual judgment after comparing the original photography against the old regex and cuisine defaults. They cover 580 rows. The other 37 identities (2420 rows) lack a suitable old mapping. All rows resolved to an old file, so missing files alone would have detected none of those mistakes. A plausible match such as plain dosa for Mysore is a broad family resemblance. The new mapping has 45 dedicated identities, one compatible platter and zero neutral defaults across the official set. All 184 suffixed names reuse their corresponding base image. The neutral icon handles unknown names, diet disagreement and failed loads.

| Normalized identity | Type | Rows | Previous file and review | New representative file | Sheet / tile |
| --- | --- | ---: | --- | --- | --- |
| Aloo Paratha | veg | 45 | curry · mismatch | [aloo-paratha.webp](../frontend/public/food/dishes/aloo-paratha.webp) | 1 / 15 |
| Bhel Puri | veg | 64 | chaat · mismatch | [bhel-puri.webp](../frontend/public/food/dishes/bhel-puri.webp) | 1 / 3 |
| Butter Chicken | nonveg | 44 | curry · mismatch | [butter-chicken.webp](../frontend/public/food/dishes/butter-chicken.webp) | 3 / 7 |
| Chettinad Chicken | nonveg | 62 | dosa · mismatch | [chettinad-chicken.webp](../frontend/public/food/dishes/chettinad-chicken.webp) | 3 / 6 |
| Chicken Kathi Roll | nonveg | 62 | chaat · mismatch | [chicken-kathi-roll.webp](../frontend/public/food/dishes/chicken-kathi-roll.webp) | 1 / 2 |
| Chilli Paneer | veg | 63 | curry · mismatch | [chilli-paneer.webp](../frontend/public/food/dishes/chilli-paneer.webp) | 2 / 5 |
| Chocolate Brownie | egg | 63 | dessert · mismatch | [chocolate-brownie.webp](../frontend/public/food/dishes/chocolate-brownie.webp) | 3 / 15 |
| Chole Bhature | veg | 47 | curry · mismatch | [chole-bhature.webp](../frontend/public/food/dishes/chole-bhature.webp) | 1 / 7 |
| Crab Masala | nonveg | 99 | curry · mismatch | [crab-masala.webp](../frontend/public/food/dishes/crab-masala.webp) | 3 / 9 |
| Dabeli | veg | 62 | chaat · mismatch | [dabeli.webp](../frontend/public/food/dishes/dabeli.webp) | 1 / 4 |
| Dal Makhani | veg | 49 | curry · mismatch | [dal-makhani.webp](../frontend/public/food/dishes/dal-makhani.webp) | 2 / 13 |
| Egg Biryani | egg | 69 | feast · mismatch | [egg-biryani.webp](../frontend/public/food/dishes/egg-biryani.webp) | 3 / 3 |
| Egg Fried Rice | egg | 61 | rice · mismatch | [egg-fried-rice.webp](../frontend/public/food/dishes/egg-fried-rice.webp) | 2 / 2 |
| Fish Fry | nonveg | 93 | prawn · mismatch | [fish-fry.webp](../frontend/public/food/dishes/fish-fry.webp) | 3 / 10 |
| Fruit Custard | veg | 63 | dessert · mismatch | [fruit-custard.webp](../frontend/public/food/dishes/fruit-custard.webp) | 3 / 13 |
| Grilled Chicken Bowl | nonveg | 78 | salad · mismatch | [grilled-chicken-bowl.webp](../frontend/public/food/dishes/grilled-chicken-bowl.webp) | 2 / 7 |
| Gulab Jamun | veg | 71 | dessert · compatible | [gulab-jamun.webp](../frontend/public/food/dishes/gulab-jamun.webp) | 3 / 12 |
| Hyderabadi Chicken Biryani | nonveg | 73 | feast · mismatch | [hyderabadi-chicken-biryani.webp](../frontend/public/food/dishes/hyderabadi-chicken-biryani.webp) | 3 / 1 |
| Idli Sambar | veg | 62 | idli · compatible | [idli-sambar.webp](../frontend/public/food/dishes/idli-sambar.webp) | 1 / 9 |
| Jeera Rice | veg | 50 | rice · mismatch | [jeera-rice.webp](../frontend/public/food/dishes/jeera-rice.webp) | 2 / 14 |
| Kadai Paneer | veg | 48 | curry · mismatch | [kadai-paneer.webp](../frontend/public/food/dishes/kadai-paneer.webp) | 2 / 15 |
| Kung Pao Chicken | nonveg | 61 | noodles · mismatch | [kung-pao-chicken.webp](../frontend/public/food/dishes/kung-pao-chicken.webp) | 2 / 6 |
| Lemon Rice | veg | 63 | rice · mismatch | [lemon-rice.webp](../frontend/public/food/dishes/lemon-rice.webp) | 1 / 14 |
| Masala Dosa | veg | 66 | dosa · compatible | [masala-dosa.webp](../frontend/public/food/dishes/masala-dosa.webp) | 1 / 11 |
| Medu Vada | veg | 63 | idli · mismatch | [medu-vada.webp](../frontend/public/food/dishes/medu-vada.webp) | 1 / 10 |
| Millet Khichdi | veg | 76 | rice · mismatch | [millet-khichdi.webp](../frontend/public/food/dishes/millet-khichdi.webp) | 2 / 11 |
| Mutton Biryani | nonveg | 68 | feast · mismatch | [mutton-biryani.webp](../frontend/public/food/dishes/mutton-biryani.webp) | 3 / 2 |
| Mysore Masala Dosa | veg | 67 | dosa · compatible | [mysore-masala-dosa.webp](../frontend/public/food/dishes/mysore-masala-dosa.webp) | 1 / 12 |
| Paneer Biryani | veg | 68 | feast · compatible | [paneer-biryani.webp](../frontend/public/food/dishes/paneer-biryani.webp) | 3 / 5 |
| Paneer Butter Masala | veg | 49 | curry · compatible | [paneer-butter-masala.webp](../frontend/public/food/dishes/paneer-butter-masala.webp) | 2 / 16 |
| Paneer Tikka Salad | veg | 74 | salad · mismatch | [paneer-tikka-salad.webp](../frontend/public/food/dishes/paneer-tikka-salad.webp) | 2 / 8 |
| Pani Puri | veg | 61 | chaat · compatible | [pani-puri.webp](../frontend/public/food/dishes/pani-puri.webp) | 1 / 5 |
| Pav Bhaji | veg | 64 | chaat · mismatch | [pav-bhaji.webp](../frontend/public/food/dishes/pav-bhaji.webp) | 1 / 6 |
| Peanut Chikki | veg | 60 | dessert · mismatch | [peanut-chikki.webp](../frontend/public/food/dishes/peanut-chikki.webp) | 1 / 8 |
| Prawn Curry | nonveg | 92 | prawn · mismatch | [prawn-curry.webp](../frontend/public/food/dishes/prawn-curry.webp) | 3 / 11 |
| Quinoa Salad | veg | 73 | salad · compatible | [quinoa-salad.webp](../frontend/public/food/dishes/quinoa-salad.webp) | 2 / 9 |
| Rasmalai | veg | 68 | dessert · mismatch | [rasmalai.webp](../frontend/public/food/dishes/rasmalai.webp) | 3 / 14 |
| Rava Upma | veg | 67 | idli · mismatch | [rava-upma.webp](../frontend/public/food/dishes/rava-upma.webp) | 1 / 13 |
| Rogan Josh | nonveg | 43 | curry · mismatch | [rogan-josh.webp](../frontend/public/food/dishes/rogan-josh.webp) | 3 / 8 |
| Schezwan Fried Rice | veg | 62 | rice · mismatch | [schezwan-fried-rice.webp](../frontend/public/food/dishes/schezwan-fried-rice.webp) | 2 / 3 |
| Sprouts Chaat | veg | 74 | chaat · mismatch | [sprouts-chaat.webp](../frontend/public/food/dishes/sprouts-chaat.webp) | 2 / 10 |
| Vada Pav | veg | 62 | idli · mismatch | [vada-pav.webp](../frontend/public/food/dishes/vada-pav.webp) | 1 / 1 |
| Veg Dum Biryani | veg | 72 | feast · mismatch | [veg-dum-biryani.webp](../frontend/public/food/dishes/veg-dum-biryani.webp) | 3 / 4 |
| Veg Hakka Noodles | veg | 63 | noodles · compatible | [veg-hakka-noodles.webp](../frontend/public/food/dishes/veg-hakka-noodles.webp) | 2 / 1 |
| Veg Manchurian | veg | 65 | noodles · mismatch | [veg-manchurian.webp](../frontend/public/food/dishes/veg-manchurian.webp) | 2 / 4 |
| Veg Thali (Coastal) | veg | 91 | prawn · mismatch | [veg-thali.webp](../frontend/public/food/dishes/veg-thali.webp) | 2 / 12 |

Run the [integrity check](../scripts/inspect_dataset.py) before the [automated mapping audit](../frontend/tests/imagery.test.tsx). The audit checks all official names, diet agreement, distinct paths and WebP signatures. The visual comparison is separate.
