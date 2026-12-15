
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { ProviderCard } from "./ProviderCard";
import type { Provider } from "../api/types";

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

afterEach(() => {
  cleanup();
});

describe("ProviderCard", () => {
  it("displays the provider name", () => {
    render(<ProviderCard provider={mockProvider} />);

    expect(screen.getByRole("heading", { name: "Ravi Rao" })).toBeInTheDocument();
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
});
