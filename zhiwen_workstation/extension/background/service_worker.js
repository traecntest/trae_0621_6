const WS_URL = "ws://127.0.0.1:8765/ws";
const API_BASE = "http://127.0.0.1:8765";

let ws = null;
let reconnectTimer = null;
let wsReady = false;

function connectWS() {
  try {
    ws = new WebSocket(WS_URL);
    ws.onopen = () => {
      wsReady = true;
      console.log("[ZhiWen] WebSocket 已连接");
      chrome.storage.local.set({ wsConnected: true });
      chrome.runtime.sendMessage({ type: "ws_status", connected: true });
    };
    ws.onclose = () => {
      wsReady = false;
      chrome.storage.local.set({ wsConnected: false });
      chrome.runtime.sendMessage({ type: "ws_status", connected: false });
      scheduleReconnect();
    };
    ws.onerror = (e) => {
      console.warn("[ZhiWen] WebSocket 错误", e);
    };
    ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data);
        handleWSMessage(msg);
      } catch (e) {}
    };
  } catch (e) {
    scheduleReconnect();
  }
}

function scheduleReconnect() {
  if (reconnectTimer) clearTimeout(reconnectTimer);
  reconnectTimer = setTimeout(connectWS, 3000);
}

function sendWS(data) {
  if (ws && wsReady && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify(data));
    return true;
  }
  return false;
}

function handleWSMessage(msg) {
  switch (msg.type) {
    case "pong":
      break;
    case "material_saved":
      chrome.notifications.create({
        type: "basic",
        iconUrl: chrome.runtime.getURL("icons/icon48.png"),
        title: "智文公文工作台",
        message: `素材已保存：${msg.title}`,
      });
      break;
    case "new_material":
      chrome.runtime.sendMessage({ type: "new_material", data: msg });
      break;
  }
}

async function collectPage(sendToApp = true) {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab) return null;

  const [{ result }] = await chrome.scripting.executeScript({
    target: { tabId: tab.id },
    func: extractPageContent,
  });

  if (!result) return null;

  if (sendToApp) {
    if (wsReady) {
      sendWS({
        type: "collect",
        content_html: result.content_html,
        source_url: tab.url,
        title: result.title,
      });
    } else {
      try {
        await fetch(`${API_BASE}/api/materials/collect`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            content_html: result.content_html,
            source_url: tab.url,
            title: result.title,
          }),
        });
      } catch (e) {
        console.warn("[ZhiWen] 采集请求失败", e);
      }
    }
  }
  return result;
}

function extractPageContent() {
  const title = document.title || "";
  const clone = document.body ? document.body.cloneNode(true) : null;
  if (!clone) return { title, content_html: "" };

  clone.querySelectorAll("script, style, noscript, iframe").forEach(el => el.remove());
  const contentHtml = clone.innerHTML;
  const text = document.body ? document.body.innerText : "";
  return {
    title,
    content_html: contentHtml,
    content_text: text,
    source_url: location.href,
  };
}

async function collectSelection(sendToApp = true) {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab) return null;

  const [{ result }] = await chrome.scripting.executeScript({
    target: { tabId: tab.id },
    func: extractSelection,
  });

  if (!result || !result.content_html) return null;

  if (sendToApp) {
    if (wsReady) {
      sendWS({
        type: "collect",
        content_html: result.content_html,
        source_url: tab.url,
        title: result.title,
      });
    } else {
      try {
        await fetch(`${API_BASE}/api/materials/collect`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            content_html: result.content_html,
            source_url: tab.url,
            title: result.title,
          }),
        });
      } catch (e) {}
    }
  }
  return result;
}

function extractSelection() {
  const sel = window.getSelection();
  if (!sel || sel.rangeCount === 0 || sel.isCollapsed) {
    return { title: document.title, content_html: "", content_text: "" };
  }
  const range = sel.getRangeAt(0);
  const frag = range.cloneContents();
  const div = document.createElement("div");
  div.appendChild(frag);
  const html = div.innerHTML;
  const text = sel.toString();
  return {
    title: `选区 - ${document.title.slice(0, 30)}`,
    content_html: html,
    content_text: text,
  };
}

async function checkAppHealth() {
  try {
    const r = await fetch(`${API_BASE}/api/health`, { method: "GET" });
    return r.ok;
  } catch {
    return false;
  }
}

chrome.runtime.onInstalled.addListener(() => {
  connectWS();

  chrome.contextMenus.create({
    id: "zhiwen-collect-page",
    title: "采集整页到智文工作台",
    contexts: ["page"],
  });
  chrome.contextMenus.create({
    id: "zhiwen-collect-selection",
    title: "采集选中内容到智文工作台",
    contexts: ["selection"],
  });
});

chrome.runtime.onStartup.addListener(() => {
  connectWS();
});

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (info.menuItemId === "zhiwen-collect-page") {
    await collectPage(true);
  } else if (info.menuItemId === "zhiwen-collect-selection") {
    await collectSelection(true);
  }
});

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  switch (msg.type) {
    case "collect_page":
      collectPage(true).then(r => sendResponse({ ok: true, data: r }));
      return true;
    case "collect_selection":
      collectSelection(true).then(r => sendResponse({ ok: true, data: r }));
      return true;
    case "get_ws_status":
      sendResponse({ connected: wsReady });
      return false;
    case "check_health":
      checkAppHealth().then(ok => sendResponse({ ok }));
      return true;
    default:
      return false;
  }
});
