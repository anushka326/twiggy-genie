import { expect, test, type Page } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { mkdir } from 'node:fs/promises'
import type { Frame } from '../../src/types'
const folder = process.env.TWIGGY_CAPTURE === '1' ? '../docs/screenshots/phase-5c' : '.screens/regression'
async function shot(p: Page, name: string, fullPage = false) {
  await p.evaluate(async () => {
    await document.fonts.ready
    await Promise.all(
      [...document.images]
        .filter((i) => i.getBoundingClientRect().top < innerHeight)
        .map((i) => i.decode().catch(() => {})),
    )
  })
  await p.waitForTimeout(350)
  expect(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true)
  await p.screenshot({
    path: folder + '/' + name + '.png',
    fullPage,
    animations: 'disabled',
    mask: [
      p
        .locator('.tracking > small,.orders > a.panel > small,.assistant .bubble')
        .filter({ hasText: /[a-f0-9]{8}-[a-f0-9]{4}/i }),
    ],
    maskColor: '#ede9e3',
  })
  console.log('Verified screen', name)
}
test('Live development member, actual MCP and scripted simulated approvals', async ({ page: p }) => {
  test.skip(process.env.TWIGGY_SIMULATE !== '1', 'Opt in to simulated orders and live provider usage')
  await mkdir(folder, { recursive: true })
  // Chromium can discard EventStream bodies before DevTools reads them. Observe
  // a clone in the browser without stubbing, delaying or modifying any response.
  await p.addInitScript(() => {
    const original = window.fetch.bind(window)
    window.fetch = async (...args) => {
      const response = await original(...args)
      if (args[1]?.method === 'POST' && response.url.endsWith('/stream')) {
        Object.assign(window, { lastTurn: response.clone().text() })
      }
      return response
    }
  })
  const pageErrors: string[] = []
  p.on('pageerror', (err) => pageErrors.push(err.name))
  const button = (name: string) => p.getByRole('button', { name, exact: true })
  const link = (name: string) => p.getByRole('link', { name, exact: true }).first()
  const view = p.locator('.messages')
  const last = view.locator('.exchange').last()
  const composer = p.getByRole('textbox', { name: 'Message Genie' })
  const email = 'twiggy-' + randomUUID() + '@example.org',
    password = randomUUID()
  async function turn(action: string | (() => Promise<void>), expected: string) {
    const start = Date.now()
    const res = p.waitForResponse(
      (r) => r.url().endsWith('/stream') && r.request().method() === 'POST',
      { timeout: 80000 },
    )
    if (typeof action === 'string') {
      await composer.fill(action)
      await button('Send message').click()
    } else await action()
    const response = await res
    expect(response.status()).toBe(200)
    await response.finished()
    const raw = await p.evaluate(() => (window as Window & { lastTurn?: Promise<string> }).lastTurn)
    if (!raw) throw new Error('No SSE response observed')
    const events: Frame[] = raw
      .split('\n')
      .filter((l) => l.startsWith('data: '))
      .map((l) => JSON.parse(l.slice(6)))
    expect(events[0].type).toBe('message_started')
    expect(events.at(-1)?.type).toBe('done')
    const outcome = events.at(-1)?.data as { outcome: string }
    const stats = events.find((e) => e.type === 'metrics')!.data
    console.log(
      'Live turn',
      outcome.outcome,
      Date.now() - start,
      'ms',
      events
        .filter((e) => e.type === 'tool_started')
        .map((e) => e.data.tool)
        .join(','),
      'Groq',
      stats.llm_requests,
      stats.input_tokens,
      stats.output_tokens,
    )
    expect(outcome.outcome).toBe(expected)
    await expect(p.locator('.progress')).toHaveCount(0)
    await expect(last.locator('.bubble')).toBeVisible()
    return events
  }
  await p.goto('/')
  await expect(link('Start ordering')).toBeVisible()
  await shot(p, '01-landing', true)
  const perf = await p.evaluate(() => ({
    navMs: Math.round(performance.getEntriesByType('navigation')[0].duration),
    paint: performance.getEntriesByName('first-contentful-paint')[0]?.startTime,
  }))
  console.log('Development page', perf)
  await link('MCP integration').click()
  await expect(p.locator('.developer')).toBeVisible()
  await shot(p, '14-hub', true)
  await link('Get started').click()
  await expect(button('Continue')).toBeVisible()
  await shot(p, '02-signup')
  await p.getByLabel('Email address').fill(email)
  await p.locator('input[type=password]').fill(password)
  await button('Continue').click()
  await p.getByLabel('City').selectOption('Bengaluru')
  await p.getByLabel('Default budget').fill('3500')
  await p.getByLabel('Delivery address').fill('Simulation address, Bengaluru')
  await p.getByLabel('Latitude').fill('12.9716')
  await p.getByLabel('Longitude').fill('77.5946')
  await p.getByLabel('Diet').selectOption('veg')
  await button('Peanut').or(button('peanut')).first().click()
  await button('Egg').or(button('egg')).first().click()
  await shot(p, '03-onboarding', true)
  await button('Create account').click()
  await expect(p.locator('.greeting')).toBeVisible()
  await expect(p.locator('.budget')).toBeVisible()
  await shot(p, '04-genie')
  for (const width of [360, 768, 1280, 1440]) {
    await p.setViewportSize({ width, height: width < 500 ? 800 : 930 })
    await expect(composer).toBeInViewport()
    await shot(p, width === 360 ? '15-mobile' : 'genie-' + width)
  }
  await link('Discover').click()
  await expect(p.locator('.restaurant').first()).toBeVisible()
  await shot(p, '07-discover')
  await p.getByLabel('Search restaurants or dishes').fill('Chaat Hub 1')
  await p.locator('.restaurant').filter({ hasText: 'Chaat Hub 1' }).first().click()
  await expect(p.getByLabel('Search menu')).toHaveValue('')
  await expect(p.locator('.dish').first()).toBeVisible()
  await shot(p, '08-menu')
  await link('Genie').click()
  await expect(composer).toBeVisible()
  const rec = await turn(
    'Find a vegetarian dosa under ₹800 within 45 minutes at Chaat Hub 1',
    'recommended',
  )
  expect(
    rec.some((e) => e.type === 'tool_completed' && e.data.tool === 'search_restaurants'),
  ).toBeTruthy()
  await expect(last.locator('.recommend')).toContainText(/dosa/i)
  await shot(p, '06-recommendation')
  await last.locator('summary').click()
  await shot(p, '05-conversation')
  await turn(() => last.locator('.recommend button').first().click(), 'cart_updated')
  await turn('Make it two', 'cart_updated')
  await expect(p.locator('.rail .stepper strong')).toHaveText('2')
  await shot(p, '09-cart')
  await turn('Chicken please', 'DIET_CONFLICT')
  await turn('Egg fried rice please', 'ALLERGEN_CONFLICT')
  const api = 'http://127.0.0.1:' + Number(process.env.TWIGGY_API_PORT || 8000)
  const denials = await p.evaluate(async (origin) => {
    const errors: string[] = []
    for (const dish_id of ['D0002', 'D0010']) {
      const res = await fetch(origin + '/api/cart/items', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: 'Bearer ' + sessionStorage.getItem('twiggy.member'),
        },
        body: JSON.stringify({ dish_id }),
      })
      errors.push((await res.json()).error?.code)
    }
    return errors
  }, api)
  expect(denials).toEqual(['DIET_CONFLICT', 'ALLERGEN_CONFLICT'])
  const increase = p.locator('.rail').getByRole('button', { name: /Increase/ })
  const denied = p.waitForResponse(
    (r) => r.url().endsWith('/api/cart/items') && r.request().method() === 'POST',
  )
  await increase.click()
  expect((await (await denied).json()).error.code).toBe('BUDGET_EXCEEDED')
  await expect(p.locator('.toast')).toContainText(/budget/)
  await expect(p.locator('.rail .stepper strong')).toHaveText('2')
  await turn(() => button('Review order').click(), 'awaiting_approval')
  await expect(button('Confirm order')).toBeVisible()
  await p.reload()
  await expect(button('Confirm order')).toBeEnabled()
  await shot(p, '10-preview')
  const before = await p.evaluate(async (origin) => {
    const response = await fetch(origin + '/api/orders', {
      headers: { Authorization: 'Bearer ' + sessionStorage.getItem('twiggy.member') },
    })
    return (await response.json()).orders.length
  }, api)
  expect(before).toBe(0)
  const placed = await turn('Yes, confirm this order', 'placed')
  expect(placed.some((e) => e.type === 'order_placed')).toBeTruthy()
  await link('Track order').click()
  await expect(p.locator('.tracking')).toBeVisible()
  await expect(p.locator('.timeline .reached').nth(1)).toBeVisible({ timeout: 90000 })
  await shot(p, '12-tracking')
  await link('Orders').click()
  await expect(p.locator('.orders a.panel')).toHaveCount(1)
  await shot(p, '13-history')
  await link('Genie').click()
  await button('New conversation').click()
  await expect(p).toHaveURL(/\/chat\/.+/)
  await expect(p.locator('.greeting')).toBeVisible()
  await p.goto('/restaurant/R055')
  const custard = p.locator('.dish').filter({ hasText: 'D1354' })
  await expect(custard).toBeVisible()
  const addOne = custard.getByRole('button', { name: /Increase/ })
  for (let n = 1; n < 21; n++) await addOne.click()
  await custard.getByRole('button', { name: /Add Fruit/ }).click()
  await expect(p.getByRole('button', { name: 'Cart · 21' })).toBeVisible()
  await p.goBack()
  await expect(composer).toBeVisible()
  await turn('Place my order', 'awaiting_approval')
  await expect(button('Confirm order')).toBeEnabled()
  const challenge = await turn(
    () =>
      button('Confirm order').evaluate((el) => {
        ;(el as HTMLButtonElement).click()
        ;(el as HTMLButtonElement).click()
      }),
    'awaiting_additional_approval',
  )
  expect(challenge.some((e) => e.type === 'order_placed')).toBe(false)
  await expect(p.getByRole('dialog')).toContainText('₹2,100')
  await shot(p, '11-high-value')
  await p.reload()
  await expect(p.getByRole('dialog')).toBeVisible()
  await turn(() => button('Approve ₹2,100 again').click(), 'placed')
  await button('Cancel order').click()
  await button('Yes, cancel order').click()
  await expect(p.locator('.tracking .pill')).toHaveText('Cancelled')
  await shot(p, '16-cancelled')
  await button('Log out').click()
  await expect(p).toHaveURL(/login/)
  await p.goto('/orders')
  await expect(p).toHaveURL(/login/)
  await p.getByLabel('Email address').fill(email)
  await p.locator('input[type=password]').fill(password)
  await button('Log in').click()
  await expect(p).toHaveURL(/orders/)
  await expect(p.locator('.orders a.panel')).toHaveCount(2)
  await button('Log out').click()
  expect(pageErrors).toEqual([])
})
