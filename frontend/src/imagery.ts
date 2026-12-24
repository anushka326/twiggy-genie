import type { DietInfo } from './types'

type Kind = DietInfo['veg_type']
export const neutral = '/genie.svg'

// Built-in ImageGen. See docs/IMAGE_PROMPTS.md for tile order and provenance.
// Only catalogue portion suffixes share the main photo. Keep recipe qualifiers.
const dishes: Record<string, readonly [string, Kind]> = {
  'vada pav': ['vada-pav', 'veg'],
  'chicken kathi roll': ['chicken-kathi-roll', 'nonveg'],
  'bhel puri': ['bhel-puri', 'veg'],
  dabeli: ['dabeli', 'veg'],
  'pani puri': ['pani-puri', 'veg'],
  'pav bhaji': ['pav-bhaji', 'veg'],
  'chole bhature': ['chole-bhature', 'veg'],
  'peanut chikki': ['peanut-chikki', 'veg'],
  'idli sambar': ['idli-sambar', 'veg'],
  'medu vada': ['medu-vada', 'veg'],
  'masala dosa': ['masala-dosa', 'veg'],
  'mysore masala dosa': ['mysore-masala-dosa', 'veg'],
  'rava upma': ['rava-upma', 'veg'],
  'lemon rice': ['lemon-rice', 'veg'],
  'aloo paratha': ['aloo-paratha', 'veg'],
  'paneer kathi roll': ['paneer-kathi-roll', 'veg'],
  'veg hakka noodles': ['veg-hakka-noodles', 'veg'],
  'egg fried rice': ['egg-fried-rice', 'egg'],
  'schezwan fried rice': ['schezwan-fried-rice', 'veg'],
  'veg manchurian': ['veg-manchurian', 'veg'],
  'chilli paneer': ['chilli-paneer', 'veg'],
  'kung pao chicken': ['kung-pao-chicken', 'nonveg'],
  'grilled chicken bowl': ['grilled-chicken-bowl', 'nonveg'],
  'paneer tikka salad': ['paneer-tikka-salad', 'veg'],
  'quinoa salad': ['quinoa-salad', 'veg'],
  'sprouts chaat': ['sprouts-chaat', 'veg'],
  'millet khichdi': ['millet-khichdi', 'veg'],
  'veg thali (coastal)': ['veg-thali', 'veg'],
  'dal makhani': ['dal-makhani', 'veg'],
  'jeera rice': ['jeera-rice', 'veg'],
  'kadai paneer': ['kadai-paneer', 'veg'],
  'paneer butter masala': ['paneer-butter-masala', 'veg'],
  'hyderabadi chicken biryani': ['hyderabadi-chicken-biryani', 'nonveg'],
  'mutton biryani': ['mutton-biryani', 'nonveg'],
  'egg biryani': ['egg-biryani', 'egg'],
  'veg dum biryani': ['veg-dum-biryani', 'veg'],
  'paneer biryani': ['paneer-biryani', 'veg'],
  'chettinad chicken': ['chettinad-chicken', 'nonveg'],
  'butter chicken': ['butter-chicken', 'nonveg'],
  'rogan josh': ['rogan-josh', 'nonveg'],
  'crab masala': ['crab-masala', 'nonveg'],
  'fish fry': ['fish-fry', 'nonveg'],
  'prawn curry': ['prawn-curry', 'nonveg'],
  'gulab jamun': ['gulab-jamun', 'veg'],
  'fruit custard': ['fruit-custard', 'veg'],
  rasmalai: ['rasmalai', 'veg'],
  'chocolate brownie': ['chocolate-brownie', 'egg'],
}

const covers: Record<string, readonly [string, string]> = {
  'South Indian': ['south-indian-cafe', 'south-indian-hall'],
  Chinese: ['chinese-lanterns', 'chinese-bamboo'],
  'Street Food': ['street-food-counter', 'street-food-stall'],
  Healthy: ['healthy-atrium', 'healthy-cafe'],
  'North Indian': ['north-indian-hall', 'north-indian-courtyard'],
  Seafood: ['seafood-veranda', 'seafood-cafe'],
  Biryani: ['biryani-counter', 'biryani-hall'],
  Desserts: ['desserts-mithai', 'desserts-cafe'],
}

export function dishIdentity(name: string) {
  const key = name
    .trim()
    .toLowerCase()
    .replace(/\s+/g, ' ')
    .replace(
      / (?:\((?:regular|large|small|family pack|combo|special|serves? \d+|\d+ servings?)\)|regular|large|small|family pack|combo|serves? \d+|\d+ servings?)$/,
      '',
    )
  return key === 'idli' ? 'idli sambar' : key
}

export function dishPhoto(name: string, kind: Kind) {
  const key = dishIdentity(name)
  if (!Object.hasOwn(dishes, key)) return neutral
  const [slug, diet] = dishes[key]
  return diet === kind ? '/food/dishes/' + slug + '.webp' : neutral
}

export function restaurantPhoto(id: string, cuisine: string) {
  if (!/^R\d{3}$/.test(id) || !Object.hasOwn(covers, cuisine)) return neutral
  // Cuisine frequently repeats every eight IDs. Rotate within each block.
  const n = Number(id.slice(1))
  const index = (Math.floor(n / 8) + n) % 2
  return '/food/restaurants/' + covers[cuisine][index] + '.webp'
}

export function distanceLabel(km?: number | null) {
  if (km == null || !Number.isFinite(km) || km < 0)
    return 'Check your delivery coordinates in Preferences'
  return km < 1 ? Math.round(km * 1000) + ' m away' : km.toFixed(1) + ' km away'
}
