import { useMutation } from "@tanstack/react-query";
import { sendChat } from "../api/client";

export function useSendChat() {
  return useMutation({
    mutationFn: sendChat,
  });
}
