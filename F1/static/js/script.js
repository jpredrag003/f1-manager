/* static/js/script.css */

async function api(url, options = {}) {
    const response = await fetch(url, {
        ...options,
        headers: {
            "Content-Type": "application/json",
            ...(options.headers || {})
        }
    });

    const data = await response.json();

    if (!response.ok || data.success === false) {
        throw new Error(
            data.message || data.error || "Request failed"
        );
    }

    return data;
}


// ==================================================
// PAGE NAVIGATION
// ==================================================

function showPage(page, button) {
    if (page === "setup") loadBolide();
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

    if (page === "dashboard") loadStatus();
    if (page === "drivers") loadDrivers();
    if (page === "weather") loadWeather();

    if (page === "strategy") {
        loadDrivers();
        loadEngineSettings();
    }
}


// ==================================================
// DASHBOARD STATUS
// ==================================================

async function loadStatus() {
    try {
        const data = await api("/api/status");

        document.getElementById("connection").textContent =
            "CONNECTED";

        document.getElementById("trackStat").textContent =
            data.track || "Not selected";

        document.getElementById("countryStat").textContent =
            data.country || "Not selected";

        document.getElementById("driverStat").textContent =
            data.drivers.length;

        document.getElementById("engineStat").textContent =
            data.engine_mode || "Standard";

    } catch (error) {
        document.getElementById("connection").textContent =
            "OFFLINE";
    }
}


// ==================================================
// SIMULATOR INITIALIZATION
// ==================================================

async function initializeSimulator() {
    const track = document.getElementById("trackInput").value.trim();
    const country = document.getElementById("countryInput").value.trim();

    const message = document.getElementById("setupMessage");

    if (!track || !country) {
        message.textContent = "Enter track and country.";
        return;
    }

    try {
        const data = await api("/api/setup", {
            method: "POST",
            body: JSON.stringify({
                track,
                country
            })
        });

        message.textContent = data.message;

        await loadStatus();

    } catch (error) {
        message.textContent = error.message;
    }
}


// ==================================================
// DRIVER MANAGEMENT
// ==================================================

async function loadDrivers() {
    const container = document.getElementById("driverList");

    try {
        const data = await api("/api/drivers");

        if (container) {
            container.innerHTML = "";

            data.drivers.forEach((driver, index) => {
                const item = document.createElement("div");

                item.className = "driver-item";
                item.textContent =
                    `DRIVER ${index + 1} — ${driver}`;

                container.appendChild(item);
            });
        }

        renderRaceInputs(data.drivers);

        const stat = document.getElementById("driverStat");

        if (stat) {
            stat.textContent = data.drivers.length;
        }

    } catch (error) {
        if (container) {
            container.textContent = error.message;
        }
    }
}


async function addDriver() {
    const input = document.getElementById("newDriver");
    const message = document.getElementById("driverMessage");

    const name = input.value.trim();

    if (!name) {
        message.textContent = "Enter a driver name.";
        return;
    }

    try {
        const current = await api("/api/drivers");

        const data = await api("/api/drivers", {
            method: "POST",
            body: JSON.stringify({
                drivers: [...current.drivers, name]
            })
        });

        message.textContent = data.message;

        input.value = "";

        await loadDrivers();
        await loadStatus();

    } catch (error) {
        message.textContent = error.message;
    }
}


// ==================================================
// FUEL MANAGEMENT
// ==================================================

async function calculateFuelStrategy() {
    const result = document.getElementById("fuelResult");

    const laps = Number(document.getElementById("fuelLaps").value);
    const fuelPerLap = Number(document.getElementById("fuelPerLap").value);
    const capacity = Number(document.getElementById("fuelCapacity").value);
    const reserve = Number(document.getElementById("fuelReserve").value);

    if (
        !Number.isInteger(laps) ||
        laps <= 0 ||
        !Number.isFinite(fuelPerLap) ||
        fuelPerLap <= 0 ||
        !Number.isFinite(capacity) ||
        capacity <= 0 ||
        !Number.isFinite(reserve) ||
        reserve < 0 ||
        reserve > 100
    ) {
        result.textContent = "Enter valid fuel parameters.";
        return;
    }

    result.textContent = "Calculating fuel requirements...";

    try {
        const data = await api("/api/fuel", {
            method: "POST",
            body: JSON.stringify({
                laps,
                fuel_per_lap: fuelPerLap,
                capacity,
                reserve
            })
        });

        result.innerHTML = `
            <div class="result-grid">
                <div>
                    <small>TOTAL FUEL REQUIRED</small>
                    <h2>${escapeHTML(Number(data.total_fuel).toFixed(2))} kg</h2>
                </div>

                <div>
                    <small>REMAINING FUEL</small>
                    <h2>${escapeHTML(Number(data.remaining_fuel).toFixed(2))} kg</h2>
                </div>

                <div>
                    <small>FUEL SHORTAGE</small>
                    <h2>${escapeHTML(Number(data.shortage).toFixed(2))} kg</h2>
                </div>
            </div>

            <p class="${data.sufficient ? "success-text" : "error-text"}">
                ${escapeHTML(data.status)}
            </p>
        `;

    } catch (error) {
        result.textContent = error.message;
    }
}


// ==================================================
// TIRE MANAGEMENT
// ==================================================

async function calculateTireStrategy() {
    const result = document.getElementById("tireResult");
    const chart = document.getElementById("tireChart");

    const compound = document.getElementById("tireCompound").value;
    const laps = Number(document.getElementById("tireLaps").value);
    const wear = Number(document.getElementById("tireWear").value);
    const factor = Number(document.getElementById("trackFactor").value);

    if (
        !Number.isInteger(laps) ||
        laps <= 0 ||
        !Number.isFinite(wear) ||
        wear <= 0 ||
        !Number.isFinite(factor) ||
        factor <= 0
    ) {
        result.textContent = "Enter valid tire parameters.";
        return;
    }

    result.textContent = "Simulating tire degradation...";
    chart.replaceChildren();

    try {
        const data = await api("/api/tires", {
            method: "POST",
            body: JSON.stringify({
                compound,
                laps,
                base_wear_per_lap: wear,
                track_factor: factor,
                max_wear: 100
            })
        });

        const finalWear = Number(data.final_wear);
        const remainingLife = Number(data.remaining_life);

        result.innerHTML = `
            <div class="result-grid">
                <div>
                    <small>COMPOUND</small>
                    <h2>${escapeHTML(data.compound.toUpperCase())}</h2>
                </div>

                <div>
                    <small>FINAL TIRE WEAR</small>
                    <h2>${escapeHTML(finalWear.toFixed(1))}%</h2>
                </div>

                <div>
                    <small>REMAINING LIFE</small>
                    <h2>${escapeHTML(remainingLife.toFixed(1))}%</h2>
                </div>
            </div>
        `;

        data.history.forEach(step => {
            const bar = document.createElement("div");
            bar.className = "tire-bar";

            const value = Math.min(
                100,
                Math.max(0, Number(step.wear_percent))
            );

            const barValue = document.createElement("div");
            barValue.className = "tire-bar-value";
            barValue.style.height = `${value}%`;
            barValue.title =
                `Lap ${Number(step.lap)}: ${value.toFixed(1)}%`;

            const label = document.createElement("small");
            label.textContent = String(step.lap);

            bar.append(barValue, label);
            chart.appendChild(bar);
        });

    } catch (error) {
        result.textContent = error.message;
    }
}


// ==================================================
// ENGINE MANAGEMENT
// ==================================================

async function loadEngineSettings() {
    try {
        const data = await api("/api/engine");

        const selector = document.getElementById("engineMode");

        selector.value = data.mode;

        showEngineDescription(data);

    } catch (error) {
        document.getElementById("engineResult").textContent =
            error.message;
    }
}


function showEngineDescription(data) {
    const result = document.getElementById("engineResult");

    result.textContent =
        `${data.mode}: ${data.description}`;
}


async function updateEngineMode() {
    const mode = document.getElementById("engineMode").value;
    const result = document.getElementById("engineResult");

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
    }
}


// ==================================================
// RACE SIMULATION INPUTS
// ==================================================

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


// ==================================================
// RACE SIMULATION
// ==================================================

async function simulateRace() {
    const result = document.getElementById("raceResult");

    try {
        const driverData = await api("/api/drivers");
        const lapTimes = [];

        for (
            let index = 0;
            index < driverData.drivers.length;
            index++
        ) {
            const input = document.getElementById(`lapTime${index}`);
            const value = Number(input.value);

            if (
                !input.value.trim() ||
                !Number.isFinite(value) ||
                value < 0.001 ||
                value > 10000
            ) {
                result.textContent =
                    `Enter a valid lap time for ${driverData.drivers[index]}.`;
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
    }
}


// ==================================================
// TIRE MANAGEMENT
// ==================================================

async function calculateTireStrategy() {
    const result = document.getElementById("tireResult");
    const chart = document.getElementById("tireChart");

    const compound =
        document.getElementById("tireCompound").value;

    const laps = Number(
        document.getElementById("tireLaps").value
    );

    const wear = Number(
        document.getElementById("tireWear").value
    );

    const factor = Number(
        document.getElementById("trackFactor").value
    );

    if (
        !Number.isInteger(laps) ||
        laps <= 0 ||
        !Number.isFinite(wear) ||
        wear <= 0 ||
        !Number.isFinite(factor) ||
        factor <= 0
    ) {
        result.textContent = "Enter valid tire parameters.";
        return;
    }

    result.textContent = "Simulating tire degradation...";
    chart.innerHTML = "";

    try {
        const data = await api("/api/tires", {
            method: "POST",
            body: JSON.stringify({
                compound,
                laps,
                base_wear_per_lap: wear,
                track_factor: factor,
                max_wear: 100
            })
        });

        result.innerHTML = `
            <div class="result-grid">

                <div>
                    <small>COMPOUND</small>
                    <h2>${data.compound.toUpperCase()}</h2>
                </div>

                <div>
                    <small>FINAL TIRE WEAR</small>
                    <h2>${Number(data.final_wear).toFixed(1)}%</h2>
                </div>

                <div>
                    <small>REMAINING LIFE</small>
                    <h2>${Number(data.remaining_life).toFixed(1)}%</h2>
                </div>

            </div>
        `;

        // Build tire degradation chart

        data.history.forEach(step => {
            const bar = document.createElement("div");

            bar.className = "tire-bar";

            const value = Math.min(
                100,
                Math.max(0, Number(step.wear_percent))
            );

            bar.innerHTML = `
                <div class="tire-bar-value"
                     style="height:${value}%"
                     title="Lap ${step.lap}: ${value.toFixed(1)}%">
                </div>
                <small>${step.lap}</small>
            `;

            chart.appendChild(bar);
        });

    } catch (error) {
        result.textContent = error.message;
    }
}


// ==================================================
// ENGINE MANAGEMENT
// ==================================================

async function loadEngineSettings() {
    try {
        const data = await api("/api/engine");

        const selector = document.getElementById("engineMode");

        selector.value = data.mode;

        showEngineDescription(data);

    } catch (error) {
        document.getElementById("engineResult").textContent =
            error.message;
    }
}


function showEngineDescription(data) {
    const result = document.getElementById("engineResult");

    result.textContent =
        `${data.mode}: ${data.description}`;
}


async function updateEngineMode() {
    const mode = document.getElementById("engineMode").value;

    const result = document.getElementById("engineResult");

    result.textContent = "Updating engine configuration...";

    try {
        const data = await api("/api/engine", {
            method: "POST",
            body: JSON.stringify({
                mode
            })
        });

        showEngineDescription(data);

        await loadStatus();

    } catch (error) {
        result.textContent = error.message;
    }
}


// ==================================================
// RACE SIMULATION INPUTS
// ==================================================

function renderRaceInputs(drivers) {
    const container = document.getElementById("raceInputs");

    if (!container) return;

    container.innerHTML = "";

    drivers.forEach((driver, index) => {
        const label = document.createElement("label");

        label.textContent = `${driver} — Lap time (seconds)`;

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


// ==================================================
// RACE SIMULATION
// ==================================================

async function simulateRace() {
    const result = document.getElementById("raceResult");

    try {
        const driverData = await api("/api/drivers");

        const lapTimes = [];

        for (let index = 0; index < driverData.drivers.length; index++) {
            const input = document.getElementById(`lapTime${index}`);

            const value = Number(input.value);

            if (
                !input.value.trim() ||
                !Number.isFinite(value) ||
                value < 0.001 ||
                value > 10000
            ) {
                result.textContent =
                    `Enter a valid lap time for ${driverData.drivers[index]}.`;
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
                ${data.track} — ${data.country}
            </p>

            <div class="race-results">
                ${data.results.map(driver => `
                    <div class="race-result-row">
                        <strong>P${driver.position}</strong>
                        <span>${escapeHTML(driver.driver)}</span>
                        <strong>${escapeHTML(String(driver.time))} s</strong>
                    </div>
                `).join("")}
            </div>

            <p class="success-text">
                RACE SIMULATION COMPLETED
            </p>
        `;

    } catch (error) {
        result.textContent = error.message;
    }
}


// ==================================================
// SAFE HTML OUTPUT
// ==================================================

// ==================================================
// SAFE HTML OUTPUT
// ==================================================

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, character => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[character]);
}


// ==================================================
// API COMMUNICATION
// ==================================================

async function api(url, options = {}) {
    const response = await fetch(url, {
        ...options,
        headers: {
            "Content-Type": "application/json",
            ...(options.headers || {})
        }
    });

    let data;

    try {
        data = await response.json();
    } catch {
        throw new Error("Invalid server response.");
    }

    if (!response.ok || data.success === false) {
        throw new Error(
            data.message || data.error || "Request failed."
        );
    }

    return data;
}

// ==================================================
// WEATHER CENTER
// ==================================================


// ==================================================
// WEATHER CENTER
// ==================================================

async function loadWeather() {
    const container = document.getElementById("weatherData");

    try {
        const data = await api("/api/weather");

        const weatherIcons = {
            clear: "☀️",
            sunny: "☀️",
            cloudy: "☁️",
            overcast: "🌥️",
            rain: "🌧️",
            rainy: "🌧️",
            drizzle: "🌦️",
            storm: "⛈️",
            thunderstorm: "⛈️",
            snow: "❄️",
            fog: "🌫️",
            mist: "🌫️",
            wind: "💨"
        };

        // OFFLINE WEATHER DISPLAY

        if (!data.available) {
            container.innerHTML = `
                <div class="weather-dashboard">
                    <div class="weather-main">
                        <div class="weather-icon">🌤️</div>
                        <h2>Weather Data Unavailable</h2>
                        <p>${escapeHTML(data.message)}</p>
                    </div>

                    <div class="weather-grid">
                        <div class="weather-card">
                            <span>🏁</span>
                            <small>CIRCUIT</small>
                            <h3>${escapeHTML(data.circuit || "Unknown")}</h3>
                        </div>

                        <div class="weather-card">
                            <span>🌍</span>
                            <small>COUNTRY</small>
                            <h3>${escapeHTML(data.country || "Unknown")}</h3>
                        </div>

                        <div class="weather-card">
                            <span>🌡️</span>
                            <small>TEMPERATURE</small>
                            <h3>-- °C</h3>
                        </div>

                        <div class="weather-card">
                            <span>💧</span>
                            <small>HUMIDITY</small>
                            <h3>-- %</h3>
                        </div>

                        <div class="weather-card">
                            <span>💨</span>
                            <small>WIND SPEED</small>
                            <h3>-- km/h</h3>
                        </div>

                        <div class="weather-card">
                            <span>🌧️</span>
                            <small>RAIN PROBABILITY</small>
                            <h3>-- %</h3>
                        </div>
                    </div>

                    <div class="weather-offline">
                        <span>🔴</span>
                        LIVE WEATHER OFFLINE
                    </div>

                    <button class="primary"
                        onclick="loadWeather()">
                        ↻ RETRY CONNECTION
                    </button>
                </div>
            `;

            return;
        }

        // LIVE WEATHER DISPLAY

        const conditionText =
            typeof data.conditions === "string"
                ? data.conditions
                : data.conditions?.description ||
                  data.conditions?.condition ||
                  data.conditions?.main ||
                  "Unknown conditions";

        const condition = conditionText.toLowerCase();

        const icon =
            weatherIcons[condition] ||
            (condition.includes("rain") ? "🌧️" :
            condition.includes("cloud") ? "☁️" :
            condition.includes("storm") ? "⛈️" :
            condition.includes("sun") ||
            condition.includes("clear") ? "☀️" :
            "🌤️");

        container.innerHTML = `
            <div class="weather-dashboard">

                <div class="weather-main">
                    <div class="weather-icon">${icon}</div>
                    <h2>${escapeHTML(data.temperature ?? "--")} °C</h2>
                    <p>${escapeHTML(conditionText)}</p>
                    <span>LIVE TRACK WEATHER</span>
                </div>

                <div class="weather-grid">

                    <div class="weather-card">
                        <span>🏁</span>
                        <small>CIRCUIT</small>
                        <h3>${escapeHTML(data.circuit || "--")}</h3>
                    </div>

                    <div class="weather-card">
                        <span>🌍</span>
                        <small>COUNTRY</small>
                        <h3>${escapeHTML(data.country || "--")}</h3>
                    </div>

                    <div class="weather-card">
                        <span>🌡️</span>
                        <small>TEMPERATURE</small>
                        <h3>${escapeHTML(data.temperature ?? "--")} °C</h3>
                    </div>

                    <div class="weather-card">
                        <span>💧</span>
                        <small>HUMIDITY</small>
                        <h3>${escapeHTML(data.humidity ?? "--")} %</h3>
                    </div>

                    <div class="weather-card">
                        <span>💨</span>
                        <small>WIND SPEED</small>
                        <h3>${escapeHTML(data.wind_speed ?? "--")} km/h</h3>
                    </div>

                    <div class="weather-card">
                        <span>🌧️</span>
                        <small>RAIN PROBABILITY</small>
                        <h3>${escapeHTML(data.rain_probability ?? "--")} %</h3>
                    </div>

                </div>
            </div>
        `;

    } catch (error) {
        container.innerHTML = `
            <div class="weather-offline">
                🔴 WEATHER CONNECTION ERROR

                <p>${escapeHTML(error.message)}</p>

                <button class="primary"
                    onclick="loadWeather()">
                    ↻ RETRY
                </button>
            </div>
        `;
    }
}


// ==================================================
// VEHICLE CONFIGURATION
// ==================================================

async function loadBolide() {
    const result = document.getElementById("bolideResult");

    try {
        const data = await api("/api/bolide");

        if (!data.configured) {
            result.textContent = data.message;
            return;
        }

        document.getElementById("bolideEngine").value = data.engine;
        document.getElementById("bolideChassis").value = data.chassis;
        document.getElementById("bolideTires").value = data.tires;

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
    }
}


// ==================================================
// SAVE VEHICLE CONFIGURATION
// ==================================================

async function saveBolide() {
    const message = document.getElementById("bolideMessage");

    const engine = document.getElementById("bolideEngine").value;
    const chassis = document.getElementById("bolideChassis").value;
    const tires = document.getElementById("bolideTires").value;

    try {
        const data = await api("/api/bolide", {
            method: "POST",
            body: JSON.stringify({
                engine,
                chassis,
                tires
            })
        });

        message.textContent = data.message;
        message.className = "message success-text";

        await loadBolide();
        await loadStatus();

    } catch (error) {
        message.textContent = error.message;
        message.className = "message error-text";
    }
}


// ==================================================
// APPLICATION START
// ==================================================

document.addEventListener("DOMContentLoaded", async () => {
    await loadStatus();
    await loadDrivers();
});
