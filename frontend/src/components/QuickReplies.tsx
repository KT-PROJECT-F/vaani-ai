
import type { ServiceRequest } from "../api/types";
import {
  SUPPORTED_CITIES,
  SUPPORTED_SERVICES,
} from "../constants/businessRules";
import { Button } from "@/components/ui/button";

interface QuickRepliesProps {
  request: ServiceRequest;
  onSelect: (text: string) => void;
  disabled?: boolean;
}

const SERVICE_LABELS: Record<string, string> = {
  plumber: "Plumber",
  electrician: "Electrician",
  water_tanker: "Water Tanker",
  ac_repair: "AC Repair",
  carpenter: "Carpenter",
  house_cleaning: "House Cleaning",
  pest_control: "Pest Control",
  appliance_repair: "Appliance Repair",
  ro_service: "RO Service",
  painter: "Painter",
};

const TIME_OPTIONS = ["Morning", "Afternoon", "Evening"];

function isMissing(value: string | null | undefined) {
  return !value || value.trim().toLowerCase() === "unknown";
}

export function QuickReplies({
  request,
  onSelect,
  disabled = false,
}: QuickRepliesProps) {
  let options: { label: string; value: string }[] = [];

  if (isMissing(request.service)) {
    options = SUPPORTED_SERVICES.map((service) => ({
      label: SERVICE_LABELS[service] ?? service,
      value: SERVICE_LABELS[service] ?? service,
    }));
  } else if (isMissing(request.city)) {
    options = SUPPORTED_CITIES.map((city) => ({
      label: city,
      value: city,
    }));
  } else if (
    isMissing(request.time_window) &&
    request.urgency !== "emergency"
  ) {
    options = TIME_OPTIONS.map((time) => ({
      label: time,
      value: time,
    }));
  }

  if (options.length === 0) return null;

  return (
    <div
      role="group"
      aria-label="Quick replies"
      className="mt-3 flex flex-wrap gap-2"
    >
      {options.map((option) => (
        <Button
          key={option.value}
          type="button"
          variant="outline"
          size="sm"
          disabled={disabled}
          onClick={() => onSelect(option.value)}
        >
          {option.label}
        </Button>
      ))}
    </div>
  );
}