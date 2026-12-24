import { collectTextParts, selectBodyParts } from "@src/src/services/mime-structure.ts";
import { applyBodyFormat, unflowFormatFlowed } from "@src/src/utils/body-format.ts";
export const run = (m: any) => {
  const { plain, html } = selectBodyParts(collectTextParts(m.structure), 512 * 1024);
  const join = (ps: any[]) => (ps.length ? ps.map((p) => (p.flowed ? unflowFormatFlowed(m.parts[p.path], p.delSp) : m.parts[p.path])).join("\n\n") : undefined);
  return applyBodyFormat(join(plain), join(html), "text", 0);
};
