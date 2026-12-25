// Local meal boundaries in hours. The browser sends the selected question only.
export const mealHours = { breakfast: 5, lunch: 12, snacks: 16, dinner: 19 }
const clock = new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata', hour: '2-digit', hourCycle: 'h23',
})
export function mealSuggestion(now: Date, hours = mealHours) {
  const hour = Number(clock.format(now))
  if (hour >= hours.dinner || hour < hours.breakfast) return 'Find dinner within 30 minutes.'
  if (hour >= hours.snacks) return 'Show spicy evening snacks.'
  if (hour >= hours.lunch) return 'Show filling lunch options.'
  return 'Find a quick breakfast.'
}
