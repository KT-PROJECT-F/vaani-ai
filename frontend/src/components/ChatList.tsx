import { useEffect, useRef, type ReactNode } from "react";
import { ChatMessage, type ChatMessageData } from "./ChatMessage";

interface ChatListProps {
  messages: ChatMessageData[];
  loading: boolean;
  emptyState: ReactNode;
  onEditSubmit: (text: string) => void;
  onQuickReply?: (text: string) => void;
}

export function ChatList({
  messages,
  loading,
  emptyState,
  onEditSubmit,
  onQuickReply = () => {},
}: ChatListProps) {
  const listRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const list = listRef.current;
    if (list) {
      list.scrollTo({
        top: list.scrollHeight,
        behavior: "smooth",
      });
    }
  }, [messages, loading]);

  let latestAssistantIndex = -1;

messages.forEach((message, index) => {
  if (message.role === "assistant") {
    latestAssistantIndex = index;
  }
});
  return (
    <div
      ref={listRef}
      className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto py-4"
    >
      {messages.length === 0 ? (
        <div className="m-auto w-full">{emptyState}</div>
      ) : (
        messages.map((message, index) => (
          <ChatMessage
            key={message.id}
            message={message}
            onEditSubmit={onEditSubmit}
            onQuickReply={onQuickReply}
            showQuickReplies={
              message.role === "assistant" &&
              index === latestAssistantIndex
            }
            disabled={loading}
          />
        ))
      )}

      {loading && (
        <div className="flex justify-start">
          <p className="rounded-2xl bg-slate-100 px-4 py-3 text-sm text-slate-600">
            Vaani is thinking...
          </p>
        </div>
      )}
    </div>
  );
}
