const $ = selector => document.querySelector(selector);
const number = (n, digits = 0) => n.toLocaleString("tr-TR", {
  minimumFractionDigits: digits, maximumFractionDigits: digits,
});
const clock = seconds => [Math.floor(seconds / 60), seconds % 60]
  .map(n => String(n).padStart(2, "0")).join(":");
const plan = value => ({ normal: "Normal", priority: "Ana yol öncelikli", cross: "Yan yol öncelikli" })[value] || value;
const scenarios = { normal: "Normal talep", surge: "Talep artışı", side: "Yan yol yoğunluğu" };
let paused = false;
let last = null;

function renderCard(sample, scale) {
  const card = $("#card").content.firstElementChild.cloneNode(true);
  const field = key => card.querySelector(key);
  field("b").textContent = sample.junction;
  field("h2").textContent = last.names[sample.junction] || sample.junction;
  field(".plan").textContent = plan(sample.plan);
  field(".plan").classList.toggle("priority", sample.plan === "priority");
  field(".plan").classList.toggle("cross", sample.plan === "cross");
  field(".main-queue").textContent = "Ana yol · " + (sample.main_queue ?? "–") + " araç";
  field(".side-queue").textContent = "Yan yol · " + (sample.side_queue ?? "–") + " araç";
  for (const [selector, value, unit] of [
    [".queue", number(sample.queue), "araç"],
    [".waiting", number(sample.waiting, 1), "sn"],
  ]) {
    const small = document.createElement("small");
    small.textContent = unit;
    field(selector).append(value, small);
  }
  field(".speed").textContent = "Hız " + number(sample.speed * 3.6, 1) + " km/sa";
  field(".occupancy").textContent = "Doluluk %" + number(sample.occupancy, 1);
  field(".scale").textContent = "0–" + scale + " araç";
  const points = sample.history.filter(([t]) => t > sample.sim_time - 60)
    .map(([t, queue]) => [300 - (sample.sim_time - t) * 300 / 59, 81 - 78 * queue / scale]);
  const line = "M" + points.join(" L");
  field(".line").setAttribute("d", line);
  field(".area").setAttribute("d", line + " V81 H" + points[0][0] + " Z");
  field("circle").setAttribute("cx", 300);
  field("circle").setAttribute("cy", points.at(-1)[1]);
  return card;
}

function timeline() {
  const changes = last?.changes || [];
  const filter = $("#filter").value;
  const rows = changes.filter(c => !filter || c.junction === filter).map(c => {
    const tr = document.createElement("tr");
    for (const value of [clock(c.applied_time ?? c.sim_time), c.junction,
      plan(c.plan), number(c.latency_ms) + " ms"]) {
      tr.insertCell().textContent = value;
    }
    return tr;
  });
  $("#changes").replaceChildren(...rows);
  $("#empty").hidden = rows.length > 0;
}

function render(state) {
  last = state;
  const samples = state.junctions;
  const active = state.age !== null && state.age < 5;
  $("#status").textContent = !state.replay && state.age >= 5 ? "Akış bekleniyor" : state.status;
  $("#status").classList.toggle("active", active && state.status !== "Tekrar bitti");
  $("#location").textContent = state.location;
  $("#corridor").textContent = state.corridor;
  if (!samples.length) return;
  const first = samples[0];
  $("#clock").textContent = clock(Math.max(...samples.map(s => s.sim_time)));
  $("#context").textContent = [scenarios[first.scenario] || first.scenario,
    first.mode === "fixed" ? "Sabit zamanlı kontrol" : "Adaptif kontrol",
    "Tohum " + first.seed].join("   ·   ");
  const scale = Math.max(5, Math.ceil(Math.max(...samples.flatMap(s => s.history.map(p => p[1]))) / 5) * 5);
  $("#cards").replaceChildren(...samples.map(s => renderCard(s, scale)));
  const ids = samples.map(s => s.junction);
  const filter = $("#filter");
  if (filter.dataset.ids !== JSON.stringify(ids)) {
    const prior = filter.value;
    filter.replaceChildren(new Option("Tüm kavşaklar", ""), ...ids.map(id => new Option(id, id)));
    if (ids.includes(prior)) filter.value = prior;
    filter.dataset.ids = JSON.stringify(ids);
  }
  timeline();
  $("#totals").textContent = number(state.records) + " kayıt   ·   " + state.gaps + " eksik örnek";
}

async function refresh() {
  try {
    const response = await fetch("/api/state", {signal: AbortSignal.timeout(5000)});
    if (!response.ok) throw Error(response.status);
    const data = await response.json();
    if (!paused) render(data);
  } catch (error) {
    console.error(error);
    $("#status").textContent = "Bağlantı kesildi";
    $("#status").classList.remove("active");
  } finally {
    setTimeout(refresh, 1000);
  }
}

$("#pause").onclick = () => {
  paused = !paused;
  $("#pause").textContent = paused ? "Görünümü sürdür" : "Görünümü duraklat";
  $("#status").textContent = paused ? "Duraklatıldı" : "Yenileniyor";
  $("#status").classList.remove("active");
};
$("#filter").onchange = timeline;
refresh();

