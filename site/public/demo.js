// The animated demo: it plays by itself, and the step buttons jump. Nothing here copies, signs in or downloads.
// Uses byId() from copy.js. The numbers are [start, length] of each sound in demo.mp3.
const CLIPS = {"click": [0, 0.13], "pop": [0.3, 0.14], "paper": [0.6, 0.18], "key": [0.9, 0.064], "tick": [1.1, 0.25], "success": [1.5, 0.665], "servo": [2.3, 0.29], "whoosh_s": [2.7, 0.45], "unlock": [3.3, 0.27], "toss": [3.7, 0.33], "land": [4.2, 0.19], "roll": [4.5, 1.03], "thump": [5.7, 0.33]};

// Every pause and movement is divided by this. The matching CSS times are in style.css.
const SPEED = 1.79;

const demo = byId("demo");
const find = (selector) => demo.querySelector(selector);
const stage = find(".stage");
const pointer = find(".hint");
const calm = matchMedia("(prefers-reduced-motion:reduce)");
const stepButtons = [...demo.querySelectorAll(".steps-nav button")];

// Sound is off until asked for: browsers block it before a click anyway.
const soundButton = find(".sound");
let soundOn = false;
let audio, clips;
async function loadSound() {
  audio ??= new AudioContext();
  audio.resume();
  if (clips) return;
  const response = await fetch("demo.mp3");
  clips = await audio.decodeAudioData(await response.arrayBuffer());
}
function play(name, volume = 1) {
  if (!soundOn || !clips) return;
  const source = audio.createBufferSource();
  const gain = audio.createGain();
  source.buffer = clips;
  gain.gain.value = volume * 0.6;
  source.connect(gain).connect(audio.destination);
  source.start(0, ...CLIPS[name]);
}
soundButton.addEventListener("click", () => {
  soundOn = !soundOn;
  soundButton.setAttribute("aria-pressed", soundOn);
  soundButton.querySelector("span").textContent = soundOn ? "Sound on" : "Sound off";
  if (soundOn) loadSound().then(() => play("pop")).catch(() => {});
});

// Time stands still while paused, off screen or in a background tab.
let paused = calm.matches;
let inView = false;
let run = 0;
class Stopped extends Error {}
const pauseButton = find(".pause");
function setPaused(value) {
  paused = value;
  pauseButton.classList.toggle("paused", paused);
  pauseButton.querySelector("span").textContent = paused ? "Play" : "Pause";
}
pauseButton.addEventListener("click", () => setPaused(!paused));
new IntersectionObserver(([entry]) => { inView = entry.isIntersecting; }, { threshold: 0.35 }).observe(stage);

function clock(mine) {
  return async (ms) => {
    let left = ms / SPEED;
    do {
      const start = performance.now();
      await new Promise((resolve) => setTimeout(resolve, Math.min(Math.max(left, 0), 60)));
      if (mine !== run) throw new Stopped();
      if (!paused && inView && !document.hidden) left -= performance.now() - start;
    } while (left > 0);
  };
}

const on = (selector, value = true) => demo.querySelectorAll(selector).forEach((element) => element.classList.toggle("on", value));
const move = (element, frames, options) => (calm.matches ? null : element.animate(frames, { ...options, duration: options.duration / SPEED }));
const tell = (text) => { find(".say").textContent = text; };
const hop = () => move(find(".bot-box"), [{ transform: "none" }, { transform: "translateY(-14%)" }, { transform: "none" }], { duration: 340, easing: "ease-out" });
function robot(away) {
  if (find(".bot-box").classList.contains("away") === away) return;
  find(".bot-box").classList.toggle("away", away);
  move(find(".bot-box"), [{ transform: "scaleX(0)" }, { transform: "scaleX(1)" }], { duration: 240, easing: "ease-out" });
  play("servo");
}
function mark(step) {
  stepButtons.forEach((button, i) => {
    if (i === step) button.setAttribute("aria-current", "step"); else button.removeAttribute("aria-current");
  });
}

// The drawn mouse goes to a button and clicks it.
async function click(wait, selector) {
  const target = find(selector);
  const box = target.getBoundingClientRect();
  const home = stage.getBoundingClientRect();
  pointer.style.transform = `translate(${box.right - home.left - Math.min(44, box.width * 0.2)}px,${box.top - home.top + box.height * 0.55}px)`;
  pointer.classList.add("on");
  await wait(750);
  target.classList.add("hot");
  await wait(220);
  const tap = [{ scale: 1 }, { scale: 0.86 }, { scale: 1 }];
  move(pointer.firstElementChild, tap, { duration: 180 });
  move(target, [{ scale: 1 }, { scale: 0.97 }, { scale: 1 }], { duration: 180 });
  play("click");
  await wait(200);
  target.classList.remove("hot");
}

async function type(wait, selector) {
  const code = find(selector + " code");
  const text = code.dataset.text ??= code.textContent;
  code.textContent = "";
  on(selector);
  for (let i = 1; i <= text.length; i++) {
    code.textContent = text.slice(0, i);
    if (i % 3 === 1) play("key", 0.8);
    await wait(17);
  }
}
function typed(selector) {
  const code = find(selector + " code");
  if (code.dataset.text) code.textContent = code.dataset.text;
  on(selector);
}
const done = (selector) => { on(selector + " .ok"); play("tick"); };

function clear(step, tone) {
  on(".pane,.menu,.row,.ok,.view,.pasted,.result,.asks span", false);
  demo.querySelectorAll(".flying").forEach((file) => file.remove());
  demo.querySelectorAll(".hot").forEach((element) => element.classList.remove("hot"));
  pointer.classList.remove("on");
  stage.dataset.tone = tone;
  mark(step);
  robot(false);
}

const FILES = ["PDF", "PPTX", "MP4", "ZIP", "DOCX", "PDF"];
async function throwFiles(wait) {
  const folder = find(".files");
  for (const [i, kind] of FILES.entries()) {
    const file = find(".sheet-model").cloneNode(true);
    file.classList.replace("sheet-model", "flying");
    file.classList.add("spot" + i);
    file.querySelector("text").textContent = kind;
    folder.insertBefore(file, folder.querySelector(".fold-front"));
    const end = file.getBoundingClientRect();
    const from = find(".bot-box").getBoundingClientRect();
    const x = from.left + from.width * 0.85 - end.left;
    const y = from.top + from.height * 0.3 - end.top;
    play("toss");
    move(file, [
      { transform: `translate(${x}px,${y}px) scale(.5) rotate(-30deg)`, easing: "ease-out" },
      { transform: `translate(${x * 0.45}px,${y < -200 ? y * 0.75 : Math.min(y, 0) - 110}px) scale(.95) rotate(-12deg)`, easing: "ease-in" },
      { transform: getComputedStyle(file).transform },
    ], { duration: 620 });
    setTimeout(() => { if (file.isConnected) play("land"); }, 600 / SPEED);
    await wait(300);
  }
  await wait(600);
}

const scenes = [
  async function copyIt(wait) {
    clear(0, "cream");
    on(".p-copy");
    find(".do-copy").textContent = "Copy the message";
    find(".do-copy").classList.remove("copied");
    tell("Copy one message.");
    await wait(900);
    await click(wait, ".do-copy");
    find(".do-copy").textContent = "Copied";
    find(".do-copy").classList.add("copied");
    play("success");
    hop();
    await wait(1100);
  },
  async function pasteIt(wait) {
    clear(1, "ink");
    on(".p-agent");
    tell("Paste it into your agent.");
    await wait(700);
    on(".menu");
    play("pop");
    await wait(250);
    await click(wait, ".do-paste");
    on(".menu", false);
    on(".pasted");
    play("paper");
    pointer.classList.remove("on");
    tell("Your agent installs the tool.");
    await wait(500);
    await type(wait, ".r1");
    await wait(550);
    done(".r1");
    await wait(1100);
  },
  async function signIn(wait) {
    clear(2, "ink");
    on(".p-agent,.pasted");
    typed(".r1");
    on(".r1 .ok");
    tell("Your browser opens. Pick your school account.");
    await type(wait, ".r2");
    await wait(350);
    on(".p-web,.v-account");
    play("whoosh_s");
    robot(true);
    await wait(900);
    await click(wait, ".do-account");
    on(".v-account", false);
    on(".v-open");
    play("pop");
    tell("Let it open ESTIN Elearn.");
    await wait(600);
    await click(wait, ".do-open");
    pointer.classList.remove("on");
    on(".v-open", false);
    on(".v-done");
    play("unlock");
    tell("Signed in. The agent never sees your password.");
    await wait(150);
    play("success");
    await wait(1500);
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
  },
  async function ask(wait) {
    clear(3, "orange");
    on(".p-ask");
    tell("Now just ask.");
    await wait(700);
    const answers = [
      ["files", "Every file, saved in Downloads.", throwFiles],
      ["due", "It reads your assignments and deadlines.", async () => { play("paper"); await wait(400); play("thump"); }],
      ["sum", "It reads the lecture for you.", async () => { play("paper"); for (let i = 0; i < 3; i++) { await wait(330); play("tick"); } }],
    ];
    for (const [name, text, show] of answers) {
      await click(wait, `[data-answer=${name}]`);
      on(".result,.asks span", false);
      on(`.${name},[data-answer=${name}]`);
      tell(text);
      await show(wait);
      hop();
      play("success");
      await wait(1900);
    }
  },
];

async function start(step) {
  const wait = clock(++run);
  try {
    for (let i = step; ; i = (i + 1) % scenes.length) await scenes[i](wait);
  } catch (error) {
    if (!(error instanceof Stopped)) throw error;
  }
}
stepButtons.forEach((button, i) => button.addEventListener("click", () => {
  setPaused(false);
  play("pop");
  start(i);
}));

demo.closest(".how").classList.add("live");
demo.hidden = false;
setPaused(paused);
start(0);
