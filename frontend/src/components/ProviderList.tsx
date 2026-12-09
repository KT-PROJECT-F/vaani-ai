
import { useProviders } from "../hooks/useProviders";

interface ProviderListProps {
  service: string;
  city: string | null;
}

export function ProviderList({
  service,
  city,
}: ProviderListProps) {
  const isValidRequest =
    Boolean(city) && service.toLowerCase() !== "unknown";

  const { data, isLoading, isError } = useProviders(
    isValidRequest ? service : "",
    city ?? "",
  );

  if (!isValidRequest) {
    return null;
  }

  if (isError) {
    return (
      <p className="mt-4 text-sm text-red-600">
        Unable to load providers. Please try again later.
      </p>
    );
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
          <div
            key={provider.id}
            className="rounded-lg border border-slate-200 p-3"
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="font-medium text-slate-900">
                  {provider.name}
                </p>

                <p className="text-sm text-slate-500">
                  {provider.area}
                </p>
              </div>

              <span className="whitespace-nowrap text-sm font-medium text-amber-600">
                {"★"} {provider.rating.toFixed(1)}
              </span>
            </div>

            <p className="mt-2 text-sm font-medium text-emerald-700">
              Rs {provider.price_min} - Rs {provider.price_max}
            </p>
          </div>
        ))}
      </div>
    </section>
  );
}
