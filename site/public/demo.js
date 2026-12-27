// The hands-on demo: the visitor makes the same clicks as in real life. Nothing here signs in or downloads.
// Uses copy() and byId() from copy.js. The numbers are [start, length] of each sound in demo.mp3.
const CLIPS = {"click": [0, 0.13], "pop": [0.3, 0.14], "paper": [0.6, 0.18], "key": [0.9, 0.064], "tick": [1.1, 0.25], "success": [1.5, 0.665], "servo": [2.3, 0.29], "whoosh_s": [2.7, 0.45], "unlock": [3.3, 0.27], "toss": [3.7, 0.33], "land": [4.2, 0.19], "roll": [4.5, 1.03], "thump": [5.7, 0.33]};

const demo = byId("demo");
const find = (selector) => demo.querySelector(selector);
const stage = find(".stage");
const say = find(".say");
const hint = find(".hint");
const calm = matchMedia("(prefers-reduced-motion:reduce)");

// Sound: silent until the visitor clicks inside the demo.
const soundButton = find(".sound");
const memory = {
  get() { try { return localStorage.getItem("sound"); } catch { return null; } },
  set(value) { try { localStorage.setItem("sound", value); } catch { /* private window */ } },
};
let soundOn = memory.get() !== "off";
let audio, clips;
function loadSound() {
  fetch("demo.mp3").then((response) => response.arrayBuffer())
    .then((data) => new OfflineAudioContext(1, 1, 48000).decodeAudioData(data))
    .then((buffer) => { clips = buffer; }).catch(() => {});
}
function play(name, volume = 1) {
  if (!soundOn || !clips || !audio) return;
  const source = audio.createBufferSource();
  const gain = audio.createGain();
  source.buffer = clips;
  gain.gain.value = volume * 0.6;
  source.connect(gain).connect(audio.destination);
  source.start(0, ...CLIPS[name]);
}
function showSound() {
  soundButton.setAttribute("aria-pressed", soundOn);
  soundButton.querySelector("span").textContent = soundOn ? "Sound on" : "Sound off";
}
soundButton.addEventListener("click", () => {
  soundOn = !soundOn;
  memory.set(soundOn ? "on" : "off");
  showSound();
  play("pop");
});
demo.addEventListener("click", () => {
  audio ??= window.AudioContext && new AudioContext();
  if (audio?.state === "suspended") audio.resume();
}, true);
showSound();

// A run is cancelled when the visitor jumps to another step.
let run = 0;
class Stopped extends Error {}
function script(steps) {
  const mine = ++run;
  const wait = (ms) => new Promise((resolve, reject) => setTimeout(() => (mine === run ? resolve() : reject(new Stopped())), ms));
  steps(wait).catch((error) => { if (!(error instanceof Stopped)) throw error; });
}

const on = (selector, value = true) => demo.querySelectorAll(selector).forEach((element) => element.classList.toggle("on", value));
const move = (element, frames, options) => calm.matches ? null : element.animate(frames, options);
const tone = (name) => { stage.dataset.tone = name; };
const tell = (text) => { say.textContent = text; };
const hop = () => move(find(".bot-box"), [{ transform: "none" }, { transform: "translateY(-14%)" }, { transform: "none" }], { duration: 340, easing: "ease-out" });
function robot(away) {
  if (find(".bot-box").classList.contains("away") === away) return;
  find(".bot-box").classList.toggle("away", away);
  move(find(".bot-box"), [{ transform: "scaleX(0)" }, { transform: "scaleX(1)" }], { duration: 240, easing: "ease-out" });
  play("servo");
}

// The drawn pointer shows what to click next.
let target;
function placeHint() {
  if (!target) return;
  const box = target.getBoundingClientRect();
  const home = stage.getBoundingClientRect();
  hint.style.transform = `translate(${box.right - home.left - Math.min(44, box.width * 0.2)}px,${box.top - home.top + box.height * 0.55}px)`;
}
function point(selector) {
  const hadFocus = demo.contains(document.activeElement) || document.activeElement === document.body && target;
  target = selector ? find(selector) : null;
  hint.classList.toggle("on", Boolean(target));
  if (!target) return;
  placeHint();
  setTimeout(placeHint, 420); // after the panel has slid in
  if (hadFocus && demo.dataset.used) target.focus({ preventScroll: true });
}
addEventListener("resize", placeHint);

async function type(wait, selector) {
  const line = find(selector);
  const code = line.querySelector("code");
  const text = code.dataset.text ??= code.textContent;
  code.textContent = "";
  line.classList.add("on");
  for (let i = 1; i <= text.length; i++) {
    code.textContent = text.slice(0, i);
    if (i % 3 === 1) play("key", 0.8);
    await wait(calm.matches ? 0 : 17);
  }
}
function full(selector) {
  const code = find(selector + " code");
  if (code.dataset.text) code.textContent = code.dataset.text;
  on(selector);
  on(selector + " .ok");
}
const done = (selector) => { on(selector + " .ok"); play("tick"); };

function reset(step, name) {
  run++;
  on(".pane,.menu,.row,.ok,.view,.pasted,.result", false);
  demo.querySelectorAll(".flying").forEach((file) => file.remove());
  demo.querySelectorAll(".steps-nav button").forEach((button, i) => {
    if (i === step) button.setAttribute("aria-current", "step"); else button.removeAttribute("aria-current");
  });
  tone(name);
  point(null);
  robot(false);
}

const scenes = [
  function copyScene() {
    reset(0, "cream");
    on(".p-copy");
    find(".do-copy").textContent = "Copy the message";
    find(".do-copy").classList.remove("copied");
    tell("Your turn. Copy the message.");
    point(".do-copy");
  },
  function pasteScene() {
    reset(1, "ink");
    on(".p-agent");
    tell("Open your agent and paste it.");
    script(async (wait) => {
      await wait(450);
      on(".menu");
      play("pop");
      point(".do-paste");
    });
  },
  function signScene() {
    reset(2, "ink");
    on(".p-agent,.pasted");
    full(".r1");
    on(".r2");
    const code = find(".r2 code");
    if (code.dataset.text) code.textContent = code.dataset.text;
    openBrowser();
  },
  function askScene() {
    reset(3, "orange");
    on(".p-ask");
    tell("Now just ask. Try one.");
    point(".asks button");
  },
];

function openBrowser() {
  demo.querySelectorAll(".steps-nav button").forEach((button, i) => {
    if (i === 2) button.setAttribute("aria-current", "step"); else button.removeAttribute("aria-current");
  });
  on(".p-web,.v-account");
  play("whoosh_s");
  robot(true);
  tell("Your browser opens. Pick your school account.");
  point(".do-account");
}

find(".do-copy").addEventListener("click", async (event) => {
  const button = event.currentTarget;
  play("click");
  point(null);
  const ok = await copy(byId("prompt"));
  button.textContent = ok ? "Copied" : "Use the button above";
  button.classList.add("copied");
  play("success");
  hop();
  tell(ok ? "Copied. That is the real message." : "Your browser blocked the copy. The demo still works.");
  script(async (wait) => { await wait(1300); scenes[1](); });
});

find(".do-paste").addEventListener("click", () => {
  play("click");
  point(null);
  on(".menu", false);
  on(".pasted");
  play("paper");
  tell("Your agent installs the tool.");
  script(async (wait) => {
    await wait(600);
    await type(wait, ".r1");
    await wait(550);
    done(".r1");
    await wait(450);
    await type(wait, ".r2");
    await wait(450);
    openBrowser();
  });
});

find(".do-account").addEventListener("click", () => {
  play("click");
  on(".v-account", false);
  on(".v-open");
  play("pop");
  tell("Let it open ESTIN Elearn.");
  point(".do-open");
});

find(".do-open").addEventListener("click", () => {
  play("click");
  point(null);
  on(".v-open", false);
  on(".v-done");
  play("unlock");
  tell("Signed in. The agent never saw your password.");
  script(async (wait) => {
    await wait(150);
    play("success");
    await wait(1250);
    on(".p-web", false);
    play("whoosh_s");
    robot(false);
    await wait(350);
    done(".r2");
    await wait(350);
    await type(wait, ".r3");
    await wait(400);
    done(".r3");
    hop();
    tell("Connected. That is the whole setup.");
    await wait(1700);
    scenes[3]();
  });
});

const FILES = ["PDF", "PPTX", "MP4", "ZIP", "DOCX", "PDF"];
const answers = {
  files(wait) {
    tell("Every file, saved in Downloads.");
    const folder = find(".files");
    return FILES.reduce((before, kind, i) => before.then(async () => {
      const file = find(".sheet-model").cloneNode(true);
      file.classList.replace("sheet-model", "flying");
      file.classList.add("spot" + i);
      file.querySelector("text").textContent = kind;
      folder.insertBefore(file, folder.querySelector(".fold-front"));
      const end = file.getBoundingClientRect();
      const from = find(".bot-box").getBoundingClientRect();
      const x = from.left + from.width * 0.85 - end.left;
      const y = from.top + from.height * 0.3 - end.top;
      const turn = `rotate(${[-9, 6, -3, 10, -6, 4][i]}deg)`;
      play("toss");
      move(file, [
        { transform: `translate(${x}px,${y}px) scale(.5) rotate(-30deg)`, easing: "ease-out" },
        { transform: `translate(${x * 0.45}px,${y < -200 ? y * 0.75 : Math.min(y, 0) - 110}px) scale(.95) rotate(-12deg)`, easing: "ease-in" },
        { transform: turn },
      ], { duration: 620 });
      setTimeout(() => { if (file.isConnected) play("land"); }, calm.matches ? 0 : 600);
      await wait(270);
    }), Promise.resolve()).then(() => wait(700));
  },
  async due(wait) {
    tell("It reads your assignments and deadlines.");
    play("paper");
    await wait(400);
    play("thump");
  },
  async sum(wait) {
    tell("It reads the lecture for you.");
    play("paper");
    for (let i = 0; i < 3; i++) { await wait(330); play("tick"); }
  },
};
for (const button of demo.querySelectorAll(".asks button")) {
  button.addEventListener("click", () => {
    play("click");
    point(null);
    on(".result", false);
    demo.querySelectorAll(".flying").forEach((file) => file.remove());
    demo.querySelectorAll(".asks button").forEach((other) => other.setAttribute("aria-pressed", other === button));
    on("." + button.dataset.answer);
    script(async (wait) => {
      await wait(250);
      await answers[button.dataset.answer](wait);
      await wait(200);
      hop();
      play("success");
    });
  });
}

demo.querySelectorAll(".steps-nav button").forEach((button, i) => button.addEventListener("click", () => {
  play("pop");
  scenes[i]();
}));
demo.addEventListener("click", () => { demo.dataset.used = "yes"; });

demo.closest(".how").classList.add("live");
demo.hidden = false;
scenes[0]();
new IntersectionObserver((entries, observer) => {
  if (!entries.some((entry) => entry.isIntersecting)) return;
  observer.disconnect();
  loadSound();
  placeHint();
}, { rootMargin: "200px" }).observe(demo);
