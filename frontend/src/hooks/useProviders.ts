
import { useQuery } from "@tanstack/react-query";
import { getProviders } from "../api/client";

// Usage: const providers = useProviders("plumber", "Vijayawada");

export function useProviders(service: string, city: string) {
  return useQuery({
    queryKey: ["providers", service, city],
    queryFn: () => getProviders(service, city, 3),
    enabled: Boolean(service && city),
  });
}
