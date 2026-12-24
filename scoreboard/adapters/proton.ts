import * as P from "@src/src/utils/parse-mail.ts";
import { htmlToMarkdown, redactInlineData } from "@src/src/utils/helpers.ts";
const parse = (P as any).parseMail ?? (P as any).parseMailSource ?? Object.values(P).find((f) => typeof f === "function");
export const run = async (m: any) => {
  const parsed = await parse(Buffer.from(m.raw, "base64"));
  return redactInlineData(parsed.text) || htmlToMarkdown(typeof parsed.html === "string" ? parsed.html : undefined) || "";
};
