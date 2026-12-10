
import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ProviderList } from "./ProviderList";
import { useProviders } from "../hooks/useProviders";

vi.mock("../hooks/useProviders", () => ({
  useProviders: vi.fn(),
}));

const mockUseProviders = vi.mocked(useProviders);

const mockProvider = {
  id: 1,
  name: "Ravi Rao",
  service: "plumber",
  service_code: "plumber",
  city: "Vijayawada",
  area: "Patamata",
  rating: 4.5,
  price_min: 200,
  price_max: 600,
};

describe("ProviderList", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows providers with name, area and price", () => {
    mockUseProviders.mockReturnValue({
      data: [mockProvider],
      isLoading: false,
      isError: false,
    } as unknown as ReturnType<typeof useProviders>);

    render(
      <ProviderList service="plumber" city="Vijayawada" />,
    );

    expect(screen.getByText("Matching Providers")).toBeInTheDocument();
    expect(screen.getByText("Ravi Rao")).toBeInTheDocument();
    expect(screen.getByText("Patamata")).toBeInTheDocument();
    expect(screen.getByText("Rs 200 - Rs 600")).toBeInTheDocument();
  });

  it("renders nothing when city is null", () => {
    mockUseProviders.mockReturnValue({
      data: [mockProvider],
      isLoading: false,
      isError: false,
    } as unknown as ReturnType<typeof useProviders>);

    const { container } = render(
      <ProviderList service="plumber" city={null} />,
    );

    expect(container.firstChild).toBeNull();
  });

  it('renders nothing when service is "unknown"', () => {
    mockUseProviders.mockReturnValue({
      data: [mockProvider],
      isLoading: false,
      isError: false,
    } as unknown as ReturnType<typeof useProviders>);

    const { container } = render(
      <ProviderList service="unknown" city="Vijayawada" />,
    );

    expect(container.firstChild).toBeNull();
  });

  it("shows the loading state", () => {
    mockUseProviders.mockReturnValue({
      data: undefined,
      isLoading: true,
      isError: false,
    } as unknown as ReturnType<typeof useProviders>);

    render(
      <ProviderList service="plumber" city="Vijayawada" />,
    );

    expect(
      screen.getByText("Finding matching providers..."),
    ).toBeInTheDocument();
  });

  it("shows the empty state when no providers are found", () => {
    mockUseProviders.mockReturnValue({
      data: [],
      isLoading: false,
      isError: false,
    } as unknown as ReturnType<typeof useProviders>);

    render(
      <ProviderList service="plumber" city="Vijayawada" />,
    );

    expect(screen.getByText("No providers found")).toBeInTheDocument();
  });

  it("renders nothing when the request has an error", () => {
    mockUseProviders.mockReturnValue({
      data: undefined,
      isLoading: false,
      isError: true,
    } as unknown as ReturnType<typeof useProviders>);

    const { container } = render(
      <ProviderList service="plumber" city="Vijayawada" />,
    );

    expect(container.firstChild).toBeNull();
  });
});
