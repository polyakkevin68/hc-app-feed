// 1) Óránként elindítja a GitHub Actions "Build feed" workflow-t.
// 2) /unas/<endpoint> proxy az UNAS API felé (a GitHub gépeit az UNAS blokkolja).
async function dispatch(env) {
  const url = `https://api.github.com/repos/${env.GITHUB_OWNER}/${env.GITHUB_REPO}/actions/workflows/build-feed.yml/dispatches`;
  const res = await fetch(url, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.GITHUB_TOKEN}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "hc-feed-cron",
    },
    body: JSON.stringify({ ref: "main" }),
  });
  if (res.status !== 204) {
    throw new Error(`GitHub dispatch failed: ${res.status} ${await res.text()}`);
  }
}

async function proxyUnas(req, env, endpoint) {
  if (!env.PROXY_KEY || req.headers.get("X-Proxy-Key") !== env.PROXY_KEY) {
    return new Response("Forbidden\n", { status: 403 });
  }
  if (!/^[A-Za-z]+$/.test(endpoint)) {
    return new Response("Bad endpoint\n", { status: 400 });
  }
  const headers = { "Content-Type": "application/xml" };
  const auth = req.headers.get("Authorization");
  if (auth) headers.Authorization = auth;
  const res = await fetch(`https://api.unas.eu/shop/${endpoint}`, {
    method: "POST",
    headers,
    body: req.body,
  });
  return new Response(res.body, {
    status: res.status,
    headers: { "Content-Type": res.headers.get("Content-Type") || "application/xml" },
  });
}

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(dispatch(env));
  },
  async fetch(req, env) {
    const u = new URL(req.url);
    if (u.pathname.startsWith("/unas/") && req.method === "POST") {
      return proxyUnas(req, env, u.pathname.slice(6));
    }
    // Kézi teszt: GET /run?key=<RUN_KEY>
    if (u.pathname === "/run" && env.RUN_KEY && u.searchParams.get("key") === env.RUN_KEY) {
      await dispatch(env);
      return new Response("Workflow elindítva\n");
    }
    return new Response("hc feed cron\n");
  },
};
