// Mirrors backend/app/schemas/api.py. Update both together.

export type Language = "en" | "te" | "hi" | "mixed";
export type Urgency = "emergency" | "today" | "flexible";

export interface ServiceRequest {
  service: string;
  problem: string;
  urgency: Urgency;
  city: string | null;
  area: string | null;
  time_window: string | null;
}

export interface ChatRequest {
  message: string;
  session_id?: string | null;
}

export interface ChatResponse {
  reply: string;
  session_id: string | null;
  language: Language;
  request: ServiceRequest;
  safety_steps: string[];
  price_range: [number, number] | null;
}

export interface ImageDiagnosisResponse {
  service: string;
  problem: string;
  hazard: boolean;
  confidence: number;
}

export interface VoiceResponse extends ChatResponse {
  transcript: string;
  stt_provider: string;
  stt_confidence: number | null;
  stt_language: string | null;
  reply_audio_base64: string | null;
  timings_ms?: Record<string, number> | null;
}

export interface ImageResponse {
  service: string;
  problem: string;
  hazard: boolean;
  confidence: number;
}

export interface Provider {
  id: number;
  name: string;
  service_code: string;
  city: string;
  area: string;
  rating: number;
  price_min: number;
  price_max: number;
}

export interface ProviderSlot {
  slot_id: number;
  starts_at: string;
  ends_at: string;
}

export interface CreateBookingRequest {
  provider_id: number;
  slot_id: number;
  service: string;
  city: string;
  area?: string | null;
  problem: string;
  urgency: Urgency;
  session_id?: string | null;
}

export interface BookingResponse {
  booking_id: number;
  status: string;
  provider: Provider;
  slot: ProviderSlot;
}
