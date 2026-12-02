import { useCallback, useEffect, useRef, useState } from "react";
import type { KeyboardEvent } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";

const icon = (file: string) =>
  `https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/dark/${file}.png`;

type Item = { name: string; kind: string; file: string; href?: string };

// Même source, même cadre, même taille : tous les logos viennent de lobe-icons (version « dark »).
const items: Item[] = [
  { name: "LangChain", kind: "Framework", file: "langchain-color", href: "https://www.langchain.com/langgraph" },
  { name: "CrewAI", kind: "Framework", file: "crewai-color", href: "https://www.crewai.com/" },
  { name: "OpenAI Agents SDK", kind: "Framework", file: "openai", href: "https://openai.github.io/openai-agents-python/" },
  { name: "Claude Code", kind: "Coding agent", file: "claudecode-color", href: "https://github.com/anthropics/claude-code" },
  { name: "Codex CLI", kind: "Coding agent", file: "codex-color", href: "https://github.com/openai/codex" },
  { name: "Gemini CLI", kind: "Coding agent", file: "geminicli-color", href: "https://github.com/google-gemini/gemini-cli" },
  { name: "Cursor", kind: "Coding agent", file: "cursor", href: "https://cursor.com" },
  { name: "GitHub Copilot", kind: "Coding agent", file: "githubcopilot", href: "https://github.com/features/copilot" },
  { name: "OpenCode", kind: "Coding agent", file: "opencode", href: "https://opencode.ai" },
  { name: "OpenHands", kind: "Coding agent", file: "openhands-color", href: "https://github.com/OpenHands/OpenHands" },
  { name: "Hermes", kind: "Agent", file: "hermesagent", href: "https://github.com/NousResearch/hermes-agent" },
  { name: "Goose", kind: "Coding agent", file: "goose", href: "https://github.com/aaif-goose/Goose" },
];

export default function LogoCarousel() {
  const view = useRef<HTMLDivElement>(null);
  const [edge, setEdge] = useState({ start: true, end: false });

  const sync = useCallback(() => {
    const el = view.current;
    if (!el) return;
    setEdge({
      start: el.scrollLeft < 4,
      end: el.scrollLeft + el.clientWidth >= el.scrollWidth - 4,
    });
  }, []);

  useEffect(() => {
    sync();
    window.addEventListener("resize", sync);
    return () => window.removeEventListener("resize", sync);
  }, [sync]);

  const go = (dir: 1 | -1) => {
    const el = view.current;
    if (!el) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    el.scrollBy({ left: dir * el.clientWidth, behavior: reduce ? "auto" : "smooth" });
  };

  const onKey = (e: KeyboardEvent) => {
    if (e.key === "ArrowRight") { e.preventDefault(); go(1); }
    if (e.key === "ArrowLeft") { e.preventDefault(); go(-1); }
  };

  return (
    <div className="co-car">
      <div className="co-car-controls">
        <button type="button" onClick={() => go(-1)} disabled={edge.start} aria-label="Previous logos"><ChevronLeft size={18} /></button>
        <button type="button" onClick={() => go(1)} disabled={edge.end} aria-label="Next logos"><ChevronRight size={18} /></button>
      </div>
      <div
        className="co-car-viewport"
        ref={view}
        onScroll={sync}
        onKeyDown={onKey}
        role="group"
        aria-roledescription="carousel"
        aria-label="Compatible frameworks and agent tools"
        tabIndex={0}
      >
        <ul className="co-car-track">
          {items.map(({ name, kind, file, href }) => {
            const body = (
              <>
                <span className="co-car-logo"><img src={icon(file)} alt="" width={36} height={36} loading="lazy" decoding="async" /></span>
                <span className="co-car-name">{name}</span>
                <span className="co-car-kind">{kind}</span>
              </>
            );
            return (
              <li className="co-car-item" key={name}>
                {href
                  ? <a className="co-car-tile" href={href} target="_blank" rel="noreferrer" aria-label={`${name}, opens in a new tab`}>{body}</a>
                  : <div className="co-car-tile">{body}</div>}
              </li>
            );
          })}
        </ul>
      </div>
    </div>
  );
}
