
import type { ChatResponse } from "../api/types";
import { ResultCard } from "./ResultCard";

export type ChatMessageData =
  | {
      id: number;
      role: "user";
      text: string;
    }
  | {
      id: number;
      role: "assistant";
      result: ChatResponse;
    };

export type NewChatMessage =
  | {
      role: "user";
      text: string;
    }
  | {
      role: "assistant";
      result: ChatResponse;
    };

interface ChatMessageProps {
  message: ChatMessageData;
}

export function ChatMessage({ message }: ChatMessageProps) {
  if (message.role === "assistant") {
    return (
      <div className="flex w-full justify-start">
        <div className="w-full max-w-full">
          <ResultCard result={message.result} />
        </div>
      </div>
    );
  }

  return (
    <div className="flex w-full justify-end">
      <div className="max-w-[85%] rounded-2xl bg-indigo-600 p-3 text-white">
        <p className="whitespace-pre-wrap break-words">{message.text}</p>
      </div>
    </div>
  );
}
