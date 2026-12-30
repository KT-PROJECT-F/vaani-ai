import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type {
  ChatResponse,
  ImageDiagnosisResponse,
  VoiceResponse,
} from "./api/types";
import { sendChat, sendImage, sendVoice } from "./api/client";
import App from "./App";

const mocks = vi.hoisted(() => ({
  onStop: null as null | ((audio: Blob) => void),
}));

vi.mock("./api/client", () => ({
  sendChat: vi.fn(),
  sendVoice: vi.fn(),
  sendImage: vi.fn(),
}));

vi.mock("./hooks/useRecorder", () => ({
  useRecorder: (onStop: (audio: Blob) => void) => {
    mocks.onStop = onStop;

    return {
      recording: false,
      seconds: 0,
      start: vi.fn(),
      stop: vi.fn(),
    };
  },
}));

vi.mock("./components/ChatList", () => ({
  ChatList: ({
    messages,
    onQuickReply,
  }: {
    messages: Array<{
      id: number;
      text?: string;
      result?: { reply: string };
      diagnosis?: ImageDiagnosisResponse;
    }>;
    onQuickReply?: (text: string) => void;
  }) => (
    <div data-testid="chat-messages">
      {messages.map((message) => (
        <div key={message.id}>
          {message.text && <p>{message.text}</p>}

          {message.result?.reply && (
            <p>{message.result.reply}</p>
          )}

          {message.diagnosis && (
            <div>
              <p>{message.diagnosis.service}</p>
              <p>{message.diagnosis.problem}</p>

              {message.diagnosis.hazard && (
                <p>Warning: A safety hazard was detected.</p>
              )}

              {message.diagnosis.service &&
                !["unknown", "none", "null", "n/a", "not available"].includes(
                  message.diagnosis.service.toLowerCase().trim(),
                ) && (
                  <button
                    type="button"
                    onClick={() =>
                      onQuickReply?.(
                        `I need a ${message.diagnosis!.service} for: ${message.diagnosis!.problem}. Please help me find a provider.`,
                      )
                    }
                  >
                    Find a provider
                  </button>
                )}
            </div>
          )}
        </div>
      ))}
    </div>
  ),
}));

const chatResponse = (sessionId: string): ChatResponse =>
  ({
    reply: "How can I help?",
    session_id: sessionId,
    language: "en",
    request: {
      service: "plumber",
      problem: "Leaking tap",
      urgency: "today",
      city: "Hyderabad",
      area: "Madhapur",
      time_window: "evening",
    },
    safety_steps: [],
    price_range: null,
  }) as ChatResponse;

const voiceResponse = (sessionId: string): VoiceResponse =>
  ({
    ...chatResponse(sessionId),
    transcript: "My tap is leaking",
    stt_provider: "test",
    stt_confidence: 0.95,
    stt_language: "en",
    reply_audio_base64: null,
  }) as VoiceResponse;

const imageDiagnosis: ImageDiagnosisResponse = {
  service: "plumber",
  problem: "Leaking water pipe",
  hazard: false,
  confidence: 0.95,
};

function renderApp() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });

  return render(
    <QueryClientProvider client={queryClient}>
      <App />
    </QueryClientProvider>,
  );
}

async function sendText(message: string) {
  fireEvent.change(screen.getByPlaceholderText("Type your request"), {
    target: { value: message },
  });

  fireEvent.click(screen.getByRole("button", { name: "Go" }));
}

async function sendRecording() {
  const audio = new Blob(["test audio"], { type: "audio/webm" });

  await act(async () => {
    mocks.onStop?.(audio);
  });

  return audio;
}

async function sendPhoto(note = "Leaking pipe") {
  const file = new File(["test image"], "pipe.jpg", {
    type: "image/jpeg",
  });

  fireEvent.click(screen.getByRole("button", { name: "Photo" }));

  fireEvent.change(screen.getByLabelText("Upload a photo"), {
    target: { files: [file] },
  });

  fireEvent.change(screen.getByLabelText("Optional note"), {
    target: { value: note },
  });

  fireEvent.click(screen.getByRole("button", { name: "Send" }));

  return file;
}

describe("App voice and text session sharing", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.onStop = null;
  });

  it("reuses the session ID for consecutive voice messages", async () => {
    vi.mocked(sendVoice)
      .mockResolvedValueOnce(voiceResponse("voice-session-1"))
      .mockResolvedValueOnce(voiceResponse("voice-session-2"));

    renderApp();

    const firstAudio = await sendRecording();
    await screen.findByText("My tap is leaking");

    expect(sendVoice).toHaveBeenNthCalledWith(1, firstAudio, null);

    const secondAudio = await sendRecording();

    await waitFor(() => {
      expect(sendVoice).toHaveBeenCalledTimes(2);
    });

    expect(sendVoice).toHaveBeenNthCalledWith(
      2,
      secondAudio,
      "voice-session-1",
    );
  });

  it("shares the voice session with subsequent text messages", async () => {
    vi.mocked(sendVoice).mockResolvedValueOnce(
      voiceResponse("voice-session"),
    );
    vi.mocked(sendChat).mockResolvedValueOnce(
      chatResponse("voice-session"),
    );

    renderApp();

    await sendRecording();
    await screen.findByText("My tap is leaking");
    await sendText("I also need a plumber");

    await waitFor(() => {
      expect(sendChat).toHaveBeenCalledTimes(1);
      expect(vi.mocked(sendChat).mock.calls[0][0]).toEqual({
        message: "I also need a plumber",
        session_id: "voice-session",
      });
    });
  });

  it("shares the text session with subsequent voice messages", async () => {
    vi.mocked(sendChat).mockResolvedValueOnce(
      chatResponse("text-session"),
    );
    vi.mocked(sendVoice).mockResolvedValueOnce(
      voiceResponse("voice-session"),
    );

    renderApp();

    await sendText("I need a plumber");
    await screen.findByText("How can I help?");

    const audio = await sendRecording();

    await waitFor(() => {
      expect(sendVoice).toHaveBeenCalledTimes(1);
    });

    expect(sendVoice).toHaveBeenNthCalledWith(
      1,
      audio,
      "text-session",
    );
  });

  it("does not restore a session when a voice response arrives after Clear", async () => {
    vi.mocked(sendChat).mockResolvedValueOnce(
      chatResponse("text-session"),
    );

    let resolveVoice!: (response: VoiceResponse) => void;

    vi.mocked(sendVoice).mockImplementationOnce(
      () =>
        new Promise<VoiceResponse>((resolve) => {
          resolveVoice = resolve;
        }),
    );

    vi.mocked(sendVoice).mockResolvedValueOnce(
      voiceResponse("new-session"),
    );

    renderApp();

    await sendText("I need a plumber");
    await screen.findByText("How can I help?");

    const firstAudio = await sendRecording();

    await waitFor(() => {
      expect(sendVoice).toHaveBeenCalledTimes(1);
    });

    expect(sendVoice).toHaveBeenNthCalledWith(
      1,
      firstAudio,
      "text-session",
    );

    fireEvent.click(screen.getByRole("button", { name: "Clear" }));

    await act(async () => {
      resolveVoice(voiceResponse("late-session"));
    });

    const secondAudio = await sendRecording();

    await waitFor(() => {
      expect(sendVoice).toHaveBeenCalledTimes(2);
    });

    expect(sendVoice).toHaveBeenNthCalledWith(
      2,
      secondAudio,
      null,
    );
  });
});

describe("App photo diagnosis", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.onStop = null;
  });

  it("opens the photo picker and displays the diagnosis", async () => {
    vi.mocked(sendImage).mockResolvedValueOnce(imageDiagnosis);

    renderApp();

    const file = await sendPhoto();

    expect(sendImage).toHaveBeenCalledWith(file, "Leaking pipe");

    expect(
      await screen.findByText("Leaking water pipe"),
    ).toBeInTheDocument();

    expect(screen.getByText("plumber")).toBeInTheDocument();
  });

  it("continues the same chat session when finding a provider", async () => {
    vi.mocked(sendChat)
      .mockResolvedValueOnce(chatResponse("existing-session"))
      .mockResolvedValueOnce(chatResponse("existing-session"));

    vi.mocked(sendImage).mockResolvedValueOnce(imageDiagnosis);

    renderApp();

    await sendText("I need a plumber");
    await screen.findByText("How can I help?");

    await sendPhoto();
    await screen.findByText("Leaking water pipe");

    fireEvent.click(
      screen.getByRole("button", { name: "Find a provider" }),
    );

    await waitFor(() => {
      expect(sendChat).toHaveBeenCalledTimes(2);
    });

    expect(vi.mocked(sendChat).mock.calls[1][0]).toEqual({
      message:
        "I need a plumber for: Leaking water pipe. Please help me find a provider.",
      session_id: "existing-session",
    });
  });

  it("does not restore a diagnosis after Clear during an upload", async () => {
    let resolveImage!: (response: ImageDiagnosisResponse) => void;

    vi.mocked(sendImage).mockImplementationOnce(
      () =>
        new Promise<ImageDiagnosisResponse>((resolve) => {
          resolveImage = resolve;
        }),
    );

    renderApp();

    await sendPhoto();

    expect(
      screen.getByText(/Photo submitted for diagnosis/),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Clear" }));

    await act(async () => {
      resolveImage(imageDiagnosis);
    });

    await waitFor(() => {
      expect(
        screen.queryByText(/Photo submitted for diagnosis/),
      ).not.toBeInTheDocument();

      expect(
        screen.queryByText("Leaking water pipe"),
      ).not.toBeInTheDocument();
    });
  });

  it("displays an error when photo upload fails", async () => {
    vi.mocked(sendImage).mockRejectedValueOnce({
      response: { status: 413 },
    });

    renderApp();

    await sendPhoto();

    expect(await screen.findByRole("alert")).toBeInTheDocument();
  });
});