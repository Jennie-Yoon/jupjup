// 휴대폰에서는 탭 줄이 가로로 넘쳐서 뒤쪽 탭이 가려진다. 건강·영양제는 앞쪽에 둔다.
const CATEGORIES = ["전체", "건강·영양제", "식재료", "간식·음료", "생활·주방", "뷰티·위생", "반려동물", "IT·가전", "기타"];
const SOURCES = [
  { key: "전체", label: "전체" },
  { key: "임박몰", label: "임박몰" },
  { key: "국내핫딜", label: "국내핫딜" },
  { key: "직구", label: "직구" },
];
const PAGE_SIZE = 30;
const SOURCE_NAMES = { 임박몰: "떠리몰", 국내핫딜: "클리앙 알뜰구매", 직구: "아이허브" };

const state = {
  deals: [],
  meta: null,
  category: "전체",
  source: "전체",
  query: "",
  sort: "new",
  freeOnly: false,
  cheapOnly: false,
  shown: PAGE_SIZE,
};

const el = {
  updated: document.getElementById("updated"),
  q: document.getElementById("q"),
  sort: document.getElementById("sort"),
  quick: document.getElementById("quick"),
  categories: document.getElementById("categories"),
  sources: document.getElementById("sources"),
  count: document.getElementById("count"),
  deals: document.getElementById("deals"),
  empty: document.getElementById("empty"),
  more: document.getElementById("more"),
  sourcesNote: document.getElementById("sources-note"),
};

const won = (n) => n.toLocaleString("ko-KR");
const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

function timeAgo(iso) {
  if (!iso) return "";
  const then = new Date(iso);
  if (Number.isNaN(then.getTime())) return "";
  const diff = (Date.now() - then.getTime()) / 1000;
  if (diff < 60) return "방금";
  if (diff < 3600) return `${Math.floor(diff / 60)}분 전`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}시간 전`;
  if (diff < 86400 * 7) return `${Math.floor(diff / 86400)}일 전`;
  return `${then.getMonth() + 1}/${then.getDate()}`;
}

function shipBadge(deal) {
  switch (deal.shipping) {
    case "free":
      return '<span class="ship free">무료배송</span>';
    case "paid":
      return '<span class="ship paid">배송비 별도</span>';
    case "none":
      return '<span class="ship digital">디지털 코드</span>';
    case "conditional":
      return `<span class="ship conditional">조건부 무료</span>${
        deal.shipping_note ? `<span class="ship-note">${esc(deal.shipping_note)}</span>` : ""
      }`;
    default:
      return '<span class="ship unknown">배송비 확인</span>';
  }
}

function cardHtml(deal) {
  const hasImg = Boolean(deal.image);
  const thumb = hasImg
    ? `<img class="thumb" src="${esc(deal.image)}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.replaceWith(Object.assign(document.createElement('div'),{className:'thumb-fallback'}))">`
    : '<div class="thumb-fallback"></div>';

  const priceHtml = deal.price
    ? `<span class="price">${won(deal.price)}<small>원</small></span>`
    : `<span class="price" style="font-size:13px;color:var(--text-3)">가격 확인</span>`;

  const wasHtml =
    deal.list_price && deal.price && deal.list_price > deal.price
      ? `<span class="was">${won(deal.list_price)}원</span>`
      : "";
  const pctHtml = deal.discount_pct ? `<span class="pct">${deal.discount_pct}%</span>` : "";

  const meta = [];
  if (deal.expires_at) meta.push(`소비기한 ${deal.expires_at.slice(5).replace("-", ".")}`);
  if (deal.posted_at) meta.push(`${timeAgo(deal.posted_at)} 등록`);

  // 수집기가 상품명에서 용량·수량을 읽어 낸 단가. 확실한 상품에만 있다.
  const unitHtml = deal.unit_price_text ? `<p class="unit">${esc(deal.unit_price_text)}</p>` : "";

  return `<li class="card${hasImg ? "" : " noimg"}">
    ${thumb}
    <div class="card-body">
      <div class="badges">
        <span class="badge cat">${esc(deal.category)}</span>
        <span class="badge src-${esc(deal.source)}">${esc(deal.source_name || deal.source)}</span>
        ${deal.badge ? `<span class="badge event">${esc(deal.badge)}</span>` : ""}
      </div>
      <p class="title">${esc(deal.title)}</p>
      <div class="price-row">${pctHtml}${priceHtml}${wasHtml}</div>
      ${unitHtml}
      <div class="ship-row">${shipBadge(deal)}${
        meta.length ? `<span class="meta">${esc(meta.join(" · "))}</span>` : ""
      }<a class="open" href="${esc(deal.url)}" target="_blank" rel="noopener noreferrer nofollow">상품 보기 ↗</a></div>
    </div>
  </li>`;
}

function filtered() {
  const q = state.query.trim().toLowerCase();
  let rows = state.deals.filter((d) => {
    if (state.category !== "전체" && d.category !== state.category) return false;
    if (state.source !== "전체" && d.source !== state.source) return false;
    if (state.freeOnly && d.shipping !== "free") return false;
    if (state.cheapOnly && !(d.price && d.price <= 10000)) return false;
    if (q && !d.title.toLowerCase().includes(q)) return false;
    return true;
  });
  if (state.sort === "price") {
    rows = rows.slice().sort((a, b) => (a.price || 1e12) - (b.price || 1e12));
  } else if (state.sort === "discount") {
    // 할인율 높은순. 할인율이 없는 상품은 뒤로, 같으면 최근 등록, 그다음 낮은 가격.
    rows = rows.slice().sort((a, b) => {
      const ap = a.discount_pct || 0;
      const bp = b.discount_pct || 0;
      if (ap !== bp) return bp - ap;
      const ak = a.posted_at || "";
      const bk = b.posted_at || "";
      if (ak !== bk) return ak < bk ? 1 : -1;
      return (a.price || 1e12) - (b.price || 1e12);
    });
  } else {
    // 올라온 시각이 있는 상품을 앞에, 시간 정보가 없는 상품은 뒤에 둔다.
    rows = rows.slice().sort((a, b) => {
      const ak = a.posted_at || "";
      const bk = b.posted_at || "";
      if (ak && bk) return ak < bk ? 1 : ak > bk ? -1 : 0;
      if (ak) return -1;
      if (bk) return 1;
      return 0;
    });
  }
  return rows;
}

function render() {
  const rows = filtered();
  const view = rows.slice(0, state.shown);
  el.deals.innerHTML = view.map(cardHtml).join("");
  el.empty.hidden = rows.length > 0;
  el.count.textContent = rows.length ? `${won(rows.length)}개` : "";
  el.more.hidden = rows.length <= state.shown;
  el.more.textContent = `더 보기 (${won(Math.min(state.shown, rows.length))}/${won(rows.length)})`;
}

function applyFromHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  state.category = CATEGORIES.includes(p.get("c")) ? p.get("c") : "전체";
  state.source = SOURCES.some((s) => s.key === p.get("s")) ? p.get("s") : "전체";
  if (p.get("q")) {
    state.query = p.get("q");
    el.q.value = state.query;
  }
  const order = p.get("o");
  state.sort = order === "price" || order === "discount" ? order : "new";
  el.sort.value = state.sort;
  state.freeOnly = p.get("f") === "1";
  state.cheapOnly = p.get("p") === "1";
}

function writeHash() {
  const p = new URLSearchParams();
  if (state.category !== "전체") p.set("c", state.category);
  if (state.source !== "전체") p.set("s", state.source);
  if (state.query) p.set("q", state.query);
  if (state.sort !== "new") p.set("o", state.sort);
  if (state.freeOnly) p.set("f", "1");
  if (state.cheapOnly) p.set("p", "1");
  const h = p.toString();
  history.replaceState(null, "", h ? `#${h}` : location.pathname + location.search);
}

function syncControls() {
  for (const btn of el.categories.children) {
    btn.setAttribute("aria-selected", String(btn.dataset.cat === state.category));
  }
  for (const btn of el.sources.children) {
    btn.setAttribute("aria-selected", String(btn.dataset.src === state.source));
  }
  for (const btn of el.quick.children) {
    const on = btn.dataset.quick === "free" ? state.freeOnly : state.cheapOnly;
    btn.setAttribute("aria-pressed", String(on));
  }
}

function update(reset = true) {
  if (reset) state.shown = PAGE_SIZE;
  syncControls();
  writeHash();
  render();
}

function buildControls() {
  el.categories.innerHTML = CATEGORIES.map(
    (c) =>
      `<button class="tab" role="tab" data-cat="${esc(c)}" aria-selected="${c === state.category}">${esc(c)}</button>`
  ).join("");

  el.sources.innerHTML = SOURCES.map(
    (s) =>
      `<button class="src" role="tab" data-src="${esc(s.key)}" aria-selected="${
        s.key === state.source
      }">${esc(s.label)}</button>`
  ).join("");

  el.categories.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-cat]");
    if (!btn) return;
    state.category = btn.dataset.cat;
    update();
  });

  el.sources.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-src]");
    if (!btn) return;
    state.source = btn.dataset.src;
    update();
  });

  el.quick.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-quick]");
    if (!btn) return;
    if (btn.dataset.quick === "free") state.freeOnly = !state.freeOnly;
    else state.cheapOnly = !state.cheapOnly;
    update();
  });

  let timer;
  el.q.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      state.query = el.q.value;
      update();
    }, 160);
  });

  el.sort.addEventListener("change", () => {
    state.sort = el.sort.value;
    update();
  });

  el.more.addEventListener("click", () => {
    state.shown += PAGE_SIZE;
    render();
  });
}

async function load() {
  const res = await fetch(`data/deals.json?v=${Date.now()}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`deals.json ${res.status}`);
  const data = await res.json();
  state.deals = data.deals || [];
  state.meta = data;

  const when = data.updated_at ? new Date(data.updated_at) : null;
  el.updated.textContent = when
    ? `${when.getMonth() + 1}/${when.getDate()} ${String(when.getHours()).padStart(2, "0")}:${String(
        when.getMinutes()
      ).padStart(2, "0")} 기준`
    : "";

  const names = [...new Set(state.deals.map((d) => d.source_name || d.source))];
  el.sourcesNote.textContent = names.length ? `수집처: ${names.join(" · ")}` : "";
}

(async function main() {
  buildControls();
  applyFromHash();
  try {
    await load();
  } catch (err) {
    el.count.textContent = "목록을 불러오지 못했어요. 잠시 뒤 새로고침해 주세요.";
    console.error(err);
    return;
  }
  update(false);
})();
