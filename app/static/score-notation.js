/* Render only PopEx's own saved MusicXML, locally and without changing it. */
(() => {
  "use strict";
  const page = document;
  const $ = id => page.getElementById(id);
  const form = $("notation-controls"), view = $("notation-view"), part = $("notation-part");
  const from = $("notation-from"), through = $("notation-through"), zoom = $("notation-zoom");
  const renderButton = $("notation-render"), retry = $("notation-retry"), paper = $("notation-paper");
  const printButton = $("notation-print"), paperSize = $("notation-paper-size"), printPages = $("notation-print-pages");
  const match = /^\/jobs\/([a-f0-9]{32})\/notation$/.exec(location.pathname);
  let details = null, recording = null, busy = false, initialized = false, restoreFocus = null, printable = null;
  const PRINT_ZOOM = 0.6;
  // Tempo-mark shift in the renderer's units (its default is -6) that clears a section mark at bar 1.
  const TEMPO_BESIDE_SECTION_SHIFT = 3;
  // Letter paper where it is the usual size; A4 elsewhere.
  if (/^(en-US|en-CA|es-MX|fr-CA|en-PH)$/i.test(navigator.language || "")) paperSize.value = "letter";
  const audioReview = globalThis.PopexNotationAudio ? new globalThis.PopexNotationAudio.Review() : null;
  const text = (value, fallback = "") => typeof value === "string" ? value.slice(0, 400) : fallback;
  function status(message, error = false) {
    $("notation-status").textContent = message;
    $("notation-status").dataset.error = String(error);
  }
  function lock(value) {
    if (value) {
      const active = document.activeElement;
      restoreFocus = active && (form.contains(active) || active === retry) ? active : null;
    }
    busy = value;
    for (const control of form.elements) control.disabled = value;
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
  function endpoint(kind, selectedView = view.value, selectedPart = part.value) {
    const base = `/api/jobs/${match[1]}/score/saved`;
    const query = new URLSearchParams({view: selectedView === "original" ? "original" : "corrected"});
    if (kind === "details") { query.set("includeMeasures", "false"); query.set("includeMeasureTiming", "true"); }
    else {
      query.set("format", kind);
      if (kind === "musicxml" && selectedPart) query.set("part", selectedPart);
    }
    return `${base}${kind === "details" ? "" : "/download"}?${query}`;
  }
  async function response(url) {
    const result = await fetch(url, {cache: "no-store", credentials: "same-origin", mode: "same-origin", redirect: "error", signal: AbortSignal.timeout(30000)});
    if (!result.ok) throw new Error("The saved score could not be loaded. Return to recordings to check its status, or retry.");
    return result;
  }
  async function boundedXml(result) {
    const limit = 8 * 1024 * 1024;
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
  async function metadata() {
    const [job, saved] = await Promise.all([
      response(`/api/jobs/${match[1]}`).then(r => r.json()),
      response(endpoint("details")).then(r => r.json()),
    ]);
    if (!saved || saved.available !== true || !Number.isInteger(saved.counts?.measures) || saved.counts.measures < 1) throw new Error("Build a saved draft score from recordings before opening notation.");
    details = saved;
    recording = job;
    $("recording-title").textContent = text(job.title, "Recording") + " · draft notation";
    const version = [text(job.version?.label), text(job.version?.kind)].filter(Boolean).join(" · ");
    $("recording-identity").textContent = `Recording ${match[1]}${version ? " · " + version : ""} · saved ${text(saved.createdAt, "at an unknown time")} · ${saved.counts.measures} bars`;
    const selection = part.value;
    part.replaceChildren(new Option("Full score", ""));
    for (const item of Array.isArray(saved.exportParts) ? saved.exportParts.slice(0, 64) : []) {
      if (item && typeof item.id === "string" && /^[A-Za-z0-9_-]{1,64}$/.test(item.id)) part.add(new Option(text(item.name, item.id), item.id));
    }
    const partExists = Array.from(part.options).some(option => option.value === selection);
    part.value = partExists ? selection : "";
    from.max = through.max = String(saved.counts.measures);
    if (!initialized) {
      through.value = String(Math.min(128, saved.counts.measures));
      const asked = /^(\d{1,5})-(\d{1,5})$/.exec(new URLSearchParams(location.search).get("bars") || "");
      if (asked) {
        const first = Math.max(1, Math.min(Number(asked[1]), saved.counts.measures));
        const last = Math.max(first, Math.min(Number(asked[2]), saved.counts.measures, first + 127));
        from.value = String(first); through.value = String(last);
      }
      initialized = true;
    }
    showSections(saved.sections);
    const warnings = $("notation-warning-list");
    warnings.replaceChildren();
    const messages = Array.isArray(saved.warnings) ? saved.warnings.slice(0, 32).map(value => text(value)).filter(Boolean) : [];
    if (saved.stale === true) messages.unshift("This saved draft is out of date. It remains readable; rebuild from recordings if you want the newer evidence.");
    for (const message of messages) { const item = document.createElement("li"); item.textContent = message; warnings.append(item); }
    $("notation-warnings").hidden = messages.length === 0;
    updateDownloads();
    if (!partExists) throw new Error("That part no longer exists in this view. Choose an available part or the full score, then render again.");
  }
  function showSections(value) {
    const nav = $("notation-sections"), list = $("notation-section-list");
    list.replaceChildren();
    const items = value && Array.isArray(value.sections) ? value.sections.slice(0, 64) : [];
    $("notation-sections-note").textContent = value ? text(value.explanation) : "";
    for (const item of items) {
      if (!item || !/^(?:[A-Z]|Z\d{1,2})$/.test(item.label) || !Number.isInteger(item.startMeasure) || !Number.isInteger(item.endMeasure)) continue;
      const first = item.startMeasure + 1, last = Math.min(item.endMeasure, first + 127);
      const button = document.createElement("button");
      button.type = "button";
      button.className = "notation-section";
      button.dataset.label = item.label.slice(0, 1);
      const heard = text(item.heardText);
      const given = text(item.name).slice(0, 40);
      button.textContent = `${given ? given + " (" + item.label + ")" : item.label} · bars ${first}-${item.endMeasure}${heard ? " · " + heard : ""}`;
      button.addEventListener("click", () => {
        if (busy) return;
        from.value = String(first); through.value = String(last);
        form.requestSubmit();
      });
      const entry = document.createElement("li");
      entry.append(button);
      list.append(entry);
    }
    nav.hidden = list.children.length === 0;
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
  function keepBars(xml, start, end) {
    const merge = (into, from) => {
      for (const child of Array.from(from.children)) {
        const same = Array.from(into.children).find(item => item.localName === child.localName && item.getAttribute("number") === child.getAttribute("number"));
        if (same) same.replaceWith(child.cloneNode(true)); else into.append(child.cloneNode(true));
      }
    };
    if (typeof xml.getElementsByTagName !== "function") return;
    for (const partElement of Array.from(xml.getElementsByTagName("part"))) {
      let carried = null;
      for (const measure of Array.from(partElement.children).filter(item => item.localName === "measure")) {
        const number = Number(measure.getAttribute("number"));
        const attributes = Array.from(measure.children).find(item => item.localName === "attributes");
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
    status("Loading saved-score information…");
    try { await metadata(); status("Choose a score view, part and bar range, then Render notation."); }
    catch (error) { details = null; status(text(error.message, "Score information could not be loaded. Retry or return to recordings."), true); }
    finally { lock(false); renderButton.disabled = !details; }
  }
  async function render(event) {
    event.preventDefault();
    if (busy || !match || !form.reportValidity()) return;
    const start = Number(from.value), end = Number(through.value);
    if (!Number.isInteger(start) || !Number.isInteger(end) || start < 1 || end < start || end - start >= 128) { status("Choose a range of 1 to 128 bars, with the end at or after the start.", true); return; }
    lock(true);
    status("Loading and rendering the saved MusicXML locally…");
    const stage = document.createElement("div");
    stage.className = "notation-stage";
    paper.append(stage);
    try {
      await metadata();
      if (end > details.counts.measures) throw new Error("That bar range no longer exists. Choose bars within the latest saved score.");
      const result = await response(endpoint("musicxml"));
      if (result.headers.get("X-PopEx-Score-Created-At") !== details.createdAt
          || result.headers.get("X-PopEx-Correction-Revision") !== String(details.corrections?.revision)
          || result.headers.get("X-PopEx-Score-View") !== view.value) throw new Error("The score changed while loading. Render again to use the latest saved score and corrections.");
      const xml = await boundedXml(result);
      if (/<!DOCTYPE|<!ENTITY/i.test(xml)) throw new Error("This notation document contains unsupported declarations. Use the MusicXML download instead.");
      const document = new DOMParser().parseFromString(xml, "application/xml");
      if (document.documentElement.localName !== "score-partwise" || document.querySelector("parsererror")) throw new Error("The MusicXML could not be read. Its saved source and downloads are unchanged.");
      if (document.querySelectorAll("note").length > 20000) throw new Error("This score has too many notes for the browser view. Select an individual part or use the complete download.");
      // The renderer drops directions (section marks, words) on the first bar
      // of a partial range, so load only the chosen bars, carrying the clef,
      // key and time forward. Bar numbers stay those of the full score.
      keepBars(document, start, end);
      const Renderer = globalThis.opensheetmusicdisplay?.OpenSheetMusicDisplay;
      if (typeof Renderer !== "function") throw new Error("The local notation renderer is unavailable. Reload this page or use the MusicXML download.");
      const renderer = new Renderer(stage, {backend: "svg", autoResize: false, drawTitle: false, disableCursor: false, followCursor: false,
        cursorsOptions: [{type: 3, color: "#205f47", alpha: 0.18, follow: false}]});
      tempoBesideSection(renderer, document);
      await renderer.load(document);
      // The renderer resets its zoom when it loads a document, so set it afterwards.
      renderer.Zoom = Number(zoom.value);
      renderer.render();
      if (!stage.querySelector("svg")) throw new Error("No notation was rendered. Try another part or download the MusicXML.");
      stage.className = "notation-canvas";
      paper.replaceChildren(stage);
      if (audioReview) {
        const source = Array.isArray(recording?.files) ? recording.files.find(file => file?.kind === "analysis") : null;
        try {
          audioReview.setScore({jobId: match[1], sourceUrl: source?.preview_url, start, end, measures: details.measureTiming}, globalThis.PopexNotationAudio.measureCue(renderer, start - 1));
        } catch (_) {
          $("notation-audio-controls").disabled = true;
          $("notation-audio").hidden = true;
          try { audioReview.stop(false); $("notation-audio").pause(); $("notation-audio").removeAttribute("src"); } catch (_) {}
          $("notation-audio-status").textContent = "Recording review is unavailable. The notation and downloads remain usable.";
        }
      }
      printable = new XMLSerializer().serializeToString(document);
      printPages.replaceChildren();
      page.body?.classList.remove("print-pages");
      printButton.disabled = false;
      const label = part.options[part.selectedIndex]?.textContent || "Full score";
      $("notation-rendered").textContent = `${label} · ${view.value === "original" ? "original prediction" : "with corrections"} · bars ${start}-${end} of ${details.counts.measures} · correction revision ${details.corrections?.revision ?? 0}`;
      status("Notation rendered locally. Review the transcription warnings and check it by ear.");
    } catch (error) {
      stage.remove();
      status(text(error.message, "Notation could not be rendered. Retry or use the MusicXML download.") + " Any previous render remains shown; saved files and corrections are unchanged.", true);
    } finally { lock(false); renderButton.disabled = !details; }
  }
  async function printScore() {
    if (!printable || busy) return;
    const Renderer = globalThis.opensheetmusicdisplay?.OpenSheetMusicDisplay;
    printButton.disabled = true;
    status("Laying out the shown bars on printable pages…");
    try {
      if (typeof Renderer !== "function") throw new Error("renderer unavailable");
      const holder = page.createElement("div");
      holder.className = "notation-print-stage";
      printPages.replaceChildren(holder);
      // Page format makes the renderer break systems between pages, never through a system.
      const renderer = new Renderer(holder, {backend: "svg", autoResize: false, drawTitle: false,
        pageFormat: paperSize.value === "letter" ? "Letter_P" : "A4_P", pageBackgroundColor: "#FFFFFF"});
      // Printed music is read closer than a screen, so pages use a smaller size to fit more bars per system.
      const printed = new DOMParser().parseFromString(printable, "application/xml");
      tempoBesideSection(renderer, printed);
      await renderer.load(printed);
      renderer.Zoom = PRINT_ZOOM;
      renderer.render();
      const pages = holder.querySelectorAll("svg").length;
      if (!pages) throw new Error("no pages");
      // The browser prints on the paper the pages were laid out for, and the
      // first page leaves room for the title line on both paper sizes.
      const letter = paperSize.value === "letter", sheet = $("notation-page-size");
      if (sheet) sheet.textContent = `@page { size: ${letter ? "letter" : "A4"} portrait; margin: 10mm; }`;
      page.body?.classList.remove("paper-a4", "paper-letter");
      page.body?.classList.add(letter ? "paper-letter" : "paper-a4");
      page.body?.classList.add("print-pages");
      status(`${pages} printable page${pages === 1 ? "" : "s"} ready. Choose "Save as PDF" in the print dialog to keep a PDF.`);
      globalThis.print?.();
    } catch (_) {
      printPages.replaceChildren();
      page.body?.classList.remove("print-pages");
      status("The shown bars could not be laid out on pages. Your browser can still print the notation as shown, and the downloads are unchanged.", true);
    } finally { printButton.disabled = !printable; }
  }
  printButton.addEventListener("click", printScore);
  form.addEventListener("submit", render);
  retry.addEventListener("click", reload);
  view.addEventListener("change", reload);
  part.addEventListener("change", () => { updateDownloads(); status("Selection changed. Press Render notation to update the displayed score."); });
  for (const control of [from, through, zoom]) control.addEventListener("change", () => status("Selection changed. Press Render notation to update the displayed score."));
  if (match) reload();
  else { status("This notation link is not a recording. Return to recordings and open a saved score.", true); renderButton.disabled = retry.disabled = true; }
})();
