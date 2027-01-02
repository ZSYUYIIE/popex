/* Show PopEx's own saved MusicXML, drawn locally and without changing it. */
(() => {
  "use strict";
  const page = document;
  const $ = id => page.getElementById(id);
  const form = $("notation-controls"), view = $("notation-view"), part = $("notation-part");
  const from = $("notation-from"), through = $("notation-through"), zoom = $("notation-zoom");
  const renderButton = $("notation-render"), retry = $("notation-retry"), paper = $("notation-paper");
  const printButton = $("notation-print"), printParts = $("notation-print-parts"), paperSize = $("notation-paper-size"), printPages = $("notation-print-pages");
  const match = /^\/jobs\/([a-f0-9]{32})\/notation$/.exec(location.pathname);
  let details = null, recording = null, busy = false, initialized = false, restoreFocus = null, printable = null, songBy = "";
  // Within margins of 10 mm, a little lower than the paper so that no page runs over. In millimetres.
  // WebKit scales a sheet to the width between the margins. Before Safari 18.2 those are the printer's own, which leave about
  // 197 x 276 mm of A4 and 203 x 259 mm of Letter: there a page has to be lower, or each one runs over onto an empty page.
  const PRINT_PAPER = /^Apple/.test(navigator.vendor || "")
    ? {a4: {width: 190, height: 264}, letter: {width: 196, height: 247}}
    : {a4: {width: 190, height: 274}, letter: {width: 196, height: 256}};
  const PRINT_FOOT = 6;
  const PRINT_ZOOMS = [0.6, 0.56, 0.52, 0.48];
  // A song of thirteen minutes at 120 beats a minute. The sound has the same limit (score-notation-audio.js).
  const MOST_BARS = 400;
  // Tempo-mark shift in the renderer's units (its default is -6) that clears a section mark at bar 1.
  const TEMPO_BESIDE_SECTION_SHIFT = 3;
  // Letter paper where it is the usual size; A4 elsewhere.
  if (/^(en-US|en-CA|es-MX|fr-CA|en-PH)$/i.test(navigator.language || "")) paperSize.value = "letter";
  const audioReview = globalThis.PopexNotationAudio ? new globalThis.PopexNotationAudio.Review() : null;
  // What sounds wrong is corrected in the review of this recording, which opens at the bar that is meant.
  const correctBar = $("notation-correct-bar");
  let meantBar = 0;
  function pointCorrections(bar) {
    if (bar === meantBar) return;
    meantBar = bar;
    for (const link of Array.from(page.querySelectorAll?.("[data-correct]") || [])) link.href = `/jobs/${match[1]}#correct-${match[1]}-${bar}`;
    correctBar.textContent = `Correct bar ${bar}`;
    correctBar.hidden = false;
  }
  if (audioReview) audioReview.onPlace = pointCorrections;
  // On a phone the music comes first: more bars on a line, the choices folded into one line, and fewer words above it.
  const phone = globalThis.matchMedia?.("(max-width: 760px)").matches === true;
  if (phone) zoom.value = "0.7";
  // A full score has many staves on a line, so it starts small, as in print; one part is read from further away.
  // A size that a musician chooses stays on this device, for parts and for full scores each.
  const sizeKey = () => part.value ? "popex-notation-size" : "popex-notation-size-full";
  function fitSize() {
    const usual = phone || !part.value && details?.exportParts?.length > 1 ? "0.7" : "1";
    let chosen = null;
    try { chosen = globalThis.localStorage?.getItem(sizeKey()); } catch (_) {}
    zoom.value = chosen || usual;
    if (!(Number(zoom.value) > 0)) zoom.value = usual;
  }
  // A tablet folds the choices as well. Turned, it may be wide enough to show them all, where nothing would unfold them.
  const narrow = globalThis.matchMedia?.("(max-width: 1179px)");
  const foldChoices = () => { $("notation-choices").open = !narrow?.matches; };
  foldChoices();
  narrow?.addEventListener?.("change", foldChoices);
  const touched = phone || globalThis.matchMedia?.("(pointer: coarse)").matches === true;
  // Scores saved before said "G Ionian (major)" for G major.
  function plainKeys(value) { return value.replaceAll(" Ionian (major)", " major").replaceAll(" Aeolian (natural minor)", " minor"); }
  // Keys and tunings with the flats and sharps of printed music: A♭ major, not Ab major.
  function printedNames(value) {
    return plainKeys(value).replace(/(^|[^A-Za-z])([A-G])([b#])(?=$|m?[^A-Za-z]|maj|min|dim|sus)/g, (all, before, step, sign) => before + step + (sign === "b" ? "♭" : "♯"));
  }
  function nameChoices() {
    const name = control => control.options?.[control.selectedIndex]?.textContent;
    const size = name(zoom), whole = !details || Number(from.value) === 1 && Number(through.value) === details.counts.measures;
    $("notation-chosen").textContent = [
      name(part) || "Full score", size ? `${size.toLowerCase()} size` : "", whole ? "" : `bars ${from.value} to ${through.value}`,
      view.value === "original" ? "without corrections" : "",
    ].filter(Boolean).join(", ");
  }
  // While music plays, the page keeps the line that plays in view. A musician
  // who scrolls takes over until the next Play.
  const follow = $("notation-follow"), player = page.querySelector?.(".notation-player"), FOLLOW_KEY = "popex-notation-follow", MARGIN = 20;
  let wantsFollow = true, playingBar = null;
  try { wantsFollow = globalThis.localStorage?.getItem(FOLLOW_KEY) !== "off"; } catch (_) {}
  // A phone has no room for the choice, so the page always follows there.
  const follows = () => wantsFollow || follow.offsetParent === null;
  follow.checked = follows();
  function keepInView(bar) {
    playingBar = bar || null;
    if (!follow.checked || typeof bar?.getBoundingClientRect !== "function" || !player) return;
    const question = $("notation-count"), roof = question.dataset.asked === "true" && !question.hidden ? question.offsetHeight : 0;
    const place = bar.getBoundingClientRect(), floor = player.getBoundingClientRect().top - MARGIN;
    const seen = place.top >= roof && place.bottom <= floor, tall = place.height > floor - MARGIN - roof;
    if (!place.height || seen || (tall && Math.abs(place.top - MARGIN - roof) < 4)) return;
    const calm = globalThis.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    globalThis.scrollBy({top: place.top - MARGIN - roof, behavior: calm ? "instant" : "smooth"});
  }
  // The renderer moves its shading a moment after it is asked to.
  function followBar(bar) { setTimeout(() => keepInView(bar), 60); }
  function takeOver(event) {
    const scrolls = event.type !== "keydown" || (/^(Arrow(Up|Down)|Page(Up|Down)|Home|End)$/.test(event.key) && !/^(INPUT|SELECT|AUDIO)$/.test(event.target?.tagName || ""));
    if (scrolls && follow.checked && $("notation-audio").paused === false) follow.checked = false;
  }
  for (const kind of ["wheel", "touchmove", "keydown"]) globalThis.addEventListener?.(kind, takeOver, {passive: true});
  $("notation-audio").addEventListener("play", () => { follow.checked = follows(); });
  follow.addEventListener("change", () => {
    wantsFollow = follow.checked;
    try { globalThis.localStorage?.setItem(FOLLOW_KEY, wantsFollow ? "on" : "off"); } catch (_) {}
    keepInView(playingBar);
  });
  // Doubtful notes and chords are grey, so a reader sees where to listen twice. Who wants a clean page turns it off.
  const grey = $("notation-grey"), GREY_KEY = "popex-notation-grey";
  try { grey.checked = globalThis.localStorage?.getItem(GREY_KEY) !== "off"; } catch (_) {}
  grey.addEventListener("change", () => {
    try { globalThis.localStorage?.setItem(GREY_KEY, grey.checked ? "on" : "off"); } catch (_) {}
    show();
  });
  // A line of one voice can be written for the instrument that plays it. A musician
  // mostly plays the same one, so the choice is remembered in this browser.
  const instrument = $("notation-instrument"), INSTRUMENT_KEY = "popex-notation-instrument";
  let writable = new Set(), octavesMoved = 0, chosenUnder = "";
  // The bass part has a choice of its own, so that a saxophonist's choice for the melody does not take the TAB away.
  const instrumentKey = () => part.value === "bass-tab" ? `${INSTRUMENT_KEY}-bass` : INSTRUMENT_KEY;
  function chosenInstrument() { return writable.has(part.value) ? instrument.value : ""; }
  function instrumentName() { return chosenInstrument() ? instrument.options[instrument.selectedIndex]?.textContent || "" : ""; }
  const writtenName = (name, player) => player ? `${name.replace(/ with TAB$/, "")} for ${player}` : name;
  function showInstruments(saved) {
    const items = Array.isArray(saved.instruments) ? saved.instruments.slice(0, 64) : [];
    let wanted = instrument.value;
    if (instrument.options.length < 2 || chosenUnder !== instrumentKey()) {
      chosenUnder = instrumentKey();
      try { wanted = globalThis.localStorage?.getItem(chosenUnder) || ""; } catch (_) { wanted = ""; }
    }
    writable = new Set((Array.isArray(saved.exportParts) ? saved.exportParts : []).filter(item => item?.instruments === true).map(item => item.id));
    instrument.replaceChildren(new Option("As it sounds", ""));
    for (const item of items) if (/^[a-z-]{1,40}$/.test(item?.id)) instrument.add(new Option(text(item.name, item.id), item.id));
    instrument.value = Array.from(instrument.options).some(option => option.value === wanted) ? wanted : "";
    $("notation-instrument-choice").hidden = !items.length || !writable.has(part.value);
  }
  // The strings a TAB is written for are chosen beside it. Only the frets change, so the score is written again from what was heard.
  const tuning = $("notation-tuning"), capo = $("notation-capo");
  for (let fret = 0; fret <= 9; fret++) capo.add(new Option(fret ? `Fret ${fret}` : "No capo", String(fret)));
  function tabs() { return Array.isArray(details?.tabTunings) ? details.tabTunings : []; }
  function capoApplies() {
    // MusicXML puts shapes on the guitar TAB if there is one. Otherwise they follow
    // the chord symbols, except on drums and parts rewritten for another instrument.
    const guitar = tabs().find(item => item?.instrument === "guitar");
    if (guitar) return !part.value || part.value === guitar.part;
    return details?.hasShapeChords === true && part.value !== "drums" && !chosenInstrument();
  }
  function savedCapo() { return details?.tablature?.request?.capo?.guitar ?? 0; }
  function tabShown() { return chosenInstrument() ? null : tabs().find(item => item?.part === part.value) || null; }
  function showTunings() {
    const tab = tabShown(), missing = Number(tab?.withoutPlace) || 0, better = tab?.better;
    $("notation-capo-choice").hidden = !capoApplies();
    capo.value = String(savedCapo());
    $("notation-tuning-choice").hidden = !tab;
    $("notation-strings").hidden = !missing;
    $("notation-strings-use").hidden = !better;
    if (!tab) return;
    tuning.replaceChildren(...(Array.isArray(tab.tunings) ? tab.tunings : []).map(item => new Option(printedNames(text(item?.name)), text(item?.id))));
    tuning.value = tab.tuning;
    if (!missing) return;
    const one = missing === 1, left = Number(better?.withoutPlace) || 0;
    $("notation-strings-text").textContent = `${missing} ${one ? "note has" : "notes have"} no place on these strings, so the TAB has no number for ${one ? "it" : "them"}.`
      + (better ? ` In ${printedNames(text(better.name))} ${left ? `only ${left} ${left === 1 ? "has" : "have"} none` : "all of them have one"}.` : "");
  }
  // Every note is written by the bar lines. Where they are off often enough, the music is heard with the count before it is read.
  const COUNT_KEY = `popex-count-right-${match?.[1]}`;
  // Once it is heard, the musician says what they count where the higher click falls. Anything but 1 moves the bar lines.
  let counting = false;
  function showCountDoubt(saved) {
    let right = false;
    try { right = globalThis.localStorage?.getItem(COUNT_KEY) === saved.createdAt; } catch (_) {}
    const touched = saved.corrections?.activeCount > 0 || saved.corrections?.review?.checkedBars?.length > 0;
    const doubtful = saved.checkCountFirst === true && saved.stale !== true && !right && !touched;
    $("notation-count").hidden = view.value === "original" || !(doubtful || counting);
    $("notation-count-wrong").href = `/jobs/${match[1]}#bar-lines-${match[1]}`;
    askForBeats();
  }
  function askForBeats() {
    const choice = recording?.score?.barLineChoice, moves = (Array.isArray(choice?.moves) ? choice.moves : []).filter(beats => Number.isInteger(beats) && beats > 0 && beats < 12);
    const last = Math.max(0, ...moves), asks = counting && last > 0;
    $("notation-count").dataset.asked = String(counting);
    $("notation-count-right").hidden = asks;
    $("notation-count-beats").hidden = !asks;
    $("notation-count-wrong").hidden = !counting;
    $("notation-count-hear").textContent = counting ? "Hear it again" : "Hear the count";
    if (counting) $("notation-count-text").textContent = asks ? "What do you count where the higher click falls?" : "The higher click is beat 1.";
    if (!asks) return;
    // The beats of 6/8 and 12/8 are counted in eighths: 1, 4, 7 and 10.
    const spoken = place => choice.eighthsPerBeat === 3 ? 3 * place + 1 : place + 1;
    $("notation-count-beats").replaceChildren(...[0, ...moves.map(beats => last + 1 - beats).sort((a, b) => a - b)].map(place => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "secondary";
      button.textContent = String(spoken(place));
      button.addEventListener("click", () => place ? moveBars(last + 1 - place, spoken(place)) : countIsRight());
      return button;
    }));
    showWriting();
  }
  // A score that is out of date is brought up to date where it is read.
  function showStale(saved) {
    $("notation-stale").hidden = saved.stale !== true;
    $("notation-draft").hidden = recording?.draft?.canStart !== true;
    $("notation-stale-text").textContent = `${recording?.score?.staleReason === "evidence" ? "Something this score is made from has changed since it was written." : "This score was written by an older PopEx."} It can still be read and played.`;
  }
  $("notation-draft").addEventListener("click", async () => {
    if (writing) return;
    if (await writeAgain("Drafting the song again…", () => send(`/api/jobs/${match?.[1]}/draft`, "POST", {}))) {
      $("notation-scroll").focus({preventScroll: true});
      status("The score is up to date. Corrections were kept where the note is still there.");
    }
  });
  $("notation-count-hear").addEventListener("click", () => {
    const sound = $("notation-sound");
    if ($("notation-audio-controls").disabled || sound.disabled) return;
    sound.value = "count";
    audioReview?.changeSound();
    audioReview?.playFrom(Number(from.value));
    counting = true;
    askForBeats();
    status("Listen for the higher click: it is beat 1 of every bar.");
  });
  function countIsRight() {
    if (writing) return;
    try { globalThis.localStorage?.setItem(COUNT_KEY, details?.createdAt || ""); } catch (_) {}
    counting = false;
    $("notation-count").hidden = true;
    $("notation-scroll").focus({preventScroll: true});
    status("Good. The bars stay as they are.");
  }
  $("notation-count-right").addEventListener("click", countIsRight);
  async function moveBars(beats, spoken) {
    const job = `/api/jobs/${match?.[1]}`;
    if (writing) return;
    if (await writeAgain(`Moving the bar lines, so that they start on 1 instead of ${spoken}…`, async () => {
      await send(`${job}/score/bar-lines`, "PUT", {moveBeats: beats});
      await send(`${job}/draft`, "POST", {});
    })) {
      $("notation-count-hear").focus({preventScroll: true});
      status("The bar lines are moved. Hear the count again to be sure.");
      $("notation-count-text").textContent = "The bar lines are moved. What do you count at the higher click now?";
    }
  }
  async function send(url, method, body) {
    let result;
    try { result = await fetch(url, {method, credentials: "same-origin", mode: "same-origin", redirect: "error", signal: AbortSignal.timeout(30000), ...(body ? {headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)} : {})}); }
    catch (_) { throw new Error("PopEx did not answer. Check that it is still running, then try again."); }
    if (result.ok) return;
    const said = await result.json().catch(() => null);
    throw new Error(text(said?.detail, "PopEx could not do that. Try it again."));
  }
  function writeTab(id) {
    const tab = tabShown();
    if (writing || !tab || !id || id === tab.tuning) return;
    const name = Array.from(tuning.options).find(option => option.value === id)?.textContent || "these strings";
    return changeTab(tuning, `Writing the TAB for ${name}…`, now => ({tunings: {...now.tunings, [tab.instrument]: id}}));
  }
  capo.addEventListener("change", () => {
    const fret = Number(capo.value);
    if (writing || !capoApplies() || fret === savedCapo()) return;
    const doing = fret ? `Writing the score with the capo on fret ${fret}…` : "Writing the score without a capo…";
    return changeTab(capo, doing, () => ({capo: {guitar: fret}}));
  });
  async function changeTab(control, doing, change) {
    const job = `/api/jobs/${match?.[1]}`, chosen = document.activeElement === control;
    const written = await writeAgain(doing, async () => {
      const now = (await (await response(job)).json()).score?.tablature?.request;
      if (!now) throw new Error("The tablature choices could not be loaded.");
      await send(`${job}/score/tablature`, "PUT", {...now, ...change(now)});
      await send(`${job}/score/construct?force=true`, "POST");
    });
    if (!written) showTunings();
    // A choice that waits loses the keyboard; it is given back unless it went elsewhere meanwhile.
    if (chosen && [document.body, control, null].includes(document.activeElement)) control.focus({preventScroll: true});
  }
  // The score is written again with another choice, or because it is old, and then shown. That takes as long as it takes:
  // the page can be read, played and turned meanwhile, and keeps what it has when nothing comes of it.
  const POLL = 600, MISSED = 20, pause = time => new Promise(resolve => setTimeout(resolve, time));
  let writing = false;
  async function writeAgain(doing, choose = null) {
    const url = `/api/jobs/${match?.[1]}`, before = details.createdAt;
    let said = "", written = false, missed = 0;
    // What becomes of an answer is said beside its question too, as the line about the page can be out of view.
    const say = (message, error = false) => {
      said = message;
      if (!busy) status(message, error);
      if (counting) $("notation-count-text").textContent = message;
      if (!$("notation-stale").hidden) $("notation-stale-text").textContent = message;
    };
    writing = capo.disabled = tuning.disabled = true;
    say(doing);
    showWriting();
    try {
      if (choose) await choose();
      while (!written) {
        await pause(POLL);
        let job;
        try { job = await (await response(url)).json(); missed = 0; }
        catch (error) { if (++missed < MISSED) continue; throw new Error("PopEx does not answer. Check that it is still running, then reload this page."); }
        const {score, draft} = job, running = draft?.running === true || score?.status === "processing";
        written = !running && score?.status === "completed" && score.createdAt !== before;
        if (!written && !running) throw new Error(text(score?.error) || text(draft?.progress?.message, "The score could not be written again."));
        const step = Array.isArray(draft?.progress?.steps) ? draft.progress.steps.find(item => item?.key === draft.progress.step) : null;
        const now = draft?.running !== true ? doing : step ? `${doing} ${text(step.label)}.` : `${doing} ${text(draft.progress?.message)}`.trim();
        if (!written && (said !== now || (!busy && $("notation-status").textContent !== now))) say(now);
      }
      while (busy) await pause(100);
      if (!await show()) return false;
    } catch (error) {
      while (busy) await pause(100);
      say(`${text(error.message)} The score on this page is unchanged.`, true);
      return false;
    } finally {
      writing = capo.disabled = tuning.disabled = false;
      showWriting();
    }
    return true;
  }
  function showWriting() {
    for (const id of ["notation-draft", "notation-strings-use", "notation-count-right"]) $(id).setAttribute("aria-disabled", String(writing));
    for (const button of $("notation-count-beats").children) button.setAttribute("aria-disabled", String(writing));
  }
  // A draft that was started elsewhere, or before the page was loaded again, is followed to its end.
  async function followDraft() {
    if (writing || !(recording?.draft?.running === true || recording?.score?.status === "processing")) return;
    if (await writeAgain("This song is being drafted again.")) status("The score was drafted again and is up to date.");
  }
  tuning.addEventListener("change", () => writeTab(tuning.value));
  $("notation-strings-use").addEventListener("click", () => {
    // The button goes when its work is done. The keyboard stays at the tuning, or at the music where the choices are folded.
    ($("notation-choices").open === false ? $("notation-scroll") : tuning).focus({preventScroll: true});
    writeTab(tabShown()?.better?.id);
  });
  const text = (value, fallback = "") => typeof value === "string" ? value.slice(0, 400) : fallback;
  function status(message, error = false) {
    $("notation-status").textContent = message;
    $("notation-status").dataset.error = String(error);
    $("notation-status").dataset.done = "false";
  }
  function lock(value) {
    if (value) {
      const active = document.activeElement;
      restoreFocus = active && (form.contains(active) || active === retry) ? active : null;
    }
    busy = value;
    for (const control of form.elements) control.disabled = value || (writing && (control === tuning || control === capo));
    retry.disabled = value;
    form.setAttribute("aria-busy", String(value));
    if (!value) {
      renderButton.disabled = !details;
      if (restoreFocus?.isConnected) {
        const target = restoreFocus.disabled ? retry : restoreFocus;
        target.focus({preventScroll: true});
      }
      restoreFocus = null;
    }
  }
  // The part on the page, when there are others to hear or to leave out.
  function shownPart() {
    const parts = Array.isArray(details?.exportParts) ? details.exportParts : [], one = parts.find(item => item?.id === part.value);
    return one && parts.length > 1 ? {id: one.id, name: text(one.name, one.id), stem: typeof one.stem === "string"} : null;
  }
  function pulses() { return Math.round(Number(details?.timing?.beatsPerMeasure) / (details?.timing?.compound ? 1.5 : 1)); }
  function endpoint(kind, selectedView = view.value, selectedPart = part.value) {
    const base = `/api/jobs/${match[1]}/score/saved`;
    const query = new URLSearchParams({view: selectedView === "original" ? "original" : "corrected"});
    if (kind === "audio") { query.set("v", `${details?.createdAt}.${details?.corrections?.revision}`); return `${base}/audio?${query}`; }
    if (kind === "details") { query.set("includeMeasures", "false"); query.set("includeMeasureTiming", "true"); }
    else {
      query.set("format", kind);
      if (kind === "musicxml" && selectedPart) query.set("part", selectedPart);
      if (kind === "musicxml" && selectedPart === part.value && chosenInstrument()) query.set("instrument", chosenInstrument());
    }
    return `${base}${kind === "details" ? "" : "/download"}?${query}`;
  }
  async function response(url) {
    let result;
    try { result = await fetch(url, {cache: "no-store", credentials: "same-origin", mode: "same-origin", redirect: "error", signal: AbortSignal.timeout(30000)}); }
    catch (_) { throw new Error("PopEx did not answer. Check that it is still running, then choose Show bars."); }
    if (!result.ok) throw new Error("The saved score could not be loaded. Return to recordings to check its status, or retry.");
    return result;
  }
  async function boundedXml(result) {
    const limit = 24 * 1024 * 1024; // half an hour of a dense song
    if (Number(result.headers.get("Content-Length")) > limit || !result.body) throw new Error("This MusicXML is too large for the browser view. Download it instead.");
    const reader = result.body.getReader(), chunks = [];
    let length = 0;
    try {
      while (true) {
        const item = await reader.read();
        if (item.done) break;
        length += item.value.byteLength;
        if (length > limit) { await reader.cancel(); throw new Error("This MusicXML is too large for the browser view. Download it instead."); }
        chunks.push(item.value);
      }
    } finally { reader.releaseLock(); }
    const bytes = new Uint8Array(length);
    let offset = 0;
    for (const chunk of chunks) { bytes.set(chunk, offset); offset += chunk.byteLength; }
    return new TextDecoder("utf-8", {fatal: true}).decode(bytes);
  }
  function updateDownloads() {
    for (const kind of ["musicxml", "midi"]) {
      const link = $(`notation-${kind}`);
      link.href = endpoint(kind);
      link.hidden = false;
    }
  }
  // Another score can have more or fewer bars. Who saw all of them sees all of them again.
  function fitBars(before, now) {
    const last = Number(through.value);
    if (Number(from.value) > now) from.value = "1";
    if (last > now || last === before) through.value = String(Math.min(now, Math.max(1, Number(from.value)) + MOST_BARS - 1));
  }
  async function metadata() {
    const [job, saved] = await Promise.all([
      response(`/api/jobs/${match[1]}`).then(r => r.json()),
      response(endpoint("details")).then(r => r.json()),
    ]);
    if (!saved || saved.available !== true || !Number.isInteger(saved.counts?.measures) || saved.counts.measures < 1) throw new Error("Build a saved draft score from recordings before opening notation.");
    if (details && details.createdAt !== saved.createdAt) fitBars(details.counts.measures, saved.counts.measures);
    details = saved;
    recording = job;
    // The page and its sheets are called what the downloads are called.
    const title = text(saved.name?.title) || text(job.title, "Recording"), label = text(job.version?.label), kind = text(job.version?.kind);
    songBy = text(saved.name?.by);
    $("recording-title").textContent = title;
    document.title = `${title} · draft notation · PopEx`;
    const version = [title.endsWith(`(${label})`) ? "" : label, ` ${label.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ")} `.includes(` ${kind.toLowerCase().replace(/_/g, " ")} `) ? "" : kind.replace(/_/g, " ")].filter(Boolean).join(" · ");
    $("recording-identity").textContent = [songBy, version, ...facts(saved)].filter(Boolean).join(" · ");
    const selection = part.value;
    part.replaceChildren(new Option("Full score", ""));
    for (const item of Array.isArray(saved.exportParts) ? saved.exportParts.slice(0, 64) : []) {
      if (item && typeof item.id === "string" && /^[A-Za-z0-9_-]{1,64}$/.test(item.id)) part.add(new Option(text(item.name, item.id), item.id));
    }
    printParts.hidden = part.options.length < 3;  // the full score and at least two parts
    const partExists = Array.from(part.options).some(option => option.value === selection);
    part.value = partExists ? selection : "";
    if (!initialized || !partExists) fitSize();
    showInstruments(saved);
    showTunings();
    showCountDoubt(saved);
    showStale(saved);
    from.max = through.max = String(saved.counts.measures);
    if (!initialized) {
      through.value = String(Math.min(MOST_BARS, saved.counts.measures));
      const asked = /^(\d{1,5})-(\d{1,5})$/.exec(new URLSearchParams(location.search).get("bars") || "");
      if (asked) {
        const first = Math.max(1, Math.min(Number(asked[1]), saved.counts.measures));
        const last = Math.max(first, Math.min(Number(asked[2]), saved.counts.measures, first + MOST_BARS - 1));
        from.value = String(first); through.value = String(last);
      }
      initialized = true;
    }
    $("notation-grey-choice").hidden = !(Number(saved.counts.doubtfulNotes) > 0 || Number(saved.counts.doubtfulChords) > 0);
    $("notation-grey-text").textContent = "Doubtful in grey";
    showSections(saved.sections);
    // What the musician can do about this song first, then what else is about it, then what is true of every draft.
    const notes = list => (Array.isArray(list) ? list : []).map(value => text(value)).filter(Boolean);
    const every = notes(saved.everyDraftNotes), all = notes(saved.warnings), act = notes(saved.notesToActOn).filter(note => all.includes(note));
    const messages = [...act, ...all.filter(note => !act.includes(note) && !every.includes(note))];
    listNotes("notation-warning-list", messages);
    listNotes("notation-general-list", every);
    $("notation-general").hidden = every.length === 0;
    $("notation-warnings").hidden = messages.length + every.length === 0;
    updateDownloads();
    if (!partExists) throw new Error("That part no longer exists in this view. Choose an available part or the full score.");
  }
  function listNotes(id, notes) {
    $(id).replaceChildren(...notes.map(note => { const item = document.createElement("li"); item.textContent = printedNames(note); return item; }));
  }
  // The key when its home note is clear, otherwise how many sharps or flats are written.
  function keyFact(tonality) {
    const primary = tonality?.primaryCandidate, fifths = tonality?.keySignature?.fifths, changes = Array.isArray(tonality?.keyChanges) ? tonality.keyChanges : [];
    const count = Math.abs(fifths), sharps = `${count} ${fifths > 0 ? "sharp" : "flat"}${count === 1 ? "" : "s"}`;
    const key = tonality?.chosenKey === true && Number.isInteger(fifths) ? (count ? sharps : "no sharps or flats") : primary && !(primary.confidence < 0.5) ? printedNames(text(primary.displayName).slice(0, 64)) : Number.isInteger(fifths) ? (count ? sharps : "no sharps or flats") : "";
    const moved = changes.length === 1 && Number.isInteger(changes[0]?.startMeasure) ? `new key in bar ${changes[0].startMeasure + 1}` : changes.length ? `${changes.length} key changes` : "";
    return [key, moved].filter(Boolean).join(", ");
  }
  // Key, tempo, time signature, length and age of the score, in a musician's words.
  function facts(saved) {
    const timing = saved.timing || {}, beats = timing.beatsPerMeasure, dotted = timing.compound === true && (beats === 3 || beats === 6);
    const tempo = Number.isFinite(timing.tempoBpm) ? `${Math.round(timing.tempoBpm / (dotted ? 1.5 : 1))} BPM` : "";
    const meter = /^[57]\/8$/.test(timing.timeSignature) ? timing.timeSignature : Number.isInteger(beats) ? (dotted ? `${beats * 2}/8` : `${beats}/4`) : "";
    const date = new Date(saved.createdAt), known = Number.isFinite(date.getTime());
    return [keyFact(saved.tonality), tempo, meter, `${saved.counts.measures} bar${saved.counts.measures === 1 ? "" : "s"}`,
      known && !phone ? `drafted ${date.toLocaleString(undefined, {dateStyle: "medium"})}` : ""];
  }
  function sectionButton(label, first, last) {
    const button = document.createElement("button"), entry = document.createElement("li");
    button.type = "button";
    button.className = "notation-section";
    button.textContent = label;
    button.dataset.bars = `${first}-${last}`;
    button.addEventListener("click", () => {
      if (busy) return;
      from.value = String(first); through.value = String(last);
      show();
    });
    entry.append(button);
    return entry;
  }
  function markSection() {
    for (const entry of Array.from($("notation-section-list").children)) {
      const button = entry.children[0];
      button?.setAttribute("aria-pressed", String(button.dataset.bars === `${from.value}-${through.value}`));
    }
  }
  function showSections(value) {
    const nav = $("notation-sections"), list = $("notation-section-list"), focused = page.activeElement?.dataset?.bars;
    list.replaceChildren();
    const items = value && Array.isArray(value.sections) ? value.sections.slice(0, 64) : [];
    $("notation-sections-note").textContent = value ? text(value.explanation) : "";
    for (const item of items) {
      if (!item || !/^(?:[A-Z]|Z\d{1,2})$/.test(item.label) || !Number.isInteger(item.startMeasure) || !Number.isInteger(item.endMeasure)) continue;
      const first = item.startMeasure + 1, last = Math.min(item.endMeasure, first + MOST_BARS - 1);
      if (!list.children.length) {
        const all = Math.min(details.counts.measures, MOST_BARS);
        list.append(sectionButton(all === details.counts.measures ? "All" : `Bars 1 to ${all}`, 1, all));
      }
      const heard = text(item.heardText);
      const given = text(item.name).slice(0, 40);
      list.append(sectionButton(`${given ? given + " (" + item.label + ")" : item.label} · ${first === item.endMeasure ? `bar ${first}` : `bars ${first} to ${item.endMeasure}`}${heard ? " · " + heard : ""}`, first, last));
    }
    nav.hidden = list.children.length === 0;
    if (focused) Array.from(list.children).map(entry => entry.children[0]).find(button => button.dataset.bars === focused)?.focus({preventScroll: true});
  }
  // The renderer sets a section mark and the first bar's tempo mark at the same
  // spot; when both are on the first shown bar, move the tempo mark beside it.
  function tempoBesideSection(renderer, xml) {
    const measure = typeof xml.getElementsByTagName === "function" ? xml.getElementsByTagName("measure")[0] : null;
    if (!measure || !renderer.EngravingRules) return;
    if (measure.getElementsByTagName("rehearsal").length && measure.getElementsByTagName("metronome").length) {
      renderer.EngravingRules.MetronomeMarkXShift = TEMPO_BESIDE_SECTION_SHIFT;
    }
  }
  // The renderer joins silent bars into one long rest and drops the section mark of any bar but the
  // first. Such a rest is cut before each section instead, so the next one starts with its letter.
  function longRests(renderer) {
    const bars = renderer.Sheet?.SourceMeasures, hidden = bar => bar.rehearsalExpression && bar.multipleRestMeasureNumber > 1;
    if (!Array.isArray(bars) || !bars.some(hidden)) return;
    const cuts = bars.map(bar => !bar.isReducedToMultiRest || bar.multipleRestMeasureNumber === 1 || hidden(bar));
    renderer.EngravingRules.AutoGenerateMultipleRestMeasuresFromRestMeasures = false;
    bars.forEach((bar, index) => {
      const next = cuts.indexOf(true, index + 1), length = (next < 0 ? bars.length : next) - index, long = cuts[index] && length > 1;
      Object.assign(bar, {isReducedToMultiRest: long, multipleRestMeasures: long ? length : undefined, multipleRestMeasureNumber: undefined});
    });
    renderer.updateGraphic();
  }
  // Chord symbols with the flats and sharps of printed music: B♭7, not Bb7.
  // Chords with more than MusicXML has a name for, and the shapes for a capo, are plain words in the file.
  function musicalSigns(renderer, xml) {
    const rules = renderer.EngravingRules;
    if (typeof rules?.resetChordAccidentalTexts === "function") {
      rules.resetChordAccidentalTexts(rules.ChordAccidentalTexts, true);
      rules.resetChordSymbolLabelTexts?.(rules.ChordSymbolLabelTexts);
      const sixth = globalThis.opensheetmusicdisplay?.ChordSymbolEnum?.majorsixth;  // it writes C6 as Cmaj6
      if (Number.isInteger(sixth)) rules.setChordSymbolLabelText?.(sixth, "6");
    }
    // It would spell out every added note, as in C(add 7, alt b9): the name as typed is written instead.
    for (const degree of Array.from(xml.querySelectorAll("harmony > degree:first-of-type"))) {
      const harmony = degree.parentNode, said = name => harmony.querySelector(name)?.textContent || "";
      const root = name => said(`${name}-step`) + ({"1": "#", "-1": "b"}[said(`${name}-alter`)] || "");
      const words = xml.createElement("words"), type = xml.createElement("direction-type"), direction = xml.createElement("direction");
      words.textContent = root("root") + harmony.querySelector("kind").getAttribute("text").replace(/,\s+/g, ",") + (said("bass-step") ? `/${root("bass")}` : "");
      type.append(words);
      direction.append(type, ...harmony.querySelectorAll("offset"));
      direction.setAttribute("placement", "above");
      harmony.replaceWith(direction);
    }
    for (const words of xml.querySelectorAll("words")) {
      if (/^\(?[A-G]\S*$/.test(words.textContent)) words.textContent = words.textContent.replace(/([A-G]?)([#b])/g, (all, step, sign, at, whole) => step || /\d/.test(whole[at + 1] || "") ? step + (sign === "b" ? "♭" : "♯") : all);
    }
  }
  // The renderer joins two texts at one spot, such as a chord written as words and the musician's own words at
  // the bar. Words that carry a tempo get a line of their own, which starts at the bar and is not centred on its line.
  function barWords(renderer, xml) {
    const left = globalThis.opensheetmusicdisplay?.TextAlignmentEnum?.LeftBottom;
    if (renderer.EngravingRules && Number.isInteger(left)) renderer.EngravingRules.TempoExpressionTextAlignment = left;
    for (const words of xml.querySelectorAll('words[font-style="italic"]')) {
      const direction = words.parentNode.parentNode;
      if (direction.querySelector(":scope > sound")) continue;
      const sound = xml.createElement("sound");
      sound.setAttribute("tempo", xml.querySelector("sound[tempo]")?.getAttribute("tempo") || "120");
      direction.append(sound);
    }
  }
  // Techniques at the strings. The renderer draws hammer-ons, pull-offs, slides and vibrato itself. It reads a bend as
  // if counted from the open string, draws a second arc for each slur, and leaves out the rest, which stands below as words.
  function techniques(renderer, xml) {
    if (renderer.EngravingRules) renderer.EngravingRules.LyricsHeight = 1.6;
    const head = note => { while (note.querySelector(":scope > chord")) note = note.previousElementSibling; return note; };
    const say = (note, text, syllabic) => {
      const first = head(note), lyric = xml.createElement("lyric"), word = xml.createElement("text");
      if (Array.from(first.querySelectorAll(":scope > lyric > text")).some(item => item.textContent === text)) return;
      lyric.setAttribute("number", String(first.querySelectorAll(":scope > lyric").length + 1));
      if (syllabic) { const part = xml.createElement("syllabic"); part.textContent = syllabic; lyric.append(part); }
      word.textContent = text;
      lyric.append(word);
      first.append(lyric);
    };
    for (const fret of Array.from(xml.querySelectorAll("technical > fret"))) {
      const note = fret.parentNode.parentNode.parentNode;
      for (const bend of note.querySelectorAll("bend-alter")) bend.textContent = String(Number(bend.textContent) + Number(fret.textContent));
      for (const slur of Array.from(note.querySelectorAll("slur"))) slur.remove();
    }
    for (const sign of Array.from(xml.querySelectorAll("technical > tap, technical > harmonic"))) say(sign.parentNode.parentNode.parentNode, sign.localName === "tap" ? "T" : "Harm.");
    for (const dashes of Array.from(xml.querySelectorAll('direction-type > dashes[type="start"]'))) {
      const direction = dashes.parentNode.parentNode, notes = [];
      let item = direction.nextElementSibling;
      while (item && !item.querySelector('dashes[type="stop"]')) { if (item.localName === "note" && !item.querySelector(":scope > chord")) notes.push(item); item = item.nextElementSibling; }
      if (notes.length) say(notes[0], "P.M.", notes.length > 1 ? "begin" : "");
      if (notes.length > 1) say(notes[notes.length - 1], "|", "end");
      direction.remove();
      item?.remove();
    }
  }
  // The renderer reads no colour for chord symbols. It keeps them in the order of the file, so the grey ones are
  // found by their place. A question mark says the same without the colour.
  function greyChords(renderer, xml) {
    if (typeof xml.getElementsByTagName !== "function") return;
    const written = Array.from(xml.getElementsByTagName("harmony"));
    if (!written.some(item => item.getAttribute("color"))) return;
    const drawn = [];
    for (const row of renderer.GraphicSheet?.MeasureList ?? []) for (const measure of row) for (const entry of measure?.staffEntries ?? []) drawn.push(...entry.graphicalChordContainers ?? []);
    if (drawn.length !== written.length) return;
    written.forEach((item, index) => {
      const label = drawn[index].GraphicalLabel, colour = item.getAttribute("color");
      if (!colour || !label?.Label) return;
      label.Label.text += "?";
      label.Label.colorDefault = colour;
      label.setLabelPositionAndShapeBorders();
    });
  }
  // The renderer draws no parentheses around a ghost note. A black of its own finds those heads in the drawing.
  const GHOST_BLACK = "#000001";
  function nameGhosts(xml) {
    for (const head of Array.from(xml.getElementsByTagName?.("notehead") || [])) if (head.getAttribute("parentheses") === "yes") head.setAttribute("color", GHOST_BLACK);
  }
  function drawGhosts(stage) {
    for (const head of Array.from(stage.querySelectorAll(`path[fill="${GHOST_BLACK}"]`) || [])) {
      const {x, y, width, height} = head.getBBox(), signs = head.ownerDocument.createElementNS("http://www.w3.org/2000/svg", "path");
      const arc = (at, out) => `M${at} ${y - 1.5}Q${at + out} ${y + height / 2} ${at} ${y + height + 1.5}`;
      signs.setAttribute("d", arc(x - 1.5, -4) + arc(x + width + 1.5, 4));
      signs.setAttribute("class", "notation-ghost");
      signs.setAttribute("fill", "none");
      signs.setAttribute("stroke", "#000000");
      signs.setAttribute("stroke-width", "1.1");
      head.parentNode.append(signs);
    }
  }
  // How many of the notes and chords on the page are grey. A tied note counts once.
  function countGrey(xml) {
    if (typeof xml.getElementsByTagName !== "function") return;
    const colored = name => Array.from(xml.getElementsByTagName(name)).filter(item => item.getAttribute("color"));
    const goesOn = head => Array.from(head.parentNode.children).some(item => item.localName === "tie" && item.getAttribute("type") === "stop");
    const found = [["note", colored("notehead").filter(head => !goesOn(head)).length], ["chord", colored("harmony").length]].filter(([, count]) => count);
    $("notation-grey-text").textContent = `Doubtful in grey: ${found.map(([name, count]) => `${count} ${name}${count === 1 ? "" : "s"}`).join(", ") || "none here"}`;
  }
  function keepBars(xml, start, end) {
    const merge = (into, from) => {
      for (const child of Array.from(from.children)) {
        const same = Array.from(into.children).find(item => item.localName === child.localName && item.getAttribute("number") === child.getAttribute("number"));
        if (same) same.replaceWith(child.cloneNode(true)); else into.append(child.cloneNode(true));
      }
    };
    if (typeof xml.getElementsByTagName !== "function") return;
    const staffOf = item => Array.from(item.children).find(child => child.localName === "staff")?.textContent || "1";
    for (const partElement of Array.from(xml.getElementsByTagName("part"))) {
      let carried = null;
      const lines = new Map(); // the 8va line that is open on a staff: [the sign that begins it, the one that ends it]
      for (const measure of Array.from(partElement.children).filter(item => item.localName === "measure")) {
        const number = Number(measure.getAttribute("number"));
        const attributes = Array.from(measure.children).find(item => item.localName === "attributes");
        if (number === start) for (const line of lines.values()) measure.insertBefore(line.cloneNode(true), attributes ? attributes.nextSibling : measure.firstChild);
        if (number <= end) for (const shift of Array.from(measure.getElementsByTagName("octave-shift"))) {
          const line = shift.parentNode.parentNode, staff = staffOf(line);
          if (shift.getAttribute("type") === "stop") lines.delete(staff); else lines.set(staff, line);
        }
        if (number === end) for (const [staff, line] of lines) {
          const stop = line.cloneNode(true), last = Array.from(measure.children).filter(item => item.localName === "note" && staffOf(item) === staff).pop();
          stop.getElementsByTagName("octave-shift")[0].setAttribute("type", "stop");
          if (last) last.after(stop);
        }
        if (number < start) {
          if (attributes) { if (carried) merge(carried, attributes); else carried = attributes.cloneNode(true); }
          measure.remove();
        } else if (number > end) {
          measure.remove();
        } else if (number === start && carried) {
          if (attributes) { merge(carried, attributes); attributes.replaceWith(carried); }
          else measure.insertBefore(carried, measure.firstChild);
        }
      }
    }
  }
  async function reload() {
    if (busy || !match) return;
    lock(true);
    status("Loading the score…");
    try { await metadata(); }
    catch (error) { details = null; status(text(error.message, "Score information could not be loaded. Retry or return to recordings."), true); }
    finally { lock(false); renderButton.disabled = !details; }
  }
  // The page opens with the music.
  async function open() {
    await reload();
    if (details) await show();
    if (details) await followDraft();
  }
  function show() { return render({preventDefault() {}}); }
  const octavesIn = result => chosenInstrument() ? Number(result.headers.get("X-PopEx-Octaves-Moved")) || 0 : 0;
  const movedText = octaves => `It sounds ${Math.abs(octaves) === 1 ? "an octave" : "two octaves"} ${octaves > 0 ? "higher" : "lower"} than in the recording, where the instrument plays it well.`;
  // The chosen bars of one part, or of the full score, as the renderer takes them.
  async function partDocument(selectedPart, start, end, inGrey = false) {
    const result = await response(`${endpoint("musicxml", view.value, selectedPart)}${inGrey ? "&doubtful=grey" : ""}`);
    if (result.headers.get("X-PopEx-Score-Created-At") !== details.createdAt
        || result.headers.get("X-PopEx-Correction-Revision") !== String(details.corrections?.revision)
        || result.headers.get("X-PopEx-Score-View") !== view.value) throw new Error("The score changed while loading. Choose Show bars to use the latest saved score and corrections.");
    const xml = await boundedXml(result);
    if (/<!DOCTYPE|<!ENTITY/i.test(xml)) throw new Error("This notation document contains unsupported declarations. Use the MusicXML download instead.");
    const document = new DOMParser().parseFromString(xml, "application/xml");
    if (document.documentElement.localName !== "score-partwise" || document.querySelector("parsererror")) throw new Error("The MusicXML could not be read. Its saved source and downloads are unchanged.");
    // The renderer drops directions (section marks, words) on the first bar
    // of a partial range, so load only the chosen bars, carrying the clef,
    // key and time forward. Bar numbers stay those of the full score.
    keepBars(document, start, end);
    // The renderer draws no key signature for a mode other than major and minor. Its sharps or flats are the same without the name.
    for (const mode of document.querySelectorAll("key > mode")) if (!["major", "minor"].includes(mode.textContent)) mode.remove();
    if (document.querySelectorAll("note").length > 20000) throw new Error("These bars have too many notes for the browser view. Choose fewer bars or one part, or use the complete download.");
    return {document, result};
  }
  async function render(event) {
    event.preventDefault();
    if (busy || !match || !form.reportValidity()) return;
    let start = Number(from.value), end = Number(through.value);
    if (!Number.isInteger(start) || !Number.isInteger(end) || start < 1 || end < start || end - start >= MOST_BARS) { status(`Choose a range of 1 to ${MOST_BARS} bars, with the end at or after the start.`, true); return; }
    lock(true);
    status("Drawing the notation…");
    let shown = false;
    const stage = document.createElement("div");
    stage.className = "notation-stage";
    paper.append(stage);
    try {
      const known = details?.createdAt;
      await metadata();
      if (known && details.createdAt !== known) [start, end] = [Number(from.value), Number(through.value)];
      if (end > details.counts.measures) throw new Error("That bar range no longer exists. Choose bars within the latest saved score.");
      const {document, result} = await partDocument(part.value, start, end, grey.checked && !$("notation-grey-choice").hidden);
      if (grey.checked && !$("notation-grey-choice").hidden) countGrey(document);
      nameGhosts(document);
      const Renderer = globalThis.opensheetmusicdisplay?.OpenSheetMusicDisplay;
      if (typeof Renderer !== "function") throw new Error("The local notation renderer is unavailable. Reload this page or use the MusicXML download.");
      // Names help to tell the parts apart; one part needs none, and a phone has no room for them.
      const named = !part.value && !(paper.clientWidth < 600);
      const renderer = new Renderer(stage, {backend: "svg", autoResize: false, drawTitle: false, drawPartNames: named, disableCursor: false, followCursor: false,
        cursorsOptions: [{type: 3, color: "#ffd000", alpha: 0.38, follow: false}]});
      tempoBesideSection(renderer, document);
      musicalSigns(renderer, document);
      barWords(renderer, document);
      techniques(renderer, document);
      // A sheet of paper has a wide margin above the music; a screen has no room for it.
      if (renderer.EngravingRules) renderer.EngravingRules.PageTopMargin = 1.5;
      await renderer.load(document);
      longRests(renderer);
      // The renderer resets its zoom when it loads a document, so set it afterwards.
      renderer.Zoom = Number(zoom.value);
      greyChords(renderer, document);
      renderer.render();
      drawGhosts(stage);
      if (!stage.querySelector("svg")) throw new Error("No notation was rendered. Try another part or download the MusicXML.");
      stage.className = "notation-canvas";
      paper.replaceChildren(stage);
      pointCorrections(start);
      if (audioReview) {
        const source = Array.isArray(recording?.files) ? recording.files.find(file => file?.kind === "analysis") : null;
        try {
          audioReview.setScore({jobId: match[1], sourceUrl: source?.preview_url, writtenUrl: endpoint("audio"), part: shownPart(), pulses: pulses(), start, end, measures: details.measureTiming}, globalThis.PopexNotationAudio.measureCue(renderer, start - 1, followBar));
        } catch (_) {
          $("notation-audio-controls").disabled = true;
          $("notation-audio").hidden = true;
          try { audioReview.stop(false); $("notation-audio").pause(); $("notation-audio").removeAttribute("src"); } catch (_) {}
          $("notation-audio-status").dataset.quiet = "false";
          $("notation-audio-status").textContent = "The recording cannot be played here. The notation and the downloads work.";
        }
      }
      drawn = {renderer, start, width: paper.clientWidth};
      findBars();
      // A sheet to play from is black. The crosses and triangles of the drums have no colour and stay.
      for (const head of Array.from(document.getElementsByTagName?.("notehead") || [])) if (head.getAttribute("color") && head.getAttribute("parentheses") !== "yes") head.remove();
      clearPages();
      printButton.disabled = false;
      printParts.disabled = false;
      octavesMoved = octavesIn(result);
      const shownName = part.options[part.selectedIndex]?.textContent || "Full score";
      const label = writtenName(shownName, instrumentName());
      printable = {xml: new XMLSerializer().serializeToString(document), start, end, what: label, moved: octavesMoved};
      const described = `${label}, ${start === end ? `bar ${start}` : `bars ${start} to ${end}`} of ${details.counts.measures}${view.value === "original" ? ", without corrections" : ""}`;
      const moved = octavesMoved ? ` ${movedText(octavesMoved)}` : "";
      const names = named || part.value ? [] : Array.from(part.options).slice(1).map(option => option.textContent);
      const lines = names.length > 1 ? `From the top: ${names.join(", ")}.` : "";
      $("notation-lines").textContent = phone ? lines : "";
      $("notation-rendered").textContent = lines && !phone ? `${described}. ${lines}` : moved ? `${described}.${moved}` : described;
      $("notation-rendered").dataset.plain = String(!moved);
      status(`Showing ${described}.`);
      nameChoices();
      shown = true;
    } catch (error) {
      stage.remove();
      status(text(error.message, "Notation could not be rendered. Retry or use the MusicXML download.") + " Any previous render remains shown; saved files and corrections are unchanged.", true);
    } finally {
      lock(false);
      renderButton.disabled = !details;
      markSection();
      if (shown) $("notation-status").dataset.done = "true";
    }
    return shown;
  }
  // A turned phone or a resized window has room for more or fewer bars on a line.
  // The music on screen is laid out again; what plays goes on.
  let drawn = null, resizing = null, bars = [];
  function layOutAgain() {
    const width = paper.clientWidth;
    if (!drawn || !(width > 0) || Math.abs(width - drawn.width) < 24 || globalThis.matchMedia?.("print").matches) return;
    if (busy) { resizing = setTimeout(layOutAgain, 300); return; }
    drawn.width = width;
    const held = heldLine();
    try {
      drawn.renderer.setOptions({drawPartNames: !part.value && width >= 600});
      drawn.renderer.render();
      drawGhosts(paper);
      findBars();
      hold(held);
      audioReview?.redrawn(globalThis.PopexNotationAudio.measureCue(drawn.renderer, drawn.start - 1, followBar));
    } catch (_) { show(); }
  }
  // The bar at the top of the window stays there when the lines are laid out anew.
  function heldLine() {
    const top = musicTop(), first = top === null ? null : bars.find(box => box.bottom + top > 40);
    return first && first !== bars[0] ? {bar: first.bar, at: first.top + top} : null;
  }
  function hold(held) {
    const box = held && bars.find(item => item.bar === held.bar);
    if (box) globalThis.scrollBy({top: box.top + musicTop() - Math.max(held.at, -20), behavior: "instant"});
  }
  function musicTop() { return paper.querySelector(".notation-canvas svg")?.getBoundingClientRect?.().top ?? null; }
  if (globalThis.PopexNotationStand) {
    const {Stand, musicLines} = globalThis.PopexNotationStand;
    new Stand({
      page, open: $("notation-stand"), close: $("notation-stand-close"),
      back: $("notation-page-back"), next: $("notation-page-next"),
      dark: (() => {
        // Said once, and gone before it is in the way for long.
        let said = false, timer = 0;
        return may => {
          clearTimeout(timer);
          const line = $("notation-stand-dark");
          if (!may || said) { line.textContent = ""; return; }
          said = true;
          line.textContent = "PopEx cannot keep this screen on here. If it goes dark while you play, set a longer time in the settings of this device.";
          timer = setTimeout(() => { line.textContent = ""; }, 12000);
        };
      })(),
      lines: () => { const top = musicTop() ?? 0; return musicLines(bars).map(line => ({top: line.top + top, bottom: line.bottom + top})); },
      height: () => player ? player.getBoundingClientRect().top : globalThis.innerHeight,
      turned: () => { if ($("notation-audio").paused === false) follow.checked = false; },
      changed: change => {
        const held = heldLine();
        change();
        layOutAgain();
        if (held) hold(held); else globalThis.scrollTo({top: 0, behavior: "instant"});
      },
    });
  }
  // A click or tap on a bar plays from there. The player has the same for the keyboard.
  const pointed = document.createElement("div");
  pointed.className = "notation-pointed";
  function findBars() {
    // Like the sound, this is an extra: the music stays when it fails.
    try { bars = audioReview ? globalThis.PopexNotationAudio.barBoxes(drawn.renderer, drawn.start) : []; pointed.remove(); } catch (_) { bars = []; }
    const one = phone || !audioReview ? null : shownPart();
    $("notation-hint").textContent = `${touched ? "Tap" : "Click"} a bar to play from it.${one ? ` To play along, choose "Without ${globalThis.PopexNotationAudio.partName(one.name)}" under Hear.` : ""}`;
    $("notation-hint").hidden = !bars.length || $("notation-audio-controls").disabled;
  }
  function barUnder(event) {
    const svg = paper.querySelector(".notation-canvas svg"), area = svg?.getBoundingClientRect();
    return area && !busy && !$("notation-audio-controls").disabled ? globalThis.PopexNotationAudio.boxAt(bars, event.clientX - area.left, event.clientY - area.top) : null;
  }
  paper.addEventListener("click", event => {
    if (String(globalThis.getSelection?.() || "")) return;
    const box = barUnder(event);
    if (box) audioReview.playFrom(box.bar);
  });
  paper.addEventListener("pointermove", event => {
    const box = event.pointerType === "mouse" ? barUnder(event) : null, canvas = paper.querySelector(".notation-canvas");
    paper.classList.toggle("on-a-bar", Boolean(box));
    if (!box || !canvas) { pointed.remove(); return; }
    Object.assign(pointed.style, {left: `${box.left}px`, top: `${box.top}px`, width: `${box.right - box.left}px`, height: `${box.bottom - box.top}px`});
    if (pointed.parentNode !== canvas) canvas.append(pointed);
  }, {passive: true});
  paper.addEventListener("pointerleave", () => { paper.classList.remove("on-a-bar"); pointed.remove(); });
  globalThis.addEventListener?.("resize", () => { clearTimeout(resizing); resizing = setTimeout(layOutAgain, 200); }, {passive: true});
  // Page format makes the renderer break systems between pages, never through a system.
  // Printed music is read closer than a screen, so it is smaller, and a little smaller still where that saves pages worth it.
  function printSize(pagesAt) {
    let best = {zoom: PRINT_ZOOMS[0], pages: pagesAt(PRINT_ZOOMS[0])};
    const first = best;
    for (const zoom of PRINT_ZOOMS.slice(1)) {
      if (best.pages < 2) break;
      const pages = pagesAt(zoom);
      if (pages > 0 && pages < best.pages && pages / first.pages <= 0.9 * zoom / first.zoom) best = {zoom, pages};
    }
    return best;
  }
  // The renderer finishes a parsed document before it returns, and the browser waits for no promise before it prints.
  function layOnPages(document, sheet, named) {
    const Renderer = globalThis.opensheetmusicdisplay?.OpenSheetMusicDisplay, {holder, heading, name} = sheet;
    if (typeof Renderer !== "function") throw new Error("renderer unavailable");
    // The heading of the sheet stands in place of the renderer's own title.
    for (const tag of ["work", "movement-title", "credit"]) for (const item of Array.from(document.getElementsByTagName?.(tag) || [])) item.remove();
    const paper = PRINT_PAPER[paperSize.value === "letter" ? "letter" : "a4"];
    const renderer = new Renderer(holder, {backend: "svg", autoResize: false, drawTitle: false, drawPartNames: named,
      pageFormat: `${paper.width}x${paper.height}`, pageBackgroundColor: "#FFFFFF"});
    tempoBesideSection(renderer, document);
    musicalSigns(renderer, document);
      barWords(renderer, document);
      techniques(renderer, document);
    nameGhosts(document);
    renderer.load(document)?.catch?.(() => {});  // a document it cannot read leaves no pages
    longRests(renderer);
    const rules = renderer.EngravingRules || {}, count = () => holder.querySelectorAll("svg").length;
    // The margins are those of the paper. The renderer measures in tenths of a staff space at its own size.
    Object.assign(rules, {PageTopMargin: 1, PageLeftMargin: 1.5, PageRightMargin: 0.5, RenderTitle: true, SheetTitleHeight: 0, TitleBottomDistance: 0});
    let drawn = 0;
    const draw = zoom => {
      const units = millimetres => millimetres * 96 / 25.4 / 10 / zoom;
      rules.TitleTopDistance = units(heading);
      rules.PageBottomMargin = units(PRINT_FOOT);
      renderer.Zoom = drawn = zoom;
      renderer.render();
      return count();
    };
    const {zoom, pages} = printSize(draw);
    if (drawn !== zoom) draw(zoom);
    if (!pages) throw new Error("no pages");
    drawGhosts(holder);
    // Loose sheets are put back in order by what stands at their foot.
    if (pages > 1) Array.from(holder.querySelectorAll("svg")).forEach((svg, index) => {
      const foot = page.createElement("p");
      foot.className = "notation-print-foot";
      foot.textContent = `${name}, page ${index + 1} of ${pages}`;
      svg.parentElement?.append(foot);
    });
    return pages;
  }
  // A printed sheet: the title of the song, what is on the sheet, and its pages. The first page leaves room for both lines.
  function printSheet(what, {start, end}, moved) {
    const sheet = page.createElement("section"), title = page.createElement("h2"), line = page.createElement("p"), holder = page.createElement("div");
    const song = $("recording-title").textContent, long = song.length > 52;
    sheet.className = `notation-print-part${long ? " long-title" : ""}${paperSize.value === "letter" ? " on-letter" : ""}`;
    holder.className = "notation-print-stage";
    title.textContent = song;
    const by = songBy.length > 80 ? `${songBy.slice(0, 79).trimEnd()}…` : songBy;
    line.textContent = `${by && `${by} · `}` + [`${what} (draft)`, start === 1 && end === details.counts.measures ? "" : `${start === end ? `bar ${start}` : `bars ${start} to ${end}`} of ${details.counts.measures}`,
      view.value === "original" ? "without corrections" : ""].filter(Boolean).join(", ") + (moved ? `. ${movedText(moved)}` : "");
    sheet.append(title, line, holder);
    printPages.append(sheet);
    return {holder, heading: long ? 25 : 18, name: `${song}, ${what}`};
  }
  // What the printable pages hold: the music and the paper they were laid out for. ``pressed`` is true from a print button
  // to the next thing the musician does on the page, as the browser may ask for the pages again while its dialog is open.
  let laid = null, pressed = false;
  function onPaper(what) {
    const letter = paperSize.value === "letter", sheet = $("notation-page-size");
    // The browser prints on the paper the pages were laid out for.
    if (sheet) sheet.textContent = `@page { size: ${letter ? "letter" : "A4"} portrait; margin: 10mm; }`;
    page.body?.classList.add("print-pages");
    laid = {what, music: printable, paper: paperSize.value};
  }
  function clearPages() {
    laid = null;
    printPages.replaceChildren();
    page.body?.classList.remove("print-pages");
  }
  function layShownBars() {
    clearPages();
    return layOnPages(new DOMParser().parseFromString(printable.xml, "application/xml"), printSheet(printable.what, printable, printable.moved), !part.value);
  }
  // Ctrl+P and the browser's menu print the same pages as the button.
  function beforePrint() {
    if (!printable || busy || pressed || (laid?.what === "shown" && laid.music === printable && laid.paper === paperSize.value)) return;
    try {
      layShownBars();
      onPaper("shown");
    } catch (_) {
      clearPages();
    }
  }
  async function print(button, what, message, lay, failed) {
    if (!printable || busy) return;
    const focused = page.activeElement === button;
    lock(true);
    printButton.disabled = printParts.disabled = true;
    status(message);
    try {
      const {pages, set} = await lay();
      onPaper(what);
      status(`${set ? `${set} parts on ` : ""}${pages} printable page${pages === 1 ? "" : "s"} ready. Choose "Save as PDF" in the print dialog to keep a PDF.`);
      pressed = true;
      globalThis.print?.();
    } catch (_) {
      clearPages();
      status(failed, true);
    } finally {
      lock(false);
      printButton.disabled = printParts.disabled = !printable;
      if (focused) button.focus?.();
    }
  }
  function printScore() {
    return print(printButton, "shown", "Laying out the shown bars on printable pages…", async () => ({pages: layShownBars()}), "The shown bars could not be laid out on pages. Your browser can still print the notation as shown, and the downloads are unchanged.");
  }
  // Everyone in a band gets a sheet of their own, each under its own title, from one press.
  function printEveryPart() {
    const options = Array.from(part.options).filter(option => option.value);
    return print(printParts, "parts", "Laying out every part…", async () => {
      let pages = 0;
      clearPages();
      for (const [index, option] of options.entries()) {
        status(`Laying out ${option.textContent} (${index + 1} of ${options.length})…`);
        const {document, result} = await partDocument(option.value, printable.start, printable.end);
        // The chosen instrument belongs to the part that is shown; the others are written as they sound.
        const written = option.value === part.value ? instrumentName() : "", moved = written ? octavesIn(result) : 0;
        pages += layOnPages(document, printSheet(writtenName(option.textContent, written), printable, moved), false);
      }
      return {pages, set: options.length};
    }, "The parts could not be laid out on pages. You can still choose a part above and print it, and the downloads are unchanged.");
  }
  printButton.addEventListener("click", printScore);
  printParts.addEventListener("click", printEveryPart);
  for (const kind of ["pointerdown", "keydown"]) globalThis.addEventListener?.(kind, () => { pressed = false; }, {passive: true, capture: true});
  globalThis.addEventListener?.("beforeprint", beforePrint);
  form.addEventListener("submit", render);
  retry.addEventListener("click", open);
  part.addEventListener("change", updateDownloads);
  instrument.addEventListener("change", () => {
    try { globalThis.localStorage?.setItem(instrumentKey(), instrument.value); } catch (_) {}
    updateDownloads();
    show();
  });
  part.addEventListener("change", () => { fitSize(); return show(); });
  zoom.addEventListener("change", () => {
    try { globalThis.localStorage?.setItem(sizeKey(), zoom.value); } catch (_) {}
    return show();
  });
  view.addEventListener("change", show);
  if (match) open();
  else { status("This notation link is not a recording. Return to recordings and open a saved score.", true); renderButton.disabled = retry.disabled = true; }
})();
