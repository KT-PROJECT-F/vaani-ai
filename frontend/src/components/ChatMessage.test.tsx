import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ChatMessage } from "./ChatMessage";

afterEach(() => cleanup());

describe("ChatMessage voice confidence hint", () => {
  it("shows the hint when confidence is below 0.6", () => {
    render(
      <ChatMessage
        message={{
          id: 1,
          role: "user",
          source: "voice",
          text: "Hello, I need help.",
          stt_confidence: 0.45,
          stt_language: "English",
        }}
        onEditSubmit={vi.fn()}
      />,
    );

    expect(
      screen.getByText(
        "Low speech confidence. Please check or edit this transcript.",
      ),
    ).toBeInTheDocument();
  });

  it("does not show the hint when confidence is above 0.6", () => {
    render(
      <ChatMessage
        message={{
          id: 2,
          role: "user",
          source: "voice",
          text: "Hello, I need help.",
          stt_confidence: 0.85,
          stt_language: "English",
        }}
        onEditSubmit={vi.fn()}
      />,
    );

    expect(
      screen.queryByText(
        "Low speech confidence. Please check or edit this transcript.",
      ),
    ).not.toBeInTheDocument();
  });

  it("does not show the hint when confidence is null", () => {
    render(
      <ChatMessage
        message={{
          id: 3,
          role: "user",
          source: "voice",
          text: "Hello, I need help.",
          stt_confidence: null,
          stt_language: "English",
        }}
        onEditSubmit={vi.fn()}
      />,
    );

    expect(
      screen.queryByText(
        "Low speech confidence. Please check or edit this transcript.",
      ),
    ).not.toBeInTheDocument();
  });

  it("shows the detected language for voice messages", () => {
    render(
      <ChatMessage
        message={{
          id: 4,
          role: "user",
          source: "voice",
          text: "Hello, I need help.",
          stt_confidence: 0.85,
          stt_language: "English",
        }}
        onEditSubmit={vi.fn()}
      />,
    );

    expect(screen.getByText("Language: English")).toBeInTheDocument();
  });

  it("does not show the hint when confidence is exactly 0.6", () => {
    render(
      <ChatMessage
        message={{
          id: 5,
          role: "user",
          source: "voice",
          text: "Hello, I need help.",
          stt_confidence: 0.6,
          stt_language: "English",
        }}
        onEditSubmit={vi.fn()}
      />,
    );

    expect(
      screen.queryByText(
        "Low speech confidence. Please check or edit this transcript.",
      ),
    ).not.toBeInTheDocument();
  });
});
