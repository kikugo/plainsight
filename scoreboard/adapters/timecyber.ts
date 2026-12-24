import { simpleParser } from "mailparser";
// index.js returns the text and, when it differs, the HTML as well.
export const run = async (m: any) => {
  const parsed = await simpleParser(Buffer.from(m.raw, "base64"));
  return [parsed.text, parsed.html && parsed.html !== parsed.text ? parsed.html : ""].filter(Boolean).join("\n");
};
