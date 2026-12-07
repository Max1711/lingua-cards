import { useQuery } from "@tanstack/react-query"
import { dashboardApi } from "./api"

export function useStats() {
  return useQuery({
    queryKey: ["stats"],
    queryFn: dashboardApi.getStats,
  })
}

export function useReviewQueue() {
  return useQuery({
    queryKey: ["review-queue"],
    queryFn: dashboardApi.getReviewQueue,
  })
}