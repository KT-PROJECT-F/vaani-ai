import { useRef, useState } from "react";
import type { Provider } from "../api/types";
import type { BookingPrefill } from "../types/booking";
import { BookingDialog } from "./BookingDialog";

interface ProviderCardProps {
  provider: Provider;
  headingLevel?: "h3" | "h4";
  bookingPrefill?: BookingPrefill;
}

export function ProviderCard({
  provider,
  headingLevel = "h3",
  bookingPrefill,
}: ProviderCardProps) {
  const [bookingOpen, setBookingOpen] = useState(false);
  const bookButtonRef = useRef<HTMLButtonElement>(null);

  return (
    <>
      <article className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-start justify-between gap-3">
          <div>
            {headingLevel === "h4" ? (
              <h4 className="font-semibold text-slate-900">{provider.name}</h4>
            ) : (
              <h3 className="font-semibold text-slate-900">{provider.name}</h3>
            )}

            <p className="mt-1 text-sm text-slate-600">{provider.area}</p>
          </div>

          <span className="whitespace-nowrap text-sm font-medium text-amber-600">
            Rating: {provider.rating.toFixed(1)}
          </span>
        </div>

        <p className="mt-2 text-sm font-medium text-emerald-700">
          Rs {provider.price_min} - Rs {provider.price_max}
        </p>

        <button
          ref={bookButtonRef}
          type="button"
          onClick={() => setBookingOpen(true)}
          className="mt-4 w-full rounded-md bg-blue-700 px-4 py-2 text-sm font-medium text-white hover:bg-blue-800 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
        >
          Book
        </button>
      </article>

      {bookingOpen && (
        <BookingDialog
          provider={provider}
          bookingPrefill={bookingPrefill}
          open={bookingOpen}
          onClose={() => setBookingOpen(false)}
          returnFocusRef={bookButtonRef}
        />
      )}
    </>
  );
}
