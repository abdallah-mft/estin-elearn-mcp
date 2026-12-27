const byId = (id) => document.getElementById(id);

async function copy(element) {
  try {
    await navigator.clipboard.writeText(element.textContent);
    return true;
  } catch {
    // Older browsers, or permission refused: select the text so Ctrl+C works.
    const range = document.createRange();
    range.selectNodeContents(element);
    getSelection().removeAllRanges();
    getSelection().addRange(range);
    return document.execCommand("copy");
  }
}

for (const button of document.querySelectorAll("[data-copy]")) {
  const label = button.textContent;
  const status = button.closest("section").querySelector(".status");
  let timer;
  button.addEventListener("click", async () => {
    const isMessage = button.dataset.copy.startsWith("prompt");
    const done = await copy(byId(button.dataset.copy));
    clearTimeout(timer);
    button.textContent = done ? "Copied" : "Press Ctrl+C";
    status.textContent = !done ? "The text is selected. Copy it with your keyboard."
      : isMessage ? "Now paste it into your agent." : "Copied. Paste it into your terminal.";
    if (isMessage && done) document.querySelector(".hero").classList.add("copied");
    timer = setTimeout(() => {
      button.textContent = label;
      document.querySelector(".hero").classList.remove("copied");
    }, 3000);
  });
}

const uv = { win: "winget install --id astral-sh.uv -e", unix: "curl -LsSf https://astral.sh/uv/install.sh | sh" };
const os = byId("os");
const agent = byId("agent");
const update = () => {
  byId("c1").textContent = uv[os.value];
  byId("c4").textContent = `estin-elearn setup ${agent.value}`.trim();
};
if (!/Windows|Android|iPhone|iPad/.test(navigator.userAgent)) os.value = "unix";
os.addEventListener("change", update);
agent.addEventListener("change", update);
update();
