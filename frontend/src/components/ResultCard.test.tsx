import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ResultCard } from "./ResultCard";
import { useProviders } from "../hooks/useProviders";
import type { ChatResponse } from "../api/types";

vi.mock("../hooks/useProviders", () => ({
  useProviders: vi.fn(),
}));

const mockUseProviders = vi.mocked(useProviders);

const mockResult: ChatResponse = {
  reply: "A plumber can help fix your water leak.",
  session_id: "test-session",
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

describe("ResultCard", () => {
  beforeEach(() => {
    vi.clearAllMocks();

    mockUseProviders.mockReturnValue({
      data: [],
      isLoading: false,
      isError: false,
    } as unknown as ReturnType<typeof useProviders>);
  });

  it("shows service, city, area and time window", () => {
    render(<ResultCard result={mockResult} />);

    expect(screen.getByText("plumber")).toBeInTheDocument();
    expect(screen.getByText("Vijayawada")).toBeInTheDocument();
    expect(screen.getByText("Patamata")).toBeInTheDocument();
    expect(screen.getByText("Today")).toBeInTheDocument();
  });

  it("shows ? when area and time window are null", () => {
    const result = {
      ...mockResult,
      request: {
        ...mockResult.request,
        area: null,
        time_window: null,
      },
    };

    render(<ResultCard result={result} />);

    expect(screen.getAllByText("?")).toHaveLength(2);
  });

  it("shows emergency urgency badge and safety steps", () => {
    render(<ResultCard result={mockResult} />);

    expect(screen.getByText("emergency")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(
      screen.getByText("Turn off the main water supply."),
    ).toBeInTheDocument();
  });

  it("does not show safety alert when safety steps are empty", () => {
    const result = {
      ...mockResult,
      safety_steps: [],
    };

    render(<ResultCard result={result} />);

    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("shows the price range when available", () => {
    render(<ResultCard result={mockResult} />);

    expect(screen.getByText("Rs 500 to Rs 1500")).toBeInTheDocument();
  });

  it("hides the price range when it is null", () => {
    const result = {
      ...mockResult,
      price_range: null,
    };

    render(<ResultCard result={result} />);

    expect(screen.queryByText(/Rs 500 to Rs 1500/)).not.toBeInTheDocument();
  });

  it("uses the mocked provider hook instead of making a real provider request", () => {
    render(<ResultCard result={mockResult} />);

    expect(mockUseProviders).toHaveBeenCalledWith(
      "plumber",
      "Vijayawada",
    );
  });
});
