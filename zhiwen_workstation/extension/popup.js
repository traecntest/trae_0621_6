const API_BASE = "http://127.0.0.1:8765";

async function updateStatus() {
  const el = document.getElementById("status");
  try {
    const wsResp = await chrome.runtime.sendMessage({ type: "get_ws_status" });
    const healthResp = await fetch(`${API_BASE}/api/health`).then(r => r.ok).catch(() => false);
    if (wsResp.connected || healthResp) {
      el.className = "status ok";
      el.innerHTML = "<span>✅</span><span>已连接到智文公文工作台</span>";
    } else {
      el.className = "status err";
      el.innerHTML = "<span>⚠️</span><span>桌面应用未启动，请先打开智文公文工作台</span>";
    }
  } catch (e) {
    el.className = "status err";
    el.innerHTML = "<span>⚠️</span><span>连接失败，请检查桌面应用是否已启动</span>";
  }
}

document.getElementById("btn-page").onclick = async () => {
  const btn = document.getElementById("btn-page");
  btn.textContent = "⏳ 采集处理中...";
  btn.disabled = true;
  try {
    await chrome.runtime.sendMessage({ type: "collect_page" });
    btn.textContent = "✅ 已发送！";
    setTimeout(() => (btn.textContent = "📄 采集整个页面", btn.disabled = false), 1500);
  } catch (e) {
    btn.textContent = "❌ 发送失败";
    setTimeout(() => (btn.textContent = "📄 采集整个页面", btn.disabled = false), 1500);
  }
};

document.getElementById("btn-selection").onclick = async () => {
  const btn = document.getElementById("btn-selection");
  btn.textContent = "⏳ 处理中...";
  btn.disabled = true;
  try {
    const resp = await chrome.runtime.sendMessage({ type: "collect_selection" });
    if (!resp || !resp.data || !resp.data.content_html) {
      btn.textContent = "⚠️ 请先选中文字";
      setTimeout(() => (btn.textContent = "✂️  采集选中内容", btn.disabled = false), 1500);
      return;
    }
    btn.textContent = "✅ 已发送！";
    setTimeout(() => (btn.textContent = "✂️  采集选中内容", btn.disabled = false), 1500);
  } catch (e) {
    btn.textContent = "❌ 发送失败";
    setTimeout(() => (btn.textContent = "✂️  采集选中内容", btn.disabled = false), 1500);
  }
};

updateStatus();
setInterval(updateStatus, 5000);
