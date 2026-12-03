import { useMutation } from "@tanstack/react-query";
import { sendVoice } from "../api/client";

// Usage: const voice = useSendVoice(); voice.mutate(audioBlob);

export function useSendVoice() {
  return useMutation({
    mutationFn: sendVoice,
  });
}
