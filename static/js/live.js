
import { auth, api } from "./api.js";

export class LiveFeed {
  constructor() {
    this.state = "closed";
    this.msgListeners = new Set();
    this.stateListeners = new Set();
    this.retry = 0;
    this.ws = null;
    this.timer = null;
    this.stopped = true;
    this.received = 0;
  }

  onMessage(fn) {
    this.msgListeners.add(fn);
    return () => this.msgListeners.delete(fn);
  }

  onState(fn) {
    this.stateListeners.add(fn);
    fn(this.state);
    return () => this.stateListeners.delete(fn);
  }

  _set(s) {
    this.state = s;
    this.stateListeners.forEach((f) => f(s));
  }

  start() {
    this.stopped = false;
    this._connect();
  }

  stop() {
    this.stopped = true;
    clearTimeout(this.timer);
    if (this.ws) this.ws.close();
    this._set("closed");
  }

  _scheduleRetry() {
    if (this.stopped) return;
    const delay = Math.min(1000 * 2 ** this.retry++, 15000);
    this.timer = setTimeout(() => this._connect(), delay);
  }

  async _connect() {
    if (this.stopped || !auth.token) return;

    this._set("connecting");

    let ticketData;
    try {
      ticketData = await api("/auth/ws-ticket", { method: "POST" });
    } catch (error) {
      if (this.stopped) return;

      console.error("WebSocket ticket request failed:", error.message);
      this._scheduleRetry();
      return;
    }

    if (this.stopped) return;

    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    const url = `${proto}//${location.host}/ws/live?ticket=${encodeURIComponent(ticketData.ticket)}`;

    const ws = new WebSocket(url);
    this.ws = ws;

    ws.onopen = () => {
      this.retry = 0;
      this._set("open");
    };

    ws.onmessage = (event) => {
      let message;
      try {
        message = JSON.parse(event.data);
      } catch {
        return;
      }

      if (message.type === "prediction") {
        this.received++;
        this.msgListeners.forEach((fn) => fn(message));
      }
    };

    ws.onclose = (event) => {
      if (this.ws === ws) this.ws = null;
      this._set("closed");

      if (this.stopped) return;

      if (event.code === 4401) {
        this.stopped = true;
        auth.clear();
        auth.triggerUnauthorized();
        return;
      }

      this._scheduleRetry();
    };

    ws.onerror = () => ws.close();
  }
}
