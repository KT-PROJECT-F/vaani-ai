import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Provider } from "../api/types";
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

const mockSlots = [
{
id: 10,
starts_at: "2026-12-16T04:30:00Z",
ends_at: "2026-12-16T05:30:00Z",
},
{
id: 11,
starts_at: "2026-12-17T04:30:00Z",
ends_at: "2026-12-17T05:30:00Z",
},
];

function renderDialog() {
const queryClient = new QueryClient({
defaultOptions: {
queries: {
retry: false,
},
mutations: {
retry: false,
},
},
});

return render(
<QueryClientProvider client={queryClient}>
<BookingDialog
     provider={mockProvider}
     open
     onClose={vi.fn()}
   />
</QueryClientProvider>,
);
}

describe("BookingDialog", () => {
beforeEach(() => {
vi.clearAllMocks();
vi.mocked(getProviderSlots).mockResolvedValue(mockSlots);
});

afterEach(() => {
vi.clearAllMocks();
});

it("loads and displays available slots", async () => {
renderDialog();

const slotButton = await screen.findByRole("button", {
  name: /Wed, 16 Dec, 10:00/i,
});

expect(slotButton).toBeInTheDocument();
expect(slotButton).toHaveAttribute("aria-pressed", "false");

expect(getProviderSlots).toHaveBeenCalledWith(mockProvider.id);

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
  name: /Wed, 16 Dec, 10:00/i,
});

fireEvent.click(slotButton);

expect(slotButton).toHaveAttribute("aria-pressed", "true");

fireEvent.click(
  screen.getByRole("button", {
    name: "Confirm booking",
  }),
);

await waitFor(() => {
  expect(createBooking).toHaveBeenCalledWith({
    provider_id: mockProvider.id,
    slot_id: mockSlots[0].id,
  });
});

expect(
  await screen.findByText("Booking confirmed!"),
).toBeInTheDocument();

expect(
  screen.getByText("Booking ID: 123"),
).toBeInTheDocument();

});

it("shows the conflict message when a slot was just taken", async () => {
const conflictError = Object.assign(new Error("Conflict"), {
isAxiosError: true,
response: {
status: 409,
},
});

vi.mocked(createBooking).mockRejectedValue(conflictError);

renderDialog();

const slotButton = await screen.findByRole("button", {
  name: /Wed, 16 Dec, 10:00/i,
});

fireEvent.click(slotButton);

fireEvent.click(
  screen.getByRole("button", {
    name: "Confirm booking",
  }),
);

expect(
  await screen.findByText("This slot was just taken"),
).toBeInTheDocument();

expect(screen.getByRole("dialog")).toBeInTheDocument();

await waitFor(() => {
  expect(getProviderSlots).toHaveBeenCalledTimes(2);
});

});

it("prevents submitting the same booking more than once while pending", async () => {
let resolveBooking:
| ((
value: {
booking_id: number;
status: string;
provider: Provider;
slot: (typeof mockSlots)[0];
},
) => void)
| undefined;

vi.mocked(createBooking).mockImplementation(
  () =>
    new Promise((resolve) => {
      resolveBooking = resolve;
    }),
);

renderDialog();

const slotButton = await screen.findByRole("button", {
  name: /Wed, 16 Dec, 10:00/i,
});

fireEvent.click(slotButton);

const confirmButton = screen.getByRole("button", {
  name: "Confirm booking",
});

fireEvent.click(confirmButton);

await waitFor(() => {
  expect(createBooking).toHaveBeenCalledTimes(1);
});

expect(
  screen.getByRole("button", {
    name: "Booking...",
  }),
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
});