(() => {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);

  // Təhlükəsiz DOM yaradıcı: istifadəçi məlumatı həmişə mətn kimi əlavə olunur (innerHTML yoxdur).
  function h(tag, attrs = {}, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v === false || v == null) continue;
      if (k === "class") el.className = v;
      else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v);
    }
    for (const kid of kids.flat()) {
      el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
    }
    return el;
  }

  function notify(container, content, type = "info") {
    container.replaceChildren(h("div", { class: `alert alert-${type} mb-0`, role: "alert" }, content));
  }

  // ---------- API ----------
  let csrf = null;
  async function ensureCsrf() {
    if (!csrf) {
      const r = await fetch("/api/auth/csrf/", { credentials: "same-origin" });
      csrf = (await r.json()).csrfToken;
    }
    return csrf;
  }

  function errorText(status, data) {
    if (status === 404 || status === 405 || status === 501) {
      return "Bu funksiya serverdə hələ hazır deyil (növbəti mərhələdə əlavə olunacaq).";
    }
    if (status === 403) return "Bu əməliyyat üçün daxil olmalısınız və ya icazəniz yoxdur.";
    if (status === 429) return "Çox sorğu göndərdiniz. Bir az gözləyin.";
    if (data && typeof data === "object") {
      if (typeof data.detail === "string") return data.detail;
      const parts = Object.values(data).map((v) => (Array.isArray(v) ? v.join(" ") : String(v)));
      if (parts.length) return parts.join(" ");
    }
    return `Xəta baş verdi (${status}).`;
  }

  async function api(url, { method = "GET", json, form } = {}) {
    const opts = { method, credentials: "same-origin", headers: {} };
    if (method !== "GET") opts.headers["X-CSRFToken"] = await ensureCsrf();
    if (json !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(json);
    }
    if (form) opts.body = form;
    const res = await fetch(url, opts);
    const text = await res.text();
    let data = null;
    if (text) {
      try { data = JSON.parse(text); } catch { data = null; }
    }
    if (!res.ok) {
      const err = new Error(errorText(res.status, data));
      err.status = res.status;
      throw err;
    }
    return data;
  }

  const MAX_BYTES = 10 * 1024 * 1024;
  const OK_TYPES = ["image/jpeg", "image/png", "image/webp"];
  function validateImage(file) {
    if (!file) return "Şəkil seçin.";
    if (!OK_TYPES.includes(file.type)) return "Yalnız JPG, PNG və ya WebP şəkli yükləyin.";
    if (file.size > MAX_BYTES) return "Şəkil 10 MB-dan böyük ola bilməz.";
    return null;
  }

  // ---------- Çıxış ----------
  const logoutBtn = $("#logout-btn");
  if (logoutBtn) {
    logoutBtn.addEventListener("click", async () => {
      try { await api("/api/auth/logout/", { method: "POST" }); } catch (_) { /* yenə də yönləndir */ }
      window.location.href = "/";
    });
  }

  // ---------- Ana səhifə: axtarış ----------
  function initHome() {
    const zone = $("#dropzone"), input = $("#file-input"), browse = $("#browse-btn");
    const preview = $("#preview"), btn = $("#search-btn"), msg = $("#msg"), out = $("#results");
    let file = null;

    function setFile(f) {
      const problem = validateImage(f);
      if (problem) { notify(msg, problem, "warning"); return; }
      file = f;
      if (preview.src) URL.revokeObjectURL(preview.src);
      preview.src = URL.createObjectURL(f);
      preview.classList.remove("d-none");
      btn.disabled = false;
      msg.replaceChildren();
    }

    browse.addEventListener("click", (e) => { e.stopPropagation(); input.click(); });
    zone.addEventListener("click", () => input.click());
    zone.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); input.click(); }
    });
    input.addEventListener("change", () => setFile(input.files[0]));
    ["dragenter", "dragover"].forEach((ev) =>
      zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.add("dragover"); }));
    ["dragleave", "drop"].forEach((ev) =>
      zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.remove("dragover"); }));
    zone.addEventListener("drop", (e) => setFile(e.dataTransfer.files[0]));

    btn.addEventListener("click", async () => {
      if (!file) return;
      if (document.body.dataset.auth !== "1") {
        notify(msg, h("span", {}, "Axtarış üçün əvvəl ", h("a", { href: "/login/" }, "daxil olun"),
          " və ya ", h("a", { href: "/register/" }, "qeydiyyatdan keçin"), "."), "warning");
        return;
      }
      const fd = new FormData();
      fd.append("image", file);
      btn.disabled = true;
      const label = btn.textContent;
      btn.textContent = "Axtarılır...";
      out.replaceChildren();
      try {
        const data = await api("/api/search/", { method: "POST", form: fd });
        renderResults(data, msg, out);
      } catch (e) {
        notify(msg, e.message, "danger");
      } finally {
        btn.disabled = false;
        btn.textContent = label;
      }
    });
  }

  function renderResults(data, msg, out) {
    msg.replaceChildren();
    if (!data || data.face_detected === false) {
      notify(msg, "Şəkildə üz tapılmadı. Üzü aydın görünən başqa şəkil yoxlayın.", "warning");
      return;
    }
    const results = Array.isArray(data.results) ? data.results : [];
    if (!results.length) {
      notify(msg, "Bazada oxşar nəticə tapılmadı.", "info");
      return;
    }
    notify(msg, "Nəticələr yalnız vizual oxşarlığı göstərir və şəxsin kimliyini təsdiqləmir.", "secondary");
    out.replaceChildren(...results.map((r) => {
      const pct = Math.max(0, Math.min(100, Number(r.similarity) || 0));
      return h("div", { class: "col-6 col-md-4 col-lg-3" },
        h("div", { class: "result-card" },
          h("img", { src: r.image_url, alt: "Oxşar şəkil", loading: "lazy" }),
          h("div", { class: "card-pad" },
            h("div", { class: "sim-text" }, `${pct.toFixed(1)}% oxşarlıq`),
            h("div", { class: "sim-bar mt-1" }, h("span", { style: `width:${pct}%` })))));
    }));
  }

  // ---------- Giriş / qeydiyyat ----------
  function initAuthForm(formId, url, fields, redirect) {
    const form = $(formId), msg = $("#msg");
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const payload = {};
      for (const f of fields) payload[f] = form.elements[f].value.trim();
      if (fields.includes("password")) payload.password = form.elements.password.value;
      const submit = form.querySelector("button[type=submit]");
      submit.disabled = true;
      try {
        await api(url, { method: "POST", json: payload });
        window.location.href = redirect;
      } catch (err) {
        notify(msg, err.message, "danger");
        submit.disabled = false;
      }
    });
  }

  // ---------- Şəkillərim ----------
  function initGallery() {
    const form = $("#upload-form"), fileInput = $("#photo-input"), consent = $("#consent");
    const msg = $("#msg"), grid = $("#photos");
    const STATUS = {
      pending: "Emal gözləyir", processed: "Emal olundu", no_face: "Üz tapılmadı",
      multiple_faces: "Bir neçə üz tapıldı", error: "Xəta",
    };

    async function load() {
      try {
        const data = await api("/api/gallery/photos/");
        const items = Array.isArray(data) ? data : (data && data.results) || [];
        if (!items.length) {
          grid.replaceChildren(h("p", { class: "text-secondary" }, "Hələ şəkil əlavə etməmisiniz."));
          return;
        }
        grid.replaceChildren(...items.map(card));
      } catch (e) {
        notify(msg, e.message, "warning");
      }
    }

    function card(p) {
      return h("div", { class: "col-6 col-md-4 col-lg-3" },
        h("div", { class: "photo-card" },
          h("img", { src: p.image_url || p.image, alt: "Mənim şəklim", loading: "lazy" }),
          h("div", { class: "card-pad" },
            h("div", { class: "small text-secondary mb-2" }, STATUS[p.status] || p.status || ""),
            h("div", { class: "form-check form-switch mb-2" },
              h("input", {
                class: "form-check-input", type: "checkbox", id: `s-${p.id}`,
                checked: p.is_searchable ? "checked" : false,
                onchange: async (e) => {
                  try {
                    await api(`/api/gallery/photos/${p.id}/`, { method: "PATCH", json: { is_searchable: e.target.checked } });
                  } catch (err) { e.target.checked = !e.target.checked; notify(msg, err.message, "danger"); }
                },
              }),
              h("label", { class: "form-check-label small", for: `s-${p.id}` }, "Axtarışda göstər")),
            h("button", {
              class: "btn btn-outline-danger btn-sm w-100", type: "button",
              onclick: async () => {
                if (!confirm("Şəkil və onun üz vektoru həmişəlik silinsin?")) return;
                try { await api(`/api/gallery/photos/${p.id}/`, { method: "DELETE" }); load(); }
                catch (err) { notify(msg, err.message, "danger"); }
              },
            }, "Sil"))));
    }

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const f = fileInput.files[0];
      const problem = validateImage(f);
      if (problem) { notify(msg, problem, "warning"); return; }
      if (!consent.checked) { notify(msg, "Davam etmək üçün razılığı təsdiqləyin.", "warning"); return; }
      const fd = new FormData();
      fd.append("image", f);
      fd.append("consent_confirmed", "true");
      try {
        await api("/api/gallery/photos/", { method: "POST", form: fd });
        form.reset();
        notify(msg, "Şəkil əlavə olundu.", "success");
        load();
      } catch (err) {
        notify(msg, err.message, "danger");
      }
    });

    load();
  }

  // ---------- Tarixçə ----------
  async function initHistory() {
    const body = $("#history-table tbody"), msg = $("#msg");
    try {
      const data = await api("/api/search/history/");
      const items = Array.isArray(data) ? data : (data && data.results) || [];
      if (!items.length) { notify(msg, "Hələ axtarış etməmisiniz.", "info"); return; }
      body.replaceChildren(...items.map((q) => h("tr", {},
        h("td", {}, new Date(q.created_at).toLocaleString("az")),
        h("td", {}, q.face_detected ? "Bəli" : "Xeyr"),
        h("td", {}, q.results_count))));
    } catch (e) {
      notify(msg, e.message, "warning");
    }
  }

  switch (document.body.dataset.page) {
    case "home": initHome(); break;
    case "login": initAuthForm("#login-form", "/api/auth/login/", ["identifier", "password"], "/"); break;
    case "register":
      initAuthForm("#register-form", "/api/auth/register/", ["username", "display_name", "email", "password"], "/gallery/");
      break;
    case "gallery": initGallery(); break;
    case "history": initHistory(); break;
  }
})();
