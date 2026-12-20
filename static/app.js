"use strict";
/* Cook Without Shopping: the whole interface.
   BASE is the address the app runs under: "/" on a laptop, "/groupN/" on the server. Screens are drawn from the
   functions in VIEWS; the data comes from the Flask API (app.py). */

// ------------------------------------------------------------ small helpers
const $ = (s, el = document) => el.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const app = $("#app");
const BASE = document.body.dataset.base;   // filled in by Flask, see templates/index.html
let toastTimer;
function toast(msg) { const t = $("#toast"); t.textContent = msg; t.classList.add("show"); clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove("show"), 2200); }
const plural = (n, one, many) => `${n} ${n === 1 ? one : (many || one + "s")}`;
const fmt = n => Number(n).toLocaleString("en");

const ICON = {
  // a house with a chef's hat and a smile, the small version of static/logo.svg
  logo: '<svg aria-hidden="true" viewBox="2 0 116 122"><path d="M31 66V58C9 57 8 28 30 26.5 34 7 59 4 68 16.5 83 6 105 18 99.5 35 115 41 109 60 90 58v8z" fill="#fff" stroke="#1C2B4A" stroke-width="7" stroke-linejoin="round"/><path d="M46 38v12M60.5 33.5v16.5M75 38v12" stroke="#1C2B4A" stroke-width="5.5" stroke-linecap="round"/><path d="M24 66h73v37a13 13 0 0 1-13 13H37a13 13 0 0 1-13-13z" fill="#1C2B4A" stroke="#1C2B4A" stroke-width="3" stroke-linejoin="round"/><circle cx="46" cy="83" r="5" fill="#fff"/><circle cx="75" cy="83" r="5" fill="#fff"/><path d="M46.5 95.5c6 9.5 22 9.5 28 0" stroke="#FF7F5C" stroke-width="6" fill="none" stroke-linecap="round"/></svg>',
  heart: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20.5s-7.5-4.6-9.3-9.2C1.4 7.9 3.6 4.5 7.1 4.5c2 0 3.6 1.1 4.9 2.8 1.3-1.7 2.9-2.8 4.9-2.8 3.5 0 5.7 3.4 4.4 6.8-1.8 4.6-9.3 9.2-9.3 9.2z" fill="currentColor" fill-opacity="var(--fill,0)" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>',
  plus: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3.5v9M3.5 8h9" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>',
  check: '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 8.5l3 3L12.5 5" stroke="currentColor" stroke-width="2.2" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  book: '<svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5.5C4 4.7 4.7 4 5.5 4H11v15H5.5C4.7 19 4 18.3 4 17.5z M20 5.5C20 4.7 19.3 4 18.5 4H13v15h5.5c.8 0 1.5-.7 1.5-1.5z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/></svg>',
  x: '<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M4.5 4.5l7 7M11.5 4.5l-7 7" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>',
  back: '<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><path d="M10 3.5L5.5 8 10 12.5" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  search: '<svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="6.5" stroke="#6F736C" stroke-width="2" fill="none"/><path d="M16 16l4 4" stroke="#6F736C" stroke-width="2" stroke-linecap="round"/></svg>',
  warn: '<svg width="14" height="14" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4 21 19.500H3z M12 10v4.5 M12 17v.1" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  ban: '<svg width="14" height="14" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.5" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/><path d="M6 18 18 6" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  info: '<svg width="14" height="14" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.5" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/><path d="M12 11v5 M12 8v.1" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  star: '<svg width="14" height="14" viewBox="0 0 24 24" aria-hidden="true"><path d="m12 3.5 2.6 5.4 5.9.8-4.3 4.1 1 5.900L12 16.900l-5.2 2.8 1-5.900L3.5 9.700l5.9-.8z" fill="currentColor"/></svg>',
  flame: '<svg width="14" height="14" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3.500c.5 3.5 5.5 5.5 5.5 10.500a5.5 5.5 0 0 1-11 0c0-2 1-3.3 2-4.5.5 1.5 1.3 2 2 2 .5-2.5-.5-5 1.5-8z" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  tool: '<svg width="14" height="14" viewBox="0 0 24 24" aria-hidden="true"><circle cx="9.5" cy="13" r="5.5" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/><path d="M14.5 10.5 21 7" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  filter: '<svg width="15" height="15" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M7 12h10M10 17h4" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  play: '<svg width="14" height="14" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.500v13l10.5-6.500z" fill="currentColor"/></svg>',
  fridge: '<svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><rect x="6" y="3" width="12" height="18" rx="2.5" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/><path d="M6 10h12M9 6v1.500M9 13v3" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  bowl: '<svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path d="M3.5 12h17a8.5 8 0 0 1-17 0z M9 8.500c0-1.5 1.2-1.5 1.2-3.200M13.5 8.500c0-1.5 1.2-1.5 1.2-3.2" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  listI: '<svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6.500h11M9 12h11M9 17.500h11M4.5 6.500v.1M4.5 12v.1M4.5 17.500v.1" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  next: '<svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true"><path d="m9.5 5 7 7-7 7" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  clock: '<svg width="13" height="13" viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="9" r="5.5" stroke="currentColor" stroke-width="1.6" fill="none"/><path d="M8 6.5V9l1.6 1.2M6.5 2h3" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>',
};

// Food stickers, the same drawings as in the Figma file.
const FOOD = {
  soup: '<path d="M14 48 H86 C86 72 70 84 50 84 C30 84 14 72 14 48Z" fill="#5B86B5"/><ellipse cx="50" cy="48" rx="36" ry="10" fill="#EE8A3A"/><circle cx="40" cy="47" r="4" fill="#4E9A5E"/><circle cx="58" cy="50" r="4" fill="#FBE29A"/><path d="M40 32 c-4 -5 4 -8 0 -14 M58 32 c-4 -5 4 -8 0 -14" stroke="#B9BDB4" stroke-width="3.5" fill="none" stroke-linecap="round"/>',
  salad: '<path d="M24 48 C18 34 32 24 40 32 C42 18 60 18 62 32 C74 24 84 36 76 48Z" fill="#6DB27C"/><path d="M34 46 C34 38 42 36 46 42 M56 44 C58 36 68 36 68 44" stroke="#3B7A49" stroke-width="3" fill="none" stroke-linecap="round"/><circle cx="52" cy="42" r="8" fill="#E0533D"/><path d="M14 48 H86 C86 72 70 84 50 84 C30 84 14 72 14 48Z" fill="#D99A5B"/>',
  pasta: '<ellipse cx="50" cy="64" rx="40" ry="18" fill="#E6E9E1"/><path d="M22 58 C24 36 76 36 78 58 C76 70 24 70 22 58Z" fill="#F4C04A"/><path d="M28 58 C34 46 46 46 50 58 M44 60 C50 44 66 46 72 58 M34 50 C46 42 60 42 66 50" stroke="#D99A2B" stroke-width="3" fill="none" stroke-linecap="round"/><path d="M38 44 C42 32 58 32 62 44 C58 50 42 50 38 44Z" fill="#D6402B"/><path d="M50 34 C52 26 60 26 62 28 C60 34 56 36 50 34Z" fill="#4E9A5E"/>',
  rice: '<path d="M22 50 C22 28 78 28 78 50Z" fill="#FFFFFF" stroke="#D8DBD2" stroke-width="2.5"/><path d="M36 42 l5 -3 M48 36 l5 2 M60 42 l5 -2 M44 46 l5 1" stroke="#C9CDC2" stroke-width="3" stroke-linecap="round"/><path d="M14 50 H86 C86 72 70 84 50 84 C30 84 14 72 14 50Z" fill="#B4432F"/><path d="M24 60 H76" stroke="#E8A79B" stroke-width="3" stroke-linecap="round"/>',
  bread: '<path d="M18 44 C14 28 32 22 50 22 C68 22 86 28 82 44 C81 48 78 50 76 51 V76 C76 80 74 82 70 82 H30 C26 82 24 80 24 76 V51 C22 50 19 48 18 44Z" fill="#D99A5B"/><path d="M30 46 C26 34 38 31 50 31 C62 31 74 34 70 46 C69 48 67 49 66 50 V73 H34 V50 C33 49 31 48 30 46Z" fill="#F7DDB0"/>',
  cake: '<path d="M16 54 L64 28 C76 30 84 40 84 54Z" fill="#F7C9C0"/><path d="M16 54 H84 V78 H16Z" fill="#F7DDB0"/><path d="M16 64 H84" stroke="#E0533D" stroke-width="5"/><circle cx="62" cy="24" r="7" fill="#D6402B"/>',
  cookie: '<circle cx="50" cy="50" r="34" fill="#D99A5B"/><circle cx="50" cy="50" r="28" fill="#E5B070"/><circle cx="40" cy="38" r="5" fill="#5B3A24"/><circle cx="62" cy="42" r="5" fill="#5B3A24"/><circle cx="38" cy="60" r="5" fill="#5B3A24"/><circle cx="58" cy="64" r="5" fill="#5B3A24"/><circle cx="50" cy="51" r="4" fill="#5B3A24"/>',
  drink: '<path d="M26 28 H74 L67 84 H33Z" fill="#E9F1F5" stroke="#B9C7CF" stroke-width="2.5" stroke-linejoin="round"/><path d="M29 44 H71 L66 80 H34Z" fill="#EE8A3A"/><circle cx="72" cy="28" r="12" fill="#F4C04A"/><circle cx="72" cy="28" r="7" fill="#FBE7A0"/><path d="M46 60 L56 10" stroke="#B4432F" stroke-width="4" stroke-linecap="round"/>',
  meat: '<path d="M62 18 C82 22 88 44 74 58 C64 68 50 66 42 70 L34 62 C38 54 34 40 42 28 C47 20 54 16 62 18Z" fill="#C9793F"/><path d="M60 26 C70 28 76 36 74 46" stroke="#E9A873" stroke-width="4" fill="none" stroke-linecap="round"/><path d="M38 66 L24 80" stroke="#F6F0E4" stroke-width="9" stroke-linecap="round"/><circle cx="19" cy="78" r="6" fill="#F6F0E4"/><circle cx="27" cy="86" r="6" fill="#F6F0E4"/>',
  fish: '<path d="M14 50 C26 28 56 26 70 48 L88 34 C84 46 84 54 88 66 L70 52 C56 74 26 72 14 50Z" fill="#5B86B5"/><circle cx="30" cy="46" r="4" fill="#FFFFFF"/><circle cx="30" cy="46" r="2" fill="#1C1F1B"/><path d="M42 38 C48 46 48 54 42 62 M54 40 C59 46 59 54 54 60" stroke="#A9C3DD" stroke-width="3" fill="none" stroke-linecap="round"/>',
  sandwich: '<path d="M16 42 C16 24 32 18 50 18 C68 18 84 24 84 42Z" fill="#D99A5B"/><path d="M36 28 l4 -2 M50 26 l4 1 M64 31 l3 3" stroke="#F7DDB0" stroke-width="3" stroke-linecap="round"/><path d="M14 48 C22 42 28 54 36 48 C44 42 50 54 58 48 C66 42 72 54 86 48" stroke="#4E9A5E" stroke-width="7" fill="none" stroke-linecap="round"/><path d="M18 58 H82" stroke="#E0533D" stroke-width="6" stroke-linecap="round"/><path d="M18 66 H82 C82 78 74 82 66 82 H34 C26 82 18 78 18 66Z" fill="#8A4B2A"/>',
  pizza: '<path d="M14 30 C36 14 64 14 86 30 L50 88Z" fill="#F4C04A"/><path d="M12 32 C36 14 64 14 88 32" stroke="#D99A5B" stroke-width="9" fill="none" stroke-linecap="round"/><circle cx="42" cy="42" r="7" fill="#D6402B"/><circle cx="60" cy="44" r="7" fill="#D6402B"/><circle cx="50" cy="62" r="6" fill="#D6402B"/>',
  sauce: '<path d="M34 34 H66 V44 C74 50 76 56 76 66 C76 80 70 86 62 86 H38 C30 86 24 80 24 66 C24 56 26 50 34 44Z" fill="#E0533D"/><rect x="31" y="18" width="38" height="14" rx="4" fill="#2E6B47"/><rect x="32" y="56" width="36" height="18" rx="4" fill="#FBF3DC"/>',
  tomato: '<path d="M50 30 C50 24 52 18 56 15" stroke="#3B7A49" stroke-width="3" fill="none" stroke-linecap="round"/><circle cx="50" cy="57" r="33" fill="#E0533D"/><ellipse cx="37" cy="46" rx="8" ry="5" fill="#F28B74" transform="rotate(-30 37 46)"/><path d="M50 30 L56 20 L58 31 L69 28 L61 36 L70 42 L58 41 L52 50 L48 41 L36 43 L43 35 L33 29 L45 31 Z" fill="#4E9A5E"/>',
  egg: '<path d="M28 38 C30 20 56 16 68 26 C84 28 90 50 78 64 C70 82 42 86 28 72 C14 62 16 46 28 38Z" fill="#FFFFFF" stroke="#E6DDC8" stroke-width="2.5"/><circle cx="52" cy="50" r="14" fill="#F4C04A"/><circle cx="47" cy="45" r="4" fill="#FBE29A"/>',
  carrot: '<path d="M22 82 L60 36 C66 30 76 34 74 44 C73 48 70 50 66 52 Z" fill="#EE8A3A"/><path d="M40 62 l8 4 M50 50 l7 4 M32 72 l6 3" stroke="#D2691E" stroke-width="3" stroke-linecap="round"/><path d="M68 36 C70 24 78 18 86 16 C82 24 80 30 72 38 Z M70 38 C80 34 88 36 92 40 C84 44 78 44 72 42 Z" fill="#4E9A5E" stroke="#4E9A5E" stroke-width="3" stroke-linejoin="round"/>',
  onion: '<path d="M50 18 C56 32 78 42 78 62 C78 78 66 86 50 86 C34 86 22 78 22 62 C22 42 44 32 50 18Z" fill="#D99A5B"/><path d="M50 22 C44 40 40 60 46 84 M50 22 C58 40 62 60 56 84 M50 22 C36 42 30 62 36 82" stroke="#B87436" stroke-width="2.5" fill="none" stroke-linecap="round"/><path d="M44 88 l-4 6 M50 88 v7 M56 88 l4 6" stroke="#B87436" stroke-width="2.5" stroke-linecap="round"/><path d="M50 18 C49 12 52 8 55 6" stroke="#7FA36A" stroke-width="3" fill="none" stroke-linecap="round"/>',
  garlic: '<path d="M50 16 C54 30 80 40 80 62 C80 80 66 86 50 86 C34 86 20 80 20 62 C20 40 46 30 50 16Z" fill="#F6F0E4" stroke="#D8CBB2" stroke-width="2.5"/><path d="M50 26 C44 44 42 66 48 84 M50 26 C58 44 60 66 54 84 M36 46 C30 58 32 74 38 82 M64 46 C70 58 68 74 62 82" stroke="#D8CBB2" stroke-width="2" fill="none"/>',
  chili: '<path d="M70 28 C78 40 74 62 58 74 C44 84 26 86 18 80 C34 76 48 66 54 50 C58 40 60 32 70 28Z" fill="#D6402B"/><path d="M60 46 C58 56 52 64 44 70" stroke="#EE7A64" stroke-width="3" fill="none" stroke-linecap="round"/><path d="M64 30 C68 24 76 24 80 30 C76 30 72 32 70 34 Z" fill="#4E9A5E"/><path d="M74 26 C76 20 80 16 86 14" stroke="#3B7A49" stroke-width="3" fill="none" stroke-linecap="round"/>',
  pan: '<circle cx="42" cy="58" r="28" fill="#2B2E2A"/><circle cx="42" cy="58" r="21" fill="#3D413C"/><path d="M66 52 L94 42" stroke="#2B2E2A" stroke-width="8" stroke-linecap="round"/><path d="M34 24 c-4 -5 4 -8 0 -14 M44 24 c-4 -5 4 -8 0 -14 M54 24 c-4 -5 4 -8 0 -14" stroke="#B9BDB4" stroke-width="3" fill="none" stroke-linecap="round"/><path d="M30 52 C34 44 50 44 54 54 C58 66 40 70 32 64 C28 60 28 56 30 52Z" fill="#FFFFFF"/><circle cx="42" cy="57" r="6" fill="#F4C04A"/>',
  basil: '<path d="M20 80 C20 44 46 20 82 18 C82 54 58 80 20 80Z" fill="#4E9A5E"/><path d="M22 78 C40 60 56 44 76 24 M40 60 l-2 -12 M50 50 l10 2 M56 42 l-2 -10" stroke="#8CC59A" stroke-width="2.5" fill="none" stroke-linecap="round"/>',
  lemon: '<circle cx="50" cy="50" r="34" fill="#F4C04A"/><circle cx="50" cy="50" r="28" fill="#FBE7A0"/><path d="M50 22 V78 M22 50 H78 M30 30 L70 70 M70 30 L30 70" stroke="#F4C04A" stroke-width="3"/><circle cx="50" cy="50" r="4" fill="#F4C04A"/>',
};
const TYPE_FOOD = {veg: "carrot"};   // dish types that use an ingredient drawing
const dishPic = type => `<div class="dish-pic" aria-hidden="true"><svg viewBox="0 0 100 100">${FOOD[TYPE_FOOD[type] || type] || FOOD.pan}</svg></div>`;
function sticker(food, {x = 0, y = 0, r = 0, s = 1, cls = ""} = {}) {
  return `<div class="sticker ${cls}" aria-hidden="true" style="left:${x}px;top:${y}px;--r:${r}deg;--s:${s}"><svg viewBox="0 0 100 100">${FOOD[food]}</svg></div>`;
}

// ------------------------------------------------------------ session + API
let session = null;
try { session = JSON.parse(localStorage.getItem("cws_session") || "null"); } catch (e) { session = null; }
const SESSION_ID = Math.random().toString(36).slice(2, 10);   // one browser visit
let S = null;          // user state from the server
let META = {staples: [], default_staples: [], n_recipes: 0, allergens: [], avoid: [], units: []};
let lastList = null;   // last recommendation response

async function api(path, {method = "GET", body} = {}) {
  const headers = {"Content-Type": "application/json"};
  if (session) headers["X-Session"] = session.token;
  const res = await fetch(BASE + path.slice(1), {method, headers, body: body ? JSON.stringify(body) : undefined});
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && path.startsWith("/api/users/")) { signOut(true); throw new Error("signed out"); }
  if (!res.ok) throw new Error(data.error || "Something went wrong. Try again.");
  return data;
}
const U = p => `/api/users/${session.user_id}${p}`;
async function save(part) {
  Object.assign(S, part);
  await api(U("/state"), {method: "PUT", body: part});
}

let pending = [];
function log(type, extra = {}) {
  if (!session) return;
  pending.push({type, ...extra});
  if (pending.length >= 20) flush();
}
function flush() {
  if (!session || !pending.length) return;
  const events = pending; pending = [];
  api(U("/events"), {method: "POST", body: {session_id: SESSION_ID, events}}).catch(() => {});
}
setInterval(flush, 4000);
addEventListener("pagehide", flush);

function setSession(s) { session = s; localStorage.setItem("cws_session", JSON.stringify(s)); }
function signOut(expired) {
  if (session) api("/api/logout", {method: "POST"}).catch(() => {});
  session = null; S = null; localStorage.removeItem("cws_session");
  location.hash = "#/";
  if (expired) toast("Please sign in again.");
}

// ------------------------------------------------------------ router
const routes = [
  [/^#?\/?$/, () => VIEWS.welcome()],
  [/^#\/how$/, () => VIEWS.how()],
  [/^#\/kitchen$/, () => VIEWS.kitchen(), true],
  [/^#\/dishes$/, () => VIEWS.dishes(), true],
  [/^#\/recipe\/(\d+)$/, m => VIEWS.recipe(+m[1]), true],
  [/^#\/liked$/, () => VIEWS.liked(), true],
  [/^#\/list$/, () => VIEWS.list(), true],
];
async function route() {
  const h = location.hash || "#/";
  for (const [re, fn, needsUser] of routes) {
    const m = h.match(re);
    if (!m) continue;
    if (needsUser && !session) { location.hash = "#/"; return; }
    if (needsUser && !S) {
      try { S = await api(U("/state")); } catch (e) { return; }
    }
    if (!needsUser && session && re.source === "^#?\\/?$") { location.hash = "#/kitchen"; return; }
    closeCooking();
    window.scrollTo(0, 0);
    await fn(m);
    return;
  }
  location.hash = "#/";
}
addEventListener("hashchange", route);

function header(active) {
  const tab = (id, href, label, short, icon, extra = "") =>
    `<a class="tab ${active === id ? "on" : ""}" href="${href}" ${active === id ? 'aria-current="page"' : ""}><span class="tab-ic">${icon}${extra}</span><span class="tab-l">${label}</span><span class="tab-s">${short}</span><span class="tab-n">${extra}</span></a>`;
  const n = `<span class="count listCount" ${S.to_buy ? "" : "hidden"}>${S.to_buy || ""}</span>`;
  return `<header class="top"><div class="wrap top-in">
    <a class="brand" href="#/kitchen">${ICON.logo}<span>Cook Without Shopping</span></a>
    <div class="spacer"></div>
    <nav class="tabs" aria-label="Main">
      ${tab("kitchen", "#/kitchen", "My kitchen", "My kitchen", ICON.fridge)}
      ${tab("dishes", "#/dishes", "Dishes", "Dishes", ICON.bowl)}
      ${tab("list", "#/list", "Shopping list", "List", ICON.listI, n)}
    </nav>
    <div class="who"><span class="dot"></span><span>Signed in as</span> <b>${esc(S.name)}</b>
      <button class="btn btn-quiet btn-sm" data-act="signout">Sign out</button></div>
    <details class="me"><summary aria-label="Account of ${esc(S.name)}">${esc((S.name || "?")[0].toUpperCase())}</summary>
      <div class="me-menu"><b>${esc(S.name)}</b><a href="#/how">How it works</a><button data-act="signout">Sign out</button></div></details>
  </div></header>`;
}
function setListCount(n) {
  S.to_buy = n;
  document.querySelectorAll(".listCount").forEach(c => { c.textContent = n || ""; c.hidden = !n; });
}

// ------------------------------------------------------------ views
const VIEWS = {};

/* 1. Welcome: sign in, create account or try as a guest. */
VIEWS.welcome = function (mode = "signin", error = "") {
  const signin = mode === "signin";
  app.innerHTML = `<main class="welcome">
    <div class="blob" style="left:-120px;top:-140px;width:420px;height:420px;background:var(--basil-wash)"></div>
    <div class="blob" style="right:-180px;bottom:-120px;width:460px;height:460px;background:var(--tint)"></div>
    ${sticker("tomato", {x: 150, y: 190, r: -12, s: 1.15})}
    ${sticker("egg", {x: 110, y: 470, r: 8, cls: "st-hide"})}
    ${sticker("carrot", {x: 250, y: 660, r: -20, s: 1.05, cls: "st-hide"})}
    ${sticker("basil", {x: 330, y: 330, r: 14, s: .8, cls: "st-hide"})}
    ${sticker("lemon", {x: 40, y: 740, r: 0, s: .85, cls: "st-hide"})}
    <div style="position:absolute;right:0;top:0;width:360px;height:100%">
      ${sticker("onion", {x: 150, y: 170, r: 10, s: 1.1})}
      ${sticker("pan", {x: 190, y: 430, r: -8, s: 1.3, cls: "st-hide"})}
      ${sticker("garlic", {x: 40, y: 690, r: 16, s: .9, cls: "st-hide"})}
      ${sticker("chili", {x: 0, y: 320, r: -24, s: .8, cls: "st-hide"})}
    </div>
    <div class="bar"><span class="brand"><img src="${BASE}static/logo.svg" alt="Cook Without Shopping" class="logo-full"></span><div class="spacer"></div>
      <a class="pill-link" href="#/how">How it works</a></div>
    <div class="hero-center">
      <span class="badge"><span class="dot"></span>${META.n_recipes ? fmt(META.n_recipes) + " real recipes" : "Real recipes"}, zero extra shopping trips</span>
      <h1>Open the fridge.<br>We'll find dinner.</h1>
      <p class="intro">Tell us what you already have. We suggest dishes you can cook tonight and show the one or two things you might still need.</p>
      <form class="auth" id="authForm" novalidate>
        <div class="seg" role="tablist">
          <button type="button" role="tab" aria-selected="${signin}" class="${signin ? "on" : ""}" data-mode="signin">Sign in</button>
          <button type="button" role="tab" aria-selected="${!signin}" class="${!signin ? "on" : ""}" data-mode="register">Create account</button>
        </div>
        ${error ? `<div class="form-error" role="alert">${esc(error)}</div>` : ""}
        ${signin ? "" : `<div class="field"><label for="fName">Your name</label><input class="input" id="fName" autocomplete="name" placeholder="How should we greet you?"></div>`}
        <div class="field"><label for="fUser">Username</label><input class="input" id="fUser" autocomplete="username" autocapitalize="none" placeholder="${signin ? "your username" : "pick a username"}" required></div>
        <div class="field"><label for="fPass">Password</label><input class="input" id="fPass" type="password" autocomplete="${signin ? "current-password" : "new-password"}" placeholder="${signin ? "your password" : "at least 8 characters"}" required></div>
        <button class="btn btn-primary btn-big" type="submit" style="width:100%">${signin ? "Sign in" : "Create account"}</button>
        ${signin ? `<div class="or"><span>or</span></div>
        <button type="button" class="btn btn-secondary btn-big" style="width:100%" data-act="guest">Try it without an account</button>
        <p class="center-note" style="margin:0">Nothing is saved after you sign out.</p>`
      : '<p class="center-note" style="margin:0">Already have an account? <button type="button" class="link" data-mode="signin">Sign in</button></p>'}
      </form>
    </div>
    <div class="foot">A Recommender Systems project at Uni Regensburg. <a class="link" href="#/how">See how it works</a></div>
  </main>`;
  const form = $("#authForm");
  form.addEventListener("click", e => {
    const m = e.target.closest("[data-mode]");
    if (m) VIEWS.welcome(m.dataset.mode);
  });
  form.addEventListener("submit", async e => {
    e.preventDefault();
    const btn = form.querySelector("[type=submit]");
    btn.disabled = true;
    const body = {username: $("#fUser").value.trim(), password: $("#fPass").value};
    try {
      if (signin) setSession(await api("/api/login", {method: "POST", body}));
      else setSession(await api("/api/register", {method: "POST", body: {...body, name: $("#fName").value.trim()}}));
      S = null; location.hash = "#/kitchen";
    } catch (err) {
      const name = $("#fName")?.value;
      VIEWS.welcome(mode, err.message);
      $("#fUser").value = body.username;
      if (name) $("#fName").value = name;
    }
  });
  $("#fUser").focus();
};

/* 2. How it works: open to everyone, linked from the welcome page. */
VIEWS.how = function () {
  const step = (n, t, d, first) => `<div class="card ${first ? "first" : ""}"><div class="num-dot">${n}</div><h3>${t}</h3><p>${d}</p></div>`;
  const method = (t, r, d, ex) => `<div class="card white"><h3 style="margin:0">${t}</h3><p class="small" style="margin-bottom:6px">In the report: ${r}</p><p>${d}</p><div class="ex">${ex}</div></div>`;
  const start = session ? "#/kitchen" : "#/";
  app.innerHTML = `<main class="how">
    <div class="wrap" style="display:flex;align-items:center;gap:10px;padding-top:28px">
      <a class="brand" href="${start}"><img src="${BASE}static/logo.svg" alt="Cook Without Shopping" class="logo-full"></a><div class="spacer"></div>
      <a class="btn btn-primary" href="${start}">Start cooking</a></div>
    <div class="wrap" style="padding-bottom:88px">
      <div style="display:flex;align-items:center;gap:24px;margin-top:56px">
        <div style="flex:1"><h1>How it works</h1>
          <p class="muted" style="max-width:540px;font-size:16px">Most recipe sites start with a dish and send you shopping. We start with your kitchen and look for dishes that already fit it.</p></div>
        <div class="deco" style="width:280px;height:180px">
          ${sticker("garlic", {x: 0, y: 40, r: -12, s: .9})}${sticker("lemon", {x: 90, y: 0, r: 8})}
          ${sticker("chili", {x: 185, y: 60, r: 18, s: .85})}${sticker("carrot", {x: 100, y: 96, r: -6, s: .8})}</div>
      </div>
      <section class="how-sec"><h2>From your fridge to a dish in four steps</h2>
        <div class="grid4">
          ${step(1, "Tell us what you have", "Type your ingredients. Salt, oil and other staples count automatically.", true)}
          ${step(2, "We filter", "Dishes that break your diet, contain things you avoid or take too long are left out.")}
          ${step(3, "We rank", "What's left is sorted by how well it fits your kitchen and your taste. Dishes you cooked in the last two weeks move down.")}
          ${step(4, "You cook or shop", "Cook a ready dish now, or put the one or two missing things on your list.")}
        </div></section>
      <section class="how-sec"><h2>Three ways to rank dishes</h2>
        <p class="muted" style="margin:0">Switch between them on the Dishes page. Every dish also says why it was picked.</p>
        <div class="grid3">
          ${method("Uses most of my food", "Baseline", "Counts how many of your ingredients a dish uses.", "A dish using 4 of your things beats one using 2.")}
          ${method("Least shopping", "Improved", "Also looks at what's missing, at ratings and at how many cooks tried a dish, so dishes that need a big shop move down.", "A dish with 1 missing item beats one with 3.")}
          ${method("For my taste", "Hybrid", "Looks at what other cooks liked who share your favourites, and keeps the list varied.", "Like butter chicken, and dishes its fans also liked move up.")}
        </div></section>
      <section class="how-sec"><h2>What we keep</h2>
        <p class="muted" style="margin:0">Only what the app needs to work and to improve the suggestions.</p>
        <div class="grid3">
          <div><span class="dot"></span><h3 style="font-size:16px;margin:8px 0 4px">Your kitchen</h3><p class="muted small" style="margin:0">Ingredients, staples, time, diet, allergies and things you avoid.</p></div>
          <div><span class="dot"></span><h3 style="font-size:16px;margin:8px 0 4px">Your likes and list</h3><p class="muted small" style="margin:0">Dishes you liked or cooked and what's on your shopping list.</p></div>
          <div><span class="dot"></span><h3 style="font-size:16px;margin:8px 0 4px">What you clicked</h3><p class="muted small" style="margin:0">Which dishes we showed and which you opened. This is how we test the methods.</p></div>
        </div></section>
      <div class="project"><div style="flex:1"><h3 style="font-size:20px;margin-bottom:6px">A student project</h3>
        <p class="muted" style="margin:0;max-width:620px">Built by Dasu Sai Santosh, Dilip Reddy and Manohar for the Recommender Systems course by Prof. Bernd Ludwig at Uni Regensburg. Recipes and ratings come from the All Recipes data set.</p></div>
        <a class="btn btn-primary" href="${start}">Start cooking</a></div>
    </div></main>`;
};

/* 3. My kitchen: what you have, suggestions, staples, time and diet. */
const TIMES = [[15, "15 min"], [30, "30 min"], [45, "45 min"], [60, "1 hour"], [600, "No limit"]];
const DIETS = [["any", "Anything"], ["nonveg", "Non-veg"], ["vegetarian", "Vegetarian"], ["vegan", "Vegan"]];
let acItems = [], acIndex = 0, acTimer;

VIEWS.kitchen = async function () {
  app.innerHTML = header("kitchen") + `<main class="wrap narrow page">
    <div class="page-head"><div style="flex:1">
      <div class="hello">Hi ${esc(S.name)},</div>
      <h1>What do you have at home?</h1>
      <p>Add what's in your fridge and cupboard. You can change it any time.</p></div>
      <div class="deco">${sticker("tomato", {x: 0, y: 14, r: -10, s: .78})}${sticker("egg", {x: 74, y: 0, r: 12, s: .72})}${sticker("basil", {x: 58, y: 56, r: -6, s: .58})}</div>
    </div>
    <div class="search">
      <form class="search-box" id="searchForm" autocomplete="off">${ICON.search}
        <input id="q" placeholder="Type an ingredient, like tomatoes" aria-label="Add an ingredient" role="combobox" aria-expanded="false" aria-controls="ac">
        <button class="btn btn-primary" type="submit">Add</button></form>
      <div class="ac" id="ac" role="listbox" hidden></div>
      <div class="did-you-mean" role="status" hidden></div>
    </div>
    <section class="sect"><div class="sect-head"><h2>In your kitchen</h2><span class="muted" id="pantryNote"></span></div>
      <div class="wrapline" id="pantry"></div></section>
    <section class="sect"><div class="sect-head"><h2>Often cooked with these</h2><span class="muted">Tap to add</span></div>
      <div class="wrapline" id="sugg"><span class="empty-line">Loading ideas…</span></div></section>
    <section class="sect"><div class="sect-head"><h2>Always in my kitchen</h2><span class="muted">Never goes on your shopping list</span></div>
      <div class="wrapline" id="staples"></div></section>
    <section class="panel" id="foodLimits">
      <div class="sect-head"><h2>Allergies</h2><span class="muted">Marked in red on every dish</span></div>
      <div class="wrapline" id="allergies"></div>
      <hr>
      <div class="sect-head"><h2>Things I avoid</h2><span class="muted">Dishes with these are hidden</span></div>
      <div class="wrapline" id="avoid"></div>
      <p class="muted small">We find these from ingredient names, for example bacon, wine or cheese. Names can miss something, so always check the original recipe and the packaging. The data does not say if meat is halal or kosher.</p>
    </section>
    <div class="tonight">
      <div><h2>Time to cook</h2><div class="wrapline" id="times"></div></div>
      <div><h2>I eat</h2><div class="wrapline" id="diets"></div></div>
    </div>
    <div class="cta"><a class="btn btn-primary btn-big" href="#/dishes" id="showBtn">Show me dishes</a>
      <span class="muted small" id="ctaNote"></span></div>
  </main>`;
  drawKitchen();
  loadSuggestions();
  const q = $("#q"), ac = $("#ac");
  q.addEventListener("input", () => {
    clearTimeout(acTimer);
    const text = q.value.trim();
    if (text.length < 2) { closeAc(); return; }
    acItems = [];   // the old suggestions do not belong to the new text
    acTimer = setTimeout(async () => {
      const items = await api("/api/ingredients/search?q=" + encodeURIComponent(text)).catch(() => []);
      if (q.value.trim() !== text) return;   // the answer came too late
      acItems = items; acIndex = 0; drawAc(text);
    }, 140);
  });
  q.addEventListener("keydown", e => {
    if (ac.hidden) return;
    if (e.key === "ArrowDown") { acIndex = Math.min(acIndex + 1, acItems.length - 1); drawAc(q.value.trim()); e.preventDefault(); }
    if (e.key === "ArrowUp") { acIndex = Math.max(acIndex - 1, 0); drawAc(q.value.trim()); e.preventDefault(); }
    if (e.key === "Escape") closeAc();
  });
  $("#searchForm").addEventListener("submit", e => {
    e.preventDefault();
    const pick = !ac.hidden && acItems[acIndex] ? acItems[acIndex].name : q.value.trim();
    if (pick) addIngredient(pick, "search");
    clearTimeout(acTimer); q.value = ""; closeAc(); q.focus();
  });
  ac.addEventListener("mousedown", e => {
    const b = e.target.closest("button[data-i]");
    if (!b) return;
    e.preventDefault();
    addIngredient(acItems[+b.dataset.i].name, "autocomplete");
    q.value = ""; closeAc(); q.focus();
  });
  q.addEventListener("blur", () => setTimeout(closeAc, 120));
};
function drawAc(text) {
  const ac = $("#ac");
  if (!acItems.length) { closeAc(); return; }
  const hl = name => {
    const i = name.toLowerCase().indexOf(text.toLowerCase());
    return i < 0 ? esc(name) : esc(name.slice(0, i)) + "<b>" + esc(name.slice(i, i + text.length)) + "</b>" + esc(name.slice(i + text.length));
  };
  ac.innerHTML = acItems.map((it, i) => `<button type="button" role="option" data-i="${i}" class="${i === acIndex ? "on" : ""}" aria-selected="${i === acIndex}">
    <span>${hl(it.name)}${it.also ? ` <span class="muted small">(${esc(it.also)})</span>` : ""}</span><span class="muted small">in ${fmt(it.recipes)} recipes</span>${i === acIndex ? '<span class="hint">Press Enter to add</span>' : ""}</button>`).join("");
  ac.hidden = false; $("#q").setAttribute("aria-expanded", "true");
}
function closeAc() { const ac = $("#ac"); if (ac) { ac.hidden = true; $("#q")?.setAttribute("aria-expanded", "false"); } }

function drawKitchen() {
  const p = $("#pantry");
  if (!p) return;
  p.innerHTML = S.ing.length ? S.ing.map(n => `<span class="token">${esc(n)}<button data-act="remove-ing" data-name="${esc(n)}" aria-label="Remove ${esc(n)}">×</button></span>`).join("")
    : '<span class="empty-line">Nothing yet. Start with what you see first when you open the fridge.</span>';
  $("#pantryNote").textContent = S.ing.length ? `${plural(S.ing.length, "ingredient")}, tap × to remove` : "";
  $("#staples").innerHTML = META.staples.map(n => `<button class="chip ${S.staples.includes(n) ? "on" : ""}" data-act="staple" data-name="${esc(n)}" aria-pressed="${S.staples.includes(n)}">${S.staples.includes(n) ? ICON.check : ""}${esc(n)}</button>`).join("");
  $("#allergies").innerHTML = META.allergens.map(a => { const on = S.allergies.includes(a.key); return `<button class="chip ${on ? "danger" : ""}" data-act="allergy" data-v="${a.key}" aria-pressed="${on}">${on ? ICON.warn : ""}${esc(a.label)}</button>`; }).join("");
  $("#avoid").innerHTML = META.avoid.map(a => { const on = S.avoid.includes(a.key); return `<button class="choice ${on ? "on" : ""}" data-act="avoid" data-v="${a.key}" aria-pressed="${on}">${ICON.ban}${esc(a.label)}</button>`; }).join("");
  $("#times").innerHTML = TIMES.map(([v, l]) => `<button class="choice ${S.time === v ? "on" : ""}" data-act="time" data-v="${v}" aria-pressed="${S.time === v}">${l}</button>`).join("");
  $("#diets").innerHTML = DIETS.map(([v, l]) => `<button class="choice ${S.diet === v ? "on" : ""}" data-act="diet" data-v="${v}" aria-pressed="${S.diet === v}">${l}</button>`).join("");
  const btn = $("#showBtn");
  btn.classList.toggle("btn-primary", S.ing.length > 0);
  btn.classList.toggle("btn-secondary", !S.ing.length);
  $("#ctaNote").textContent = S.ing.length ? `Using ${plural(S.ing.length, "ingredient")} plus ${plural(S.staples.length, "staple")}.` : "Add at least one ingredient first.";
}
async function loadSuggestions() {
  const box = $("#sugg");
  if (!box) return;
  const list = await api(U("/suggestions")).catch(() => []);
  if (!$("#sugg")) return;
  box.innerHTML = list.length ? list.map(n => `<button class="chip" data-act="add-sugg" data-name="${esc(n)}">+ ${esc(n)}</button>`).join("") : '<span class="empty-line">Add a few ingredients and we will suggest more.</span>';
}
async function addIngredient(name, via) {
  const typed = name.trim().toLowerCase();
  if (!typed) return;
  const known = await api("/api/ingredients/check?name=" + encodeURIComponent(typed));
  didYouMean(typed, known);
  if (!known.name) { log("unknown_ingredient", {payload: {typed, via}}); return; }
  if (S.ing.includes(known.name)) { toast(`${known.name} is already in your kitchen`); return; }
  if (known.name !== typed && via !== "autocomplete") toast(`Added as ${known.name}`);
  S.ing = [...S.ing, known.name];
  drawKitchen(); drawSentence();
  log("add_ingredient", {ingredient: known.name, payload: {via}});
  await save({ing: S.ing});
  loadSuggestions();
  if ($("#results")) loadDishes();
}
function didYouMean(typed, {name, suggestions}) {
  const box = $(".did-you-mean");
  box.hidden = !!name;
  box.innerHTML = name ? "" : `<span>No recipe uses “${esc(typed)}”. ${suggestions.length ? "Did you mean" : "Check the spelling or try a simpler word."}</span>`
    + suggestions.map(s => `<button class="chip" data-act="add-sugg" data-name="${esc(s)}">+ ${esc(s)}</button>`).join("");
}
async function removeIngredient(name) {
  S.ing = S.ing.filter(n => n !== name);
  drawKitchen(); drawSentence();
  log("remove_ingredient", {ingredient: name});
  await save({ing: S.ing});
  loadSuggestions();
  if ($("#results")) loadDishes();
}

/* 4. Dishes: the sentence, the ranking controls and the grouped list. */
const MODES = {baseline: ["Uses most of my food", "Most of my food"], improved: ["Least shopping", "Least shopping"], hybrid: ["For my taste", "My taste"]};
const MODE_NOTE = {
  baseline: "Dishes that use more of your ingredients come first.",
  improved: "Dishes that need little shopping and are popular with cooks come first.",
  hybrid: "Adds what cooks with the same favourites liked, and keeps the list varied.",
};
let filtersOpen = false, openWhy = new Set();
VIEWS.dishes = function () {
  app.innerHTML = header("dishes") + `<main class="wrap">
    <section class="ask">
      <div class="sentence" id="sentence"></div>
      <div class="did-you-mean" role="status" hidden></div>
      <p class="staples-line" id="staplesLine"></p>
    </section>
    <div class="toolbar">
      <div id="resSummary"><b>Finding dishes…</b></div>
      <div class="controls">
        <span class="muted small rank-l">Rank by</span>
        <div class="seg" role="group" aria-label="Rank by">${Object.entries(MODES).map(([m, [long, short]]) => `<button data-act="mode" data-v="${m}" class="${S.mode === m ? "on" : ""}" aria-pressed="${S.mode === m}"><span class="long">${long}</span><span class="short">${short}</span></button>`).join("")}</div>
        <a class="btn btn-secondary btn-sm" href="#/liked" id="likedBtn">${ICON.heart}Liked</a>
        <button class="btn btn-secondary btn-sm" data-act="filters" aria-expanded="${filtersOpen}" id="filterBtn">${ICON.filter}Filters</button>
      </div>
    </div>
    <div class="filters" id="filters" ${filtersOpen ? "" : "hidden"}>
      <label>Missing things <select class="select" id="maxMiss">${[["any", "Any number"], ["0", "None"], ["1", "At most 1"], ["2", "At most 2"]].map(([v, l]) => `<option value="${v}" ${S.maxMiss === v ? "selected" : ""}>${l}</option>`).join("")}</select></label>
      <label>Sort by <select class="select" id="sortSel">${[["best", "Best match"], ["fast", "Quickest"], ["rated", "Best rated"]].map(([v, l]) => `<option value="${v}" ${S.sort === v ? "selected" : ""}>${l}</option>`).join("")}</select></label>
      <label class="check"><input type="checkbox" id="hideAl" ${S.hideAllergens === "1" ? "checked" : ""} ${S.allergies.length ? "" : "disabled"}> Hide dishes with my allergens</label>
    </div>
    <p class="method-note" id="modeNote"></p>
    <div id="results"><p class="loading">Finding dishes…</p></div>
    <p class="note">Recipes and ratings come from the All Recipes data set used in the lecture. Nutrition is per 100 g.</p>
    <div style="height:72px"></div>
  </main>`;
  drawSentence();
  $("#maxMiss").addEventListener("change", e => setting({maxMiss: e.target.value}));
  $("#sortSel").addEventListener("change", e => setting({sort: e.target.value}));
  $("#hideAl").addEventListener("change", e => setting({hideAllergens: e.target.checked ? "1" : "0"}));
  loadDishes();
};
function drawSentence() {
  const box = $("#sentence");
  if (!box) return;
  const tokens = S.ing.map(n => `<span class="token">${esc(n)}<button data-act="remove-ing" data-name="${esc(n)}" aria-label="Remove ${esc(n)}">×</button></span>`).join("");
  const timeOpts = TIMES.map(([v, l]) => `<option value="${v}" ${S.time === v ? "selected" : ""}>${v === 600 ? "no time limit" : l.replace("min", "minutes")}</option>`).join("");
  const dietOpts = [["any", "anything"], ["nonveg", "non-veg"], ["vegetarian", "vegetarian"], ["vegan", "vegan"]].map(([v, l]) => `<option value="${v}" ${S.diet === v ? "selected" : ""}>${l}</option>`).join("");
  box.innerHTML = `<span>I have</span>${tokens || '<span style="color:var(--stone)">nothing yet,</span>'}
    <form class="inline-add" id="inlineAdd"><input id="inlineIng" placeholder="add more" aria-label="Add an ingredient">
      <button class="btn btn-primary btn-sm" type="submit">Add</button></form>
    <span style="flex-basis:100%;height:0"></span>
    <span>with about</span><select class="picker" id="timeSel" aria-label="Time to cook">${timeOpts}</select>
    <span>to cook, and I eat</span><select class="picker" id="dietSel" aria-label="Diet">${dietOpts}</select><span>food.</span>`;
  $("#staplesLine").innerHTML = `Also using your staples: ${esc(S.staples.join(", ") || "none")}. <a class="link" href="#/kitchen">Edit my kitchen</a>`;
  $("#inlineAdd").addEventListener("submit", e => { e.preventDefault(); const v = $("#inlineIng").value; addIngredient(v, "sentence"); });
  $("#timeSel").addEventListener("change", e => setting({time: +e.target.value}));
  $("#dietSel").addEventListener("change", e => setting({diet: e.target.value}));
}
async function setting(part) {
  log("change_setting", {payload: part});
  await save(part);
  if ($("#results")) {
    if (part.mode) document.querySelectorAll('[data-act="mode"]').forEach(b => { b.classList.toggle("on", b.dataset.v === part.mode); b.setAttribute("aria-pressed", b.dataset.v === part.mode); });
    loadDishes();
  }
}
/* No dish fits: the server says which small change of the settings would help. */
function relaxHtml(options) {
  if (!options.length) return `<p>Add a few more ingredients, or check your diet and the things you avoid.</p>`;
  const button = o => {
    const parts = [];
    if ("time" in o) parts.push(o.time ? `Allow ${minText(o.time)}` : "Cook without a time limit");
    if ("maxMiss" in o) parts.push(o.maxMiss === "any" ? "buy any number of things" : `buy ${plural(+o.maxMiss, "thing", "things")}`);
    const text = parts.join(" and ");
    return `<button class="btn btn-secondary" data-act="relax" ${"time" in o ? `data-time="${o.time || 600}"` : ""} ${"maxMiss" in o ? `data-miss="${o.maxMiss}"` : ""}>${text[0].toUpperCase() + text.slice(1)}: ${plural(o.dishes, "dish", "dishes")}</button>`;
  };
  return `<p>A small change gives you dishes:</p><div class="relax">${options.map(button).join("")}</div>`;
}
let showMore = false, loadSeq = 0, listScroll = 0;   // listScroll: where the list was when a recipe was opened
async function loadDishes() {
  const box = $("#results");
  if (!box) return;
  $("#modeNote").textContent = MODE_NOTE[S.mode] + (S.mode !== "hybrid" ? " Like a few dishes, then try For my taste." : (S.likes.length ? ` Using ${plural(S.likes.length, "liked dish", "liked dishes")}.` : " Like a few dishes to teach it your taste."));
  if (!S.ing.length) {
    $("#resSummary").innerHTML = "<b>No ingredients yet</b>";
    box.innerHTML = `<div class="empty"><h3>Tell us what you have first</h3><p>Add a few ingredients above or on the My kitchen page.</p><a class="btn btn-primary" href="#/kitchen">Go to my kitchen</a></div>`;
    return;
  }
  const seq = ++loadSeq;
  box.style.opacity = .5;
  let data;
  try { data = await api(U("/recommend"), {method: "POST", body: {session_id: SESSION_ID}}); }
  catch (e) { box.style.opacity = 1; box.innerHTML = `<div class="empty"><h3>Could not load dishes</h3><p>${esc(e.message)}</p></div>`; return; }
  if (seq !== loadSeq || !$("#results")) return;
  lastList = data;
  box.style.opacity = 1;
  const {groups, counts, total} = data;
  $("#resSummary").innerHTML = `<b>${plural(counts.ready + counts.few, "dish", "dishes")}</b> <span class="muted">you can cook with at most two things to buy</span>`;
  const label = (list, key) => (list.find(a => a.key === key) || {label: key}).label;
  const nice = a => a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " and " + a[a.length - 1];
  const notes = [];
  if (data.hidden.avoid) notes.push(`${fmt(data.hidden.avoid)} ${data.hidden.avoid === 1 ? "dish" : "dishes"} hidden because you avoid ${nice(S.avoid.map(k => label(META.avoid, k).replace("No ", "")))}.`);
  if (data.hidden.no_time) notes.push(`${fmt(data.hidden.no_time)} dishes without a known cooking time are left out. Choose “no time limit” to see them.`);
  if (data.hidden.allergens) notes.push(`${fmt(data.hidden.allergens)} hidden because of your allergies.`);
  if (data.recent) notes.push(`${plural(data.recent, "dish", "dishes")} you cooked in the last two weeks moved down, so you see something new.`);
  const hiddenNote = notes.length ? `<p class="hidden-note">${ICON.info}<span>${notes.join(" ")} <a class="link" href="#/kitchen">Change my settings</a></span></p>` : "";
  if (!total) {
    box.innerHTML = hiddenNote + `<div class="empty"><h3>No dishes match yet</h3>${relaxHtml(data.relax)}</div>`;
    return;
  }
  let rank = 0;
  const rows = list => list.map(d => dishRow(d, ++rank)).join("");
  box.innerHTML = `${hiddenNote}
    ${counts.ready ? `<section class="group"><div class="group-head"><h2>Ready to cook</h2><span class="n">${fmt(counts.ready)}</span></div>${rows(groups.ready)}</section>` : ""}
    ${counts.few ? `<section class="group"><div class="group-head"><h2>One or two things to buy</h2><span class="n">${fmt(counts.few)}</span>
      <span class="legend"><mark>+ item</mark> not in your kitchen${S.allergies.length ? ` <mark class="al">${ICON.warn}item</mark> you're allergic` : ""}</span></div>${rows(groups.few)}</section>` : ""}
    ${counts.more ? `<section class="group"><div class="group-head"><h2>Needs a bigger shop</h2><span class="n">${fmt(counts.more)}</span></div>
      ${showMore ? rows(groups.more) : `<p class="show-more">${fmt(counts.more)} dishes need three or more things. <button class="link" data-act="show-more">Show the best ${groups.more.length}</button></p>`}</section>` : ""}`;
  if (listScroll) { window.scrollTo({top: listScroll, behavior: "instant"}); listScroll = 0; }
}
VIEWS.liked = async function () {
  app.innerHTML = header("dishes") + `<main class="wrap page"><a class="back" href="#/dishes" style="margin-top:0">${ICON.back}Back to dishes</a>
    <div class="l-head"><div class="grow"><h1>Dishes I like</h1><p class="muted" style="margin:6px 0 0">For my taste uses them to find similar dishes.</p></div></div><div id="liked"></div></main>`;
  const dishes = await api(U("/likes"));
  if (!$("#liked")) return;
  $("#liked").innerHTML = dishes.length ? dishes.map((d, i) => dishRow(d, i + 1)).join("")
    : `<div class="empty"><h3>No liked dishes yet</h3><p>Tap Like on a dish and you find it here again.</p><a class="btn btn-primary" href="#/dishes">Find dishes</a></div>`;
};
const timeText = d => !d.time ? "Time unknown" : d.time_estimated ? `About ${minText(d.time)}` : minText(d.time);
function allergyTags(list) {
  return list.map(a => `<span class="al-tag ${a.level === 2 ? "" : "maybe"}" title="${esc(a.ingredients.join(", "))}">${ICON.warn}${a.level === 2 ? "Contains" : "May contain"} ${esc(a.label.toLowerCase())}</span>`).join("");
}
/* "Without eggs, it would be place 40": worked out only when somebody opens the explanation. */
async function loadWhatIf(id) {
  const list = $(`#why${id} ul`);
  if (list.querySelector(".w-if")) return;
  const sentences = await api(U(`/recipes/${id}/what-if`)).catch(() => []);
  list.querySelectorAll(".w-if").forEach(li => li.remove());
  list.insertAdjacentHTML("beforeend", sentences.map(t => `<li class="w-if">${ICON.next}<span>${esc(t)}</span></li>`).join(""));
}
function dishRow(d, rank) {
  const liked = S.likes.includes(d.id), planned = S.plan.includes(d.id);
  const meta = [timeText(d), d.kcal ? `${d.kcal} kcal / 100 g` : "",
    d.n_ratings ? `Rated ${Number(d.rating).toFixed(1)} (${fmt(d.n_ratings)})` : "Not rated yet",
    d.diet !== "any" ? d.diet[0].toUpperCase() + d.diet.slice(1) : "",
    d.cooked_days != null ? `Cooked ${ago(d.cooked_days)}` : ""].filter(Boolean);
  const have = [...new Set(d.have)], missing = [...new Set(d.missing)];
  const bad = new Set(d.allergens.filter(a => a.level === 2).flatMap(a => a.ingredients));
  const ing = (x, miss) => bad.has(x) ? `<mark class="al">${ICON.warn}${esc(x)}</mark>` : miss ? `<mark>+ ${esc(x)}</mark>` : `<span>${esc(x)}</span>`;
  const open = openWhy.has(d.id);
  const icons = {check: ICON.check, plus: ICON.plus, star: ICON.star, heart: ICON.heart, info: ICON.info};
  return `<article class="dish" data-id="${d.id}" data-rank="${rank}">
    ${dishPic(d.type)}
    <div class="dish-main">
      <button class="dish-name" data-act="open" data-id="${d.id}" data-rank="${rank}">${esc(d.name)}</button>
      <div class="meta">${meta.map(m => `<span>${esc(m)}</span>`).join("")}${allergyTags(d.allergens)}</div>
      <div class="ings">${have.map(x => ing(x, false)).join("")}${missing.map(x => ing(x, true)).join("")}</div>
      ${d.why ? `<div class="why-line"><button class="link" data-act="why" data-id="${d.id}" aria-expanded="${open}">${ICON.info}Why this dish?</button><span>${esc(d.why.short)}</span></div>
      <div class="why" id="why${d.id}" ${open ? "" : "hidden"}><div class="why-h"><b>Why we suggest this</b><button class="link" data-act="why" data-id="${d.id}">Hide</button></div>
        <ul>${d.why.points.map(p => `<li class="w-${p.icon}">${icons[p.icon]}<span>${esc(p.text)}</span></li>`).join("")}<li class="w-info">${ICON.info}<span>${d.place}.</span></li></ul></div>` : ""}
    </div>
    <div class="side">
      <div class="fit"><b>${have.length} of ${have.length + missing.length}</b><span>you have</span></div>
      <button class="toggle" data-act="open" data-id="${d.id}" data-rank="${rank}">${ICON.book}Recipe</button>
      ${likeBtn(d.id, liked)}${planBtn(d.id, planned)}
    </div></article>`;
}
const ago = d => d === 0 ? "today" : d === 1 ? "yesterday" : `${d} days ago`;
const cookedBtn = () => `<button class="toggle ${cook.r.cooked_days === 0 ? "plan on" : ""}" id="cookedBtn" data-act="cooked" aria-pressed="${cook.r.cooked_days === 0}">${cook.r.cooked_days === 0 ? ICON.check + "Cooked today" : "I cooked this"}</button>`;
async function setCooked(on) {
  const res = await api(U("/cooked"), {method: "POST", body: {recipe_id: cook.id, on}});
  cook.r.cooked_days = res.cooked_days;
  if ($("#cookedBtn")) $("#cookedBtn").outerHTML = cookedBtn();
}
const likeBtn = (id, on) => `<button class="toggle like ${on ? "on" : ""}" data-act="like" data-id="${id}" aria-pressed="${on}" style="--fill:${on ? 1 : 0}">${ICON.heart}${on ? "Liked" : "Like"}</button>`;
const planBtn = (id, on) => `<button class="toggle plan ${on ? "on" : ""}" data-act="plan" data-id="${id}" aria-pressed="${on}">${on ? ICON.check : ICON.plus}${on ? "On your list" : "Add to list"}</button>`;

async function toggleLike(id, btn) {
  const on = !S.likes.includes(id);
  S.likes = on ? [...S.likes, id] : S.likes.filter(x => x !== id);
  document.querySelectorAll(`[data-act="like"][data-id="${id}"]`).forEach(b => b.outerHTML = likeBtn(id, on));
  log(on ? "like" : "unlike", {recipe_id: id});
  await save({likes: S.likes});
  if (on) toast(S.mode === "hybrid" ? "Saved. The list will use it next time it updates" : "Saved. Choose For my taste to see similar dishes");
}
async function togglePlan(id) {
  const on = !S.plan.includes(id);
  S.plan = on ? [...S.plan, id] : S.plan.filter(x => x !== id);
  document.querySelectorAll(`[data-act="plan"][data-id="${id}"]`).forEach(b => b.outerHTML = planBtn(id, on));
  log(on ? "add_plan" : "remove_plan", {recipe_id: id});
  await save({plan: S.plan});
  const shop = await api(U("/shopping"));
  setListCount(shop.left);
  toast(on ? "Added to your shopping list" : "Removed from your shopping list");
}

/* 5. Recipe page: ingredients you have, short steps to tick off, and cooking mode. */
let cook = {id: null};
const newCook = id => ({id, step: 0, done: new Set(), timer: null, left: 0, total: 0, running: false, full: false, people: 2, r: null});
const clockText = sec => `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, "0")}`;
const minText = m => m >= 120 && m % 60 === 0 ? `${m / 60} hours` : m === 60 ? "1 hour" : m > 60 ? `${Math.floor(m / 60)} h ${m % 60 ? m % 60 + " min" : ""}`.trim() : `${m} min`;
function share(people, servings) {      // "about 1/3"
  const x = people / servings;
  if (Math.abs(x - 1) < .05) return "the amounts as written";
  if (x > 1) return `about ${(Math.round(x * 2) / 2).toString().replace(".5", "½").replace(/^0½/, "½")} times each amount`;
  const best = [[1, 8], [1, 6], [1, 5], [1, 4], [1, 3], [2, 5], [1, 2], [3, 5], [2, 3], [3, 4], [4, 5], [1, 1]].reduce((a, b) => Math.abs(b[0] / b[1] - x) < Math.abs(a[0] / a[1] - x) ? b : a);
  if (x < .1) return "only a small part of each amount";
  return best[0] === best[1] ? "nearly the full amounts" : `about ${best[0]}/${best[1]} of each amount`;
}

VIEWS.recipe = async function (id) {
  app.innerHTML = header("dishes") + `<main class="wrap"><a class="back" href="#/dishes">${ICON.back}Back to dishes</a><p class="loading">Loading the recipe…</p></main>`;
  let r;
  try { r = await api(U(`/recipes/${id}`)); }
  catch (e) { $("main").innerHTML = `<a class="back" href="#/dishes">${ICON.back}Back to dishes</a><div class="empty"><h3>Recipe not found</h3></div>`; return; }
  if (cook.id !== id) { clearInterval(cook.timer); const p = cook.people; cook = newCook(id); if (p) cook.people = p; log("open_recipe", {recipe_id: id}); }
  cook.r = r;
  const needed = r.ingredients.filter(i => i.status !== "staple");
  const have = needed.filter(i => i.status === "have").length;
  const missing = r.ingredients.filter(i => i.status === "missing");
  const tip = missing.find(i => i.substitute);
  const bar = (label, g, max) => `<div class="nut-row"><div class="l"><span>${label}</span><b>${g} g</b></div><div class="track"><i style="width:${Math.min(100, g / max * 100)}%"></i></div></div>`;
  const tools = [...new Set(r.steps.flatMap(s => s.tools))];
  const mine = S.allergies.map(k => (META.allergens.find(a => a.key === k) || {label: k}).label.toLowerCase());
  const yes = r.allergens.filter(a => a.level === 2), maybe = r.allergens.filter(a => a.level === 1);
  const listed = l => l.map(a => `${a.label.toLowerCase()} (${a.ingredients.join(", ")})`).join("; ");
  const check = !mine.length ? "" : yes.length || maybe.length
    ? `<div class="al-check ${yes.length ? "bad" : "maybe"}">${ICON.warn}<span>${yes.length ? `<b>Contains ${esc(listed(yes))}.</b> ` : ""}${maybe.length ? `May contain ${esc(listed(maybe))}. ` : ""}Check the packaging before you cook.</span></div>`
    : `<div class="al-check">${ICON.info}<span>Allergy check: we found no ${esc(mine.join(" or "))} in the dish name or ingredients. This is not a guarantee, so check the packaging too.</span></div>`;
  $("main").innerHTML = `<a class="back" href="#/dishes">${ICON.back}Back to dishes</a>
    <section class="r-hero">
      <div style="flex:1">
        ${r.diet !== "any" ? `<span class="tag" style="color:var(--basil-deep)">${r.diet[0].toUpperCase() + r.diet.slice(1)}</span>` : ""}
        <span class="tag">You have ${have} of ${needed.length}</span>
        <h1>${esc(r.name)}</h1>
        ${r.description ? `<p>${esc(r.description)}</p>` : ""}
        <div class="wrapline" id="rActs">
          ${r.steps.length ? `<button class="btn btn-primary" data-act="start-cooking">${ICON.play}Start cooking mode</button>` : ""}
          ${likeBtn(r.id, S.likes.includes(r.id))}${planBtn(r.id, S.plan.includes(r.id))}${cookedBtn()}</div>
      </div>
      <div class="r-art">${sticker(FOOD[TYPE_FOOD[r.type] || r.type] ? (TYPE_FOOD[r.type] || r.type) : "pan", {x: 60, y: 46, s: 1.6})}${sticker("onion", {x: 172, y: 0, r: 14, s: .75})}${sticker("tomato", {x: 176, y: 128, r: -12, s: .7})}${sticker("basil", {x: 0, y: 120, r: 10, s: .65})}</div>
    </section>
    <div class="stats">
      <div class="stat"><b>${timeText(r)}</b><span>${r.time_estimated && r.time ? "estimated from the steps" : "total time"}</span></div>
      <div class="stat"><b>${plural(r.steps.length, "step")}</b><span>short and checkable</span></div>
      <div class="stat"><b>${r.kcal || "–"}${r.kcal ? " kcal" : ""}</b><span>per 100 g</span></div>
      <div class="stat"><b>${r.n_ratings ? Number(r.rating).toFixed(1) : "–"}</b><span>${r.n_ratings ? `from ${fmt(r.n_ratings)} ${r.n_ratings === 1 ? "rating" : "ratings"}` : "not rated yet"}</span></div>
    </div>
    ${check}
    <div class="r-cols">
      <section>
        <div class="ing-head"><h2>Ingredients</h2>${r.servings ? `<span class="muted small">Cooking for</span><div class="qty"><button data-act="people" data-n="-1" aria-label="Fewer people">−</button><b id="people">${cook.people}</b><button data-act="people" data-n="1" aria-label="More people">+</button></div>` : ""}</div>
        ${r.servings ? `<div class="makes"><b id="makes"></b>The data has no amounts in the ingredient list. You find them in the steps and in the original recipe.</div>` : ""}
        ${r.ingredients.map(i => `<div class="ing-row">
          ${i.allergens.length ? `<mark class="al" title="${esc(i.allergens.join(", "))}">${ICON.warn}${esc(i.name)}</mark>` : i.status === "missing" ? `<mark>+ ${esc(i.name)}</mark>` : `<span>${esc(i.name)}</span>`}<span class="grow"></span>
          ${i.status === "have" ? `<span style="color:var(--basil)" title="You have it">${ICON.check.replace("<svg", '<svg width="16" height="16"')}</span>`
            : i.status === "staple" ? '<span class="muted small">staple</span>'
            : (S.plan.includes(r.id) ? '<span class="muted small">on your list</span>' : `<button class="btn btn-secondary btn-sm" data-act="plan" data-id="${r.id}">+ List</button>`)}
        </div>`).join("")}
        ${tip ? `<div class="tip"><b>No ${esc(tip.name)}?</b>Use ${esc(tip.substitute)}${tip.note ? ". " + esc(tip.note) : "."}</div>`
              : missing.length ? `<div class="tip"><b>Missing ${missing.length === 1 ? "one thing" : missing.length + " things"}?</b>Add the dish to your list and we put only the missing ingredients on it.</div>` : ""}
        ${r.protein || r.carbs || r.fat ? `<div class="nut"><b class="small">Per 100 g</b>${bar("Protein", r.protein, 50)}${bar("Carbs", r.carbs, 100)}${bar("Fat", r.fat, 70)}</div>` : ""}
      </section>
      <section id="stepsSec">
        <div class="steps-head"><h2>How to cook it</h2><span class="muted" id="stepCount"></span></div>
        <div class="before"><b>Before you start</b>
          ${tools.length ? `<div><span class="muted small">Tools</span>${tools.map(t => `<span class="pill">${ICON.tool}${t}</span>`).join("")}</div>` : ""}
          <div><span class="muted small">Get out</span>${r.ingredients.map(i => `<span class="pill">${esc(i.name)}</span>`).join("")}</div></div>
        <div id="steps"></div>
        <p class="muted small">Recipe from All Recipes. <a class="link" href="https://www.allrecipes.com/search?q=${encodeURIComponent(r.name)}" target="_blank" rel="noopener">Find it on All Recipes</a></p>
      </section>
    </div><div style="height:72px"></div>`;
  drawPeople(); drawSteps();
};
function drawPeople() {
  if (!$("#people")) return;
  const n = cook.r.servings;
  $("#people").textContent = cook.people;
  $("#makes").textContent = `Makes ${plural(n, "serving")}. For ${cook.people}, use ${share(cook.people, n)}.`;
}
const partKey = (i, j) => i + "." + j;
const stepDone = i => cook.r.steps[i].parts.every((_, j) => cook.done.has(partKey(i, j)));
function usesLine(s, dark) {
  const st = Object.fromEntries(cook.r.ingredients.map(i => [i.name, i.status]));
  const items = s.uses.map(u => `<span class="pill ${st[u] === "missing" ? "need" : "ok"}">${st[u] === "missing" ? "+ " : ICON.check}${esc(u)}</span>`).concat(s.tools.map(t => `<span class="pill">${ICON.tool}${t}</span>`));
  return items.length ? `<div class="uses"><span class="muted small">Uses</span>${items.join("")}</div>` : "";
}
const facts = s => (s.heat ? `<span class="pill">${ICON.flame}${s.heat}</span>` : "") + (s.minutes ? `<span class="pill">${ICON.clock}${minText(s.minutes)}</span>` : "");
const partsList = i => `<ul class="parts">${cook.r.steps[i].parts.map((p, j) => { const on = cook.done.has(partKey(i, j));
  return `<li class="${on ? "on" : ""}"><button class="box ${on ? "on" : ""}" data-act="part" data-i="${i}" data-j="${j}" aria-pressed="${on}" aria-label="Done: ${esc(p.slice(0, 60))}">${on ? ICON.check : ""}</button><span>${esc(p)}</span></li>`; }).join("")}</ul>`;
const timerRunningHere = i => cook.total && cook.timerStep === i;

function drawSteps() {
  if (cook.full) { drawCooking(); return; }
  const box = $("#steps");
  if (!box || !cook.r) return;
  const steps = cook.r.steps;
  const n = steps.filter((_, i) => stepDone(i)).length;
  $("#stepCount").textContent = steps.length ? `${n} of ${steps.length} ${steps.length === 1 ? "step" : "steps"} done` : "";
  if (!steps.length) { box.innerHTML = '<p class="muted">This recipe has no steps in the data set.</p>'; return; }
  box.innerHTML = steps.map((s, i) => {
    const active = i === cook.step, done = stepDone(i);
    const body = done && !active ? `<p class="muted small" style="margin:4px 0 0">${s.parts.length} of ${s.parts.length} done. Tap to open again.</p>`
      : partsList(i) + usesLine(s) + (active ? `<div class="acts"><button class="btn btn-primary btn-sm" data-act="next-step">${i === steps.length - 1 ? "Done, enjoy!" : "Done, next step"}</button>
          ${s.minutes ? `<button class="btn btn-secondary btn-sm ${timerRunningHere(i) && cook.running ? "timer-on" : ""}" data-act="timer" data-i="${i}">${ICON.clock}<span class="${timerRunningHere(i) ? "clock" : ""}">${timerRunningHere(i) ? clockText(cook.left) : `Start ${minText(s.minutes)} timer`}</span></button>` : ""}</div>` : "");
    return `<div class="step ${done ? "done" : ""} ${active ? "active" : ""}">
      <button class="num" data-act="step" data-i="${i}" aria-label="Open step ${i + 1}">${done ? ICON.check.replace("<svg", '<svg width="14" height="14"') : i + 1}</button>
      <div class="step-b"><div class="step-h"><button class="step-t" data-act="step" data-i="${i}">${esc(s.title)}</button><span class="facts">${facts(s)}</span></div>${body}</div></div>`;
  }).join("") + (n === steps.length ? `<div class="tip" style="background:var(--basil-wash)"><b>All done.</b>Enjoy your meal. Did you like it? Tap Like so we can suggest similar dishes.</div>` : "");
}

/* Cooking mode: one step at a time on the whole screen. */
let wakeLock = null;
async function openCooking() {
  cook.full = true;
  const first = cook.r.steps.findIndex((_, i) => !stepDone(i));
  cook.step = first < 0 ? 0 : first;
  let box = $("#cooking");
  if (!box) { box = document.createElement("div"); box.id = "cooking"; box.setAttribute("role", "dialog"); box.setAttribute("aria-modal", "true"); box.setAttribute("aria-label", "Cooking mode"); document.body.append(box); }
  document.body.classList.add("no-scroll");
  app.inert = true;
  drawCooking();
  box.querySelector("[data-act=next-step]").focus();
  try { wakeLock = await navigator.wakeLock.request("screen"); } catch (e) { wakeLock = null; }
  if (cook.full) drawCooking(); else closeCooking();
}
function closeCooking() {
  if (wakeLock) { wakeLock.release().catch(() => {}); wakeLock = null; }
  $("#cooking")?.remove();
  document.body.classList.remove("no-scroll");
  app.inert = false;
  cook.full = false;
}
function drawCooking() {
  const box = $("#cooking");
  if (!box) return;
  const steps = cook.r.steps, i = cook.step, s = steps[i], next = steps[i + 1];
  const now = s.parts.findIndex((_, j) => !cook.done.has(partKey(i, j)));
  const here = timerRunningHere(i), left = here ? cook.left : s.minutes * 60;
  const other = cook.total && !here;
  const focused = document.activeElement && box.contains(document.activeElement) ? document.activeElement.dataset : null;
  box.innerHTML = `<div class="ck-top"><button class="ck-btn" data-act="exit-cooking">${ICON.x}<span>Exit</span></button>
      <div class="ck-name"><b>${esc(cook.r.name)}</b><span>Cooking for ${cook.people}</span></div>
      <span class="pill ck-wake" ${wakeLock ? "" : 'style="visibility:hidden"'}>Screen stays on</span></div>
    <div class="ck-bar">${steps.map((_, k) => `<i class="${k === i ? "now" : stepDone(k) ? "done" : ""}"></i>`).join("")}</div>
    <div class="ck-main"><div>
        <div class="ck-n">Step ${i + 1} of ${steps.length}</div><h1>${esc(s.title)}</h1><div class="facts">${facts(s)}</div>
        <div class="ck-now" aria-live="polite"><span>${now < 0 ? "Done" : "Now"}</span><p>${esc(now < 0 ? "This step is finished." : s.parts[now])}</p></div>
        ${s.parts.length > 1 ? partsList(i) : ""}${usesLine(s)}</div>
      <aside>${s.minutes ? `<div class="ck-timer"><span>Timer</span><b class="${here ? "clock" : ""}">${clockText(left)}</b><div><button class="btn ck-white" data-act="timer" data-i="${i}">${here && cook.running ? "Pause" : `${ICON.play}${here ? "Go on" : "Start timer"}`}</button><button class="ck-btn" data-act="timer-plus" data-i="${i}">+1 min</button></div></div>` : ""}
        ${other ? `<button class="ck-other" data-act="step" data-i="${cook.timerStep}">${ICON.clock}Step ${cook.timerStep + 1}: <b class="clock">${clockText(cook.left)}</b></button>` : ""}
        ${next ? `<div class="ck-next"><span>Up next</span><b>${esc(next.title)}</b><p>${esc(next.parts[0])}</p></div>` : `<div class="ck-next"><span>Up next</span><b>Enjoy your meal</b></div>`}</aside></div>
    <div class="ck-foot"><button class="ck-btn" data-act="prev-step" ${i ? "" : "disabled"}>${ICON.back}Back</button><span class="ck-keys">Use ← and → keys</span>
      <button class="btn ck-go" data-act="next-step">${next ? "Next step" : "Finish"}${ICON.next}</button></div>`;
  if (focused && focused.act) {
    const same = [...box.querySelectorAll(`[data-act="${focused.act}"]`)].find(b => b.dataset.j === focused.j) || box.querySelector("[data-act=next-step]");
    same?.focus({preventScroll: true});
  }
}
function tick() {
  cook.left--;
  if (cook.left <= 0) {
    clearInterval(cook.timer); cook.timer = null; cook.running = false;
    toast(`Time's up for step ${cook.timerStep + 1}`); beep();
    cook.total = 0; cook.left = 0; drawSteps(); return;
  }
  document.querySelectorAll(".clock").forEach(b => { b.textContent = clockText(cook.left); });
}
let audio = null;
function beep() {
  if (!audio) return;
  [0, .35, .7].forEach(t => { const o = audio.createOscillator(), g = audio.createGain(); o.frequency.value = 880; g.gain.value = .15; o.connect(g).connect(audio.destination); o.start(audio.currentTime + t); o.stop(audio.currentTime + t + .2); });
}
document.addEventListener("keydown", e => {
  if (!cook.full) return;
  if (e.key === "Escape") { closeCooking(); drawSteps(); }
  if (e.key === "ArrowRight") $("#cooking [data-act=next-step]")?.click();
  if (e.key === "ArrowLeft") $("#cooking [data-act=prev-step]:not(:disabled)")?.click();
});

/* 6. Shopping list. */
let shop = null;
VIEWS.list = async function () {
  app.innerHTML = header("list") + `<main class="wrap page"><div class="l-head"><div class="grow"><h1>Shopping list</h1>
    <p class="muted" style="margin:6px 0 0">Only the things you're missing for the dishes you picked.</p></div>
    <button class="btn btn-secondary" data-act="copy">Copy list</button><button class="btn btn-secondary" data-act="share">Share</button></div>
    <div id="shop"><p class="loading">Loading your list…</p></div></main>`;
  shop = await api(U("/shopping"));
  drawShop();
};
function drawShop() {
  const box = $("#shop");
  if (!box) return;
  setListCount(shop.left);
  if (!shop.total && !shop.dishes.length) {
    box.innerHTML = `<div class="empty"><div class="sticker-row" style="height:96px;width:96px;margin:0 auto 16px">${sticker("carrot", {r: -10})}</div>
      <h3>Your list is empty</h3><p>Pick a dish that needs one or two things and they show up here.</p><a class="btn btn-primary" href="#/dishes">Find dishes</a>
      ${addRow()}</div>`;
    return;
  }
  const item = (it, extra) => `<div class="item ${it.bought ? "on" : ""}">
    <button class="box ${it.bought ? "on" : ""}" data-act="${extra ? "toggle_extra" : "toggle"}" data-id="${it.id}" aria-pressed="${!!it.bought}" aria-label="Bought ${esc(it.name)}">${it.bought ? `<span style="color:#fff">${ICON.check}</span>` : ""}</button>
    <div class="grow"><div class="name">${esc(it.name)}</div><div class="for">${extra ? "added by you" : "for " + esc(it.for.join(", "))}</div></div>
    <div class="qty"><button data-act="${extra ? "qty_extra" : "qty"}" data-id="${it.id}" data-q="${it.qty - stepOf(it)}" data-u="${it.unit}" aria-label="Fewer">−</button><b>${it.qty}</b><button data-act="${extra ? "qty_extra" : "qty"}" data-id="${it.id}" data-q="${it.qty + stepOf(it)}" data-u="${it.unit}" aria-label="More">+</button></div>
    <select class="select unit" data-unit="${extra ? "qty_extra" : "qty"}" data-id="${it.id}" data-q="${it.qty}" data-old="${it.unit}" aria-label="Unit of ${esc(it.name)}">${META.units.map(u => `<option ${u === it.unit ? "selected" : ""}>${u}</option>`).join("")}</select>
    <button class="x" data-act="${extra ? "remove_extra" : "remove"}" data-id="${it.id}" aria-label="Remove ${esc(it.name)}">${ICON.x}</button></div>`;
  const pct = shop.total ? Math.round(shop.bought / shop.total * 100) : 0;
  box.innerHTML = `<div class="l-cols"><div>
      <div class="progress"><div class="grow"><b>${shop.bought} of ${shop.total} bought</b> <span class="muted small">${shop.left ? shop.left + " left" : "all done"}</span>
        <div class="track"><i style="width:${pct}%"></i></div></div>
        <div style="position:relative;width:60px;height:60px">${sticker("carrot", {r: -10, s: .62, x: -18, y: -18})}</div></div>
      ${addRow()}
      ${shop.aisles.map(a => `<div class="aisle"><div class="aisle-h">${esc(a.aisle)}<span>${a.items.length}</span></div>${a.items.map(it => item(it)).join("")}</div>`).join("")}
      ${shop.extras.length ? `<div class="aisle"><div class="aisle-h">Your own items<span>${shop.extras.length}</span></div>${shop.extras.map(it => item(it, true)).join("")}</div>` : ""}
      ${!shop.aisles.length && shop.dishes.length ? '<p class="muted" style="padding:0 14px">You have everything for the dishes you picked.</p>' : ""}
    </div>
    <aside><h2 style="font-size:20px;margin-bottom:14px">Cooking soon</h2>
      ${shop.dishes.length ? shop.dishes.map(d => {
        const status = !d.missing ? "Ready to cook" : d.bought ? `${d.bought} of ${d.missing} bought` : `Needs ${d.missing <= 2 ? esc(d.needs.join(" and ")) : d.missing + " things"}`;
        const p = d.missing ? d.bought / d.missing * 100 : 100;
        return `<div class="cook-card"><div class="t"><button class="dish-name" data-act="open" data-id="${d.id}">${esc(d.name)}</button>
          <button class="x" data-act="remove_dish" data-id="${d.id}" aria-label="Remove ${esc(d.name)} from the list">${ICON.x}</button></div>
          <div class="muted small">${status}</div><div class="track"><i style="width:${p}%"></i></div></div>`;
      }).join("") : '<p class="muted small">No dishes picked yet. <a class="link" href="#/dishes">Find dishes</a></p>'}
      <button class="btn btn-primary" style="width:100%;margin-top:8px" data-act="done" ${shop.bought ? "" : "disabled"}>Done shopping</button>
      <p class="muted small">Ticked items move into your kitchen, so these dishes become ready to cook.</p>
    </aside></div>`;
}
const stepOf = it => it.unit === "g" || it.unit === "ml" ? 50 : 1;
const addRow = () => `<form class="add-row" id="addExtra" style="text-align:left">${ICON.plus.replace("<svg", '<svg width="18" height="18" style="color:var(--stone)"')}
  <input id="extraName" placeholder="Add something else, like bread or coffee" aria-label="Add your own item"><button class="btn btn-primary" type="submit">Add</button></form>`;
async function shopAction(action, extra = {}) {
  shop = await api(U("/shopping"), {method: "POST", body: {action, ...extra}});
  drawShop();
}
function shopText() {
  const lines = [];
  for (const a of shop.aisles) { lines.push(a.aisle + ":"); for (const it of a.items) if (!it.bought) lines.push(`- ${it.name}, ${it.qty} ${it.unit}`); }
  const ex = shop.extras.filter(e => !e.bought);
  if (ex.length) { lines.push("Other:"); ex.forEach(e => lines.push(`- ${e.name}, ${e.qty} ${e.unit}`)); }
  return "Shopping list\n" + lines.join("\n");
}

// ------------------------------------------------------------ one click handler for everything
document.addEventListener("click", async e => {
  const el = e.target.closest("[data-act]");
  if (!el) return;
  const act = el.dataset.act, id = el.dataset.id ? +el.dataset.id : null;
  try {
    switch (act) {
      case "signout": flush(); signOut(); break;
      case "guest": setSession(await api("/api/guest", {method: "POST"})); S = null; location.hash = "#/kitchen"; break;
      case "remove-ing": removeIngredient(el.dataset.name); break;
      case "add-sugg": el.disabled = true; addIngredient(el.dataset.name, "suggestion"); break;
      case "staple": {
        const n = el.dataset.name, on = !S.staples.includes(n);
        S.staples = on ? [...S.staples, n] : S.staples.filter(x => x !== n);
        drawKitchen(); log(on ? "add_staple" : "remove_staple", {ingredient: n});
        await save({staples: S.staples}); loadSuggestions(); break;
      }
      case "time": await save({time: +el.dataset.v}); drawKitchen(); log("change_setting", {payload: {time: +el.dataset.v}}); break;
      case "diet": await save({diet: el.dataset.v}); drawKitchen(); log("change_setting", {payload: {diet: el.dataset.v}}); break;
      case "allergy": case "avoid": {
        const key = act === "allergy" ? "allergies" : "avoid", v = el.dataset.v;
        const list = S[key].includes(v) ? S[key].filter(x => x !== v) : [...S[key], v];
        S[key] = list; drawKitchen(); await save({[key]: list}); log("change_setting", {payload: {changed: key}}); break;
      }
      case "filters": filtersOpen = !filtersOpen; $("#filters").hidden = !filtersOpen; el.setAttribute("aria-expanded", filtersOpen); break;
      case "why": {
        const on = !openWhy.has(id); on ? openWhy.add(id) : openWhy.delete(id);
        $("#why" + id).hidden = !on; document.querySelector(`.why-line [data-id="${id}"]`).setAttribute("aria-expanded", on);
        if (on) { log("open_why", {recipe_id: id}); loadWhatIf(id); } break;
      }
      case "relax": await setting({...(el.dataset.time && {time: +el.dataset.time}), ...(el.dataset.miss && {maxMiss: el.dataset.miss})}); VIEWS.dishes(); break;
      case "mode": showMore = false; setting({mode: el.dataset.v}); break;
      case "show-more": showMore = true; log("show_more"); loadDishes(); break;
      case "open": if (location.hash === "#/dishes") listScroll = window.scrollY;
        log("click_recommendation", {recipe_id: id, payload: {rank: +el.dataset.rank || null, request_id: lastList?.request_id}}); location.hash = `#/recipe/${id}`; break;
      case "like": toggleLike(id, el); break;
      case "plan": await togglePlan(id); if (location.hash.startsWith("#/recipe/")) VIEWS.recipe(id); break;
      case "start-cooking": log("start_cooking", {recipe_id: cook.id}); await openCooking(); break;
      case "cooked": { const on = cook.r.cooked_days !== 0; await setCooked(on); toast(on ? "Saved. We suggest other dishes first for two weeks" : "Taken back"); break; }
      case "exit-cooking": closeCooking(); drawSteps(); break;
      case "people": cook.people = Math.max(1, Math.min(20, cook.people + +el.dataset.n)); drawPeople(); break;
      case "part": { const k = partKey(el.dataset.i, el.dataset.j); cook.done.has(k) ? cook.done.delete(k) : cook.done.add(k); cook.step = +el.dataset.i; drawSteps(); break; }
      case "step": cook.step = +el.dataset.i; drawSteps(); break;
      case "prev-step": cook.step = Math.max(0, cook.step - 1); drawSteps(); break;
      case "next-step": {
        const i = cook.step, last = i === cook.r.steps.length - 1;
        cook.r.steps[i].parts.forEach((_, j) => cook.done.add(partKey(i, j)));
        log("step_done", {recipe_id: cook.id, payload: {step: i + 1}});
        if (last) setCooked(true).catch(() => {});
        if (last && cook.full) { closeCooking(); toast("All done. Enjoy your meal!"); }
        if (!last) cook.step = i + 1;
        drawSteps(); if (cook.full) $("#cooking").scrollTop = 0; break;
      }
      case "timer": case "timer-plus": {
        const i = +el.dataset.i;
        try { audio = audio || new AudioContext(); } catch (e) { audio = null; }
        const fresh = !timerRunningHere(i);
        if (fresh) { clearInterval(cook.timer); cook.timerStep = i; cook.left = cook.total = cook.r.steps[i].minutes * 60; cook.running = false; }
        if (act === "timer-plus") { cook.left += 60; cook.total += 60; if (!fresh) { drawSteps(); break; } }
        cook.running = !cook.running; clearInterval(cook.timer);
        cook.timer = cook.running ? setInterval(tick, 1000) : null;
        drawSteps(); break;
      }
      case "toggle": case "toggle_extra": case "remove": case "remove_extra": case "remove_dish":
        await shopAction(act, {id}); if (act === "remove_dish") { S.plan = S.plan.filter(x => x !== id); } break;
      case "qty": case "qty_extra": if (+el.dataset.q >= 1) await shopAction(act, {id, qty: +el.dataset.q, unit: el.dataset.u}); break;
      case "done": {
        const n = shop.bought;
        await shopAction("done"); S = await api(U("/state")); setListCount(S.to_buy);
        toast(`${plural(n, "item")} moved into your kitchen`); break;
      }
      case "copy": await navigator.clipboard.writeText(shopText()); toast("List copied"); break;
      case "share":
        if (navigator.share) await navigator.share({title: "Shopping list", text: shopText()});
        else { await navigator.clipboard.writeText(shopText()); toast("Sharing isn't available here, so we copied the list"); }
        break;
    }
  } catch (err) { if (err.message !== "signed out" && err.name !== "AbortError") toast(err.message); }
});
document.addEventListener("change", async e => {
  const u = e.target.closest("[data-unit]");
  if (!u) return;
  const small = x => x === "g" || x === "ml", unit = u.value;
  let qty = +u.dataset.q;
  if (small(unit) && !small(u.dataset.old)) qty = 100;       // 1 pack -> 100 g
  if (!small(unit) && small(u.dataset.old)) qty = 1;
  try { await shopAction(u.dataset.unit, {id: +u.dataset.id, qty, unit}); } catch (err) { toast(err.message); }
});
document.addEventListener("submit", async e => {
  if (e.target.id !== "addExtra") return;
  e.preventDefault();
  const v = $("#extraName").value.trim();
  if (!v) return;
  try { await shopAction("add", {name: v}); $("#extraName")?.focus(); } catch (err) { toast(err.message); }
});

// ------------------------------------------------------------ start
(async function start() {
  META = await api("/api/meta").catch(() => META);
  route();
})();
