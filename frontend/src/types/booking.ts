import type { Urgency } from "../api/types";

export interface BookingPrefill {
  problem: string;
  urgency: Urgency;
  session_id: string | null;
}
