import { useMutation } from "@tanstack/react-query";
import { sendChat } from "../api/client";
import type { ChatRequest } from "../api/types";

export function useSendChat() {
  return useMutation({
    mutationFn: (request: ChatRequest) =>
      sendChat(request.message, request.session_id),
  });
}