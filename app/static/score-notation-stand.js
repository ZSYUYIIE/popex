/* The music stand: only the notation and its player, with page turns that never cut a line of music. */
(() => {
  "use strict";
  const MARGIN = 12;
  // Bars on one line of music share their top and bottom.
  function musicLines(boxes) {
    const lines = [];
    for (const {top, bottom} of boxes) if (!lines.length || top >= lines[lines.length - 1].bottom - 1) lines.push({top, bottom});
    return lines;
  }
  // How far to scroll for the next or the previous page: `lines` as they stand in the window, `height` what
  // the player leaves of it. Null at either end.
  function pageTurn(lines, height, forward) {
    const room = height - 2 * MARGIN;
    if (!lines.length || room <= 0) return null;
    if (forward) {
      const next = lines.find(line => line.bottom > height && line.top > MARGIN + 4);
      const long = lines.find(line => line.top <= MARGIN + 4 && line.bottom > height);
      if (long) return Math.min(room * .8, long.bottom - height + MARGIN);
      return next ? next.top - MARGIN : null;
    }
    const before = lines.filter(line => line.top < MARGIN - 4);
    if (!before.length) return null;
    const last = before[before.length - 1];
    // A line taller than the window: first its end, then upwards.
    if (last.bottom - last.top > room) {
      const end = last.bottom - height + MARGIN;
      return Math.max(last.top - MARGIN, end < -1 ? end : -room * .8);
    }
    return before.find(line => last.bottom - line.top <= room).top - MARGIN;
  }
  class Stand {
    // `lines` and `height` tell where the music is now, `changed` lays it out for its new width, `turned` hears of a page
    // turn, and `dark` whether the screen may go dark while someone plays.
    constructor({page, open, close, back, next, lines, height, changed, turned, dark}) {
      Object.assign(this, {page, open, close, lines, height, changed, turned, dark, on: false, full: false, lock: null});
      back?.addEventListener("click", () => this.turn(false));
      next?.addEventListener("click", () => this.turn(true));
      open.addEventListener("click", () => this.enter());
      close.addEventListener("click", () => this.leave());
      page.addEventListener("keydown", event => this.key(event));
      page.addEventListener("fullscreenchange", () => {
        if (page.fullscreenElement) this.full = true;
        else if (this.full) { this.full = false; this.leave(); }
      });
      // A browser lets go of the screen when its window is hidden.
      page.addEventListener("visibilitychange", () => { if (this.on && page.visibilityState === "visible") this.stayAwake(); });
    }
    enter() {
      if (this.on) return;
      this.show(true);
      // Without permission for the whole screen the window itself is the stand.
      try { this.page.documentElement.requestFullscreen?.()?.catch?.(() => {}); } catch (_) {}
      this.stayAwake();
      this.close.focus({preventScroll: true});
    }
    leave() {
      if (!this.on) return;
      this.show(false);
      this.dark?.(false);
      if (this.page.fullscreenElement) { this.full = false; try { this.page.exitFullscreen()?.catch?.(() => {}); } catch (_) {} }
      this.lock?.release?.().catch?.(() => {});
      this.lock = null;
      this.open.focus({preventScroll: true});
    }
    show(on) {
      this.on = on;
      this.changed(() => { this.page.body.classList.toggle("on-the-stand", on); this.close.hidden = !on; });
    }
    async stayAwake() {
      try {
        const lock = await globalThis.navigator?.wakeLock?.request("screen");
        if (this.on) { this.lock = lock || null; this.dark?.(!lock); } else lock?.release();
      } catch (_) { if (this.on) this.dark?.(true); }
    }
    key(event) {
      if (!this.on || event.ctrlKey || event.altKey || event.metaKey || /^(INPUT|SELECT|AUDIO)$/.test(event.target?.tagName || "")) return;
      if (event.key === "Escape") { this.leave(); return; }
      const forward = event.key === "ArrowRight" || event.key === "PageDown", back = event.key === "ArrowLeft" || event.key === "PageUp";
      if (!forward && !back) return;
      event.preventDefault();
      this.turn(forward);
    }
    turn(forward) {
      const distance = pageTurn(this.lines(), this.height(), forward);
      if (distance === null) return;
      this.turned();
      globalThis.scrollBy({top: distance, behavior: "instant"});
    }
  }
  globalThis.PopexNotationStand = {Stand, musicLines, pageTurn};
})();
