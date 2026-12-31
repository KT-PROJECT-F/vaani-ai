import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { MemoryRouter } from "react-router-dom";
import NavBar from "./NavBar";

afterEach(() => {
  cleanup();
});

describe("NavBar", () => {
  it("renders all navigation links with correct destinations", () => {
    render(
      <MemoryRouter>
        <NavBar />
      </MemoryRouter>
    );

    expect(screen.getByRole("link", { name: "Chat" }))
      .toHaveAttribute("href", "/");

    expect(screen.getByRole("link", { name: "Providers" }))
      .toHaveAttribute("href", "/providers");

    expect(screen.getByRole("link", { name: "Admin" }))
      .toHaveAttribute("href", "/admin");
  });

  it.each([
    ["/", "Chat"],
    ["/providers", "Providers"],
    ["/admin", "Admin"],
  ])("marks %s as the current page", (path, activeLink) => {
    render(
      <MemoryRouter initialEntries={[path]}>
        <NavBar />
      </MemoryRouter>
    );

    expect(
      screen.getByRole("link", { name: activeLink })
    ).toHaveAttribute("aria-current", "page");
  });

  it("provides an accessible navigation landmark", () => {
    render(
      <MemoryRouter>
        <NavBar />
      </MemoryRouter>
    );

    expect(
      screen.getByRole("navigation", { name: "Main navigation" })
    ).toBeInTheDocument();
  });
});
