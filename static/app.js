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
const make = (tag, text, cls) => Object.assign(document.createElement(tag), { textContent: text ?? "", className: cls || "" });
let posts = [];
async function load() {
  posts = await api("/posts?q=" + encodeURIComponent($("#search").value));
  render();
}
function render() {
  const open = posts.filter(p => !p.returned);
  $("#stats").replaceChildren(...[["Open lost", open.filter(p => p.kind === "lost").length], ["Open found", open.filter(p => p.kind === "found").length], ["Returned", posts.length - open.length]].map(([label, n]) => {
    const box = make("div"); box.append(make("b", n), make("span", label)); return box;
  }));
  const kind = $("#fkind").value, cat = $("#fcat").value, status = $("#fstatus").value;
  const shown = posts.filter(p => (!kind || p.kind === kind) && (!cat || p.category === cat) &&
    (!status || (status === "mine" ? p.is_mine : p.returned === (status === "returned"))));
  $("#rows").replaceChildren(...shown.map(card));
  if (!shown.length) $("#rows").append(make("li", "No posts match. Change the filters or add one."));
}
function card(p) {
  const li = make("li", "", p.kind);
  const icons = { Electronics: "📱", Bags: "🎒", Accessories: "⌚", Stationery: "✏️", "ID and cards": "🪪", Keys: "🔑", Books: "📚" };
  li.append(p.photo ? Object.assign(make("img", "", "photo"), { src: p.photo, alt: p.item, loading: "lazy" }) : make("div", icons[p.category] || "📦", "icon"), make("strong", p.item), make("span", p.returned ? "returned" : p.kind, "tag"), make("p", `${p.category} · ${p.place} · ${p.day}`));
  if (p.description) li.append(make("p", p.description));
  li.append(make("p", "Contact: " + p.contact));
  const change = async (path, method, data) => { await api(path, method, data); await load(); };
  if (p.is_mine && !p.returned) {
    const matches = posts.filter(o => !o.returned && !o.is_mine && o.kind !== p.kind && o.category === p.category);
    if (matches.length) li.append(make("p", "Possible matches: " + matches.map(o => `${o.item} (${o.place})`).join(", "), "match"));
  }
  for (const c of p.claims) {
    li.append(make("p", `Request from ${c.email}: ${c.message} [${c.status}]`, "match"));
    if (c.status === "pending" && !p.returned) for (const [label, s] of [["Accept", "accepted"], ["Reject", "rejected"]])
      li.append(button(label, () => change("/claims/" + c.id, "PATCH", { status: s })));
  }
  if (p.my_claim) li.append(make("p", "Your request: " + p.my_claim, "match"));
  else if (!p.is_mine && !p.returned) {
    const input = make("input");
    input.maxLength = 300;
    input.placeholder = p.kind === "found" ? "Prove it is yours: describe a detail" : "Where did you find it?";
    li.append(input, button(p.kind === "found" ? "This is mine" : "I found this", () => change(`/posts/${p.id}/claims`, "POST", { message: input.value })));
  }
  if (p.can_edit) {
    if (!p.returned) li.append(button("Mark returned", () => change("/posts/" + p.id, "PATCH", {})));
    li.append(button("Delete", async () => { await change("/posts/" + p.id, "DELETE"); }));
  }
  return li;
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
  run(async () => { await api("/posts", "POST", { ...Object.fromEntries(new FormData(entry)), photo }); entry.reset(); photo = ""; $("#preview").hidden = true; campus(); $("#msg").textContent = "Item posted."; await load(); });
};
$("#search").oninput = () => run(load);
for (const id of ["#fkind", "#fcat", "#fstatus"]) $(id).onchange = render;
$("#logout").onclick = () => run(async () => { await api("/logout", "POST"); location.reload(); });
$("#theme").onclick = e => { e.target.textContent = document.body.classList.toggle("dark") ? "☀️" : "🌙"; };
let photo = "";
$("#photo").onchange = e => run(async () => {
  photo = ""; $("#preview").hidden = true;
  const file = e.target.files[0];
  if (!file) return;
  const img = await createImageBitmap(file).catch(() => { throw new Error("That file is not a supported image."); });
  const scale = Math.min(1, 480 / Math.max(img.width, img.height));
  const canvas = Object.assign(document.createElement("canvas"), { width: Math.round(img.width * scale), height: Math.round(img.height * scale) });
  canvas.getContext("2d").drawImage(img, 0, 0, canvas.width, canvas.height);
  photo = canvas.toDataURL("image/jpeg", 0.7);
  $("#preview").src = photo; $("#preview").hidden = false;
});
async function campus() {
  const s = await (await fetch("/api/stats")).json();
  $("#campus").textContent = `${s.total} reports · ${s.open} open · ${s.returned} returned to their owners`;
}
campus().catch(() => {});
api("/me").then(signedIn).catch(() => {});
