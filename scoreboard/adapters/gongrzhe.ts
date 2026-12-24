import { extractEmailContent } from "@picked";
export const run = (m: any) => { const { text, html } = extractEmailContent(m.payload); return text || html || ""; };
