
import { useState } from "react";
import type {
  ChatResponse,
  ImageResponse,
} from "../api/types";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { ResultCard } from "./ResultCard";
import { QuickReplies, SERVICE_LABELS } from "./QuickReplies";

export const LOW_CONFIDENCE_HINT =
  "Low speech confidence. Please check or edit this transcript.";

const LANGUAGES: Record<string, string> = {
  te: "Telugu",
  telugu: "Telugu",
  hi: "Hindi",
  hindi: "Hindi",
  en: "English",
  english: "English",
};

function getLanguageLabel(language: string | null | undefined): string | null {
  const normalized = language?.trim().toLowerCase();

  if (!normalized) return null;

  return (
    LANGUAGES[normalized] ||
    normalized.charAt(0).toUpperCase() + normalized.slice(1)
  );
}

function isKnownService(service: string | null | undefined): boolean {
  const normalized = service?.trim().toLowerCase();

  return Boolean(
    normalized &&
      !["unknown", "none", "null", "n/a", "not available"].includes(
        normalized,
      ),
  );
}

export type ChatMessageData =
  | {
      id: number;
      role: "user";
      text: string;
      source: "voice";
      stt_confidence?: number | null;
      stt_language?: string | null;
    }
  | {
      id: number;
      role: "user";
      text: string;
      source: "text";
    }
  | {
      id: number;
      role: "assistant";
      result: ChatResponse;
    }
  | {
      id: number;
      role: "assistant";
      diagnosis: ImageResponse;
    };

export type NewChatMessage =
  | {
      role: "user";
      text: string;
      source: "voice";
      stt_confidence?: number | null;
      stt_language?: string | null;
    }
  | {
      role: "user";
      text: string;
      source: "text";
    }
  | {
      role: "assistant";
      result: ChatResponse;
    }
  | {
      role: "assistant";
      diagnosis: ImageResponse;
    };

interface ChatMessageProps {
  message: ChatMessageData;
  onEditSubmit: (text: string) => void;
  onQuickReply?: (text: string) => void;
  showQuickReplies?: boolean;
  disabled?: boolean;
}

export function ChatMessage({
  message,
  onEditSubmit,
  onQuickReply = () => {},
  showQuickReplies = false,
  disabled = false,
}: ChatMessageProps) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");

  if (message.role === "assistant") {
    if ("diagnosis" in message) {
      const { service, problem, hazard } = message.diagnosis;
      const knownService = isKnownService(service);

      const serviceLabel = knownService
        ? SERVICE_LABELS[service.trim().toLowerCase()] ?? service
        : "Unable to identify";

      return (
        <div className="flex w-full justify-start">
          <div className="w-full rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <h3 className="font-semibold text-slate-900">
              Photo diagnosis
            </h3>

            {hazard && (
              <p
                role="alert"
                className="mt-3 rounded-lg border border-red-300 bg-red-50 p-3 text-sm font-medium text-red-800"
              >
                Safety warning: This photo may show a hazardous situation.
                Keep a safe distance and contact a qualified professional.
              </p>
            )}

            <div className="mt-3 space-y-2 text-sm text-slate-700">
              <p>
                <span className="font-semibold">Service: </span>
                {serviceLabel}
              </p>

              <p>
                <span className="font-semibold">Problem: </span>
                {problem?.trim() || "Unable to identify the problem"}
              </p>
            </div>

            {knownService && (
              <Button
                type="button"
                disabled={disabled}
                onClick={() =>
                  onQuickReply(
                    `I need a ${serviceLabel} for: ${problem}. Please help me find a provider.`,
                  )
                }
                className="mt-4 w-full rounded-xl"
              >
                Find a provider
              </Button>
            )}
          </div>
        </div>
      );
    }

    return (
      <div className="flex w-full justify-start">
        <div className="w-full max-w-full">
          <ResultCard result={message.result} />
          {showQuickReplies && (
            <QuickReplies
              request={message.result.request}
              onSelect={onQuickReply}
              disabled={disabled}
            />
          )}
        </div>
      </div>
    );
  }

  function handleEdit() {
    if (message.role !== "user" || message.source !== "voice") return;

    setDraft(message.text);
    setEditing(true);
  }

  function handleCancel() {
    setDraft("");
    setEditing(false);
  }

  function handleSend() {
    const trimmedText = draft.trim();

    if (
      !trimmedText ||
      disabled ||
      message.role !== "user" ||
      message.source !== "voice"
    ) {
      return;
    }

    onEditSubmit(trimmedText);
    setEditing(false);
    setDraft("");
  }

  const languageLabel =
    message.source === "voice"
      ? getLanguageLabel(message.stt_language)
      : null;

  return (
    <div className="flex w-full justify-end">
      <div className="max-w-[85%] rounded-2xl bg-indigo-600 p-3 text-white">
        {editing ? (
          <div className="flex min-w-0 flex-col gap-2">
            <Textarea
              aria-label="Edit voice transcript"
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              disabled={disabled}
              className="min-w-0 bg-white text-slate-900"
            />

            <div className="flex justify-end gap-2">
              <Button
                type="button"
                variant="outline"
                aria-label="Cancel transcript edit"
                disabled={disabled}
                onClick={handleCancel}
                className="h-9 shrink-0 rounded-xl border border-slate-300 !bg-white !text-slate-700 px-4 py-2 hover:!bg-slate-100"
              >
                Cancel
              </Button>

              <Button
                type="button"
                aria-label="Send edited transcript"
                disabled={disabled || !draft.trim()}
                onClick={handleSend}
              >
                Send
              </Button>
            </div>
          </div>
        ) : (
          <>
            <p className="whitespace-pre-wrap break-words">{message.text}</p>

            {message.source === "voice" && languageLabel && (
              <p className="mt-2 text-xs text-indigo-100">
                Language: {languageLabel}
              </p>
            )}

            {message.source === "voice" &&
              message.stt_confidence != null &&
              message.stt_confidence < 0.6 && (
                <p className="mt-2 text-xs text-amber-100">
                  {LOW_CONFIDENCE_HINT}
                </p>
              )}

            {message.source === "voice" && (
              <div className="mt-2 flex justify-end">
                <Button
                  type="button"
                  variant="outline"
                  aria-label="Edit voice transcript"
                  disabled={disabled}
                  onClick={handleEdit}
                  className="h-8 border-white/50 bg-transparent text-white hover:bg-white/10 hover:text-white"
                >
                  Edit
                </Button>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
