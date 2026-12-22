// GitHub Pages only. The normal browser UI still talks to FastAPI.
// Only explicitly selected synthetic scenarios can reach the live gateway.
window.claimDemo = (() => {
  const { seeds, policies, recording } = window.demoData;
  const rows = structuredClone(seeds);
  const el = (id) => document.getElementById(id);
  const now = () => new Date().toISOString();
  const mira = rows.find((row) => row.name === "Mira Das");
  const paymentRef = (c) => "PAY-" + String(c.id).padStart(5, "0");
  let guiding = false;

  function metrics() {
    const count = (condition) => rows.filter(condition).length;
    return {
      total: rows.length,
      ready: count((c) => c.status === "Ready"),
      exceptions: count((c) => ["Waiting", "Exception"].includes(c.status)),
      approved: count((c) => c.status === "Approved"),
      settled: rows.reduce(
        (n, c) => n + (c.status === "Settled" ? c.net : 0),
        0,
      ),
      ai_runs: count((c) => c.ai),
      fallbacks: 0,
      first_pass: count((c) => c.events[0].detail.startsWith("Ready")),
      avg_ms: +(
        rows.reduce((n, c) => n + c.duration_ms, 0) / rows.length
      ).toFixed(1),
    };
  }

  async function readDocument(file) {
    if (file.size > 1000000) throw Error("Choose a file up to 1 MB.");
    if (/\.txt$/i.test(file.name)) return file.text();
    if (!/\.pdf$/i.test(file.name))
      throw Error("Choose a text PDF or TXT file.");
    const pdf = await import("./pdf.min.mjs");
    pdf.GlobalWorkerOptions.workerSrc = new URL(
      "./pdf.worker.min.mjs",
      location.href,
    ).href;
    const job = pdf.getDocument({
      data: new Uint8Array(await file.arrayBuffer()),
      isEvalSupported: false,
    });
    try {
      const doc = await job.promise;
      if (doc.numPages > 3) throw Error();
      const pages = [];
      for (let i = 1; i <= doc.numPages; i++) {
        const page = await doc.getPage(i);
        const content = await page.getTextContent();
        pages.push(
          content.items
            .map((item) => (item.str ?? "") + (item.hasEOL ? "\n" : ""))
            .join(""),
        );
      }
      return pages.join("\n");
    } catch {
      throw Error("Choose an unencrypted text PDF of up to three pages.");
    } finally {
      await job.destroy();
    }
  }

  // Labelled fields and mandatory gates correspond to claims/flow.py.
  const rules = {
    policy: /^MC-\d{4}$/i,
    "loss date": /^\d{4}-\d\d-\d\d$/,
    invoice: /^INV-[A-Z0-9-]{2,20}$/i,
    amount: /^[1-9]\d{0,7}$/,
    incident: /^(collision|glass|flood|theft)$/i,
    report: /^FIR-\d{3,10}$/i,
  };
  function assess(document, id) {
    const start = performance.now(),
      fields = {},
      flags = [],
      trace = [];
    const step = (stage, detail) => trace.push({ stage, detail });
    const lines = document.split(/\r?\n/);
    for (const [key, pattern] of Object.entries(rules)) {
      const labels = lines.filter(
        (l) => l.split(":")[0].trim().toLowerCase() === key && l.includes(":"),
      );
      const value = labels[0]?.slice(labels[0].indexOf(":") + 1).trim();
      if (labels.length === 1 && pattern.test(value)) {
        fields[key] =
          key === "amount"
            ? Number(value)
            : key === "incident"
              ? value.toLowerCase()
              : value.toUpperCase();
      } else if (key !== "report" || labels.length)
        flags.push("Missing, ambiguous or invalid " + key);
    }
    step(
      "Document extraction",
      Object.keys(fields).length + " verified fields • label parser",
    );
    const policy = policies[fields.policy];
    const [name, limit, deductible] = policy || ["Unmatched policy", 0, 0];
    let net = 0;
    if (!policy) flags.push("Policy not found");
    else if (fields.amount) {
      if (fields.amount > limit) flags.push("Above policy limit");
      else if (fields.amount <= deductible)
        flags.push("At or below deductible");
      else net = fields.amount - deductible;
    }
    const day = fields["loss date"],
      date = new Date(day + "T00:00:00Z");
    if (isNaN(date.getTime()) || date.toISOString().slice(0, 10) !== day)
      flags.push("Invalid loss date");
    else if (date.getUTCFullYear() !== 2026)
      flags.push("Outside policy period");
    step(
      "Policy lookup",
      policy
        ? name +
            " • limit " +
            money(limit) +
            " • deductible " +
            money(deductible)
        : "No matching record",
    );
    const theft = fields.incident === "theft";
    step(
      "Investigation plan",
      (theft ? "Police report" : "Invoice history") + " • rules",
    );
    if (theft && !fields.report) flags.push("Theft requires a police report");
    if (
      fields.invoice &&
      rows.some(
        (c) =>
          c.id !== id &&
          c.status !== "Declined" &&
          c.fields.invoice === fields.invoice,
      )
    )
      flags.push("Invoice already on file");
    if (fields.amount > 50000) flags.push("Specialist assessment required");
    step(
      "Mandatory controls",
      "Invoice history, theft evidence and escalation threshold checked",
    );
    const status = flags.length ? "Exception" : "Ready";
    step("Human handoff", status + " • template");
    return {
      fields,
      flags,
      trace,
      net,
      name,
      status,
      route: status,
      document,
      ai: false,
      failed: false,
      duration_ms: +(performance.now() - start).toFixed(2),
      note: flags.length
        ? "Review the flagged evidence before proceeding."
        : "Source fields and policy checks passed. Confirm the invoice and deductible.",
    };
  }

  function record(c, action, detail, draft) {
    c.version++;
    c.events.push({ at: now(), action, detail });
    if (draft) c.outbox.push({ at: now(), text: draft });
    return c;
  }
  function submit(text, previous) {
    const document = text.trim();
    if (
      document.length < 5 ||
      document.length > 5000 ||
      document.includes("\0")
    )
      throw Error(
        "Use 5–5,000 readable characters. Scanned images are unsupported.",
      );
    const c = previous || {
      id: rows[0].id + 1,
      events: [],
      outbox: [],
      version: 0,
      revisions: [],
    };
    const result = assess(document, c.id);
    if (previous) c.revisions.push({ document: c.document });
    else rows.unshift(c);
    Object.assign(c, result);
    return record(
      c,
      previous ? "Reprocessed" : "Submitted",
      c.status + " • " + (c.flags.join("; ") || "Checks passed"),
    );
  }
  async function request(path, body) {
    if (path === "cases" && !body)
      return { cases: structuredClone(rows), metrics: metrics() };
    if (path === "cases") return submit(body.document);
    if (path === "upload") return submit(await readDocument(body.get("file")));
    const [, key, operation] = path.split("/");
    const c = rows.find(
      (x) => x.id === (path === "register" ? body.id : Number(key)),
    );
    if (!c) throw Error("Unknown case.");
    if (path === "register") {
      if (c.net !== body.amount || !["Approved", "Settled"].includes(c.status))
        throw Error("Approval and exact amount required.");
      if (c.status === "Settled") return c;
      if (
        rows.some(
          (x) =>
            x.status === "Settled" && x.fields.invoice === c.fields.invoice,
        )
      )
        throw Error("Invoice already settled.");
      c.status = "Settled";
      return record(
        c,
        c.status,
        "Demo register • " + paymentRef(c) + " • " + money(c.net),
        "Simulated payment recorded. Reference " + paymentRef(c) + ".",
      );
    }
    if (body.version !== c.version)
      throw Error("Case changed. Refresh the queue.");
    if (operation === "revise" && ["Waiting", "Exception"].includes(c.status))
      return submit(body.document, c);
    if (operation !== "review" || !["Ready", "Exception"].includes(c.status))
      throw Error("Review unavailable.");
    const reason = body.reason.trim();
    if (reason.length < 5 || reason.length > 400)
      throw Error("Enter a reason of 5–400 characters.");
    if (
      body.action === "approve" &&
      c.status === "Ready" &&
      !c.flags.length &&
      c.net > 0
    ) {
      if (
        rows.some(
          (x) =>
            x.id !== c.id &&
            x.fields.invoice === c.fields.invoice &&
            (["Approved", "Settled"].includes(x.status) ||
              (x.id < c.id && x.status !== "Declined")),
        )
      )
        throw Error("Duplicate invoice.");
      c.status = "Approved";
      return record(
        c,
        c.status,
        reason,
        "Review completed. Simulated payment queued.",
      );
    }
    if (body.action === "request" || body.action === "decline") {
      c.status = body.action === "request" ? "Waiting" : "Declined";
      return record(
        c,
        c.status,
        reason,
        (c.status === "Waiting"
          ? "Additional evidence requested. "
          : "Declined after review. ") + reason,
      );
    }
    throw Error("Resolve all exceptions first.");
  }

  const prompts = {
    Exception: [
      "1 of 4 · Check the evidence",
      "Theft requires a police report. Request it from Mira or inspect her file first.",
      "Request evidence",
      "request",
    ],
    Waiting: [
      "2 of 4 · Review the new evidence",
      "The simulated reply includes FIR-1234. Check the added line and process the case again.",
      "Add report",
      "revise",
    ],
    Ready: [
      "3 of 4 · Make the decision",
      "The checks passed. Verify the ₹23,000 bill and ₹1,000 deductible before approving.",
      "Review approval",
      "approve",
    ],
    Approved: [
      "4 of 4 · Record settlement",
      "Post the approved ₹22,000 to the simulated register. No money moves.",
      "Record payment",
      "post",
    ],
    Settled: [
      "Walkthrough complete",
      "Mira’s payment is recorded. Check the outbox for the simulated notifications.",
      "Open outbox",
    ],
    Declined: [
      "Review complete",
      "The claim was declined. The outbox contains your explanation.",
      "Open outbox",
    ],
  };
  function updateGuide() {
    if (!guiding) return;
    const [title, hint, cta] = prompts[mira.status];
    el("guide-label").textContent = title;
    el("hint").textContent = hint;
    el("tour").textContent = cta;
  }
  el("tour").onclick = () => {
    const start = !guiding;
    guiding = true;
    reset();
    selected = mira.id;
    render();
    updateGuide();
    document.querySelector(".sel")?.scrollIntoView({ block: "nearest" });
    const action = prompts[mira.status][3];
    if (!action) {
      guiding = false;
      view = "outbox";
      render();
      el("tour").textContent = "View case";
    } else if (!start) modal(action);
    else if (innerWidth <= 980) el("guide").scrollIntoView({ block: "start" });
  };
  function prepareForm(action, c) {
    const box = el("body");
    box.querySelector('[name="ai"]')?.closest("label").remove();
    if (action === "new") {
      box.insertAdjacentHTML(
        "beforeend",
        '<p>Rules only. Files stay in this tab. <a href="./repair.pdf" download>Download sample PDF</a></p>',
      );
    }
    if (!guiding || c?.id !== mira.id) return;
    if (action === "revise" && mira.status === "Waiting" && !mira.fields.report)
      box.querySelector("textarea").value += "\nReport: FIR-1234";
    if (action === "request")
      box.querySelector("textarea").value =
        "Please supply the police report number for this theft.";
    if (action === "approve")
      box.querySelector("textarea").value =
        "Reviewed the invoice, report number and deductible.";
  }
  function inspect(title, html) {
    el("inspector-title").textContent = title;
    el("inspect-body").innerHTML = html;
    el("inspector").showModal();
  }
  el("dismiss").onclick = () => el("inspector").close();
  el("ledger").onclick = () =>
    inspect(
      "Finance register",
      "<p>Simulated payments in this session</p>" +
        rows
          .filter((c) => c.status === "Settled")
          .map((c) =>
            line(paymentRef(c) + " · " + c.fields.invoice, money(c.net)),
          )
          .join(""),
    );
  el("trace").onclick = () =>
    inspect(
      "Recorded AI run",
      '<p>This is a saved LangGraph run using Qwen3 4B on a fictional <a href="./repair.pdf" target="_blank" rel="noopener">repair invoice ↗</a>. Your claims use browser rules. No live model runs here.</p>' +
        line("Claimed", money(recording.fields.amount)) +
        line("Net estimate", money(recording.net)) +
        recording.trace
          .map(
            (x, i) =>
              '<div class="step"><span class="avatar blue">' +
              (i + 1) +
              "</span><div><b>" +
              escapeHTML(x.stage) +
              "</b><p>" +
              escapeHTML(x.detail) +
              "</p></div></div>",
          )
          .join("") +
        "<h3>AI reviewer brief</h3><p>" +
        escapeHTML(recording.note) +
        "</p>" +
        line(
          "Time on local machine",
          (recording.duration_ms / 1000).toFixed(1) + " seconds",
        ),
    );
  if (window.demoData.gateway) {
    el("trace").textContent = "Run live AI";
    el("trace").classList.add("primary");
    el("trace").onclick = () => {
      inspect(
        "Run a live claim",
        "<p>Choose a fictional scenario. Only the options below go to n8n, LangGraph and Qwen. Documents and reviewer notes stay in your browser.</p>" +
          '<form id="scenario"><label>Incident <select name="incident"><option value="collision">Collision</option><option value="theft">Theft</option><option value="flood">Flood</option><option value="glass">Glass</option></select></label>' +
          '<label>Claim amount in whole rupees<input name="amount" required type="number" value="18500" min="3000" max="140000" step="1"></label>' +
          '<label><input name="duplicate" type="checkbox"> Simulate a duplicate invoice</label>' +
          '<label id="proof" hidden><input name="report" type="checkbox"> Include police report</label>' +
          '<button type="submit" class="primary">Run agents</button><p role="status" id="run-status">Free hosting may take a minute to wake up.</p></form>',
      );
      const form = el("scenario");
      form.elements.incident.onchange = () => {
        el("proof").hidden = form.elements.incident.value !== "theft";
      };
      form.onsubmit = async (e) => {
        e.preventDefault();
        const input = new FormData(form),
          submitter = form.querySelector("button");
        const params = {
          incident: input.get("incident"),
          amount: Number(input.get("amount")),
          duplicate: input.has("duplicate"),
          report: input.get("incident") === "theft" && input.has("report"),
        };
        const status = el("run-status");
        submitter.disabled = true;
        const start = Date.now();
        const waiting = () => {
          status.textContent =
            "Running the live workflow… " +
            Math.floor((Date.now() - start) / 1000) +
            "s. The case will appear in your queue.";
        };
        waiting();
        const ticker = setInterval(waiting, 1000);
        try {
          const r = await fetch(window.demoData.gateway + "/run", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(params),
            signal: AbortSignal.timeout(220000),
            credentials: "omit",
            referrerPolicy: "no-referrer",
          });
          if (!r.ok)
            throw Error(
              r.status === 429
                ? "The free demo is busy or at capacity. Try again later."
                : "Live AI unavailable. Please retry shortly.",
            );
          const {
            result: c,
            execution,
            queue,
            model,
            duration_ms,
          } = await r.json();
          if (
            !c.ai ||
            c.failed ||
            !["Ready", "Exception"].includes(c.route) ||
            !Number.isFinite(c.net) ||
            !Number.isFinite(c.fields.amount) ||
            !Array.isArray(c.trace) ||
            !Array.isArray(c.flags)
          )
            throw Error("Incomplete AI result. Please retry.");
          const caseData = {
            ...c,
            id: rows[0].id + 1,
            version: 0,
            events: [],
            revisions: [],
            outbox: [],
            status: c.route,
            duration_ms,
            cloud: true,
          };
          caseData.trace.unshift({
            stage: "n8n intake",
            detail: "Execution #" + execution + " • " + model,
          });
          caseData.trace.push({
            stage: "n8n handoff",
            detail: queue + " • " + (duration_ms / 1000).toFixed(1) + " s",
          });
          record(
            caseData,
            "Live AI run",
            c.route + " • n8n #" + execution + " • " + queue,
          );
          rows.unshift(caseData);
          if (form.isConnected && el("inspector").open) el("inspector").close();
          guiding = false;
          el("tour").textContent = "Start walkthrough →";
          el("guide-label").textContent = "Live run complete";
          el("hint").textContent =
            "Open Workflow to inspect the agent checks. Revisions use browser rules.";
          reset();
          selected = caseData.id;
          tab = "Workflow";
          await reload();
          el("list").scrollTop = 0;
          el("detail").scrollIntoView({ block: "nearest" });
          toast("n8n #" + execution + " · " + c.route);
        } catch (error) {
          status.textContent = error.message;
          if (!form.isConnected || !el("inspector").open)
            toast("Live AI unavailable. Please retry.");
        } finally {
          clearInterval(ticker);
          submitter.disabled = false;
        }
      };
    };
  }
  el("restart").onclick = () => {
    if (
      confirm(
        "Reset to the six sample cases? Changes in this tab will be lost.",
      )
    )
      location.reload();
  };
  function afterSave(c) {
    if (innerWidth > 980) return;
    el(guiding && c.id === mira.id ? "guide" : "detail").scrollIntoView({
      block: "start",
    });
  }
  return { request, updateGuide, prepareForm, afterSave };
})();
