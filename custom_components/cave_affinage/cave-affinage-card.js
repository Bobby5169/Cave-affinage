class CaveAffinageCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
    this._activeTab = "sechoir";
    this._selectedWeightItemId = null;
    this._renderedOnce = false;
  }

  static getStubConfig() {
    return {
      title: "Cave d'Affinage",
      prefix: "cave_d_affinage",
    };
  }

  setConfig(config) {
    this._config = {
      title: config.title || "Cave d'Affinage",
      prefix: config.prefix || "cave_d_affinage",
    };
    this._renderedOnce = false;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  getCardSize() {
    return 9;
  }

  _e(domain, suffix) {
    return `${domain}.${this._config.prefix}_${suffix}`;
  }

  _state(entityId, fallback = "") {
    if (!this._hass || !this._hass.states[entityId]) return fallback;
    return this._hass.states[entityId].state;
  }

  _attr(entityId, attrName, fallback = null) {
    if (!this._hass || !this._hass.states[entityId]) return fallback;
    return this._hass.states[entityId].attributes[attrName] ?? fallback;
  }

  _callService(domain, service, data = {}) {
    if (!this._hass) return;
    this._hass.callService(domain, service, data);
  }

  _setNumber(suffix, value) {
    const num = Number(value);
    if (Number.isNaN(num)) return;
    this._callService("number", "set_value", {
      entity_id: this._e("number", suffix),
      value: num,
    });
  }

  _setText(suffix, value) {
    this._callService("text", "set_value", {
      entity_id: this._e("text", suffix),
      value: String(value ?? ""),
    });
  }

  _setSelect(suffix, option) {
    this._callService("select", "select_option", {
      entity_id: this._e("select", suffix),
      option: String(option),
    });
  }

  _toggleSmoked(checked) {
    this._callService("switch", checked ? "turn_on" : "turn_off", {
      entity_id: this._e("switch", "piece_fumee"),
    });
  }

  _pressButton(suffix) {
    this._callService("button", "press", {
      entity_id: this._e("button", suffix),
    });
  }

  _escapeHtml(str) {
    return String(str ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  _buildWeightSvg(item) {
    const logs = Array.isArray(item?.weight_logs) ? item.weight_logs : [];
    if (logs.length < 2) {
      return `<div class="muted">Ajoute au moins 2 pesées pour tracer la courbe de perte de poids de <strong>${this._escapeHtml(item?.name || "la pièce")}</strong>.</div>`;
    }

    const w = 480;
    const h = 150;
    const padL = 42;
    const padR = 14;
    const padT = 14;
    const padB = 24;
    const plotW = w - padL - padR;
    const plotH = h - padT - padB;

    const weights = logs.map((l) => Number(l.weight_g));
    const target = Number(item.target_weight_g);
    const minVal = Math.min(...weights, ...(Number.isFinite(target) ? [target] : [])) * 0.97;
    const maxVal = Math.max(...weights) * 1.02;
    const span = Math.max(1, maxVal - minVal);

    const pts = weights.map((val, idx) => {
      const x = padL + (idx / (weights.length - 1)) * plotW;
      const y = padT + (1 - (val - minVal) / span) * plotH;
      return { x, y, val, label: (logs[idx].recorded_at || "").slice(5, 10) };
    });

    const polyline = pts.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
    const targetY = Number.isFinite(target)
      ? padT + (1 - (target - minVal) / span) * plotH
      : null;

    const circles = pts
      .map(
        (p) =>
          `<circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="3.5" fill="var(--primary-color, #03a9f4)"><title>${p.label}: ${p.val} g</title></circle>`
      )
      .join("");

    const xLabels = pts
      .filter((_, i) => i === 0 || i === pts.length - 1 || i === Math.floor(pts.length / 2))
      .map(
        (p) =>
          `<text x="${p.x.toFixed(1)}" y="${h - 5}" text-anchor="middle" font-size="10" fill="var(--secondary-text-color, #888)">${this._escapeHtml(p.label)}</text>`
      )
      .join("");

    const targetLine =
      targetY !== null && targetY >= padT && targetY <= padT + plotH
        ? `<line x1="${padL}" y1="${targetY.toFixed(1)}" x2="${w - padR}" y2="${targetY.toFixed(1)}" stroke="#4caf50" stroke-dasharray="4 3" stroke-width="1.2"/><text x="${w - padR}" y="${(targetY - 3).toFixed(1)}" text-anchor="end" font-size="9" fill="#4caf50">Obj ${target}g</text>`
        : "";

    return `
      <div class="chart-box">
        <div class="chart-title">Courbe de poids — ${this._escapeHtml(item.name)} (#${item.id})</div>
        <svg viewBox="0 0 ${w} ${h}" class="svg-chart">
          <line x1="${padL}" y1="${padT}" x2="${padL}" y2="${padT + plotH}" stroke="var(--divider-color, #555)" stroke-width="1"/>
          <line x1="${padL}" y1="${padT + plotH}" x2="${w - padR}" y2="${padT + plotH}" stroke="var(--divider-color, #555)" stroke-width="1"/>
          <text x="${padL - 5}" y="${padT + 8}" text-anchor="end" font-size="9" fill="var(--secondary-text-color, #888)">${Math.round(maxVal)}g</text>
          <text x="${padL - 5}" y="${padT + plotH}" text-anchor="end" font-size="9" fill="var(--secondary-text-color, #888)">${Math.round(minVal)}g</text>
          ${targetLine}
          <polyline fill="none" stroke="var(--primary-color, #03a9f4)" stroke-width="2.2" points="${polyline}"/>
          ${circles}
          ${xLabels}
        </svg>
      </div>
    `;
  }

  _buildEnvSvg(history) {
    const ptsRaw = (Array.isArray(history) ? history : []).filter(
      (p) => p.temperature !== null || p.humidity !== null
    );
    if (ptsRaw.length < 2) {
      return `<div class="muted">Historique T°/HR en cours de collecte (2 relevés minimum nécessaires pour le graphique SVG).</div>`;
    }

    const w = 480;
    const h = 150;
    const padL = 36;
    const padR = 36;
    const padT = 14;
    const padB = 22;
    const plotW = w - padL - padR;
    const plotH = h - padT - padB;

    const temps = ptsRaw.map((p) => (p.temperature !== null ? Number(p.temperature) : null));
    const validT = temps.filter((v) => v !== null);
    const minT = validT.length ? Math.min(...validT) - 1 : 0;
    const maxT = validT.length ? Math.max(...validT) + 1 : 25;
    const spanT = Math.max(1, maxT - minT);

    const hums = ptsRaw.map((p) => (p.humidity !== null ? Number(p.humidity) : null));
    const validH = hums.filter((v) => v !== null);
    const minH = validH.length ? Math.max(0, Math.min(...validH) - 3) : 40;
    const maxH = validH.length ? Math.min(100, Math.max(...validH) + 3) : 95;
    const spanH = Math.max(1, maxH - minH);

    const tempCoords = [];
    const humCoords = [];
    ptsRaw.forEach((p, idx) => {
      const x = padL + (idx / (ptsRaw.length - 1)) * plotW;
      if (p.temperature !== null) {
        const y = padT + (1 - (Number(p.temperature) - minT) / spanT) * plotH;
        tempCoords.push(`${x.toFixed(1)},${y.toFixed(1)}`);
      }
      if (p.humidity !== null) {
        const y = padT + (1 - (Number(p.humidity) - minH) / spanH) * plotH;
        humCoords.push(`${x.toFixed(1)},${y.toFixed(1)}`);
      }
    });

    const tPoly =
      tempCoords.length >= 2
        ? `<polyline fill="none" stroke="#ff7043" stroke-width="2" points="${tempCoords.join(" ")}"/>`
        : "";
    const hPoly =
      humCoords.length >= 2
        ? `<polyline fill="none" stroke="#29b6f6" stroke-width="2" points="${humCoords.join(" ")}"/>`
        : "";

    return `
      <div class="chart-box">
        <div class="chart-title">
          Courbes SVG — <span style="color:#ff7043">T° (${minT.toFixed(1)}–${maxT.toFixed(1)}°C)</span> &amp; <span style="color:#29b6f6">HR (${minH.toFixed(0)}–${maxH.toFixed(0)}%)</span>
        </div>
        <svg viewBox="0 0 ${w} ${h}" class="svg-chart">
          <line x1="${padL}" y1="${padT + plotH}" x2="${w - padR}" y2="${padT + plotH}" stroke="var(--divider-color, #555)" stroke-width="1"/>
          ${tPoly}
          ${hPoly}
        </svg>
      </div>
    `;
  }

  _render() {
    if (!this._hass || !this.shadowRoot) return;

    const climateEntity = `climate.${this._config.prefix}`;
    const tempSensor = this._e("sensor", "temperature_cave");
    const humSensor = this._e("sensor", "hygrometrie_cave");
    const cycleSensor = this._e("sensor", "cycle_en_cours");
    const itemsSensor = this._e("sensor", "pieces_en_sechage");

    const tempVal = this._state(tempSensor, "--");
    const humVal = this._state(humSensor, "--");
    const cycleVal = this._state(cycleSensor, "idle");
    const activeCount = this._state(itemsSensor, "0");

    const targetTemp = this._attr(climateEntity, "temperature", "--");
    const targetHum = this._attr(climateEntity, "humidity", "--");

    const hystTemp = this._state(this._e("number", "hysteresis_temperature"), "0.5");
    const hystHum = this._state(this._e("number", "hysteresis_hygrometrie"), "3.0");

    const items = this._attr(itemsSensor, "items", []) || [];
    const historyItems = this._attr(itemsSensor, "history_items", []) || [];
    const avgByType = this._attr(itemsSensor, "avg_duration_by_type", {}) || {};
    const envHistory = this._attr(itemsSensor, "env_history", []) || [];

    const newName = this._state(this._e("text", "nom_nouvelle_piece"), "");
    const newType = this._state(this._e("select", "type_nouvelle_piece"), "saucisson");
    const newTypeOptions = this._attr(this._e("select", "type_nouvelle_piece"), "options", [
      "saucisson",
      "saucisse_seche",
      "coppa",
      "lonzo",
      "jambon",
      "pancetta",
      "magret",
      "fromage",
      "autre",
    ]);
    const initWeight = this._state(this._e("number", "poids_initial"), "500");
    const targetWeight = this._state(this._e("number", "poids_objectif"), "325");

    const prepMethod = this._state(this._e("select", "methode_preparation"), "Sous vide");
    const prepMethodOptions = this._attr(this._e("select", "methode_preparation"), "options", [
      "Sous vide",
      "Enfouissement (sel / épices)",
      "Saumure",
      "Frottage à sec",
      "Emboussage direct",
      "Autre",
    ]);
    const saltG = this._state(this._e("number", "quantite_sel"), "15");
    const spices = this._state(this._e("text", "epices_aromates"), "");
    const smoked = this._state(this._e("switch", "piece_fumee"), "off") === "on";
    const smokeHours = this._state(this._e("number", "duree_fumage"), "0");
    const smokeWood = this._state(this._e("text", "bois_fumage"), "");
    const prepNotes = this._state(this._e("text", "notes_preparation"), "");

    const itemId = this._state(this._e("number", "id_piece"), "1");
    const logWeight = this._state(this._e("number", "poids_releve"), "450");
    const logNotes = this._state(this._e("text", "note_pesee"), "");
    const evalRating = this._state(this._e("number", "note_evaluation"), "8");
    const evalNotes = this._state(this._e("text", "commentaire_evaluation"), "");
    const closeAction = this._state(this._e("select", "action_cloture"), "completed");
    const closeActionOptions = this._attr(this._e("select", "action_cloture"), "options", [
      "completed",
      "archived",
      "deleted",
    ]);

    if (!this._renderedOnce) {
      this.shadowRoot.innerHTML = `
        <style>
          ha-card {
            padding: 16px;
            display: flex;
            flex-direction: column;
            gap: 16px;
          }
          .header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 8px;
          }
          .title {
            font-size: 1.2rem;
            font-weight: 600;
          }
          .badge {
            background: var(--primary-color);
            color: var(--text-primary-color, #fff);
            padding: 4px 10px;
            border-radius: 999px;
            font-size: 0.8rem;
            font-weight: 500;
          }
          .kpi-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
            gap: 10px;
          }
          .kpi {
            background: var(--secondary-background-color);
            border-radius: 10px;
            padding: 10px 12px;
          }
          .kpi-label {
            font-size: 0.75rem;
            opacity: 0.75;
          }
          .kpi-val {
            font-size: 1.15rem;
            font-weight: 700;
            margin-top: 2px;
          }
          .kpi-sub {
            font-size: 0.72rem;
            opacity: 0.7;
            margin-top: 2px;
          }
          .tabs {
            display: flex;
            gap: 6px;
            flex-wrap: wrap;
            border-bottom: 1px solid var(--divider-color);
            padding-bottom: 8px;
          }
          .tab-btn {
            border: 1px solid var(--divider-color);
            background: transparent;
            color: var(--primary-text-color);
            padding: 6px 12px;
            border-radius: 8px;
            cursor: pointer;
            font-size: 0.85rem;
          }
          .tab-btn.active {
            background: var(--primary-color);
            color: var(--text-primary-color, #fff);
            border-color: var(--primary-color);
            font-weight: 600;
          }
          .section {
            display: flex;
            flex-direction: column;
            gap: 12px;
          }
          .grid-2 {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 10px;
          }
          .field {
            display: flex;
            flex-direction: column;
            gap: 4px;
          }
          .field label {
            font-size: 0.8rem;
            opacity: 0.85;
          }
          input, select {
            padding: 8px 10px;
            border-radius: 8px;
            border: 1px solid var(--divider-color);
            background: var(--card-background-color);
            color: var(--primary-text-color);
            font-size: 0.9rem;
          }
          .checkbox-row {
            display: flex;
            align-items: center;
            gap: 8px;
            padding-top: 6px;
          }
          .action-btn {
            background: var(--primary-color);
            color: var(--text-primary-color, #fff);
            border: none;
            border-radius: 8px;
            padding: 10px 14px;
            font-weight: 600;
            cursor: pointer;
          }
          .action-btn.danger {
            background: var(--error-color, #db4437);
          }
          .table-wrap {
            overflow-x: auto;
          }
          table {
            width: 100%;
            border-collapse: collapse;
            font-size: 0.85rem;
          }
          th, td {
            text-align: left;
            padding: 8px;
            border-bottom: 1px solid var(--divider-color);
            vertical-align: top;
          }
          th {
            font-weight: 600;
            opacity: 0.8;
          }
          .muted {
            opacity: 0.7;
            font-style: italic;
          }
          .stats-list {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
          }
          .stat-chip {
            background: var(--secondary-background-color);
            padding: 6px 10px;
            border-radius: 8px;
            font-size: 0.82rem;
          }
          .chart-box {
            background: var(--secondary-background-color);
            border-radius: 10px;
            padding: 10px 12px;
          }
          .chart-title {
            font-size: 0.85rem;
            font-weight: 600;
            margin-bottom: 6px;
          }
          .svg-chart {
            width: 100%;
            height: auto;
            display: block;
          }
        </style>
        <ha-card>
          <div id="root"></div>
        </ha-card>
      `;
      this._renderedOnce = true;
    }

    const root = this.shadowRoot.getElementById("root");
    if (!root) return;

    const activeEl = this.shadowRoot.activeElement;
    const isTyping =
      activeEl && (activeEl.tagName === "INPUT" || activeEl.tagName === "SELECT");

    const payload = {
      items,
      historyItems,
      avgByType,
      envHistory,
      newName,
      newType,
      newTypeOptions,
      initWeight,
      targetWeight,
      prepMethod,
      prepMethodOptions,
      saltG,
      spices,
      smoked,
      smokeHours,
      smokeWood,
      prepNotes,
      itemId,
      logWeight,
      logNotes,
      evalRating,
      evalNotes,
      closeAction,
      closeActionOptions,
      hystTemp,
      hystHum,
    };

    if (!isTyping) {
      root.innerHTML = `
        <div class="header">
          <div class="title">${this._escapeHtml(this._config.title)}</div>
          <div class="badge">Cycle : ${this._escapeHtml(cycleVal)}</div>
        </div>

        <div class="kpi-grid">
          <div class="kpi">
            <div class="kpi-label">Température</div>
            <div class="kpi-val">${this._escapeHtml(tempVal)} °C</div>
            <div class="kpi-sub">Cible ${this._escapeHtml(targetTemp)} °C (±${this._escapeHtml(hystTemp)})</div>
          </div>
          <div class="kpi">
            <div class="kpi-label">Hygrométrie</div>
            <div class="kpi-val">${this._escapeHtml(humVal)} %</div>
            <div class="kpi-sub">Cible ${this._escapeHtml(targetHum)} % (±${this._escapeHtml(hystHum)})</div>
          </div>
          <div class="kpi">
            <div class="kpi-label">Pièces en sèche</div>
            <div class="kpi-val">${this._escapeHtml(activeCount)}</div>
            <div class="kpi-sub">En cours</div>
          </div>
        </div>

        <div class="tabs">
          <button class="tab-btn ${this._activeTab === "sechoir" ? "active" : ""}" data-tab="sechoir">Séchoir & Pesées</button>
          <button class="tab-btn ${this._activeTab === "ajout" ? "active" : ""}" data-tab="ajout">Ajouter & Préparation</button>
          <button class="tab-btn ${this._activeTab === "historique" ? "active" : ""}" data-tab="historique">Évaluation & Historique</button>
          <button class="tab-btn ${this._activeTab === "climat" ? "active" : ""}" data-tab="climat">Hystérésis & Courbes</button>
        </div>

        <div id="tab-content"></div>
      `;

      root.querySelectorAll(".tab-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          this._activeTab = btn.getAttribute("data-tab") || "sechoir";
          this._renderTabContent(this.shadowRoot.getElementById("tab-content"), payload);
        });
      });
    }

    const tabContainer = this.shadowRoot.getElementById("tab-content");
    if (!isTyping && tabContainer) {
      this._renderTabContent(tabContainer, payload);
    }
  }

  _renderTabContent(container, d) {
    if (!container) return;

    if (this._activeTab === "sechoir") {
      const selectedItem =
        d.items.find((i) => i.id === this._selectedWeightItemId) ||
        d.items.find((i) => i.id === Number(d.itemId)) ||
        d.items[0] ||
        null;

      const rowsHtml = d.items.length
        ? d.items
            .map((it) => {
              const p = it.preparation || {};
              const smokeTxt = p.smoked
                ? `Fumé ${p.smoke_hours ?? 0}h (${this._escapeHtml(p.smoke_wood || "bois ?")})`
                : "Non fumé";
              const prepTxt = `${this._escapeHtml(p.method || "-")} · Sel ${p.salt_g ?? 0}g${
                p.spices ? ` · ${this._escapeHtml(p.spices)}` : ""
              } · <strong>${smokeTxt}</strong>`;
              return `
                <tr data-row-id="${it.id}">
                  <td><strong>#${it.id}</strong></td>
                  <td>${this._escapeHtml(it.name)}<br><span class="muted">${this._escapeHtml(it.charcuterie_type)}</span></td>
                  <td>${it.current_weight_g} g / ${it.target_weight_g} g<br><span class="muted">Init: ${it.initial_weight_g} g</span></td>
                  <td>-${it.loss_pct} %<br><strong>${it.goal_progress_pct} %</strong></td>
                  <td>${prepTxt}</td>
                </tr>
              `;
            })
            .join("")
        : `<tr><td colspan="5" class="muted">Aucune pièce en séchage.</td></tr>`;

      container.innerHTML = `
        <div class="section">
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Pièce</th>
                  <th>Actuel / Obj</th>
                  <th>Perte / Avanc.</th>
                  <th>Préparation & Fumage</th>
                </tr>
              </thead>
              <tbody>${rowsHtml}</tbody>
            </table>
          </div>

          ${selectedItem ? this._buildWeightSvg(selectedItem) : ""}

          <div class="grid-2">
            <div class="field">
              <label>ID de la pièce (#)</label>
              <input id="inp-item-id" type="number" min="1" value="${this._escapeHtml(d.itemId)}">
            </div>
            <div class="field">
              <label>Nouveau poids (g)</label>
              <input id="inp-log-weight" type="number" min="1" step="0.5" value="${this._escapeHtml(d.logWeight)}">
            </div>
            <div class="field">
              <label>Note de pesée</label>
              <input id="inp-log-notes" type="text" value="${this._escapeHtml(d.logNotes)}" placeholder="Ex. pesée hebdomadaire">
            </div>
          </div>
          <button class="action-btn" id="btn-log-weight">Enregistrer la pesée</button>
        </div>
      `;

      container.querySelectorAll("tr[data-row-id]").forEach((tr) => {
        tr.style.cursor = "pointer";
        tr.addEventListener("click", () => {
          const rid = Number(tr.getAttribute("data-row-id"));
          this._selectedWeightItemId = rid;
          this._setNumber("id_piece", rid);
          this._renderTabContent(container, { ...d, itemId: String(rid) });
        });
      });

      container.querySelector("#inp-item-id")?.addEventListener("change", (e) => {
        this._selectedWeightItemId = Number(e.target.value);
        this._setNumber("id_piece", e.target.value);
      });
      container.querySelector("#inp-log-weight")?.addEventListener("change", (e) =>
        this._setNumber("poids_releve", e.target.value)
      );
      container.querySelector("#inp-log-notes")?.addEventListener("change", (e) =>
        this._setText("note_pesee", e.target.value)
      );
      container.querySelector("#btn-log-weight")?.addEventListener("click", () => {
        this._setNumber("id_piece", container.querySelector("#inp-item-id")?.value);
        this._setNumber("poids_releve", container.querySelector("#inp-log-weight")?.value);
        this._setText("note_pesee", container.querySelector("#inp-log-notes")?.value);
        this._pressButton("enregistrer_la_pesee");
      });
      return;
    }

    if (this._activeTab === "ajout") {
      const typeOpts = d.newTypeOptions
        .map(
          (opt) =>
            `<option value="${this._escapeHtml(opt)}" ${opt === d.newType ? "selected" : ""}>${this._escapeHtml(opt)}</option>`
        )
        .join("");
      const methodOpts = d.prepMethodOptions
        .map(
          (opt) =>
            `<option value="${this._escapeHtml(opt)}" ${opt === d.prepMethod ? "selected" : ""}>${this._escapeHtml(opt)}</option>`
        )
        .join("");

      container.innerHTML = `
        <div class="section">
          <div class="grid-2">
            <div class="field">
              <label>Nom de la pièce</label>
              <input id="inp-new-name" type="text" value="${this._escapeHtml(d.newName)}" placeholder="Ex. Coppa n°1">
            </div>
            <div class="field">
              <label>Type</label>
              <select id="sel-new-type">${typeOpts}</select>
            </div>
            <div class="field">
              <label>Poids initial (g)</label>
              <input id="inp-init-w" type="number" min="10" value="${this._escapeHtml(d.initWeight)}">
            </div>
            <div class="field">
              <label>Poids objectif (g)</label>
              <input id="inp-target-w" type="number" min="10" value="${this._escapeHtml(d.targetWeight)}">
            </div>
            <div class="field">
              <label>Méthode de préparation</label>
              <select id="sel-prep-method">${methodOpts}</select>
            </div>
            <div class="field">
              <label>Quantité de sel (g)</label>
              <input id="inp-salt-g" type="number" min="0" step="0.5" value="${this._escapeHtml(d.saltG)}">
            </div>
            <div class="field">
              <label>Épices et quantités</label>
              <input id="inp-spices" type="text" value="${this._escapeHtml(d.spices)}" placeholder="Ex. poivre 3g, ail 2g">
            </div>
            <div class="field">
              <label>Fumage</label>
              <div class="checkbox-row">
                <input id="chk-smoked" type="checkbox" ${d.smoked ? "checked" : ""}>
                <span>Pièce fumée</span>
              </div>
            </div>
            <div class="field">
              <label>Durée de fumage (h)</label>
              <input id="inp-smoke-h" type="number" min="0" step="0.5" value="${this._escapeHtml(d.smokeHours)}">
            </div>
            <div class="field">
              <label>Bois de fumage</label>
              <input id="inp-smoke-wood" type="text" value="${this._escapeHtml(d.smokeWood)}" placeholder="Ex. hêtre, chêne">
            </div>
            <div class="field">
              <label>Notes de préparation</label>
              <input id="inp-prep-notes" type="text" value="${this._escapeHtml(d.prepNotes)}" placeholder="Boyau, durée sous vide...">
            </div>
          </div>
          <button class="action-btn" id="btn-add-piece">Ajouter la pièce au séchoir</button>
        </div>
      `;

      container.querySelector("#inp-new-name")?.addEventListener("change", (e) =>
        this._setText("nom_nouvelle_piece", e.target.value)
      );
      container.querySelector("#sel-new-type")?.addEventListener("change", (e) =>
        this._setSelect("type_nouvelle_piece", e.target.value)
      );
      container.querySelector("#inp-init-w")?.addEventListener("change", (e) =>
        this._setNumber("poids_initial", e.target.value)
      );
      container.querySelector("#inp-target-w")?.addEventListener("change", (e) =>
        this._setNumber("poids_objectif", e.target.value)
      );
      container.querySelector("#sel-prep-method")?.addEventListener("change", (e) =>
        this._setSelect("methode_preparation", e.target.value)
      );
      container.querySelector("#inp-salt-g")?.addEventListener("change", (e) =>
        this._setNumber("quantite_sel", e.target.value)
      );
      container.querySelector("#inp-spices")?.addEventListener("change", (e) =>
        this._setText("epices_aromates", e.target.value)
      );
      container.querySelector("#chk-smoked")?.addEventListener("change", (e) =>
        this._toggleSmoked(e.target.checked)
      );
      container.querySelector("#inp-smoke-h")?.addEventListener("change", (e) =>
        this._setNumber("duree_fumage", e.target.value)
      );
      container.querySelector("#inp-smoke-wood")?.addEventListener("change", (e) =>
        this._setText("bois_fumage", e.target.value)
      );
      container.querySelector("#inp-prep-notes")?.addEventListener("change", (e) =>
        this._setText("notes_preparation", e.target.value)
      );

      container.querySelector("#btn-add-piece")?.addEventListener("click", () => {
        this._setText("nom_nouvelle_piece", container.querySelector("#inp-new-name")?.value);
        this._setSelect("type_nouvelle_piece", container.querySelector("#sel-new-type")?.value);
        this._setNumber("poids_initial", container.querySelector("#inp-init-w")?.value);
        this._setNumber("poids_objectif", container.querySelector("#inp-target-w")?.value);
        this._setSelect("methode_preparation", container.querySelector("#sel-prep-method")?.value);
        this._setNumber("quantite_sel", container.querySelector("#inp-salt-g")?.value);
        this._setText("epices_aromates", container.querySelector("#inp-spices")?.value);
        this._toggleSmoked(Boolean(container.querySelector("#chk-smoked")?.checked));
        this._setNumber("duree_fumage", container.querySelector("#inp-smoke-h")?.value);
        this._setText("bois_fumage", container.querySelector("#inp-smoke-wood")?.value);
        this._setText("notes_preparation", container.querySelector("#inp-prep-notes")?.value);
        this._pressButton("ajouter_la_piece");
      });
      return;
    }

    if (this._activeTab === "historique") {
      const statsChips = Object.entries(d.avgByType)
        .map(
          ([typeName, info]) =>
            `<div class="stat-chip"><strong>${this._escapeHtml(typeName)}</strong> : ${info.avg_days} j (${info.count})</div>`
        )
        .join("");

      const actionOpts = d.closeActionOptions
        .map(
          (opt) =>
            `<option value="${this._escapeHtml(opt)}" ${opt === d.closeAction ? "selected" : ""}>${this._escapeHtml(opt)}</option>`
        )
        .join("");

      const histRows = d.historyItems.length
        ? d.historyItems
            .map((h) => {
              const p = h.preparation || {};
              return `
                <tr>
                  <td>${this._escapeHtml(h.name)}<br><span class="muted">${this._escapeHtml(h.charcuterie_type)}</span></td>
                  <td><strong>${h.duration_days ?? "?"} j</strong></td>
                  <td><strong>${h.rating ?? "-"}/10</strong></td>
                  <td>${this._escapeHtml(p.method || "-")}${
                    p.smoked ? ` · Fumé ${p.smoke_hours ?? 0}h (${this._escapeHtml(p.smoke_wood || "")})` : ""
                  }${h.evaluation_notes ? `<br><span class="muted">${this._escapeHtml(h.evaluation_notes)}</span>` : ""}</td>
                </tr>
              `;
            })
            .join("")
        : `<tr><td colspan="4" class="muted">Aucune pièce dans l'historique.</td></tr>`;

      container.innerHTML = `
        <div class="section">
          ${statsChips ? `<div class="stats-list">${statsChips}</div>` : `<div class="muted">Aucune statistique de durée disponible pour l'instant.</div>`}

          <div class="grid-2">
            <div class="field">
              <label>ID de la pièce (#)</label>
              <input id="inp-eval-id" type="number" min="1" value="${this._escapeHtml(d.itemId)}">
            </div>
            <div class="field">
              <label>Note (/10)</label>
              <input id="inp-eval-rating" type="number" min="1" max="10" step="0.5" value="${this._escapeHtml(d.evalRating)}">
            </div>
            <div class="field">
              <label>Action</label>
              <select id="sel-close-action">${actionOpts}</select>
            </div>
            <div class="field">
              <label>Commentaire / bilan</label>
              <input id="inp-eval-notes" type="text" value="${this._escapeHtml(d.evalNotes)}" placeholder="Texture, goût, sel...">
            </div>
          </div>
          <button class="action-btn ${d.closeAction === "deleted" ? "danger" : ""}" id="btn-close-item">
            Valider l'évaluation ou supprimer
          </button>

          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Pièce</th>
                  <th>Durée</th>
                  <th>Note</th>
                  <th>Préparation & Bilan</th>
                </tr>
              </thead>
              <tbody>${histRows}</tbody>
            </table>
          </div>
        </div>
      `;

      container.querySelector("#inp-eval-id")?.addEventListener("change", (e) =>
        this._setNumber("id_piece", e.target.value)
      );
      container.querySelector("#inp-eval-rating")?.addEventListener("change", (e) =>
        this._setNumber("note_evaluation", e.target.value)
      );
      container.querySelector("#sel-close-action")?.addEventListener("change", (e) =>
        this._setSelect("action_cloture", e.target.value)
      );
      container.querySelector("#inp-eval-notes")?.addEventListener("change", (e) =>
        this._setText("commentaire_evaluation", e.target.value)
      );
      container.querySelector("#btn-close-item")?.addEventListener("click", () => {
        this._setNumber("id_piece", container.querySelector("#inp-eval-id")?.value);
        this._setNumber("note_evaluation", container.querySelector("#inp-eval-rating")?.value);
        this._setSelect("action_cloture", container.querySelector("#sel-close-action")?.value);
        this._setText("commentaire_evaluation", container.querySelector("#inp-eval-notes")?.value);
        this._pressButton("valider_evaluation_ou_suppression");
      });
      return;
    }

    if (this._activeTab === "climat") {
      container.innerHTML = `
        <div class="section">
          <div class="grid-2">
            <div class="field">
              <label>Hystérésis température (±°C)</label>
              <input id="inp-hyst-temp" type="number" min="0.1" max="5.0" step="0.1" value="${this._escapeHtml(d.hystTemp)}">
            </div>
            <div class="field">
              <label>Hystérésis hygrométrie (±%)</label>
              <input id="inp-hyst-hum" type="number" min="1.0" max="15.0" step="0.5" value="${this._escapeHtml(d.hystHum)}">
            </div>
          </div>
          <div class="muted">Les modifications de l'hystérésis sont appliquées immédiatement à la régulation.</div>
          ${this._buildEnvSvg(d.envHistory)}
        </div>
      `;

      container.querySelector("#inp-hyst-temp")?.addEventListener("change", (e) =>
        this._setNumber("hysteresis_temperature", e.target.value)
      );
      container.querySelector("#inp-hyst-hum")?.addEventListener("change", (e) =>
        this._setNumber("hysteresis_hygrometrie", e.target.value)
      );
    }
  }
}

customElements.define("cave-affinage-card", CaveAffinageCard);

window.customCards = window.customCards || [];
window.customCards.push({
  type: "cave-affinage-card",
  name: "Cave d'Affinage Card",
  description: "Carte complète pour piloter la cave, les poids, la préparation, le fumage et l'historique.",
});
