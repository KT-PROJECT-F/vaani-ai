
import { useQuery } from "@tanstack/react-query";
import { getProviders } from "../api/client";

// Usage: const providers = useProviders("plumber", "Vijayawada");

export function useProviders(
  service: string,
  city: string,
  limit = 3,
) {
  return useQuery({
    queryKey: ["providers", service, city, limit],
    queryFn: () => getProviders(service, city, limit),
    enabled: Boolean(service && city),
  });
}
