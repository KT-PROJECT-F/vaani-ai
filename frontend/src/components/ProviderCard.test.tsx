import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  cleanup,
  fireEvent,
  render,
  screen,
} from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Provider } from "../api/types";
import { getProviderSlots } from "../api/client";
import { ProviderCard } from "./ProviderCard";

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

const secondMockProvider: Provider = {
  id: 2,
  name: "Sita Devi",
  service_code: "electrician",
  city: "Vijayawada",
  area: "Benz Circle",
  rating: 4.8,
  price_min: 300,
  price_max: 700,
};

function renderWithQueryClient(ui: ReactNode) {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      {ui}
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(getProviderSlots).mockResolvedValue([]);
});

afterEach(() => {
  cleanup();
});

describe("ProviderCard", () => {
  it("displays the provider name", () => {
    render(<ProviderCard provider={mockProvider} />);

    expect(
      screen.getByRole("heading", { name: "Ravi Rao" }),
    ).toBeInTheDocument();
  });

  it("displays the provider area", () => {
    render(<ProviderCard provider={mockProvider} />);

    expect(screen.getByText("Patamata")).toBeInTheDocument();
  });

  it("displays the provider rating", () => {
    render(<ProviderCard provider={mockProvider} />);

    expect(screen.getByText("Rating: 4.5")).toBeInTheDocument();
  });

  it("displays the provider price range", () => {
    render(<ProviderCard provider={mockProvider} />);

    expect(screen.getByText("Rs 200 - Rs 600")).toBeInTheDocument();
  });

  it("displays whole-number ratings with one decimal place", () => {
    render(
      <ProviderCard
        provider={{ ...mockProvider, rating: 4 }}
      />,
    );

    expect(screen.getByText("Rating: 4.0")).toBeInTheDocument();
  });

  it("uses the requested heading level", () => {
    render(
      <ProviderCard
        provider={mockProvider}
        headingLevel="h4"
      />,
    );

    expect(
      screen.getByRole("heading", { name: "Ravi Rao", level: 4 }),
    ).toBeInTheDocument();
  });

  it("shows a Book button on each provider card", () => {
    render(
      <>
        <ProviderCard provider={mockProvider} />
        <ProviderCard provider={secondMockProvider} />
      </>,
    );

    expect(
      screen.getAllByRole("button", { name: "Book" }),
    ).toHaveLength(2);
  });

  it("opens the booking dialog with the selected provider name", async () => {
    renderWithQueryClient(
      <>
        <ProviderCard provider={mockProvider} />
        <ProviderCard provider={secondMockProvider} />
      </>,
    );

    const bookButtons = screen.getAllByRole("button", {
      name: "Book",
    });

    fireEvent.click(bookButtons[1]);

    expect(
      await screen.findByRole("dialog", { name: "Book Sita Devi" }),
    ).toBeInTheDocument();
  });

  it("opens an empty booking dialog when no chat prefill is provided", async () => {
    renderWithQueryClient(<ProviderCard provider={mockProvider} />);

    fireEvent.click(screen.getByRole("button", { name: "Book" }));

    expect(
      await screen.findByRole("dialog", { name: "Book Ravi Rao" }),
    ).toBeInTheDocument();

    expect(screen.getByLabelText("Describe your problem")).toHaveValue("");
    expect(screen.getByLabelText("How urgent is this?")).toHaveValue("");
  });
});
