import { expect, test } from '@playwright/test'
import { randomUUID } from 'node:crypto'

test('A double click cannot approve a high total twice, even across reload', async ({
  page,
  request,
}) => {
  test.skip(process.env.TWIGGY_SIMULATE !== '1', 'Creates an isolated synthetic cart and order')
  const api = 'http://127.0.0.1:' + Number(process.env.TWIGGY_API_PORT || 8000)
  const email = 'check-' + randomUUID() + '@example.org'
  const password = randomUUID()
  const user = await request.post(api + '/api/auth/signup', {
    data: {
      email,
      password,
      profile: {
        city: 'Bengaluru',
        address: 'Simulation only',
        lat: 12.9716,
        lng: 77.5946,
        diet: 'veg',
        allergens: [],
        budget: 3000,
      },
    },
  })
  expect(user.ok()).toBeTruthy()
  const headers = { Authorization: 'Bearer ' + (await user.json()).access_token }
  const added = await request.post(api + '/api/cart/items', {
    headers,
    data: { dish_id: 'D1354', quantity: 21 },
  })
  expect((await added.json()).cart.total).toBe(2100)
  const orders = async () => {
    const response = await request.get(api + '/api/orders', { headers })
    expect(response.ok()).toBeTruthy()
    return (await response.json()).orders
  }
  const button = (name: string) => page.getByRole('button', { name, exact: true })
  await page.goto('/login')
  await page.getByLabel('Email address').fill(email)
  await page.locator('input[type=password]').fill(password)
  await button('Log in').click()
  await expect(page.locator('.greeting')).toBeVisible()
  await button('Review order').click()
  await expect(button('Confirm order')).toBeEnabled()
  await button('Confirm order').evaluate((node) => {
    const control = node as HTMLButtonElement
    control.click()
    control.click()
  })
  await expect(button('Approve ₹2,100 again')).toBeEnabled()
  expect(await orders()).toHaveLength(0)
  await page.reload()
  await expect(button('Approve ₹2,100 again')).toBeEnabled()
  expect(await orders()).toHaveLength(0)
  await button('Approve ₹2,100 again').click()
  await expect(button('Cancel order')).toBeVisible()
  const receipts = await orders()
  expect(receipts).toHaveLength(1)
  expect(receipts[0].total).toBe(2100)
  await button('Cancel order').click()
  await button('Yes, cancel order').click()
  await expect(page.locator('.tracking .pill')).toHaveText('Cancelled')
  expect((await orders()).map((order: { status: string }) => order.status)).toEqual(['CANCELLED'])
})
