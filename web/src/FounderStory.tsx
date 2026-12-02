import { ArrowUpRight } from "lucide-react";

const pillars = [
  ["Isolation", "Every agent operates within a controlled, sandboxed workspace."],
  ["Coordination", "Agents see in real time which tasks are already claimed."],
  ["Consistency", "No agent can silently overwrite another agent’s work."],
  ["Concurrency safety", "Leases, fencing tokens and strict write control."],
  ["Recovery", "Restore a consistent state cleanly after any interruption."],
  ["Traceability", "Full visibility into who did what, when, and on which version of the work."],
  ["Reviewability", "Spot what changed and what is waiting for human sign-off."],
];

// Sources publiques, reformulées. Aucune de ces expériences n'a été menée par Cohort.
const reports = [
  {
    text: "UC Berkeley researchers annotated traces from popular multi-agent frameworks and catalogued 14 failure modes, including misalignment between agents. ChatDev reached 33.33% correctness on their ProgramDev benchmark.",
    source: "Why Do Multi-Agent LLM Systems Fail? · arXiv",
    href: "https://arxiv.org/abs/2503.13657",
  },
  {
    text: "Three developers each ran coding agents in a different tool. For months the agents walked over each other’s work, and the team usually found the clash at merge time or after shipping.",
    source: "Oliver Lander · DEV Community",
    href: "https://dev.to/oliver_lander/how-to-stop-your-teammates-ai-coding-agents-editing-the-same-files-5f1b",
  },
  {
    text: "A GitHub issue on an agent-orchestration repo lists how concurrent runs corrupt each other: two agents write the same task file and the last write wins, and status changes read then write with no atomic check.",
    source: "workos/case, issue 5 · GitHub",
    href: "https://github.com/workos/case/issues/5",
  },
  {
    text: "A developer who ran two Claude Code agents on one codebase ended up with a broken file that neither agent recognized as broken. His conclusion: conflicts stay silent until something breaks.",
    source: "Zac · DEV Community",
    href: "https://dev.to/builtbyzac/running-parallel-claude-code-agents-without-them-conflicting-2p44",
  },
];

export default function FounderStory() {
  return (
    <section className="co-why" id="why">
      <div className="co-section">
        <div className="co-why-head" data-reveal>
          <span className="co-kicker">Our belief</span>
          <h2>Why Cohort exists</h2>
        </div>

        <blockquote className="co-why-quote" data-reveal>
          <p>
            We believe that the smarter agents get, the more complex things they will build, and the faster they will build them.
            That is why we need a foundational layer upstream for coordination, shared state, isolation, traceability and orchestration.
          </p>
          <p>That layer has to precede the model, not be an afterthought.</p>
        </blockquote>

        <div className="co-why-block" data-reveal>
          <h3>That is what we are building with Cohort</h3>
          <dl className="co-pillars">
            {pillars.map(([term, def]) => (
              <div key={term}>
                <dt>{term}</dt>
                <dd>{def}</dd>
              </div>
            ))}
          </dl>
        </div>

        <div className="co-why-block" data-reveal>
          <h3>People are already running into this</h3>
          <p className="co-why-lead">Public papers, issues and posts from teams who run several agents on shared work.</p>
          <div className="co-reports">
            {reports.map((r) => (
              <article key={r.href}>
                <p>{r.text}</p>
                <a href={r.href} target="_blank" rel="noreferrer">{r.source} <ArrowUpRight size={13} /></a>
              </article>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
