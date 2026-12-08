/* static/js/script.js */

import { api, escapeHTML } from "./api.js";

import { loadWeather } from "./weather.js";

import {
    calculateFuelStrategy,
    calculateTireStrategy
} from "./strategy.js";


/* ==================================================
   PAGE NAVIGATION
================================================== */

function showPage(page, button) {

    document.querySelectorAll(".page").forEach(element => {
        element.classList.remove("active");
    });

    document.querySelectorAll(".nav").forEach(element => {
        element.classList.remove("active");
    });

    const selectedPage = document.getElementById(page);

    if (!selectedPage) return;

    selectedPage.classList.add("active");

    if (button) {
        button.classList.add("active");
    }

    if (page === "setup") loadBolide();
    if (page === "dashboard") loadStatus();
    if (page === "drivers") loadDrivers();
    if (page === "weather") loadWeather();

    if (page === "strategy") {
        loadDrivers();
        loadEngineSettings();
    }
}


/* ==================================================
   DASHBOARD STATUS
================================================== */

async function loadStatus() {
    try {
        const data = await api("/api/status");

        const connection = document.getElementById("connection");
        const trackStat = document.getElementById("trackStat");
        const countryStat = document.getElementById("countryStat");
        const driverStat = document.getElementById("driverStat");
        const engineStat = document.getElementById("engineStat");

        if (connection) {
            connection.textContent = "CONNECTED";
        }

        if (trackStat) {
            trackStat.textContent = data.track || "Not selected";
        }

        if (countryStat) {
            countryStat.textContent = data.country || "Not selected";
        }

        if (driverStat) {
            driverStat.textContent = data.drivers?.length ?? 0;
        }

        if (engineStat) {
            engineStat.textContent = data.engine_mode || "Standard";
        }

    } catch (error) {
        const connection = document.getElementById("connection");

        if (connection) {
            connection.textContent = "OFFLINE";
        }

        console.error("Failed to load status:", error);
    }
}


/* ==================================================
   SIMULATOR INITIALIZATION
================================================== */

async function initializeSimulator() {

    const trackInput = document.getElementById("trackInput");
    const countryInput = document.getElementById("countryInput");
    const message = document.getElementById("setupMessage");

    if (!trackInput || !countryInput || !message) {
        console.error("Simulator setup elements not found.");
        return;
    }

    const track = trackInput.value.trim();
    const country = countryInput.value.trim();

    if (!track || !country) {
        message.textContent = "Enter track and country.";
        message.className = "message error-text";
        return;
    }

    message.textContent = "Initializing simulator...";

    try {
        const data = await api("/api/setup", {
            method: "POST",
            body: JSON.stringify({
                track,
                country
            })
        });

        message.textContent =
            data.message || "Simulator initialized successfully.";

        message.className = "message success-text";

        await loadStatus();
        await loadBolide();

    } catch (error) {
        message.textContent = error.message;
        message.className = "message error-text";

        console.error("Simulator initialization failed:", error);
    }
}


/* ==================================================
   DRIVER MANAGEMENT
================================================== */

async function loadDrivers() {

    const container = document.getElementById("driverList");

    try {
        const data = await api("/api/drivers");
        const drivers = Array.isArray(data.drivers)
            ? data.drivers
            : [];

        if (container) {
            container.replaceChildren();

            drivers.forEach((driver, index) => {
                const item = document.createElement("div");

                item.className = "driver-item";
                item.textContent =
                    `DRIVER ${index + 1} — ${driver}`;

                container.appendChild(item);
            });
        }

        renderRaceInputs(drivers);

        const stat = document.getElementById("driverStat");

        if (stat) {
            stat.textContent = drivers.length;
        }

    } catch (error) {
        if (container) {
            container.textContent = error.message;
        }

        console.error("Failed to load drivers:", error);
    }
}


async function addDriver() {

    const input = document.getElementById("newDriver");
    const message = document.getElementById("driverMessage");

    if (!input || !message) return;

    const name = input.value.trim();

    if (!name) {
        message.textContent = "Enter a driver name.";
        return;
    }

    try {
        const current = await api("/api/drivers");

        const drivers = Array.isArray(current.drivers)
            ? current.drivers
            : [];

        const data = await api("/api/drivers", {
            method: "POST",
            body: JSON.stringify({
                drivers: [...drivers, name]
            })
        });

        message.textContent = data.message || "Driver added.";

        input.value = "";

        await loadDrivers();
        await loadStatus();

    } catch (error) {
        message.textContent = error.message;
    }
}


/* ==================================================
   ENGINE MANAGEMENT
================================================== */

async function loadEngineSettings() {

    const selector = document.getElementById("engineMode");
    const result = document.getElementById("engineResult");

    try {
        const data = await api("/api/engine");

        if (selector) {
            selector.value = data.mode;
        }

        if (result) {
            showEngineDescription(data);
        }

    } catch (error) {
        if (result) {
            result.textContent = error.message;
        }

        console.error("Failed to load engine settings:", error);
    }
}


function showEngineDescription(data) {

    const result = document.getElementById("engineResult");

    if (!result) return;

    result.textContent =
        `${data.mode}: ${data.description}`;
}


async function updateEngineMode() {

    const selector = document.getElementById("engineMode");
    const result = document.getElementById("engineResult");

    if (!selector || !result) {
        console.error("Engine elements not found.");
        return;
    }

    const mode = selector.value;

    result.textContent = "Updating engine configuration...";

    try {
        const data = await api("/api/engine", {
            method: "POST",
            body: JSON.stringify({ mode })
        });

        showEngineDescription(data);

        await loadStatus();

    } catch (error) {
        result.textContent = error.message;
        console.error("Engine update failed:", error);
    }
}


/* ==================================================
   RACE SIMULATION INPUTS
================================================== */

function renderRaceInputs(drivers) {

    const container = document.getElementById("raceInputs");

    if (!container) return;

    container.replaceChildren();

    drivers.forEach((driver, index) => {

        const label = document.createElement("label");

        label.textContent =
            `${driver} — Lap time (seconds)`;

        const input = document.createElement("input");

        input.type = "number";
        input.step = "0.001";
        input.min = "0.001";
        input.max = "10000";
        input.required = true;
        input.id = `lapTime${index}`;
        input.placeholder = "Example: 90.250";

        label.appendChild(input);
        container.appendChild(label);
    });
}


/* ==================================================
   RACE SIMULATION
================================================== */

async function simulateRace() {

    const result = document.getElementById("raceResult");

    if (!result) return;

    try {
        const driverData = await api("/api/drivers");

        const drivers = Array.isArray(driverData.drivers)
            ? driverData.drivers
            : [];

        if (drivers.length === 0) {
            result.textContent = "Add drivers before starting the race.";
            return;
        }

        const lapTimes = [];

        for (let index = 0; index < drivers.length; index++) {

            const input = document.getElementById(`lapTime${index}`);

            if (!input) {
                result.textContent = "Race input fields not found.";
                return;
            }

            const value = Number(input.value);

            if (
                !input.value.trim() ||
                !Number.isFinite(value) ||
                value < 0.001 ||
                value > 10000
            ) {
                result.textContent =
                    `Enter a valid lap time for ${drivers[index]}.`;
                return;
            }

            lapTimes.push(value);
        }

        result.textContent = "Running race simulation...";

        const data = await api("/api/race", {
            method: "POST",
            body: JSON.stringify({
                lap_times: lapTimes
            })
        });

        result.innerHTML = `
            <h3>RACE RESULTS</h3>

            <p>
                ${escapeHTML(data.track)}
                —
                ${escapeHTML(data.country)}
            </p>

            <div class="race-results">
                ${data.results.map(driver => `
                    <div class="race-result-row">
                        <strong>P${escapeHTML(driver.position)}</strong>
                        <span>${escapeHTML(driver.driver)}</span>
                        <strong>${escapeHTML(driver.time)} s</strong>
                    </div>
                `).join("")}
            </div>

            <p class="success-text">
                RACE SIMULATION COMPLETED
            </p>
        `;

    } catch (error) {
        result.textContent = error.message;
        console.error("Race simulation failed:", error);
    }
}


/* ==================================================
   VEHICLE CONFIGURATION
================================================== */

async function loadBolide() {

    const result = document.getElementById("bolideResult");

    if (!result) return;

    try {
        const data = await api("/api/bolide");

        if (!data.configured) {
            result.textContent = data.message || "Vehicle not configured.";
            return;
        }

        const engine = document.getElementById("bolideEngine");
        const chassis = document.getElementById("bolideChassis");
        const tires = document.getElementById("bolideTires");

        if (engine) engine.value = data.engine;
        if (chassis) chassis.value = data.chassis;
        if (tires) tires.value = data.tires;

        result.innerHTML = `
            <h3>🏎️ ACTIVE VEHICLE CONFIGURATION</h3>

            <div class="result-grid">
                <div>
                    <small>ENGINE</small>
                    <h2>${escapeHTML(data.engine)}</h2>
                </div>

                <div>
                    <small>CHASSIS</small>
                    <h2>${escapeHTML(data.chassis)}</h2>
                </div>

                <div>
                    <small>TYRES</small>
                    <h2>${escapeHTML(data.tires.toUpperCase())}</h2>
                </div>
            </div>
        `;

    } catch (error) {
        result.textContent = error.message;
        console.error("Failed to load vehicle:", error);
    }
}


/* ==================================================
   SAVE VEHICLE CONFIGURATION
================================================== */

async function saveBolide() {

    const message = document.getElementById("bolideMessage");

    const engine = document.getElementById("bolideEngine");
    const chassis = document.getElementById("bolideChassis");
    const tires = document.getElementById("bolideTires");

    if (!message || !engine || !chassis || !tires) {
        console.error("Vehicle configuration elements not found.");
        return;
    }

    try {
        const data = await api("/api/bolide", {
            method: "POST",
            body: JSON.stringify({
                engine: engine.value,
                chassis: chassis.value,
                tires: tires.value
            })
        });

        message.textContent = data.message;
        message.className = "message success-text";

        await loadBolide();
        await loadStatus();

    } catch (error) {
        message.textContent = error.message;
        message.className = "message error-text";

        console.error("Failed to save vehicle:", error);
    }
}


/* ==================================================
   GLOBAL FUNCTIONS
   Required for HTML onclick attributes
================================================== */

Object.assign(window, {
    showPage,
    initializeSimulator,
    loadStatus,
    loadDrivers,
    addDriver,
    calculateFuelStrategy,
    calculateTireStrategy,
    loadEngineSettings,
    showEngineDescription,
    updateEngineMode,
    renderRaceInputs,
    simulateRace,
    loadWeather,
    loadBolide,
    saveBolide
});


/* ==================================================
   APPLICATION INITIALIZATION
================================================== */

document.addEventListener("DOMContentLoaded", async () => {

    console.log("🏎️ Racing Simulator starting...");

    await loadStatus();
    await loadDrivers();

    console.log("🏁 Racing Simulator initialized.");
});
