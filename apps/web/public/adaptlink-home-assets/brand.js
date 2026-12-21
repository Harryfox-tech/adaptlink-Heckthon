// The imported desktop uses clickable dock items. Give the same actions to keyboard users.
document.querySelectorAll('.dock-item[role="button"]').forEach(item => {
  item.addEventListener("keydown", event => {
    if (event.key !== "Enter" && event.key !== " ") return;
    event.preventDefault();
    item.click();
  });
});

const themeRoot = document.documentElement;
function markAdaptLinkTheme() {
  document.querySelectorAll(".timeline-stop").forEach(button => {
    button.setAttribute("aria-pressed", String(button.dataset.theme === themeRoot.dataset.theme));
  });
}
new MutationObserver(markAdaptLinkTheme).observe(themeRoot, { attributes: true, attributeFilter: ["data-theme"] });
markAdaptLinkTheme();
