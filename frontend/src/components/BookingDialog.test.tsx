import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import {
  afterEach,
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from "vitest";
import type { Provider, ProviderSlot } from "../api/types";
import { createBooking, getProviderSlots } from "../api/client";
import { BookingDialog } from "./BookingDialog";

vi.mock("../api/client", () => ({
  getProviderSlots: vi.fn(),
  createBooking: vi.fn(),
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
  {
    slot_id: 11,
    starts_at: "2026-12-17T04:30:00Z",
    ends_at: "2026-12-17T05:30:00Z",
  },
];

function renderDialog(onClose = vi.fn()) {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });

  const returnFocusRef = {
    current: document.createElement("button"),
  };

  return render(
    <QueryClientProvider client={queryClient}>
      <BookingDialog
        provider={mockProvider}
        open
        onClose={onClose}
        returnFocusRef={returnFocusRef}
      />
    </QueryClientProvider>,
  );
}

function fillBookingDetails() {
  fireEvent.change(screen.getByLabelText("Describe your problem"), {
    target: { value: "Leaking kitchen tap" },
  });

  fireEvent.change(screen.getByLabelText("How urgent is this?"), {
    target: { value: "flexible" },
  });
}

describe("BookingDialog", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(getProviderSlots).mockResolvedValue(mockSlots);
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  it("loads and displays available slots with the expected date format", async () => {
    renderDialog();

    const slotButton = await screen.findByRole("button", {
      name: "Wed 16 Dec, 10:00 AM",
    });

    expect(slotButton).toBeInTheDocument();
    expect(slotButton).toHaveAttribute("aria-pressed", "false");
    expect(getProviderSlots).toHaveBeenCalledWith(mockProvider.id);
  });

  it("requires problem, urgency, and a slot before booking", async () => {
    renderDialog();

    await screen.findByRole("button", {
      name: "Wed 16 Dec, 10:00 AM",
    });

    expect(
      screen.getByRole("button", { name: "Confirm booking" }),
    ).toBeDisabled();

    fillBookingDetails();

    expect(
      screen.getByRole("button", { name: "Confirm booking" }),
    ).toBeDisabled();

    fireEvent.click(
      screen.getByRole("button", { name: "Wed 16 Dec, 10:00 AM" }),
    );

    expect(
      screen.getByRole("button", { name: "Confirm booking" }),
    ).toBeEnabled();
  });

  it("allows selecting a slot and confirms a successful booking", async () => {
    vi.mocked(createBooking).mockResolvedValue({
      booking_id: 123,
      status: "confirmed",
      provider: mockProvider,
      slot: mockSlots[0],
    });

    renderDialog();

    const slotButton = await screen.findByRole("button", {
      name: "Wed 16 Dec, 10:00 AM",
    });

    fillBookingDetails();
    fireEvent.click(slotButton);

    expect(slotButton).toHaveAttribute("aria-pressed", "true");

    fireEvent.click(
      screen.getByRole("button", { name: "Confirm booking" }),
    );

    await waitFor(() => {
      expect(createBooking).toHaveBeenCalledWith({
        provider_id: mockProvider.id,
        slot_id: mockSlots[0].slot_id,
        service: mockProvider.service_code,
        city: mockProvider.city,
        area: mockProvider.area,
        problem: "Leaking kitchen tap",
        urgency: "flexible",
      });
    });

    expect(
      await screen.findByText("Booking confirmed!"),
    ).toBeInTheDocument();

    expect(screen.getByText("Booking ID: 123")).toBeInTheDocument();
  });

  it("clears the selected slot and disables confirmation after a 409 conflict", async () => {
    const conflictError = Object.assign(new Error("Conflict"), {
      isAxiosError: true,
      response: { status: 409 },
    });

    vi.mocked(createBooking).mockRejectedValue(conflictError);

    renderDialog();

    const slotButton = await screen.findByRole("button", {
      name: "Wed 16 Dec, 10:00 AM",
    });

    fillBookingDetails();
    fireEvent.click(slotButton);

    expect(slotButton).toHaveAttribute("aria-pressed", "true");

    fireEvent.click(
      screen.getByRole("button", { name: "Confirm booking" }),
    );

    expect(
      await screen.findByText(
        "This slot was just taken. Please select another slot.",
      ),
    ).toBeInTheDocument();

    await waitFor(() => {
      expect(slotButton).toHaveAttribute("aria-pressed", "false");

      expect(
        screen.getByRole("button", { name: "Confirm booking" }),
      ).toBeDisabled();
    });

    expect(screen.getByRole("dialog")).toBeInTheDocument();

    await waitFor(() => {
      expect(getProviderSlots).toHaveBeenCalledTimes(2);
    });
  });

  it("prevents submitting the same booking more than once while pending", async () => {
    let resolveBooking:
      | ((value: {
          booking_id: number;
          status: string;
          provider: Provider;
          slot: ProviderSlot;
        }) => void)
      | undefined;

    vi.mocked(createBooking).mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveBooking = resolve;
        }),
    );

    renderDialog();

    const slotButton = await screen.findByRole("button", {
      name: "Wed 16 Dec, 10:00 AM",
    });

    fillBookingDetails();
    fireEvent.click(slotButton);

    const confirmButton = screen.getByRole("button", {
      name: "Confirm booking",
    });

    fireEvent.click(confirmButton);

    await waitFor(() => {
      expect(createBooking).toHaveBeenCalledTimes(1);
    });

    expect(
      screen.getByRole("button", { name: "Booking..." }),
    ).toBeDisabled();

    resolveBooking?.({
      booking_id: 124,
      status: "confirmed",
      provider: mockProvider,
      slot: mockSlots[0],
    });

    expect(
      await screen.findByText("Booking confirmed!"),
    ).toBeInTheDocument();

    expect(createBooking).toHaveBeenCalledTimes(1);
  });

  it("shows an empty state and disables confirmation when no slots are available", async () => {
    vi.mocked(getProviderSlots).mockResolvedValueOnce([]);

    renderDialog();

    expect(
      await screen.findByText("No free slots in the next days"),
    ).toBeInTheDocument();

    expect(
      screen.getByRole("button", { name: "Confirm booking" }),
    ).toBeDisabled();
  });

  it("shows a slot-loading error and retries the request", async () => {
    vi.mocked(getProviderSlots)
      .mockRejectedValueOnce(new Error("Network error"))
      .mockResolvedValueOnce(mockSlots);

    renderDialog();

    expect(
      await screen.findByText(
        "Could not load available slots. Please try again.",
      ),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Retry" }));

    expect(
      await screen.findByRole("button", {
        name: "Wed 16 Dec, 10:00 AM",
      }),
    ).toBeInTheDocument();

    expect(getProviderSlots).toHaveBeenCalledTimes(2);
  });

  it("closes the dialog when Escape is pressed", async () => {
    const onClose = vi.fn();

    renderDialog(onClose);

    await screen.findByRole("button", {
      name: "Wed 16 Dec, 10:00 AM",
    });

    fireEvent.keyDown(document, { key: "Escape" });

    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("does not close the dialog when Escape is pressed during booking", async () => {
    const onClose = vi.fn();

    let resolveBooking:
      | ((value: {
          booking_id: number;
          status: string;
          provider: Provider;
          slot: ProviderSlot;
        }) => void)
      | undefined;

    vi.mocked(createBooking).mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveBooking = resolve;
        }),
    );

    renderDialog(onClose);

    const slotButton = await screen.findByRole("button", {
      name: "Wed 16 Dec, 10:00 AM",
    });

    fillBookingDetails();
    fireEvent.click(slotButton);

    fireEvent.click(
      screen.getByRole("button", { name: "Confirm booking" }),
    );

    await waitFor(() => {
      expect(createBooking).toHaveBeenCalledTimes(1);
    });

    fireEvent.keyDown(document, { key: "Escape" });

    expect(onClose).not.toHaveBeenCalled();
    expect(screen.getByRole("dialog")).toBeInTheDocument();

    resolveBooking?.({
      booking_id: 125,
      status: "confirmed",
      provider: mockProvider,
      slot: mockSlots[0],
    });

    expect(
      await screen.findByText("Booking confirmed!"),
    ).toBeInTheDocument();
  });
});