
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { ChatResponse, ServiceRequest } from "../api/types";
import { QuickReplies } from "./QuickReplies";
import { ChatList } from "./ChatList";

vi.mock("./ResultCard", () => ({
  ResultCard: () => <div>Mock result card</div>,
}));

Element.prototype.scrollTo = vi.fn();

const createRequest = (
  overrides: Partial<ServiceRequest> = {},
): ServiceRequest => ({
  service: "plumber",
  problem: "leaking tap",
  urgency: "today",
  city: "Guntur",
  area: null,
  time_window: "morning",
  ...overrides,
});

const createResult = (
  request: ServiceRequest,
): ChatResponse => ({
  reply: "I can help with your request.",
  session_id: "test-session",
  language: "en",
  request,
  safety_steps: [],
  price_range: null,
});

describe("QuickReplies", () => {
  it("shows supported services when service is missing", () => {
    render(
      <QuickReplies
        request={createRequest({ service: "unknown" })}
        onSelect={vi.fn()}
      />,
    );

    expect(
      screen.getByRole("button", { name: "Plumber" }),
    ).toBeInTheDocument();

    expect(
      screen.getByRole("button", { name: "Electrician" }),
    ).toBeInTheDocument();

    expect(
      screen.getByRole("button", { name: "Water Tanker" }),
    ).toBeInTheDocument();
  });

  it("sends only the selected service label", () => {
    const onSelect = vi.fn();

    render(
      <QuickReplies
        request={createRequest({
          service: "unknown",
          city: null,
          time_window: null,
        })}
        onSelect={onSelect}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Electrician" }));

    expect(onSelect).toHaveBeenCalledWith("Electrician");
  });

  it("sends only the selected service label when city and time are known", () => {
    const onSelect = vi.fn();

    render(
      <QuickReplies
        request={createRequest({
          service: "unknown",
          problem: "something's broken",
          urgency: "flexible",
          city: "Guntur",
          time_window: "evening",
        })}
        onSelect={onSelect}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Plumber" }));

    expect(onSelect).toHaveBeenCalledWith("Plumber");
  });

  it("shows supported cities when city is missing", () => {
    render(
      <QuickReplies
        request={createRequest({ city: null, time_window: null })}
        onSelect={vi.fn()}
      />,
    );

    expect(
      screen.getByRole("button", { name: "Guntur" }),
    ).toBeInTheDocument();

    expect(
      screen.getByRole("button", { name: "Vijayawada" }),
    ).toBeInTheDocument();
  });

  it("sends only the selected city label", () => {
    const onSelect = vi.fn();

    render(
      <QuickReplies
        request={createRequest({
          service: "water_tanker",
          city: null,
          time_window: null,
        })}
        onSelect={onSelect}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Guntur" }));

    expect(onSelect).toHaveBeenCalledWith("Guntur");
  });

  it("sends only the selected city when time is already known", () => {
    const onSelect = vi.fn();

    render(
      <QuickReplies
        request={createRequest({
          service: "ac_repair",
          city: null,
          time_window: "evening",
        })}
        onSelect={onSelect}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Vijayawada" }));

    expect(onSelect).toHaveBeenCalledWith("Vijayawada");
  });

  it("shows time options when time is missing", () => {
    render(
      <QuickReplies
        request={createRequest({ time_window: null })}
        onSelect={vi.fn()}
      />,
    );

    expect(
      screen.getByRole("button", { name: "Morning" }),
    ).toBeInTheDocument();

    expect(
      screen.getByRole("button", { name: "Afternoon" }),
    ).toBeInTheDocument();

    expect(
      screen.getByRole("button", { name: "Evening" }),
    ).toBeInTheDocument();
  });

  it("sends only the selected time label", () => {
    const onSelect = vi.fn();

    render(
      <QuickReplies
        request={createRequest({ time_window: null })}
        onSelect={onSelect}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Evening" }));

    expect(onSelect).toHaveBeenCalledWith("Evening");
  });

  it("does not show ordinary time options for emergency requests", () => {
    const { container } = render(
      <QuickReplies
        request={createRequest({
          urgency: "emergency",
          time_window: null,
        })}
        onSelect={vi.fn()}
      />,
    );

    expect(container.firstChild).toBeNull();

    expect(
      screen.queryByRole("button", { name: "Morning" }),
    ).not.toBeInTheDocument();
  });

  it("shows no buttons when all details are available", () => {
    const { container } = render(
      <QuickReplies
        request={createRequest()}
        onSelect={vi.fn()}
      />,
    );

    expect(container.firstChild).toBeNull();
  });

  it("disables buttons while loading", () => {
    const onSelect = vi.fn();

    render(
      <QuickReplies
        request={createRequest({ time_window: null })}
        onSelect={onSelect}
        disabled
      />,
    );

    const eveningButton = screen.getByRole("button", {
      name: "Evening",
    });

    expect(eveningButton).toBeDisabled();

    fireEvent.click(eveningButton);

    expect(onSelect).not.toHaveBeenCalled();
  });
});

describe("ChatList quick replies", () => {
  it("shows quick replies only under the latest assistant message", () => {
    const olderResult = createResult(
      createRequest({ city: null, time_window: null }),
    );

    const latestResult = createResult(
      createRequest({ time_window: null }),
    );

    render(
      <ChatList
        messages={[
          { id: 1, role: "assistant", result: olderResult },
          {
            id: 2,
            role: "user",
            text: "Plumber in Guntur",
            source: "text",
          },
          { id: 3, role: "assistant", result: latestResult },
        ]}
        loading={false}
        emptyState={<p>Start chatting</p>}
        onEditSubmit={vi.fn()}
        onQuickReply={vi.fn()}
      />,
    );

    expect(
      screen.getByRole("button", { name: "Evening" }),
    ).toBeInTheDocument();

    expect(
      screen.queryByRole("button", { name: "Vijayawada" }),
    ).not.toBeInTheDocument();
  });
});
