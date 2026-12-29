import {
  describe,
  expect,
  it,
  vi,
  beforeEach,
  afterEach,
} from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import ErrorBoundary from "./ErrorBoundary";

const originalLocationDescriptor = Object.getOwnPropertyDescriptor(
  window,
  "location",
);

const suppressWindowError = (event: Event) => {
  event.preventDefault();
};

const testError = new Error("Test error");

beforeEach(() => {
  vi.spyOn(console, "error").mockImplementation(() => {});
  window.addEventListener("error", suppressWindowError);
});

afterEach(() => {
  window.removeEventListener("error", suppressWindowError);

  if (originalLocationDescriptor) {
    Object.defineProperty(
      window,
      "location",
      originalLocationDescriptor,
    );
  }

  vi.restoreAllMocks();
});

describe("ErrorBoundary", () => {
  const ThrowingChild = () => {
    throw testError;
  };

  it("shows fallback when a child throws an error", () => {
    render(
      <ErrorBoundary>
        <ThrowingChild />
      </ErrorBoundary>,
    );

    expect(screen.getByText("Something went wrong")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Reload" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Go to home" })).toBeTruthy();
  });

  it("logs the application error", () => {
    render(
      <ErrorBoundary>
        <ThrowingChild />
      </ErrorBoundary>,
    );

    expect(console.error).toHaveBeenCalledWith(
      "Application error:",
      testError,
      expect.any(Object),
    );
  });

  it("renders normal children without showing fallback", () => {
    render(
      <ErrorBoundary>
        <p>Normal content</p>
      </ErrorBoundary>,
    );

    expect(screen.getByText("Normal content")).toBeTruthy();
    expect(screen.queryByText("Something went wrong")).toBeNull();
  });

  it("reloads the page when Reload is clicked", () => {
    const reload = vi.fn();

    Object.defineProperty(window, "location", {
      configurable: true,
      value: { ...window.location, reload },
    });

    render(
      <ErrorBoundary>
        <ThrowingChild />
      </ErrorBoundary>,
    );

    fireEvent.click(screen.getByRole("button", { name: "Reload" }));
    expect(reload).toHaveBeenCalled();
  });

  it("provides a link to the home page", () => {
    render(
      <ErrorBoundary>
        <ThrowingChild />
      </ErrorBoundary>,
    );

    expect(
      screen.getByRole("link", { name: "Go to home" }).getAttribute("href"),
    ).toBe("/");
  });
});
