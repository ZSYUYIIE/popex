/* Recording review is bound to a successfully displayed score, never selectors. */
(() => {
  "use strict";
  // What can be heard of one part. The recording can be taken apart only when it is separated into stems.
  const OF_A_PART = [
    {value: "only:recording", sound: "recording", hear: "only", stem: true, label: name => `Only ${name}: recording`, said: name => `only the ${name} in the recording`},
    {value: "without:recording", sound: "recording", hear: "without", stem: true, label: name => `Without ${name}: recording`, said: name => `the recording without the ${name}`},
    {value: "only:written", sound: "written", hear: "only", label: name => `Only ${name}: written notes`, said: name => `only the written notes of the ${name}`},
    {value: "without:written", sound: "written", hear: "without", label: name => `Without ${name}: written notes`, said: name => `the written notes without the ${name}`},
    {value: "only:together", sound: "together", hear: "only", label: name => `Both, only ${name} notes right`, said: name => `the recording on the left and the written notes of the ${name} on the right`},
  ];
  const WHOLE = {recording: "the recording", written: "the written notes", together: "the recording on the left and the written notes on the right", count: "the recording with a count, higher on beat 1"};
  // "Bass line (draft)" is heard as "bass line", and "Bass with TAB" as "bass".
  function partName(name) {
    const plain = String(name).replace(/ \([^)]*\)$/, "").replace(/ (with TAB|reduction)$/, "");
    return plain.charAt(0).toLowerCase() + plain.slice(1);
  }
  function snapshot(value) {
    if (!value || !/^[a-f0-9]{32}$/.test(value.jobId)) return null;
    const prefix = `/api/jobs/${value.jobId}/files/`;
    const file = typeof value.sourceUrl === "string" && value.sourceUrl.startsWith(prefix) ? value.sourceUrl.slice(prefix.length) : "";
    if (!/^[A-Za-z0-9_-][A-Za-z0-9_.-]*\.wav$/.test(file)) return null;
    const start = value.start, end = value.end;
    // The written notes of the same score, if the page offers them.
    const written = typeof value.writtenUrl === "string" && value.writtenUrl.startsWith(`/api/jobs/${value.jobId}/score/saved/audio?view=`)
      && /^view=(corrected|original)&v=[A-Za-z0-9.%+-]{1,80}$/.test(value.writtenUrl.split("?")[1]) ? value.writtenUrl : "";
    if (!Number.isInteger(start) || !Number.isInteger(end) || start < 1 || end < start || end - start >= 400) return null;
    if (!Array.isArray(value.measures) || value.measures.length > 20000) return null;
    const measures = value.measures.filter(item => Number.isInteger(item?.measureIndex) && item.measureIndex >= start - 1 && item.measureIndex < end);
    if (measures.length !== end - start + 1) return null;
    let previousEnd = -Infinity;
    const copy = [];
    for (let i = 0; i < measures.length; i++) {
      const item = measures[i], a = item.startSeconds, b = item.endSeconds;
      if (item.measureIndex !== start - 1 + i || !Number.isFinite(a) || !Number.isFinite(b)
          || a < -1e6 || b > 1e6 || b <= Math.max(0, a) || a < previousEnd - 1e-6) return null;
      copy.push({measureIndex: item.measureIndex, startSeconds: Math.max(0, a), endSeconds: b});
      previousEnd = b;
    }
    // The one part that is shown, when the score has others beside it.
    const one = written && typeof value.part?.id === "string" && /^[A-Za-z0-9_-]{1,64}$/.test(value.part.id)
      ? {id: value.part.id, name: partName(value.part.name || value.part.id), stem: value.part.stem === true} : null;
    // How often a bar is counted: 4 in 4/4, 2 in 6/8.
    const pulses = Number.isInteger(value.pulses) && value.pulses >= 1 && value.pulses <= 12 ? value.pulses : 4;
    return {pulses, sourceUrl: value.sourceUrl, writtenUrl: written, part: one, start, end, measures: copy};
  }
  function barAt(measures, seconds) {
    // A player set to the start of a bar can say a hair less.
    return measures.find(item => seconds >= item.startSeconds - 0.001 && seconds < item.endSeconds) || null;
  }
  // The count of one bar, or two bars that have only two beats, as fast as the bars that follow.
  function countBefore(measures, pulses, rate = 1) {
    const lengths = measures.slice(0, 8).map(item => item.endSeconds - item.startSeconds).sort((a, b) => a - b);
    const beats = pulses < 3 ? 2 * pulses : pulses;
    return {beats, pulses, seconds: lengths[lengths.length >> 1] / pulses / (rate || 1)};
  }
  const COUNT_KEY = "popex-notation-count-in";
  const FASTER_PERCENT = 5;  // small enough for the fingers to follow
  class Review {
    constructor(get = id => document.getElementById(id)) {
      this.get = get;
      this.audio = get("notation-audio");
      this.range = null;
      this.score = null;
      this.epoch = 0;
      this.intent = false;
      this.timer = null;
      this.lastCue = "";
      this.played = false;
      this.counting = null;
      // Told which bar is meant: the one that plays or stands paused, or the one chosen since.
      this.onPlace = null;
      this.chosen = false;
      get("notation-audio-bar").addEventListener("change", () => { this.chosen = true; this.updateCue(); });
      const counts = get("notation-count-in");
      try { counts.checked = globalThis.localStorage?.getItem(COUNT_KEY) === "on"; } catch (_) {}
      counts.addEventListener("change", () => { try { globalThis.localStorage?.setItem(COUNT_KEY, counts.checked ? "on" : "off"); } catch (_) {} });
      get("notation-play-range").addEventListener("click", () => this.playRange());
      get("notation-play-bar").addEventListener("click", () => this.playRange(Number(get("notation-audio-bar").value)));
      get("notation-play-from").addEventListener("click", () => this.playRange(Number(get("notation-audio-bar").value), true));
      get("notation-audio-stop").addEventListener("click", () => this.stop());
      get("notation-sound").addEventListener("change", () => this.changeSound());
      // The default rate holds when another sound is loaded, which would reset the rate.
      get("notation-speed").addEventListener("change", () => {
        this.audio.defaultPlaybackRate = this.audio.playbackRate = Number(get("notation-speed").value) || 1;
      });
      // Only what repeats can get faster each time, so the choice is not seen before.
      const faster = () => { get("notation-faster-choice").hidden = !get("notation-audio-repeat").checked; };
      faster();
      get("notation-audio-repeat").addEventListener("change", () => {
        if (this.range) this.range.loop = get("notation-audio-repeat").checked;
        faster();
      });
      for (const event of ["timeupdate", "seeked", "loadedmetadata", "durationchange", "ratechange"]) this.audio.addEventListener(event, () => this.tick());
      this.audio.addEventListener("play", () => { this.endCount(false); this.intent = true; this.played = true; this.tick(); });
      this.audio.addEventListener("playing", () => this.tick());
      this.audio.addEventListener("waiting", () => this.clearTimer());
      this.audio.addEventListener("pause", () => { this.intent = false; this.clearTimer(); this.updateCue(); });
      this.audio.addEventListener("ended", () => this.finish());
      this.audio.addEventListener("error", () => {
        this.stop(false);
        this.message(this.sound() === "recording" ? "The recording could not be played. Check it from recordings, or show the bars again to retry. Notation and downloads are unchanged."
          : "This sound could not be played. Choose Recording, or show the bars again to retry. Notation and downloads are unchanged.");
      });
    }
    sound() {
      const chosen = this.get("notation-sound").value;
      return this.score?.writtenUrl && (["written", "together", "count"].includes(chosen) || this.ofPart().some(item => item.value === chosen)) ? chosen : "recording";
    }
    ofPart() { return this.score?.part ? OF_A_PART.filter(item => !item.stem || this.score.part.stem) : []; }
    // One part on the page can also be heard alone, or left out to play it.
    offerSounds() {
      const select = this.get("notation-sound"), before = select.value;
      select.querySelector?.("optgroup")?.remove();
      const items = this.ofPart();
      if (items.length) {
        const group = document.createElement("optgroup");
        group.label = this.score.part.name.replace(/^./, first => first.toUpperCase());
        for (const item of items) group.append(new Option(item.label(this.score.part.name), item.value));
        select.append(group);
      }
      const [hear, whole] = before.split(":");
      const kept = !whole || items.some(item => item.value === before);
      // Without the part, or without its stem, the nearest sound that is left.
      select.value = kept ? before : items.some(item => item.value === `${hear}:written`) ? `${hear}:written` : whole;
    }
    url(sound) {
      if (sound === "recording") return this.score.sourceUrl;
      const item = OF_A_PART.find(one => one.value === sound);
      return `${this.score.writtenUrl}&sound=${item ? `${item.sound}&part=${this.score.part.id}&hear=${item.hear}` : sound}`;
    }
    load() {
      // Reload even the same URL: a failed audio request must remain retryable.
      this.audio.src = this.url(this.sound());
      this.audio.load();
    }
    // Every sound runs in the recording's time, so another one goes on from the same moment.
    async changeSound() {
      if (!this.score) return;
      const time = this.audio.currentTime, playing = this.intent && !this.audio.paused, range = this.range;
      this.stop(false);
      this.load();
      this.audio.currentTime = time;
      const sound = this.sound(), item = OF_A_PART.find(one => one.value === sound);
      this.message(`Now hearing ${item ? item.said(this.score.part.name) : WHOLE[sound]}.`, true);
      if (!playing) { this.updateCue(); return; }
      const token = this.epoch;
      this.range = range;
      try { await this.audio.play(); if (token === this.epoch) this.tick(); else if (!this.intent) this.audio.pause(); }
      catch (_) { if (token === this.epoch) { this.stop(false); this.message("Playback could not start. Use the Play control or try again."); } }
    }
    // Trouble is shown; what the controls already say is only announced.
    message(value, quiet = false) {
      const line = this.get("notation-audio-status");
      line.textContent = value;
      if (line.dataset) line.dataset.quiet = String(quiet);
    }
    // Clicks before the music starts, higher on beat 1. False when it was stopped meanwhile.
    async countIn(measures) {
      const Context = globalThis.AudioContext || globalThis.webkitAudioContext;
      if (!Context) return true;
      const {beats, pulses, seconds} = countBefore(measures, this.score.pulses, Number(this.get("notation-speed").value));
      const token = this.epoch;
      try {
        this.context ??= new Context();
        await this.context.resume();
      } catch (_) { return true; }
      if (token !== this.epoch) return false;
      const context = this.context, first = context.currentTime + 0.1, sounds = [];
      for (let beat = 0; beat < beats; beat++) {
        const tone = context.createOscillator(), loud = context.createGain(), at = first + beat * seconds, high = beat % pulses === 0;
        tone.frequency.value = high ? 2100 : 1400;
        loud.gain.setValueAtTime(high ? 0.5 : 0.3, at);
        loud.gain.exponentialRampToValueAtTime(0.001, at + 0.06);
        tone.connect(loud).connect(context.destination);
        tone.start(at);
        tone.stop(at + 0.07);
        sounds.push(tone);
      }
      return new Promise(resolve => {
        this.counting = {beat: 1, sounds, resolve, timer: null};
        const next = beat => {
          if (beat >= beats) { this.endCount(true); return; }
          this.counting.beat = beat % pulses + 1;
          this.updateCue();
          this.counting.timer = setTimeout(() => next(beat + 1), Math.max(0, (first + (beat + 1) * seconds - context.currentTime) * 1000));
        };
        next(0);
      });
    }
    endCount(whole) {
      const count = this.counting;
      if (!count) return;
      this.counting = null;
      clearTimeout(count.timer);
      if (!whole) for (const tone of count.sounds) { try { tone.stop(); } catch (_) {} }
      count.resolve(whole);
    }
    clearTimer() { if (this.timer !== null) clearTimeout(this.timer); this.timer = null; }
    stop(announce = true) {
      // Stopped by hand: the bar stands ready in the player, so "From here" goes on.
      const bar = announce && this.score && this.played ? barAt(this.score.measures, this.audio.currentTime) : null;
      if (bar) this.get("notation-audio-bar").value = String(bar.measureIndex + 1);
      this.epoch++;
      this.intent = false;
      this.range = null;
      this.endCount(false);
      this.clearTimer();
      this.audio.pause();
      this.updateCue();
      if (announce) this.message("Recording paused.", true);
    }
    // The same bars laid out anew: what plays goes on, marked in the new drawing.
    redrawn(onBar) {
      this.onBar = onBar;
      this.lastCue = "";
      this.updateCue();
    }
    setScore(value, onBar = () => {}) {
      this.stop(false);
      if (this.onBar) this.onBar(null, false);
      this.onBar = onBar;
      this.score = snapshot(value);
      this.get("notation-audio-controls").disabled = !this.score;
      const select = this.get("notation-audio-bar");
      select.replaceChildren();
      this.lastCue = "";
      this.played = false;
      if (!this.score) {
        this.audio.removeAttribute("src");
        this.audio.load();
        this.audio.hidden = true;
        this.message("The recording cannot be played with this score. The notation and the downloads work.");
        this.updateCue();
        return;
      }
      this.get("notation-sound").disabled = !this.score.writtenUrl;
      this.offerSounds();
      this.load();
      this.audio.hidden = false;
      for (const item of this.score.measures) select.add(new Option(`Bar ${item.measureIndex + 1}`, String(item.measureIndex + 1)));
      select.value = String(this.score.start);
      this.message(`Ready to play bars ${this.score.start} to ${this.score.end}.`, true);
      this.updateCue();
    }
    // All the shown bars, one bar, or, with `onward`, the shown bars from that one on.
    async playRange(bar = null, onward = false, again = false) {
      if (!this.score) return;
      const whole = bar === null || onward;
      const selected = bar === null ? this.score.measures : this.score.measures.filter(item => onward ? item.measureIndex + 1 >= bar : item.measureIndex + 1 === bar);
      if (!selected.length) { this.message("Choose a bar within the displayed notation."); return; }
      this.stop(false);
      const start = selected[0].startSeconds, end = selected[selected.length - 1].endSeconds;
      if (Number.isFinite(this.audio.duration) && start >= this.audio.duration) {
        this.message("That bar starts after the recording ends. Check the tempo and bar lines on the page of the recording.");
        return;
      }
      const token = this.epoch;
      this.range = {start, end, whole, bar, loop: this.get("notation-audio-repeat").checked};
      this.intent = true;
      try {
        this.audio.currentTime = start;
        if (!again && this.get("notation-count-in").checked && !await this.countIn(selected)) return;
        await this.audio.play();
        if (token !== this.epoch) { if (!this.intent) this.audio.pause(); return; }
        if (this.audio.paused) { this.intent = false; this.updateCue(); return; }
        this.message(bar === null ? "Playing the shown bars." : onward ? `Playing from bar ${bar}.` : this.range.loop ? `Repeating bar ${bar}.` : `Playing bar ${bar}. Playback stops at its end.`, true);
        this.tick();
      } catch (_) {
        if (token !== this.epoch) return;
        this.stop(false);
        this.message("Playback could not start. Use the recording’s Play control or try again. Notation and downloads are unchanged.");
      }
    }
    // A bar clicked in the music: the song goes on from there.
    playFrom(bar) {
      if (!this.score?.measures.some(item => item.measureIndex + 1 === bar)) return;
      this.get("notation-audio-bar").value = String(bar);
      this.playRange(bar, true);
    }
    // For the next time round, from the speed that is shown.
    speedUp() {
      const choice = this.get("notation-speed"), speed = Number(choice.value) || 1;
      if (!this.get("notation-faster").checked || speed >= 1) return;
      choice.value = String(Math.min(100, Math.round(speed * 100) + FASTER_PERCENT) / 100);
      this.audio.defaultPlaybackRate = this.audio.playbackRate = Number(choice.value);
    }
    finish() {
      if (!this.range) { this.updateCue(); return; }
      const {whole, bar, loop} = this.range;
      this.stop(false);
      // The bars, or the one bar, go round without a gap: only the first time is counted in.
      if (loop) { this.speedUp(); this.playRange(whole ? null : bar, false, true); }
      else this.message("Playback finished.", true);
    }
    updateCue() {
      const item = this.score ? barAt(this.score.measures, this.audio.currentTime) : null;
      // While it is counted in, the bar that comes is marked already.
      const playing = Boolean(this.counting) || !this.audio.paused && !this.audio.ended;
      const cue = this.counting ? `Counting in: ${this.counting.beat}` : !this.played && !playing ? `Starts at bar ${this.score?.start}` : item ? `${playing ? "Playing" : "Paused at"} bar ${item.measureIndex + 1}` : "Playback is outside the bars shown, or in a timing gap.";
      this.get("notation-audio-position").textContent = this.score ? cue : "No bar selected.";
      // The link beside it names the same bar, so a narrow player shows only the link then.
      const named = Boolean(this.score) && !this.counting && (Boolean(item) || !this.played && !playing);
      if (this.get("notation-audio-position").dataset) this.get("notation-audio-position").dataset.named = String(named);
      const key = `${item?.measureIndex ?? "none"}:${playing}`;
      if (key !== this.lastCue) {
        this.lastCue = key;
        if (this.onBar) this.onBar(item?.measureIndex ?? null, playing);
      }
      if (playing) this.chosen = false;
      if (this.score) this.onPlace?.(item && (playing || this.played) && !this.chosen ? item.measureIndex + 1 : Number(this.get("notation-audio-bar").value) || this.score.start);
    }
    tick() {
      this.clearTimer();
      if (this.range && this.intent && !this.audio.paused) {
        const end = Number.isFinite(this.audio.duration) ? Math.min(this.range.end, this.audio.duration) : this.range.end;
        if (this.audio.currentTime >= end) { this.finish(); return; }
        const delay = Math.min(1000, Math.max(10, (end - this.audio.currentTime) * 1000 / Math.max(0.1, this.audio.playbackRate || 1)));
        this.timer = setTimeout(() => this.tick(), delay);
      }
      this.updateCue();
    }
  }
  // Cursor failure is cosmetic; it must never interrupt the recording or SVG.
  // `shown` is told where the shaded bar stands on the page.
  function measureCue(renderer, offset = 0, shown = () => {}) {
    let previous = null;
    return (index, playing) => {
      const cursor = renderer?.cursor;
      if (!cursor) return;
      try {
        if (index === null || !playing) { cursor.hide(); previous = null; return; }
        index -= offset;
        // A long rest stands for all its bars.
        index -= Math.max(0, (renderer.Sheet?.SourceMeasures?.[index]?.multipleRestMeasureNumber || 1) - 1);
        if (index === previous) return;
        cursor.hide();
        if (cursor.Iterator.CurrentMeasureIndex > index) cursor.reset();
        let steps = 0;
        while (!cursor.Iterator.EndReached && cursor.Iterator.CurrentMeasureIndex < index && steps++ < 40000) cursor.next();
        if (cursor.Iterator.CurrentMeasureIndex === index && !cursor.Iterator.EndReached) { cursor.show(); shown(cursor.cursorElement); }
        previous = index;
      } catch (_) { try { cursor.hide(); } catch (_) {} }
    };
  }
  // Where each bar stands in the drawing, in its own pixels: one box per bar, as tall as its line of music.
  function barBoxes(renderer, first = 1) {
    try {
      const unit = 10 * renderer.zoom, boxes = [];
      (renderer.GraphicSheet?.MeasureList || []).forEach((staves, index) => {
        const drawn = (staves || []).filter(measure => measure?.ParentMusicSystem);
        if (!drawn.length) return;
        const system = drawn[0].ParentMusicSystem.PositionAndShape, place = drawn[0].PositionAndShape;
        const left = place.AbsolutePosition.x * unit, top = (system.AbsolutePosition.y + system.BorderTop) * unit;
        const box = {bar: first + index, left, right: left + place.Size.width * unit, top, bottom: (system.AbsolutePosition.y + system.BorderBottom) * unit};
        if (Object.values(box).every(Number.isFinite) && box.right > box.left && box.bottom > box.top) boxes.push(box);
      });
      return boxes;
    } catch (_) { return []; }
  }
  function boxAt(boxes, x, y) {
    return boxes.find(box => x >= box.left && x < box.right && y >= box.top && y < box.bottom) || null;
  }
  globalThis.PopexNotationAudio = {Review, snapshot, countBefore, partName, barAt, measureCue, barBoxes, boxAt};
})();
