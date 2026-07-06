(function () {
  const PING_INTERVAL_MS = 3000;

  function ping() {
    fetch("/api/heartbeat/ping", { method: "POST", keepalive: true }).catch(() => {});
  }

  function signalClosing() {
    navigator.sendBeacon("/api/heartbeat/closing");
  }

  ping();
  setInterval(ping, PING_INTERVAL_MS);
  window.addEventListener("pagehide", signalClosing);
})();
