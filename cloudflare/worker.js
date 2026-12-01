// The finder's web page, hosted free on Cloudflare Workers.
// Password-protected (username "ari", password from the FFPASSWORD secret).
// "Search now" starts the Search workflow on GitHub; results are read from the
// repo's `results` branch. GH_TOKEN needs Actions read/write + Contents read.

const REPO = "ariosak-1/fashionchecker";
const WORKFLOW = "search.yml";

function gh(env, path, init = {}) {
  return fetch(`https://api.github.com/repos/${REPO}${path}`, {
    ...init,
    headers: {
      Authorization: `Bearer ${env.GH_TOKEN}`,
      Accept: "application/vnd.github+json",
      "User-Agent": "fashionfinder",
      "X-GitHub-Api-Version": "2022-11-28",
      ...(init.headers || {}),
    },
  });
}

function authorized(request, env) {
  const h = request.headers.get("Authorization") || "";
  if (!h.startsWith("Basic ") || !env.FFPASSWORD) return false;
  const [user, ...rest] = atob(h.slice(6)).split(":");
  const pass = rest.join(":");
  return user === "ari" && pass.length === env.FFPASSWORD.length &&
    crypto.subtle.timingSafeEqual(new TextEncoder().encode(pass), new TextEncoder().encode(env.FFPASSWORD));
}

const json = (data, status = 200) =>
  new Response(JSON.stringify(data), { status, headers: { "content-type": "application/json" } });

async function results(env) {
  const r = await gh(env, "/contents/results.json?ref=results", { headers: { Accept: "application/vnd.github.raw" } });
  const data = r.ok ? await r.json() : { looks: {}, results: {} };
  if (!Object.keys(data.looks || {}).length) {
    const l = await gh(env, "/contents/looks?ref=main");
    if (l.ok) for (const d of await l.json()) if (d.type === "dir") data.looks[d.name] = d.name.replace(/-/g, " ");
  }
  return data;
}

async function status(env) {
  const r = await gh(env, `/actions/workflows/${WORKFLOW}/runs?per_page=1`);
  if (!r.ok) return { state: "unknown" };
  const run = (await r.json()).workflow_runs?.[0];
  if (!run) return { state: "never" };
  return { state: run.status, conclusion: run.conclusion, started: run.run_started_at || run.created_at,
           event: run.event, url: run.html_url };
}

export default {
  async fetch(request, env) {
    if (!authorized(request, env)) {
      return new Response("Password required", { status: 401, headers: { "WWW-Authenticate": 'Basic realm="Fashion Finder"' } });
    }
    const url = new URL(request.url);
    if (url.pathname === "/api/results") return json(await results(env));
    if (url.pathname === "/api/status") return json(await status(env));
    if (url.pathname === "/api/search" && request.method === "POST") {
      const { look } = await request.json().catch(() => ({}));
      const r = await gh(env, `/actions/workflows/${WORKFLOW}/dispatches`, {
        method: "POST", body: JSON.stringify({ ref: "main", inputs: { look: String(look || "all") } }),
      });
      return json({ ok: r.ok, status: r.status }, r.ok ? 200 : 502);
    }
    return new Response(PAGE, { headers: { "content-type": "text/html; charset=utf-8" } });
  },
};

const PAGE = `<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Fashion Finder</title>
<style>
:root{color-scheme:light dark;--bg:light-dark(#fff,#141012);--ink:light-dark(#17120f,#f3ece8);--mute:light-dark(#6b625d,#b5aba5);--line:light-dark(#e6dfda,#2f2729);--red:#b8122b;--gold:#c9a227}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,sans-serif}
header{background:var(--red);color:#fff;padding:20px max(4vw,16px)}
h1{margin:0;font:600 28px/1.1 Georgia,serif}
main{padding:20px max(4vw,16px);max-width:1240px;margin:0 auto}
.bar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-bottom:8px}
select,button{font:inherit;font-size:16px;min-height:44px;padding:0 14px;border-radius:6px;border:1px solid var(--line);background:var(--bg);color:var(--ink)}
button{background:var(--red);color:#fff;border-color:var(--red);font-weight:600;cursor:pointer}
button:disabled{opacity:.6;cursor:default}
#status{color:var(--mute);font-size:14px;margin:6px 0 18px}
h2{font:600 20px/1.2 Georgia,serif;margin:22px 0 10px}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:14px}
.card{border:1px solid var(--line);border-radius:6px;overflow:hidden;color:inherit;text-decoration:none;display:flex;flex-direction:column}
.card img{width:100%;aspect-ratio:4/5;object-fit:cover;background:var(--line)}
.card div{padding:8px 10px;font-size:13px;line-height:1.4}
.card b{font-size:14px}
.muted{color:var(--mute)}
.empty{color:var(--mute);padding:20px 0}
</style></head><body>
<header><h1>Fashion Finder</h1></header>
<main>
<div class="bar"><select id="look" aria-label="Piece to find"></select><button id="go">Search now</button></div>
<div id="status">Loading…</div>
<div id="out"></div>
</main>
<script>
{
const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const GROUPS = [["exact","Exact match"],["same_collection","Same collection"],["unchecked","Closest by image"],["lookalike","Lookalikes"]];
let data = {looks:{}, results:{}}, polling = null;

function card(r){
  return '<a class="card" href="'+esc(r.url)+'" target="_blank" rel="noopener">'+
    '<img src="'+esc(r.image_url)+'" alt="" loading="lazy" referrerpolicy="no-referrer">'+
    '<div><b>'+esc(r.source)+'</b> '+esc(r.price)+'<br>'+esc((r.title||"").slice(0,90))+
    '<br><span class="muted">'+esc(r.reason)+'</span>'+
    '<br><span class="muted">Found '+esc(r.first_seen)+'</span></div></a>';
}
function render(){
  const id = $("#look").value, rows = Object.values((data.results||{})[id]||{});
  let html = "";
  for (const [v,label] of GROUPS){
    const g = rows.filter(r => r.verdict === v).sort((a,b) => (b.score||0)-(a.score||0));
    if (g.length) html += "<h2>"+label+" ("+g.length+")</h2><div class='cards'>"+g.slice(0,60).map(card).join("")+"</div>";
  }
  $("#out").innerHTML = html || "<p class='empty'>No matches saved yet. Press Search now.</p>";
}
async function loadResults(){
  data = await (await fetch("/api/results")).json();
  const sel = $("#look"), keep = sel.value;
  sel.innerHTML = Object.entries(data.looks||{}).map(([k,v]) => '<option value="'+esc(k)+'">'+esc(v)+'</option>').join("");
  if (keep) sel.value = keep;
  render();
}
async function checkStatus(){
  const s = await (await fetch("/api/status")).json();
  const busy = s.state === "queued" || s.state === "in_progress";
  $("#go").disabled = busy;
  const when = s.started ? new Date(s.started).toLocaleString() : "";
  $("#status").textContent = busy ? "Searching… started "+when+". This takes a few minutes; results appear here when it's done."
    : s.state === "never" ? "No searches yet."
    : "Last search "+when+(s.conclusion && s.conclusion !== "success" ? " ("+s.conclusion+")" : "");
  if (busy && !polling) polling = setInterval(tick, 20000);
  if (!busy && polling){ clearInterval(polling); polling = null; await loadResults(); }
}
async function tick(){ try { await checkStatus(); } catch {} }
$("#go").addEventListener("click", async () => {
  $("#go").disabled = true; $("#status").textContent = "Starting search…";
  const r = await fetch("/api/search", {method:"POST", body: JSON.stringify({look: $("#look").value || "all"})});
  if (!r.ok){ $("#status").textContent = "Couldn't start the search. Check the GitHub token."; $("#go").disabled = false; return; }
  setTimeout(tick, 6000);
});
$("#look").addEventListener("change", render);
loadResults().then(checkStatus).catch(() => { $("#status").textContent = "Couldn't load results."; });
}
</script></body></html>`;
