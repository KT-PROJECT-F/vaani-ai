import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ErrorAlert } from "./ErrorAlert";

describe("ErrorAlert", () => {
  it("renders the error message", () => {
    render(<ErrorAlert message="Something went wrong" onDismiss={vi.fn()} />);

    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(screen.getByText("Something went wrong")).toBeInTheDocument();
  });

  it("renders the dismiss button", () => {
    render(<ErrorAlert message="Network error" onDismiss={vi.fn()} />);

    expect(
      screen.getByRole("button", { name: "Dismiss error" }),
    ).toBeInTheDocument();
  });

  it("renders an empty message when the message is empty", () => {
    render(<ErrorAlert message="" onDismiss={vi.fn()} />);

    const message = screen.getByRole("alert").querySelector("p");

    expect(message?.textContent).toBe("");
  });
});
