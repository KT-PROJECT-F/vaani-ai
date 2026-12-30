import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { BookingResponse } from "../api/types";
import { BookingCard } from "./BookingCard";

const mockBooking: BookingResponse = {
  booking_id: 101,
  status: "confirmed",
  provider: {
    id: 1,
    name: "Ravi Rao",
    service_code: "plumber",
    city: "Vijayawada",
    area: "Patamata",
    rating: 4.5,
    price_min: 200,
    price_max: 600,
  },
  slot: {
    slot_id: 1,
    starts_at: "2026-01-15T04:30:00Z",
    ends_at: "2026-01-15T05:30:00Z",
  },
};

describe("BookingCard", () => {
  it("displays provider, service, location and booking ID", () => {
    render(<BookingCard booking={mockBooking} />);

    expect(screen.getByRole("heading", { name: "Ravi Rao" })).toBeInTheDocument();
    expect(screen.getByText("plumber")).toBeInTheDocument();
    expect(screen.getByText("Patamata, Vijayawada")).toBeInTheDocument();
    expect(screen.getByText("101")).toBeInTheDocument();
  });

  it.each([
    "pending",
    "confirmed",
    "rescheduled",
    "cancelled",
    "completed",
    "failed",
  ])("displays the %s status", (status) => {
    render(
      <BookingCard booking={{ ...mockBooking, status }} />,
    );

    expect(screen.getByText(status)).toBeInTheDocument();
  });

  it("displays an unknown status as plain text", () => {
    render(
      <BookingCard booking={{ ...mockBooking, status: "unknown" }} />,
    );

    expect(screen.getByText("unknown")).toBeInTheDocument();
  });

  it("displays slot time in IST", () => {
    render(<BookingCard booking={mockBooking} />);

    const slot = screen.getByText(/15 Jan 2026/i);
    expect(slot).toHaveTextContent(/10:00/);
    expect(slot).toHaveTextContent(/11:00/);
    expect(slot).toHaveTextContent(/IST/);
  });

  it("calls onCancel when Cancel is clicked", () => {
    const onCancel = vi.fn();

    render(
      <BookingCard booking={mockBooking} onCancel={onCancel} />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));

    expect(onCancel).toHaveBeenCalledOnce();
  });

  it("calls onReschedule when Reschedule is clicked", () => {
    const onReschedule = vi.fn();

    render(
      <BookingCard booking={mockBooking} onReschedule={onReschedule} />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Reschedule" }));

    expect(onReschedule).toHaveBeenCalledOnce();
  });

  it.each([
    "rescheduled",
    "cancelled",
    "completed",
    "failed",
  ])("does not show action buttons for %s bookings", (status) => {
    render(
      <BookingCard
        booking={{ ...mockBooking, status }}
        onCancel={vi.fn()}
        onReschedule={vi.fn()}
      />,
    );

    expect(screen.queryByRole("button", { name: "Cancel" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Reschedule" })).not.toBeInTheDocument();
  });

  it("does not show action buttons when callbacks are not provided", () => {
    render(<BookingCard booking={mockBooking} />);

    expect(screen.queryByRole("button", { name: "Cancel" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Reschedule" })).not.toBeInTheDocument();
  });

  it("shows both action buttons for pending bookings", () => {
    render(
      <BookingCard
        booking={{ ...mockBooking, status: "pending" }}
        onCancel={vi.fn()}
        onReschedule={vi.fn()}
      />,
    );

    expect(screen.getByRole("button", { name: "Cancel" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reschedule" })).toBeInTheDocument();
  });
});
