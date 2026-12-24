import { defineConfig } from '@playwright/test'
export default defineConfig({
  testDir: 'tests/browser',
  workers: 1,
  timeout: 960000,
  expect: { timeout: 60000 },
  use: {
    baseURL: 'http://localhost:' + Number(process.env.TWIGGY_WEB_PORT || 5173),
    channel: 'chrome',
    headless: true,
    viewport: { width: 1440, height: 930 },
    actionTimeout: 45000,
    trace: 'off',
    video: 'off',
    screenshot: 'off',
  },
  reporter: 'line',
})
