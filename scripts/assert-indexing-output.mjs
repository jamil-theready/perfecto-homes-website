import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const output = path.resolve(process.argv[2] || "out");
const site = "https://www.perfectohomesrealestate.com";
const excluded = new Set([
  "/thank-you", "/admin", "/webinar", "/Contact-Us",
  "/peru/hatuchay-valle-restaurant-urubamba",
]);

const robotsPath = path.join(output, "robots.txt");
const sitemapPath = path.join(output, "sitemap.xml");
assert.ok(fs.existsSync(robotsPath), "Static export is missing robots.txt");
assert.ok(fs.existsSync(sitemapPath), "Static export is missing sitemap.xml");

const robots = fs.readFileSync(robotsPath, "utf8");
for (const directive of [
  "User-Agent: *", "Allow: /", "Disallow: /thank-you",
  "Disallow: /admin/", "Disallow: /webinar", `Sitemap: ${site}/sitemap.xml`,
]) assert.ok(robots.includes(directive), `robots.txt is missing ${directive}`);

const sitemap = fs.readFileSync(sitemapPath, "utf8");
assert.match(sitemap, /<urlset\b/, "Expected a complete sitemap URL set");
const urls = [...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map((match) => match[1]);
assert.ok(urls.length > 0, "Sitemap has no URLs");
assert.equal(new Set(urls).size, urls.length, "Sitemap contains duplicate URLs");

// Check visible anchor text in the exported page body. Menus, preload hints
// and serialized Next.js data are not contextual links.
const links = new Map();
for (const url of urls) {
  const parsed = new URL(url);
  assert.equal(parsed.origin, site, `Sitemap contains a foreign origin: ${url}`);
  assert.ok(!excluded.has(parsed.pathname), `Excluded route is in sitemap: ${url}`);
  assert.ok(!parsed.pathname.startsWith("/About-Us/"), `Legacy route is in sitemap: ${url}`);
  const file = path.join(output, parsed.pathname === "/" ? "index.html" : `${parsed.pathname}.html`);
  assert.ok(fs.existsSync(file), `Sitemap URL has no exported HTML: ${url}`);
  const html = fs.readFileSync(file, "utf8");
  const ranks = [...html.matchAll(/<h([1-6])\b/gi)].map((match) => Number(match[1]));
  assert.equal(ranks.filter((rank) => rank === 1).length, 1, `Expected a single page heading: ${url}`);
  for (let i = 1; i < ranks.length; i++) {
    assert.ok(ranks[i] <= ranks[i - 1] + 1, `Skipped heading level h${ranks[i - 1]} to h${ranks[i]}: ${url}`);
  }
  assert.ok(html.includes(`<link rel="canonical" href="${url}"`), `Sitemap URL lacks its own canonical: ${url}`);
  assert.ok(!/<meta name="(?:robots|googlebot)" content="[^"]*\b(?:noindex|nofollow|none)\b/i.test(html), `Sitemap includes a restricted page: ${url}`);
  const visible = html.replace(/<!--[\s\S]*?-->|<(script|style|template)\b[^>]*>[\s\S]*?<\/\1>/gi, "");
  const main = visible.match(/<main\b[^>]*>([\s\S]*?)<\/main>/i)?.[1] ?? "";
  const anchors = [];
  for (const [, attrs, body] of main.matchAll(/<a\b([^>]*)>([\s\S]*?)<\/a>/gi)) {
    const href = attrs.match(/\shref=["']([^"']+)["']/i)?.[1];
    const text = body.replace(/<[^>]*>/g, "").replace(/\s+/g, " ").trim();
    if (!href || !text || /\srel=["'][^"']*\bnofollow\b/i.test(attrs)) continue;
    anchors.push({ href: href.startsWith(site + "/") ? href.slice(site.length) : href, text });
  }
  links.set(parsed.pathname, anchors);
}

function requireLink(from, to, label) {
  assert.ok(links.has(from) && links.has(to), `Missing public sitemap route for ${from} → ${to}`);
  assert.ok(links.get(from).some(({ href, text }) => href === to && (!label || text === label)),
    `Missing crawlable link from ${from} to ${to}${label ? ` (${label})` : ""}`);
}

const hospitality = "/blog/hospitality-investment-opportunities-cusco-peru";
requireLink("/", "/communities", "View all communities");
requireLink("/", "/communities/peru");
requireLink("/communities", "/communities/peru");
requireLink("/communities/peru", "/communities");
requireLink("/communities", hospitality);
requireLink("/communities/peru", hospitality);

// A missing or noindex post could disappear from both the sitemap and export.
// Use the same public content directory as the blog, never the draft queue.
const guides = fs.readdirSync(new URL("../content/blog/", import.meta.url))
  .filter((file) => file.endsWith(".md"))
  .map((file) => `/blog/${file.slice(0, -3)}`);
for (const guide of guides) {
  requireLink("/blog", guide);
  assert.ok(guides.length === 1 || guides.some((other) =>
    other !== guide && links.get(other)?.some(({ href }) => href === guide)
  ), `No other guide links to ${guide}`);
}

// Derive expected routes from real exported HTML. This automatically covers newly
// published Markdown while ignoring canonical duplicates and excluded pages.
function* htmlFiles(directory) {
  for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
    if (entry.name === "_next") continue;
    const file = path.join(directory, entry.name);
    if (entry.isDirectory()) yield* htmlFiles(file);
    else if (entry.name.endsWith(".html")) yield file;
  }
}

for (const file of htmlFiles(output)) {
  const html = fs.readFileSync(file, "utf8");
  const canonical = html.match(/<link rel="canonical" href="([^"]+)"/)?.[1];
  if (!canonical || /<meta name="robots" content="[^"]*noindex/.test(html)) continue;
  const relative = path.relative(output, file).replaceAll(path.sep, "/");
  const route = relative === "index.html" ? "/" : `/${relative.replace(/\.html$/, "")}`;
  if (excluded.has(route) || route.startsWith("/About-Us/")) continue;
  const expected = new URL(route, site).href.replace(/\/$/, "");
  if (canonical.replace(/\/$/, "") !== expected) continue;
  assert.ok(urls.includes(canonical), `Indexable exported page is missing from sitemap: ${canonical}`);
}

console.log(`Indexing output passed: robots.txt and ${urls.length} canonical sitemap URLs.`);
