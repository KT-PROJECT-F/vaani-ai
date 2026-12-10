
import { useState } from "react";
import { useProviders } from "../hooks/useProviders";

const services = [
  "plumber",
  "electrician",
  "water_tanker",
  "ac_repair",
  "carpenter",
  "house_cleaning",
  "pest_control",
  "appliance_repair",
  "ro_service",
  "painter",
];

const cities = [
  "Hyderabad",
  "Vijayawada",
  "Guntur",
  "Visakhapatnam",
  "Tirupati",
];

function ProvidersPage() {
  const [service, setService] = useState("");
  const [city, setCity] = useState("");

  const {
    data: providers,
    isLoading,
    isError,
  } = useProviders(service, city);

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
            onChange={(event) => setService(event.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white p-3 text-slate-900"
          >
            <option value="">Choose a service</option>

            {services.map((item) => (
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
            onChange={(event) => setCity(event.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white p-3 text-slate-900"
          >
            <option value="">Choose a city</option>

            {cities.map((item) => (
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
              <article
                key={provider.id}
                className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm"
              >
                <h3 className="text-lg font-semibold text-slate-900">
                  {provider.name}
                </h3>

                <p className="mt-1 text-sm text-slate-600">
                  Area: {provider.area}
                </p>

                <p className="mt-2 text-sm font-medium text-amber-600">
                  Rating: {provider.rating.toFixed(1)}
                </p>

                <p className="mt-2 font-medium text-emerald-700">
                  Rs {provider.price_min} - Rs {provider.price_max}
                </p>
              </article>
            ))}
          </div>
        </section>
      )}
    </main>
  );
}

export default ProvidersPage;
