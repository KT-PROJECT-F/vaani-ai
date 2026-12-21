import { render, screen } from "@testing-library/react";
import { beforeAll, describe, expect, it, vi } from "vitest";
import type { ChatResponse } from "../api/types";
import { ChatList } from "./ChatList";

vi.mock("./ResultCard", () => ({
  ResultCard: ({ result }: { result: ChatResponse }) => (
    <p>{result.reply}</p>
  ),
}));

// JSDOM does not implement scrollTo, so mock it for these tests.
beforeAll(() => {
  Element.prototype.scrollTo = vi.fn();
});

const mockResult: ChatResponse = {
  reply: "Your plumber request has been received.",
  session_id: "test-session",
  language: "en",
  request: {
    service: "plumber",
    problem: "leaking tap",
    urgency: "today",
    city: "Vijayawada",
    area: "Patamata",
    time_window: null,
  },
  safety_steps: [],
  price_range: [200, 600],
};

describe("ChatList", () => {
  it("renders user and assistant messages in the correct order", () => {
    const { container } = render(
      <ChatList
        messages={[
          {
            id: 1,
            role: "user",
            text: "I need a plumber",
            source: "text",
          },
          {
            id: 2,
            role: "assistant",
            result: mockResult,
          },
        ]}
        loading={false}
        emptyState={<p>Start a conversation with Vaani</p>}
        onEditSubmit={vi.fn()}
      />,
    );

    expect(screen.getByText("I need a plumber")).toBeInTheDocument();
    expect(
      screen.getByText("Your plumber request has been received."),
    ).toBeInTheDocument();

    const messageList = container.firstElementChild;

    expect(messageList?.children).toHaveLength(2);
    expect(messageList?.children[0]).toHaveClass("justify-end");
    expect(messageList?.children[1]).toHaveClass("justify-start");
  });

  it("renders the empty state when there are no messages", () => {
    render(
      <ChatList
        messages={[]}
        loading={false}
        emptyState={<p>Start a conversation with Vaani</p>}
        onEditSubmit={vi.fn()}
      />,
    );

    expect(
      screen.getByText("Start a conversation with Vaani"),
    ).toBeInTheDocument();
  });

  it("renders voice messages with their language and edit option", () => {
    render(
      <ChatList
        messages={[
          {
            id: 1,
            role: "user",
            text: "I need an electrician",
            source: "voice",
            stt_confidence: 0.95,
            stt_language: "en",
          },
        ]}
        loading={false}
        emptyState={<p>Start a conversation with Vaani</p>}
        onEditSubmit={vi.fn()}
      />,
    );

    expect(screen.getByText("I need an electrician")).toBeInTheDocument();
    expect(screen.getByText("Language: English")).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Edit voice transcript" }),
    ).toBeInTheDocument();
  });
});
