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

const SERVICE_REQUESTS: Record<string, string> = {
  plumber: "I need a plumber",
  electrician: "I need an electrician",
  water_tanker: "I need a water tanker",
  ac_repair: "I need AC repair",
  carpenter: "I need a carpenter",
  house_cleaning: "I need house cleaning",
  pest_control: "I need pest control",
  appliance_repair: "I need appliance repair",
  ro_service: "I need RO service",
  painter: "I need a painter",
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
  let options: { label: string; value: string; text: string }[] = [];

  if (isMissing(request.service)) {
    options = SUPPORTED_SERVICES.map((service) => ({
      label: SERVICE_LABELS[service] ?? service,
      value: service,
      text: SERVICE_REQUESTS[service] ?? `I need ${service}`,
    }));
  } else if (isMissing(request.city)) {
    options = SUPPORTED_CITIES.map((city) => ({
      label: city,
      value: city,
      text: `${request.service} in ${city}`,
    }));
  } else if (isMissing(request.time_window)) {
    options = TIME_OPTIONS.map((time) => ({
      label: time,
      value: time.toLowerCase(),
      text: `${request.service} in ${request.city} this ${time.toLowerCase()}`,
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
          onClick={() => onSelect(option.text)}
        >
          {option.label}
        </Button>
      ))}
    </div>
  );
}