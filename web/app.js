/* Painel do Gerador de Vídeo Dark — JS sem framework.
   Roteamento por hash (#/dashboard, #/roteiro, ...). Toda ação mostra
   feedback na hora: carregando, ok, ou o erro com o motivo. */
(function () {
  "use strict";

  var PAGES = ["dashboard", "roteiro", "video", "slides", "custos", "biblioteca"];
  var NICHES = ["historia", "ciencia", "documentario", "financas", "desenvolvimento", "geopolitica"];
  var STRUCTURES = ["cronologica-invertida", "misterio-resolucao", "tese-antitese", "zoom-in-zoom-out", "linha-do-tempo-comparada", "pessoa-contra-sistema"];
  var PRE_RENDER = ["V09", "V10", "V12", "V17"];
  var PRE_PUBLISH = ["V01", "V02", "V03", "V04", "V05", "V06", "V07", "V08", "V11", "V13", "V14", "V15", "V16"];

  function $(id) { return document.getElementById(id); }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function setStatus(el, text, kind) {
    el.textContent = text;
    el.className = "status" + (kind ? " " + kind : "");
  }
  function busy(btn, on) {
    btn.disabled = !!on;
    btn.dataset.label = btn.dataset.label || btn.textContent;
    btn.textContent = on ? "Carregando…" : btn.dataset.label;
  }
  function api(path, opts) {
    return fetch(path, opts).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (data) {
        if (!res.ok) {
          var err = new Error((data && data.error) || ("HTTP " + res.status));
          err.status = res.status;
          err.data = data;
          throw err;
        }
        return data;
      });
    });
  }
  function post(path, body) {
    return api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  }
  function fileUrl(relPath) {
    return "/files/" + String(relPath || "").split("/").map(encodeURIComponent).join("/");
  }

  /* ---------- navegação ---------- */
  function currentPage() {
    var hash = (location.hash || "#/dashboard").replace(/^#\//, "");
    return PAGES.indexOf(hash) >= 0 ? hash : "dashboard";
  }
  function showPage(page) {
    PAGES.forEach(function (p) {
      $("page-" + p).classList.toggle("active", p === page);
    });
    document.querySelectorAll("#main-nav a").forEach(function (a) {
      if (a.dataset.page === page) { a.setAttribute("data-active", "true"); }
      else { a.removeAttribute("data-active"); }
    });
    $("sidebar").classList.remove("open");
    window.scrollTo(0, 0);
    if (page === "dashboard") loadDashboard();
    if (page === "video") loadPacks();
    if (page === "slides") loadDecks();
    if (page === "custos") loadCosts("USD");
    if (page === "biblioteca") loadLibrary();
  }
  window.addEventListener("hashchange", function () { showPage(currentPage()); });
  $("menu-btn").addEventListener("click", function () { $("sidebar").classList.toggle("open"); });
  document.querySelectorAll("[data-goto]").forEach(function (btn) {
    btn.addEventListener("click", function () { location.hash = "#/" + btn.dataset.goto; });
  });

  /* ---------- tabs (shadcn, JS puro) ---------- */
  document.addEventListener("click", function (ev) {
    var trigger = ev.target.closest ? ev.target.closest('[data-slot="tabs-trigger"]') : null;
    if (!trigger) return;
    var tabs = trigger.closest('[data-slot="tabs"]');
    if (!tabs) return;
    tabs.querySelectorAll('[data-slot="tabs-trigger"]').forEach(function (t) {
      t.setAttribute("data-state", t === trigger ? "active" : "inactive");
    });
    tabs.querySelectorAll('[data-slot="tabs-content"]').forEach(function (panel) {
      panel.hidden = panel.dataset.tab !== trigger.dataset.tab;
    });
  });

  /* ---------- dashboard ---------- */
  function envRow(name, ok, detail, optional) {
    var dotCls = ok ? "ok" : (optional ? "warn" : "bad");
    var pillCls = ok ? "pill-ok" : (optional ? "pill-warn" : "pill-bad");
    var label = ok ? "OK" : (optional ? "OPCIONAL" : "PENDENTE");
    return "<div class='env-item'>" +
      "<div class='env-item-title'><span class='dot " + dotCls + "'></span><strong>" + esc(name) + "</strong> " +
      "<span class='" + pillCls + "'>" + label + "</span></div>" +
      "<div class='muted'>" + esc(detail) + "</div></div>";
  }
  function renderEnvStatus(env) {
    var p = env.providers || {};
    var t = env.tools || {};
    var el = p.elevenlabs || {};
    var gtts = p.google_tts || {};
    var img = p.google_imagen || {};
    var veo = p.google_veo || {};
    var piper = p.piper_tts || {};
    var html = "";
    if (env.mode === "vercel") {
      html += "<div class='status warn'>" + esc(env.note || "Modo demo Vercel: execução real ocorre apenas localmente.") + "</div>";
    } else {
      var ready = !!env.ready_for_full_production;
      html += "<div class='status " + (ready ? "ok" : "warn") + "'>" +
        (ready
          ? "Ambiente completo pronto para narração, visuais e renderização MP4."
          : "Ambiente incompleto para produção completa — planejamento (dry-run) e roteiro funcionam normalmente.") +
        "</div>";
    }
    html += "<p class='muted'><strong>Arquivo .env:</strong> " +
      (env.env_file_present ? "encontrado" : "ausente (copie com <code>cp .env.example .env</code>)") +
      " · <strong>Motor de roteiro:</strong> " +
      (env.dark_script_engine_found ? "dark-script-engine externo" : "motor embutido (fallback ativo)") + "</p>";
    html += "<div class='env-grid'>" +
      envRow("ElevenLabs", !!el.configured,
        "Modelo: " + (el.model_id || "—") + " · Voz: " + (el.voice_configured ? "configurada" : "falta ELEVENLABS_VOICE_ID"), false) +
      envRow("Google TTS", !!gtts.configured,
        "Voz: " + (gtts.voice || "pt-BR-Neural2-B") + " (GOOGLE_API_KEY)", false) +
      envRow("Google Imagen", !!img.configured,
        "Modelo: " + (img.model || "imagen-3.0-generate-002") + " (GOOGLE_API_KEY)", false) +
      envRow("Google Veo", !!veo.configured,
        "Modelo: " + (veo.model || "veo-2.0-generate-001") + " (GOOGLE_API_KEY)", true) +
      envRow("Piper TTS (local)", !!piper.configured,
        "Gratuito, sem chave (defina PIPER_VOICE_MODEL)", true) +
      envRow("ffmpeg / ffprobe", !!(t.ffmpeg && t.ffprobe),
        "ffmpeg: " + (t.ffmpeg ? "ok" : "falta") + " · ffprobe: " + (t.ffprobe ? "ok" : "falta"), false) +
      "</div>";
    var missing = env.missing_for_full_production || [];
    var recommended = env.recommended_env_vars || [];
    if (missing.length || recommended.length) {
      html += "<div class='env-missing'><strong>O que falta configurar:</strong> ";
      if (missing.length) {
        html += "<span>Pendências: " + missing.map(function (m) { return "<code>" + esc(m) + "</code>"; }).join(", ") + ".</span> ";
      }
      if (recommended.length) {
        html += "<span>Recomendado no <code>.env</code>: " + recommended.map(function (v) { return "<code>" + esc(v) + "</code>"; }).join(", ") + ".</span>";
      }
      html += "</div>";
    }
    return html;
  }
  function loadEnvStatus() {
    var el = $("dash-env");
    if (!el) return;
    api("/api/env-status").then(function (env) {
      el.innerHTML = renderEnvStatus(env);
    }).catch(function (err) {
      el.innerHTML = "<p class='pill-bad'>Não consegui verificar o ambiente: " + esc(err.message) + "</p>";
    });
  }
  if ($("dash-env-refresh")) {
    $("dash-env-refresh").addEventListener("click", loadEnvStatus);
  }
  function loadDashboard() {
    loadEnvStatus();
    api("/api/dashboard").then(function (d) {
      var c = d.costs;
      $("dash-cards").innerHTML =
        stat("Gasto real no mês", "US$ " + c.month_real_usd.toFixed(2),
          "Registrado no ledger · " + esc(c.month) + ".", c.month_real_usd > 0) +
        stat("Estimado em dry-run", "US$ " + c.month_dry_run_estimate_usd.toFixed(2),
          "Estimativas — não é gasto.", false) +
        stat("Vídeos / planos", String(d.library.length),
          d.blocked.length + " pack(s) bloqueado(s).", d.blocked.length > 0) +
        stat("Orçamento (V17)", "US$ " + c.budget_usd.toFixed(2),
          "Execução real acima disso exige aprovação.", false);
      $("dash-recent").innerHTML = d.library.length
        ? "<ul class='file-list'>" + d.library.slice(0, 5).map(function (item) {
            return "<li><strong>" + esc(item.name) + "</strong> — " + esc(item.kind) +
              " · " + item.files.length + " arquivo(s)</li>";
          }).join("") + "</ul>"
        : "<p class='muted'>Nenhum vídeo ou plano ainda. Comece na página Roteiro.</p>";
      $("dash-blocked").innerHTML = d.blocked.length
        ? "<ul class='file-list'>" + d.blocked.map(function (b) {
            return "<li><strong>" + esc(b.title) + "</strong><br><span class='muted'>" +
              esc(b.errors.join("; ")) + "</span></li>";
          }).join("") + "</ul>"
        : "<p class='pill-ok'>Nada bloqueado. ✔</p>";
      $("dash-steps").innerHTML = d.next_steps.map(function (s) { return "<li>" + esc(s) + "</li>"; }).join("");
    }).catch(function (err) {
      $("dash-recent").innerHTML = "<p class='pill-bad'>Não consegui carregar o Dashboard: " + esc(err.message) + "</p>";
    });
  }
  function card(label, big, help) {
    return "<div class='card'><div class='label'>" + esc(label) + "</div><div class='big'>" +
      esc(big) + "</div><div class='muted'>" + esc(help) + "</div></div>";
  }
  function stat(label, big, help, alert) {
    return "<div class='stat" + (alert ? " stat-alert" : "") + "'><div class='stat-label'>" +
      esc(label) + "</div><div class='stat-big'>" + esc(big) + "</div><div class='stat-help'>" +
      esc(help) + "</div></div>";
  }

  /* ---------- roteiro ---------- */
  function fillSelect(el, values) {
    el.innerHTML = values.map(function (v) { return "<option value='" + v + "'>" + v + "</option>"; }).join("");
  }
  fillSelect($("brief-niche"), NICHES);
  fillSelect($("brief-structure"), STRUCTURES);
  $("brief-form").addEventListener("submit", function (ev) {
    ev.preventDefault();
    var btn = $("brief-submit");
    busy(btn, true);
    setStatus($("brief-status"), "Gerando roteiro no motor… (pode levar alguns segundos)");
    $("brief-result").innerHTML = "";
    post("/api/brief", {
      niche: $("brief-niche").value,
      topic: $("brief-topic").value,
      thesis: $("brief-thesis").value,
      insights: $("brief-insights").value,
      audience: $("brief-audience").value,
      duration_min: parseInt($("brief-duration").value, 10) || 10,
      video_type: $("brief-type").value,
      structure: $("brief-structure").value,
      approve: $("brief-approve").checked
    }).then(function (r) {
      busy(btn, false);
      if (!r.ok && !r.compliance) {
        setStatus($("brief-status"), "Não consegui gerar: " + (r.error || "erro desconhecido"), "bad");
        return;
      }
      setStatus($("brief-status"), r.note || "", r.approved ? "ok" : "warn");
      var html = "<p><span data-slot='badge' data-variant='" + (r.approved ? "default" : "destructive") + "'>" +
        (r.approved ? "APROVADO" : "BLOQUEADO — sem aprovação") + "</span></p>";
      if (r.compliance && r.compliance.length) {
        html += "<h3>Compliance Y01–Y16</h3><ul class='check-list'>" +
          r.compliance.map(function (c) {
            return "<li><span class='" + (c.passed ? "pill-ok'>✔ " : "pill-bad'>✘ ") + "</span><strong>" +
              esc(c.id) + "</strong> — " + esc(c.reason) + "</li>";
          }).join("") + "</ul>";
      }
      html += "<p><strong>Palavras:</strong> " + r.word_count +
        " · <strong>Duração estimada:</strong> " + ($("brief-duration").value || "?") + " min" +
        " · <strong>Artefatos:</strong> " + esc((r.artifacts || []).join(", ")) + "</p>";
      if (r.chapters && r.chapters.length) {
        html += "<h3>Capítulos</h3><ul class='file-list'>" +
          r.chapters.map(function (ch) { return "<li>" + esc(ch.time || "") + " — " + esc(ch.title || ""); }).join("") +
          "</ul>";
      }
      html += "<p class='muted'>Brief em: " + esc(r.brief_path || "") + " · Saída em: " + esc(r.out_dir || "") + "</p>";
      if (r.output) html += "<h3>Saída do motor</h3><pre>" + esc(r.output) + "</pre>";
      $("brief-result").innerHTML = html;
    }).catch(function (err) {
      busy(btn, false);
      setStatus($("brief-status"), "Não consegui gerar: " + err.message, "bad");
    });
  });

  /* ---------- vídeo ---------- */
  function loadPacks() {
    api("/api/packs").then(function (d) {
      var sel = $("video-pack");
      sel.innerHTML = d.packs.map(function (p) {
        return "<option value='" + esc(p.path) + "'>" + esc(p.title) +
          " (v" + esc(p.version) + " · " + esc(p.video_type) + " · " + p.duration_min + " min)</option>";
      }).join("") || "<option value=''>Nenhum pack encontrado</option>";
    }).catch(function (err) {
      setStatus($("video-status"), "Não consegui listar os packs: " + err.message, "bad");
    });
  }
  function renderPlan(r) {
    var html = "<div class='cards'>" +
      card("Tempo estimado", r.duration_min + " min", r.video_type + " · " + r.aspect) +
      card("Custo estimado (ElevenLabs)", "US$ " + r.estimated_cost_usd.toFixed(2),
        r.budget_exceeded ? "Acima do orçamento (US$ " + r.budget_usd.toFixed(2) + ") — execução real exige aprovação." : "Dentro do orçamento (US$ " + r.budget_usd.toFixed(2) + ").") +
      card("Cenas / capítulos", r.scenes.length + " / " + r.chapters.length,
        r.total_chars + " caracteres de narração.") +
      "</div>";
    html += "<div data-slot='tabs' data-orientation='horizontal'>" +
      "<div data-slot='tabs-list' data-variant='default' role='tablist'>" +
      "<button data-slot='tabs-trigger' data-tab='storyboard' data-state='active' role='tab'>Storyboard</button>" +
      "<button data-slot='tabs-trigger' data-tab='capitulos' data-state='inactive' role='tab'>Capítulos</button>" +
      "<button data-slot='tabs-trigger' data-tab='legendas' data-state='inactive' role='tab'>Legendas</button>" +
      "<button data-slot='tabs-trigger' data-tab='publicacao' data-state='inactive' role='tab'>Publicação</button>" +
      "</div>";
    html += "<div data-slot='tabs-content' data-tab='storyboard' role='tabpanel'>" +
      "<h2>Storyboard — grade por cena</h2><div class='grid-scenes'>" +
      r.scenes.map(function (s) {
        return "<div class='scene-card" + (s.code_animation_file ? " scene-chart" : "") + "'><span class='tag'>Cena " + s.index + " · " +
          s.start_sec + "s–" + s.end_sec + "s · " + esc(s.visual_type) + "</span>" +
          "<p><strong>Visual:</strong> " + esc(s.image_prompt.slice(0, 220)) + "</p>" +
          "<p class='muted'>" + esc(s.narration) + "</p>" +
          (s.code_animation_file ? "<p class='muted'>Animação por código: " + esc(s.code_animation_file) + " (V16)</p>" : "") +
          "</div>";
      }).join("") + "</div></div>";
    html += "<div data-slot='tabs-content' data-tab='capitulos' role='tabpanel' hidden>" +
      "<h2>Capítulos</h2><ul class='file-list'>" +
      r.chapters.map(function (c) { return "<li>" + esc(c.time) + " — " + esc(c.title) + "</li>"; }).join("") + "</ul></div>";
    html += "<div data-slot='tabs-content' data-tab='legendas' role='tabpanel' hidden>" +
      (r.srt ? "<h2>Legendas (SRT)</h2><pre>" + esc(r.srt.slice(0, 2000)) + "</pre>" : "<p class='muted'>Sem legendas neste plano.</p>") + "</div>";
    html += "<div data-slot='tabs-content' data-tab='publicacao' role='tabpanel' hidden>";
    if (r.publish_pack && r.publish_pack.checklist) {
      html += "<h2>Checklist pré-render</h2>" + checklistHtml(r.publish_pack.checklist, PRE_RENDER);
      html += "<h2>Checklist pré-publicação</h2>" + checklistHtml(r.publish_pack.checklist, PRE_PUBLISH);
      html += "<h2>Pack de publicação</h2><pre>" + esc(JSON.stringify(r.publish_pack, null, 2).slice(0, 3000)) + "</pre>";
    } else {
      html += "<p class='muted'>Sem pack de publicação neste plano.</p>";
    }
    html += "</div></div>";
    html += "<p class='muted'>Artefatos em: " + esc(r.out_dir) + " — " + esc((r.artifacts || []).join(", ")) + "</p>";
    return html;
  }
  function checklistHtml(checklist, ids) {
    var items = checklist.filter(function (c) { return ids.indexOf(c.id) >= 0; });
    if (!items.length) return "<p class='muted'>Sem itens.</p>";
    return "<ul class='check-list'>" + items.map(function (c) {
      return "<li><strong>" + esc(c.id) + "</strong> — " + esc(c.item || c.label || "") + "</li>";
    }).join("") + "</ul>";
  }
  var lastPlan = null;
  $("video-plan-btn").addEventListener("click", function () {
    var btn = $("video-plan-btn");
    busy(btn, true);
    setStatus($("video-status"), "Planejando em dry-run… (nada é gasto)");
    post("/api/plan", { pack: $("video-pack").value, style: $("video-style").value })
      .then(function (r) {
        busy(btn, false);
        if (!r.ok) { setStatus($("video-status"), "Plano reprovado: " + (r.errors || []).join("; "), "bad"); $("video-result").innerHTML = ""; return; }
        lastPlan = r;
        setStatus($("video-status"), "Plano pronto (dry-run): " + r.title + ". Nenhum áudio, imagem ou vídeo foi produzido.", "ok");
        $("video-result").innerHTML = renderPlan(r);
      })
      .catch(function (err) { busy(btn, false); setStatus($("video-status"), "Não consegui planejar: " + err.message, "bad"); });
  });
  $("video-audit-btn").addEventListener("click", function () {
    var btn = $("video-audit-btn");
    busy(btn, true);
    setStatus($("video-status"), "Auditando o pack…");
    post("/api/audit", { pack: $("video-pack").value })
      .then(function (r) {
        busy(btn, false);
        var html = "<h3>Auditoria — " + esc(r.title || "") + "</h3><ul class='check-list'>" +
          r.checks.map(function (c) {
            return "<li><span class='" + (c.passed ? "pill-ok'>✔ " : "pill-bad'>✘ ") + "</span>" + esc(c.label) + "</li>";
          }).join("") + "</ul>";
        if (r.errors && r.errors.length) html += "<p class='pill-bad'>" + esc(r.errors.join("; ")) + "</p>";
        setStatus($("video-status"), r.ok ? "Pack aprovado na auditoria." : "Pack reprovado na auditoria — veja os itens.", r.ok ? "ok" : "bad");
        $("video-result").innerHTML = html;
      })
      .catch(function (err) { busy(btn, false); setStatus($("video-status"), "Não consegui auditar: " + err.message, "bad"); });
  });
  var generateDialog = $("generate-dialog");
  $("video-generate-btn").addEventListener("click", function () {
    if (!$("video-approve").checked) {
      setStatus($("video-status"), "Para gerar, marque 'Li o plano e aprovo a execução real' — é o portão humano (V09).", "warn");
      return;
    }
    var packLabel = $("video-pack").selectedOptions.length ? $("video-pack").selectedOptions[0].textContent : $("video-pack").value;
    var estimate = lastPlan
      ? "<p><strong>Custo estimado (ElevenLabs):</strong> US$ " + lastPlan.estimated_cost_usd.toFixed(2) +
        " · <strong>Orçamento (V17):</strong> US$ " + lastPlan.budget_usd.toFixed(2) +
        (lastPlan.budget_exceeded ? " — <span class='pill-bad'>acima do orçamento</span>" : " — dentro do orçamento") + "</p>"
      : "<p class='pill-warn'>Sem estimativa ainda — planeje primeiro (botão Planejar) para ver o custo antes de gerar.</p>";
    $("generate-dialog-body").innerHTML =
      "<p><strong>Pack:</strong> " + esc(packLabel) + "<br><strong>Estilo:</strong> " + esc($("video-style").value) + "</p>" + estimate;
    generateDialog.showModal();
  });
  $("generate-dialog-cancel").addEventListener("click", function () { generateDialog.close(); });
  $("generate-dialog-close").addEventListener("click", function () { generateDialog.close(); });
  $("generate-dialog-confirm").addEventListener("click", function () {
    generateDialog.close();
    var btn = $("video-generate-btn");
    busy(btn, true);
    setStatus($("video-status"), "Executando com aprovação… (o custo entra no ledger como gasto real)");
    post("/api/generate", { pack: $("video-pack").value, style: $("video-style").value, approve: true })
      .then(function (r) {
        busy(btn, false);
        if (!r.ok) {
          setStatus($("video-status"), "Execução bloqueada: " + (r.error || (r.stages || []).map(function (s) { return s.detail; }).join("; ")), "bad");
          return;
        }
        setStatus($("video-status"), "Execução registrada. " + (r.note || ""), r.budget_exceeded ? "warn" : "ok");
        $("video-result").innerHTML =
          "<p><strong>Custo estimado:</strong> US$ " + r.estimated_cost_usd.toFixed(2) +
          " · <strong>Orçamento:</strong> US$ " + r.budget_usd.toFixed(2) + "</p>" +
          "<ul class='check-list'>" + r.stages.map(function (s) {
            return "<li><strong>" + esc(s.stage) + "</strong> (" + esc(s.status) + ") — " + esc(s.detail) + "</li>";
          }).join("") + "</ul>" +
          "<p class='muted'>Artefatos em: " + esc(r.out_dir) + "</p>";
      })
      .catch(function (err) { busy(btn, false); setStatus($("video-status"), "Não consegui executar: " + err.message, "bad"); });
  });

  function renderMissingEnvWarning(title, err) {
    var data = (err && err.data) || {};
    var vars = (data.missing_env_vars && data.missing_env_vars.length)
      ? data.missing_env_vars
      : (data.missing_for_full_production || []);
    var html = "<div class='panel env-warning'><h3>" + esc(title) + "</h3>" +
      "<p class='pill-bad'>" + esc(err ? err.message : "Provedor indisponível.") + "</p>";
    if (vars.length) {
      html += "<p><strong>Variáveis faltantes no <code>.env</code>:</strong></p><ul class='check-list'>" +
        vars.map(function (v) { return "<li><code>" + esc(v) + "</code></li>"; }).join("") +
        "</ul>";
    }
    html += "<p class='muted'>" + esc(data.env_hint || "Copie .env.example para .env e preencha as chaves antes de executar com aprovação.") + "</p></div>";
    return html;
  }

  $("video-narrate-btn").addEventListener("click", function () {
    var btn = $("video-narrate-btn");
    var approve = $("video-approve").checked;
    var provider = $("video-provider") ? $("video-provider").value : "auto";
    busy(btn, true);
    setStatus($("video-status"), approve ? "Sintetizando narração cena a cena…" : "Planejando narração (dry-run)…");
    post("/api/narrate", { pack: $("video-pack").value, provider: provider, scene: null, approve: approve })
      .then(function (r) {
        busy(btn, false);
        if (!r.ok) {
          setStatus($("video-status"), "Narração bloqueada: " + (r.error || "erro desconhecido"), "bad");
          return;
        }
        if (r.dry_run) {
          setStatus($("video-status"), r.note || "Plano de narração pronto (dry-run). Nenhum áudio foi produzido.", "ok");
          $("video-result").innerHTML =
            "<div class='cards'>" +
            card("Provedor", r.provider || "auto", r.model_id || "sem chave (dry-run)") +
            card("Custo estimado", "US$ " + Number(r.estimated_cost_usd || 0).toFixed(2),
              r.budget_exceeded ? "Acima do orçamento (US$ " + Number(r.budget_usd || 0).toFixed(2) + ") — exige aprovação." : "Dentro do orçamento.") +
            card("Cenas / chunks", String(r.scenes_count || 0) + " / " + String(r.total_chunks || 0),
              String(r.total_chars || 0) + " caracteres") +
            "</div><p class='muted'>Plano em: " + esc(r.out_dir || "") + "</p>";
          return;
        }
        setStatus($("video-status"), r.note || "Narração concluída com aprovação.", "ok");
        var filesHtml = (r.files || []).map(function (f) {
          var url = f.audio_url || "";
          var dur = f.measured_sec != null ? (Number(f.measured_sec).toFixed(2) + "s") : "duração não medida";
          return "<li><div class='file-row'>" +
            (url ? "<a href='" + esc(url) + "' download>" + esc(f.filename) + "</a>" : esc(f.filename)) +
            " <span class='muted'>(" + dur + " · " + f.chunks + " chunk(s))</span></div>" +
            (url ? "<div class='media-preview'><audio controls preload='metadata' src='" + esc(url) + "'></audio></div>" : "") +
            "</li>";
        }).join("");
        $("video-result").innerHTML =
          "<h3>Áudios da narração (" + esc(r.provider || "") + ")</h3>" +
          "<p><strong>Custo estimado:</strong> US$ " + Number(r.estimated_cost_usd || 0).toFixed(2) + "</p>" +
          "<ul class='file-list'>" + filesHtml + "</ul>" +
          "<p class='muted'>Artefatos em: " + esc(r.out_dir || "") + "</p>";
      })
      .catch(function (err) {
        busy(btn, false);
        setStatus($("video-status"), "Não consegui narrar: " + err.message, "bad");
        if (err.data && ((err.data.missing_env_vars && err.data.missing_env_vars.length) || (err.data.missing_for_full_production && err.data.missing_for_full_production.length) || err.message.indexOf(".env") >= 0)) {
          $("video-result").innerHTML = renderMissingEnvWarning("Configuração necessária no .env para narrar", err);
        }
      });
  });

  $("video-produce-btn").addEventListener("click", function () {
    var btn = $("video-produce-btn");
    var approve = $("video-approve").checked;
    var approveMotion = $("video-approve-motion") ? $("video-approve-motion").checked : false;
    var previewOnly = $("video-preview-only") ? $("video-preview-only").checked : false;
    var provider = $("video-provider") ? $("video-provider").value : "auto";
    busy(btn, true);
    setStatus($("video-status"), approve ? "Executando produção completa (narração → retime → visuais → MP4)…" : "Planejando produção completa (dry-run)…");
    post("/api/produce", {
      pack: $("video-pack").value,
      style: $("video-style").value,
      provider: provider,
      approve: approve,
      approve_motion_map: approveMotion,
      preview_only: previewOnly,
      max_video_clips: 0,
      with_shorts: false
    })
      .then(function (r) {
        busy(btn, false);
        if (r.dry_run) {
          setStatus($("video-status"), r.note || "Plano de produção pronto (dry-run). Nenhum áudio, imagem ou vídeo foi produzido.", "ok");
          $("video-result").innerHTML =
            "<div class='cards'>" +
            card("Provedor", r.resolved_provider || "none", "Preferência: " + provider) +
            card("Custo estimado", "US$ " + Number(r.estimated_cost_usd || 0).toFixed(2),
              r.budget_exceeded ? "Acima do orçamento (US$ " + Number(r.budget_usd || 0).toFixed(2) + ")" : "Dentro do orçamento (US$ " + Number(r.budget_usd || 0).toFixed(2) + ")") +
            card("Prontidão", (r.readiness && r.readiness.ready_for_full_production) ? "Pronto" : "Incompleto",
              "Veja detalhes no Dashboard") +
            "</div><p class='muted'>Plano gravado em: " + esc(r.out_dir || "") + "</p>";
          return;
        }
        if (r.preview_only) {
          setStatus($("video-status"), r.note || "Prévia V14 concluída (até 3 cenas).", "ok");
          var previews = ((r.visuals && r.visuals.files) || []).map(function (f) {
            return "<div class='scene-card'><span class='tag'>Cena " + f.scene_number + "</span>" +
              (f.url ? "<img class='preview-img' src='" + esc(f.url) + "' alt='Cena " + f.scene_number + "'>" : "") +
              "<p class='muted'>" + esc(f.filename || "") + "</p></div>";
          }).join("");
          $("video-result").innerHTML = "<h3>Prévia visual (V14)</h3><div class='grid-scenes'>" + previews + "</div>" +
            "<p class='muted'>Artefatos em: " + esc(r.out_dir || "") + "</p>";
          return;
        }
        setStatus($("video-status"), r.note || "Vídeo produzido com sucesso!", "ok");
        var html = "";
        if (r.video_url) {
          html += "<div class='panel video-player'>" +
            "<h3>Vídeo final (MP4)</h3>" +
            "<video controls preload='metadata' src='" + esc(r.video_url) + "'></video>" +
            "<div class='btn-row' style='margin-top:12px'>" +
            "<a class='btn' data-slot='button' data-variant='default' href='" + esc(r.video_url) + "' download>Baixar video_final.mp4</a>" +
            "</div></div>";
        }
        html += "<p class='muted'>Produção em: " + esc(r.out_dir || "") + "</p>";
        $("video-result").innerHTML = html;
      })
      .catch(function (err) {
        busy(btn, false);
        var isBlocked = err.data && err.data.blocked;
        setStatus($("video-status"), (isBlocked ? "Produção bloqueada: " : "Não consegui produzir: ") + err.message, isBlocked ? "warn" : "bad");
        if (err.data && ((err.data.missing_env_vars && err.data.missing_env_vars.length) || (err.data.missing_for_full_production && err.data.missing_for_full_production.length) || err.message.indexOf(".env") >= 0)) {
          $("video-result").innerHTML = renderMissingEnvWarning("Configuração necessária no .env para produzir vídeo", err);
        }
      });
  });

  /* ---------- slides ---------- */
  function loadDecks() {
    api("/api/decks").then(function (d) {
      $("slides-deck").innerHTML = d.decks.map(function (x) {
        return "<option value='" + esc(x.path) + "'>" + esc(x.name) + "</option>";
      }).join("") || "<option value=''>Nenhum deck de exemplo</option>";
    }).catch(function () { /* deck de exemplo é opcional */ });
  }
  $("slides-btn").addEventListener("click", function () {
    var btn = $("slides-btn");
    var file = $("slides-file").files[0];
    busy(btn, true);
    setStatus($("slides-status"), "Lendo o deck e criando o plano…");
    var done = function (r) {
      busy(btn, false);
      if (!r.ok) { setStatus($("slides-status"), "Não consegui criar o plano: " + (r.error || "erro desconhecido"), "bad"); $("slides-result").innerHTML = ""; return; }
      setStatus($("slides-status"), "Plano pronto (dry-run): " + r.title + " — " + r.scenes.length + " cenas, " +
        Math.round(r.total_sec) + "s no total. Nenhum áudio ou vídeo foi produzido.", "ok");
      var html = "<div class='cards'>" +
        card("Duração total", Math.round(r.total_sec) + "s", "~150 palavras/min") +
        card("Custo estimado (ElevenLabs)", "US$ " + r.estimated_cost_usd.toFixed(2), r.total_chars + " caracteres de narração.") +
        card("Aspecto", r.aspect, "Pad/letterbox — texto nunca cortado.") +
        "</div><h2>Prévia dos slides</h2><div class='filmstrip'>" +
        r.scenes.map(function (s) {
          return "<div class='scene-card'><span class='tag'>Slide " + s.slide + " · " +
            s.start_sec + "s–" + s.end_sec + "s (" + s.duration_sec + "s)</span>" +
            "<p><strong>" + esc(s.title) + "</strong></p><p class='muted'>" + esc(s.narration) + "</p>" +
            "<p class='muted'>" + esc(s.visual) + "</p></div>";
        }).join("") + "</div>" +
        "<h2>Legendas (SRT)</h2><pre>" + esc(r.srt || "") + "</pre>" +
        "<p class='muted'>Artefatos em: " + esc(r.out_dir) + " — " + esc((r.artifacts || []).join(", ")) + "</p>";
      $("slides-result").innerHTML = html;
    };
    if (file) {
      var fd = new FormData();
      fd.append("deck", file);
      fd.append("aspect", $("slides-aspect").value);
      fetch("/api/slides", { method: "POST", body: fd }).then(function (res) { return res.json(); })
        .then(done)
        .catch(function (err) { busy(btn, false); setStatus($("slides-status"), "Não consegui criar o plano: " + err.message, "bad"); });
    } else {
      post("/api/slides", { deck: $("slides-deck").value, aspect: $("slides-aspect").value })
        .then(done)
        .catch(function (err) { busy(btn, false); setStatus($("slides-status"), "Não consegui criar o plano: " + err.message, "bad"); });
    }
  });

  /* ---------- custos ---------- */
  var costsCurrency = "USD";
  function loadCosts(currency) {
    costsCurrency = currency || costsCurrency;
    api("/api/costs?currency=" + costsCurrency).then(function (d) {
      var s = d.summary;
      $("costs-hero").innerHTML =
        "<div class='cost-hero'><div class='kicker'>Gasto real · acumulado</div>" +
        "<div class='cost-total'>US$ " + s.total_real_usd.toFixed(2) +
        (costsCurrency === "BRL" ? " <span class='muted' style='font-size:1.2rem'>· R$ " + d.total_real_brl.toFixed(2) + "</span>" : "") +
        "</div><div class='cost-sub'>" + s.real_runs + " execução(ões) real(is) · " +
        "taxa de referência US$ 1 = R$ " + d.fx_usd_brl + " (" + d.fx_rate_date + ") — conferir antes de gastar.</div></div>";
      $("costs-cards").innerHTML =
        card("Estimado em dry-run", "US$ " + s.total_dry_run_estimate_usd.toFixed(2),
          s.dry_runs + " dry-run(s) — não é gasto.") +
        card("Orçamento (V17)", "US$ " + d.budget_usd.toFixed(2),
          "Execução real acima disso exige aprovação.");
      $("costs-chart").innerHTML = barChart(s.by_video_usd, "Por vídeo");
      $("costs-by-video").innerHTML = table(s.by_video_usd);
      $("costs-by-provider").innerHTML = table(s.by_provider_usd);
      $("costs-budget").innerHTML = "<p>Orçamento configurado: <strong>US$ " + d.budget_usd.toFixed(2) +
        "</strong> (config/costs.yaml).<br>Gasto real no mês (" + esc(d.month) + "): <strong>US$ " +
        d.month_real_usd.toFixed(2) + "</strong>.</p>" +
        (s.total_real_usd > d.budget_usd
          ? "<p class='pill-bad'>Atenção: o gasto acumulado passou do orçamento de uma execução — revise antes da próxima execução real.</p>"
          : "<p class='pill-ok'>Gasto acumulado dentro do orçamento de referência.</p>");
      $("costs-entries").innerHTML = d.entries.length
        ? "<div data-slot='table-container'><table data-slot='table'><thead data-slot='table-header'><tr data-slot='table-row'><th data-slot='table-head'>Quando</th><th data-slot='table-head'>Vídeo</th><th data-slot='table-head'>Provedor</th><th data-slot='table-head'>Item</th><th data-slot='table-head'>Total (US$)</th><th data-slot='table-head'>Tipo</th></tr></thead><tbody data-slot='table-body'>" +
          d.entries.slice().reverse().map(function (e) {
            return "<tr data-slot='table-row'><td data-slot='table-cell'>" + esc(e.ts.slice(0, 16).replace("T", " ")) + "</td><td data-slot='table-cell'>" + esc(e.video.slice(0, 40)) +
              "</td><td data-slot='table-cell'>" + esc(e.provider) + "</td><td data-slot='table-cell'>" + esc(e.item) + "</td><td data-slot='table-cell'>" + e.total_usd.toFixed(2) +
              "</td><td data-slot='table-cell'>" + (e.dry_run ? "dry-run" : "real") + (e.price_unverified ? " · preço não verificado" : "") + "</td></tr>";
          }).join("") + "</tbody></table></div>"
        : "<p class='muted'>Nenhuma execução registrada ainda.</p>";
      $("costs-report").textContent = d.report_md + "\n" + d.plain;
    }).catch(function (err) {
      $("costs-chart").innerHTML = "<p class='pill-bad'>Não consegui carregar os custos: " + esc(err.message) + "</p>";
    });
  }
  function barChart(map, title) {
    var entries = Object.entries(map || {});
    if (!entries.length) return "<p class='muted'>Nada gasto ainda — só estimativas de dry-run.</p>";
    var max = Math.max.apply(null, entries.map(function (kv) { return kv[1]; }));
    return entries.sort(function (a, b) { return b[1] - a[1]; }).map(function (kv) {
      var pct = max ? Math.round((kv[1] / max) * 100) : 0;
      return "<div class='bar-row'><span class='bar-label'>" + esc(kv[0].slice(0, 32)) +
        "</span><span class='bar-track'><span class='bar-fill' style='display:block;width:" + pct + "%'></span></span>" +
        "<span class='bar-value'>US$ " + kv[1].toFixed(2) + "</span></div>";
    }).join("");
  }
  function table(map) {
    var entries = Object.entries(map || {});
    if (!entries.length) return "<p class='muted'>Nada aqui ainda.</p>";
    return "<div data-slot='table-container'><table data-slot='table'><tbody data-slot='table-body'>" + entries.sort(function (a, b) { return b[1] - a[1]; }).map(function (kv) {
      return "<tr data-slot='table-row'><td data-slot='table-cell'>" + esc(kv[0]) + "</td><td data-slot='table-cell'>US$ " + kv[1].toFixed(2) + "</td></tr>";
    }).join("") + "</tbody></table></div>";
  }
  $("costs-usd-btn").addEventListener("click", function () { loadCosts("USD"); });
  $("costs-brl-btn").addEventListener("click", function () { loadCosts("BRL"); });
  $("costs-refresh-btn").addEventListener("click", function () { loadCosts(costsCurrency); });

  /* ---------- biblioteca ---------- */
  function loadLibrary() {
    api("/api/library").then(function (d) {
      $("library-list").innerHTML = d.items.length
        ? d.items.map(function (item) {
            var isVideo = item.kind.indexOf("mp4") >= 0;
            return "<div class='lib-item'><h3>" + esc(item.name) +
              " <span data-slot='badge' data-variant='" + (isVideo ? "default" : "secondary") + "'>" + esc(item.kind) + "</span></h3>" +
              "<p class='muted'>Atualizado em " + esc(item.mtime.replace("T", " ")) + "</p>" +
              "<ul class='file-list'>" + item.files.map(function (f) {
                var url = fileUrl(f.path);
                var lower = f.path.toLowerCase();
                var media = "";
                if (lower.endsWith(".mp4")) {
                  media = "<div class='media-preview'><video controls preload='metadata' src='" + esc(url) + "'></video></div>";
                } else if (lower.endsWith(".mp3") || lower.endsWith(".wav")) {
                  media = "<div class='media-preview'><audio controls preload='metadata' src='" + esc(url) + "'></audio></div>";
                }
                return "<li><div class='file-row'><a href='" + esc(url) + "' download>" + esc(f.path) +
                  "</a> <span class='muted'>(" + (f.size / 1024).toFixed(1) + " KB)</span></div>" + media + "</li>";
              }).join("") + "</ul></div>";
          }).join("")
        : "<p class='muted'>" + esc(d.note || "Nenhum projeto em out/ ainda. Gere um roteiro ou planeje um vídeo.") + "</p>";
    }).catch(function (err) {
      $("library-list").innerHTML = "<p class='pill-bad'>Não consegui carregar a Biblioteca: " + esc(err.message) + "</p>";
    });
  }
  $("library-refresh-btn").addEventListener("click", loadLibrary);

  /* ---------- início ---------- */
  api("/health").catch(function () { return api("/api/health"); }).then(function (h) {
    $("health-badge").textContent = "v" + h.version + " · " + (h.mode || "local");
  }).catch(function () {
    $("health-badge").textContent = "servidor fora do ar";
  });
  showPage(currentPage());
})();
