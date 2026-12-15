import { useEffect, useMemo, useRef, useState } from "react";
import type { Provider } from "../api/types";
import { useBooking } from "../hooks/useBooking";

interface BookingDialogProps {
  provider: Provider;
  open: boolean;
  onClose: () => void;
}

function formatSlotDate(dateString: string): string {
  const date = new Date(dateString);

  const day = new Intl.DateTimeFormat("en-IN", {
    weekday: "short",
    day: "2-digit",
    month: "short",
    timeZone: "Asia/Kolkata",
  }).format(date);

  const time = new Intl.DateTimeFormat("en-IN", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
    timeZone: "Asia/Kolkata",
  }).format(date);

  return `${day}, ${time}`;
}

function getSlotDay(dateString: string): string {
  return new Intl.DateTimeFormat("en-IN", {
    weekday: "short",
    day: "2-digit",
    month: "short",
    timeZone: "Asia/Kolkata",
  }).format(new Date(dateString));
}

export function BookingDialog({
  provider,
  open,
  onClose,
}: BookingDialogProps) {
  const [selectedSlotId, setSelectedSlotId] = useState<number | null>(null);
  const dialogRef = useRef<HTMLElement>(null);

  const {
    slots,
    isLoadingSlots,
    slotsError,
    refetchSlots,
    bookSlot,
    isBooking,
    booking,
    isSlotTaken,
    bookingError,
    resetBooking,
  } = useBooking(provider.id, open);

  useEffect(() => {
    if (!open) {
      setSelectedSlotId(null);
      resetBooking();
      return;
    }

    const dialog = dialogRef.current;
    if (!dialog) return;

    const getFocusableElements = () =>
      Array.from(
        dialog.querySelectorAll<HTMLElement>(
          'button:not(:disabled), [href], input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])',
        ),
      );

    getFocusableElements()[0]?.focus();

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        if (!isBooking) onClose();
        return;
      }

      if (event.key !== "Tab") return;

      const elements = getFocusableElements();
      if (elements.length === 0) {
        event.preventDefault();
        return;
      }

      const first = elements[0];
      const last = elements[elements.length - 1];

      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };

    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [open, isBooking, onClose, resetBooking]);

  const groupedSlots = useMemo(() => {
    const sortedSlots = [...slots].sort(
      (a, b) =>
        new Date(a.starts_at).getTime() -
        new Date(b.starts_at).getTime(),
    );

    return sortedSlots.reduce<Record<string, typeof sortedSlots>>(
      (groups, slot) => {
        const day = getSlotDay(slot.starts_at);
        groups[day] ??= [];
        groups[day].push(slot);
        return groups;
      },
      {},
    );
  }, [slots]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !isBooking) {
          onClose();
        }
      }}
    >
      <section
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="booking-dialog-title"
        tabIndex={-1}
        className="max-h-[85vh] w-full max-w-lg overflow-y-auto rounded-xl bg-white p-6 shadow-xl"
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2
              id="booking-dialog-title"
              className="text-xl font-semibold text-slate-900"
            >
              Book {provider.name}
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              Choose an available appointment slot.
            </p>
          </div>

          <button
            type="button"
            onClick={onClose}
            disabled={isBooking}
            aria-label="Close booking dialog"
            className="rounded-md px-2 py-1 text-sm text-slate-600 hover:bg-slate-100 disabled:opacity-50"
          >
            Close
          </button>
        </div>

        {booking ? (
          <div className="mt-6 rounded-lg border border-green-200 bg-green-50 p-4">
            <h3 className="font-semibold text-green-800">
              Booking confirmed!
            </h3>
            <p className="mt-2 text-sm text-green-800">
              Booking ID: {booking.booking_id}
            </p>
            <p className="mt-1 text-sm text-green-800">
              Appointment: {formatSlotDate(booking.slot.starts_at)}
            </p>
            <button
              type="button"
              onClick={onClose}
              className="mt-4 rounded-md bg-green-700 px-4 py-2 text-sm font-medium text-white hover:bg-green-800"
            >
              Done
            </button>
          </div>
        ) : (
          <>
            {isLoadingSlots && (
              <p className="mt-6 text-sm text-slate-600" role="status">
                Loading available slots...
              </p>
            )}

            {slotsError && (
              <div className="mt-6">
                <p className="text-sm text-red-600" role="alert">
                  Could not load available slots. Please try again.
                </p>
                <button
                  type="button"
                  onClick={() => void refetchSlots()}
                  className="mt-2 text-sm font-medium text-blue-700 underline"
                >
                  Retry
                </button>
              </div>
            )}

            {!isLoadingSlots && !slotsError && slots.length === 0 && (
              <p className="mt-6 text-sm text-slate-600">
                No free slots in the next days
              </p>
            )}

            {!isLoadingSlots && !slotsError && slots.length > 0 && (
              <div className="mt-6 space-y-5">
                {Object.entries(groupedSlots).map(([day, daySlots]) => (
                  <div key={day}>
                    <h3 className="mb-2 font-semibold text-slate-800">
                      {day}
                    </h3>

                    <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                      {daySlots.map((slot) => (
                        <button
                          key={slot.id}
                          type="button"
                          aria-pressed={selectedSlotId === slot.id}
                          onClick={() => {
                            setSelectedSlotId(slot.id);
                            if (isSlotTaken) resetBooking();
                          }}
                          className={`rounded-lg border px-3 py-2 text-sm ${
                            selectedSlotId === slot.id
                              ? "border-blue-600 bg-blue-50 font-semibold text-blue-800"
                              : "border-slate-200 text-slate-700 hover:border-blue-400"
                          }`}
                        >
                          {formatSlotDate(slot.starts_at)}
                        </button>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}

            {isSlotTaken && (
              <p className="mt-4 text-sm font-medium text-red-600" role="alert">
                This slot was just taken
              </p>
            )}

            {bookingError && !isSlotTaken && (
              <p className="mt-4 text-sm text-red-600" role="alert">
                Booking failed. Please try again.
              </p>
            )}

            <div className="mt-6 flex justify-end gap-3">
              <button
                type="button"
                onClick={onClose}
                disabled={isBooking}
                className="rounded-md border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
              >
                Cancel
              </button>

              <button
                type="button"
                disabled={selectedSlotId === null || isBooking}
                onClick={() => {
                  if (selectedSlotId === null || isBooking) return;

                  bookSlot({
                    provider_id: provider.id,
                    slot_id: selectedSlotId,
                  });
                }}
                className="rounded-md bg-blue-700 px-4 py-2 text-sm font-medium text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {isBooking ? "Booking..." : "Confirm booking"}
              </button>
            </div>
          </>
        )}
      </section>
    </div>
  );
}