"use strict";
// The names, the statement about them and the photographs are not in the public code. The server gives them; they are put in as text.
const make = (tag, name, text) => { const e = document.createElement(tag); if (name) e.className = name; if (text) e.textContent = text; return e; };
fetch("/people").then((r) => r.json()).then(({ statement = [], people = [] }) => {
  if (statement.length) document.getElementById("statement").replaceChildren(...statement.map((t) => make("p", "", t)));
  for (const p of people) {
    const li = make("li"), frame = make("div", "portrait");
    if (p.photo) {
      const i = make("img");
      i.src = "/pictures/" + encodeURIComponent(p.photo); i.alt = "";      // the name stands below it
      frame.append(i);
    } else frame.append(make("span", "", p.name.replace(/^(Professor|Prof\.?|Dr\.?|Mr\.?|Mrs\.?|Ms\.?) /, "").split(/\s+/).map((w) => w[0]).join("").slice(0, 3)));
    frame.setAttribute("aria-hidden", "true");
    li.append(frame, make("strong", "", p.name), make("span", "", p.position));
    document.getElementById("people").append(li);
  }
}).catch(() => {});
