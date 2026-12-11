import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ChatMessage, LOW_CONFIDENCE_HINT } from "./ChatMessage";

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

    expect(screen.getByText(LOW_CONFIDENCE_HINT)).toBeInTheDocument();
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

    expect(screen.queryByText(LOW_CONFIDENCE_HINT)).not.toBeInTheDocument();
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

    expect(screen.queryByText(LOW_CONFIDENCE_HINT)).not.toBeInTheDocument();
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

    expect(screen.queryByText(LOW_CONFIDENCE_HINT)).not.toBeInTheDocument();
  });

  it("shows the hint when confidence is zero", () => {
    render(
      <ChatMessage
        message={{
          id: 6,
          role: "user",
          source: "voice",
          text: "Hello, I need help.",
          stt_confidence: 0,
          stt_language: "English",
        }}
        onEditSubmit={vi.fn()}
      />,
    );

    expect(screen.getByText(LOW_CONFIDENCE_HINT)).toBeInTheDocument();
  });

  it("does not show the voice confidence hint for text messages", () => {
    render(
      <ChatMessage
        message={{
          id: 7,
          role: "user",
          source: "text",
          text: "Hello, I need help.",
        }}
        onEditSubmit={vi.fn()}
      />,
    );

    expect(screen.queryByText(LOW_CONFIDENCE_HINT)).not.toBeInTheDocument();
  });
});

describe("ChatMessage language label", () => {
  it.each([
    ["te", "Telugu"],
    ["telugu", "Telugu"],
    ["hi", "Hindi"],
    ["hindi", "Hindi"],
    ["en", "English"],
    ["english", "English"],
  ])("displays %s as Language: %s", (language, expected) => {
    render(
      <ChatMessage
        message={{
          id: 8,
          role: "user",
          source: "voice",
          text: "Hello",
          stt_language: language,
        }}
        onEditSubmit={vi.fn()}
      />,
    );

    expect(screen.getByText(`Language: ${expected}`)).toBeInTheDocument();
  });

  it("capitalizes unknown language values", () => {
    render(
      <ChatMessage
        message={{
          id: 9,
          role: "user",
          source: "voice",
          text: "Hello",
          stt_language: "kannada",
        }}
        onEditSubmit={vi.fn()}
      />,
    );

    expect(screen.getByText("Language: Kannada")).toBeInTheDocument();
  });

  it("does not show a language line when language is null", () => {
    render(
      <ChatMessage
        message={{
          id: 10,
          role: "user",
          source: "voice",
          text: "Hello",
          stt_language: null,
        }}
        onEditSubmit={vi.fn()}
      />,
    );

    expect(screen.queryByText(/^Language:/)).not.toBeInTheDocument();
  });

  it("does not show language or confidence hint for text messages", () => {
    render(
      <ChatMessage
        message={{
          id: 11,
          role: "user",
          source: "text",
          text: "Hello",
        }}
        onEditSubmit={vi.fn()}
      />,
    );

    expect(screen.queryByText(/^Language:/)).not.toBeInTheDocument();
    expect(screen.queryByText(LOW_CONFIDENCE_HINT)).not.toBeInTheDocument();
  });
});
