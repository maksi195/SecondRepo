// Отправка форм в маршруты API (JSON) и обновление страницы
document.addEventListener("submit", async (e) => {
  const f = e.target;
  if (!f.dataset.api) return;
  e.preventDefault();
  const body = {};
  for (const el of f.elements) {
    if (!el.name) continue;
    if (el.type === "checkbox") body[el.name] = el.checked;
    else if (el.dataset.type === "int") body[el.name] = el.value === "" ? null : parseInt(el.value);
    else body[el.name] = el.value;
  }
  const r = await fetch(f.dataset.api, {
    method: f.dataset.method || "POST", credentials: "same-origin",
    headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)
  });
  const data = await r.json().catch(() => ({}));
  const t = document.getElementById("toast");
  let text = data.message || data.detail || r.status;
  if (Array.isArray(data.detail)) text = data.detail.map(d => d.msg).join("; ");
  t.textContent = (r.ok ? "" : "Ошибка " + r.status + ": ") + text;
  t.style.background = r.ok ? "#1D6F42" : "#C0392B";
  t.style.display = "block";
  if (r.ok) {
    if (f.dataset.next === "gateway" && data.gateway_url) location.href = data.gateway_url;
    else if (f.dataset.next === "login-result") location.href = "/cabinet";
    else if (f.dataset.next === "confirm" && data.confirm_token) {
      t.innerHTML = "Учебная версия: письмо не отправляется. <a style='color:#fff;text-decoration:underline' href='/confirm?token=" + data.confirm_token + "'>Подтвердить email</a>";
    }
    else if (f.dataset.next) location.href = f.dataset.next;
    else setTimeout(() => location.reload(), 700);
  }
});
