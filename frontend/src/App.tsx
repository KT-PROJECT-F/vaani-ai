import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { sendChat, sendVoice } from "./api/client";
import type { ChatResponse } from "./api/types";
import { ResultCard } from "./components/ResultCard";
import { useRecorder } from "./hooks/useRecorder";

const EXAMPLES = [
  {
    language: "EN",
    text: "My kitchen sink is leaking badly and water is all over the floor. I need a plumber urgently this evening at Benz Circle, Vijayawada.",
  },
  {
    language: "\u0c24\u0c46\u0c32",
    text: "\u0c2e\u0c3e \u0c07\u0c02\u0c1f\u0c4d\u0c32\u0c4b \u0c15\u0c30\u0c46\u0c02\u0c1f\u0c4d \u0c2a\u0c4b\u0c2f\u0c3f\u0c02\u0c26\u0c3f, \u0c2b\u0c4d\u0c2f\u0c42\u0c1c\u0c4d \u0c0e\u0c17\u0c3f\u0c30\u0c3f\u0c2a\u0c4b\u0c2f\u0c3f\u0c02\u0c26\u0c3f. \u0c12\u0c15 \u0c0e\u0c32\u0c15\u0c4d\u0c1f\u0c4d\u0c30\u0c40\u0c37\u0c3f\u0c2f\u0c28\u0c4d\u200c\u0c28\u0c3f \u0c17\u0c41\u0c02\u0c1f\u0c42\u0c30\u0c41\u0c15\u0c3f \u0c2a\u0c02\u0c2a\u0c02\u0c21\u0c3f, \u0c08\u0c30\u0c4b\u0c1c\u0c47 \u0c15\u0c3e\u0c35\u0c3e\u0c32\u0c3f.",
  },
  {
    language: "Mix",
    text: "Ghar mein paani nahi aa raha, please ek water tanker bhej do jaldi, Madhapur, Hyderabad.",
  },
];

// Starter screen. TODO (Pair 4): chat history, booking cards, shadcn/ui, admin dashboard route.
export default function App() {
  const [text, setText] = useState("");
  const [result, setResult] = useState<ChatResponse | null>(null);
  const [transcript, setTranscript] = useState<string>();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestId = useRef(0);
  const recorder = useRecorder();

  const hasContent =
    text.length > 0 ||
    result !== null ||
    transcript !== undefined ||
    error !== null;

  function handleClear() {
    requestId.current += 1;
    setText("");
    setResult(null);
    setTranscript(undefined);
    setError(null);
    setLoading(false);
  }

  async function run(task: (currentRequestId: number) => Promise<void>) {
    const currentRequestId = ++requestId.current;
    setLoading(true);
    setError(null);

    try {
      await task(currentRequestId);
    } catch (e) {
      if (requestId.current === currentRequestId) {
        setError(e instanceof Error ? e.message : "Something went wrong");
      }
    } finally {
      if (requestId.current === currentRequestId) {
        setLoading(false);
      }
    }
  }

  function submitText(message: string) {
    if (!message.trim()) return;

    run(async (currentRequestId) => {
      setTranscript(undefined);
      const response = await sendChat(message);

      if (requestId.current !== currentRequestId) return;
      setResult(response);
    });
  }

  async function toggleMic() {
    if (!recorder.recording) {
      await recorder.start();
      return;
    }

    const audio = await recorder.stop();

    run(async (currentRequestId) => {
      const res = await sendVoice(audio);

      if (requestId.current !== currentRequestId) return;

      setTranscript(res.transcript);
      setResult(res);

      if (res.reply_audio_base64) {
        new Audio(`data:audio/mpeg;base64,${res.reply_audio_base64}`).play();
      }
    });
  }
  return (
    <main className="mx-auto flex min-h-screen max-w-2xl flex-col gap-6 px-4 py-10">
      <header>
        <h1 className="text-3xl font-bold text-slate-900">Vaani AI</h1>
        <p className="text-slate-600">
          Speak a service request in Telugu, English, Hindi or a mix.
        </p>
      </header>

      <Button
        onClick={toggleMic}
        disabled={loading}
        className={`mx-auto flex h-24 w-24 items-center justify-center rounded-full text-white shadow-lg transition ${
          recorder.recording
            ? "animate-pulse bg-red-600"
            : "bg-indigo-600 hover:bg-indigo-700"
        } disabled:opacity-50`}
        aria-label={recorder.recording ? "Stop recording" : "Start recording"}
      >
        {recorder.recording ? "Stop" : "Speak"}
      </Button>

      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          submitText(text);
        }}
      >
        <Input
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Or type your request"
          className="flex-1 rounded-xl border border-slate-300 px-4 py-2 focus:border-indigo-500 focus:outline-none"
        />
        <Button
          type="submit"
          disabled={loading}
          className="rounded-xl bg-slate-900 px-4 py-2 text-white disabled:opacity-50"
        >
          Go
        </Button>
        {hasContent && (
          <Button
            type="button"
            variant="outline"
            onClick={handleClear}
            className="rounded-xl border border-slate-300 bg-white px-4 py-2 text-slate-700 hover:bg-slate-100"
          >
            Clear
          </Button>
        )}
      </form>

      <div className="flex flex-col gap-2">
        <p className="text-sm text-slate-500">Try an example</p>
        {EXAMPLES.map(({ language, text: example }) => (
          <Button
            key={example}
            variant="outline"
            onClick={() => {
              setText(example);
              submitText(example);
            }}
            className="h-auto w-full justify-start whitespace-normal rounded-xl border border-slate-200 bg-slate-50 px-3 py-3 text-left text-sm text-slate-900 hover:bg-slate-100"
          >
            <span
              aria-label={
                language === "EN"
                  ? "English"
                  : language === "\u0c24\u0c46\u0c32"
                    ? "Telugu"
                    : "Mixed language"
              }
              title={
                language === "EN"
                  ? "English"
                  : language === "\u0c24\u0c46\u0c32"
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

      {loading && <p className="text-slate-500">Thinking...</p>}
      {error && (
        <p className="rounded-xl bg-red-50 p-3 text-red-700">{error}</p>
      )}
      {result && <ResultCard result={result} transcript={transcript} />}
    </main>
  );
}
