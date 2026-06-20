(() => {
  let floatingBtn = null;
  let panel = null;
  let lastSelection = "";

  document.addEventListener("mouseup", (e) => {
    setTimeout(() => {
      const sel = window.getSelection();
      if (!sel || sel.isCollapsed || sel.toString().trim().length < 2) {
        hideFloating();
        return;
      }
      const text = sel.toString().trim();
      if (text === lastSelection) return;
      lastSelection = text;
      showFloating(e.clientX, e.clientY);
    }, 50);
  });

  document.addEventListener("mousedown", (e) => {
    if (floatingBtn && !floatingBtn.contains(e.target)) {
      hideFloating();
    }
  });

  function showFloating(x, y) {
    if (!floatingBtn) {
      floatingBtn = document.createElement("div");
      floatingBtn.innerHTML = `
        <div style="display:flex;gap:4px;padding:4px 8px;background:#1e3a8a;color:#fff;
                    border-radius:6px;font-size:12px;cursor:pointer;box-shadow:0 2px 10px rgba(0,0,0,0.15);
                    font-family:system-ui,-apple-system,sans-serif;">
          <span>📄 采集到智文</span>
        </div>
      `;
      floatingBtn.style.cssText = `
        position:fixed;z-index:2147483647;
      `;
      floatingBtn.firstElementChild.addEventListener("click", () => {
        chrome.runtime.sendMessage({ type: "collect_selection" }, () => {});
        hideFloating();
        toast("已发送到智文公文工作台");
      });
      document.body.appendChild(floatingBtn);
    }
    const w = 130;
    const h = 32;
    const px = Math.min(Math.max(x - w / 2, 10), window.innerWidth - w - 10);
    const py = Math.max(y - h - 14, 10);
    floatingBtn.style.left = px + "px";
    floatingBtn.style.top = py + "px";
    floatingBtn.style.display = "block";
  }

  function hideFloating() {
    if (floatingBtn) {
      floatingBtn.style.display = "none";
      lastSelection = "";
    }
  }

  function toast(msg) {
    let t = document.getElementById("zhiwen-toast");
    if (!t) {
      t = document.createElement("div");
      t.id = "zhiwen-toast";
      t.style.cssText = `
        position:fixed;top:40px;left:50%;transform:translateX(-50%);
        background:#111827;color:#fff;padding:10px 20px;border-radius:8px;
        z-index:2147483647;font-size:13px;opacity:0;transition:opacity 0.3s;
        font-family:system-ui,-apple-system,sans-serif;
      `;
      document.body.appendChild(t);
    }
    t.textContent = msg;
    t.style.opacity = "1";
    setTimeout(() => (t.style.opacity = "0"), 2000);
  }
})();
