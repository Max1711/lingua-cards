import { useQuery } from "@tanstack/react-query"
import { statsApi } from "./api"

export function useStats() {
  return useQuery({
    queryKey: ["stats"],
    queryFn: statsApi.getStats,
    staleTime: 30 * 1000, // 30 секунд
  })
}