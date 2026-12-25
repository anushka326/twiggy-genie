import { expect, test, type Page } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { mkdir } from 'node:fs/promises'

const api = 'http://127.0.0.1:' + Number(process.env.TWIGGY_API_PORT || 8000)
const folder = process.env.TWIGGY_CAPTURE === '1' ? '../docs/screenshots/phase-6b' : '.screens/bonus'

async function capture(page: Page, name: string, section?: string) {
  await mkdir(folder, { recursive: true })
  await page.evaluate(async () => { await document.fonts.ready })
  await page.waitForTimeout(350)
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true)
  const options = { path: folder + '/' + name + '.png', animations: 'disabled' as const }
  if (section) await page.locator(section).screenshot(options)
  else await page.screenshot(options)
}

test('Member memory, new session, repeat preview, Hinglish edits and explicit speech submission', async ({
  page, request,
}) => {
  test.skip(process.env.TWIGGY_SIMULATE !== '1', 'Creates an isolated synthetic order')
  test.setTimeout(180000)
  const email = 'check-' + randomUUID() + '@example.org'
  const password = randomUUID()
  const user = await request.post(api + '/api/auth/signup', {
    data: {
      email, password,
      profile: {
        city: 'Bengaluru', lat: 12.9716, lng: 77.5946, address: 'Simulation only',
        diet: 'veg', allergens: ['peanut'], budget: 3000,
      },
    },
  })
  expect(user.ok()).toBeTruthy()
  const headers = { Authorization: 'Bearer ' + (await user.json()).access_token }
  const orders = async () => (await (await request.get(api + '/api/orders', { headers })).json()).orders.length
  const button = (name: string) => page.getByRole('button', { name, exact: true })
  const draft = page.getByLabel('Message Genie')
  const bubbles = page.locator('.exchange .bubble')
  const login = async () => {
    await page.goto('/login')
    await page.getByLabel('Email address').fill(email)
    await page.locator('input[type=password]').fill(password)
    await button('Log in').click()
    await page.getByRole('link', { name: 'Genie', exact: true }).first().click()
    await expect(page.locator('.greeting')).toBeVisible()
  }
  const start = async () => {
    await button('New conversation').click()
    await expect(page).toHaveURL(/\/chat\/.+/)
    await expect(page.locator('.greeting')).toBeVisible()
  }
  const turn = async (message: string, match: RegExp) => {
    const n = await bubbles.count()
    await draft.fill(message)
    await button('Send message').click()
    await expect(bubbles.nth(n)).toContainText(match, { timeout: 18000 })
    await expect(page.locator('.progress')).toHaveCount(0)
  }
  await login()
  await turn('Order my usual.', /no non-cancelled orders/)
  await turn('I prefer South Indian food.', /saved your preference/)
  await turn('Remember that I like spicy food.', /spicy/)
  const added = await request.post(api + '/api/cart/items', {
    headers, data: { dish_id: 'D0001', quantity: 1 },
  })
  expect((await added.json()).cart.total).toBe(343)
  const quote = await request.post(api + '/api/orders/preview', { headers, data: {} })
  const placed = await request.post(api + '/api/orders', {
    headers, data: { confirmation_id: (await quote.json()).confirmation_id, approval: 'yes' },
  })
  expect(placed.ok()).toBeTruthy()
  expect(await orders()).toBe(1)
  await page.goto('/profile')
  const panel = page.locator('.genie-memory')
  await expect(panel).toContainText('D0001')
  await expect(page.getByLabel('Favourite cuisine')).toHaveValue('South Indian')
  await expect(page.getByLabel('Preferred spice')).toHaveValue('spicy')
  await capture(page, 'memory', '.genie-memory')
  await button('Log out').click()
  await expect(page).toHaveURL(/login/)
  await login()
  await start()
  await expect(button('Show my usual')).toBeVisible()
  for (const width of [360, 768, 1280, 1440, 1920]) {
    await page.setViewportSize({ width, height: width === 360 ? 800 : 930 })
    await expect(draft).toBeInViewport()
    await expect(page.getByLabel('Speech language')).toBeInViewport()
    await capture(page, 'workspace-' + width)
  }
  await page.setViewportSize({ width: 1440, height: 930 })
  await turn('Order my usual.', /Mysore Masala Dosa/)
  await expect(button('Confirm order')).toBeEnabled()
  await page.reload()
  await expect(button('Confirm order')).toBeEnabled()
  await expect(page.locator('.rail')).toContainText('343')
  expect(await orders()).toBe(1)
  await capture(page, 'usual')
  await start()
  await turn('Cart mein kya hai?', /343/)
  await turn('Ek aur add karo.', /Cart update/)
  await turn('Quantity teen kar do.', /Cart update/)
  await expect(page.locator('.rail .stepper strong')).toHaveText('3')
  await capture(page, 'hinglish')
  await start()
  await turn('Kuch spicy South Indian dikhao.', /aapke filters/)
  await expect(page.locator('.recommend').first()).toBeVisible()
  await capture(page, 'recommendations')
  // From here on, only the recognition device is simulated. No audio is captured.
  await page.addInitScript(() => {
    Object.assign(window, {
      SpeechRecognition: class {
        lang = ''
        onresult?: (e: object) => void
        start() {}
        stop() {
          this.onresult?.({ results: [[{ transcript: this.lang === 'hi-IN' ? 'Cart mein' : 'cart' }]] })
        }
        abort() {}
      },
    })
  })
  await page.goto('/chat')
  await page.setViewportSize({ width: 360, height: 800 })
  await page.getByLabel('Speech language').selectOption('hi-IN')
  await button('Start voice input').click()
  await expect(button('Send message')).toBeDisabled()
  await expect(button('Cancel recording')).toBeInViewport()
  await button('Cancel recording').click()
  await expect(draft).toHaveValue('')
  await button('Start voice input').click()
  await button('Stop recording').click()
  await expect(draft).toHaveValue('Cart mein')
  await expect(bubbles).toHaveCount(0)
  await turn('Cart mein kya hai?', /Aapka cart/)
  expect(await orders()).toBe(1)
  await page.goto('/profile')
  await expect(panel).toContainText('D0001')
  await button('Clear memory').click()
  await button('Yes, clear memory').click()
  await expect(panel).toContainText('No learned dishes')
  await page.reload()
  await expect(page.getByLabel('Preferred spice')).toHaveValue('')
  await expect(panel).toContainText('No learned dishes')
  expect(await orders()).toBe(1)
})
