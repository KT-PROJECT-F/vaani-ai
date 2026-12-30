import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Provider, ProviderSlot } from "../api/types";
import { createBooking, getProviderSlots } from "../api/client";
import { BookingDialog } from "./BookingDialog";

vi.mock("../api/client", () => ({
  getProviderSlots: vi.fn(),
  createBooking: vi.fn(),
  cancelBooking: vi.fn(),
}));

const mockProvider: Provider = {
  id: 1,
  name: "Ravi Rao",
  service_code: "plumber",
  city: "Vijayawada",
  area: "Patamata",
  rating: 4.5,
  price_min: 200,
  price_max: 600,
};

const mockSlots: ProviderSlot[] = [
  {
    slot_id: 10,
    starts_at: "2026-12-16T04:30:00Z",
    ends_at: "2026-12-16T05:30:00Z",
  },
];

const mockBooking = {
  booking_id: 123,
  status: "confirmed",
  provider: mockProvider,
  slot: mockSlots[0],
};

describe("BookingDialog prefill", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(getProviderSlots).mockResolvedValue(mockSlots);
  });

  it("prefills problem and urgency, allows editing, and sends the session ID when booking", async () => {
    vi.mocked(createBooking).mockResolvedValue(mockBooking);

    const queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false },
        mutations: { retry: false },
      },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <BookingDialog
          provider={mockProvider}
          bookingPrefill={{
            problem: "Water leakage",
            urgency: "emergency",
            session_id: "test-session-123",
          }}
          open
          onClose={vi.fn()}
          returnFocusRef={{ current: document.createElement("button") }}
        />
      </QueryClientProvider>,
    );

    const problemInput = screen.getByLabelText("Describe your problem");
    expect(problemInput).toHaveValue("Water leakage");
    expect(screen.getByLabelText("How urgent is this?")).toHaveValue("emergency");

    fireEvent.change(problemInput, {
      target: { value: "Kitchen sink pipe leakage" },
    });

    fireEvent.click(
      await screen.findByRole("button", { name: "Wed 16 Dec, 10:00 AM" }),
    );

    fireEvent.click(screen.getByRole("button", { name: "Confirm booking" }));

    await waitFor(() => {
      expect(createBooking).toHaveBeenCalledWith(
        expect.objectContaining({
          problem: "Kitchen sink pipe leakage",
          urgency: "emergency",
          session_id: "test-session-123",
        }),
      );
    });
  });
});
