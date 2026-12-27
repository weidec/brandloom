#!/usr/bin/env node
// Static SPA smoke test. No npm packages, no browser required:
//   node tests/js_smoke.mjs

import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const read = (name) => readFileSync(path.join(root, name), "utf8");
const html = read("web/index.html");
const js = read("web/app.js");
const css = read("web/styles.css");

let checks = 0;
const assert = (condition, message) => {
  checks += 1;
  if (!condition) throw new Error("JS smoke failed: " + message);
};

// 1. JavaScript parses (Function only compiles; nothing is executed).
new Function(js);
assert(js.length > 10000, "app.js looks unexpectedly small");

// 2. Every static element ID looked up with $("...") exists in index.html.
const htmlIds = [...html.matchAll(/\bid="([^"]+)"/g)].map((match) => match[1]);
const idSet = new Set(htmlIds);
assert(htmlIds.length === idSet.size, "index.html contains duplicate ids");
const referenced = [...new Set([...js.matchAll(/\$\("([^"]+)"\)/g)].map((match) => match[1]))];
const missing = referenced.filter((id) => !idSet.has(id));
assert(missing.length === 0, "app.js references missing ids: " + missing.join(", "));
assert(referenced.length >= 40, "expected a meaningful set of wired-up element ids");
for (const required of [
  "brand-form", "brand-name", "brand-tagline", "family-options", "style-options",
  "mood-options", "seed-input", "variant-tabs", "export-btn", "download-svg-btn",
  "logo-preview", "kit-grid", "mockup-rows", "swatch-grid", "contrast-list", "toast",
]) {
  assert(idSet.has(required), "missing required element #" + required);
  assert(referenced.includes(required) || js.includes('"' + required + '"'), "element is not wired: #" + required);
}

// 3. No raw HTML sinks or external assets in the SPA code.
for (const [name, source] of [["app.js", js], ["index.html", html], ["styles.css", css]]) {
  const forbidden = /\b(innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\s*\(|new Function\s*\()/;
  assert(!forbidden.test(source), name + " contains a disallowed raw-HTML/eval sink");
  const external = [...source.matchAll(/https?:\/\/(?!www\.w3\.org\/2000\/svg)[^\s"'<>)]+/g)].map((m) => m[0]);
  assert(external.length === 0, name + " references external URLs: " + external.join(", "));
}

// 4. The SPA talks to the four local endpoints and uses safe DOM text APIs.
for (const endpoint of ["/api/meta", "/api/generate", "/api/export", "/api/health"]) {
  // /api/health is exercised by HTTP tests; the SPA itself only needs the first three.
  if (endpoint !== "/api/health") assert(js.includes('"' + endpoint + '"'), "SPA does not call " + endpoint);
}
assert(js.includes("textContent"), "SPA should render text with textContent");
assert(js.includes("replaceChildren"), "SPA should rebuild lists with replaceChildren");
assert(js.includes("aria-busy"), "SPA should expose busy state for assistive tech");

// 5. CSS has balanced braces and reduced-motion support.
assert((css.match(/\{/g) || []).length === (css.match(/\}/g) || []).length, "styles.css braces are unbalanced");
assert(css.includes("prefers-reduced-motion"), "styles.css should respect reduced motion");
assert(css.includes("@media"), "styles.css should include responsive rules");
assert(html.includes('lang="zh-CN"'), "index.html should declare Chinese");
assert(html.includes('name="viewport"'), "index.html should be responsive");
assert(html.includes('rel="icon"'), "index.html should declare the favicon");

// 6. SVG sprite references used by static markup resolve to symbols in the same file.
const symbolIds = new Set([...html.matchAll(/<symbol id="([^"]+)"/g)].map((match) => match[1]));
const staticUses = [...html.matchAll(/href="#(i-[^"]+)"/g)].map((match) => match[1]);
const unresolved = staticUses.filter((id) => !symbolIds.has(id));
assert(unresolved.length === 0, "unresolved SVG sprite references: " + unresolved.join(", "));
for (const family of ["monogram", "abstract", "emblem", "wordmark"]) {
  assert(symbolIds.has("i-family-" + family), "missing family icon symbol: " + family);
}

console.log(
  "JS smoke passed: syntax valid; " + referenced.length + " element ids referenced and present; " +
  symbolIds.size + " sprite symbols; no raw HTML sinks or external assets; " + checks + " assertions."
);
