
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ImageResponse } from "../api/types";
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
          text: "Hello",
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
          text: "Hello",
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
          text: "Hello",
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
          id: 4,
          role: "user",
          source: "voice",
          text: "Hello",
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
          id: 5,
          role: "user",
          source: "voice",
          text: "Hello",
          stt_confidence: 0,
          stt_language: "English",
        }}
        onEditSubmit={vi.fn()}
      />,
    );

    expect(screen.getByText(LOW_CONFIDENCE_HINT)).toBeInTheDocument();
  });
});

describe("ChatMessage language display", () => {
  it.each([
    ["te", "Telugu"],
    ["telugu", "Telugu"],
    ["hi", "Hindi"],
    ["hindi", "Hindi"],
    ["en", "English"],
    ["english", "English"],
  ])("displays %s as %s", (language, expected) => {
    render(
      <ChatMessage
        message={{
          id: 10,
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

  it("capitalises an unknown language value", () => {
    render(
      <ChatMessage
        message={{
          id: 11,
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
          id: 12,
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

  it("does not show a language line or confidence hint for text messages", () => {
    render(
      <ChatMessage
        message={{
          id: 13,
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

describe("ChatMessage photo diagnosis", () => {
  const diagnosis: ImageResponse = {
    service: "plumber",
    problem: "Leaking water pipe",
    hazard: false,
    confidence: 0.95,
  };

  function renderDiagnosis(
    result: ImageResponse,
    onQuickReply = vi.fn(),
  ) {
    render(
      <ChatMessage
        message={{
          id: 20,
          role: "assistant",
          diagnosis: result,
        }}
        onEditSubmit={vi.fn()}
        onQuickReply={onQuickReply}
      />,
    );

    return onQuickReply;
  }

  it("displays the diagnosed service and problem", () => {
    renderDiagnosis(diagnosis);

    expect(screen.getByText("Service:").parentElement).toHaveTextContent(
      "Service: Plumber",
    );
    expect(screen.getByText("Leaking water pipe")).toBeInTheDocument();
  });

  it("shows a visible hazard warning when hazard is true", () => {
    renderDiagnosis({
      ...diagnosis,
      hazard: true,
    });

    expect(screen.getByRole("alert")).toHaveTextContent(/safety warning/i);
  });

  it("does not show a hazard warning when hazard is false", () => {
    renderDiagnosis(diagnosis);

    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("renders the hazard warning before the service and problem details", () => {
    renderDiagnosis({
      ...diagnosis,
      hazard: true,
    });

    const warning = screen.getByRole("alert");
    const service = screen.getByText("Service:").parentElement;

    expect(service).not.toBeNull();

    expect(
      warning.compareDocumentPosition(service!) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("sends diagnosis details when Find a provider is clicked", () => {
    const onQuickReply = renderDiagnosis(diagnosis);

    fireEvent.click(screen.getByRole("button", { name: /find a provider/i }));

    expect(onQuickReply).toHaveBeenCalledWith(
      "I need a Plumber for: Leaking water pipe. Please help me find a provider.",
    );
  });

  it("uses a readable label for a two-word service", () => {
    const onQuickReply = renderDiagnosis({
      ...diagnosis,
      service: "water_tanker",
    });

    expect(screen.getByText("Service:").parentElement).toHaveTextContent(
      "Service: Water Tanker",
    );

    fireEvent.click(screen.getByRole("button", { name: /find a provider/i }));

    expect(onQuickReply).toHaveBeenCalledWith(
      "I need a Water Tanker for: Leaking water pipe. Please help me find a provider.",
    );
  });

  it.each(["unknown", "none", ""])(
    "hides Find a provider for unknown service %s",
    (service) => {
      renderDiagnosis({
        ...diagnosis,
        service,
      });

      expect(
        screen.queryByRole("button", { name: /find a provider/i }),
      ).not.toBeInTheDocument();
    },
  );
});
