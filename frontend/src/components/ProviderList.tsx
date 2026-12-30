
import type { BookingPrefill } from "../types/booking";
import { useProviders } from "../hooks/useProviders";
import { ProviderCard } from "./ProviderCard";

interface ProviderListProps {
  service: string;
  city: string | null;
  bookingPrefill?: BookingPrefill;
}

export function ProviderList({
  service,
  city,
  bookingPrefill,
}: ProviderListProps) {
  const isValidRequest =
    Boolean(city) && service.toLowerCase() !== "unknown";

  const { data, isLoading, isError } = useProviders(
    isValidRequest ? service : "",
    city ?? "",
  );

  if (!isValidRequest || isError) {
    return null;
  }

  if (isLoading) {
    return (
      <p className="mt-4 text-sm text-slate-500">
        Finding matching providers...
      </p>
    );
  }

  if (!data || data.length === 0) {
    return (
      <p className="mt-4 text-sm text-slate-500">
        No providers found
      </p>
    );
  }

  return (
    <section className="mt-5 border-t border-slate-200 pt-4">
      <h3 className="mb-3 font-semibold text-slate-900">
        Matching Providers
      </h3>

      <div className="space-y-3">
        {data.map((provider) => (
          <ProviderCard
            key={provider.id}
            provider={provider}
            headingLevel="h4"
            bookingPrefill={bookingPrefill}
          />
        ))}
      </div>
    </section>
  );
}
