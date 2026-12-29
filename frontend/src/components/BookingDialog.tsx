import { useEffect, useMemo, useRef, useState } from "react";
import type { RefObject } from "react";
import axios from "axios";
import type { Provider, Urgency } from "../api/types";
import type { BookingPrefill } from "../types/booking";
import { useBooking } from "../hooks/useBooking";

interface BookingDialogProps {
  provider: Provider;
  bookingPrefill?: BookingPrefill;
  open: boolean;
  onClose: () => void;
  returnFocusRef: RefObject<HTMLButtonElement | null>;
}

function formatSlotDate(dateString: string): string {
  const date = new Date(dateString);

  const dateParts = new Intl.DateTimeFormat("en-IN", {
    weekday: "short",
    day: "numeric",
    month: "short",
    timeZone: "Asia/Kolkata",
  }).formatToParts(date);

  const weekday = dateParts.find((part) => part.type === "weekday")?.value;
  const day = dateParts.find((part) => part.type === "day")?.value;
  const month = dateParts.find((part) => part.type === "month")?.value;

  const time = new Intl.DateTimeFormat("en-US", {
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
    timeZone: "Asia/Kolkata",
  }).format(date);

  return `${weekday} ${day} ${month}, ${time}`;
}

function getSlotDay(dateString: string): string {
  const dateParts = new Intl.DateTimeFormat("en-IN", {
    weekday: "short",
    day: "numeric",
    month: "short",
    timeZone: "Asia/Kolkata",
  }).formatToParts(new Date(dateString));

  const weekday = dateParts.find((part) => part.type === "weekday")?.value;
  const day = dateParts.find((part) => part.type === "day")?.value;
  const month = dateParts.find((part) => part.type === "month")?.value;

  return `${weekday} ${day} ${month}`;
}

function getCancellationErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail;

    if (typeof detail === "string") {
      return detail;
    }
  }

  return "Could not cancel this booking. Please try again.";
}

export function BookingDialog({
  provider,
  bookingPrefill,
  open,
  onClose,
  returnFocusRef,
}: BookingDialogProps) {
  const [selectedSlotId, setSelectedSlotId] = useState<number | null>(null);
  const [problem, setProblem] = useState(bookingPrefill?.problem ?? "");
  const [urgency, setUrgency] = useState<Urgency | "">(bookingPrefill?.urgency ?? "");
  const [showCancelPrompt, setShowCancelPrompt] = useState(false);

  const dialogRef = useRef<HTMLElement>(null);
  const onCloseRef = useRef(onClose);
  const isBusyRef = useRef(false);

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
    cancelBooking,
    isCancelling,
    cancelledBooking,
    cancellationError,
    resetCancellation,
  } = useBooking(provider.id, open);

  const isBusy = isBooking || isCancelling;

  onCloseRef.current = onClose;
  isBusyRef.current = isBusy;

  useEffect(() => {
    if (isSlotTaken) {
      setSelectedSlotId(null);
    }
  }, [isSlotTaken]);

  useEffect(() => {
    if (!open) return;

    const dialog = dialogRef.current;
    const returnFocusElement = returnFocusRef.current;

    if (!dialog) return;

    const getFocusableElements = () =>
      Array.from(
        dialog.querySelectorAll<HTMLElement>(
          'button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])',
        ),
      );

    getFocusableElements()[0]?.focus();

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();

        if (!isBusyRef.current) {
          onCloseRef.current();
        }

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

    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      returnFocusElement?.focus();
    };
  }, [open, returnFocusRef]);

  const groupedSlots = useMemo(() => {
    const sortedSlots = [...slots].sort(
      (a, b) =>
        new Date(a.starts_at).getTime() - new Date(b.starts_at).getTime(),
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

  const canSubmit =
    selectedSlotId !== null &&
    problem.trim().length > 0 &&
    urgency !== "" &&
    !isBooking;

  const isCancelled = Boolean(cancelledBooking);

  const closeCancelPrompt = () => {
    resetCancellation();
    setShowCancelPrompt(false);
  };

  const openCancelPrompt = () => {
    resetCancellation();
    setShowCancelPrompt(true);
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !isBusy) {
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
            disabled={isBusy}
            aria-label="Close booking dialog"
            className="rounded-md px-2 py-1 text-sm text-slate-600 hover:bg-slate-100 disabled:opacity-50"
          >
            Close
          </button>
        </div>

        {booking ? (
          <div
            className={`mt-6 rounded-lg border p-4 ${
              isCancelled
                ? "border-slate-200 bg-slate-50"
                : "border-green-200 bg-green-50"
            }`}
          >
            {isCancelled ? (
              <>
                <h3 className="font-semibold text-slate-800">
                  Booking cancelled
                </h3>
                <p className="mt-2 text-sm text-slate-700">
                  Booking ID: {cancelledBooking?.booking_id}
                </p>
                <button
                  type="button"
                  onClick={onClose}
                  className="mt-4 rounded-md bg-slate-700 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
                >
                  Done
                </button>
              </>
            ) : (
              <>
                <h3 className="font-semibold text-green-800">
                  Booking confirmed!
                </h3>
                <p className="mt-2 text-sm text-green-800">
                  Booking ID: {booking.booking_id}
                </p>
                <p className="mt-1 text-sm text-green-800">
                  Appointment: {formatSlotDate(booking.slot.starts_at)}
                </p>

                {showCancelPrompt ? (
                  <div className="mt-4 space-y-3">
                    <p className="text-sm font-medium text-slate-800">
                      Cancel this booking?
                    </p>

                    {cancellationError && (
                      <p className="text-sm text-red-600" role="alert">
                        {getCancellationErrorMessage(cancellationError)}
                      </p>
                    )}

                    <div className="flex flex-wrap gap-3">
                      <button
                        type="button"
                        onClick={() => cancelBooking(booking.booking_id)}
                        disabled={isCancelling}
                        className="rounded-md bg-red-700 px-4 py-2 text-sm font-medium text-white hover:bg-red-800 disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        {isCancelling ? "Cancelling..." : "Yes"}
                      </button>

                      <button
                        type="button"
                        onClick={closeCancelPrompt}
                        disabled={isCancelling}
                        className="rounded-md border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        No
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="mt-4 flex flex-wrap gap-3">
                    <button
                      type="button"
                      onClick={openCancelPrompt}
                      className="rounded-md border border-red-300 px-4 py-2 text-sm font-medium text-red-700 hover:bg-red-50"
                    >
                      Cancel booking
                    </button>

                    <button
                      type="button"
                      onClick={onClose}
                      className="rounded-md bg-green-700 px-4 py-2 text-sm font-medium text-white hover:bg-green-800"
                    >
                      Done
                    </button>
                  </div>
                )}
              </>
            )}
          </div>
        ) : (
          <>
            <div className="mt-6 space-y-4">
              <div>
                <label
                  htmlFor="booking-problem"
                  className="mb-1 block text-sm font-medium text-slate-700"
                >
                  Describe your problem
                </label>
                <textarea
                  id="booking-problem"
                  value={problem}
                  onChange={(event) => setProblem(event.target.value)}
                  maxLength={2000}
                  required
                  rows={3}
                  placeholder="For example: Leaking kitchen tap"
                  className="w-full rounded-md border border-slate-300 p-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200"
                />
              </div>

              <div>
                <label
                  htmlFor="booking-urgency"
                  className="mb-1 block text-sm font-medium text-slate-700"
                >
                  How urgent is this?
                </label>
                <select
                  id="booking-urgency"
                  value={urgency}
                  onChange={(event) =>
                    setUrgency(event.target.value as Urgency | "")
                  }
                  required
                  className="w-full rounded-md border border-slate-300 p-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-200"
                >
                  <option value="">Select urgency</option>
                  <option value="emergency">Emergency</option>
                  <option value="today">Today</option>
                  <option value="flexible">Flexible</option>
                </select>
              </div>
            </div>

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
                <h3 className="font-semibold text-slate-800">
                  Available appointment slots
                </h3>

                {Object.entries(groupedSlots).map(([day, daySlots]) => (
                  <div key={day}>
                    <h4 className="mb-2 font-medium text-slate-700">{day}</h4>

                    <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                      {daySlots.map((slot) => (
                        <button
                          key={slot.slot_id}
                          type="button"
                          aria-pressed={selectedSlotId === slot.slot_id}
                          onClick={() => {
                            setSelectedSlotId(slot.slot_id);

                            if (isSlotTaken) {
                              resetBooking();
                            }
                          }}
                          className={`rounded-lg border px-3 py-2 text-sm ${
                            selectedSlotId === slot.slot_id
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
                This slot was just taken. Please select another slot.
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
                disabled={!canSubmit}
                onClick={() => {
                  if (!canSubmit || selectedSlotId === null || !urgency) {
                    return;
                  }

                  bookSlot({
                    provider_id: provider.id,
                    slot_id: selectedSlotId,
                    service: provider.service_code,
                    city: provider.city,
                    area: provider.area || null,
                    problem: problem.trim(),
                    urgency,
                    ...(bookingPrefill?.session_id ? { session_id: bookingPrefill.session_id } : {}),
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
