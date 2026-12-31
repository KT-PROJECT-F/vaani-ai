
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
  ImageResponse,
} from "./api/types";
import { sendChat, sendImage } from "./api/client";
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

const plumberDiagnosis: ImageResponse = {
  service: "plumber",
  problem: "Leaking water pipe",
  hazard: false,
  confidence: 0.95,
};

const tankerDiagnosis: ImageResponse = {
  service: "water_tanker",
  problem: "Water supply issue",
  hazard: true,
  confidence: 0.92,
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

function makeAxiosError(status: number) {
  return Object.assign(new Error(`Request failed with status ${status}`), {
    isAxiosError: true,
    response: { status },
  });
}

describe("App photo diagnosis", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.onStop = null;
    Element.prototype.scrollTo = vi.fn();
  });

  it("opens the photo picker and displays the diagnosis using the real ChatList", async () => {
    vi.mocked(sendImage).mockResolvedValueOnce(plumberDiagnosis);

    renderApp();

    const file = await sendPhoto();

    expect(sendImage).toHaveBeenCalledWith(file, "Leaking pipe");

    expect(
      await screen.findByText("Leaking water pipe"),
    ).toBeInTheDocument();

    expect(screen.getByText("Service:").parentElement).toHaveTextContent(
      "Service: Plumber",
    );
  });

  it("closes the photo picker and shows loading while upload is pending", async () => {
    let resolveUpload!: (response: ImageResponse) => void;

    vi.mocked(sendImage).mockImplementationOnce(
      () =>
        new Promise<ImageResponse>((resolve) => {
          resolveUpload = resolve;
        }),
    );

    renderApp();

    const file = new File(["test image"], "pipe.jpg", {
      type: "image/jpeg",
    });

    fireEvent.click(screen.getByRole("button", { name: "Photo" }));

    fireEvent.change(screen.getByLabelText("Upload a photo"), {
      target: { files: [file] },
    });

    fireEvent.change(screen.getByLabelText("Optional note"), {
      target: { value: "Leaking pipe" },
    });

    fireEvent.click(screen.getByRole("button", { name: "Send" }));

    // Wait until the API request has actually started.
    await waitFor(() => {
      expect(sendImage).toHaveBeenCalledTimes(1);
      expect(resolveUpload).toBeTypeOf("function");
    });

    // The picker must close immediately after sending.
    expect(
      screen.queryByLabelText("Upload a photo"),
    ).not.toBeInTheDocument();

    // The submitted message should appear.
    expect(
      screen.getByText("Photo submitted for diagnosis. Note: Leaking pipe"),
    ).toBeInTheDocument();

    // The Photo button is disabled while the upload is pending.
    const photoButton = screen.getByRole("button", { name: "Photo" });

    expect(photoButton).toBeDisabled();

    // Complete the pending upload.
    await act(async () => {
      resolveUpload(plumberDiagnosis);
    });

    // Loading should finish and the diagnosis should appear.
    await waitFor(() => {
      expect(photoButton).toBeEnabled();
      expect(screen.getByText("Leaking water pipe")).toBeInTheDocument();
    });
  });

  it("shows the hazard warning above the diagnosis details", async () => {
    vi.mocked(sendImage).mockResolvedValueOnce(tankerDiagnosis);

    renderApp();

    await sendPhoto();

    const warning = await screen.findByRole("alert");
    const service = screen.getByText("Service:").parentElement;

    expect(warning).toHaveTextContent(/safety warning/i);
    expect(service).toHaveTextContent("Water Tanker");

    expect(
      warning.compareDocumentPosition(service!) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("sends the readable two-word service label in the provider request", async () => {
    vi.mocked(sendImage).mockResolvedValueOnce(tankerDiagnosis);
    vi.mocked(sendChat).mockResolvedValueOnce(
      chatResponse("provider-session"),
    );

    renderApp();

    await sendPhoto();

    fireEvent.click(
      await screen.findByRole("button", { name: "Find a provider" }),
    );

    await waitFor(() => {
      expect(sendChat).toHaveBeenCalledTimes(1);
    });

    expect(vi.mocked(sendChat).mock.calls[0][0]).toEqual({
      message:
        "I need a Water Tanker for: Water supply issue. Please help me find a provider.",
    });
  });

  it("continues the existing chat session when finding a provider", async () => {
    vi.mocked(sendChat)
      .mockResolvedValueOnce(chatResponse("existing-session"))
      .mockResolvedValueOnce(chatResponse("existing-session"));

    vi.mocked(sendImage).mockResolvedValueOnce(plumberDiagnosis);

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
        "I need a Plumber for: Leaking water pipe. Please help me find a provider.",
      session_id: "existing-session",
    });
  });

  it("does not restore a diagnosis after Clear during an upload", async () => {
    let resolveImage!: (response: ImageResponse) => void;

    vi.mocked(sendImage).mockImplementationOnce(
      () =>
        new Promise<ImageResponse>((resolve) => {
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
      resolveImage(plumberDiagnosis);
    });

    expect(
      screen.queryByText(/Photo submitted for diagnosis/),
    ).not.toBeInTheDocument();

    expect(
      screen.queryByText("Leaking water pipe"),
    ).not.toBeInTheDocument();
  });

  it.each([
    [
      413,
      "This photo is too large. Please choose a smaller image.",
    ],
    [
      415,
      "This image format is not supported. Please use JPG, PNG or WebP.",
    ],
    [
      429,
      "Too many photo requests. Please wait a minute and try again.",
    ],
    [
      503,
      "Photo diagnosis is temporarily unavailable. Please try again later.",
    ],
  ])(
    "displays the correct message for photo upload error %i",
    async (status, expectedMessage) => {
      vi.mocked(sendImage).mockRejectedValueOnce(makeAxiosError(status));

      renderApp();

      await sendPhoto();

      expect(
        await screen.findByText(expectedMessage),
      ).toBeInTheDocument();
    },
  );
});
