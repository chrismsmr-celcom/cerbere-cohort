import { useEffect } from "react";

type Faq = { q: string; a: string }[];

const TITLE = "Cohort: coordination layer for multi-agent AI systems";
const DESC =
  "Open-source coordination layer for AI agents: leases, fencing tokens, versioned shared state and an audit trail, through MCP, REST or Python.";
const IMAGE = "https://raw.githubusercontent.com/chrismsmr-celcom/cohort/main/docs/cohort-dashboard-active.png";

function meta(attr: "name" | "property", key: string, content: string) {
  let el = document.head.querySelector<HTMLMetaElement>(`meta[${attr}="${key}"]`);
  if (!el) { el = document.createElement("meta"); el.setAttribute(attr, key); document.head.appendChild(el); }
  el.setAttribute("content", content);
}

export default function Seo({ faq }: { faq: Faq }) {
  useEffect(() => {
    const url = window.location.origin + window.location.pathname;
    document.title = TITLE;
    meta("name", "description", DESC);
    meta("property", "og:type", "website");
    meta("property", "og:title", TITLE);
    meta("property", "og:description", DESC);
    meta("property", "og:url", url);
    meta("property", "og:image", IMAGE);
    meta("name", "twitter:card", "summary_large_image");

    let link = document.head.querySelector<HTMLLinkElement>('link[rel="canonical"]');
    if (!link) { link = document.createElement("link"); link.rel = "canonical"; document.head.appendChild(link); }
    link.href = url;

    const ld = document.createElement("script");
    ld.type = "application/ld+json";
    ld.text = JSON.stringify([
      {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        name: "Cohort",
        applicationCategory: "DeveloperApplication",
        operatingSystem: "Web",
        description: DESC,
        url,
        license: "https://github.com/chrismsmr-celcom/cohort/blob/main/LICENSE",
        offers: { "@type": "Offer", price: "0", priceCurrency: "USD" },
      },
      {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        mainEntity: faq.map(({ q, a }) => ({
          "@type": "Question",
          name: q,
          acceptedAnswer: { "@type": "Answer", text: a },
        })),
      },
    ]);
    document.head.appendChild(ld);
    return () => { ld.remove(); };
  }, [faq]);
  return null;
}
