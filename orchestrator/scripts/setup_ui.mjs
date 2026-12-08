import { cp, mkdir, rm } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const target = resolve(root, "ui/static/vendor");
await mkdir(target, { recursive: true });
for (const [name, files] of Object.entries({
  marked: { "lib/marked.umd.js": "marked.umd.js", LICENSE: "LICENSE" },
  dompurify: { "dist/purify.min.js": "purify.min.js", LICENSE: "LICENSE" },
  katex: { "dist/katex.min.js": "katex.min.js", "dist/katex.min.css": "katex.min.css", "dist/fonts": "fonts", LICENSE: "LICENSE" },
})) {
  const folder = resolve(target, name);
  await rm(folder, { recursive: true, force: true });
  await mkdir(folder, { recursive: true });
  for (const [source, destination] of Object.entries(files)) {
    await cp(resolve(root, "node_modules", name, source), resolve(folder, destination), { recursive: true });
  }
}
console.log("Browser assets installed locally.");
