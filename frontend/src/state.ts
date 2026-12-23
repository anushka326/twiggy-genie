import { createContext, useContext } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from './api'
import type { Cart, Profile, Limits, Menu } from './types'
export const cartUrl = '/api/cart'
export const profileUrl = '/api/me'
export function useGet<T>(path: string, interval?: number) {
  return useQuery({
    queryKey: [path],
    queryFn: ({ signal }) => api<T>(path, 'GET', undefined, signal),
    enabled: !!path,
    refetchInterval: interval,
  })
}
export const useProfile = () => useGet<Profile>(profileUrl)
export const menuPath = (id: string) => '/api/restaurants/' + encodeURIComponent(id) + '/menu'
export function useVenue(id?: string | null) {
  return useGet<Menu>(id ? menuPath(id) : '').data?.restaurant
}
export type Change = {
  action: 'add' | 'set' | 'remove'
  dish_id: string
  quantity?: number
  limits?: Limits
}
export type Shop = {
  cart?: Cart
  busy: boolean
  edit: (command: Change | 'clear') => void
  review: () => void
  open: () => void
  sync: () => void
  logout: () => void
  notify: (msg: string) => void
}
export const ShopContext = createContext<Shop | null>(null)
export const useShop = () => useContext(ShopContext)!
