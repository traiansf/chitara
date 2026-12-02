// tools/html_assets/nav.js
document.addEventListener("DOMContentLoaded", () => {
  const sidebar = document.querySelector(".sidebar");
  if (!sidebar) return;

  const toggle = document.querySelector(".sidebar-toggle");
  if (toggle) {
    toggle.addEventListener("click", () => {
      sidebar.classList.toggle("open");
    });
  }

  const slug = listSlug(sidebar);
  if (!slug) {
    buildSidebar(sidebar, mainEntries());
    return;
  }
  // a list's mini-site (docs/<slug>/): its toc.js is already loaded on the
  // list's own index page, and loaded here, by a plain <script> (works on
  // file:// too, unlike fetch), on a song page opened as ?lista=<slug>
  const ready = () => {
    const lista = (window.LISTE || {})[slug];
    if (lista) enterList(sidebar, slug, lista);
    else buildSidebar(sidebar, mainEntries()); // unknown list: plain site
  };
  if ((window.LISTE || {})[slug]) { ready(); return; }
  const script = document.createElement("script");
  script.src = (sidebar.dataset.root || "") + slug + "/toc.js";
  script.onload = ready;
  script.onerror = ready;
  document.body.appendChild(script);
});

function listSlug(sidebar) {
  if (sidebar.dataset.lista) return sidebar.dataset.lista;
  const m = /[?&]lista=([a-z0-9-]+)(?:&|$)/.exec(location.search);
  return m ? m[1] : null;
}

function mainEntries() {
  // the song list lives once in assets/toc.js (window.TOC), not in every
  // page, so adding/moving/renaming a song doesn't rewrite the whole site;
  // TOC = [[partLabel, [[filename, title, searchKey], ...]], ...]
  return (window.TOC || []).map(([label, songs]) => ({
    label,
    songs: songs.map(([file, title, search]) => ({ file, title, search })),
  }));
}

function buildSidebar(sidebar, groups, query = "") {
  const root = sidebar.dataset.root || "";
  const current = sidebar.dataset.current;
  const frag = document.createDocumentFragment();
  for (const { label, songs } of groups) {
    const h = document.createElement("h3");
    h.textContent = label;
    frag.appendChild(h);
    for (const { file, title, search } of songs) {
      const a = document.createElement("a");
      a.className = file === current ? "song-link current" : "song-link";
      a.dataset.search = search;
      a.href = root + "songs/" + file + query;
      a.textContent = title;
      frag.appendChild(a);
    }
  }
  sidebar.appendChild(frag);
  // scroll the current song into view on load — works on desktop (sidebar
  // always visible) and on mobile (still laid out, just translated
  // off-screen until opened, so the scroll position is already correct
  // by the time the panel slides in)
  const cur = sidebar.querySelector(".current");
  if (cur) cur.scrollIntoView({ block: "center" });
  initSidebarFilter(sidebar);
}

function enterList(sidebar, slug, lista) {
  // the same song pages, seen through a list: its songs only, in its
  // order, ←/→ and home staying inside it, each song in the list's key
  const root = sidebar.dataset.root || "";
  const query = "?lista=" + slug;
  buildSidebar(sidebar, [{ label: lista.title, songs: lista.songs }], query);
  const current = sidebar.dataset.current;
  if (!current) return; // the list's own index page
  const home = document.querySelector(".home-link");
  if (home) home.href = root + slug + "/index.html";
  const i = lista.songs.findIndex((s) => s.file === current);
  if (i === -1) return; // a song outside the list: no list key, no list ←/→
  const nav = document.querySelector(".song-nav");
  if (nav) {
    nav.textContent = "";
    const link = (s, text) => {
      const a = document.createElement("a");
      a.href = s.file + query;
      a.textContent = text;
      nav.appendChild(a);
      nav.appendChild(document.createTextNode(" "));
    };
    if (i > 0) link(lista.songs[i - 1], "← " + lista.songs[i - 1].title);
    if (i + 1 < lista.songs.length) link(lista.songs[i + 1], lista.songs[i + 1].title + " →");
  }
  const song = lista.songs[i];
  const meta = document.querySelector(".meta");
  if (meta && song.moved) meta.appendChild(document.createTextNode(" · transpus: " + song.moved));
  if (typeof setListTranspose === "function") setListTranspose(slug, song);
}

function normalizeFilterText(s) {
  // same idea as generate_html.py's search_key: strip diacritics via NFD
  // decomposition + drop the combining marks, then lowercase
  return s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
}

function initSidebarFilter(sidebar) {
  const input = sidebar.querySelector(".sidebar-filter");
  if (!input) return;
  const links = Array.from(sidebar.querySelectorAll(".song-link"));
  const headers = Array.from(sidebar.querySelectorAll("h3"));

  const apply = () => {
    const q = normalizeFilterText(input.value.trim());
    for (const a of links) {
      a.classList.toggle("filtered-out", !(!q || a.dataset.search.includes(q)));
    }
    for (const h of headers) {
      let el = h.nextElementSibling;
      let anyVisible = false;
      while (el && el.tagName !== "H3") {
        if (el.classList.contains("song-link") && !el.classList.contains("filtered-out")) {
          anyVisible = true;
          break;
        }
        el = el.nextElementSibling;
      }
      h.classList.toggle("filtered-out", !anyVisible);
    }
  };

  input.addEventListener("input", apply);
  input.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      input.value = "";
      apply();
    }
  });
}
