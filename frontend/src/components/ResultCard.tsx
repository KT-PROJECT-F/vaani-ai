
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import type { ChatResponse, VoiceResponse } from "../api/types";
import { ProviderList } from "./ProviderList";

const urgencyStyle: Record<string, string> = {
  emergency: "bg-red-100 text-red-800",
  today: "bg-amber-100 text-amber-800",
  flexible: "bg-emerald-100 text-emerald-800",
};

export function ResultCard({
  result,
  transcript,
}: {
  result: ChatResponse | VoiceResponse;
  transcript?: string;
}) {
  const r = result.request;

  const replyAudioBase64 =
    "reply_audio_base64" in result
      ? result.reply_audio_base64
      : undefined;

  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [isPlaying, setIsPlaying] = useState(false);

  useEffect(() => {
    return () => {
      audioRef.current?.pause();
      audioRef.current = null;
    };
  }, []);

  function toggleReplyAudio() {
    if (isPlaying) {
      audioRef.current?.pause();

      if (audioRef.current) {
        audioRef.current.currentTime = 0;
      }

      audioRef.current = null;
      setIsPlaying(false);
      return;
    }

    if (!replyAudioBase64) return;

    const audio = new Audio(
      `data:audio/mpeg;base64,${replyAudioBase64}`,
    );

    audioRef.current = audio;

    audio.onended = () => {
      if (audioRef.current === audio) {
        audioRef.current = null;
        setIsPlaying(false);
      }
    };

    setIsPlaying(true);

    void audio.play().catch(() => {
      if (audioRef.current === audio) {
        audioRef.current = null;
        setIsPlaying(false);
      }
    });
  }

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      {transcript && (
        <p className="mb-3 text-sm text-slate-500">
          You said: "{transcript}"
        </p>
      )}

      {/* Safety Alert */}
      {result.safety_steps.length > 0 && (
        <div
          role="alert"
          className="mb-4 rounded-lg border border-red-300 bg-red-50 p-4"
        >
          <h3 className="mb-2 font-bold text-red-800">
            Safety first
          </h3>

          <ul className="list-disc space-y-1 pl-5 text-sm text-red-700">
            {result.safety_steps.map((step, index) => (
              <li key={index}>{step}</li>
            ))}
          </ul>
        </div>
      )}

      {/* AI Reply */}
      <p className="whitespace-pre-line text-lg text-slate-900">
        {result.reply}
      </p>

      {/* Replay Audio Button */}
      {replyAudioBase64 && (
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="mt-3"
          onClick={toggleReplyAudio}
          aria-label={isPlaying ? "Stop reply audio" : "Play reply audio"}
        >
          {isPlaying ? "Stop" : "Play reply"}
        </Button>
      )}

      {/* Request Details */}
      <dl className="mt-4 grid grid-cols-2 gap-3 text-sm">
        <Field
          label="Service"
          value={r.service.replace("_", " ")}
        />

        <Field
          label="City"
          value={r.city ?? "?"}
        />

        <Field
          label="Area"
          value={r.area ?? "?"}
        />

        <Field
          label="When"
          value={r.time_window ?? "?"}
        />

        <div>
          <dt className="text-slate-500">Urgency</dt>

          <dd>
            <span
              className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                urgencyStyle[r.urgency] ?? "bg-slate-100 text-slate-800"
              }`}
            >
              {r.urgency}
            </span>
          </dd>
        </div>

        {result.price_range && (
          <Field
            label="Estimate"
            value={`Rs ${result.price_range[0]} to Rs ${result.price_range[1]}`}
          />
        )}
      </dl>

      {/* Detected Language */}
      <p className="mt-3 text-xs text-slate-400">
        Detected language: {result.language}
      </p>

      {/* Matching Providers */}
      <ProviderList
        service={r.service}
        city={r.city}
      />
    </div>
  );
}

function Field({
  label,
  value,
}: {
  label: string;
  value: string;
}) {
  return (
    <div>
      <dt className="text-slate-500">{label}</dt>
      <dd className="font-medium capitalize text-slate-800">
        {value}
      </dd>
    </div>
  );
}
