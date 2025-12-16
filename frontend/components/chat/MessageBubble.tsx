"use client";

import { ChatMessage } from "@/lib/state";
import clsx from "clsx";
import Markdown, { defaultUrlTransform } from "react-markdown";
import remarkGfm from "remark-gfm";
import remarkBreaks from "remark-breaks";
import type { Components } from "react-markdown";

type Props = {
  message: ChatMessage;
};

// Custom components for styling Markdown elements
const markdownComponents: Components = {
  // Paragraphs: minimal spacing to match chat bubble style
  p: ({ children }) => <p className="mb-2 last:mb-0">{children}</p>,
  
  // Links: open in new tab, underline on hover
  a: ({ href, children }) => (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className="text-travel-400 hover:text-travel-300 underline underline-offset-2 transition-colors"
    >
      {children}
    </a>
  ),
  
  // Unordered lists
  ul: ({ children }) => (
    <ul className="list-disc list-inside mb-2 last:mb-0 space-y-1">{children}</ul>
  ),
  
  // Ordered lists
  ol: ({ children }) => (
    <ol className="list-decimal list-inside mb-2 last:mb-0 space-y-1">{children}</ol>
  ),
  
  // List items
  li: ({ children }) => <li className="ml-2">{children}</li>,
  
  // Inline code
  code: ({ children, className }) => {
    // Check if it's a code block (has language class) or inline code
    const isInline = !className;
    
    if (isInline) {
      return (
        <code className="bg-surface-lighter px-1.5 py-0.5 rounded text-[0.9em] font-mono text-slate-200">
          {children}
        </code>
      );
    }
    
    // Code block (handled by pre wrapper)
    return <code className={className}>{children}</code>;
  },
  
  // Code blocks
  pre: ({ children }) => (
    <pre className="bg-surface-dark border border-surface-lighter rounded-lg p-3 my-2 overflow-x-auto">
      <code className="text-sm font-mono text-slate-300">{children}</code>
    </pre>
  ),
  
  // Strong/bold
  strong: ({ children }) => <strong className="font-semibold text-white">{children}</strong>,
  
  // Emphasis/italic
  em: ({ children }) => <em className="italic">{children}</em>,
  
  // Blockquotes
  blockquote: ({ children }) => (
    <blockquote className="border-l-4 border-surface-lighter pl-4 my-2 italic text-slate-300">
      {children}
    </blockquote>
  ),
  
  // Headings
  h1: ({ children }) => <h1 className="text-xl font-bold mb-2 mt-3 first:mt-0">{children}</h1>,
  h2: ({ children }) => <h2 className="text-lg font-bold mb-2 mt-3 first:mt-0">{children}</h2>,
  h3: ({ children }) => <h3 className="text-base font-bold mb-2 mt-2 first:mt-0">{children}</h3>,
  
  // Horizontal rule
  hr: () => <hr className="my-3 border-surface-lighter" />,
  
  // Tables
  table: ({ children }) => (
    <div className="overflow-x-auto my-2">
      <table className="min-w-full border border-surface-lighter rounded">{children}</table>
    </div>
  ),
  thead: ({ children }) => <thead className="bg-surface-dark">{children}</thead>,
  tbody: ({ children }) => <tbody>{children}</tbody>,
  tr: ({ children }) => <tr className="border-b border-surface-lighter last:border-0">{children}</tr>,
  th: ({ children }) => (
    <th className="px-3 py-2 text-left text-sm font-semibold text-slate-200">{children}</th>
  ),
  td: ({ children }) => <td className="px-3 py-2 text-sm">{children}</td>,
};

export function MessageBubble({ message }: Props) {
  const isUser = message.role === "user";
  const isAssistant = message.role === "assistant";

  return (
    <div
      className={clsx(
        "flex w-full message-enter",
        isUser ? "justify-end" : "justify-start"
      )}
    >
      <div
        className={clsx(
          "max-w-[80%] md:max-w-[70%] px-4 py-3 rounded-2xl",
          isUser
            ? "bg-accent-500 text-white rounded-br-md"
            : "bg-surface-light text-slate-100 rounded-bl-md"
        )}
      >
        {isAssistant ? (
          <div className={clsx("leading-relaxed", "text-sm markdown-content")}>
            <Markdown
              remarkPlugins={[remarkGfm, remarkBreaks]}
              skipHtml
              urlTransform={defaultUrlTransform}
              components={markdownComponents}
            >
              {message.content}
            </Markdown>
          </div>
        ) : (
          <div className="whitespace-pre-wrap leading-relaxed text-sm">
            {message.content}
          </div>
        )}
      </div>
    </div>
  );
}

