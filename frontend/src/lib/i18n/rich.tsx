import { Fragment, type ReactNode } from "react";

/**
 * A translated sentence with parts that are elements (a link, bold text): the text
 * names them as ``{name}`` placeholders, so every language can put them where its
 * grammar wants them: ``rich(t(text), { email: <strong>…</strong> })``.
 */
export function rich(text: string, nodes: Readonly<Record<string, ReactNode>>): ReactNode {
  return text.split(/\{(\w+)\}/).map((part, index) =>
    // Odd parts are the placeholder names between the braces.
    index % 2 === 1 ? <Fragment key={index}>{nodes[part] ?? `{${part}}`}</Fragment> : part,
  );
}
