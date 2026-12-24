import { readFileSync } from "node:fs";
import { run } from "@adapter";
const mails = JSON.parse(readFileSync(process.argv[2], "utf8"));
const out: any[] = [];
for (const m of mails) { try { out.push({ text: String((await run(m)) ?? "") }); } catch (e: any) { out.push({ error: String(e?.message ?? e).slice(0, 200) }); } }
process.stdout.write(JSON.stringify(out));
