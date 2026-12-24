// Bundles each adapter with the connector's own files. node build.mjs <sources> <libraries> <out>
import { createRequire } from "node:module";
import { readFileSync, writeFileSync, mkdirSync, existsSync } from "node:fs";
import path from "node:path";
const [src, libs, out] = process.argv.slice(2).map((p) => path.resolve(p));
const esbuild = createRequire(path.join(libs, "build/node_modules/x.js"))("esbuild");
const here = import.meta.dirname;
const TOOLS = {
  aaronsb: "aaronsb_google-workspace-mcp", codefuturist: "codefuturist_email-mcp", nikolausm: "nikolausm_imap-mcp-server", proton: "googlarz_proton-mail-bridge-client",
  timecyber: "TimeCyber_email-mcp", gongrzhe: "GongRzhe_Gmail-MCP-Server", neatmail: "Lakshay1509_NeatMail", inboxzero: "elie222_inbox-zero",
};
// Two functions sit in files that start a server, so only those functions are taken, word for word.
const cut = (file, from, to) => { const s = readFileSync(file, "utf8"); const a = s.indexOf(from), b = s.indexOf(to, a); if (a < 0 || b < 0) throw new Error(`${from} not found`); return s.slice(a, b + to.length); };
mkdirSync(out, { recursive: true });
const picked = {
  gongrzhe: () => "type GmailMessagePart=any;type EmailContent=any;\nexport " + cut(`${src}/${TOOLS.gongrzhe}/src/index.ts`, "function extractEmailContent", "\n}\n"),
  neatmail: () => { const f = `${src}/${TOOLS.neatmail}/lib/gmail.ts`; return `import { stripTags } from ${JSON.stringify(`${src}/${TOOLS.neatmail}/lib/strip-tags.ts`)};\n` + cut(f, "function decodeGmailBase64Url", "\n}\n") + cut(f, "export function stripQuotedReply", "\n}\n") + "export " + cut(f, "function extractBodyFromPart", "\n}\n"); },
};
for (const [name, repo] of Object.entries(TOOLS)) {
  const root = path.join(src, repo), pick = path.join(out, `${name}.picked.ts`);
  if (picked[name]) writeFileSync(pick, picked[name]());
  const resolve = { name: "r", setup(b) {
    b.onResolve({ filter: /^@adapter$/ }, () => ({ path: path.join(here, `${name}.ts`) }));
    b.onResolve({ filter: /^@picked$/ }, () => ({ path: pick }));
    b.onResolve({ filter: /^@src\// }, (a) => ({ path: path.join(root, a.path.slice(5)) }));
    b.onResolve({ filter: /^(server-only|@\/env|@\/utils\/error)$/ }, (a) => ({ path: a.path, namespace: "empty" }));
    b.onResolve({ filter: /^@\// }, (a) => { const p = path.join(root, "apps/web", a.path.slice(2)); return { path: [p + ".ts", p + ".tsx", p + "/index.ts"].find(existsSync) ?? p }; });
    // Node gives this older package as a default export; the bundler doesn't unless told.
    b.onResolve({ filter: /^turndown-plugin-gfm$/ }, (x) => (x.namespace === "gfm" ? undefined : { path: "gfm", namespace: "gfm" }));
    b.onLoad({ filter: /.*/, namespace: "gfm" }, () => ({ contents: `export default require(${JSON.stringify(path.join(libs, name, "node_modules/turndown-plugin-gfm"))});`, resolveDir: here }));
    b.onLoad({ filter: /.*/, namespace: "empty" }, () => ({ contents: "export const env = {}; export class SafeError extends Error {}" }));
  } };
  await esbuild.build({ entryPoints: [path.join(here, "main.ts")], bundle: true, platform: "node", format: "esm", outfile: path.join(out, `${name}.mjs`), plugins: [resolve], logLevel: "error", tsconfigRaw: "{}",
    nodePaths: [path.join(libs, name, "node_modules"), path.join(libs, "extra/node_modules"), path.join(libs, "nikolausm/node_modules")], banner: { js: "import{createRequire as __c}from'node:module';const require=__c(import.meta.url);" } })
    .then(() => console.log("built", name), (e) => console.log("FAILED", name, e.message.split("\n").slice(0, 4).join(" | ").slice(0, 400)));
}
