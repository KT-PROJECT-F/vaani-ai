import { useMutation } from "@tanstack/react-query";
import { sendChat } from "../api/client";

// Usage: const chat = useSendChat(); chat.mutate("I need a plumber");

export function useSendChat() {
  return useMutation({
    mutationFn: sendChat,
  });
}
