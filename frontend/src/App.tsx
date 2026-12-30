
import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ChatList } from "./components/ChatList";
import { ErrorAlert } from "./components/ErrorAlert";
import { PhotoPicker } from "./components/PhotoPicker";
import type {
  ChatMessageData,
  NewChatMessage,
} from "./components/ChatMessage";
import { getErrorMessage, getPhotoErrorMessage } from "./api/errors";
import { useRecorder } from "./hooks/useRecorder";
import { useSendChat } from "./hooks/useSendChat";
import { useSendVoice } from "./hooks/useSendVoice";
import { useSendPhoto } from "./hooks/useSendPhoto";

const EXAMPLES = [
  {
    language: "EN",
    text: "My kitchen sink is leaking badly and water is all over the floor. I need a plumber urgently this evening at Benz Circle, Vijayawada.",
  },
  {
    language: "తెలుగు",
    text: "మా ఇంట్లో కరెంట్ పోయింది, ఫ్యూజ్ ఎగిరిపోయింది. ఒక ఎలక్ట్రీషియన్‌ను గుంటూరుకు పంపండి, ఈరోజే కావాలి.",
  },
  {
    language: "Mix",
    text: "Ghar mein paani nahi aa raha, please ek water tanker bhej do jaldi, Madhapur, Hyderabad.",
  },
];

export default function App() {
  const [text, setText] = useState("");
  const [messages, setMessages] = useState<ChatMessageData[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showPhotoPicker, setShowPhotoPicker] = useState(false);

  // Shared session ID for both voice and text requests.
  const sessionIdRef = useRef<string | null>(null);

  // Used to ignore responses from cleared or outdated requests.
  const requestId = useRef(0);
  const messageId = useRef(0);

  const chatMutation = useSendChat();
  const voiceMutation = useSendVoice();
  const photoMutation = useSendPhoto();

  function addMessage(message: NewChatMessage) {
    const id = ++messageId.current;

    setMessages((previousMessages) => [
      ...previousMessages,
      {
        ...message,
        id,
      },
    ]);
  }

  async function run(
    task: (currentRequestId: number) => Promise<void>,
    getMessage: (error: unknown) => string = getErrorMessage,
  ) {
    const currentRequestId = ++requestId.current;

    setLoading(true);
    setError(null);

    try {
      await task(currentRequestId);
    } catch (e) {
      if (requestId.current === currentRequestId) {
        setError(getMessage(e));
      }
    } finally {
      if (requestId.current === currentRequestId) {
        setLoading(false);
      }
    }
  }

  const recorder = useRecorder((audio) => {
    void run(async (currentRequestId) => {
      const response = await voiceMutation.mutateAsync({
        audio,
        sessionId: sessionIdRef.current,
      });

      if (requestId.current !== currentRequestId) return;

      sessionIdRef.current = response.session_id;

      addMessage({
        role: "user",
        text: response.transcript,
        source: "voice",
        stt_confidence: response.stt_confidence,
        stt_language: response.stt_language,
      });

      addMessage({
        role: "assistant",
        result: response,
      });

      if (response.reply_audio_base64) {
        new Audio(
          `data:audio/mpeg;base64,${response.reply_audio_base64}`,
        ).play();
      }
    });
  });

  const hasContent =
    text.length > 0 ||
    messages.length > 0 ||
    error !== null ||
    showPhotoPicker;

  function handleClear() {
    // Invalidate pending requests before clearing the conversation.
    requestId.current += 1;

    sessionIdRef.current = null;

    setText("");
    setMessages([]);
    setError(null);
    setLoading(false);
    setShowPhotoPicker(false);
  }

  function submitText(message: string) {
    const trimmedMessage = message.trim();

    if (!trimmedMessage || loading) return;

    addMessage({
      role: "user",
      text: trimmedMessage,
      source: "text",
    });

    setText("");

    void run(async (currentRequestId) => {
      const response = await chatMutation.mutateAsync({
        message: trimmedMessage,
        ...(sessionIdRef.current
          ? { session_id: sessionIdRef.current }
          : {}),
      });

      if (requestId.current !== currentRequestId) return;

      sessionIdRef.current = response.session_id;

      addMessage({
        role: "assistant",
        result: response,
      });
    });
  }

  function handlePhotoSubmit(file: File, note: string) {
    if (loading) return;

    setShowPhotoPicker(false);

    addMessage({
      role: "user",
      text: note
        ? `Photo submitted for diagnosis. Note: ${note}`
        : "Photo submitted for diagnosis.",
      source: "text",
    });

    void run(
      async (currentRequestId) => {
        const diagnosis = await photoMutation.mutateAsync({
          file,
          note,
        });

        // Do not restore a diagnosis after the user clears the chat.
        if (requestId.current !== currentRequestId) return;

        addMessage({
          role: "assistant",
          diagnosis,
        });
      },
      getPhotoErrorMessage,
    );
  }

  async function toggleMic() {
    try {
      if (!recorder.recording) {
        setError(null);
        await recorder.start();
        return;
      }

      await recorder.stop();
    } catch (error) {
      const errorName = error instanceof Error ? error.name : "";

      if (
        errorName === "NotAllowedError" ||
        errorName === "PermissionDeniedError" ||
        errorName === "SecurityError"
      ) {
        setError(
          "Microphone access is blocked. Allow it in the browser and try again.",
        );
      } else if (errorName === "NotFoundError") {
        setError(
          "No microphone found. Connect a microphone and try again.",
        );
      } else if (errorName === "NotSupportedError") {
        setError("Recording is not supported in this browser.");
      } else {
        setError("Unable to record audio. Try again.");
      }
    }
  }

  return (
    <main className="mx-auto flex h-dvh w-full max-w-2xl flex-col overflow-hidden px-4">
      <header className="flex shrink-0 items-center justify-between gap-4 border-b border-slate-200 py-4">
        <div>
          <h1 className="text-3xl font-bold text-slate-900">
            Vaani AI
          </h1>
          <p className="text-slate-600">
            Speak a service request in Telugu, English, Hindi or a mix.
          </p>
        </div>

        {hasContent && (
          <Button
            type="button"
            variant="outline"
            onClick={handleClear}
            className="shrink-0 rounded-xl border border-slate-300 bg-white px-4 py-2 text-slate-700 hover:bg-slate-100"
          >
            Clear
          </Button>
        )}
      </header>

      <ChatList
        messages={messages}
        loading={loading}
        onEditSubmit={submitText}
        onQuickReply={submitText}
        emptyState={
          <div className="flex flex-col gap-3">
            <p className="text-center text-slate-500">
              Your conversation will appear here.
            </p>

            <p className="text-sm text-slate-500">Try an example</p>

            {EXAMPLES.map(({ language, text: example }) => (
              <Button
                key={example}
                variant="outline"
                disabled={loading}
                onClick={() => submitText(example)}
                className="h-auto w-full justify-start whitespace-normal rounded-xl border border-slate-200 bg-slate-50 px-3 py-3 text-left text-sm text-slate-900 hover:bg-slate-100"
              >
                <span
                  aria-label={
                    language === "EN"
                      ? "English"
                      : language === "తెలుగు"
                        ? "Telugu"
                        : "Mixed language"
                  }
                  title={
                    language === "EN"
                      ? "English"
                      : language === "తెలుగు"
                        ? "Telugu"
                        : "Mixed language"
                  }
                  className="mr-2 rounded-md bg-indigo-100 px-2 py-1 text-xs font-semibold text-indigo-700"
                >
                  {language}
                </span>

                {example}
              </Button>
            ))}
          </div>
        }
      />

      <footer className="shrink-0 border-t border-slate-200 bg-white py-3">
        {error && (
          <div className="mb-3">
            <ErrorAlert
              message={error}
              onDismiss={() => setError(null)}
            />
          </div>
        )}

        {showPhotoPicker && (
          <div className="mb-3">
            <PhotoPicker
              onSubmit={handlePhotoSubmit}
              disabled={loading}
            />
          </div>
        )}

        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            submitText(text);
          }}
        >
          <Button
            type="button"
            onClick={toggleMic}
            disabled={loading}
            className={`shrink-0 rounded-xl text-white transition ${
              recorder.recording
                ? "animate-pulse bg-red-600 hover:bg-red-700"
                : "bg-indigo-600 hover:bg-indigo-700"
            } disabled:opacity-50`}
            aria-label={
              recorder.recording ? "Stop recording" : "Start recording"
            }
          >
            {recorder.recording ? "Stop" : "Speak"}
          </Button>

          <Button
            type="button"
            variant="outline"
            disabled={loading}
            onClick={() => setShowPhotoPicker((previous) => !previous)}
            className="shrink-0 rounded-xl border border-slate-300 px-3"
          >
            Photo
          </Button>

          {recorder.recording && (
            <span
              className="min-w-[3rem] text-sm font-medium tabular-nums text-slate-700"
              role="timer"
              aria-live="off"
            >
              {Math.floor(recorder.seconds / 60)}:
              {String(recorder.seconds % 60).padStart(2, "0")}
            </span>
          )}

          <Input
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Type your request"
            className="min-w-0 flex-1 rounded-xl border border-slate-300 px-4 py-2 focus:border-indigo-500 focus:outline-none"
          />

          <Button
            type="submit"
            disabled={loading || !text.trim()}
            className="rounded-xl bg-slate-900 px-4 py-2 text-white disabled:opacity-50"
          >
            Go
          </Button>
        </form>
      </footer>
    </main>
  );
}
