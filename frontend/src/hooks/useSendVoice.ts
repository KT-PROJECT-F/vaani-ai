import { useMutation } from "@tanstack/react-query";
import { sendVoice } from "../api/client";

interface SendVoiceVariables {
  audio: Blob;
  sessionId: string | null;
}

export function useSendVoice() {
  return useMutation({
    mutationFn: ({ audio, sessionId }: SendVoiceVariables) =>
      sendVoice(audio, sessionId),
  });
}
