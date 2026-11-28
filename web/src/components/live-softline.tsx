"use client";

import { ArrowUpRight, ImagePlus, MonitorUp, Square } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";

export const softlineAccountUrl = "https://lk.softline.ru/";

type CabinetSource =
  | { kind: "live"; stream: MediaStream }
  | { kind: "image"; url: string };

function release(source: CabinetSource | null) {
  if (source?.kind === "live") source.stream.getTracks().forEach((track) => track.stop());
  if (source?.kind === "image") URL.revokeObjectURL(source.url);
}

export function LiveSoftline({ children }: { children: ReactNode }) {
  const [source, setSource] = useState<CabinetSource | null>(null);
  const [message, setMessage] = useState("");
  const [connecting, setConnecting] = useState(false);
  const [position, setPosition] = useState(100);
  const [cardsVisible, setCardsVisible] = useState(true);
  const current = useRef<CabinetSource | null>(null);
  const request = useRef(0);
  const video = useRef<HTMLVideoElement>(null);
  const imageInput = useRef<HTMLInputElement>(null);

  useEffect(() => () => {
    request.current += 1;
    release(current.current);
    current.current = null;
  }, []);

  useEffect(() => {
    if (source?.kind !== "live" || !video.current) return;
    const element = video.current;
    const [track] = source.stream.getVideoTracks();
    element.srcObject = source.stream;
    const ended = () => {
      if (current.current !== source) return;
      release(source);
      current.current = null;
      setSource(null);
      setMessage("Трансляция завершилась. Можно подключить окно снова.");
    };
    track?.addEventListener("ended", ended);
    if (track?.readyState === "ended") ended();
    return () => {
      track?.removeEventListener("ended", ended);
      element.srcObject = null;
    };
  }, [source]);

  function replace(next: CabinetSource | null) {
    release(current.current);
    current.current = next;
    setSource(next);
    setMessage("");
  }

  async function connect() {
    if (!navigator.mediaDevices?.getDisplayMedia) {
      setMessage("В этом браузере недоступен показ окна. Откройте стенд в настольном браузере или выберите скриншот главной ЛК.");
      return;
    }

    const attempt = ++request.current;
    setMessage("");
    setConnecting(true);
    try {
      const stream = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: false });
      if (attempt !== request.current) {
        release({ kind: "live", stream });
        return;
      }
      replace({ kind: "live", stream });
    } catch (failure) {
      if (attempt !== request.current) return;
      setMessage(failure instanceof DOMException && failure.name === "NotAllowedError"
        ? "Показ окна отменён или заблокирован браузером. Попробуйте ещё раз или выберите скриншот."
        : "Не удалось показать окно. Попробуйте ещё раз или выберите скриншот.");
    } finally {
      if (attempt === request.current) setConnecting(false);
    }
  }

  function showScreenshot(file?: File) {
    if (!file) return;
    if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
      setMessage("Выберите скриншот в формате PNG, JPEG или WebP.");
      return;
    }
    request.current += 1;
    setConnecting(false);
    replace({ kind: "image", url: URL.createObjectURL(file) });
  }

  return <div className="live-cabinet">
    <div className="live-cabinet-tools">
      {source ? <Button type="button" size="sm" variant="outline" onClick={() => replace(null)}>
        <Square /> {source.kind === "live" ? "Остановить показ" : "Убрать скриншот"}
      </Button> : <>
        <Button size="sm" variant="outline" nativeButton={false}
          render={<a href={softlineAccountUrl} target="_blank" rel="noopener noreferrer" />}>
          Открыть ЛК Softline <ArrowUpRight />
        </Button>
        <Button type="button" size="sm" disabled={connecting} onClick={() => void connect()}>
          <MonitorUp /> {connecting ? "Выбор окна…" : "Показать вкладку или окно"}
        </Button>
        <Button type="button" size="sm" variant="outline" onClick={() => imageInput.current?.click()}>
          <ImagePlus /> Выбрать скриншот
        </Button>
      </>}
      {source && <div className="live-cabinet-placement">
        {cardsVisible && <label>
          <span>Положение блока</span>
          <input type="range" min={0} max={100} value={position} onChange={(event) => setPosition(Number(event.target.value))} />
        </label>}
        <Button type="button" variant="ghost" size="sm" onClick={() => setCardsVisible(!cardsVisible)}>
          {cardsVisible ? "Скрыть карточки" : "Показать карточки"}
        </Button>
      </div>}
      <input ref={imageInput} type="file" accept="image/png,image/jpeg,image/webp" className="sr-only" tabIndex={-1}
        aria-label="Скриншот главной Softline" onChange={(event) => {
          showScreenshot(event.currentTarget.files?.[0]);
          event.currentTarget.value = "";
        }} />
    </div>
    {message && <p className="live-cabinet-message" role="status">{message}</p>}
    {source ? <div className="live-cabinet-stage">
      {source.kind === "live" ?
        <video ref={video} autoPlay muted playsInline aria-label="Живой просмотр кабинета Softline" /> :
        <img src={source.url} alt="Скриншот кабинета Softline"
          onError={() => { replace(null); setMessage("Файл не открылся. Выберите другой скриншот."); }} />}
      {cardsVisible && <div className="live-cabinet-cards" style={{ top: `${position}%`, transform: `translateY(-${position}%)` }}>
        <span className="live-cabinet-label">{source.kind === "live" ? "Демоблок Sirius" : "Демоблок Sirius на скриншоте"}</span>
        {children}
      </div>}
    </div> : <div className="live-cabinet-empty">
      <MonitorUp size={24} aria-hidden />
      <h3>Оригинальный кабинет Softline</h3>
      <p>Войдите в тестовый кабинет и откройте его главную. Затем выберите это окно в браузере. Здесь появится страница с демоблоком Sirius поверх неё.</p>
    </div>}
  </div>;
}
