import { useEffect, useRef, useState } from "react";

interface PhotoPickerProps {
  onSubmit: (file: File, note: string) => void;
  disabled?: boolean;
}

const MAX_FILE_SIZE = 5 * 1024 * 1024;
const MAX_NOTE_LENGTH = 500;

const ACCEPTED_TYPES = [
  "image/jpeg",
  "image/png",
  "image/webp",
];

export function PhotoPicker({
  onSubmit,
  disabled = false,
}: PhotoPickerProps) {
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");

  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    return () => {
      if (previewUrl) {
        URL.revokeObjectURL(previewUrl);
      }
    };
  }, [previewUrl]);

  const handleFileChange = (
    event: React.ChangeEvent<HTMLInputElement>,
  ) => {
    const selectedFile = event.target.files?.[0];

    if (!selectedFile) return;

    setError("");

    if (!ACCEPTED_TYPES.includes(selectedFile.type)) {
      setFile(null);
      setPreviewUrl(null);
      setError("Please select a JPEG, PNG, or WebP image.");
      event.target.value = "";
      return;
    }

    if (selectedFile.size > MAX_FILE_SIZE) {
      setFile(null);
      setPreviewUrl(null);
      setError("Image must be 5 MB or smaller.");
      event.target.value = "";
      return;
    }

    setFile(selectedFile);
    setPreviewUrl(URL.createObjectURL(selectedFile));
  };

  const handleRemove = () => {
    setFile(null);
    setPreviewUrl(null);
    setNote("");
    setError("");

    if (inputRef.current) {
      inputRef.current.value = "";
    }
  };

  const handleSubmit = () => {
    if (!file || error || disabled) return;

    onSubmit(file, note.trim());
  };

  return (
    <section className="max-h-[55dvh] space-y-3 overflow-y-auto overscroll-contain rounded-xl border border-slate-200 bg-white p-3">
      <label htmlFor="photo-picker" className="block font-medium">
        Upload a photo
      </label>

      <input
        ref={inputRef}
        id="photo-picker"
        type="file"
        accept="image/jpeg,image/png,image/webp"
        capture="environment"
        onChange={handleFileChange}
        disabled={disabled}
        className="max-w-full text-sm"
      />

      {error && (
        <p role="alert" className="text-sm text-red-600">
          {error}
        </p>
      )}

      {previewUrl && (
        <div className="space-y-2">
          <img
            src={previewUrl}
            alt="Selected photo preview"
            className="max-h-32 w-full rounded-lg object-contain"
          />

          <button
            type="button"
            onClick={handleRemove}
            disabled={disabled}
            className="rounded border px-3 py-2 disabled:opacity-50"
          >
            Remove
          </button>
        </div>
      )}

      <label htmlFor="photo-note" className="block font-medium">
        Optional note
      </label>

      <textarea
        id="photo-note"
        value={note}
        onChange={(event) => setNote(event.target.value)}
        placeholder="Describe the problem..."
        maxLength={MAX_NOTE_LENGTH}
        disabled={disabled}
        className="w-full rounded border p-2"
      />

      <p className="text-right text-xs text-slate-500">
        {note.length}/{MAX_NOTE_LENGTH} characters
      </p>

      <div className="sticky bottom-0 bg-white py-1">
        <button
          type="button"
          onClick={handleSubmit}
          disabled={!file || Boolean(error) || disabled}
          className="w-full rounded bg-blue-600 px-4 py-3 font-medium text-white disabled:opacity-50"
        >
          {disabled ? "Sending..." : "Send"}
        </button>
      </div>
    </section>
  );
}