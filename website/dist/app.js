"use strict";

function buildDashboard() {
  const get = (id) => document.getElementById(id);
  const canvas = get("topology");
  const ctx = canvas.getContext("2d");
  const colors = [
    ["#a8c6ff", "#263c5e"], ["#c4a6ff", "#3a2b59"], ["#78dec9", "#164740"],
    ["#f4c981", "#513c25"], ["#f2a5c9", "#513044"], ["#91d8f5", "#234a5d"],
    ["#c6e898", "#3b4a2b"], ["#ffa49b", "#512e35"],
  ];
  let topology, active, state, eventCount, points;
  let lastQuery = null;
  let busy = false;

  async function request(path, payload) {
    const options = payload ? {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    } : undefined;
    const response = await fetch(path, options);
    if (!response.ok) throw new Error("Python could not complete the request.");
    return response.json();
  }

  function updateControls() {
    for (const id of ["scenario", "reset", "link", "from", "to"]) get(id).disabled = busy;
    get("query").querySelector("button").disabled = busy || !state;
    const selected = Number(get("link").value);
    get("fail").disabled = busy || !state || !active.has(selected);
    get("restore").disabled = busy || !state || active.has(selected);
  }

  async function updateSimulation(action, scenario, link = null, query = lastQuery) {
    if (busy) return false;
    busy = true;
    updateControls();
    get("server-error").hidden = true;
    try {
      state = await request("/api/simulate", {
        scenario, action, link, query, failed: action === "reset" ? [] : state.failed,
      });
      topology = state.topology;
      active = new Set(state.active);
      return true;
    } catch {
      const error = get("server-error");
      error.textContent = "Could not reach the Python simulator. Start web_server.py and try again.";
      error.hidden = false;
      if (state) get("scenario").value = state.scenario;
      return false;
    } finally {
      busy = false;
      updateControls();
    }
  }

  function deviceName(index) {
    return topology.devices[index][0];
  }

  function linkName(index) {
    const [a, b] = topology.links[index];
    return `${deviceName(a)} – ${deviceName(b)}`;
  }

  function addEvent(text, kind = "") {
    eventCount++;
    const entry = document.createElement("li");
    entry.className = kind;
    const timestamp = document.createElement("time");
    const now = new Date();
    timestamp.dateTime = now.toISOString();
    timestamp.textContent = now.toLocaleTimeString();
    entry.append(timestamp, text);
    get("events").prepend(entry);
    if (get("events").children.length > 8) get("events").lastElementChild.remove();
    get("empty-log").hidden = true;
    get("event-count").textContent = `${eventCount} ${eventCount === 1 ? "event" : "events"}`;
  }

  function renderGraph() {
    if (!ctx || !state) return;
    const { width, height } = canvas.getBoundingClientRect();
    if (!width || !height) return;
    const scale = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    ctx.scale(scale, scale);
    points = topology.devices.map(([, x, y]) => [x * width, y * height]);
    const radius = width < 420 ? 11 : 15;

    ctx.fillStyle = "#27354a";
    for (let x = 14; x < width; x += 21) {
      for (let y = 14; y < height; y += 21) ctx.fillRect(x, y, 1, 1);
    }

    const selected = Number(get("link").value);
    function drawLink(index) {
      const [first, second] = topology.links[index];
      const [x1, y1] = points[first];
      const [x2, y2] = points[second];
      const up = active.has(index);
      ctx.strokeStyle = index === selected ? "#f9ce7a" : up ? "#50b9b5" : "#ff8a9d";
      ctx.lineWidth = index === selected ? 3 : 1.6;
      ctx.setLineDash(up ? [] : [6, 5]);
      ctx.beginPath();
      ctx.moveTo(x1, y1);
      ctx.lineTo(x2, y2);
      ctx.stroke();
      if (!up) {
        ctx.fillStyle = "#ff8a9d";
        ctx.font = "bold 15px system-ui";
        ctx.textAlign = "center";
        ctx.fillText("×", (x1 + x2) / 2, (y1 + y2) / 2 - 5);
      }
    }
    topology.links.forEach((_, index) => {
      if (index !== selected) drawLink(index);
    });
    drawLink(selected);
    ctx.setLineDash([]);

    points.forEach(([x, y], index) => {
      const [stroke, fill] = colors[state.labels[index] % colors.length];
      ctx.beginPath();
      ctx.arc(x, y, radius + 5, 0, Math.PI * 2);
      ctx.fillStyle = "#18253a";
      ctx.fill();
      ctx.beginPath();
      ctx.arc(x, y, radius, 0, Math.PI * 2);
      ctx.fillStyle = fill;
      ctx.strokeStyle = stroke;
      ctx.lineWidth = 1.5;
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = stroke;
      ctx.fillRect(x - 4, y - 3, 8, 6);
      ctx.fillRect(x - 1, y + 4, 2, 2);
      ctx.fillStyle = "#e1ebfd";
      ctx.textAlign = "center";
      ctx.font = `600 ${width < 420 ? 10 : 13}px system-ui`;
      ctx.fillText(deviceName(index), x, y + radius + 18);
    });
  }

  function renderState() {
    const down = topology.links.length - active.size;
    get("devices").textContent = topology.devices.length;
    get("active-links").textContent = active.size;
    get("total-links").textContent = `Of ${topology.links.length} total links`;
    get("failed-links").textContent = down;
    get("components").textContent = state.count;
    get("component-detail").textContent = state.count === 1 ? "All devices reachable" : "Separate groups";
    const status = get("network-status");
    status.classList.toggle("degraded", down > 0);
    status.querySelector("span").textContent = state.count > 1 ? "Partitioned" : down > 0 ? "Degraded" : "Operational";
    updateControls();
    const groups = state.count === 1 ? "connected group" : "connected groups";
    const failures = down === 1 ? "failed link" : "failed links";
    get("graph-description").textContent = `${topology.devices.length} devices, ${state.count} ${groups}, ${down} ${failures}. Use the link menu to select and inspect each link.`;
    renderGraph();
  }

  async function reset() {
    if (!await updateSimulation("reset", get("scenario").value, null, null)) return;
    get("link").replaceChildren(...topology.links.map((_, index) => new Option(linkName(index), index)));
    get("link").value = topology.defaultLink;
    for (const id of ["from", "to"]) {
      get(id).replaceChildren(...topology.devices.map(([name], index) => new Option(name, index)));
    }
    get("to").value = topology.target;
    get("query-result").hidden = true;
    lastQuery = null;
    get("events").replaceChildren();
    get("empty-log").hidden = false;
    get("event-count").textContent = "0 events";
    eventCount = 0;
    renderState();
  }

  function showQuery() {
    const [from, to] = lastQuery;
    const connected = state.connected;
    const message = `${deviceName(from)} and ${deviceName(to)} are ${connected ? "connected" : "disconnected"}.`;
    const result = get("query-result");
    result.textContent = message;
    result.classList.toggle("disconnected", !connected);
    result.hidden = false;
    return message;
  }

  async function changeLink(restore) {
    const link = Number(get("link").value);
    if (!await updateSimulation(restore ? "restore" : "fail", state.scenario, link)) return;
    const option = get("link").selectedOptions[0];
    option.text = `${linkName(link)}${restore ? "" : " (offline)"}`;
    addEvent(`${restore ? "Restored" : "Failed"} ${linkName(link)} · ${state.count} ${state.count === 1 ? "component" : "components"}`,
      restore ? "event-restored" : "event-failure");
    if (lastQuery) showQuery();
    renderState();
    // The action just used becomes disabled. Move keyboard focus to its inverse.
    get(restore ? "fail" : "restore").focus();
  }

  function linkAt(mouse) {
    if (!points) return -1;
    const bounds = canvas.getBoundingClientRect();
    const x = mouse.clientX - bounds.left;
    const y = mouse.clientY - bounds.top;
    let closest = -1;
    let distance = 11;
    topology.links.forEach(([a, b], index) => {
      const [x1, y1] = points[a];
      const dx = points[b][0] - x1;
      const dy = points[b][1] - y1;
      const fraction = ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy);
      if (fraction < .10 || fraction > .90) return;
      const gap = Math.hypot(x - x1 - fraction * dx, y - y1 - fraction * dy);
      if (gap < distance) {
        closest = index;
        distance = gap;
      }
    });
    return closest;
  }

  async function runBenchmark() {
    const button = get("benchmark");
    const status = get("benchmark-status");
    button.disabled = true;
    button.textContent = "Running…";
    status.classList.add("sr-only");
    status.textContent = "Benchmark running on Python.";
    try {
      const results = await request("/api/benchmark");
      const rows = results.map(({ devices, links, failures, bfs_ms, dsu_ms, prep_ms }) => {
        const row = document.createElement("tr");
        for (const value of [devices, links, failures, bfs_ms.toFixed(3), dsu_ms.toFixed(3), prep_ms.toFixed(3), "Match"]) {
          row.insertCell().textContent = value;
        }
        return row;
      });
      get("benchmark-rows").replaceChildren(...rows);
      get("benchmark-results").hidden = false;
      status.textContent = "Benchmark complete. Every scenario matched.";
    } catch {
      status.textContent = "The Python benchmark could not complete.";
      status.classList.remove("sr-only");
    } finally {
      button.disabled = false;
      button.textContent = "Run benchmark";
    }
  }

  get("scenario").addEventListener("change", reset);
  get("reset").addEventListener("click", reset);
  get("link").addEventListener("change", renderState);
  get("fail").addEventListener("click", () => changeLink(false));
  get("restore").addEventListener("click", () => changeLink(true));
  for (const id of ["from", "to"]) {
    get(id).addEventListener("change", () => {
      lastQuery = null;
      get("query-result").hidden = true;
    });
  }
  get("query").addEventListener("submit", async (event) => {
    event.preventDefault();
    const query = [Number(get("from").value), Number(get("to").value)];
    if (!await updateSimulation("query", state.scenario, null, query)) return;
    lastQuery = query;
    addEvent(showQuery());
  });
  get("benchmark").addEventListener("click", runBenchmark);
  canvas.addEventListener("pointermove", (event) => {
    canvas.style.cursor = linkAt(event) < 0 ? "default" : "pointer";
  });
  canvas.addEventListener("click", (event) => {
    const index = linkAt(event);
    if (index < 0 || busy) return;
    get("link").value = index;
    renderState();
  });
  function updateNav() {
    document.querySelectorAll("nav a").forEach((link) => {
      if (link.hash === (location.hash || "#overview")) link.setAttribute("aria-current", "location");
      else link.removeAttribute("aria-current");
    });
  }
  window.addEventListener("hashchange", updateNav);
  reset();
  updateNav();
  new ResizeObserver(renderGraph).observe(canvas);
}

buildDashboard();
