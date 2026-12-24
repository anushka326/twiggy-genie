import { test, expect, type Page } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { mkdir } from 'node:fs/promises'

const folder =
  process.env.TWIGGY_CAPTURE === '1' ? '../docs/screenshots/phase-5c' : '.screens/catalogue'
async function ready(p: Page, name?: string) {
  await p.evaluate(async () => {
    await document.fonts.ready
    await Promise.all(
      [...document.images]
        .filter(
          (i) =>
            i.getBoundingClientRect().top < innerHeight && i.getBoundingClientRect().bottom > 0,
        )
        .map((i) => i.decode()),
    )
  })
  expect(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy()
  if (name) await p.screenshot({ path: folder + '/' + name + '.png', animations: 'disabled' })
}

test('Pune delivery pin, nearest ordering, representative images and live Genie', async ({
  page: p,
}) => {
  test.skip(
    process.env.TWIGGY_SIMULATE !== '1',
    'Creates a development member and asks Genie for one recommendation',
  )
  await mkdir(folder, { recursive: true })
  const errors: string[] = []
  p.on('pageerror', (error) => errors.push(error.name))
  const button = (name: string) => p.getByRole('button', { name, exact: true })
  const widths = [360, 768, 1024, 1280, 1440, 1920]
  const viewport = async (width: number) =>
    p.setViewportSize({ width, height: width === 360 ? 800 : 1000 })
  await p.goto('/signup')
  await p.getByLabel('Email address').fill('twiggy-catalogue-' + randomUUID() + '@example.org')
  await p.locator('input[type=password]').fill(randomUUID())
  await button('Continue').click()
  await p.getByLabel('City').selectOption('Pune')
  await p.getByLabel('Default budget').fill('3500')
  await p.getByLabel('Delivery address').fill('Simulation address, Pune')
  await p.getByLabel('Latitude').fill('18.5204')
  await p.getByLabel('Longitude').fill('73.8567')
  await p.getByLabel('Diet').selectOption('nonveg')
  await button('Create account').click()
  await expect(p.locator('.greeting')).toBeVisible()
  await p.goto('/discover')
  await expect(p.locator('.restaurant')).toHaveCount(12)
  await p.getByLabel('Sort').selectOption('distance')
  await expect(p).toHaveURL(/sort=distance/)
  await expect(p.locator('.restaurant')).toHaveCount(12)
  async function responsive(kind: string) {
    for (const width of widths) {
      await viewport(width)
      const grid = p.locator('.cards').first()
      const n = await grid.evaluate(
        (g) => getComputedStyle(g).gridTemplateColumns.split(' ').length,
      )
      expect(n).toBe(width === 360 ? 1 : width === 768 ? 2 : width < 1320 ? 3 : 4)
      console.log(kind, width, n, await grid.evaluate((g) => g.clientWidth))
      await ready(p, width === 360 ? 'mobile-' + kind : width === 1440 ? kind : undefined)
    }
  }
  await responsive('discover')
  await viewport(1440)
  await p
    .locator('.restaurant')
    .first()
    .screenshot({ path: folder + '/restaurant-card.png' })
  await p.getByLabel('Search restaurants or dishes').fill('Green Cafe 77')
  await expect(p.locator('.restaurant')).toHaveCount(1)
  const cafe = p.locator('.restaurant').first()
  const cover = await cafe.locator('img').getAttribute('src')
  expect(cover).toMatch(/^\/food\/restaurants\//)
  await expect(cafe).toContainText('5.7 km away')
  await cafe.click()
  await expect(p).toHaveURL(/restaurant\/R077/)
  await expect(p.locator('.venue-header img')).toHaveAttribute('src', cover!)
  await expect(p.locator('.dish')).toHaveCount(25)
  await responsive('menu')
  await viewport(1440)
  for (const [id, slug] of [
    ['D1901', 'vada-pav'],
    ['D1902', 'chicken-kathi-roll'],
    ['D1903', 'bhel-puri'],
    ['D1905', 'dabeli'],
  ]) {
    const dish = p.locator('.dish').filter({ hasText: id })
    await expect(dish.locator('img')).toHaveAttribute('src', '/food/dishes/' + slug + '.webp')
    await dish.locator('img').evaluate((i) => (i as HTMLImageElement).decode())
    await dish.screenshot({ path: folder + '/' + slug + '.png' })
  }
  await p
    .locator('.dish')
    .first()
    .getByRole('button', { name: 'Add Vada Pav', exact: true })
    .click()
  await button('Cart · 1').click()
  await expect(p.locator('dialog .thumb')).toHaveAttribute('src', '/food/dishes/vada-pav.webp')
  await expect(p.locator('dialog .total')).toContainText('₹143')
  await ready(p, 'cart')
  console.log('Verified cart contents and four distinct dishes')
  await button('Clear cart').click()
  await button('Remove all items').click()
  await expect(p.getByText('Your cart is empty')).toBeVisible()
  await p.keyboard.press('Escape')
  await p.goto('/profile')
  await p.getByLabel('Latitude').fill('18.51363')
  await p.getByLabel('Longitude').fill('73.91021')
  await button('Save preferences').click()
  await expect(p.getByText('Preferences saved')).toBeVisible()
  await p.getByRole('link', { name: 'Discover', exact: true }).first().click()
  await p.getByLabel('Sort').selectOption('distance')
  await expect(p.locator('.restaurant').first()).toContainText('Green Cafe 77')
  await expect(p.locator('.restaurant').first()).toContainText('0 m away')
  console.log('Verified the updated delivery pin')
  await p.goto('/chat')
  await button('New conversation').click()
  await expect(p).toHaveURL(/\/chat\/.+/)
  await expect(p.getByLabel('Message Genie')).toBeEnabled()
  await p.getByLabel('Message Genie').fill('Find Vada Pav at Green Cafe 77 under ₹300')
  const stream = p.waitForResponse(
    (r) => r.request().method() === 'POST' && r.url().endsWith('/stream'),
    { timeout: 90000 },
  )
  await button('Send message').click()
  console.log('Requested a live recommendation')
  expect((await stream).status()).toBe(200)
  await expect(p.locator('.progress')).toHaveCount(0, { timeout: 120000 })
  const suggestion = p.locator('.recommend').first()
  await expect(suggestion).toContainText('Vada Pav')
  await expect(suggestion).toContainText('0 m away')
  await expect(suggestion.locator('img.food')).toHaveAttribute('src', '/food/dishes/vada-pav.webp')
  await expect(suggestion.locator('img.cover')).toHaveAttribute('src', cover!)
  await suggestion.scrollIntoViewIfNeeded()
  await ready(p, 'genie')
  console.log('Verified live restaurant and dish images, distance and cart')
  expect(errors).toEqual([])
  await button('Log out').click()
})
