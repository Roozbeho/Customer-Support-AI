import { Alert, Button, Card } from "antd";
import { useEffect, useRef, useState } from "react";
import { z } from "zod";
import { describeFailure } from "../../api/client";
import { useSession } from "../../auth/SessionContext";
import { digits } from "../../i18n/display";

type Seek = { target: number; revision: number };

export default function RecordingPlayer({
  callId,
  seek,
  onTime,
}: {
  callId: string;
  seek?: Seek;
  onTime: (value: number) => void;
}) {
  const { api, onLogout } = useSession();
  const [player] = useState(() => crypto.randomUUID());
  const path = `/api/v1/calls/${callId}/audio`;
  const url = `${path}?player=${player}`;
  const sessionUrl = `${path}/session?player=${player}`;
  const flight = useRef<Promise<void> | null>(null);
  const playIntent = useRef(false);
  const position = useRef(0);
  const lastAudio = useRef<HTMLAudioElement>(null);
  const video = useRef<HTMLAudioElement>(null);
  const grant = useRef(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const lifecycle = useRef<AbortController | null>(null);
  const resume = useRef<number | null>(null);
  const retried = useRef(false);
  const [enabled, setEnabled] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  useEffect(() => {
    const control = new AbortController();
    lifecycle.current = control;
    let releasing: Promise<unknown> | undefined;
    function release(cleanupApi = api) {
      return (releasing ??= revoke(cleanupApi));
    }
    async function revoke(cleanupApi: typeof api) {
      control.abort();
      if (timer.current) clearTimeout(timer.current);
      const element = lastAudio.current;
      if (element) {
        element.pause();
        element.removeAttribute("src");
        element.load();
      }
      await flight.current;
      if (!grant.current) return;
      grant.current = false;
      await cleanupApi(sessionUrl, { method: "DELETE", keepalive: true });
    }
    const remove = onLogout(release);
    return () => {
      remove();
      void release().catch(() => undefined);
    };
  }, [api, onLogout, sessionUrl]);

  useEffect(() => {
    if (seek && video.current && video.current.readyState > 0) {
      video.current.currentTime = seek.target / 1000;
    }
  }, [seek]);

  function mint(reload = false): Promise<void> {
    const signal = lifecycle.current?.signal;
    if (!signal || signal.aborted) return Promise.resolve();
    if (flight.current) {
      return reload ? flight.current.then(() => mint(true)) : flight.current;
    }
    const element = video.current;
    if (!grant.current || reload) setBusy(true);
    setError(undefined);
    flight.current = (async () => {
      try {
        const response = await api(sessionUrl, { method: "POST" });
        grant.current = true;
        if (signal.aborted) return;
        const session = z
          .object({ expires_in: z.number().int().min(1).max(120) })
          .parse(response);
        if (timer.current) clearTimeout(timer.current);
        timer.current = setTimeout(
          () => {
            if (video.current && !video.current.paused && !video.current.ended)
              void mint();
          },
          Math.max(1000, (session.expires_in - 10) * 1000),
        );
        setEnabled(true);
        if (reload && element) {
          resume.current = position.current;
          element.load();
        }
      } catch (failure) {
        if (!signal.aborted) {
          setError(describeFailure(failure));
          setEnabled(false);
        }
      } finally {
        flight.current = null;
        if (!signal.aborted) setBusy(false);
      }
    })();
    return flight.current;
  }

  return (
    <Card>
      <h2>صدای ضبط‌شده</h2>
      {error && (
        <Alert
          showIcon
          type="warning"
          title={error}
          description="متن تماس همچنان قابل بررسی است."
        />
      )}
      {!enabled ? (
        <Button
          aria-label="آماده‌سازی پخش"
          loading={busy}
          onClick={() => {
            retried.current = false;
            void mint();
          }}
        >
          آماده‌سازی پخش
        </Button>
      ) : (
        <>
          <audio
            ref={(element) => {
              video.current = element;
              if (element) lastAudio.current = element;
            }}
            className="audio-player"
            controls
            preload="metadata"
            aria-label="پخش صدای تماس"
            src={url}
            onLoadedMetadata={(event) => {
              const target = resume.current ?? (seek ? seek.target / 1000 : 0);
              event.currentTarget.currentTime = Math.min(
                target,
                event.currentTarget.duration || target,
              );
              const recovered = resume.current !== null;
              resume.current = null;
              if (recovered && playIntent.current) {
                void event.currentTarget.play().catch(() => undefined);
              }
            }}
            onPlay={() => {
              playIntent.current = true;
              void mint();
            }}
            onPause={() => {
              if (!retried.current) playIntent.current = false;
            }}
            onCanPlay={() => {
              retried.current = false;
            }}
            onTimeUpdate={(event) => {
              if (event.currentTarget.readyState > 0)
                position.current = event.currentTarget.currentTime;
              onTime(position.current * 1000);
            }}
            onError={() => {
              if (retried.current) {
                setError("مرورگر نتوانست فایل را پخش کند.");
                setEnabled(false);
              } else {
                retried.current = true;
                void mint(true);
              }
            }}
          />
          <label className="playback-speed">
            سرعت پخش{" "}
            <select
              defaultValue="1"
              onChange={(event) => {
                if (video.current)
                  video.current.playbackRate = Number(
                    event.currentTarget.value,
                  );
              }}
            >
              {[0.75, 1, 1.25, 1.5, 2].map((speed) => (
                <option key={speed} value={speed}>
                  {digits(speed)}×
                </option>
              ))}
            </select>
          </label>
        </>
      )}
    </Card>
  );
}
