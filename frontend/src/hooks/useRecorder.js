import { useCallback, useEffect, useRef, useState } from "react";

const configuredMaxDuration = Number(import.meta.env.VITE_MAX_AUDIO_DURATION_SECONDS);
const DEFAULT_MAX_DURATION_SECONDS = 300;

function getRecorderOptions() {
  const candidates = [
    "audio/webm;codecs=opus",
    "audio/webm",
    "audio/mp4",
    "audio/ogg",
  ];
  if (!window.MediaRecorder?.isTypeSupported) return null;
  const mimeType = candidates.find((candidate) =>
    window.MediaRecorder.isTypeSupported(candidate)
  );
  return mimeType ? { mimeType } : null;
}

export default function useRecorder(maxDurationSeconds = configuredMaxDuration || DEFAULT_MAX_DURATION_SECONDS) {
  const [status, setStatus] = useState("idle");
  const [durationSeconds, setDurationSeconds] = useState(0);
  const [audioBlob, setAudioBlob] = useState(null);
  const [audioUrl, setAudioUrl] = useState("");
  const [error, setError] = useState("");
  const recorderRef = useRef(null);
  const streamRef = useRef(null);
  const chunksRef = useRef([]);
  const timerRef = useRef(null);
  const segmentStartedAtRef = useRef(0);
  const elapsedMillisecondsRef = useRef(0);
  const objectUrlRef = useRef("");
  const recordingIdRef = useRef(0);

  const stopTimer = useCallback(() => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (segmentStartedAtRef.current) {
      elapsedMillisecondsRef.current += Date.now() - segmentStartedAtRef.current;
      segmentStartedAtRef.current = 0;
    }
    setDurationSeconds(Math.floor(elapsedMillisecondsRef.current / 1000));
  }, []);

  const stop = useCallback(() => {
    stopTimer();
    const recorder = recorderRef.current;
    if (recorder && recorder.state !== "inactive") {
      setStatus("processing");
      recorder.stop();
    }
  }, [stopTimer]);

  const startTimer = useCallback(() => {
    segmentStartedAtRef.current = Date.now();
    timerRef.current = window.setInterval(() => {
      const elapsedMilliseconds =
        elapsedMillisecondsRef.current + Date.now() - segmentStartedAtRef.current;
      const elapsedSeconds = Math.floor(elapsedMilliseconds / 1000);
      setDurationSeconds(Math.min(elapsedSeconds, maxDurationSeconds));
      if (elapsedMilliseconds >= maxDurationSeconds * 1000) stop();
    }, 250);
  }, [maxDurationSeconds, stop]);

  const start = useCallback(async () => {
    setError("");
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      setError("Voice recording is not supported in this browser. Please use text input.");
      return;
    }
    const recorderOptions = getRecorderOptions();
    if (!recorderOptions) {
      setError("This browser does not support a compatible audio format. Please use text input.");
      return;
    }

    setStatus("requesting");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      chunksRef.current = [];
      elapsedMillisecondsRef.current = 0;
      setDurationSeconds(0);
      setAudioBlob(null);
      if (objectUrlRef.current) URL.revokeObjectURL(objectUrlRef.current);
      objectUrlRef.current = "";
      setAudioUrl("");

      const recordingId = ++recordingIdRef.current;
      const recorder = new window.MediaRecorder(stream, recorderOptions);
      recorderRef.current = recorder;
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunksRef.current.push(event.data);
      };
      recorder.onerror = () => {
        setError("Recording failed. Please try again.");
        stop();
      };
      recorder.onstop = () => {
        stream.getTracks().forEach((track) => track.stop());
        if (streamRef.current === stream) streamRef.current = null;
        recorderRef.current = null;
        if (recordingId !== recordingIdRef.current) return;
        if (elapsedMillisecondsRef.current < 1000) {
          chunksRef.current = [];
          setAudioBlob(null);
          setAudioUrl("");
          setError("That recording was too short. Please record for at least 1 second.");
          setStatus("idle");
          return;
        }
        const blob = new Blob(chunksRef.current, {
          type: recorder.mimeType || "audio/webm",
        });
        if (blob.size > 0) {
          const url = URL.createObjectURL(blob);
          objectUrlRef.current = url;
          setAudioBlob(blob);
          setAudioUrl(url);
        } else {
          setError("We could not hear anything, please try again.");
          setStatus("idle");
          return;
        }
        setStatus("ready");
      };
      recorder.start();
      setStatus("recording");
      startTimer();
    } catch (recordingError) {
      streamRef.current?.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
      setStatus("idle");
      if (recordingError.name === "NotAllowedError" || recordingError.name === "SecurityError") {
        setError("Microphone permission was denied. Allow microphone access and try again.");
      } else if (
        recordingError.name === "NotFoundError" ||
        recordingError.name === "DevicesNotFoundError"
      ) {
        setError("No microphone was found. Connect a microphone and try again.");
      } else {
        setError("Could not start the microphone. Check your device and try again.");
      }
    }
  }, [startTimer, stop]);

  const pause = useCallback(() => {
    const recorder = recorderRef.current;
    if (!recorder || recorder.state !== "recording") return;
    stopTimer();
    recorder.pause();
    setStatus("paused");
  }, [stopTimer]);

  const resume = useCallback(() => {
    const recorder = recorderRef.current;
    if (!recorder || recorder.state !== "paused") return;
    recorder.resume();
    setStatus("recording");
    startTimer();
  }, [startTimer]);

  const reset = useCallback(() => {
    recordingIdRef.current += 1;
    stopTimer();
    const recorder = recorderRef.current;
    if (recorder && recorder.state !== "inactive") recorder.stop();
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    recorderRef.current = null;
    chunksRef.current = [];
    elapsedMillisecondsRef.current = 0;
    setDurationSeconds(0);
    setAudioBlob(null);
    setError("");
    setStatus("idle");
    if (objectUrlRef.current) URL.revokeObjectURL(objectUrlRef.current);
    objectUrlRef.current = "";
    setAudioUrl("");
  }, [stopTimer]);

  useEffect(
    () => () => {
      recordingIdRef.current += 1;
      if (timerRef.current !== null) window.clearInterval(timerRef.current);
      const recorder = recorderRef.current;
      if (recorder && recorder.state !== "inactive") recorder.stop();
      streamRef.current?.getTracks().forEach((track) => track.stop());
      if (objectUrlRef.current) URL.revokeObjectURL(objectUrlRef.current);
    },
    []
  );

  return {
    status,
    durationSeconds,
    audioBlob,
    audioUrl,
    error,
    start,
    stop,
    pause,
    resume,
    reset,
    maxDurationSeconds,
  };
}
