import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ChatResponse, Provider, ProviderSlot } from "../api/types";
import { createBooking, getProviderSlots } from "../api/client";
import { useProviders } from "../hooks/useProviders";
import { ResultCard } from "./ResultCard";

vi.mock("../hooks/useProviders", () => ({
  useProviders: vi.fn(),
}));

vi.mock("../api/client", () => ({
  getProviderSlots: vi.fn(),
  createBooking: vi.fn(),
  cancelBooking: vi.fn(),
}));

const mockUseProviders = vi.mocked(useProviders);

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

const mockResult: ChatResponse = {
  reply: "A plumber can help fix your water leak.",
  session_id: "test-session-123",
  language: "en",
  request: {
    service: "plumber",
    problem: "Water leakage",
    urgency: "emergency",
    city: "Vijayawada",
    area: "Patamata",
    time_window: "Today",
  },
  safety_steps: ["Turn off the main water supply."],
  price_range: [500, 1500],
};

describe("ResultCard booking prefill integration", () => {
  beforeEach(() => {
    vi.clearAllMocks();

    mockUseProviders.mockReturnValue({
      data: [mockProvider],
      isLoading: false,
      isError: false,
    } as unknown as ReturnType<typeof useProviders>);

    vi.mocked(getProviderSlots).mockResolvedValue(mockSlots);
  });

  it("passes problem, urgency and session ID from ResultCard to the booking request", async () => {
    vi.mocked(createBooking).mockResolvedValue({
      booking_id: 123,
      status: "confirmed",
      provider: mockProvider,
      slot: mockSlots[0],
    });

    const queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false },
        mutations: { retry: false },
      },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <ResultCard result={mockResult} />
      </QueryClientProvider>,
    );

    fireEvent.click(screen.getByRole("button", { name: "Book" }));

    const problemInput = await screen.findByLabelText("Describe your problem");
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
