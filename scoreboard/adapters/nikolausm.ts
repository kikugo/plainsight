import { simpleParser } from "mailparser";
import { htmlToMarkdown, normalizeWhitespace } from "@src/src/services/html-to-markdown.ts";
// The default ("markdown") branch of parseEmail in imap-service.ts, whose result is returned as JSON
// with both fields. markdownThreshold is 200 there.
export const run = async (m: any) => {
  const parsed = await simpleParser(Buffer.from(m.raw, "base64"));
  const rawText = parsed.text || undefined, rawHtml = parsed.html || undefined;
  const cleanText = rawText ? normalizeWhitespace(rawText) : "";
  const markdownContent = cleanText.length >= 200 ? cleanText : rawHtml ? htmlToMarkdown(rawHtml) : cleanText || undefined;
  return m.only === "markdown" ? markdownContent ?? "" : [rawText, markdownContent].filter(Boolean).join("\n\n");
};
