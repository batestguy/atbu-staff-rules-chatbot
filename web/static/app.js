"use strict";
// The chat lives here only, in this page. Everything from the server is put in as text, never as HTML.
const $ = (id) => document.getElementById(id);
const form = $("form"), box = $("question"), send = $("send"), fresh = $("fresh"), talk = $("talk"), state = $("status"), wrong = $("wrong");
const MOST = 6;
const NEXT = ["Are there any exceptions?", "Who decides this?", "What happens if I do not follow it?"];      // follow-ups that fit most rules
let chat = [], call = null;

function make(tag, name, text) {
  const e = document.createElement(tag);
  if (name) e.className = name;
  if (text) e.textContent = text;
  return e;
}

// The documents break their lines where the paper ended. Join them again, but start a new line at (a), (ii), 3. and the like. A table keeps its lines.
function paragraphs(rule) {
  if (rule.kind === "table") return [make("p", "table", rule.text)];
  const out = [], bare = (t) => t.replace(/^\(?[a-z0-9]{1,5}[.)]+\s+/i, "").replace(/\W+/g, " ").trim().toLowerCase();
  let heading = false;      // the rule's own heading keeps a line to itself
  for (const line of rule.text.split("\n").map((l) => l.trim()).filter(Boolean)) {
    if (!out.length || heading || /^(\([a-z0-9]{1,5}\)|[a-z0-9]{1,4}[.)])\s/i.test(line)) out.push(line);
    else out[out.length - 1] += " " + line;
    heading = out.length === 1 && Boolean(rule.title) && bare(out[0]) === bare(rule.title);
  }
  return out.map((t) => make("p", "", t));
}

function book(rule) {
  const d = make("details", "rule"), s = make("summary"), page = make("div", "page"), words = make("blockquote");
  d.dataset.id = rule.id;
  d.dataset.book = rule.document;
  if (rule.title) s.append(make("span", "title", rule.title));
  s.append(make("span", rule.title ? "where" : "title", rule.name));
  if (rule.comes_under) page.append(make("p", "under", "Comes under: " + rule.comes_under));
  words.append(...paragraphs(rule));
  page.append(words);
  const proof = make("p", "proof", [rule.label && rule.label[0].toUpperCase() + rule.label.slice(1), rule.status].filter(Boolean).join(". ") + " ");
  if (rule.link) {
    const a = make("a", "", `Open page ${rule.page} of the PDF`);
    a.href = rule.link; a.target = "_blank"; a.rel = "noopener noreferrer";
    a.append(make("span", "", " (new tab)"));
    proof.append(a);
  }
  page.append(proof);
  d.append(s, page);
  return d;
}

function showRules(turn, rules) {
  turn.rules.replaceChildren(make("h3", "", rules.length ? `The ${rules.length} closest rules` : "No rules found"));
  const pile = make("div", "pile");
  pile.append(...rules.map(book));
  if (pile.firstChild && matchMedia("(min-width: 60rem)").matches) pile.firstChild.open = true;      // on a phone it would push the others out of sight
  turn.rules.append(pile);
}

function showAnswer(turn, got) {
  const parts = [], words = got.ask || got.explanation, asks = Boolean(got.ask) || /\?$/.test(words);
  parts.push(make("h3", "", words ? (asks ? "One thing first" : "Explanation") : "No explanation this time"));
  for (const p of words.split(/\n+/).filter(Boolean)) parts.push(make("p", "words", p));
  if (got.note) parts.push(make("p", "", got.note));
  if (got.used.length) {
    const by = make("p", "by", "Written by AI, so check it. "), go = make("a", "", got.used.length > 1 ? "Read the rules it used" : "Read the rule it used");
    go.href = "#";
    go.onclick = (e) => {
      e.preventDefault();
      const d = turn.rules.querySelector(".used");
      d.open = true; d.scrollIntoView({ block: "start" }); d.querySelector("summary").focus({ preventScroll: true });
    };
    by.append(go);
    parts.push(by);
  }
  if (asks && /senior or junior/i.test(words) && chat.length < MOST) {
    const choice = make("div", "choice");
    for (const group of ["Senior", "Junior"]) {
      const b = make("button", "", group + " staff");
      b.type = "button";
      b.onclick = () => { choice.remove(); ask(`I am ${group.toLowerCase()} staff.`); };
      choice.append(b);
    }
    parts.push(choice);
  }
  if (!asks && chat.length < MOST) parts.push(goOn(Boolean(got.explanation)));
  turn.said.replaceChildren(...parts);
  for (const id of got.used) {
    const d = [...turn.rules.querySelectorAll(".rule")].find((r) => r.dataset.id === id);
    if (!d || d.classList.contains("used")) continue;
    d.classList.add("used");
    d.open = true;
    d.querySelector("summary").append(make("span", "bookmark", "Used in the explanation"));
  }
}

// The chat can go on: said in words under the newest answer, with follow-ups to pick if there is an explanation to follow.
function goOn(explained) {
  const next = make("div", "next"), chips = make("div", "chips");
  if (!explained) {
    next.append(make("h3", "", "Keep going"), make("p", "", "Look through the rules below, or ask again in other words in the box at the bottom."));
    return next;
  }
  next.append(make("h3", "", "Keep going"), make("p", "", "Ask a follow-up in the box below, or pick one:"), chips);
  for (const words of NEXT) {
    const b = make("button", "chip", words);
    b.type = "button";
    b.onclick = () => ask(words);
    chips.append(b);
  }
  return next;
}

function busy(yes) {
  send.disabled = yes;
  for (const b of document.querySelectorAll(".choice button, .chip")) b.disabled = yes;
}

function settle() {
  const asked = chat.length > 0, full = chat.length >= MOST;
  document.body.classList.toggle("asked", asked);
  fresh.hidden = !asked;
  $("label").textContent = asked ? "Ask a follow-up" : "Your question";
  send.textContent = asked ? "Send" : "Find the rules";
  box.rows = asked ? 1 : 3;
  $("count").textContent = asked ? `Question ${chat.length + 1} of ${MOST}` : "";
  $("full").hidden = !full;
  for (const e of [$("label"), $("count"), box, $("care"), send]) e.hidden = full;
}

function startAgain(words) {
  call?.abort();
  call = null; chat = [];
  talk.replaceChildren(); state.textContent = ""; wrong.textContent = "";
  box.value = words || "";
  busy(false); settle(); box.focus();
}

const TROUBLE = {
  busy: "Several people are asking right now. Wait a minute, then send it again.",
  unfit: "This question could not be sent. Make it shorter, or start a new question.",
  line: "The assistant did not answer. Check your connection, then send the question again.",
};

async function ask(question) {
  if (call) return;
  const mine = call = new AbortController();
  const turns = [...chat.map((t) => t.question), question], said = chat.map((t) => t.whole);
  wrong.textContent = "";
  talk.querySelector(".next")?.remove();
  const block = make("article", "turn"), head = make("h2", "", question), turn = { question, block, said: make("section", "said"), rules: make("section", "rules") };
  head.tabIndex = -1;
  const wait = make("div", "wait");
  wait.append(make("h3", "", "Looking for the rules"), make("i"), make("i"));
  turn.said.append(wait);
  block.append(head, turn.said, turn.rules);
  talk.append(block);
  chat.push(turn);
  busy(true); settle();
  box.value = "";
  state.textContent = "Looking for the rules.";
  head.focus({ preventScroll: true });
  block.scrollIntoView({ block: "start" });

  let trouble = "line";
  try {
    const reply = await fetch("/ask", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ turns, said }), signal: mine.signal });
    if (!reply.ok) { trouble = reply.status === 422 ? "unfit" : "line"; throw new Error("refused"); }
    const read = reply.body.getReader(), text = new TextDecoder();
    let left = "";
    for (;;) {
      const { done, value } = await read.read();
      left += done ? text.decode() : text.decode(value, { stream: true });
      const lines = left.split("\n");
      left = lines.pop();
      for (const got of lines.filter(Boolean).map((l) => JSON.parse(l))) {
        if (got.step === "rules") {
          showRules(turn, got.rules);
          if (!got.ask) {
            wait.querySelector("h3").textContent = "Writing the explanation, usually within half a minute";
            state.textContent = `${got.rules.length} rules found. Writing the explanation.`;
          }
        } else if (got.step === "answer") {
          turn.whole = got.ask || got.whole || got.note;
          showAnswer(turn, got);
          state.textContent = got.ask || (got.explanation ? "The explanation is ready." : "There is no explanation. " + got.note);
        } else { trouble = got.step === "busy" ? "busy" : "line"; throw new Error(got.step); }
      }
      if (done) break;
    }
    if (!turn.whole) throw new Error("cut off");
  } catch {
    if (mine.signal.aborted) return;
    chat.pop();
    state.textContent = "";
    wrong.textContent = TROUBLE[trouble];
    box.value = question;
    if (turn.rules.childElementCount) turn.said.replaceChildren(make("h3", "", "No explanation this time"), make("p", "", "The rules below were found before the connection was lost."));
    else block.remove();
  }
  call = null;
  busy(false); settle();
}

form.addEventListener("submit", (e) => {
  e.preventDefault();
  const q = box.value.trim();
  if (q) ask(q);
});
box.addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); form.requestSubmit(); } });
fresh.addEventListener("click", () => startAgain());
for (const b of document.querySelectorAll("#examples .chip")) b.addEventListener("click", () => ask(b.textContent));

// The shelf slides by touch, by wheel, by Tab, and by these two buttons when there is more than fits.
const books = $("books"), back = $("back"), on = $("on");
function shelf() {
  const more = books.scrollWidth - books.clientWidth;
  back.parentElement.hidden = more < 4;
  back.disabled = books.scrollLeft < 4;
  on.disabled = books.scrollLeft > more - 4;
}
back.onclick = () => books.scrollBy({ left: -books.clientWidth * .8 });
on.onclick = () => books.scrollBy({ left: books.clientWidth * .8 });
books.addEventListener("scroll", shelf, { passive: true });
new ResizeObserver(shelf).observe(books);
settle();
