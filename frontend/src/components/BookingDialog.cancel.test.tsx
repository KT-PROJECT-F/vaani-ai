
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
import {
  cancelBooking,
  createBooking,
  getProviderSlots,
} from "../api/client";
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
  {
    slot_id: 11,
    starts_at: "2026-12-17T04:30:00Z",
    ends_at: "2026-12-17T05:30:00Z",
  },
];

const mockBooking = {
  booking_id: 123,
  status: "confirmed",
  provider: mockProvider,
  slot: mockSlots[0],
};

function renderDialog() {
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
        onClose={vi.fn()}
        returnFocusRef={returnFocusRef}
      />
    </QueryClientProvider>,
  );
}

async function createConfirmedBooking() {
  vi.mocked(createBooking).mockResolvedValue(mockBooking);

  renderDialog();

  const slotButton = await screen.findByRole("button", {
    name: "Wed 16 Dec, 10:00 AM",
  });

  fireEvent.change(screen.getByLabelText("Describe your problem"), {
    target: { value: "Leaking kitchen tap" },
  });

  fireEvent.change(screen.getByLabelText("How urgent is this?"), {
    target: { value: "flexible" },
  });

  fireEvent.click(slotButton);

  fireEvent.click(
    screen.getByRole("button", { name: "Confirm booking" }),
  );

  expect(
    await screen.findByText("Booking confirmed!"),
  ).toBeInTheDocument();

  fireEvent.click(
    screen.getByRole("button", { name: /cancel booking/i }),
  );

  expect(
    await screen.findByText("Cancel this booking?"),
  ).toBeInTheDocument();
}

describe("BookingDialog cancellation", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(getProviderSlots).mockResolvedValue(mockSlots);
  });

  afterEach(() => {
    vi.clearAllMocks();
  });

  it("cancels a booking and displays the cancelled booking ID", async () => {
    vi.mocked(cancelBooking).mockResolvedValue({
      ...mockBooking,
      status: "cancelled",
    });

    await createConfirmedBooking();

    const callsBeforeCancellation =
      vi.mocked(getProviderSlots).mock.calls.length;

    fireEvent.click(
      screen.getByRole("button", { name: /^yes$/i }),
    );

    expect(
      await screen.findByText("Booking cancelled"),
    ).toBeInTheDocument();

    expect(screen.getByText("Booking ID: 123")).toBeInTheDocument();

    expect(cancelBooking).toHaveBeenCalledWith(123);

    await waitFor(() => {
      expect(
        vi.mocked(getProviderSlots).mock.calls.length,
      ).toBeGreaterThan(callsBeforeCancellation);
    });
  });

  it("keeps the confirmation when No is clicked", async () => {
    await createConfirmedBooking();

    fireEvent.click(
      screen.getByRole("button", { name: /^no$/i }),
    );

    expect(
      screen.getByText("Booking confirmed!"),
    ).toBeInTheDocument();

    expect(
      screen.getByRole("button", { name: /cancel booking/i }),
    ).toBeInTheDocument();

    expect(cancelBooking).not.toHaveBeenCalled();
  });

  it("clears the previous 409 error when No is clicked and cancellation is reopened", async () => {
    vi.mocked(cancelBooking).mockRejectedValue({
      response: {
        status: 409,
        data: {
          detail: "This booking cannot be cancelled.",
        },
      },
      isAxiosError: true,
    });

    await createConfirmedBooking();

    fireEvent.click(
      screen.getByRole("button", { name: /^yes$/i }),
    );

    expect(
      await screen.findByText("This booking cannot be cancelled."),
    ).toBeInTheDocument();

    expect(cancelBooking).toHaveBeenCalledTimes(1);

    fireEvent.click(
      screen.getByRole("button", { name: /^no$/i }),
    );

    expect(
      screen.queryByText("This booking cannot be cancelled."),
    ).not.toBeInTheDocument();

    fireEvent.click(
      screen.getByRole("button", { name: /cancel booking/i }),
    );

    expect(
      screen.getByText("Cancel this booking?"),
    ).toBeInTheDocument();

    expect(
      screen.queryByText("This booking cannot be cancelled."),
    ).not.toBeInTheDocument();

    expect(cancelBooking).toHaveBeenCalledTimes(1);
  });

  it("prevents duplicate cancellation requests while one is pending", async () => {
    let resolveCancellation!: (value: typeof mockBooking) => void;

    vi.mocked(cancelBooking).mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveCancellation = resolve;
        }),
    );

    await createConfirmedBooking();

    const yesButton = screen.getByRole("button", { name: /^yes$/i });

    fireEvent.click(yesButton);

    await waitFor(() => {
      expect(cancelBooking).toHaveBeenCalledTimes(1);
    });

    expect(yesButton).toBeDisabled();

    fireEvent.click(yesButton);

    expect(cancelBooking).toHaveBeenCalledTimes(1);

    resolveCancellation({
      ...mockBooking,
      status: "cancelled",
    });

    expect(
      await screen.findByText("Booking cancelled"),
    ).toBeInTheDocument();
  });

  it("prefills problem and urgency and sends the chat session ID when booking", async () => {
    vi.mocked(createBooking).mockResolvedValue(mockBooking);

    const queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false },
        mutations: { retry: false },
      },
    });

    const returnFocusRef = {
      current: document.createElement("button"),
    };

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
          returnFocusRef={returnFocusRef}
        />
      </QueryClientProvider>,
    );

    expect(screen.getByLabelText("Describe your problem")).toHaveValue("Water leakage");
    expect(screen.getByLabelText("How urgent is this?")).toHaveValue("emergency");

    fireEvent.click(
      await screen.findByRole("button", { name: "Wed 16 Dec, 10:00 AM" }),
    );

    fireEvent.click(
      screen.getByRole("button", { name: "Confirm booking" }),
    );

    await waitFor(() => {
      expect(createBooking).toHaveBeenCalledWith(
        expect.objectContaining({
          problem: "Water leakage",
          urgency: "emergency",
          session_id: "test-session-123",
        }),
      );
    });
  });
});
