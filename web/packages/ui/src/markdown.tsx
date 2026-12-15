import type { ComponentProps } from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import styles from "./markdown.module.css";

/** Only links inside this app navigate: agent text can be steered by prompt injection
 * (e.g. in deploy logs) to leak data through link or image URLs. */
export function isSameOriginPath(href: string | undefined): boolean {
  return !!href && /^\/(?!\/)[^\s\\]*$/.test(href);
}

// No rehype-raw: raw HTML in the text is shown as text, never executed. No images at all.
const COMPONENTS: Components = {
  a: ({ href, children }: ComponentProps<"a">) =>
    isSameOriginPath(href) ? <a href={href}>{children}</a> : <span>{children}</span>,
  img: ({ alt }: ComponentProps<"img">) => <span>{alt ?? ""}</span>,
  table: ({ children }: ComponentProps<"table">) => (
    <div className={styles.tableWrap}>
      <table>{children}</table>
    </div>
  ),
};

/** Text written by an agent or a person, as GitHub-flavoured Markdown. `components`
 * replaces elements on top of the safe defaults (e.g. a diagram for a code block). */
export function Markdown({ children, components }: { children: string; components?: Components }) {
  return (
    <div className={styles.markdown}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={components ? { ...COMPONENTS, ...components } : COMPONENTS}
        // Bare URLs from GFM autolinks and any other scheme never become hrefs.
        urlTransform={(url) => (isSameOriginPath(url) ? url : "")}
      >
        {children}
      </ReactMarkdown>
    </div>
  );
}
