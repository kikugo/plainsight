import { extractBodyFromPart } from "@picked";
import { convert } from "html-to-text";
// lib/gmail.ts takes the body, then stripHtml in context-engine/pipeline.ts cleans it for the prompt.
export const run = (m: any) => convert(extractBodyFromPart(m.payload).join("\n").trim(), { wordwrap: false }).trim();
