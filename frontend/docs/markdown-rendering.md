# Markdown Rendering in Chat Messages

## Overview

This application renders **assistant messages** using Markdown to provide rich text formatting, while **user and tool messages** remain as plain text. This allows the AI assistant to format responses with bold text, lists, links, code blocks, and more—improving readability and user experience.

## Which Messages Render as Markdown?

| Role | Rendering | Reason |
|------|-----------|--------|
| **Assistant** | Markdown | Enables rich formatting for AI responses |
| **User** | Plain text | User input is displayed exactly as typed |
| **Tool** | Plain text | System messages shown in simple format |

## Supported Markdown Features

The implementation uses **CommonMark** syntax with **GitHub Flavored Markdown (GFM)** extensions, supporting:

### Basic Formatting
- **Bold text**: `**bold**` or `__bold__`
- _Italic text_: `*italic*` or `_italic_`
- ~~Strikethrough~~: `~~strikethrough~~`
- `Inline code`: `` `code` ``

### Links
- [External links](https://example.com): `[text](url)`
- Autolinks: URLs like https://example.com are automatically linked

### Lists
- Unordered lists using `-`, `*`, or `+`
- Ordered lists using numbers: `1.`, `2.`, etc.
- Nested lists with proper indentation
- Task lists: `- [ ] Todo` and `- [x] Done`

### Code Blocks
````markdown
```javascript
const greeting = "Hello, world!";
console.log(greeting);
```
````

### Headings
```markdown
# Heading 1
## Heading 2
### Heading 3
```

### Tables (GFM)
```markdown
| Column 1 | Column 2 | Column 3 |
|----------|----------|----------|
| Cell A   | Cell B   | Cell C   |
```

### Other Elements
- Blockquotes: `> Quote text`
- Horizontal rules: `---` or `***`

## Newline Behavior

Unlike standard Markdown (which requires two newlines or two trailing spaces for a line break), this implementation preserves **single newlines as line breaks** using the `remark-breaks` plugin.

### Example

**Markdown source:**
```
Line one
Line two
Line three
```

**Renders as:**
```
Line one
Line two
Line three
```

This matches chat UX expectations where pressing Enter creates a visible line break.

## Security & Safety

The Markdown rendering implementation prioritizes security:

### HTML Stripping (`skipHtml`)
Raw HTML tags in assistant responses are **completely stripped** and not rendered. This prevents any HTML injection.

**Example:**
```markdown
Text with <script>alert('XSS')</script> HTML
```
**Renders as:** Text with  HTML _(script tag removed)_

### URL Sanitization (`defaultUrlTransform`)
All URLs are sanitized using `react-markdown`'s `defaultUrlTransform`, which:
- ✅ Allows safe protocols: `http`, `https`, `mailto`, `irc`, `ircs`, `xmpp`
- ✅ Allows relative URLs: `/path/to/page`
- ❌ Blocks dangerous protocols: `javascript:`, `data:`, `file:`

**Example:**
```markdown
[Safe link](https://example.com)
[Blocked](javascript:alert('XSS'))
```
The second link will be blocked/sanitized automatically.

### External Links
All links automatically open in a new tab with `target="_blank"` and `rel="noopener noreferrer"` for security.

### No `rehype-raw`
The `rehype-raw` plugin is **not enabled**, meaning raw HTML nodes are never parsed—only Markdown syntax is processed.

## Implementation Details

### Dependencies
The Markdown rendering uses three npm packages:

```json
{
  "react-markdown": "^9.0.1",
  "remark-gfm": "^4.0.0",
  "remark-breaks": "^4.0.0"
}
```

- **`react-markdown`**: Core Markdown-to-React renderer
- **`remark-gfm`**: GitHub Flavored Markdown extensions (tables, task lists, strikethrough, autolinks)
- **`remark-breaks`**: Converts single newlines to `<br>` tags

### Component Location
The Markdown rendering logic is implemented in:
```
frontend/components/chat/MessageBubble.tsx
```

### Key Configuration
```typescript
<Markdown
  remarkPlugins={[remarkGfm, remarkBreaks]}
  skipHtml
  urlTransform={defaultUrlTransform}
  components={markdownComponents}
>
  {message.content}
</Markdown>
```

## Styling

Markdown elements are styled using **Tailwind CSS** classes without the Tailwind Typography plugin. Custom components ensure consistent styling that matches the chat bubble design.

### Style Examples

#### Links
```typescript
a: ({ href, children }) => (
  <a
    href={href}
    target="_blank"
    rel="noopener noreferrer"
    className="text-travel-400 hover:text-travel-300 underline underline-offset-2 transition-colors"
  >
    {children}
  </a>
)
```
- Color: `text-travel-400` (teal)
- Hover: `hover:text-travel-300`
- Underline with offset for readability
- Opens in new tab with security attributes

#### Code Blocks
```typescript
pre: ({ children }) => (
  <pre className="bg-surface-dark border border-surface-lighter rounded-lg p-3 my-2 overflow-x-auto">
    <code className="text-sm font-mono text-slate-300">{children}</code>
  </pre>
)
```
- Dark background matching the app theme
- Horizontal scroll for long code
- Monospace font

#### Lists
```typescript
ul: ({ children }) => (
  <ul className="list-disc list-inside mb-2 last:mb-0 space-y-1">{children}</ul>
)
```
- Disc bullets
- Spacing between items
- Minimal bottom margin

### Customizing Styles

To modify the appearance of Markdown elements, edit the `markdownComponents` object in `MessageBubble.tsx`. Each HTML element (like `p`, `a`, `code`, `ul`, etc.) can be customized with different Tailwind classes.

**Example: Change link color**
```typescript
a: ({ href, children }) => (
  <a
    href={href}
    className="text-blue-400 hover:text-blue-300"  // Changed from travel-400
  >
    {children}
  </a>
)
```

## Before & After Examples

### Bold Text
**Before (plain text):**
```
Showing **153** options
```

**After (Markdown):**
```
Showing 153 options  (with "153" in bold)
```

### Lists
**Before (plain text):**
```
Here are your options:
- Cheapest route: €29
- Fastest route: 2h 15m
- Direct flights available
```

**After (Markdown):**
- Properly bulleted list
- Better visual hierarchy
- Cleaner presentation

### Links
**Before (plain text):**
```
Book here: https://example.com/book
```

**After (Markdown):**
- Clickable, underlined link
- Opens in new tab
- Styled with brand color

### Code
**Before (plain text):**
```
Use the code TRAVEL2024 at checkout
```

**After (Markdown with backticks):**
```
Use the code `TRAVEL2024` at checkout
```
- Inline code stands out with subtle background
- Monospace font
- Easy to copy

## Adding New Plugins

To add additional remark or rehype plugins:

1. **Install the plugin:**
   ```bash
   npm install remark-math rehype-katex
   ```

2. **Import in MessageBubble.tsx:**
   ```typescript
   import remarkMath from 'remark-math';
   import rehypeKatex from 'rehype-katex';
   ```

3. **Add to plugin arrays:**
   ```typescript
   <Markdown
     remarkPlugins={[remarkGfm, remarkBreaks, remarkMath]}
     rehypePlugins={[rehypeKatex]}
     // ...
   >
   ```

4. **Import required CSS (if needed):**
   ```typescript
   import 'katex/dist/katex.min.css';
   ```

## Troubleshooting

### Links Not Working
- Verify the URL uses a safe protocol (`http`, `https`, `mailto`)
- Check browser console for blocked URLs
- Ensure proper Markdown syntax: `[text](url)`

### Code Blocks Not Highlighting
The current implementation doesn't include syntax highlighting. To add it:
1. Install `react-syntax-highlighter`
2. Update the `code` component in `markdownComponents`
3. See [react-markdown docs](https://github.com/remarkjs/react-markdown#use-custom-components-syntax-highlight) for examples

### Styling Issues
- Verify Tailwind classes are correct
- Check for conflicting styles in parent components
- Use browser DevTools to inspect rendered HTML

### Newlines Not Rendering
- Ensure `remarkBreaks` is in the `remarkPlugins` array
- Verify the plugin is imported correctly
- Check that the message content contains actual newline characters (`\n`)

## Testing

### Manual Testing
Send a message to the assistant that triggers a response containing:
```markdown
**Bold text**, _italic text_, and a [link](https://example.com).

Here's a list:
- Item one
- Item two
- Item three

And some `inline code`.
```

### Expected Behavior
- Bold and italic render correctly
- Link is clickable, opens in new tab
- List displays with bullets
- Inline code has subtle background

### Security Testing
Try sending messages with potentially dangerous content:
```markdown
<script>alert('XSS')</script>
[Click me](javascript:alert('XSS'))
```

Both should be safely handled (script stripped, javascript: URL blocked).

## Performance

The Markdown rendering is lightweight and fast:
- Renders client-side (React component)
- Minimal bundle size impact (~100KB total for all three packages)
- No additional network requests
- Cached by React during re-renders

## Future Enhancements

Possible improvements for future versions:
- Syntax highlighting for code blocks
- Math equation rendering (LaTeX)
- Custom emoji rendering
- Mermaid diagram support
- Copy-to-clipboard for code blocks

## References

- [react-markdown](https://github.com/remarkjs/react-markdown) - Core renderer
- [remark-gfm](https://github.com/remarkjs/remark-gfm) - GitHub Flavored Markdown
- [remark-breaks](https://github.com/remarkjs/remark-breaks) - Newline handling
- [CommonMark Spec](https://commonmark.org/) - Markdown standard
- [GFM Spec](https://github.github.com/gfm/) - GitHub extensions

