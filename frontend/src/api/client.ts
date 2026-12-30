import axios from "axios";
import type {
  BookingResponse,
  ChatRequest,
  ChatResponse,
  CreateBookingRequest,
  ImageDiagnosisResponse,
  Provider,
  ProviderSlot,
  VoiceResponse,
} from "./types";

// All API calls go through this file.
const api = axios.create({
  baseURL: `${import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000"}/api/v1`,
  timeout: 30_000,
});

export async function sendChat(
  request: ChatRequest,
): Promise<ChatResponse> {
  try {
    const { data } = await api.post<ChatResponse>("/chat", request);
    return data;
  } catch (error) {
    if (
      request.session_id &&
      axios.isAxiosError(error) &&
      error.response?.status === 404
    ) {
      // Retry once without the unknown session ID.
      const { data } = await api.post<ChatResponse>("/chat", {
        message: request.message,
      });
      return data;
    }

    throw error;
  }
}

export async function sendVoice(
  audio: Blob,
  sessionId?: string | null,
): Promise<VoiceResponse> {
  const createForm = (includeSession: boolean) => {
    const form = new FormData();
    form.append("file", audio, "request.webm");

    if (includeSession && sessionId) {
      form.append("session_id", sessionId);
    }

    return form;
  };

  try {
    const { data } = await api.post<VoiceResponse>(
      "/voice",
      createForm(true),
    );
    return data;
  } catch (error) {
    if (
      sessionId &&
      axios.isAxiosError(error) &&
      error.response?.status === 404
    ) {
      // Retry once without the unknown session ID.
      const { data } = await api.post<VoiceResponse>(
        "/voice",
        createForm(false),
      );
      return data;
    }

    throw error;
  }
}

export async function sendImage(
  file: File,
  note: string,
): Promise<ImageDiagnosisResponse> {
  const form = new FormData();
  form.append("file", file);

  const trimmedNote = note.trim();

  if (trimmedNote) {
    form.append("note", trimmedNote);
  }

  const { data } = await api.post<ImageDiagnosisResponse>(
    "/image",
    form,
  );

  return data;
}

export async function getProviders(
  service: string,
  city: string,
  limit?: number,
): Promise<Provider[]> {
  const { data } = await api.get<Provider[]>("/providers", {
    params: { service, city, ...(limit !== undefined ? { limit } : {}) },
  });
  return data;
}

export async function getProviderSlots(
  providerId: number,
): Promise<ProviderSlot[]> {
  const { data } = await api.get<ProviderSlot[]>(
    `/providers/${providerId}/slots`,
  );
  return data;
}

export async function createBooking(
  request: CreateBookingRequest,
): Promise<BookingResponse> {
  const { data } = await api.post<BookingResponse>(
    "/bookings",
    request,
  );
  return data;
}

export async function cancelBooking(
  bookingId: number,
): Promise<BookingResponse> {
  const { data } = await api.post<BookingResponse>(
    `/bookings/${bookingId}/cancel`,
  );
  return data;
}
