"use strict";
// The names and photographs are not in the public code. The server gives them; they are put in as text.
const make = (tag, name, text) => { const e = document.createElement(tag); if (name) e.className = name; if (text) e.textContent = text; return e; };
fetch("/people").then((r) => r.ok ? r.json() : []).then((people) => {
  for (const p of people) {
    const li = make("li"), frame = make("div", "portrait"), name = p.name || "Name to be added";
    if (p.photo) {
      const i = make("img");
      i.src = "/pictures/" + encodeURIComponent(p.photo); i.alt = "Photograph of " + name;
      frame.append(i);
    } else {
      frame.append(make("span", "", p.name ? p.name.split(/\s+/).map((w) => w[0]).join("").slice(0, 3) : "?"));
      frame.setAttribute("aria-hidden", "true");
    }
    const words = make("div");
    words.append(make("h3", "", name), make("p", "position", p.position || "Position to be added"), make("p", "", p.part));
    li.append(frame, words);
    document.getElementById("people").append(li);
  }
}).catch(() => {});
