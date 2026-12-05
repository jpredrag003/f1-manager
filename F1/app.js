const EngineMode = Object.freeze({
  ECO: "ECO",
  STANDARD: "STANDARD",
  QUALY: "QUALY",
  OVERDRIVE: "OVERDRIVE"
});

const STORAGE_KEY = "f1_management_sim_state_v1";

const DEFAULT_WEATHER = {
  track_temp: 34,
  air_temp: 25,
  humidity: 52,
  rain_chance: 10,
  condition: "Sunny",
  recommended_compounds: ["soft", "medium"]
};

class DriverManager {
  constructor(drivers) {
    this._drivers = this._validate(drivers);
  }

  _validate(drivers) {
    if (!Array.isArray(drivers)) {
      throw new Error("Drivers must be an array.");
    }
    const cleaned = drivers
      .map((d) => String(d ?? "").trim())
      .filter((d) => d.length > 0);
    if (cleaned.length < 1) {
      throw new Error("At least one valid driver name is required.");
    }
    return Object.freeze(cleaned);
  }

  get drivers() {
    return this._drivers;
  }

  update(drivers) {
    try {
      this._drivers = this._validate(drivers);
      return true;
    } catch {
      return false;
    }
  }
}

class Simulator {
  constructor(track, country, logger) {
    this.validateLocation(track, country);
    this.track = track.trim();
    this.country = country.trim();
    this.logger = logger;

    const saved = this._loadSaved();
    this.driverManager = new DriverManager(
      saved?.drivers ?? ["Driver 1", "Driver 2", "Test Driver"]
    );

    this.weatherData = saved?.weatherData ?? { ...DEFAULT_WEATHER };
    this.state = {
      drivers: [...this.driverManager.drivers],
      bolideConfig: saved?.bolideConfig ?? {
        frontWing: 6,
        rearWing: 5,
        rideHeightMm: 42,
        tires: "medium"
      },
      engineMode: saved?.engineMode ?? EngineMode.STANDARD,
      tireHistory: saved?.tireHistory ?? [],
      fuelResult: saved?.fuelResult ?? null,
      problems: saved?.problems ?? [],
      lastRaceResults: saved?.lastRaceResults ?? null,
      shutdown: false
    };

    this.actions = [
      { id: "1", description: "Your team", render: () => this.renderTeamManagement() },
      { id: "2", description: "Fuel management", render: () => this.renderFuelManagement() },
      { id: "3", description: "Tire simulation", render: () => this.renderTireSimulation() },
      { id: "4", description: "Weather conditions", render: () => this.renderWeatherConditions() },
      { id: "5", description: "Bolide problems", render: () => this.renderBolideProblems() },
      { id: "6", description: "Engine optimization", render: () => this.renderEngineOptimization() },
      { id: "7", description: "Qualifying analytics", render: () => this.renderQualifyingAnalytics() },
      { id: "8", description: "Fuel consumption", render: () => this.renderFuelConsumption() },
      { id: "9", description: "Bolide inspection", render: () => this.renderBolideInspection() },
      { id: "10", description: "Competition analytics", render: () => this.renderCompetitionAnalytics() },
      { id: "11", description: "Driver analytics", render: () => this.renderDriverAnalytics() },
      { id: "12", description: "Race simulation", render: () => this.renderRaceSimulation() }
    ];

    this.activeId = "1";
    this.logger.info(`Simulator initialized for ${this.track}, ${this.country}.`);
  }

  validateLocation(track, country) {
    if (!track || !track.trim()) throw new Error("Track name cannot be empty.");
    if (!country || !country.trim()) throw new Error("Country cannot be empty.");
  }

  _loadSaved() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }

  save() {
    this.state.drivers = [...this.driverManager.drivers];
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({
        track: this.track,
        country: this.country,
        drivers: this.state.drivers,
        weatherData: this.weatherData,
        bolideConfig: this.state.bolideConfig,
        engineMode: this.state.engineMode,
        tireHistory: this.state.tireHistory,
        fuelResult: this.state.fuelResult,
        problems: this.state.problems,
        lastRaceResults: this.state.lastRaceResults
      }));
    } catch (err) {
      this.logger.warning(`Failed to persist state: ${err.message}`);
    }
  }

  setLocation(track, country) {
    this.validateLocation(track, country);
    this.track = track.trim();
    this.country = country.trim();
    this.logger.info(`GP location updated to ${this.track} (${this.country}).`);
    this.save();
    this.renderAll();
  }

  getTrackFactor() {
    if (this.state.engineMode === EngineMode.QUALY) return 1.15;
    if (this.state.engineMode === EngineMode.ECO) return 0.90;
    if (this.state.engineMode === EngineMode.OVERDRIVE) return 1.22;
    return 1.0;
  }

  renderTeamManagement() {
    const list = [...this.driverManager.drivers];
    return `
      <h2>1. Your Team (manage_team)</h2>
      <p style="color:var(--muted); margin-top:0;">Upravljanje postavom vozača i sinhronizacija sa <code>SimulationState.drivers</code>.</p>
      <div class="form-grid">
        ${[0, 1, 2].map((idx) => `
          <label>
            Vozač #${idx + 1}
            <input type="text" class="drv-input" value="${esc(list[idx] ?? "")}" placeholder="Ime vozača" />
          </label>
        `).join("")}
      </div>
      <div class="btn-row">
        <button class="btn ok" id="act-save-drivers">Sačuvaj postavu</button>
        <button class="btn secondary" id="act-reset-drivers">Vrati podrazumevano</button>
      </div>
    `;
  }

  renderFuelManagement() {
    const fr = this.state.fuelResult;
    return `
      <h2>2. Fuel Management (fuel)</h2>
      <div class="form-grid">
        <label>
          Broj krugova trke
          <input id="fuel-laps" type="number" min="10" max="100" value="${fr?.laps ?? 53}" />
        </label>
        <label>
          Potrošnja po krugu (kg/lap)
          <input id="fuel-per-lap" type="number" step="0.05" min="0.8" max="3.5" value="${fr?.perLap ?? 1.65}" />
        </label>
        <label>
          Rezerva goriva (kg)
          <input id="fuel-margin" type="number" step="0.1" min="0" max="10" value="${fr?.margin ?? 1.5}" />
        </label>
      </div>
      <button class="btn" id="act-calc-fuel">Izračunaj strategiju goriva</button>
      ${fr ? `
        <div class="notice" style="margin-top:14px;">
          <strong>Staza: ${esc(this.track)}</strong> — Potrebno gorivo: <strong>${fr.totalKg.toFixed(2)} kg</strong>
          (uključujući rezervu ${fr.margin.toFixed(2)} kg).
        </div>
      ` : ""}
    `;
  }

  renderTireSimulation() {
    const currentCompound = this.state.bolideConfig?.tires ?? "medium";
    const factor = this.getTrackFactor();
    return `
      <h2>3. Tire Simulation (tire_simulation)</h2>
      <div class="form-grid">
        <label>
          Komponenta gume
          <select id="tire-compound">
            ${["soft", "medium", "hard", "wet"].map((c) => `
              <option value="${c}" ${currentCompound === c ? "selected" : ""}>${c.toUpperCase()}</option>
            `).join("")}
          </select>
        </label>
        <label>
          Track Factor (iz režima motora: ${this.state.engineMode})
          <input id="tire-factor" type="number" step="0.05" min="0.5" max="2.0" value="${factor.toFixed(2)}" />
        </label>
        <label>
          Broj koraka simulacije
          <input id="tire-steps" type="number" min="3" max="30" value="10" />
        </label>
      </div>
      <button class="btn" id="act-sim-tires">Pokreni simulaciju guma</button>
      ${this.state.tireHistory.length ? `
        <table>
          <thead>
            <tr><th>Korak</th><th>Komponenta</th><th>Degradacija (%)</th><th>Preostalo (%)</th></tr>
          </thead>
          <tbody>
            ${this.state.tireHistory.map((s) => `
              <tr>
                <td>${s.step}</td>
                <td><span class="tag">${s.compound}</span></td>
                <td>${s.wear.toFixed(1)}%</td>
                <td>${Math.max(0, 100 - s.wear).toFixed(1)}%</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      ` : ""}
    `;
  }

  renderWeatherConditions() {
    const w = this.weatherData;
    return `
      <h2>4. Weather Conditions (weather.json)</h2>
      <div class="form-grid">
        <label>
          Uslov staze
          <select id="w-condition">
            ${["Sunny", "Cloudy", "Light Rain", "Heavy Rain"].map((cond) => `
              <option value="${cond}" ${w.condition === cond ? "selected" : ""}>${cond}</option>
            `).join("")}
          </select>
        </label>
        <label>
          Temperatura staze (°C)
          <input id="w-track" type="number" value="${w.track_temp}" />
        </label>
        <label>
          Temperatura vazduha (°C)
          <input id="w-air" type="number" value="${w.air_temp}" />
        </label>
        <label>
          Šansa za kišu (%)
          <input id="w-rain" type="number" min="0" max="100" value="${w.rain_chance}" />
        </label>
      </div>
      <button class="btn ok" id="act-save-weather">Ažuriraj vremenske uslove</button>
      <div class="notice" style="margin-top:14px;">
        Preporučene gume za <strong>${esc(w.condition)}</strong>:
        ${(w.recommended_compounds || []).map((t) => `<span class="tag">${t}</span>`).join("")}
      </div>
    `;
  }

  renderBolideProblems() {
    return `
      <h2>5. Bolide Problems (problem)</h2>
      <div class="form-grid">
        <label>
          Sistem
          <select id="prob-sys">
            <option value="ERS / MGU-K">ERS / MGU-K</option>
            <option value="Gearbox">Gearbox</option>
            <option value="Brake Cooling">Brake Cooling</option>
            <option value="Front Suspension">Front Suspension</option>
          </select>
        </label>
        <label>
          Ozbiljnost
          <select id="prob-sev">
            <option value="Low">Low</option>
            <option value="Medium">Medium</option>
            <option value="High">High</option>
          </select>
        </label>
      </div>
      <button class="btn warn" id="act-add-prob">Prijavi problem</button>
      ${this.state.problems.length ? `
        <table>
          <thead><tr><th>Sistem</th><th>Ozbiljnost</th><th>Akcija</th></tr></thead>
          <tbody>
            ${this.state.problems.map((p, i) => `
              <tr>
                <td>${esc(p.system)}</td>
                <td><span class="tag">${esc(p.severity)}</span></td>
                <td><button class="btn secondary" style="padding:4px 8px;" data-fix-prob="${i}">Otkloni</button></td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      ` : `<p style="color:var(--muted); margin-top:12px;">Nema aktivnih problema na bolidu.</p>`}
    `;
  }

  renderEngineOptimization() {
    return `
      <h2>6. Engine Optimization (EngineMode)</h2>
      <p style="color:var(--muted); margin-top:0;">Trenutni režim: <span class="tag">${this.state.engineMode}</span></p>
      <div class="form-grid">
        ${Object.values(EngineMode).map((m) => `
          <button class="btn ${this.state.engineMode === m ? "ok" : "secondary"}" data-engine-mode="${m}">
            ${m}
          </button>
        `).join("")}
      </div>
    `;
  }

  renderQualifyingAnalytics() {
    const drivers = this.driverManager.drivers;
    const rows = drivers.map((d, i) => {
      const base = 78.4 + i * 0.35 + ((this.track.length * 7 + i * 13) % 9) * 0.08;
      return { pos: i + 1, driver: d, q3: base.toFixed(3) };
    });
    return `
      <h2>7. Qualifying Analytics (${esc(this.track)})</h2>
      <table>
        <thead><tr><th>P</th><th>Vozač</th><th>Najbolji krug (s)</th></tr></thead>
        <tbody>
          ${rows.map((r) => `<tr><td>${r.pos}</td><td>${esc(r.driver)}</td><td><code>${r.q3}</code></td></tr>`).join("")}
        </tbody>
      </table>
    `;
  }

  renderFuelConsumption() {
    const drivers = this.driverManager.drivers;
    const mult = this.state.engineMode === EngineMode.QUALY ? 1.12
      : this.state.engineMode === EngineMode.ECO ? 0.88 : 1.0;
    return `
      <h2>8. Fuel Consumption (consumption)</h2>
      <table>
        <thead><tr><th>Vozač</th><th>Režim</th><th>Potrošnja / krug</th></tr></thead>
        <tbody>
          ${drivers.map((d, i) => `
            <tr>
              <td>${esc(d)}</td>
              <td><span class="tag">${this.state.engineMode}</span></td>
              <td>${((1.62 + i * 0.04) * mult).toFixed(2)} kg</td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    `;
  }

  renderBolideInspection() {
    const bc = this.state.bolideConfig;
    return `
      <h2>9. Bolide Inspection (BolideConfig)</h2>
      <div class="form-grid">
        <label>
          Prednje krilo (1–10)
          <input id="bc-fw" type="number" min="1" max="10" value="${bc.frontWing}" />
        </label>
        <label>
          Zadnje krilo (1–10)
          <input id="bc-rw" type="number" min="1" max="10" value="${bc.rearWing}" />
        </label>
        <label>
          Klirens (mm)
          <input id="bc-rh" type="number" min="20" max="80" value="${bc.rideHeightMm}" />
        </label>
        <label>
          Gume bolida
          <select id="bc-tires">
            ${["soft", "medium", "hard", "wet"].map((t) => `
              <option value="${t}" ${bc.tires === t ? "selected" : ""}>${t}</option>
            `).join("")}
          </select>
        </label>
      </div>
      <button class="btn ok" id="act-save-bolide">Sačuvaj BolideConfig</button>
    `;
  }

  renderCompetitionAnalytics() {
    const ours = new Set(["soft", "medium", "hard"]);
    if (this.state.bolideConfig?.tires) {
      ours.add(String(this.state.bolideConfig.tires).toLowerCase());
    }
    const comp = new Set(["soft", "wet"]);
    const common = [...ours].filter((x) => comp.has(x));
    const exclusive = [...ours].filter((x) => !comp.has(x));
    const competitionOnly = [...comp].filter((x) => !ours.has(x));

    return `
      <h2>10. Competition Analytics</h2>
      <div class="state-kv"><span>Zajedničke gume</span><span>${common.join(", ") || "—"}</span></div>
      <div class="state-kv"><span>Naše ekskluzivne</span><span>${exclusive.join(", ") || "—"}</span></div>
      <div class="state-kv"><span>Ekskluzivne konkurencije</span><span>${competitionOnly.join(", ") || "—"}</span></div>
    `;
  }

  renderDriverAnalytics() {
    const drivers = this.driverManager.drivers;
    return `
      <h2>11. Driver Analytics (fastlap)</h2>
      <table>
        <thead><tr><th>Vozač</th><th>Fast Lap</th><th>Sektor 1</th><th>Sektor 2</th></tr></thead>
        <tbody>
          ${drivers.map((d, i) => `
            <tr>
              <td>${esc(d)}</td>
              <td><code>1:${(19.8 + i * 0.42).toFixed(3)}</code></td>
              <td>${(25.1 + i * 0.14).toFixed(2)}s</td>
              <td>${(28.4 + i * 0.16).toFixed(2)}s</td>
            </tr>
          `).join("")}
        </tbody>
      </table>
    `;
  }

  renderRaceSimulation() {
    const res = this.state.lastRaceResults;
    return `
      <h2>12. Race Simulation (${esc(this.track)})</h2>
      <button class="btn" id="act-run-race">Pokreni simulaciju trke</button>
      ${res ? `
        <table>
          <thead><tr><th>Poz</th><th>Vozač</th><th>Ukupno vreme</th><th>Status</th></tr></thead>
          <tbody>
            ${res.map((r) => `
              <tr>
                <td>${r.pos}</td>
                <td>${esc(r.driver)}</td>
                <td><code>${r.gap}</code></td>
                <td>${r.status}</td>
              </tr>
            `).join("")}
          </tbody>
        </table>
      ` : `<p style="color:var(--muted); margin-top:12px;">Trka još nije pokrenuta u ovoj sesiji.</p>`}
    `;
  }

  bindActionEvents() {
    const saveDrvBtn = document.getElementById("act-save-drivers");
    if (saveDrvBtn) {
      saveDrvBtn.onclick = () => {
        const vals = [...document.querySelectorAll(".drv-input")].map((i) => i.value);
        if (this.driverManager.update(vals)) {
          this.save();
          this.logger.info(`Drivers updated: ${this.driverManager.drivers.join(", ")}`);
          this.renderAll();
        } else {
          this.logger.warning("Invalid driver data entered.");
          alert("Unesi bar jedno validno ime vozača.");
        }
      };
    }

    const resetDrvBtn = document.getElementById("act-reset-drivers");
    if (resetDrvBtn) {
      resetDrvBtn.onclick = () => {
        this.driverManager.update(["Driver 1", "Driver 2", "Test Driver"]);
        this.save();
        this.logger.info("Drivers reset to default.");
        this.renderAll();
      };
    }

    const calcFuelBtn = document.getElementById("act-calc-fuel");
    if (calcFuelBtn) {
      calcFuelBtn.onclick = () => {
        const laps = Number(document.getElementById("fuel-laps").value) || 53;
        const perLap = Number(document.getElementById("fuel-per-lap").value) || 1.65;
        const margin = Number(document.getElementById("fuel-margin").value) || 1.5;
        const totalKg = laps * perLap + margin;
        this.state.fuelResult = { laps, perLap, margin, totalKg };
        this.save();
        this.logger.info(`Fuel calculated for ${this.track}: ${totalKg.toFixed(2)} kg.`);
        this.renderAll();
      };
    }

    const simTiresBtn = document.getElementById("act-sim-tires");
    if (simTiresBtn) {
      simTiresBtn.onclick = () => {
        const compound = document.getElementById("tire-compound").value;
        const factor = Number(document.getElementById("tire-factor").value) || 1.0;
        const count = Math.min(30, Math.max(3, Number(document.getElementById("tire-steps").value) || 10));
        const baseRate = { soft: 9.5, medium: 6.5, hard: 4.5, wet: 7.2 }[compound] ?? 6.5;
        const steps = [];
        let wear = 0;
        for (let i = 1; i <= count; i++) {
          wear = Math.min(100, wear + baseRate * factor);
          steps.push({ step: i, compound, wear });
        }
        this.state.tireHistory = steps;
        this.save();
        this.logger.info(`Tire simulation complete (${compound}, factor=${factor}).`);
        this.renderAll();
      };
    }

    const saveWeatherBtn = document.getElementById("act-save-weather");
    if (saveWeatherBtn) {
      saveWeatherBtn.onclick = () => {
        const condition = document.getElementById("w-condition").value;
        const recMap = {
          "Sunny": ["soft", "medium"],
          "Cloudy": ["medium", "hard"],
          "Light Rain": ["wet", "medium"],
          "Heavy Rain": ["wet"]
        };
        this.weatherData = {
          condition,
          track_temp: Number(document.getElementById("w-track").value) || 30,
          air_temp: Number(document.getElementById("w-air").value) || 22,
          humidity: Number(document.getElementById("w-rain").value) || 0,
          rain_chance: Number(document.getElementById("w-rain").value) || 0,
          recommended_compounds: recMap[condition] || ["medium"]
        };
        this.save();
        this.logger.info(`Weather updated: ${condition}.`);
        this.renderAll();
      };
    }

    const addProbBtn = document.getElementById("act-add-prob");
    if (addProbBtn) {
      addProbBtn.onclick = () => {
        const system = document.getElementById("prob-sys").value;
        const severity = document.getElementById("prob-sev").value;
        this.state.problems.push({ system, severity });
        this.save();
        this.logger.warning(`Bolide problem reported: ${system} (${severity}).`);
        this.renderAll();
      };
    }

    document.querySelectorAll("[data-fix-prob]").forEach((btn) => {
      btn.onclick = () => {
        const idx = Number(btn.getAttribute("data-fix-prob"));
        const removed = this.state.problems.splice(idx, 1)[0];
        this.save();
        this.logger.info(`Bolide problem resolved: ${removed?.system ?? "item"}.`);
        this.renderAll();
      };
    });

    document.querySelectorAll("[data-engine-mode]").forEach((btn) => {
      btn.onclick = () => {
        this.state.engineMode = btn.getAttribute("data-engine-mode");
        this.save();
        this.logger.info(`Engine mode set to ${this.state.engineMode}.`);
        this.renderAll();
      };
    });

    const saveBolideBtn = document.getElementById("act-save-bolide");
    if (saveBolideBtn) {
      saveBolideBtn.onclick = () => {
        this.state.bolideConfig = {
          frontWing: Number(document.getElementById("bc-fw").value) || 5,
          rearWing: Number(document.getElementById("bc-rw").value) || 5,
          rideHeightMm: Number(document.getElementById("bc-rh").value) || 40,
          tires: document.getElementById("bc-tires").value
        };
        this.save();
        this.logger.info(`BolideConfig updated (${this.state.bolideConfig.tires}).`);
        this.renderAll();
      };
    }

    const runRaceBtn = document.getElementById("act-run-race");
    if (runRaceBtn) {
      runRaceBtn.onclick = () => {
        const drivers = this.driverManager.drivers;
        const modeBonus = this.state.engineMode === EngineMode.OVERDRIVE ? -1.4
          : this.state.engineMode === EngineMode.QUALY ? -0.8
          : this.state.engineMode === EngineMode.ECO ? 0.9 : 0;

        const ranked = drivers.map((d, idx) => {
          const jitter = ((idx * 17 + this.track.length * 3) % 11) * 0.25;
          const totalSec = 5400 + idx * 4.2 + jitter + modeBonus;
          return { driver: d, totalSec };
        }).sort((a, b) => a.totalSec - b.totalSec);

        const leader = ranked[0]?.totalSec ?? 5400;
        this.state.lastRaceResults = ranked.map((r, i) => ({
          pos: i + 1,
          driver: r.driver,
          gap: i === 0 ? "WINNER" : `+${(r.totalSec - leader).toFixed(2)}s`,
          status: "Finished"
        }));
        this.save();
        this.logger.info(`Race simulation completed at ${this.track}.`);
        this.renderAll();
      };
    }
  }

  renderMenu() {
    const container = document.getElementById("menu-list");
    container.innerHTML = this.actions.map((a) => `
      <button class="menu-btn ${this.activeId === a.id && !this.state.shutdown ? "active" : ""}" data-action="${a.id}">
        <span class="num">${a.id}.</span>
        <span>${esc(a.description)}</span>
      </button>
    `).join("") + `
      <button class="menu-btn exit-btn" id="btn-shutdown">
        <span class="num">0.</span>
        <span>${this.state.shutdown ? "Restart Simulator" : "Exit / Shutdown"}</span>
      </button>
    `;

    container.querySelectorAll("[data-action]").forEach((btn) => {
      btn.onclick = () => {
        this.state.shutdown = false;
        this.activeId = btn.getAttribute("data-action");
        this.logger.info(`Selected option ${this.activeId}.`);
        this.renderAll();
      };
    });

    document.getElementById("btn-shutdown").onclick = () => {
      if (!this.state.shutdown) {
        this.state.shutdown = true;
        this.save();
        this.logger.info("Simulator shutting down. Thank you for playing!");
      } else {
        this.state.shutdown = false;
        this.logger.info("Simulator restarted.");
      }
      this.renderAll();
    };
  }

  renderWorkspace() {
    const ws = document.getElementById("workspace");
    if (this.state.shutdown) {
      ws.innerHTML = `
        <div class="shutdown-banner">
          <h2>F1 SIMULATOR SHUTDOWN</h2>
          <p style="color:var(--muted);">Thank you for playing! Stanje je sačuvano u <code>localStorage</code>.</p>
          <button class="btn ok" id="btn-reopen">Pokreni ponovo</button>
        </div>
      `;
      document.getElementById("btn-reopen").onclick = () => {
        this.state.shutdown = false;
        this.renderAll();
      };
      return;
    }

    const current = this.actions.find((a) => a.id === this.activeId) ?? this.actions[0];
    ws.innerHTML = current.render();
    this.bindActionEvents();
  }

  renderStateSummary() {
    const el = document.getElementById("state-summary");
    const fuelText = this.state.fuelResult
      ? `${this.state.fuelResult.totalKg.toFixed(1)} kg`
      : "None";
    el.innerHTML = `
      <div class="state-kv"><span>drivers</span><span>${esc(this.driverManager.drivers.join(", "))}</span></div>
      <div class="state-kv"><span>engine_mode</span><span>${esc(this.state.engineMode)}</span></div>
      <div class="state-kv"><span>bolide.tires</span><span>${esc(this.state.bolideConfig.tires)}</span></div>
      <div class="state-kv"><span>fuel_result</span><span>${esc(fuelText)}</span></div>
      <div class="state-kv"><span>tire_history</span><span>${this.state.tireHistory.length} steps</span></div>
      <div class="state-kv"><span>problems</span><span>${this.state.problems.length}</span></div>
    `;
  }

  renderHeader() {
    document.getElementById("hdr-track").textContent = this.track;
    document.getElementById("hdr-country").textContent = this.country;
    document.getElementById("hdr-drivers").textContent = String(this.driverManager.drivers.length);
  }

  renderAll() {
    this.renderHeader();
    this.renderMenu();
    this.renderWorkspace();
    this.renderStateSummary();
  }
}

function esc(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

const logBox = document.getElementById("log-box");
const logger = {
  _push(level, msg) {
    const ts = new Date().toISOString().slice(11, 19);
    const div = document.createElement("div");
    div.className = `log-line ${level}`;
    div.textContent = `${ts} | ${level} | f1_simulator | ${msg}`;
    logBox.appendChild(div);
    logBox.scrollTop = logBox.scrollHeight;
  },
  info(msg) { this._push("INFO", msg); },
  warning(msg) { this._push("WARNING", msg); },
  error(msg) { this._push("ERROR", msg); }
};

const savedInit = (() => {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
  } catch {
    return null;
  }
})();

const sim = new Simulator(
  savedInit?.track || "Monza",
  savedInit?.country || "Italy",
  logger
);

document.getElementById("cfg-track").value = sim.track;
document.getElementById("cfg-country").value = sim.country;

document.getElementById("btn-apply-gp").onclick = () => {
  const t = document.getElementById("cfg-track").value;
  const c = document.getElementById("cfg-country").value;
  try {
    sim.setLocation(t, c);
  } catch (err) {
    logger.warning(err.message);
    alert(err.message);
  }
};

document.getElementById("btn-clear-log").onclick = () => {
  logBox.innerHTML = "";
};

sim.renderAll();