import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import AdminPage from "./AdminPage";

describe("AdminPage", () => {
  it("displays all four dashboard statistics", () => {
    render(<AdminPage />);

    expect(screen.getByText("Total Requests")).toBeInTheDocument();
    expect(screen.getByText("1,250")).toBeInTheDocument();

    expect(screen.getByText("Bookings")).toBeInTheDocument();
    expect(screen.getByText("840")).toBeInTheDocument();

    expect(screen.getByText("Emergencies")).toBeInTheDocument();
    expect(screen.getByText("96")).toBeInTheDocument();

    expect(screen.getByText("Average Reply Time")).toBeInTheDocument();
    expect(screen.getByText("2.4 sec")).toBeInTheDocument();
  });

  it("displays all chart headings", () => {
    render(<AdminPage />);

    expect(
      screen.getByRole("heading", { name: "Requests by City" }),
    ).toBeInTheDocument();

    expect(
      screen.getByRole("heading", { name: "Language Mix" }),
    ).toBeInTheDocument();

    expect(
      screen.getByRole("heading", { name: "Requests by Hour" }),
    ).toBeInTheDocument();

    expect(
      screen.getByRole("heading", { name: "Requests by Service" }),
    ).toBeInTheDocument();
  });

  it("displays the sample data label", () => {
    render(<AdminPage />);

    expect(screen.getByText("Sample data")).toBeInTheDocument();
  });
});
