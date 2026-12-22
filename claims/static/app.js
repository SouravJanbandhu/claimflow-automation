const $ = (s) => document.querySelector(s);
const escapeHTML = (v) =>
  String(v ?? "—").replace(/[&<>"']/g, (x) => "&#" + x.charCodeAt(0) + ";");
const money = (n) => (n == null ? "—" : "₹" + n.toLocaleString("en-IN"));
const ref = (c) => "CL-" + String(c.id).padStart(5, "0");
const time = (t) => new Date(t).toLocaleString();
const initials = (c) =>
  c.name
    .split(" ")
    .map((n) => n[0])
    .join("");
const pill = (c) =>
  '<span class="pill ' + c.status + '">' + c.status + "</span>";
const avatar = (c) =>
  '<span class="avatar ' +
  ["green", "blue", "violet", "orange"][c.id % 4] +
  '">' +
  escapeHTML(initials(c)) +
  "</span>";
const cap = (s) => (s ? s[0].toUpperCase() + s.slice(1) : "Unclassified");
const line = (k, v) =>
  '<div class="row line"><span>' +
  escapeHTML(k) +
  "</span><b>" +
  escapeHTML(v) +
  "</b></div>";
let cases = [],
  metrics = {},
  selected,
  current,
  view = "queue",
  tab = "Assessment",
  timer;
async function api(path, body) {
  if (window.claimDemo) return window.claimDemo.request(path, body);
  const file = body instanceof FormData;
  const r = await fetch(
    "/api/" + path,
    body
      ? {
          method: "POST",
          headers: file ? {} : { "Content-Type": "application/json" },
          body: file ? body : JSON.stringify(body),
        }
      : {},
  );
  const result = await r.json();
  if (!r.ok)
    throw Error(
      Array.isArray(result.detail)
        ? result.detail[0].msg
        : result.detail || "Request failed",
    );
  return result;
}
function toast(t) {
  $("#toast").textContent = t;
  $("#toast").hidden = false;
  clearTimeout(timer);
  timer = setTimeout(() => ($("#toast").hidden = true), 4500);
}
async function reload() {
  try {
    ({ cases, metrics } = await api("cases"));
    render();
    window.claimDemo?.updateGuide();
  } catch (e) {
    toast(e.message);
  }
}
function render() {
  document
    .querySelectorAll("[data-view]")
    .forEach((el) => el.classList.toggle("active", el.dataset.view === view));
  $("#title").textContent = {
    queue: "Claims workspace",
    metrics: "Workflow monitoring",
    outbox: "Notification outbox",
  }[view];
  $("#stats").innerHTML = [
    [
      "blue",
      "M3 6h7l2 2h9v12H3z M7 12h9M7 16h6",
      "Total claims",
      metrics.total,
    ],
    [
      "green",
      "M21 12a9 9 0 1 1-4-8M8 11l4 4 9-10",
      "Ready for review",
      metrics.ready,
    ],
    [
      "orange",
      "M12 3L2 20h20zM12 9v4m0 3v.2",
      "Exceptions & waiting",
      metrics.exceptions,
    ],
    [
      "violet",
      "M5 5h14M5 9h14M7 5h3a4 4 0 1 1 0 8H7l8 8",
      "Settled amount",
      money(metrics.settled),
    ],
  ]
    .map(
      ([cls, path, name, n]) =>
        '<div class="stat"><div class="icon ' +
        cls +
        '"><svg viewBox="0 0 24 24"><path d="' +
        path +
        '"/></svg></div><div><p>' +
        name +
        "</p><b>" +
        n +
        "</b></div></div>",
    )
    .join("");
  $("#extra").hidden = view === "queue";
  $("#queue").hidden = view !== "queue";
  if (view === "metrics") {
    $("#extra").innerHTML =
      "<h2>Processing performance</h2><p>Latest run per case, except for first-pass results. Times exclude human review.</p>" +
      line(
        "First pass without exceptions",
        metrics.first_pass + " / " + metrics.total,
      ) +
      line("Mean processing time", metrics.avg_ms + " ms") +
      line("AI requested", metrics.ai_runs) +
      line("AI fallbacks", metrics.fallbacks) +
      line("Awaiting settlement", metrics.approved) +
      "<h3>Open exceptions</h3>" +
      (cases
        .filter((c) => ["Exception", "Waiting"].includes(c.status))
        .map((c) => line(ref(c), c.flags.join(" · ") || "Evidence requested"))
        .join("") || "<p>No open exceptions.</p>");
    return;
  }
  if (view === "outbox") {
    const rows = cases
      .flatMap((c) => c.outbox.map((o) => ({ ...o, ref: ref(c) })))
      .sort((a, b) => b.at.localeCompare(a.at));
    $("#extra").innerHTML =
      "<h2>Simulated notifications</h2><p>Local drafts only. No delivery service is connected.</p>" +
      (rows.map((o) => line(o.ref + " · " + time(o.at), o.text)).join("") ||
        "<p>No drafts yet.</p>");
    return;
  }
  const q = $("#search").value.toLowerCase(),
    status = $("#filter").value;
  const list = cases.filter(
    (c) =>
      (!status || c.status === status) &&
      [c.name, c.fields.policy, c.fields.invoice, ref(c)]
        .join(" ")
        .toLowerCase()
        .includes(q),
  );
  $("#count").textContent = list.length;
  current = list.find((c) => c.id === selected) || list[0];
  selected = current?.id;
  $("#list").innerHTML =
    list
      .map(
        (c) =>
          '<button class="claim ' +
          (c === current ? "sel" : "") +
          '" data-id="' +
          c.id +
          '">' +
          avatar(c) +
          "<span>" +
          escapeHTML(c.name) +
          "<small>" +
          ref(c) +
          " · " +
          escapeHTML(cap(c.fields.incident)) +
          '</small></span><span class="end"><b>' +
          money(c.fields.amount) +
          "</b>" +
          pill(c) +
          "</span></button>",
      )
      .join("") || '<div class="empty">No matching cases</div>';
  if (!current) {
    $("#detail").innerHTML = cases.length
      ? '<div class="empty">Change the search or status filter.</div>'
      : '<div class="empty"><h2>Explore the claims workflow</h2><p>Load six fictional claims or submit a new one.</p><button class="primary" data-action="seed">Load demo cases</button></div>';
    return;
  }
  const c = current,
    f = c.fields;
  const facts = [
    ["Policy number", f.policy],
    ["Date of loss", f["loss date"]],
    ["Incident", cap(f.incident)],
    ["Invoice", f.invoice],
    ["Claimed", money(f.amount)],
    ["Net estimate", money(c.net || null)],
  ];
  const tabs = ["Assessment", "Workflow", "Source", "Activity"];
  let content = "";
  if (tab === "Assessment") {
    content =
      '<div class="block ' +
      (c.flags.length ? "orange" : "green") +
      '"><b><span class="tick">' +
      (c.flags.length ? "!" : "✓") +
      "</span>" +
      (c.flags.length ? "Review required" : "Automated checks passed") +
      "</b><p>" +
      escapeHTML(
        c.flags.join(" · ") ||
          "Policy, invoice history and evidence checks are clear.",
      ) +
      "</p></div>" +
      "<h3>Reviewer brief</h3><p>" +
      escapeHTML(c.note) +
      "</p>" +
      line(
        "Processing mode",
        c.failed
          ? "AI fallback"
          : c.ai
            ? c.cloud
              ? "Live AI + rules"
              : "Local AI + rules"
            : "Rules only",
      ) +
      line("Processing time", c.duration_ms + " ms");
  } else if (tab === "Workflow") {
    content = c.trace
      .map(
        (x, i) =>
          '<div class="step"><div class="avatar blue">' +
          (i + 1) +
          "</div><div><b>" +
          escapeHTML(x.stage) +
          "</b><p>" +
          escapeHTML(x.detail) +
          "</p></div></div>",
      )
      .join("");
  } else if (tab === "Activity") {
    content = c.events
      .map(
        (x) =>
          '<div class="line"><b>' +
          escapeHTML(x.action) +
          "</b> · " +
          time(x.at) +
          "<p>" +
          escapeHTML(x.detail) +
          "</p></div>",
      )
      .join("");
  } else {
    content =
      '<h3>Submitted text</h3><pre class="block blue">' +
      escapeHTML(c.document) +
      "</pre>" +
      c.revisions
        .map(
          (x, i) =>
            "<details><summary>Previous document " +
            (i + 1) +
            "</summary><pre>" +
            escapeHTML(x.document) +
            "</pre></details>",
        )
        .join("");
  }
  const actions = {
    Ready: ["decline", "request", "approve"],
    Exception: ["decline", "request", "revise"],
    Waiting: ["revise"],
    Approved: ["post"],
    Settled: [],
    Declined: [],
  };
  const labels = {
    decline: "Decline",
    request: "Request evidence",
    approve: "Approve claim",
    post: "Record demo payment",
    revise: "Update evidence",
  };
  $("#detail").innerHTML =
    '<div class="row"><div class="person">' +
    avatar(c) +
    "<div><h2>" +
    escapeHTML(c.name) +
    "</h2><small>" +
    ref(c) +
    " &nbsp;·&nbsp; Motor claim</small></div></div>" +
    pill(c) +
    '</div><div class="facts">' +
    facts
      .map(
        ([k, v]) =>
          "<div><small>" + k + "</small><b>" + escapeHTML(v) + "</b></div>",
      )
      .join("") +
    "</div>" +
    '<div class="tabbar">' +
    tabs
      .map(
        (t) =>
          '<button data-tab="' +
          t +
          '" class="' +
          (tab === t ? "active" : "") +
          '">' +
          t +
          "</button>",
      )
      .join("") +
    "</div>" +
    content +
    '<div class="buttons">' +
    (actions[c.status]
      .map(
        (a) =>
          '<button data-action="' +
          a +
          '" class="' +
          (a === "decline" ? "danger" : a === "request" ? "" : "primary") +
          '">' +
          labels[a] +
          "</button>",
      )
      .join("") ||
      "<p>Case closed · " + escapeHTML(c.events.at(-1).detail) + "</p>") +
    "</div>";
}
function reset() {
  view = "queue";
  tab = "Assessment";
  $("#search").value = "";
  $("#filter").value = "";
}
function modal(action) {
  const c = current,
    f = $("#dialog"),
    dlg = $("dialog"),
    key = crypto.randomUUID();
  const intake = ["new", "revise"].includes(action);
  const text =
    action === "new"
      ? "Policy: MC-2041\nLoss date: 2026-06-19\nInvoice: INV-" +
        key.slice(0, 6).toUpperCase() +
        "\nAmount: 18500\nIncident: collision"
      : c?.document;
  $("#heading").textContent = {
    new: "New motor claim",
    revise: "Update evidence",
    approve: "Confirm approval",
    request: "Request evidence",
    decline: "Decline claim",
    post: "Record simulated payment",
  }[action];
  $("#error").textContent = "";
  $("#body").innerHTML = intake
    ? "<p>Fictional data only. Use the example labels and whole rupees. For theft add a line such as Report: FIR-1234.</p>" +
      (action === "new"
        ? '<label>Optional PDF or TXT (replaces text below)<input type="file" name="attachment" accept=".pdf,.txt"></label>'
        : "") +
      '<label>Claim document<textarea name="document" rows="6" maxlength="5000">' +
      escapeHTML(text) +
      '</textarea></label><label><input name="ai" type="checkbox" ' +
      (action === "revise" && c.ai ? "checked" : "") +
      "> Use local AI agents (requires Ollama)</label>"
    : "<p>" +
      ref(c) +
      " · " +
      escapeHTML(c.name) +
      " · Net " +
      money(c.net || null) +
      "</p>" +
      (action === "post"
        ? "<p>This updates only the simulated register.</p>"
        : '<label>Reviewer reason (at least 5 characters)<textarea required minlength="5" maxlength="400" name="reason" rows="3"></textarea></label>');
  window.claimDemo?.prepareForm(action, c);
  const button = $("#submit"),
    label = intake ? "Process claim" : $("#heading").textContent;
  button.textContent = label;
  button.disabled = false;
  dlg.showModal();
  f.onsubmit = async (e) => {
    e.preventDefault();
    button.disabled = true;
    $("#close").disabled = true;
    button.textContent = "Processing…";
    const data = new FormData(f),
      file = data.get("attachment"),
      ai = data.has("ai");
    try {
      let saved;
      if (intake) {
        const document = data.get("document");
        if (file?.name) {
          const upload = new FormData();
          upload.append("file", file);
          upload.append("key", key);
          upload.append("ai", ai);
          saved = await api("upload", upload);
        } else
          saved =
            action === "new"
              ? await api("cases", { document, ai, key })
              : await api("cases/" + c.id + "/revise", {
                  document,
                  ai,
                  version: c.version,
                });
      } else if (action === "post")
        saved = await api("register", { id: c.id, amount: c.net });
      else
        saved = await api("cases/" + c.id + "/review", {
          version: c.version,
          action,
          reason: data.get("reason"),
        });
      dlg.close();
      selected = saved.id;
      reset();
      await reload();
      $("#list").scrollTop = 0;
      $(".sel")?.scrollIntoView({ block: "nearest" });
      window.claimDemo?.afterSave(saved);
      toast(ref(saved) + " · " + saved.status);
    } catch (err) {
      $("#error").textContent = err.message;
    } finally {
      button.disabled = false;
      $("#close").disabled = false;
      button.textContent = label;
    }
  };
}
document.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  const { action, id, tab: t, view: v } = b.dataset;
  if (v) {
    view = v;
    await reload();
  }
  if (id) {
    selected = +id;
    tab = "Assessment";
    render();
  }
  if (t) {
    tab = t;
    render();
  }
  if (action === "seed") {
    try {
      await api("demo", {});
      await reload();
    } catch (err) {
      toast(err.message);
    }
  } else if (action) modal(action);
});
$("#search").oninput = render;
$("#filter").onchange = render;
$("#new").onclick = () => modal("new");
$("#reload").onclick = reload;
$("#close").onclick = () => $("dialog").close();
$("dialog").oncancel = (e) => {
  if ($("#submit").disabled) e.preventDefault();
};
reload();
