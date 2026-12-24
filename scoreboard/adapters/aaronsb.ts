import { extractBodyFromPayload } from "@src/src/server/formatting/markdown.ts";
export const run = (m: any) => extractBodyFromPayload(m.payload); // default: plain
