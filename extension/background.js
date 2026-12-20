// Create the flush alarm once. Re-creating it on every worker start would reset the timer.
chrome.alarms.get("flush", (a) => {
  if (!a) chrome.alarms.create("flush", { periodInMinutes: 1 });
});

chrome.alarms.onAlarm.addListener(async (alarm) => {
  if (alarm.name !== "flush") return;
  const { queue = [] } = await chrome.storage.local.get("queue");
  if (!queue.length) return;
  const sent = new Set();
  for (const item of queue) {
    try {
      await fetch("http://localhost:8000/harvest", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(item),
      });
      sent.add(item.qid);
    } catch { /* still offline, keep it */ }
  }
  if (!sent.size) return;
  // Re-read so a save that landed during the flush is not overwritten
  const now = (await chrome.storage.local.get("queue")).queue || [];
  await chrome.storage.local.set({ queue: now.filter(i => !sent.has(i.qid)) });
});
