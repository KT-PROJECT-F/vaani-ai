import { useEffect, useRef, useState } from "react";

export function useRecorder(onStop?: (audio: Blob) => void) {
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);

  const recorder = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);
  const stopPromise = useRef<Promise<Blob> | null>(null);
  const elapsed = useRef(0);
  const onStopRef = useRef(onStop);

  onStopRef.current = onStop;

  function clearTimer() {
    if (timer.current !== null) {
      clearInterval(timer.current);
      timer.current = null;
    }
  }

  async function start() {
    let stream: MediaStream | null = null;

    try {
      if (
        typeof MediaRecorder === "undefined" ||
        !navigator.mediaDevices?.getUserMedia
      ) {
        throw new DOMException("Recording is not supported in this browser.", "NotSupportedError");
      }

      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(stream);

      chunks.current = [];
      stopPromise.current = null;
      elapsed.current = 0;

      setSeconds(0);

      rec.ondataavailable = (event) => chunks.current.push(event.data);
      rec.start();

      recorder.current = rec;
      setRecording(true);

      timer.current = setInterval(() => {
        elapsed.current += 1;
        setSeconds(elapsed.current);

        if (elapsed.current >= 60) {
          void stop();
        }
      }, 1000);
    } catch (error) {
      clearTimer();
      setRecording(false);
      recorder.current = null;

      stream?.getTracks().forEach((track) => track.stop());

      throw error;
    }
  }

  function stop(): Promise<Blob> {
    if (stopPromise.current) return stopPromise.current;

    clearTimer();
    const rec = recorder.current;

    if (!rec || rec.state === "inactive") {
      setRecording(false);
      return Promise.resolve(new Blob());
    }

    setRecording(false);

    stopPromise.current = new Promise((resolve) => {
      rec.onstop = () => {
        rec.stream.getTracks().forEach((track) => track.stop());
        const audio = new Blob(chunks.current, { type: "audio/webm" });
        onStopRef.current?.(audio);
        resolve(audio);
      };
      rec.stop();
    });

    return stopPromise.current;
  }

  useEffect(() => {
    return () => {
      clearTimer();
      const rec = recorder.current;

      if (rec && rec.state !== "inactive") {
        rec.stop();
        rec.stream.getTracks().forEach((track) => track.stop());
      }
    };
  }, []);

  return { recording, seconds, start, stop };
}