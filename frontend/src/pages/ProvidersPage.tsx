import { useSearchParams } from "react-router-dom";
import { useProviders } from "../hooks/useProviders";
import { ProviderCard } from "../components/ProviderCard";
import {
  SUPPORTED_SERVICES,
  SUPPORTED_CITIES,
} from "../constants/businessRules";

function ProvidersPage() {
  const [searchParams, setSearchParams] = useSearchParams();

  const requestedService = searchParams.get("service") ?? "";
  const requestedCity = searchParams.get("city") ?? "";

  const service = SUPPORTED_SERVICES.includes(requestedService)
    ? requestedService
    : "";

  const city = SUPPORTED_CITIES.includes(requestedCity)
    ? requestedCity
    : "";

  const updateFilter = (key: "service" | "city", value: string) => {
    setSearchParams((currentParams) => {
      const nextParams = new URLSearchParams(currentParams);

      if (value) {
        nextParams.set(key, value);
      } else {
        nextParams.delete(key);
      }

      return nextParams;
    });
  };

  const {
    data: providers,
    isLoading,
    isError,
  } = useProviders(service, city, 50);

  return (
    <main className="mx-auto max-w-5xl px-4 py-8">
      <h1 className="mb-2 text-3xl font-bold text-slate-900">
        Find Service Providers
      </h1>

      <p className="mb-6 text-slate-600">
        Select a service and city to find matching providers.
      </p>

      <div className="mb-8 grid gap-4 sm:grid-cols-2">
        <div>
          <label
            htmlFor="service"
            className="mb-2 block text-sm font-medium text-slate-700"
          >
            Select Service
          </label>

          <select
            id="service"
            value={service}
            onChange={(event) => updateFilter("service", event.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white p-3 text-slate-900"
          >
            <option value="">Choose a service</option>

            {SUPPORTED_SERVICES.map((item) => (
              <option key={item} value={item}>
                {item.replaceAll("_", " ").replace(/\b\w/g, (char) =>
                  char.toUpperCase()
                )}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label
            htmlFor="city"
            className="mb-2 block text-sm font-medium text-slate-700"
          >
            Select City
          </label>

          <select
            id="city"
            value={city}
            onChange={(event) => updateFilter("city", event.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white p-3 text-slate-900"
          >
            <option value="">Choose a city</option>

            {SUPPORTED_CITIES.map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </div>
      </div>

      {!service || !city ? (
        <p className="rounded-lg bg-slate-50 p-4 text-slate-600">
          Please select both a service and a city to view providers.
        </p>
      ) : isLoading ? (
        <p className="p-4 text-slate-600">
          Loading matching providers...
        </p>
      ) : isError ? (
        <p role="alert" className="rounded-lg bg-red-50 p-4 text-red-700">
          Unable to load providers. Please try again.
        </p>
      ) : !providers || providers.length === 0 ? (
        <p className="rounded-lg bg-slate-50 p-4 text-slate-600">
          No providers found for this service and city.
        </p>
      ) : (
        <section>
          <h2 className="mb-4 text-xl font-semibold text-slate-900">
            Matching Providers ({providers.length})
          </h2>

          <div className="grid gap-4 sm:grid-cols-2">
            {providers.map((provider) => (
              <ProviderCard key={provider.id} provider={provider} />
            ))}
          </div>
        </section>
      )}
    </main>
  );
}

export default ProvidersPage;
