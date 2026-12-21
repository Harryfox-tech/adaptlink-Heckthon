(() => {
  const movie = document.getElementById("reelPlayer");
  const asciiMovie = document.getElementById("asciiVideoSrc");
  const button = document.getElementById("reelPlayBtn");
  const cover = document.getElementById("reelCover");
  const bar = document.getElementById("reelProgress");
  const fill = document.getElementById("reelProgressFill");
  const time = document.getElementById("reelTime");
  const reelWindow = document.getElementById("win-showreel");
  const dock = document.getElementById("dock");
  const desktop = window.matchMedia("(min-width: 769px)");
  const isTerminalTheme = () => document.documentElement.dataset.theme === "1992";
  const format = seconds => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;

  function fitReel() {
    const container = reelWindow.offsetParent;
    if (!desktop.matches || !container || !reelWindow.offsetHeight) return;
    const dockTop = dock.getBoundingClientRect().top - container.getBoundingClientRect().top;
    const maxLeft = container.clientWidth - reelWindow.offsetWidth - 12;
    const maxTop = dockTop - reelWindow.offsetHeight - 12;
    const left = Math.max(12, Math.min(maxLeft, reelWindow.offsetLeft));
    const top = Math.max(12, Math.min(maxTop, reelWindow.offsetTop));
    if (left !== reelWindow.offsetLeft) reelWindow.style.left = `${left}px`;
    if (top !== reelWindow.offsetTop) reelWindow.style.top = `${top}px`;
  }

  new ResizeObserver(fitReel).observe(reelWindow);
  window.addEventListener("resize", fitReel);

  function update() {
    if (isTerminalTheme()) return;
    const duration = Number.isFinite(movie.duration) ? movie.duration : 0;
    fill.style.width = `${duration ? movie.currentTime / duration * 100 : 0}%`;
    time.textContent = `${format(movie.currentTime)} / ${format(duration)}`;
    bar.setAttribute("aria-valuemax", String(Math.ceil(duration)));
    bar.setAttribute("aria-valuenow", String(Math.floor(movie.currentTime)));
  }

  function showPlaybackState() {
    if (isTerminalTheme()) return;
    const playing = !movie.paused;
    button.textContent = playing ? "❚❚" : "▶︎";
    button.setAttribute("aria-label", playing ? "暂停影片" : "播放影片");
    button.classList.toggle("playing", playing);
    window.vhsSetPlaying?.(playing);
    if (playing) cover.classList.add("hidden");
  }

  function toggle() {
    if (isTerminalTheme()) return;
    if (movie.paused) {
      if (movie.ended) movie.currentTime = 0;
      movie.play().catch(() => { time.textContent = "影片暂时无法播放"; });
    } else movie.pause();
  }

  window.resetAdaptLinkReel = function resetReel() {
    movie.pause();
    asciiMovie.pause();
    movie.currentTime = 0;
    asciiMovie.currentTime = 0;
    document.getElementById("asciiVideo").textContent = "";
    button.classList.remove("playing");
    button.textContent = "▶︎";
    button.setAttribute("aria-label", "播放影片");
    fill.style.width = "0%";
    time.textContent = `0:00 / ${format(Number.isFinite(movie.duration) ? movie.duration : 0)}`;
    cover.classList.remove("hidden");
  };

  for (const event of ["timeupdate", "durationchange", "loadedmetadata", "seeked"]) movie.addEventListener(event, update);
  for (const event of ["play", "pause"]) movie.addEventListener(event, showPlaybackState);
  movie.addEventListener("ended", () => {
    showPlaybackState();
    cover.classList.remove("hidden");
  });
  for (const trigger of [button, cover, document.getElementById("reelOverlay")]) trigger.addEventListener("click", toggle);
  bar.addEventListener("click", event => {
    if (isTerminalTheme() || !Number.isFinite(movie.duration)) return;
    const bounds = bar.getBoundingClientRect();
    movie.currentTime = Math.min(1, Math.max(0, (event.clientX - bounds.left) / bounds.width)) * movie.duration;
    update();
  });
  bar.addEventListener("keydown", event => {
    const amount = { ArrowLeft: -5, ArrowRight: 5 }[event.key];
    if (!amount) return;
    const subject = isTerminalTheme() ? asciiMovie : movie;
    if (!Number.isFinite(subject.duration)) return;
    event.preventDefault();
    subject.currentTime = Math.max(0, Math.min(subject.duration, subject.currentTime + amount));
    update();
  });
  let terminalTheme = isTerminalTheme();
  new MutationObserver(() => {
    if (terminalTheme !== isTerminalTheme()) {
      terminalTheme = isTerminalTheme();
      window.resetAdaptLinkReel();
    }
    showPlaybackState();
    update();
  }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
})();
