import { expect, test } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { mkdir } from 'node:fs/promises'

const folder = process.env.TWIGGY_CAPTURE === '1' ? '../docs/screenshots/location' : '.screens/location-check'
const pins = [
  ['Shivajinagar', 18.5308, 73.8475, 'R035', '79 m away', 11, 'D0851'],
  ['Kothrud', 18.5074, 73.8077, 'R083', '1.6 km away', 15, 'D2057'],
  ['Hinjawadi', 18.5913, 73.7389, 'R047', '8.5 km away', 36, 'D1152'],
  ['Pimpri', 18.6298, 73.7997, 'R053', '6.7 km away', 36, 'D1311'],
  ['Viman Nagar', 18.5679, 73.9143, 'R113', '4.3 km away', 23, 'D2810'],
  ['Hadapsar', 18.5089, 73.9260, 'R101', '1.6 km away', 17, 'D2508'],
] as const

test('Browser denies location and still accepts a manual delivery pin', async ({ page, context }) => {
  await page.goto('/signup')
  await context.grantPermissions([], { origin: new URL(page.url()).origin })
  await page.getByLabel('Email address').fill(randomUUID() + '@example.org')
  await page.locator('input[type=password]').fill(randomUUID())
  await page.getByRole('button', { name: 'Continue', exact: true }).click()
  await page.getByRole('button', { name: 'Use my current location' }).click()
  await expect(page.locator('.delivery-pin')).toContainText('permission denied', { timeout: 10000 })
  await page.getByLabel('Latitude').fill('18.5308')
  await page.getByLabel('Longitude').fill('73.8475')
  await expect(page.getByLabel('Latitude')).toHaveValue('18.5308')
})

test('Emulated Pune pins, live MCP refresh and simulated checkout stay on the app origins',
  async ({ page, context }) => {
    test.skip(process.env.TWIGGY_SIMULATE !== '1', 'Uses a disposable synthetic member and order')
    test.setTimeout(180000)
    await mkdir(folder, { recursive: true })
    const api = 'http://127.0.0.1:' + Number(process.env.TWIGGY_API_PORT || 8000)
    const site = 'http://localhost:' + Number(process.env.TWIGGY_WEB_PORT || 5173)
    let unexpected = 0, saves = 0, placements = 0, leaked = false
    page.on('request', (request) => {
      const url = new URL(request.url())
      if (!['data:', 'blob:'].includes(url.protocol) && ![api, site].includes(url.origin)) unexpected++
      if (url.pathname === '/api/profile' && request.method() === 'PUT') saves++
      if (url.pathname === '/api/orders' && request.method() === 'POST') placements++
      if (pins.some(([, lat, lng]) => url.href.includes(String(lat)) || url.href.includes(String(lng)))) leaked = true
    })
    page.on('console', (entry) => {
      if (pins.some(([, lat, lng]) => entry.text().includes(String(lat)) || entry.text().includes(String(lng)))) leaked = true
    })
    const button = (name: string) => page.getByRole('button', { name, exact: true })
    const link = (name: string) => page.getByRole('link', { name, exact: true }).first()
    const shot = async (name: string, selector?: string) => {
      await page.evaluate(async () => {
        await document.fonts.ready
        await Promise.all([...document.images].filter((i) => i.getBoundingClientRect().top < innerHeight)
          .map((i) => i.decode().catch(() => {})))
      })
      await page.waitForTimeout(300)
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true)
      const opts = { path: folder + '/' + name + '.png', animations: 'disabled' as const,
        mask: [page.locator('.tracking > small').first()], maskColor: '#efece8' }
      if (selector) await page.locator(selector).first().screenshot(opts)
      else await page.screenshot(opts)
    }
    await context.grantPermissions(['geolocation'], { origin: site })
    await page.goto('/signup')
    await page.getByLabel('Email address').fill(randomUUID() + '@example.org')
    await page.locator('input[type=password]').fill(randomUUID())
    await button('Continue').click()
    await page.getByLabel('City').selectOption('Pune')
    await page.getByLabel('Default budget').fill('500')
    await page.getByLabel('Delivery address').fill('Synthetic test, Pune')
    await page.getByLabel('Diet').selectOption('veg')
    await button('Peanut').or(button('peanut')).first().click()
    await page.getByLabel('Latitude').fill('18.5204')
    await page.getByLabel('Longitude').fill('73.8567')
    await button('Create account').click()
    await expect(page.locator('.greeting')).toBeVisible()
    let chat = ''
    for (const [index, [name, latitude, longitude, id, distance, eta, dish]] of pins.entries()) {
      await link('Preferences').click()
      await expect(page.locator('.delivery-pin')).toBeVisible()
      await context.setGeolocation({ latitude, longitude, accuracy: 24 })
      const old = await page.getByLabel('Latitude').inputValue()
      await page.getByLabel('Delivery address').fill(name + ' test, Pune')
      await button('Use my current location').click()
      await expect(page.locator('.pin-review')).toContainText('24 m')
      await expect(page.locator('.pin-review')).toContainText('Near the Pune catalogue')
      await expect(page.getByLabel('Latitude')).toHaveValue(old)
      await expect(button('Save preferences')).toBeDisabled()
      if (!index) await shot('review', '.delivery-pin')
      await button('Use these coordinates').click()
      expect(Number(await page.getByLabel('Latitude').inputValue())).toBe(latitude)
      expect(Number(await page.getByLabel('Longitude').inputValue())).toBe(longitude)
      expect(saves).toBe(index)
      await button('Save preferences').click()
      await link('See nearest restaurants').click()
      await expect(page.getByLabel('Sort')).toHaveValue('distance')
      const card = page.locator('.restaurant').first()
      await expect(card).toHaveAttribute('href', new RegExp('/restaurant/' + id))
      await expect(card).toContainText(distance)
      await expect(card).toContainText('From ' + eta + ' min')
      if (!index) await shot('discover')
      await card.click()
      await expect(page.locator('.venue-header')).toContainText(distance)
      await expect(page.locator('.venue-header')).toContainText('From ' + eta + ' min')
      if (!index) await shot('menu')
      if (chat) {
        await page.goto(chat)
        await expect(page.locator('.recommend').first().getByRole('button')).toBeDisabled()
        await button('Refresh nearby suggestions').click()
      } else {
        await link('Genie').click()
        await button('Show nearby restaurants.').click()
      }
      const answer = page.locator('.exchange').nth(index)
      await expect(answer.locator('.recommend').first()).toContainText(dish, { timeout: 15000 })
      await expect(answer.locator('.recommend').first()).toContainText(distance)
      await expect(answer.locator('summary')).toContainText('search_restaurants')
      await expect(page.locator('.progress')).toHaveCount(0)
      chat = page.url()
      if (index === 1) await shot('genie', '.exchange:nth-last-of-type(1) .recommend')
    }
    expect(saves).toBe(6)
    await link('Preferences').click()
    await context.setGeolocation({ latitude: 0, longitude: 0, accuracy: 2500 })
    await button('Use my current location').click()
    await expect(page.locator('.pin-review')).toContainText('imprecise')
    await expect(page.locator('.pin-review')).toContainText('Outside')
    await page.setViewportSize({ width: 360, height: 820 })
    await shot('outside-mobile', '.delivery-pin')
    await button('Discard reading').click()
    expect(Number(await page.getByLabel('Latitude').inputValue())).toBe(18.5089)
    await page.setViewportSize({ width: 1440, height: 930 })
    await page.goto('/restaurant/R035')
    const item = page.locator('.dish').filter({ hasText: 'D0851' })
    await item.getByRole('button', { name: /Add Veg Hakka/ }).click()
    await expect(button('Cart · 1')).toBeVisible()
    await link('Genie').click()
    await button('Review order').click()
    await expect(button('Confirm order')).toBeEnabled()
    await expect(page.locator('.quote')).toContainText('Demo payment — no real money will be deducted.')
    await shot('checkout', '.quote')
    expect(placements).toBe(0)
    await button('Confirm order').click()
    await expect(page.locator('.tracking')).toContainText('Tracking is simulated')
    await shot('tracking', '.tracking')
    await button('Cancel order').click()
    await button('Yes, cancel order').click()
    await expect(page.locator('.tracking .pill')).toHaveText('Cancelled')
    expect(unexpected).toBe(0)
    expect(leaked).toBe(false)
    expect(saves).toBe(6)
  })
