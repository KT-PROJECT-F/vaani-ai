import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ErrorAlert } from "./ErrorAlert";

afterEach(() => {
  cleanup();
});

describe("ErrorAlert", () => {
  it("renders the error message", () => {
    render(
      <ErrorAlert
        message="Something went wrong"
        onDismiss={vi.fn()}
      />
    );

    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(screen.getByText("Something went wrong")).toBeInTheDocument();
  });

  it("calls onDismiss when dismiss button is clicked", () => {
    const onDismiss = vi.fn();

    render(
      <ErrorAlert
        message="Something went wrong"
        onDismiss={onDismiss}
      />
    );

    fireEvent.click(
      screen.getByRole("button", { name: "Dismiss error" })
    );

    expect(onDismiss).toHaveBeenCalledTimes(1);
  });
});
