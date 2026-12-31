import { useMutation } from "@tanstack/react-query";
import { sendImage } from "../api/client";

interface SendPhotoVariables {
  file: File;
  note: string;
}

export function useSendPhoto() {
  return useMutation({
    mutationFn: ({ file, note }: SendPhotoVariables) =>
      sendImage(file, note),
  });
}
