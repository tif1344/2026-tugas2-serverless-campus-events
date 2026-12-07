// CampusEvent frontend: plain JavaScript, no build step, no libraries.
// All dynamic text is inserted with textContent (never innerHTML), so event titles
// cannot inject markup (XSS). Provided to students; you only edit config.js.
(() => {
  "use strict";
  const C = window.CE_CONFIG;
  const $ = (id) => document.getElementById(id);
  const TOKEN_KEY = "ce_id_token"; // sessionStorage: cleared when the tab closes

  // ---------------------------------------------------------------- helpers
  function el(tag, props = {}, ...children) {
    const node = Object.assign(document.createElement(tag), props);
    for (const child of children) node.append(child);
    return node;
  }

  function notice(text, ok = false) {
    const box = $("notice");
    box.textContent = text;
    box.className = ok ? "notice ok" : "notice";
    box.hidden = !text;
  }

  function claimsOf(token) {
    try {
      const b64 = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
      return JSON.parse(atob(b64.padEnd(b64.length + ((4 - (b64.length % 4)) % 4), "=")));
    } catch { return {}; }
  }

  const token = () => sessionStorage.getItem(TOKEN_KEY);
  const authEnabled = () => Boolean(C.COGNITO_CLIENT_ID);

  // ---------------------------------------------------------------- API
  async function api(method, path, body) {
    const headers = { "content-type": "application/json" };
    if (token()) headers.authorization = "Bearer " + token();
    let res;
    try {
      res = await fetch(C.API_BASE + path, { method, headers, body: body ? JSON.stringify(body) : undefined });
    } catch {
      throw new Error("Tidak bisa menghubungi API (periksa API_BASE di config.js dan pengaturan CORS).");
    }
    const data = await res.json().catch(() => ({}));
    if (res.status === 401 && token()) { logout(); throw new Error("Sesi berakhir, silakan masuk lagi."); }
    if (!res.ok) throw new Error(data.message || data.error || ("Kesalahan " + res.status));
    return data;
  }

  // ---------------------------------------------------------------- Cognito (no SDK)
  async function cognito(target, payload) {
    const res = await fetch(`https://cognito-idp.${C.COGNITO_REGION}.amazonaws.com/`, {
      method: "POST",
      headers: { "content-type": "application/x-amz-json-1.1", "x-amz-target": "AWSCognitoIdentityProviderService." + target },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.message || data.__type || "Cognito error");
    return data;
  }

  async function login(email, password) {
    const out = await cognito("InitiateAuth", {
      AuthFlow: "USER_PASSWORD_AUTH", ClientId: C.COGNITO_CLIENT_ID,
      AuthParameters: { USERNAME: email, PASSWORD: password },
    });
    if (!out.AuthenticationResult) throw new Error("Tantangan login tidak didukung: " + out.ChallengeName);
    sessionStorage.setItem(TOKEN_KEY, out.AuthenticationResult.IdToken);
  }

  function logout() { sessionStorage.removeItem(TOKEN_KEY); render(); }

  // ---------------------------------------------------------------- views
  function eventCard(ev, canRegister) {
    const left = ev.quota - (ev.registered || 0);
    const button = el("button", { textContent: left > 0 ? "Daftar" : "Penuh", disabled: !canRegister || left <= 0 });
    button.addEventListener("click", async () => {
      button.disabled = true;
      try {
        await api("POST", `/events/${encodeURIComponent(ev.event_id)}/register`);
        notice(`Berhasil mendaftar: ${ev.title}`, true);
      } catch (e) { notice(e.message); }
      await Promise.all([loadEvents(), loadMine()]);
    });
    return el("li", {},
      el("h3", { textContent: ev.title }),
      el("div", { className: "meta", textContent: `${ev.date} · ${ev.location || "-"} · sisa ${left} dari ${ev.quota}` }),
      button);
  }

  async function loadEvents() {
    try {
      const { events } = await api("GET", "/events");
      const list = $("events"); list.replaceChildren();
      if (!events.length) list.append(el("li", { textContent: "Belum ada kegiatan." }));
      for (const ev of events) list.append(eventCard(ev, Boolean(token())));
    } catch (e) { notice(e.message); }
  }

  async function loadMine() {
    if (!token()) return;
    try {
      const { registrations } = await api("GET", "/me/registrations");
      const list = $("mine"); list.replaceChildren();
      if (!registrations.length) list.append(el("li", { textContent: "Belum ada pendaftaran." }));
      for (const r of registrations) {
        list.append(el("li", {}, el("h3", { textContent: r.title }), el("div", { className: "meta", textContent: r.date })));
      }
    } catch (e) { notice(e.message); }
  }

  function render() {
    const t = token(), claims = t ? claimsOf(t) : {};
    const groups = String(claims["cognito:groups"] || "");
    $("who").textContent = t ? (claims.email || "") : "";
    $("logout").hidden = !t;
    $("auth").hidden = !authEnabled() || Boolean(t);
    $("mine-section").hidden = !t;
    $("create-section").hidden = !(t && /(^|[\s,\[])panitia([\s,\]]|$)/.test(groups));
    loadEvents(); loadMine();
  }

  // ---------------------------------------------------------------- wiring
  $("group").textContent = C.GROUP_NAME;
  if (C.API_BASE.includes("REPLACE-ME")) notice("Isi API_BASE di config.js terlebih dahulu.");

  $("login-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try { await login($("email").value, $("password").value); notice(""); render(); }
    catch (err) { notice(err.message); }
  });

  $("signup").addEventListener("click", async () => {
    try {
      await cognito("SignUp", {
        ClientId: C.COGNITO_CLIENT_ID, Username: $("email").value, Password: $("password").value,
        UserAttributes: [{ Name: "email", Value: $("email").value }],
      });
      $("confirm-form").hidden = false;
      notice("Akun dibuat. Masukkan kode verifikasi dari email.", true);
    } catch (err) { notice(err.message); }
  });

  $("confirm-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await cognito("ConfirmSignUp", { ClientId: C.COGNITO_CLIENT_ID, Username: $("email").value, ConfirmationCode: $("code").value });
      $("confirm-form").hidden = true;
      notice("Akun terverifikasi. Silakan masuk.", true);
    } catch (err) { notice(err.message); }
  });

  $("create-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = new FormData(e.target);
    try {
      await api("POST", "/events", {
        title: f.get("title"), date: f.get("date"), location: f.get("location"), quota: Number(f.get("quota")),
      });
      e.target.reset(); notice("Kegiatan dibuat.", true); loadEvents();
    } catch (err) { notice(err.message); }
  });

  $("logout").addEventListener("click", logout);

  // Level 4: /healthz is answered by Nginx on the web server and names the machine, so
  // refreshing the page shows the load balancer alternating between your two servers.
  fetch("/healthz").then((r) => {
    const name = r.headers.get("x-served-by");
    if (name) $("served-by").textContent = "Dilayani oleh: " + name;
  }).catch(() => {});

  render();
})();
