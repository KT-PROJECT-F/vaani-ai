import { beforeEach, describe, expect, it, vi } from "vitest";

const { post } = vi.hoisted(() => ({
  post: vi.fn(),
}));

vi.mock("axios", () => ({
  default: {
    create: vi.fn(() => ({ post })),
    isAxiosError: (error: unknown) =>
      typeof error === "object" &&
      error !== null &&
      "isAxiosError" in error &&
      (error as { isAxiosError?: boolean }).isAxiosError === true,
  },
}));

import { sendImage, sendVoice } from "./client";

describe("sendVoice", () => {
  beforeEach(() => {
    post.mockReset();
  });

  it("sends audio with the current session ID", async () => {
    post.mockResolvedValue({
      data: { session_id: "voice-session-1" },
    });

    const audio = new Blob(["audio data"], { type: "audio/webm" });

    await sendVoice(audio, "existing-session");

    expect(post).toHaveBeenCalledTimes(1);
    expect(post).toHaveBeenCalledWith(
      "/voice",
      expect.any(FormData),
    );

    const formData = post.mock.calls[0][1] as FormData;

    expect(formData.get("session_id")).toBe("existing-session");
    expect(formData.get("file")).toBeInstanceOf(File);
  });

  it("does not send a session ID when none exists", async () => {
    post.mockResolvedValue({
      data: { session_id: "new-session" },
    });

    const audio = new Blob(["audio data"], { type: "audio/webm" });

    await sendVoice(audio, null);

    expect(post).toHaveBeenCalledTimes(1);

    const formData = post.mock.calls[0][1] as FormData;

    expect(formData.has("session_id")).toBe(false);
  });

  it("retries once without the session ID after a 404", async () => {
    const error = {
      isAxiosError: true,
      response: { status: 404 },
    };

    post
      .mockRejectedValueOnce(error)
      .mockResolvedValueOnce({
        data: { session_id: "new-session" },
      });

    const audio = new Blob(["audio data"], { type: "audio/webm" });

    const result = await sendVoice(audio, "unknown-session");

    expect(result.session_id).toBe("new-session");
    expect(post).toHaveBeenCalledTimes(2);

    const firstForm = post.mock.calls[0][1] as FormData;
    const secondForm = post.mock.calls[1][1] as FormData;

    expect(firstForm.get("session_id")).toBe("unknown-session");
    expect(secondForm.has("session_id")).toBe(false);
  });

  it("does not retry when the error is not a 404", async () => {
    const error = {
      isAxiosError: true,
      response: { status: 500 },
    };

    post.mockRejectedValue(error);

    const audio = new Blob(["audio data"], { type: "audio/webm" });

    await expect(sendVoice(audio, "existing-session")).rejects.toBe(error);

    expect(post).toHaveBeenCalledTimes(1);
  });
});

describe("sendImage", () => {
  beforeEach(() => {
    post.mockReset();
  });

  it("sends an image and note as multipart form data", async () => {
    post.mockResolvedValue({
      data: {
        service: "plumber",
        problem: "Leaking water pipe",
        hazard: false,
        confidence: 0.95,
      },
    });

    const file = new File(["image data"], "pipe.png", {
      type: "image/png",
    });

    const result = await sendImage(file, "Water leaking under sink");

    expect(post).toHaveBeenCalledWith(
      "/image",
      expect.any(FormData),
    );

    const formData = post.mock.calls[0][1] as FormData;

    expect(formData.get("file")).toBe(file);
    expect(formData.get("note")).toBe("Water leaking under sink");
    expect(result.service).toBe("plumber");
    expect(result.problem).toBe("Leaking water pipe");
    expect(result.hazard).toBe(false);
  });

  it("does not include an empty note", async () => {
    post.mockResolvedValue({
      data: {
        service: "electrician",
        problem: "Damaged wiring",
        hazard: true,
        confidence: 0.9,
      },
    });

    const file = new File(["image data"], "wiring.jpg", {
      type: "image/jpeg",
    });

    await sendImage(file, "   ");

    const formData = post.mock.calls[0][1] as FormData;

    expect(formData.get("file")).toBe(file);
    expect(formData.has("note")).toBe(false);
  });

  it("propagates image upload errors", async () => {
    const error = new Error("Image upload failed");
    post.mockRejectedValue(error);

    const file = new File(["image data"], "photo.png", {
      type: "image/png",
    });

    await expect(sendImage(file, "Help")).rejects.toBe(error);
    expect(post).toHaveBeenCalledTimes(1);
  });
});
