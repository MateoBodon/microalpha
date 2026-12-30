// Compare the annual summaries already present in the article. No daily inputs.
(() => {
  const view = document.getElementById("timing-view");
  const table = document.getElementById("period-returns");
  if (!view || !table || view.childElementCount) return;

  const periods = Array.from(table.tBodies[0].rows, tr => {
    const [label, ...cells] = [...tr.cells];
    return {
      year: label.textContent.trim().slice(0, 4),
      n: Number(tr.dataset.sessions),
      values: cells.map(cell => Number(cell.dataset.return))
    };
  });
  if (periods.length !== 9 || periods.some(p =>
    !/^\d{4}$/.test(p.year) || !Number.isInteger(p.n) || p.n < 1 ||
    p.values.length !== 3 || p.values.some(v => !Number.isFinite(v) || v <= -1)
  )) return;

  const signed = value => (value < 0 ? "−" : "+") + Math.abs(value).toFixed(2);
  const annual = (rows, n, k) =>
    100 * Math.expm1(rows.reduce((total, p) => total + Math.log1p(p.values[k]), 0) * 252 / n);
  const panel = document.createElement("section");
  panel.className = "timing";
  panel.setAttribute("aria-label", "Trading schedule and return comparison");
  panel.innerHTML = `
    <fieldset><legend>When to apply the signal</legend>
      <label><input type="radio" name="trade-lag" value="0" checked><span>Next session</span></label>
      <label><input type="radio" name="trade-lag" value="1"><span>Two sessions later</span></label>
    </fieldset>
    <div class="timing-data" role="status" aria-atomic="true">
      <div class="timing-period"></div>
      <div class="timing-number"></div>
      <div class="timing-comparison"></div>
    </div>
    <div class="timing-heading">Return minus the fixed mix</div>
    <div class="timing-unit">Percentage points in each period</div>
    <div class="timing-hint">Select a year to omit it from the annual result.</div>
    <div class="timing-years" role="group" aria-label="Leave one period out"></div>
    <div class="timing-bottom"><span>2025 ends in September</span><button type="button">Include all years</button></div>
  `;

  const rows = panel.querySelector(".timing-years");
  const reset = panel.querySelector(".timing-bottom button");
  let excluded = null;
  function draw() {
    const schedule = Number(panel.querySelector(":checked").value);
    const included = periods.filter(p => p.year !== excluded);
    const sessions = included.reduce((n, p) => n + p.n, 0);
    const strategy = annual(included, sessions, schedule);
    const fixed = annual(included, sessions, 2);
    const change = strategy - fixed;
    const range = excluded ? "Without " + excluded : "All years";
    panel.querySelector(".timing-period").textContent =
      range + " · " + sessions.toLocaleString("en-US") + " sessions";
    const title = panel.querySelector(".timing-number");
    title.textContent = signed(change) + " points a year";
    title.classList.toggle("behind", change < 0);
    panel.querySelector(".timing-comparison").textContent =
      (schedule === 0 ? "Daily rule " : "Delayed rule ") + strategy.toFixed(2) +
      "%  ·  Fixed mix " + fixed.toFixed(2) + "%";
    reset.disabled = !excluded;
    periods.forEach((p,i) => {
      const b = rows.children[i];
      const gap = 100 * (p.values[schedule] - p.values[2]);
      const bar = b.querySelector(".timing-bar");
      // One shared scale in both views, from −6 to +15 points.
      bar.style.left = ((6 + Math.min(0, gap)) * 100 / 21) + "%";
      bar.style.width = (Math.abs(gap) * 100 / 21) + "%";
      bar.classList.toggle("behind", gap < 0);
      b.lastElementChild.textContent = signed(gap);
      b.setAttribute("aria-pressed", String(p.year === excluded));
      b.setAttribute("aria-label", "Omit " + p.year +
        (p.year === "2025" ? " through September" : "") + ", " +
        Math.abs(gap).toFixed(2) + " points " + (gap < 0 ? "below" : "above") + " the fixed mix");
    });
  }
  periods.forEach(p => {
    const b = document.createElement("button");
    b.type = "button";
    b.innerHTML = '<span></span><span class="timing-track" aria-hidden="true"><span class="timing-bar"></span></span><span></span>';
    b.firstElementChild.textContent = p.year;
    b.addEventListener("click", () => {
      excluded = excluded === p.year ? null : p.year;
      draw();
    });
    rows.append(b);
  });
  reset.addEventListener("click", () => {
    const last = periods.findIndex(p => p.year === excluded);
    excluded = null;
    draw();
    if (last >= 0) rows.children[last].focus({preventScroll: true});
  });
  panel.addEventListener("change", draw);
  draw();
  view.append(panel);
  view.hidden = false;

  const download = document.createElement("button");
  download.type = "button";
  download.className = "timing-download";
  download.textContent = "Download period returns (CSV)";
  download.addEventListener("click", () => {
    const lines = ["year,sessions,next_session,two_sessions_after_signal,fixed_mix"];
    periods.forEach(p => lines.push([p.year, p.n, ...p.values].join(",")));
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([lines.join("\r\n") + "\r\n"], {type: "text/csv"}));
    link.download = "microalpha-2017-01-04-to-2025-09-30.csv";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 2000);
  });
  table.insertAdjacentElement("afterend",download);
})();
