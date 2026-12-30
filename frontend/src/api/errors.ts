import axios from "axios";

const ERROR_MESSAGES = {
  network:
    "Cannot reach Vaani. Check your connection and try again.",
  rateLimit:
    "Too many requests. Wait a minute and try again.",
  unavailable:
    "Voice service is not available right now. Type your request instead.",
  tooLarge:
    "The recording is too long. Try a shorter message.",
  generic:
    "Something went wrong. Try again.",
};

export function getErrorMessage(error: unknown): string {
  if (!axios.isAxiosError<unknown>(error)) {
    return ERROR_MESSAGES.generic;
  }

  if (
    error.code === "ERR_NETWORK" ||
    error.code === "ECONNABORTED" ||
    error.code === "ETIMEDOUT"
  ) {
    return ERROR_MESSAGES.network;
  }

  const status = error.response?.status;

  if (status === 429) return ERROR_MESSAGES.rateLimit;
  if (status === 503) return ERROR_MESSAGES.unavailable;
  if (status === 413) return ERROR_MESSAGES.tooLarge;

  if (status === 422 || status === 400) {
    const data = error.response?.data;

    if (
      typeof data === "object" &&
      data !== null &&
      "detail" in data
    ) {
      const detail = data.detail;

      if (typeof detail === "string") {
        return detail;
      }

      if (Array.isArray(detail)) {
        const messages = detail
          .map((item: unknown) => {
            if (
              typeof item === "object" &&
              item !== null &&
              "msg" in item &&
              typeof item.msg === "string"
            ) {
              return item.msg;
            }

            return null;
          })
          .filter((message): message is string => message !== null);

        if (messages.length > 0) {
          return messages.join(". ");
        }
      }
    }
  }

  return ERROR_MESSAGES.generic;
}

const PHOTO_ERROR_MESSAGES = {
  network:
    "Cannot reach Vaani. Check your internet connection and try uploading again.",
  tooLarge:
    "This photo is too large. Please choose a smaller image.",
  unsupported:
    "This image format is not supported. Please use JPG, PNG or WebP.",
  rateLimit:
    "Too many photo requests. Please wait a minute and try again.",
  unavailable:
    "Photo diagnosis is temporarily unavailable. Please try again later.",
  generic:
    "Unable to analyse this photo. Please try again.",
};

export function getPhotoErrorMessage(error: unknown): string {
  if (!axios.isAxiosError<unknown>(error)) {
    return PHOTO_ERROR_MESSAGES.generic;
  }

  if (
    error.code === "ERR_NETWORK" ||
    error.code === "ECONNABORTED" ||
    error.code === "ETIMEDOUT"
  ) {
    return PHOTO_ERROR_MESSAGES.network;
  }

  const status = error.response?.status;

  if (status === 413) return PHOTO_ERROR_MESSAGES.tooLarge;
  if (status === 415) return PHOTO_ERROR_MESSAGES.unsupported;
  if (status === 429) return PHOTO_ERROR_MESSAGES.rateLimit;
  if (status === 503) return PHOTO_ERROR_MESSAGES.unavailable;

  return getErrorMessage(error);
}
