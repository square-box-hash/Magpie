let tab;
chrome.tabs.query({ active: true, currentWindow: true }).then(([t]) => {
  tab = t;
  document.getElementById("title").textContent =
    (t.title || "").replace(/ - YouTube$/, "").replace(/^\(\d+\) /, "");
  document.getElementById("save").disabled = false;
});

document.getElementById("save").addEventListener("click", async () => {
  const tags = document.getElementById("tags").value
    .split(",").map(s => s.trim()).filter(Boolean);
  const payload = { url: tab.url, title: document.getElementById("title").textContent, tags };
  const status = document.getElementById("status");
  try {
    const r = await fetch("http://localhost:8000/harvest", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const j = await r.json();
    status.textContent = j.duplicate ? "Already saved" : "Saved to inbox";
  } catch {
    const { queue = [] } = await chrome.storage.local.get("queue");
    queue.push({ ...payload, qid: crypto.randomUUID() });
    await chrome.storage.local.set({ queue });
    status.textContent = "Server offline, queued";
  }
});
