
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

function getServiceRequest(service: string) {
  return (
    SERVICE_REQUESTS[service] ??
    `I need ${SERVICE_LABELS[service] ?? service.replaceAll("_", " ")}`
  );
}

function addKnownDetails(
  text: string,
  city: string | null,
  time: string | null,
) {
  let message = text;

  if (!isMissing(city)) {
    message += ` in ${city}`;
  }

  if (!isMissing(time)) {
    const normalizedTime = time!.trim().toLowerCase();
    message += normalizedTime.startsWith("this ")
      ? ` ${normalizedTime}`
      : ` this ${normalizedTime}`;
  }

  return message;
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
      text: addKnownDetails(
        getServiceRequest(service),
        request.city,
        request.time_window,
      ),
    }));
  } else if (isMissing(request.city)) {
    options = SUPPORTED_CITIES.map((city) => ({
      label: city,
      value: city,
      text: addKnownDetails(
        getServiceRequest(request.service),
        city,
        request.time_window,
      ),
    }));
  } else if (
    isMissing(request.time_window) &&
    request.urgency !== "emergency"
  ) {
    options = TIME_OPTIONS.map((time) => ({
      label: time,
      value: time.toLowerCase(),
      text: addKnownDetails(
        getServiceRequest(request.service),
        request.city,
        time.toLowerCase(),
      ),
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
