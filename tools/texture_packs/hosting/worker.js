import catalog from "./catalog.json";

const headers = {
  "X-Robots-Tag": "noindex, nofollow, noarchive",
  "Cache-Control": "private, no-store, no-transform",
  "X-Content-Type-Options": "nosniff",
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Expose-Headers": "Content-Range, Accept-Ranges",
};

function reject(status = 404) {
  return new Response(null, {status, headers});
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/robots.txt") {
      return new Response("User-agent: *\nDisallow: /\n", {headers});
    }
    const pack = catalog.packs.find(p => p.path === url.pathname);
    if (!pack || url.search) return reject();
    if (request.method === "OPTIONS") {
      return new Response(null, {status: 204, headers: {
        ...headers, "Access-Control-Allow-Methods": "GET, OPTIONS",
        "Access-Control-Allow-Headers": "Range, X-Majin-Pack",
        "Access-Control-Max-Age": "86400",
      }});
    }
    if (request.method !== "GET" || request.headers.get("X-Majin-Pack") !== "1") return reject();
    const range = /^bytes=(\d+)-(\d+)$/.exec(request.headers.get("Range") || "");
    if (!range) return reject(416);
    const start = Number(range[1]), end = Number(range[2]);
    if (start >= pack.size || start % catalog.chunk !== 0 ||
        end !== Math.min(start + catalog.chunk, pack.size) - 1) return reject(416);
    const file = new URL("/" + pack.scale + "-" + start / catalog.chunk + ".bin", url);
    const asset = await env.ASSETS.fetch(file.href);
    if (asset.status !== 200) return reject(503);
    return new Response(asset.body, {status: 206, headers: {
      ...headers, "Content-Type": "application/octet-stream", "Accept-Ranges": "bytes",
      "Content-Range": `bytes ${start}-${end}/${pack.size}`,
    }});
  },
};
