export const diets = {
  veg: 'Vegetarian',
  jain: 'Jain-friendly',
  eggetarian: 'Eggetarian',
  nonveg: 'Non-vegetarian',
}
export const cities = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune']
export const tags = ['dairy', 'egg', 'gluten', 'peanut', 'shellfish', 'soy', 'tree_nut']
export type Diet = keyof typeof diets
export type Profile = {
  city: string
  address: string
  lat: number
  lng: number
  diet: Diet
  budget: number
  allergens: string[]
  version: number
  approximate_location: boolean
}
export type Settings = Omit<Profile, 'version' | 'approximate_location'>
export type Restaurant = {
  id: string
  name: string
  cuisine: string
  rating: number
  city: string
  is_open: boolean
  open_hours: string
}
export type DietInfo = {
  veg_type: 'veg' | 'egg' | 'nonveg'
  jain_friendly: boolean
  allergens: string[]
}
export type Dish = DietInfo & {
  distance_km?: number
  id: string
  restaurant_id: string
  name: string
  rating: number
  price: number
  spice_level: number
  eta_minutes: number
}
export type Card = Dish & {
  restaurant: string
  cuisine: string
  city?: string
  profile_version?: number
  approximate_location?: boolean
}
export type Results = {
  approximate_location: boolean
  restaurants: {
    restaurant: Restaurant
    min_price: number
    eta_minutes: number
    example_dish: Dish
    matching_dishes: number
  }[]
  total_matches: number
}
export type Menu = {
  restaurant: Restaurant
  dishes: Dish[]
  distance_km: number
  eta_minutes: number | null
  approximate_location: boolean
}
export type Line = DietInfo & {
  dish_id: string
  name: string
  quantity: number
  unit_price: number
  subtotal: number
}
export type Limits = {
  max_total?: number
  max_eta_minutes?: number
  min_spice?: number
  max_spice?: number
  diet?: Diet
  exclude_allergens?: string[]
}
export type Cart = {
  version: number
  items: Line[]
  restaurant_id: string | null
  subtotal: number
  total: number
  eta_minutes: number | null
  limits: Limits
  blocked_by: string | null
}
export type Preview = {
  cart: Cart
  restaurant: Restaurant
  expires_at: string
  destination_summary: string
  requires_additional_confirmation: boolean
}
export const statuses = {
  PLACED: 'Placed',
  ACCEPTED: 'Accepted',
  PREPARING: 'Preparing',
  OUT_FOR_DELIVERY: 'Out for delivery',
  DELIVERED: 'Delivered',
  CANCELLED: 'Cancelled',
}
export type Status = keyof typeof statuses
export type Order = {
  order_id: string
  restaurant_id: string
  items: Line[]
  total: number
  status: Status
  placed_at: string
  updated_at: string
  eta_minutes: number
  can_cancel: boolean
  events: { status: Status; occurred_at: string }[]
}
export type Prompt = {
  prompt_id: string
  source_event_id: string
  total: number
  stage: 'AWAITING_APPROVAL' | 'AWAITING_ADDITIONAL_APPROVAL'
  expires_at: string
  profile_version?: number
}
export type Chat = { conversation_id: string; title: string; sequence: number; updated_at: string }
export type State = {
  stage?: string
  prompt?: Prompt
  orders?: string[]
  limits?: Limits
  uncertain?: string | boolean
}
export type Trace = {
  index: number
  tool: string
  arguments: Record<string, unknown>
  result?: Record<string, unknown>
  status: 'started' | 'completed' | 'failed'
  duration_ms?: number
  error_code?: string
}
export type Turn = { event_id: string; message: string; reply_to_prompt_id?: string }
export type Failure = {
  code: string
  message: string
  retryable: boolean
  retry_after_seconds?: number
  details?: { budget?: number; total?: number; difference?: number }
}
export type Payloads = {
  message_started: { event_id: string }
  assistant_delta: { text: string }
  tool_started: Trace
  tool_completed: Trace
  tool_failed: Trace
  recommendation: Card
  cart: Cart
  order_preview: Preview
  approval_required: Prompt
  additional_approval_required: Prompt
  order_placed: Order
  order_status: Order
  error: Failure
  metrics: {
    llm_requests: number
    input_tokens: number | null
    output_tokens: number | null
    duration_ms: number
    tool_calls: number
    outcome: string
  }
  done: { outcome: string }
}
export type Frame = {
  [K in keyof Payloads]: {
    type: K
    data: Payloads[K]
    run_id: string
    conversation_id: string
    sequence: number
    timestamp: string
  }
}[keyof Payloads]
export type Run = {
  run_id: string
  event_id: string
  sequence: number
  message: string
  created_at: string
  response: { message: string; events: Frame[]; state: State } | null
}
export type History = Chat & { state: State; runs: Run[] }
