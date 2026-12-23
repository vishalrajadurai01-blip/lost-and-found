const $ = s => document.querySelector(s);
const auth = $("#auth"), entry = $("#entry");
let user;
async function api(path, method = "GET", data) {
  const r = await fetch("/api" + path, { method, headers: { "Content-Type": "application/json", "X-Requested-With": "fetch" }, body: data && JSON.stringify(data) });
  const out = r.status === 204 ? null : await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(out.error || "Request failed. Try again.");
  return out;
}
const run = fn => fn().catch(e => { $("#msg").textContent = e.message; });
function button(label, fn) {
  const b = document.createElement("button");
  b.textContent = label; b.onclick = () => run(fn); return b;
}
async function load() {
  const posts = await api("/posts?q=" + encodeURIComponent($("#search").value));
  $("#rows").replaceChildren(...posts.map(p => {
    const li = document.createElement("li"), t = document.createElement("strong"), d = document.createElement("p");
    t.textContent = `${p.kind.toUpperCase()}: ${p.item}${p.returned ? " (returned)" : ""}`;
    d.textContent = `${p.place}, ${p.day}. Contact: ${p.contact}`;
    li.append(t, d);
    if (p.can_edit) {
      if (!p.returned) li.append(button("Mark returned", async () => { await api("/posts/" + p.id, "PATCH", {}); await load(); }));
      li.append(button("Delete", async () => { await api("/posts/" + p.id, "DELETE"); await load(); }));
    }
    return li;
  }));
}
async function signedIn(u) {
  user = u; auth.hidden = true; $("#app").hidden = false; $("#msg").textContent = "";
  $("#who").textContent = `${u.email} (${u.role})`; await load();
}
auth.onsubmit = e => {
  e.preventDefault();
  const data = Object.fromEntries(new FormData(auth)), action = e.submitter?.value || "login";
  run(async () => signedIn(await api("/" + action, "POST", data)));
};
entry.onsubmit = e => {
  e.preventDefault();
  run(async () => { await api("/posts", "POST", Object.fromEntries(new FormData(entry))); entry.reset(); $("#msg").textContent = "Item posted."; await load(); });
};
$("#search").oninput = () => run(load);
$("#logout").onclick = () => run(async () => { await api("/logout", "POST"); location.reload(); });
api("/me").then(signedIn).catch(() => {});
