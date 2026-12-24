import { fireEvent, render, screen } from '@testing-library/react'
import { readFileSync, existsSync } from 'node:fs'
import { expect, it } from 'vitest'
import { dishIdentity, dishPhoto, distanceLabel, neutral, restaurantPhoto } from '../src/imagery'
import { Food, RestaurantImage } from '../src/ui'
import type { DietInfo, Restaurant } from '../src/types'

it('separates the reported street foods, recipes, and diets', () => {
  const cases = [
    ['Vada Pav', 'veg', 'vada-pav'],
    ['Chicken Kathi Roll', 'nonveg', 'chicken-kathi-roll'],
    ['Paneer Kathi Roll', 'veg', 'paneer-kathi-roll'],
    ['Dabeli', 'veg', 'dabeli'],
    ['Pani Puri', 'veg', 'pani-puri'],
    ['Bhel Puri', 'veg', 'bhel-puri'],
    ['Idli', 'veg', 'idli-sambar'],
    ['Mysore Masala Dosa', 'veg', 'mysore-masala-dosa'],
    ['Egg Fried Rice', 'egg', 'egg-fried-rice'],
    ['Veg Hakka Noodles', 'veg', 'veg-hakka-noodles'],
  ] as const
  for (const [name, kind, slug] of cases) {
    expect(dishPhoto(name, kind)).toBe('/food/dishes/' + slug + '.webp')
    expect(dishPhoto(name, kind === 'veg' ? 'nonveg' : 'veg')).toBe(neutral)
  }
})

it('normalizes sizes without losing a regional recipe or preparation', () => {
  for (const suffix of [
    'Regular',
    'Large',
    'Small',
    'Family Pack',
    'Combo',
    'Special',
    'Serves 2',
    '2 servings',
  ]) {
    expect(dishIdentity('  vAda   PAV (' + suffix + ')  ')).toBe('vada pav')
  }
  expect(dishIdentity('Veg Thali (Coastal) (Combo)')).toBe('veg thali (coastal)')
  for (const unknown of [
    'Fried Idli',
    'Steamed Vada Pav',
    'Meat Dosa',
    'constructor',
    '__proto__',
    'Chicken Kathi Roll Surprise',
  ])
    expect(dishPhoto(unknown, 'veg')).toBe(neutral)
})

it('uses a neutral image on network failure and recovers on a different dish', () => {
  const view = render(<Food item={{ name: 'Dabeli', veg_type: 'veg' }} />)
  fireEvent.error(screen.getByTitle('Representative dish image'))
  expect(view.container.querySelector('img')).toHaveAttribute('src', neutral)
  view.rerender(<Food item={{ name: 'Vada Pav', veg_type: 'veg' }} />)
  expect(view.container.querySelector('img')).toHaveAttribute('src', '/food/dishes/vada-pav.webp')
})

it('uses stable cover photos independent of the menu and fails closed for unknown cuisines', () => {
  expect(restaurantPhoto('R077', 'Street Food')).toBe(restaurantPhoto('R077', 'Street Food'))
  expect(restaurantPhoto('R077', 'Street Food')).not.toEqual(restaurantPhoto('R085', 'Street Food'))
  expect(restaurantPhoto('R077', 'Unknown')).toBe(neutral)
  const view = render(<RestaurantImage id="R077" cuisine="Street Food" />)
  fireEvent.error(view.container.querySelector('img')!)
  expect(view.container.querySelector('img')).toHaveAttribute('src', neutral)
})

it('formats server distances and gives an instruction for absent or invalid coordinates', () => {
  for (const value of [undefined, null, -1, NaN, Infinity])
    expect(distanceLabel(value)).toMatch(/Preferences/)
  expect(distanceLabel(0)).toBe('0 m away')
  expect(distanceLabel(0.85)).toBe('850 m away')
  expect(distanceLabel(2.42)).toBe('2.4 km away')
  expect(distanceLabel(1)).toBe('1.0 km away')
})

// A source checkout may omit private data. Run after the read-only fingerprint check.
const raw = '../data/raw/'
it.skipIf(!existsSync(raw + 'dishes.json'))(
  'audits all official dish identities, variants and covers',
  () => {
    const dishes: (DietInfo & { name: string })[] = JSON.parse(
      readFileSync(raw + 'dishes.json', 'utf8'),
    )
    const restaurants: Restaurant[] = JSON.parse(readFileSync(raw + 'restaurants.json', 'utf8'))
    expect(dishes).toHaveLength(3000)
    expect(restaurants).toHaveLength(120)
    expect(new Set(dishes.map((d) => d.name)).size).toBe(230)
    const photos = new Map<string, string>()
    const paths = new Set<string>()
    for (const dish of dishes) {
      const key = dishIdentity(dish.name)
      const path = dishPhoto(dish.name, dish.veg_type)
      const base = dish.name.replace(/ \((Regular|Large|Combo|Special)\)$/, '').toLowerCase()
      expect(key).toBe(base)
      const file = base.replace(' (coastal)', '').replaceAll(' ', '-')
      expect(path).toBe('/food/dishes/' + file + '.webp')
      expect(path).toBe(photos.get(key) || path)
      photos.set(key, path)
      paths.add(path)
    }
    expect(photos.size).toBe(46)
    expect(paths.size).toBe(46)
    for (const r of restaurants) {
      const path = restaurantPhoto(r.id, r.cuisine)
      expect(path).toMatch(/^\/food\/restaurants\//)
      expect(path).toContain('/' + r.cuisine.toLowerCase().replaceAll(' ', '-') + '-')
      paths.add(path)
    }
    expect(paths.size).toBe(62)
    for (const path of paths)
      expect(readFileSync('public' + path).toString('ascii', 8, 12)).toBe('WEBP')
  },
)
