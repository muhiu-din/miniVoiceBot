"use client";
import { useEffect, useRef, type RefObject } from "react";
type Meters = { mic?: AnalyserNode; output?: AnalyserNode; cut?: number };
export function VoiceVisualizer({ status, meters }: { status: string; meters?: RefObject<Meters> }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const levels = useRef(new Float32Array(97));
  useEffect(() => {
    const el = canvas.current!,
      ctx = el.getContext("2d");
    if (!ctx) return;
    const reduce = matchMedia("(prefers-reduced-motion: reduce)");
    const scheme = matchMedia("(prefers-color-scheme: dark)");
    const pcm = new Float32Array(1024),
      bars = levels.current;
    let w = 0,
      h = 0,
      frame = 0,
      previous = 0,
      base = "",
      accent = "",
      ink = "";
    const print = status === "print",
      speaking = status === "Speaking",
      thinking = status === "Thinking";
    const listening = status === "Listening" || status === "Speech detected";
    const waiting = /Connecting|Reconnecting|Preparing|Authenticating|Initializing|Waiting/.test(status);
    function draw(time: number) {
      if (!ctx || document.hidden) return;
      if (time - previous < 31 && previous !== 0) {
        frame = requestAnimationFrame(draw);
        return;
      }
      previous = time;
      const audio = meters?.current;
      const tap = speaking ? audio?.output : listening ? audio?.mic : undefined;
      const cut = time - (audio?.cut ?? -1000) < 175;
      if (tap) tap.getFloatTimeDomainData(pcm);
      ctx.clearRect(0, 0, w, h);
      const count = w < 460 ? 65 : 97,
        step = w / count;
      ctx.lineCap = "round";
      ctx.lineWidth = Math.min(4.5, step * 0.48);
      let moving = false;
      for (let i = 0; i < count; i++) {
        const x = i / (count - 1),
          m = Math.sin(Math.PI * x),
          t = time * 0.003;
        const envelope = 0.09 + 0.91 * m * m;
        let target = 0;
        if (print)
          target =
            (0.09 + 0.91 * Math.pow(Math.sin(x * 6.28), 4)) *
            (0.84 + 0.16 * Math.cos(i * 1.8)) *
            Math.pow(m, 0.55);
        else if (!cut && tap) {
          let energy = 0;
          for (let k = 0; k < 32; k++) energy += pcm[i * 10 + k] ** 2;
          target = envelope * Math.min(0.96, Math.sqrt(energy / 32) * (speaking ? 5 : 9));
        } else if (thinking || waiting) {
          target =
            (thinking ? 0.38 : 0.21) *
            envelope *
            Math.pow((1 + Math.cos(x * 10 - t * (thinking ? 1.2 : 0.8))) / 2, 3);
        } else if (status === "Ready") target = envelope * (0.025 + 0.045 * Math.sin(i * 0.22) ** 2);
        if (reduce.matches && !print)
          target = thinking || waiting ? 0.06 * envelope : status === "Ready" ? target : 0;
        const delta = target - bars[i];
        bars[i] += delta * (print || reduce.matches ? 1 : cut ? 0.7 : delta > 0 ? 0.45 : 0.19);
        if (Math.abs(delta) > 0.003) moving = true;
        const a = 1.25 + bars[i] * h * 0.45;
        ctx.strokeStyle = print
          ? x > 0.56 && x < 0.86
            ? accent
            : ink
          : speaking && bars[i] > 0.036
            ? accent
            : listening && bars[i] > 0.045
              ? i % 5 === 0
                ? accent
                : ink
              : thinking && bars[i] > 0.12
                ? accent
                : base;
        const left = (i + 0.5) * step;
        ctx.beginPath();
        ctx.moveTo(left, h / 2 - a);
        ctx.lineTo(left, h / 2 + a);
        ctx.stroke();
      }
      if (!print && !reduce.matches && (tap || moving || thinking || waiting))
        frame = requestAnimationFrame(draw);
    }
    function resize() {
      cancelAnimationFrame(frame);
      const d = Math.min(2, devicePixelRatio || 1);
      w = el.clientWidth;
      h = el.clientHeight;
      el.width = Math.round(w * d);
      el.height = Math.round(h * d);
      ctx?.setTransform(d, 0, 0, d, 0, 0);
      const css = getComputedStyle(el);
      base = css.getPropertyValue("--muted");
      accent = css.getPropertyValue("--accent");
      ink = css.getPropertyValue("--text");
      previous = 0;
      draw(performance.now());
    }
    const ro = new ResizeObserver(resize);
    ro.observe(el);
    const mo = new MutationObserver(resize);
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    document.addEventListener("visibilitychange", resize);
    scheme.addEventListener("change", resize);
    reduce.addEventListener("change", resize);
    resize();
    return () => {
      cancelAnimationFrame(frame);
      ro.disconnect();
      mo.disconnect();
      document.removeEventListener("visibilitychange", resize);
      scheme.removeEventListener("change", resize);
      reduce.removeEventListener("change", resize);
    };
  }, [meters, status]);
  return <canvas ref={canvas} className="wave" aria-hidden="true" />;
}
