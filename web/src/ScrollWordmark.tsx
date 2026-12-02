import { useEffect, useLayoutEffect, useRef } from "react";
import type { CSSProperties } from "react";

type Props = { text?: string; href?: string; label?: string };

const clamp01 = (n: number) => Math.min(1, Math.max(0, n));

/**
 * Wordmark de pied de page, piloté par le scroll.
 * Écrit --p (0 → 1) sur le lien ; landing-refine.css en tire l'apparition des
 * lettres, la graisse, l'approche et le reflet. Le survol écrit --h (0 → 1) par lettre.
 */
export default function ScrollWordmark({
  text = "cohort",
  href = "#top",
  label = "Cohort — back to top",
}: Props) {
  const ref = useRef<HTMLAnchorElement>(null);

  // useLayoutEffect : l'état de départ est posé avant le premier rendu,
  // donc pas de flash du wordmark entièrement visible.
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      el.style.setProperty("--p", "1");
      return;
    }
    let raf = 0;
    const update = () => {
      raf = 0;
      const r = el.getBoundingClientRect();
      const vh = window.innerHeight || 1;
      // 0 quand le haut du bloc entre par le bas de l'écran, 1 quand il est entièrement visible
      el.style.setProperty("--p", clamp01((vh - r.top) / Math.max(r.height, 1)).toFixed(4));
    };
    const queue = () => {
      if (!raf) raf = requestAnimationFrame(update);
    };
    update();
    // capture : fonctionne aussi si le scroll se fait dans un conteneur et non sur window
    window.addEventListener("scroll", queue, { passive: true, capture: true });
    window.addEventListener("resize", queue);
    return () => {
      if (raf) cancelAnimationFrame(raf);
      window.removeEventListener("scroll", queue, true);
      window.removeEventListener("resize", queue);
    };
  }, []);

  // Survol : chaque lettre reçoit --h selon sa distance horizontale au curseur
  useEffect(() => {
    const el = ref.current;
    if (!el || window.matchMedia("(prefers-reduced-motion: reduce), (hover: none)").matches) return;
    const spans = Array.from(el.querySelectorAll<HTMLElement>(".co-wm-letter"));
    const move = (e: PointerEvent) => {
      for (const s of spans) {
        const b = s.getBoundingClientRect();
        const d = Math.abs(e.clientX - (b.left + b.width / 2)) / (b.width * 1.4);
        s.style.setProperty("--h", clamp01(1 - d).toFixed(3));
      }
    };
    const leave = () => spans.forEach((s) => s.style.setProperty("--h", "0"));
    el.addEventListener("pointermove", move);
    el.addEventListener("pointerleave", leave);
    return () => {
      el.removeEventListener("pointermove", move);
      el.removeEventListener("pointerleave", leave);
    };
  }, []);

  return (
    <a ref={ref} className="co-wm" href={href} aria-label={label}>
      <span className="co-wm-line" aria-hidden="true">
        {Array.from(text).map((ch, i) => (
          <span key={i} className="co-wm-letter" style={{ "--i": i } as CSSProperties}>
            {ch}
          </span>
        ))}
      </span>
    </a>
  );
}
