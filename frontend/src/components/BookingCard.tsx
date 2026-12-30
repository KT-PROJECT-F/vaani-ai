import type { BookingResponse } from "../api/types";

interface BookingCardProps {
  booking: BookingResponse;
  onCancel?: () => void;
  onReschedule?: () => void;
}

const statusStyles: Record<string, string> = {
  pending: "bg-amber-100 text-amber-800",
  confirmed: "bg-green-100 text-green-800",
  rescheduled: "bg-blue-100 text-blue-800",
  cancelled: "bg-red-100 text-red-800",
  completed: "bg-slate-100 text-slate-800",
  failed: "bg-red-100 text-red-800",
};

function formatSlotTime(startsAt: string, endsAt: string): string {
  const format = (value: string) =>
    new Intl.DateTimeFormat("en-IN", {
      day: "numeric",
      month: "short",
      year: "numeric",
      hour: "numeric",
      minute: "2-digit",
      hour12: true,
      timeZone: "Asia/Kolkata",
    }).format(new Date(value));

  return `${format(startsAt)} - ${new Intl.DateTimeFormat("en-IN", {
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
    timeZone: "Asia/Kolkata",
  }).format(new Date(endsAt))}`;
}

export function BookingCard({
  booking,
  onCancel,
  onReschedule,
}: BookingCardProps) {
  const status = booking.status.toLowerCase();
  const canManage = status === "pending" || status === "confirmed";

  return (
    <article className="w-full rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <h3 className="text-lg font-semibold text-slate-900">
          {booking.provider.name}
        </h3>

        <span
          className={`rounded-full px-3 py-1 text-sm font-medium ${
            statusStyles[status] ?? "bg-slate-100 text-slate-800"
          }`}
        >
          {booking.status}
        </span>
      </div>

      <dl className="mt-3 space-y-2 text-sm text-slate-700">
        <div>
          <dt className="inline font-medium">Service: </dt>
          <dd className="inline">{booking.provider.service_code}</dd>
        </div>

        <div>
          <dt className="inline font-medium">Location: </dt>
          <dd className="inline">
            {booking.provider.area}, {booking.provider.city}
          </dd>
        </div>

        <div>
          <dt className="inline font-medium">Slot: </dt>
          <dd className="inline">
            {formatSlotTime(booking.slot.starts_at, booking.slot.ends_at)} IST
          </dd>
        </div>

        <div>
          <dt className="inline font-medium">Booking ID: </dt>
          <dd className="inline">{booking.booking_id}</dd>
        </div>
      </dl>

      {canManage && (onCancel || onReschedule) && (
        <div className="mt-4 flex flex-wrap gap-2">
          {onCancel && (
            <button
              type="button"
              onClick={onCancel}
              className="rounded-md border border-red-600 px-4 py-2 text-sm font-medium text-red-700 hover:bg-red-50 focus:outline-none focus:ring-2 focus:ring-red-500"
            >
              Cancel
            </button>
          )}

          {onReschedule && (
            <button
              type="button"
              onClick={onReschedule}
              className="rounded-md bg-blue-700 px-4 py-2 text-sm font-medium text-white hover:bg-blue-800 focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              Reschedule
            </button>
          )}
        </div>
      )}
    </article>
  );
}
