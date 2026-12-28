import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Provider } from "../api/types";
import { useProviders } from "../hooks/useProviders";
import ProvidersPage from "./ProvidersPage";

vi.mock("../hooks/useProviders", () => ({
  useProviders: vi.fn(),
}));

const mockProvider: Provider = {
  id: 1,
  name: "Ravi Rao",
  service_code: "plumber",
  city: "Guntur",
  area: "Patamata",
  rating: 4.5,
  price_min: 200,
  price_max: 600,
};

function LocationDisplay() {
  const location = useLocation();

  return <p data-testid="current-url">{location.search}</p>;
}

function renderProvidersPage(initialEntry = "/providers") {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route
          path="/providers"
          element={
            <>
              <ProvidersPage />
              <LocationDisplay />
            </>
          }
        />
      </Routes>
    </MemoryRouter>,
  );
}

describe("ProvidersPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();

    vi.mocked(useProviders).mockReturnValue({
      data: undefined,
      isLoading: false,
      isError: false,
    } as ReturnType<typeof useProviders>);
  });

  it("shows the empty state when service and city are not selected", () => {
    renderProvidersPage();

    expect(
      screen.getByText(
        "Please select both a service and a city to view providers.",
      ),
    ).toBeInTheDocument();

    expect(useProviders).toHaveBeenCalledWith("", "", 50);
  });

  it("shows the loading state", () => {
    vi.mocked(useProviders).mockReturnValue({
      data: undefined,
      isLoading: true,
      isError: false,
    } as ReturnType<typeof useProviders>);

    renderProvidersPage("/providers?service=plumber&city=Guntur");

    expect(
      screen.getByText("Loading matching providers..."),
    ).toBeInTheDocument();
  });

  it("shows the error state", () => {
    vi.mocked(useProviders).mockReturnValue({
      data: undefined,
      isLoading: false,
      isError: true,
    } as ReturnType<typeof useProviders>);

    renderProvidersPage("/providers?service=plumber&city=Guntur");

    expect(
      screen.getByRole("alert"),
    ).toHaveTextContent("Unable to load providers. Please try again.");
  });

  it("displays provider results", () => {
    vi.mocked(useProviders).mockReturnValue({
      data: [mockProvider],
      isLoading: false,
      isError: false,
    } as ReturnType<typeof useProviders>);

    renderProvidersPage("/providers?service=plumber&city=Guntur");

    expect(
      screen.getByRole("heading", { name: "Matching Providers (1)" }),
    ).toBeInTheDocument();

    expect(
      screen.getByRole("heading", { name: "Ravi Rao" }),
    ).toBeInTheDocument();
  });

  it("loads valid filters from the URL", () => {
    renderProvidersPage("/providers?service=plumber&city=Guntur");

    expect(screen.getByLabelText("Select Service")).toHaveValue("plumber");
    expect(screen.getByLabelText("Select City")).toHaveValue("Guntur");
    expect(useProviders).toHaveBeenCalledWith("plumber", "Guntur", 50);
  });

  it("ignores unsupported URL filter values", () => {
    renderProvidersPage(
      "/providers?service=unknown_service&city=UnknownCity",
    );

    expect(screen.getByLabelText("Select Service")).toHaveValue("");
    expect(screen.getByLabelText("Select City")).toHaveValue("");
    expect(useProviders).toHaveBeenCalledWith("", "", 50);
    expect(useProviders).not.toHaveBeenCalledWith(
      "unknown_service",
      "UnknownCity",
      50,
    );
  });

  it("updates the URL when the service and city are selected", () => {
    renderProvidersPage();

    fireEvent.change(screen.getByLabelText("Select Service"), {
      target: { value: "plumber" },
    });

    expect(screen.getByTestId("current-url")).toHaveTextContent(
      "?service=plumber",
    );

    fireEvent.change(screen.getByLabelText("Select City"), {
      target: { value: "Guntur" },
    });

    expect(screen.getByTestId("current-url")).toHaveTextContent(
      "?service=plumber&city=Guntur",
    );
  });
});
