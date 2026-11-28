(() => {
  "use strict";
  const state = {
    policy: "certificate-90",
    query: null,
    step: 1,
    reveal: false,
    page: 0,
    tracePage: 0,
    tablePolicy: "certificate-90",
    filter: "all",
    search: "",
  };
  const names = {
    exact: "Exact BMP",
    "alpha-0.25": "Alpha 0.25",
    "alpha-0.50": "Alpha 0.50",
    "alpha-0.75": "Alpha 0.75",
    "alpha-0.90": "Alpha 0.90",
    "alpha-0.95": "Alpha 0.95",
    "alpha-1.00": "Alpha 1.00",
    "certificate-90": "Certificate 90%",
  };
  const $ = (id) => document.getElementById(id);
  const integer = (value) => new Intl.NumberFormat("en-US").format(value);
  const blockCount = (value) =>
    `${integer(value)} ${value === 1 ? "block" : "blocks"}`;
  const percent = (value) => `${(value * 100).toFixed(1)}%`;
  const time = (value) =>
    value < 1e6
      ? `${(value / 1000).toFixed(1)} µs`
      : `${(value / 1e6).toFixed(2)} ms`;
  const escape = (value) =>
    String(value).replace(
      /[&<>"']/g,
      (character) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[character],
    );
  const compact = (value) =>
    value >= 1e6
      ? `${(value / 1e6).toFixed(2)}m`
      : value >= 1000
        ? `${(value / 1000).toFixed(1)}k`
        : integer(value);
  let data,
    trace,
    listeners,
    playTimer,
    traceGeneration = 0;
  const cache = new Map();
  let motion = !matchMedia("(prefers-reduced-motion: reduce)").matches;
  try {
    if (localStorage.getItem("postings-motion") === "off") motion = false;
  } catch {
    /* Session-only preference. */
  }
  document.documentElement.dataset.motion = motion ? "on" : "off";

  function announce(message) {
    $("notice").textContent = message;
    $("notice").hidden = false;
    clearTimeout(announce.timer);
    announce.timer = setTimeout(() => {
      $("notice").hidden = true;
    }, 3000);
  }

  function stop() {
    clearTimeout(playTimer);
    playTimer = null;
    const button = $("trace-play");
    if (button) {
      button.textContent = "Play compressed trace";
      button.setAttribute("aria-pressed", "false");
    }
  }

  function replayCutaway() {
    const node = $("cutaway");
    node.classList.remove("is-playing");
    if (!motion) return;
    requestAnimationFrame(() => node.classList.add("is-playing"));
    clearTimeout(replayCutaway.timer);
    replayCutaway.timer = setTimeout(
      () => node.classList.remove("is-playing"),
      2400,
    );
  }

  function status(message, retry) {
    const node = $("load-status");
    node.replaceChildren(document.createTextNode(message));
    if (retry) {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = "Retry";
      button.addEventListener("click", retry, { once: true });
      node.append(button);
    }
  }

  function controls() {
    $("policy-controls").innerHTML = data.policies
      .map(
        (policy) =>
          `<label class="policy-choice"><input type="radio" name="stopping-policy" value="${policy}" ${policy === state.policy ? "checked" : ""}><span>${names[policy]}</span></label>`,
      )
      .join("");
    $("case-policy").innerHTML = data.policies
      .map(
        (policy) =>
          `<option value="${policy}" ${policy === state.tablePolicy ? "selected" : ""}>${names[policy]}</option>`,
      )
      .join("");
    $("trace-query").innerHTML = data.trace_cases
      .map(
        (row) =>
          `<option value="${escape(row.id)}" ${row.id === state.query ? "selected" : ""}>Query ${escape(row.id)} / ${row.split === "test" ? "held out" : "development"}</option>`,
      )
      .join("");
    $("case-search").value = state.search;
    $("case-outcome").value = state.filter;
    $("app-controls").disabled = false;
  }

  async function getJSON(path) {
    const response = await fetch(path, { cache: "no-cache" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
  }

  async function loadTrace(id) {
    stop();
    const generation = ++traceGeneration;
    trace = null;
    state.reveal = false;
    state.tracePage = 0;
    $("console-body").setAttribute("aria-busy", "true");
    for (const button of [
      "trace-play",
      "trace-prev",
      "trace-next",
      "trace-end",
      "trace-step",
      "export-case",
      "reveal-membership",
      "trace-table-prev",
      "trace-table-next",
    ])
      $(button).disabled = true;
    $("membership-tray").replaceChildren();
    $("trace-table-body").replaceChildren();
    renderTrace.tableKey = null;
    $("skyline").innerHTML =
      '<title id="skyline-title">Loading recorded trace</title><desc id="skyline-description">The previous query’s values have been cleared while this trace loads.</desc>';
    for (const field of [
      "ninth-value",
      "bound-value",
      "case-products",
      "case-overlap",
      "case-time",
      "step-counter",
      "trace-step-value",
    ])
      $(field).textContent = "—";
    $("query-description").textContent =
      `Query ${id} / loading independently checked measurements.`;
    $("stopping-reason").textContent = "Loading this recorded query…";
    const entry = data.trace_cases.find((row) => row.id === id);
    status("Loading the selected numeric trace…");
    try {
      const saved = cache.get(id) || (await getJSON(entry.file));
      if (
        saved.id !== id ||
        !saved.trace?.length ||
        !saved.policies?.[state.policy]
      )
        throw new Error("Invalid trace schema");
      cache.set(id, saved);
      if (generation !== traceGeneration) return;
      trace = saved;
      state.step = saved.policies[state.policy].blocks_scored;
      $("console-body").setAttribute("aria-busy", "false");
      for (const button of [
        "trace-play",
        "trace-prev",
        "trace-next",
        "trace-end",
        "trace-step",
        "export-case",
        "reveal-membership",
      ])
        $(button).disabled = false;
      status("");
      renderTrace();
      caseSummary();
    } catch {
      if (generation !== traceGeneration) return;
      $("console-body").setAttribute("aria-busy", "false");
      $("stopping-reason").textContent =
        "This query’s trace could not load. The aggregate measurements remain available below.";
      status(
        "The trace file could not load. Choose another recorded query or retry.",
        () => loadTrace(id),
      );
    }
  }

  function line(points, x, y) {
    return points
      .map(
        (value, index) =>
          `${index ? "L" : "M"}${x(index).toFixed(2)},${y(value).toFixed(2)}`,
      )
      .join(" ");
  }

  function caseSummary() {
    if (!trace) return;
    const result = trace.policies[state.policy];
    $("case-status").textContent =
      `Loaded query ${trace.id}, ${names[state.policy]}; ${blockCount(result.blocks_scored)} evaluated, ${Math.round(result.overlap * 10)} of the exhaustive top ten retained.`;
  }

  function renderTrace() {
    if (!trace) return;
    const result = trace.policies[state.policy];
    const steps = trace.trace.slice(0, result.blocks_scored);
    state.step = Math.max(1, Math.min(steps.length, state.step));
    const current = steps[state.step - 1];
    const maximum = Math.max(...steps.map((row) => row.bound), 1);
    const x = (index) => 24 + (index / Math.max(steps.length - 1, 1)) * 752;
    const y = (value) => 288 - (value / maximum) * 264;
    const grid = [0.25, 0.5, 0.75, 1]
      .map(
        (ratio) =>
          `<path d="M24 ${y(maximum * ratio)}H776" stroke="#d4dfe1" stroke-width="1"/>`,
      )
      .join("");
    const bound = line(
      steps.map((row) => row.next_bound ?? 0),
      x,
      y,
    );
    const ninth = line(
      steps.map((row) => row.ninth_score ?? 0),
      x,
      y,
    );
    const tenth = line(
      steps.map((row) => row.kth_score ?? 0),
      x,
      y,
    );
    const lonePoints =
      steps.length === 1
        ? `<circle class="single-sample" cx="${x(0)}" cy="${y(current.next_bound ?? 0)}" r="5" fill="#536367"/><circle class="single-sample" cx="${x(0)}" cy="${y(current.kth_score ?? 0)}" r="7" fill="#fbfcfc" stroke="#758b92" stroke-width="2"/>`
        : "";
    const marker = x(state.step - 1);
    $("skyline").innerHTML =
      `<title id="skyline-title">${names[state.policy]} on query ${escape(trace.id)}</title><desc id="skyline-description">${blockCount(steps.length)} evaluated. At step ${state.step}, the ninth score is ${current.ninth_score}, tenth score ${current.kth_score}, and next unseen bound ${current.next_bound ?? "exhausted"}. Exact values follow in the trace table.</desc>${grid}${lonePoints}<path d="${bound}" fill="none" stroke="#536367" stroke-width="2"/><path d="${tenth}" fill="none" stroke="#758b92" stroke-width="2" stroke-dasharray="5 5"/><path d="${ninth}" fill="none" stroke="#6d3042" stroke-width="3"/><path d="M${marker} 16V300" stroke="#6d3042" stroke-width="1" stroke-dasharray="3 4"/><circle cx="${marker}" cy="${y(current.ninth_score ?? 0)}" r="5" fill="#6d3042"/>`;
    $("step-counter").textContent =
      `Block ${integer(state.step)} of ${integer(steps.length)}`;
    $("last-block-label").textContent =
      `${blockCount(steps.length)} at this policy’s stop`;
    $("trace-step").max = steps.length;
    $("trace-step").value = state.step;
    $("trace-step-value").textContent = integer(state.step);
    $("trace-step").setAttribute(
      "aria-valuetext",
      `Block ${state.step} of ${steps.length}; ninth score ${current.ninth_score ?? 0}; next unseen bound ${current.next_bound ?? "exhausted"}`,
    );
    $("trace-prev").disabled = state.step === 1;
    $("trace-next").disabled = state.step === steps.length;
    $("trace-end").disabled = state.step === steps.length;
    $("ninth-value").textContent = integer(current.ninth_score ?? 0);
    $("bound-value").textContent =
      current.next_bound === null ? "Exhausted" : integer(current.next_bound);
    $("policy-name").textContent = names[state.policy];
    $("query-description").textContent =
      `Query ${trace.id} / ${trace.split === "test" ? "held out" : "development"}; ${trace.matched_terms} indexed terms, ${integer(trace.positive_documents)} positive-scoring passages. Trace cases follow the frozen hash order.`;
    let reason;
    if (result.next_bound === null)
      reason = "Every block was evaluated. The returned ten are exact.";
    else if (state.policy === "certificate-90")
      reason = `At the final stop, the ninth score exceeds every unseen block bound. ${result.certified_members} returned memberships are certified.`;
    else if (state.policy === "exact" || state.policy === "alpha-1.00")
      reason =
        "The tenth score exceeds every unseen block bound. All ten memberships are certified.";
    else
      reason =
        "The alpha-adjusted threshold permits an approximate stop. Its observed overlap is checked against exhaustive search below.";
    $("stopping-reason").textContent = reason;
    const exact = new Set(trace.policies.exact.hits.map((hit) => hit.document));
    $("membership-tray").innerHTML = result.hits
      .map((hit, rank) => {
        const certified =
          result.next_bound === null || hit.score > result.next_bound;
        const observed = state.reveal && exact.has(hit.document);
        return `<li class="${certified ? "certified" : ""} ${observed ? "observed-member" : ""}"><span class="rank">${rank + 1}</span><span class="member-id">${integer(hit.document)}</span><small>score ${integer(hit.score)}</small><span class="sr-only">${certified ? ", membership certified" : ", membership not certified by this bound"}${state.reveal ? (exact.has(hit.document) ? ", in exhaustive top ten" : ", outside exhaustive top ten") : ""}</span></li>`;
      })
      .join("");
    $("reveal-membership").textContent = state.reveal
      ? "Hide exhaustive membership"
      : "Reveal exhaustive membership";
    $("reveal-membership").setAttribute("aria-pressed", String(state.reveal));
    $("membership-note").textContent = state.reveal
      ? `Tinted tiles belong to the exhaustive top ten: ${Math.round(result.overlap * 10)} of 10. A plum top edge marks memberships certified at this policy’s final bound. This is the final set, while the left panel can inspect earlier steps.`
      : "A plum top edge marks membership certified at the final stop. Tiles show the final returned set; scores are integer impacts, not probabilities.";
    $("case-products").textContent = integer(result.total_products);
    $("case-overlap").textContent = `${Math.round(result.overlap * 10)} / 10`;
    $("case-time").textContent = time(result.median_elapsed_ns);
    const pages = Math.ceil(steps.length / 50);
    state.tracePage = Math.max(0, Math.min(pages - 1, state.tracePage));
    if (
      renderTrace.tableKey !== `${trace.id}/${state.policy}/${state.tracePage}`
    ) {
      $("trace-table-body").innerHTML = steps
        .slice(state.tracePage * 50, state.tracePage * 50 + 50)
        .map(
          (row, index) =>
            `<tr><td>${integer(state.tracePage * 50 + index + 1)}</td><td>${integer(row.block)}</td><td>${integer(row.bound)}</td><td>${row.next_bound === null ? "Exhausted" : integer(row.next_bound)}</td><td>${integer(row.ninth_score ?? 0)}</td><td>${integer(row.kth_score ?? 0)}</td><td>${integer(row.scoring_products)}</td></tr>`,
        )
        .join("");
      renderTrace.tableKey = `${trace.id}/${state.policy}/${state.tracePage}`;
    }
    $("trace-table-page").textContent =
      `Page ${state.tracePage + 1} of ${pages}`;
    $("trace-table-prev").disabled = state.tracePage === 0;
    $("trace-table-next").disabled = state.tracePage === pages - 1;
  }

  function renderEvidence() {
    const rows = data.summary.metrics;
    const exact = rows.find((row) => row.policy === "exact");
    const maxProducts = Math.max(
      1,
      ...rows.map((row) => row.mean_total_products),
    );
    const minOverlap = Math.min(
      0.9,
      Math.floor(Math.min(...rows.map((row) => row.mean_overlap)) * 10) / 10,
    );
    const x = (value) => 40 + (value / maxProducts) * 580;
    const y = (value) =>
      312 - ((value - minOverlap) / Math.max(1 - minOverlap, 0.1)) * 272;
    const ordered = [...rows].sort(
      (a, b) => a.mean_total_products - b.mean_total_products,
    );
    const path = ordered
      .map(
        (row, index) =>
          `${index ? "L" : "M"}${x(row.mean_total_products)},${y(row.mean_overlap)}`,
      )
      .join(" ");
    $("frontier").innerHTML =
      `<title id="frontier-title">Mean arithmetic products versus mean exact-set overlap</title><desc>Horizontal range zero to ${Math.round(maxProducts)} products. Vertical range ${percent(minOverlap)} to 100% overlap. The certificate uses ${Math.round(rows.find((row) => row.policy === "certificate-90").mean_total_products)} mean products. Individual values are in the comparison list below.</desc><path d="M40 24V312H636" fill="none" stroke="#758b92"/><path d="M40 ${y(0.9)}H636" stroke="#a5b6bb" stroke-dasharray="4 5"/><path d="${path}" fill="none" stroke="#a5b6bb" stroke-width="2"/>${rows.map((row) => (row.policy === "certificate-90" ? `<rect x="${x(row.mean_total_products) - 7}" y="${y(row.mean_overlap) - 7}" width="14" height="14" fill="#6d3042"/>` : `<circle cx="${x(row.mean_total_products)}" cy="${y(row.mean_overlap)}" r="5" fill="#fbfcfc" stroke="#536367" stroke-width="2"/>`)).join("")}`;
    $("frontier-caption").replaceChildren();
    const axes = document.createElement("p");
    axes.textContent = `Horizontal: mean products (0–${compact(maxProducts)}). Vertical: mean overlap (${percent(minOverlap)}–100%). Square: certificate; circles: controls.`;
    $("frontier-caption").append(axes);
    const list = document.createElement("dl");
    list.className = "frontier-values";
    list.innerHTML = rows
      .map(
        (row) =>
          `<div><dt>${names[row.policy]}</dt><dd>${compact(row.mean_total_products)} products / ${percent(row.mean_overlap)}</dd></div>`,
      )
      .join("");
    $("frontier-caption").append(list);
    $("work-bars").innerHTML = rows
      .map(
        (row) =>
          `<div class="work-row"><span>${names[row.policy]}</span><div class="bar-track" aria-hidden="true"><i class="bar-bound" style="width:${(100 * row.mean_bound_products) / maxProducts}%"></i><i class="bar-scoring" style="width:${(100 * row.mean_scoring_products) / maxProducts}%"></i></div><span>${compact(row.mean_total_products)}<span class="sr-only"> products: ${Math.round(row.mean_bound_products)} bounds and ${Math.round(row.mean_scoring_products)} scoring</span></span></div>`,
      )
      .join("");
    const bins = new Array(20).fill(0);
    let undefinedCount = 0,
      noSaving = 0;
    for (const row of data.cases) {
      const baseline = row.measurements.exact.total_products;
      if (!baseline) {
        undefinedCount++;
        continue;
      }
      const saving =
        1 - row.measurements["certificate-90"].total_products / baseline;
      if (saving <= 0) noSaving++;
      bins[Math.min(19, Math.max(0, Math.floor(saving * 20)))]++;
    }
    const maximum = Math.max(...bins, 1);
    $("saving-histogram").innerHTML =
      `<title id="saving-title">Product saving distribution</title><desc>Twenty bins from zero to 100% saving. Counts: ${bins.join(", ")}. ${undefinedCount} queries have zero exact products and undefined relative saving.</desc><path d="M24 208H976" stroke="#758b92"/>${bins.map((count, index) => `<rect x="${24 + index * 47.6}" y="${208 - (count / maximum) * 176}" width="39.6" height="${(count / maximum) * 176}" fill="${index === 0 ? "#6d3042" : "#758b92"}"/>`).join("")}`;
    $("saving-summary").textContent =
      `${noSaving} queries without saving; ${undefinedCount} zero-product denominators. Left: 0%, right: 100%.`;
    const primary = data.summary.primary;
    const saving = primary.vs_exact.relative_reduction;
    const interval = primary.vs_exact.relative_reduction_95;
    $("saving-interval").textContent = interval
      ? `Mean product reduction: ${percent(saving)}; query-paired 95% bootstrap interval ${percent(interval[0])} to ${percent(interval[1])}. This interval is conditional on the fixed 800-query cohort.`
      : "The relative interval is undefined because an exact-product denominator is zero; all absolute measurements remain in the results.";
    $("headline-result").textContent =
      `${primary.certificate_violations} observed certificate violations. ${saving === null ? "Product reduction is undefined." : `${percent(saving)} fewer mean products than exact.`} ${primary.status === "met" ? "The frozen 20% target was met." : primary.status === "inconclusive" ? "The efficiency target is inconclusive." : "The frozen 20% target was not met."}`;
    const alphaSaving =
      primary.vs_development_selected_alpha.relative_reduction;
    $("comparison-details").textContent =
      `Development selected ${names[data.summary.selected_alpha]}. The certificate’s held-out mean-product reduction against that comparator is ${alphaSaving === null ? "undefined" : percent(alphaSaving)}. The primary target was ${primary.status}; uncertainty intervals and all raw repeats are in the numerical results.`;
  }

  function renderTable() {
    if (!data) return;
    const selected = data.cases.filter((row) => {
      const value = row.measurements[state.tablePolicy];
      const baseline = row.measurements.exact.total_products;
      return (
        row.id.includes(state.search.trim()) &&
        (state.filter === "all" ||
          (state.filter === "below" && value.overlap < 0.9) ||
          (state.filter === "no-saving" && value.total_products >= baseline) ||
          (state.filter === "zero-positive" && row.positive_documents === 0))
      );
    });
    const pages = Math.ceil(selected.length / 20);
    state.page = Math.max(0, Math.min(state.page, pages - 1));
    const part = selected.slice(state.page * 20, state.page * 20 + 20);
    $("case-table-body").innerHTML = part
      .map((row) => {
        const value = row.measurements[state.tablePolicy],
          baseline = row.measurements.exact.total_products;
        return `<tr><th scope="row">${escape(row.id)}</th><td>${Math.round(value.overlap * 10)} /10</td><td>${integer(value.total_products)}</td><td>${baseline ? percent(1 - value.total_products / baseline) : "Undefined (0 products)"}</td><td>${integer(value.blocks_scored)}</td><td>${time(value.median_elapsed_ns)}</td></tr>`;
      })
      .join("");
    $("case-count").textContent =
      `${selected.length} of ${data.cases.length} held-out queries / ${names[state.tablePolicy]}`;
    $("page-count").textContent = pages
      ? `Page ${state.page + 1} of ${pages}`
      : "0 queries";
    $("previous-page").disabled = state.page === 0 || !pages;
    $("next-page").disabled = state.page >= pages - 1 || !pages;
    $("empty-cases").hidden = selected.length > 0;
  }

  function resetFilters() {
    state.page = 0;
    state.filter = "all";
    state.search = "";
    $("case-search").value = "";
    $("case-outcome").value = "all";
    renderTable();
  }

  function play() {
    if (playTimer) {
      stop();
      return;
    }
    if (!trace || !motion) {
      announce("Turn motion on to play. The slider remains available.");
      return;
    }
    const end = trace.policies[state.policy].blocks_scored;
    if (state.step === end) state.step = 1;
    const increment = Math.max(1, Math.ceil(end / 60));
    $("trace-play").textContent = "Pause trace";
    $("trace-play").setAttribute("aria-pressed", "true");
    const tick = () => {
      if ($("ui-content").isContentEditable || $("ui-editor-modal").open) {
        stop();
        return;
      }
      state.step = Math.min(end, state.step + increment);
      renderTrace();
      if (state.step < end) playTimer = setTimeout(tick, 90);
      else {
        stop();
        announce("Reached the selected policy’s recorded stopping point.");
      }
    };
    playTimer = setTimeout(tick, 90);
  }

  function bind() {
    listeners?.abort();
    listeners = new AbortController();
    const on = (id, event, handler) =>
      $(id).addEventListener(
        event,
        (event) => {
          if (!$("ui-content").isContentEditable) handler(event);
        },
        { signal: listeners.signal },
      );
    $("motion-toggle").textContent = `Motion ${motion ? "on" : "off"}`;
    $("motion-toggle").setAttribute("aria-pressed", String(motion));
    on("motion-toggle", "click", () => {
      motion = !motion;
      document.documentElement.dataset.motion = motion ? "on" : "off";
      $("motion-toggle").textContent = `Motion ${motion ? "on" : "off"}`;
      $("motion-toggle").setAttribute("aria-pressed", String(motion));
      try {
        localStorage.setItem("postings-motion", motion ? "on" : "off");
      } catch {
        /* Session-only preference. */
      }
      if (!motion) {
        stop();
        $("cutaway").classList.remove("is-playing");
      }
    });
    on("hero-replay", "click", replayCutaway);
    on("trace-query", "change", (event) => {
      state.query = event.target.value;
      loadTrace(state.query);
    });
    on("policy-controls", "change", (event) => {
      if (event.target.name !== "stopping-policy") return;
      state.policy = event.target.value;
      state.tracePage = 0;
      stop();
      if (trace) {
        state.step = trace.policies[state.policy].blocks_scored;
        renderTrace();
        caseSummary();
      }
    });
    on("trace-play", "click", play);
    on("trace-prev", "click", () => {
      stop();
      state.step--;
      renderTrace();
    });
    on("trace-next", "click", () => {
      stop();
      state.step++;
      renderTrace();
    });
    on("trace-end", "click", () => {
      stop();
      state.step = trace.policies[state.policy].blocks_scored;
      renderTrace();
    });
    on("trace-table-prev", "click", () => {
      state.tracePage--;
      renderTrace();
    });
    on("trace-table-next", "click", () => {
      state.tracePage++;
      renderTrace();
    });
    on("trace-step", "input", (event) => {
      stop();
      state.step = Number(event.target.value);
      renderTrace();
    });
    on("reveal-membership", "click", () => {
      state.reveal = !state.reveal;
      renderTrace();
    });
    on("export-case", "click", () => {
      if (!trace) return;
      const content = {
        source: data.repository,
        scope:
          "saved 100k-document quantized-index measurements; exact-set overlap, not relevance",
        query_id: trace.id,
        split: trace.split,
        policy: state.policy,
        measurement: trace.policies[state.policy],
      };
      const url = URL.createObjectURL(
        new Blob([JSON.stringify(content, null, 2)], {
          type: "application/json",
        }),
      );
      const link = document.createElement("a");
      link.href = url;
      link.download = `postings-query-${trace.id}-${state.policy}.json`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1500);
      announce("The numeric JSON download was requested.");
    });
    on("case-search", "input", (event) => {
      state.search = event.target.value;
      state.page = 0;
      renderTable();
    });
    on("case-policy", "change", (event) => {
      state.tablePolicy = event.target.value;
      state.page = 0;
      renderTable();
    });
    on("case-outcome", "change", (event) => {
      state.filter = event.target.value;
      state.page = 0;
      renderTable();
    });
    on("reset-filters", "click", resetFilters);
    on("empty-reset", "click", resetFilters);
    on("previous-page", "click", () => {
      state.page--;
      renderTable();
    });
    on("next-page", "click", () => {
      state.page++;
      renderTable();
    });
  }

  async function load() {
    status("Loading verified numeric results…");
    try {
      data = await getJSON("data.json");
      if (
        data.cases.length !== 800 ||
        data.trace_cases.length !== 8 ||
        data.policies.length !== 8
      )
        throw new Error("Incomplete study data");
      state.query ||= data.trace_cases.find((row) => row.split === "test").id;
      if ($("ui-content").isContentEditable) return;
      controls();
      renderEvidence();
      renderTable();
      await loadTrace(state.query);
    } catch {
      status(
        "The numeric results could not load. The study’s method and source links remain readable.",
        load,
      );
    }
  }

  document.addEventListener("ui-content-restored", () => {
    stop();
    bind();
    if (data && !$("ui-content").isContentEditable) {
      controls();
      renderEvidence();
      renderTable();
      if (trace) renderTrace();
      else loadTrace(state.query);
    }
  });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) stop();
  });
  function textLayout() {
    const scale =
      Number.parseFloat(
        getComputedStyle(document.documentElement).getPropertyValue(
          "--font-scale",
        ),
      ) || 1;
    document.documentElement.dataset.largeText = String(scale >= 1.5);
  }
  document.addEventListener("postings-font-scale", textLayout);
  textLayout();
  if (matchMedia("(pointer:fine)").matches) {
    const dot = document.querySelector(".cur-dot");
    const ring = document.querySelector(".cur-ring");
    let x = 0,
      y = 0,
      ringX = 0,
      ringY = 0,
      cursorFrame,
      idle,
      ringRadius = 12;
    const positionCursor = () => {
      ringX += (x - ringX) * (motion ? 0.22 : 1);
      ringY += (y - ringY) * (motion ? 0.22 : 1);
      dot.style.transform = `translate(${x - 3}px,${y - 3}px)`;
      ring.style.transform = `translate(${ringX - ringRadius}px,${ringY - ringRadius}px)`;
      if (document.body.classList.contains("cur-on"))
        cursorFrame = requestAnimationFrame(positionCursor);
    };
    document.addEventListener(
      "pointermove",
      (event) => {
        x = event.clientX;
        y = event.clientY;
        const hot = Boolean(
          event.target.closest("button,a,input,select,summary"),
        );
        ring.classList.toggle("hot", hot);
        ringRadius = hot ? 18 : 12;
        if (!document.body.classList.contains("cur-on")) {
          ringX = x;
          ringY = y;
          document.body.classList.add("cur-on");
          positionCursor();
        }
        clearTimeout(idle);
        idle = setTimeout(() => {
          document.body.classList.remove("cur-on");
          cancelAnimationFrame(cursorFrame);
        }, 2200);
      },
      { passive: true },
    );
    document.addEventListener("pointerleave", () => {
      document.body.classList.remove("cur-on");
      cancelAnimationFrame(cursorFrame);
    });
  }
  bind();
  replayCutaway();
  load();
})();
