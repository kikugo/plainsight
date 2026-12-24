import { emailToContentForAI } from "@src/apps/web/utils/ai/content-sanitizer.ts";
export const run = (m: any) => emailToContentForAI({ textHtml: m.html, textPlain: m.plain, snippet: "" } as any, { maxLength: 0 });
