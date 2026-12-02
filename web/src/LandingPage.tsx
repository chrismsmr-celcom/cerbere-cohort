import { useEffect, useRef, useState } from "react";
import {
  ArrowRight, ArrowUpRight, Check, ChevronRight, CircleDot, Clock3,
  GitBranch, GitCommitHorizontal, GitMerge, Github, LockKeyhole, Mail,
  Menu, Radio, ShieldCheck, Workflow, X, Zap, Layers3, Network, Database,
} from "lucide-react";
import cohortLogo from "./cohortLogo";
import { crewaiLogo, langchainLogo, openaiLogo } from "./frameworkLogos";
import "@fontsource-variable/geist";
import "@fontsource-variable/geist-mono";
import "./landing.css";
import "./landing-refine.css";
import ScrollWordmark from "./ScrollWordmark";
import "./landing.css";

const steps = [
  { task: "Claim shared task", detail: "lease acquired · token 41" },
  { task: "Read current state", detail: "revision 12 · snapshot pinned" },
  { task: "Take over expired lease", detail: "lease renewed · token 42" },
  { task: "Attempt stale write", detail: "rejected · fencing token 41" },
];

const capabilities = [
  { icon: LockKeyhole, number: "01", title: "Explicit ownership", copy: "Leases establish which agent owns a task, when that ownership expires, and who can take over." },
  { icon: GitCommitHorizontal, number: "02", title: "Fenced writes", copy: "Monotonic fencing tokens prevent an expired worker from committing stale work." },
  { icon: GitMerge, number: "03", title: "Conflict-aware state", copy: "Versioned shared state and conflict rejection make concurrent changes visible and deliberate." },
  { icon: Radio, number: "04", title: "Observable coordination", copy: "Coordination events can flow to the monitoring and incident tools your team already uses." },
];

const frameworks = [
  { name: "LangChain", note: "LangGraph · agent workflows", logo: langchainLogo, href: "https://www.langchain.com/langgraph" },
  { name: "CrewAI", note: "Role-based agent teams", logo: crewaiLogo, href: "https://www.crewai.com/" },
  { name: "OpenAI Agents SDK", note: "Agent orchestration SDK", logo: openaiLogo, href: "https://openai.github.io/openai-agents-python/" },
];

const agentTools = [
  { name: "Claude Code", url: "https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/dark/claudecode-color.png", href: "https://github.com/anthropics/claude-code" },
  { name: "Codex CLI", url: "https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/dark/codex-color.png", href: "https://github.com/openai/codex" },
  { name: "Gemini CLI", url: "https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/dark/geminicli-color.png", href: "https://github.com/google-gemini/gemini-cli" },
  { name: "Cursor", url: "https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/dark/cursor.png" },
  { name: "GitHub Copilot", url: "https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/dark/githubcopilot.png" },
  { name: "OpenCode", url: "https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/dark/opencode.png" },
  { name: "OpenHands", url: "https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/dark/openhands-color.png", href: "https://github.com/OpenHands/OpenHands" },
  { name: "Hermes", url: "https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/dark/hermesagent.png", href: "https://github.com/NousResearch/hermes-agent" },
  { name: "Goose", url: "https://raw.githubusercontent.com/lobehub/lobe-icons/master/packages/static-png/dark/goose.png", href: "https://github.com/aaif-goose/Goose" },
];

const destinations = ["OpenTelemetry · OTLP/HTTP", "Splunk · HEC", "Datadog", "Microsoft Sentinel", "Elasticsearch"];

function ArchitectureDiagram() {
  const [active, setActive] = useState("coordination");
  const details: Record<string, { title: string; copy: string }> = {
    coordination: { title: "Coordination engine", copy: "Leases, ownership, fencing tokens and conflict-aware state." },
    interfaces: { title: "Agent interfaces", copy: "Connect through MCP, REST API or the Python SDK." },
    storage: { title: "Shared workspace", copy: "Versioned state and coordination records persist in your workspace." },
  };
  return (
    <div className="co-architecture">
      <div className="co-architecture-head">
        <div><span className="co-kicker">SYSTEM ARCHITECTURE</span><h3>A shared coordination layer.</h3></div>
        <span className="co-live"><i /> ARCHITECTURE VIEW</span>
      </div>
      <div className="co-architecture-stage">
        <div className="co-agent-stack">
          <div className="co-agent-node"><span className="co-node-icon">A</span><div><b>Agent A</b><small>Claude Code</small></div><span className="co-node-state">ACTIVE</span></div>
          <div className="co-agent-node"><span className="co-node-icon node-blue">B</span><div><b>Agent B</b><small>LangGraph</small></div><span className="co-node-state">ACTIVE</span></div>
          <div className="co-agent-node"><span className="co-node-icon node-cyan">C</span><div><b>Agent C</b><small>Custom agent</small></div><span className="co-node-state">READY</span></div>
        </div>
        <div className="co-arch-connectors" aria-hidden="true"><span /><span /><span /></div>
        <div className="co-core-stack">
          <div className="co-core-glow" />
          <div className="co-core-node"><Layers3 size={22} /><b>COHORT</b><small>Coordination engine</small></div>
          <div className="co-core-pills"><span>Leases</span><span>Fencing</span><span>Merge control</span></div>
        </div>
        <div className="co-arch-connectors right" aria-hidden="true"><span /><span /><span /></div>
        <div className="co-data-stack">
          <div className="co-data-node"><Database size={18} /><div><b>Shared state</b><small>Versioned workspace</small></div></div>
          <div className="co-data-node"><Network size={18} /><div><b>Event stream</b><small>Audit & observability</small></div></div>
        </div>
      </div>
      <div className="co-architecture-tabs" role="tablist" aria-label="Architecture layers">
        <button type="button" role="tab" aria-selected={active === "interfaces"} className={active === "interfaces" ? "active" : ""} onClick={() => setActive("interfaces")}>01 · Interfaces</button>
        <button type="button" role="tab" aria-selected={active === "coordination"} className={active === "coordination" ? "active" : ""} onClick={() => setActive("coordination")}>02 · Coordination</button>
        <button type="button" role="tab" aria-selected={active === "storage"} className={active === "storage" ? "active" : ""} onClick={() => setActive("storage")}>03 · State & events</button>
      </div>
      <div className="co-architecture-detail" role="tabpanel"><b>{details[active].title}</b><span>{details[active].copy}</span></div>
    </div>
  );
}

export default function LandingPage() {
  const [activeStep, setActiveStep] = useState(-1);
  const [running, setRunning] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const root = rootRef.current;
    if (!root) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const io = new IntersectionObserver((entries) => entries.forEach((entry) => {
      if (entry.isIntersecting) { entry.target.classList.add("is-in"); io.unobserve(entry.target); }
    }), { threshold: 0.12 });
    root.querySelectorAll("[data-reveal]").forEach((el) => reduce ? el.classList.add("is-in") : io.observe(el));
    root.classList.add("is-ready");
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && setMenuOpen(false);
    window.addEventListener("keydown", onKey);
    return () => { io.disconnect(); window.removeEventListener("keydown", onKey); };
  }, []);

  async function runDemo() {
    if (running) return;
    setRunning(true);
    setActiveStep(-1);
    for (let i = 0; i < steps.length; i += 1) {
      await new Promise((resolve) => window.setTimeout(resolve, 650));
      setActiveStep(i);
    }
    setRunning(false);
  }

  return (
    <div className="cohort-site" id="top" ref={rootRef}>
      <a className="cs-skip" href="#main">Skip to content</a>
      <header className="cs-nav">
        <div className="cs-nav-inner">
          <a className="cs-brand" href="#top" aria-label="Cohort home">
            <img className="cs-brand-logo" src={cohortLogo} alt="" />
            <span>cohort</span>
          </a>
          <nav className="cs-links" aria-label="Main navigation">
            <a href="#how">How it works</a><a href="#architecture">Architecture</a><a href="#capabilities">Capabilities</a><a href="#technical">Technical</a><a href="#integrations">Integrations</a>
          </nav>
          <div className="cs-nav-actions">
            <a className="cs-login" href="/app">Sign in</a>
            <a className="cs-button cs-button-small" href="/app">Get started <ArrowUpRight size={15} /></a>
            <button className="cs-burger" type="button" aria-label={menuOpen ? "Close menu" : "Open menu"} aria-expanded={menuOpen} aria-controls="cs-mobile-menu" onClick={() => setMenuOpen((value) => !value)}>{menuOpen ? <X size={20} /> : <Menu size={20} />}</button>
          </div>
        </div>
        <nav id="cs-mobile-menu" className={`cs-mobile-menu ${menuOpen ? "is-open" : ""}`} aria-label="Mobile navigation" hidden={!menuOpen}>
          {[["#how", "How it works"], ["#architecture", "Architecture"], ["#technical", "Technical"], ["#capabilities", "Capabilities"], ["#integrations", "Integrations"]].map(([href, label]) => <a key={href} href={href} onClick={() => setMenuOpen(false)}>{label}</a>)}
          <a href="/app" onClick={() => setMenuOpen(false)}>Sign in</a>
        </nav>
      </header>

      <main id="main">
        <section className="co-hero">
          <div className="co-hero-grid" aria-hidden="true" />
          <div className="co-hero-copy">
            <div className="co-eyebrow"><span /> THE COORDINATION LAYER FOR AUTONOMOUS WORK</div>
            <h1>Agents can work in parallel.<br /><em>They still need to agree.</em></h1>
            <p>When independent agents touch the same tasks and state, coordination cannot be left to chance. Cohort gives them shared ownership, versioned context and controlled writes.</p>
            <div className="co-hero-actions">
              <a className="co-button primary" href="/app">Start coordinating <ArrowRight size={17} /></a>
              <a className="co-button secondary" href="#how">Explore the system <ChevronRight size={16} /></a>
            </div>
            <div className="co-hero-meta"><span><ShieldCheck size={15} /> Open-source core</span><i /><span>Shared workspace</span><i /><span>Framework agnostic</span></div>
          </div>
          <div className="co-hero-product" data-reveal>
            <div className="co-product-top"><span><i /> LIVE PRODUCT PREVIEW</span><span>COHORT WORKSPACE / OVERVIEW</span></div>
            <a className="co-product-image" href="https://github.com/chrismsmr-celcom/cohort/blob/main/docs/cohort-dashboard-active.png" target="_blank" rel="noreferrer" aria-label="Open dashboard screenshot">
              <img src="https://raw.githubusercontent.com/chrismsmr-celcom/cohort/main/docs/cohort-dashboard-active.png" alt="Cohort active dashboard showing agent coordination workspace" loading="eager" />
            </a>
            <div className="co-product-caption"><span>THE COHORT DASHBOARD</span><span>Workspace · Agents · Shared state</span></div>
          </div>
        </section>

        <section className="co-integrations-bar" id="integrations">
          <p>AGENT TOOLS AND FRAMEWORKS</p>
          <div className="co-agent-logos co-marquee">
            <div className="co-marquee-track">
              {[0, 1].map((copy) => (
                <div className="co-marquee-group" key={copy} aria-hidden={copy === 1 || undefined}>
                  {agentTools.map((tool) => <a key={tool.name} href={tool.href || "#integrations"} target={tool.href ? "_blank" : undefined} rel={tool.href ? "noreferrer" : undefined} title={tool.name} aria-label={tool.name} tabIndex={copy === 1 ? -1 : undefined}><img src={tool.url} alt={copy === 1 ? "" : tool.name} loading="eager" /><span>{tool.name}</span></a>)}
                </div>
              ))}
            </div>
          </div>
          <small className="co-logo-note">Connect through Cohort’s MCP server, REST API or Python SDK. Logos identify tools and frameworks; they do not imply vendor certification.</small>
          <div className="co-framework-logos">
            {frameworks.map((framework) => <a key={framework.name} href={framework.href} target="_blank" rel="noreferrer"><img src={framework.logo} alt={framework.name} /><span>{framework.name}</span></a>)}
          </div>
        </section>

        <section className="co-section co-how" id="how">
          <div className="co-section-heading" data-reveal><span className="co-kicker">WHY COORDINATION MATTERS</span><h2>Parallel agents create leverage.<br /><em>Shared work creates risk.</em></h2><p>Adding more agents increases throughput only while they stay coordinated. Without shared ownership and consistent state, parallel execution can turn into duplicate work, stale updates and silent overwrites.</p></div>
          <div className={`co-demo ${running ? "running" : ""}`}>
            <div className="co-demo-header"><div><span className="co-kicker">INTERACTIVE SCENARIO · 001</span><h3>What happens when a worker wakes up late?</h3><p>A lease expires. Another agent takes ownership. The old worker tries to write.</p></div><button type="button" className="co-run" onClick={runDemo} disabled={running}><Zap size={15} />{running ? "Running…" : "Run scenario"}</button></div>
            <div className="co-demo-grid">
              <div className="co-lane"><span className="co-lane-label"><i className="violet" /> AGENT A</span><article className={`co-event violet-card ${activeStep >= 0 ? "active" : ""}`}><small>LEASE ACQUIRED · 09:41:02</small><b>Task: reconcile-ledger</b><span>owner: agent_a · token: 41</span>{activeStep >= 0 && <Check size={15} />}</article><article className={`co-event rejected ${activeStep >= 3 ? "active" : ""}`}><small>WRITE ATTEMPT · 09:41:19</small><b>Update shared state</b><span>{activeStep >= 3 ? "Rejected: stale fencing token 41" : "Waiting for worker to resume…"}</span>{activeStep >= 3 && <strong>REJECTED</strong>}</article></div>
              <div className="co-lane"><span className="co-lane-label"><i className="blue" /> AGENT B</span><article className={`co-event blue-card ${activeStep >= 1 ? "active" : ""}`}><small>STATE READ · 09:41:11</small><b>Revision 12 loaded</b><span>Snapshot pinned before execution</span>{activeStep >= 1 && <Check size={15} />}</article><article className={`co-event cyan-card ${activeStep >= 2 ? "active" : ""}`}><small>LEASE TAKEOVER · 09:41:15</small><b>Ownership transferred</b><span>New fencing token: 42</span>{activeStep >= 2 && <Check size={15} />}</article></div>
              <aside className="co-event-log"><span className="co-kicker"><CircleDot size={13} /> EVENT LOG</span>{steps.map((step, index) => <div className={`co-log-row ${activeStep >= index ? "visible" : ""}`} key={step.task}><span>0{index + 1}</span><div><b>{step.task}</b><small>{step.detail}</small></div>{activeStep >= index && <Check size={13} />}</div>)}<p><i className={activeStep >= 3 ? "danger" : ""} />{activeStep >= 3 ? "No stale write committed" : "Waiting for scenario"}</p></aside>
            </div>
            <div className="co-demo-foot"><span>SIMULATED COORDINATION TRACE</span><span>Illustrative example · not live customer data</span></div>
          </div>
        </section>


        <section className="co-story-section">
          <div className="co-section co-story-grid">
            <div className="co-story-intro" data-reveal>
              <span className="co-kicker">THE PROBLEM IS NOT THE MODEL. IT IS THE SHARED WORK.</span>
              <h2>One agent moves fast.<br /><em>Three agents can collide.</em></h2>
              <p>Agent A claims a task and starts processing. Its lease expires while it is still running. Agent B takes over, reads the latest state and completes the work. Then Agent A wakes up and tries to write its old result.</p>
              <p>Without coordination, the last write can win—even when it is stale. The system needs to know who owns the work and whether that owner is still allowed to change shared state.</p>
            </div>
            <div className="co-collision-card" data-reveal>
              <div className="co-collision-top"><span>CONCURRENT EXECUTION</span><span>FAILURE MODE / 01</span></div>
              <div className="co-collision-track">
                <div className="co-collision-agent"><b>AGENT A</b><span>Lease token 41</span><i className="co-track-line" /><small>Still running on an old snapshot</small></div>
                <div className="co-collision-agent active"><b>AGENT B</b><span>Lease token 42</span><i className="co-track-line" /><small>New owner · current revision</small></div>
              </div>
              <div className="co-collision-write"><span className="co-collision-cross">×</span><div><b>Stale write attempt</b><small>Agent A submits token 41 after token 42 was issued.</small></div><strong>REJECT</strong></div>
              <p className="co-collision-caption">The coordination layer checks ownership at write time—not just when the task starts.</p>
            </div>
          </div>
        </section>

        <section className="co-section co-architecture-section" id="architecture">
          <div className="co-section-heading" data-reveal><span className="co-kicker">HOW COHORT FITS IN</span><h2>One layer between agents<br /><em>and shared work.</em></h2><p>Cohort complements your orchestration framework. It provides the shared coordination primitives that keep independent workers aligned.</p></div>
          <ArchitectureDiagram />
        </section>


        <section className="co-technical-section" id="technical">
          <div className="co-section co-technical-inner">
            <div className="co-section-heading" data-reveal><span className="co-kicker">UNDER THE HOOD</span><h2>Coordination enforced<br /><em>at the state boundary.</em></h2><p>Cohort provides shared primitives rather than another orchestration runtime. Your agents keep their tools and reasoning loop; Cohort coordinates access to shared work.</p></div>
            <div className="co-technical-flow" data-reveal>
              <div className="co-flow-step"><span>01 / CLAIM</span><LockKeyhole size={19}/><b>Acquire a lease</b><p>An agent claims a task with a time-bounded lease and receives a fencing token.</p><code>lease → token: 41</code></div>
              <div className="co-flow-arrow"><ArrowRight size={17}/></div>
              <div className="co-flow-step"><span>02 / READ</span><Database size={19}/><b>Pin a revision</b><p>The agent reads versioned shared state and works against an explicit revision.</p><code>snapshot → rev: 12</code></div>
              <div className="co-flow-arrow"><ArrowRight size={17}/></div>
              <div className="co-flow-step"><span>03 / COMMIT</span><GitCommitHorizontal size={19}/><b>Validate the write</b><p>Writes are checked against current ownership and state; stale tokens are rejected.</p><code>write → token valid?</code></div>
              <div className="co-flow-arrow"><ArrowRight size={17}/></div>
              <div className="co-flow-step"><span>04 / TRACE</span><Radio size={19}/><b>Record the event</b><p>Coordination activity can be observed and exported to external monitoring systems.</p><code>event → audit stream</code></div>
            </div>
            <div className="co-protocol-panel" data-reveal>
              <div><span className="co-kicker">INTEGRATION SURFACE</span><h3>Keep your runtime. Add shared coordination.</h3><p>Connect agents through the interface that fits your environment.</p></div>
              <div className="co-protocols"><span><b>MCP</b><small>Tool-native access</small></span><span><b>REST API</b><small>HTTP integration</small></span><span><b>Python SDK</b><small>Application-level calls</small></span></div>
            </div>
          </div>
        </section>

        <section className="co-capabilities-section" id="capabilities">
          <div className="co-section co-cap-inner">
            <div className="co-section-heading" data-reveal><span className="co-kicker">COORDINATION PRIMITIVES</span><h2>Built around the hard parts<br /><em>of multi-agent work.</em></h2><p>Not another agent framework. A focused coordination layer for ownership, consistency and visibility.</p></div>
            <div className="co-cap-grid">{capabilities.map(({ icon: Icon, number, title, copy }) => <article className="co-cap-card" data-reveal key={number}><span>{number}</span><Icon size={20} /><h3>{title}</h3><p>{copy}</p></article>)}</div>
          </div>
        </section>

        <section className="co-stack-section">
          <div className="co-section co-stack-grid">
            <div className="co-section-heading" data-reveal><span className="co-kicker">KEEP YOUR EXISTING STACK</span><h2>Your framework stays.<br /><em>Coordination is added.</em></h2><p>Connect agents through MCP, the Python SDK or REST API. Cohort does not replace LangChain, CrewAI or the agent tools your team already uses.</p><div className="co-connect-pills"><span>Python SDK</span><span>REST API</span><span>MCP</span></div></div>
            <div className="co-stack-cards">{frameworks.map((framework) => <a className="co-stack-card" key={framework.name} href={framework.href} target="_blank" rel="noreferrer"><img src={framework.logo} alt={framework.name} /><span>{framework.note}</span><ArrowUpRight size={16} /></a>)}</div>
          </div>
        </section>

        <section className="co-trust-section">
          <div className="co-section co-trust-grid">
            <div data-reveal><span className="co-kicker">BUILT FOR REAL WORKFLOWS</span><h2>Predictable coordination.<br /><em>Visible outcomes.</em></h2><p>Keep shared work explicit. Make ownership changes traceable. Surface conflicts instead of hiding them.</p></div>
            <div className="co-trust-list"><div><ShieldCheck size={18} /><span><b>Clear ownership</b><small>Know which agent holds a lease.</small></span></div><div><GitBranch size={18} /><span><b>Versioned state</b><small>Work against explicit revisions.</small></span></div><div><Workflow size={18} /><span><b>Observable events</b><small>Export coordination activity.</small></span></div><div><LockKeyhole size={18} /><span><b>Controlled writes</b><small>Reject stale ownership tokens.</small></span></div></div>
          </div>
        </section>

        <section className="co-pricing-section">
          <div className="co-pricing-card" data-reveal><div><span className="co-kicker">CURRENT ACCESS</span><h2>Start with the<br /><em>public beta.</em></h2><p>The current version is free to use. Paid plans and subscription checkout are not available yet.</p></div><div className="co-price-panel"><span>PUBLIC BETA</span><strong>$0 <small>/ currently</small></strong><ul><li><Check size={15} /> Access to the current version</li><li><Check size={15} /> Open-source core under MIT</li><li><Check size={15} /> No subscription or checkout</li></ul><a className="co-button primary" href="/app">Try Cohort <ArrowRight size={16} /></a></div></div>
        </section>

        <section className="co-faq-section co-section" id="faq">
          <div className="co-section-heading" data-reveal><span className="co-kicker">COMMON QUESTIONS</span><h2>Clear answers.<br /><em>No hidden assumptions.</em></h2></div>
          <div className="co-faq-list"><details><summary>Does Cohort replace LangChain or CrewAI?<ChevronRight size={17} /></summary><p>No. Cohort is a coordination layer that works alongside existing agent frameworks and tools.</p></details><details><summary>How do agents connect to Cohort?<ChevronRight size={17} /></summary><p>Through the Python SDK, REST API or Model Context Protocol (MCP).</p></details><details><summary>Is Cohort open source?<ChevronRight size={17} /></summary><p>The core is available under the MIT license. The current public beta is free to use.</p></details><details><summary>Does Cohort run in production today?<ChevronRight size={17} /></summary><p>Cohort is in public beta. Evaluate it against your own workflows and operational requirements before relying on it for critical workloads.</p></details></div>
        </section>

        <section className="co-final-cta" data-reveal><span className="co-kicker">MAKE PRODUCTIVITY WORK</span><h2>Give every agent room<br /><em>to work together.</em></h2><p>Start with a shared workspace. Add your agents when you're ready.</p><a className="co-button primary" href="/app">Get started with Cohort <ArrowRight size={17} /></a></section>
      </main>

      <footer className="co-footer">
        <div className="co-footer-main"><div className="co-footer-brand"><a className="cs-brand" href="#top"><img className="cs-brand-logo" src={cohortLogo} alt="" /><span>cohort</span><span className="cs-by">by Cerbere</span></a><p>Coordination infrastructure for AI agents. Independent agents, shared rules, reliable work.</p><a href="https://github.com/chrismsmr-celcom/cohort" target="_blank" rel="noreferrer"><Github size={15} /> GitHub repository <ArrowUpRight size={13} /></a></div><div className="co-footer-links"><div><b>Product</b><a href="#architecture">Architecture</a><a href="#technical">Technical</a><a href="#capabilities">Capabilities</a><a href="#faq">FAQ</a><a href="/app">Dashboard</a></div><div><b>Resources</b><a href="https://github.com/chrismsmr-celcom/cohort/blob/main/README.md" target="_blank" rel="noreferrer">Documentation</a><a href="https://github.com/chrismsmr-celcom/cohort/blob/main/CONTRIBUTING.md" target="_blank" rel="noreferrer">Contributing</a><a href="https://github.com/chrismsmr-celcom/cohort" target="_blank" rel="noreferrer">Open source</a></div><div><b>Legal</b><a href="/terms">Terms of use</a><a href="/privacy">Privacy policy</a><a href="https://github.com/chrismsmr-celcom/cohort/blob/main/LICENSE" target="_blank" rel="noreferrer">MIT license</a></div><div><b>Contact</b><a href="mailto:christopher-ag@cerbereag.site"><Mail size={14} /> Contact the team</a></div></div></div>
        <div className="co-footer-bottom"><span>© {new Date().getFullYear()} Cohort by Cerbère.</span><span><i /> Public beta · open-source core (MIT)</span><a href="#top">Back to top ↑</a></div>
        <ScrollWordmark />
      </footer>
    </div>
  );
}
