/* static/js/script.js */

/* ==================================================
   IMPORTS
================================================== */

import { api } from "./api.js";
import { loadWeather } from "./weather.js";

import {
    calculateFuelStrategy,
    calculateTireStrategy
} from "./strategy.js";


/* ==================================================
   DRIVER LIMITS
================================================== */

const MIN_DRIVERS = 3;
const MAX_DRIVERS = 5;


/* ==================================================
   REQUEST MANAGEMENT
================================================== */

const activeRequests = new Map();

let driverUpdateInProgress = false;
let raceInProgress = false;


function createRequestController(key) {

    const previous = activeRequests.get(key);

    if (previous) {
        previous.abort();
    }

    const controller = new AbortController();

    activeRequests.set(key, controller);

    return controller;
}


function isCurrentRequest(key, controller) {

    return activeRequests.get(key) === controller;
}


function finishRequest(key, controller) {

    if (isCurrentRequest(key, controller)) {
        activeRequests.delete(key);
    }
}


function isCancelled(error) {

    return error?.message === "Request was cancelled.";
}


/* ==================================================
   SAFE DOM HELPERS
================================================== */

function createElement(tag, className = "", text = "") {

    const element = document.createElement(tag);

    if (className) {
        element.className = className;
    }

    if (text !== "") {
        element.textContent = String(text);
    }

    return element;
}


function showMessage(element, message, type = "") {

    if (!element) return;

    element.textContent = String(message ?? "");

    element.className = `message ${type}`.trim();
}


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

    const actions = {

        setup: loadBolide,

        dashboard: loadStatus,

        drivers: loadDrivers,

        weather: loadWeather,

        strategy: async () => {
            await loadDrivers();
            await loadEngineSettings();
        }

    };

    if (actions[page]) {
        actions[page]();
    }
}


/* ==================================================
   DASHBOARD STATUS
================================================== */

async function loadStatus() {

    const controller = createRequestController("status");

    try {

        const data = await api("/api/status", {
            signal: controller.signal
        });

        if (!isCurrentRequest("status", controller)) {
            return;
        }

        const elements = {

            country: document.getElementById("countryStat"),

            track: document.getElementById("trackStat"),

            drivers: document.getElementById("driverStat"),

            engine: document.getElementById("engineStat"),

            status: document.getElementById("connection")

        };

        if (elements.country) {
            elements.country.textContent =
                data.country || "Not set";
        }

        if (elements.track) {
            elements.track.textContent =
                data.track || "Not set";
        }

        if (elements.drivers) {
            elements.drivers.textContent =
                Array.isArray(data.drivers)
                    ? data.drivers.length
                    : 0;
        }

        if (elements.engine) {
            elements.engine.textContent =
                data.engine_mode || "Standard";
        }

        if (elements.status) {
            elements.status.textContent = data.initialized
                ? "ONLINE"
                : "NOT INITIALIZED";
        }

        if (data.last_race) {
            renderLastRace(data.last_race);
        }

        return data;

    } catch (error) {

        if (!isCurrentRequest("status", controller)) {
            return;
        }

        if (isCancelled(error)) {
            return;
        }

        console.error(
            "Failed to load dashboard status:",
            error
        );

    } finally {

        finishRequest("status", controller);

    }
}

/* ==================================================
   DRIVER MANAGEMENT
================================================== */

async function loadDrivers() {

    const container = document.getElementById("driverList");

    const message = document.getElementById("driverMessage");

    const controller = createRequestController("drivers");

    try {

        const data = await api("/api/drivers", {
            signal: controller.signal
        });

        if (!isCurrentRequest("drivers", controller)) {
            return;
        }

        const drivers = Array.isArray(data.drivers)
            ? data.drivers
            : [];

        if (container) {

            container.replaceChildren();

            drivers.forEach((driver, index) => {

                const item = createElement(
                    "div",
                    "driver-item"
                );

                const name = document.createElement("input");

                name.type = "text";
                name.value = driver;
                name.maxLength = 60;
                name.className = "driver-name-input";

                name.setAttribute(
                    "aria-label",
                    `Driver ${index + 1} name`
                );

                const save = createElement(
                    "button",
                    "secondary",
                    "SAVE"
                );

                save.type = "button";
                save.disabled = driverUpdateInProgress;

                save.addEventListener("click", async () => {

                    const updated = [...drivers];

                    updated[index] = name.value.trim();

                    await saveDriverLineup(updated);

                });

                const remove = createElement(
                    "button",
                    "secondary",
                    "REMOVE"
                );

                remove.type = "button";

                remove.disabled =
                    drivers.length <= MIN_DRIVERS ||
                    driverUpdateInProgress;

                remove.title = drivers.length <= MIN_DRIVERS
                    ? "Minimum of 3 drivers required."
                    : "Remove this driver.";

                remove.addEventListener("click", async () => {

                    if (driverUpdateInProgress) {
                        return;
                    }

                    if (drivers.length <= MIN_DRIVERS) {

                        showMessage(
                            message,
                            "Cannot remove driver. Your team must have at least 3 drivers.",
                            "error-text"
                        );

                        return;
                    }

                    const updated = drivers.filter(
                        (_, i) => i !== index
                    );

                    await saveDriverLineup(updated);

                });

                item.append(name, save, remove);

                container.appendChild(item);

            });

        }

        const count = document.getElementById("driverCount");

        if (count) {
            count.textContent =
                `${drivers.length} / ${MAX_DRIVERS} drivers (Limit: ${MIN_DRIVERS}–${MAX_DRIVERS})`;
        }

        const stat = document.getElementById("driverStat");

        if (stat) {
            stat.textContent = drivers.length;
        }

        const addButton = document.getElementById(
            "addDriverButton"
        );

        if (addButton) {

            addButton.disabled =
                drivers.length >= MAX_DRIVERS ||
                driverUpdateInProgress;

            addButton.title =
                drivers.length >= MAX_DRIVERS
                    ? "Maximum of 5 drivers reached."
                    : "Add a new driver.";

        }

        renderRaceInputs(drivers);

        return drivers;

    } catch (error) {

        if (!isCurrentRequest("drivers", controller)) {
            return;
        }

        if (isCancelled(error)) {
            return;
        }

        if (container) {
            container.textContent = error.message;
        }

        console.error(
            "Failed to load drivers:",
            error
        );

    } finally {

        finishRequest("drivers", controller);

    }
}


/* ==================================================
   SAVE DRIVER LINEUP
================================================== */

async function saveDriverLineup(drivers) {

    const message = document.getElementById("driverMessage");

    if (driverUpdateInProgress) {
        return;
    }

    if (!Array.isArray(drivers)) {

        showMessage(
            message,
            "Invalid driver lineup.",
            "error-text"
        );

        return;
    }

    if (drivers.length < MIN_DRIVERS) {

        showMessage(
            message,
            "A minimum of 3 drivers is required.",
            "error-text"
        );

        return;
    }

    if (drivers.length > MAX_DRIVERS) {

        showMessage(
            message,
            "A maximum of 5 drivers is allowed.",
            "error-text"
        );

        return;
    }

    const normalizedDrivers = drivers.map(driver =>
        typeof driver === "string"
            ? driver.trim()
            : ""
    );

    if (
        normalizedDrivers.some(driver =>
            !driver || driver.length > 60
        )
    ) {

        showMessage(
            message,
            "All driver names must contain between 1 and 60 characters.",
            "error-text"
        );

        return;
    }

    driverUpdateInProgress = true;

    try {

        const data = await api("/api/drivers", {

            method: "POST",

            body: JSON.stringify({
                drivers: normalizedDrivers
            })

        });

        showMessage(
            message,
            data.message || "Driver lineup updated successfully.",
            "success-text"
        );

        await loadStatus();

    } catch (error) {

        showMessage(
            message,
            error.message,
            "error-text"
        );

    } finally {

        driverUpdateInProgress = false;

        await loadDrivers();

    }
}


/* ==================================================
   ADD DRIVER
================================================== */

async function addDriver() {

    const input = document.getElementById("newDriver");

    const message = document.getElementById("driverMessage");

    if (!input || !message || driverUpdateInProgress) {
        return;
    }

    const name = input.value.trim();

    if (!name) {

        showMessage(
            message,
            "Please enter a driver name.",
            "error-text"
        );

        return;
    }

    if (name.length > 60) {

        showMessage(
            message,
            "Driver name cannot exceed 60 characters.",
            "error-text"
        );

        return;
    }

    try {

        const current = await api("/api/drivers");

        const drivers = Array.isArray(current.drivers)
            ? current.drivers
            : [];

        if (drivers.length >= MAX_DRIVERS) {

            showMessage(
                message,
                "Maximum of 5 drivers reached.",
                "error-text"
            );

            return;
        }

        await saveDriverLineup([
            ...drivers,
            name
        ]);

        input.value = "";

    } catch (error) {

        showMessage(
            message,
            error.message,
            "error-text"
        );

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

        showMessage(
            message,
            "Enter track and country.",
            "error-text"
        );

        return;
    }

    showMessage(message, "Initializing simulator...");

    try {

        const data = await api("/api/setup", {

            method: "POST",

            body: JSON.stringify({
                track,
                country
            })

        });

        showMessage(
            message,
            data.message || "Simulator initialized successfully.",
            "success-text"
        );

        await loadStatus();
        await loadBolide();

    } catch (error) {

        showMessage(
            message,
            error.message,
            "error-text"
        );

        console.error(
            "Simulator initialization failed:",
            error
        );

    }
}


/* ==================================================
   ENGINE MANAGEMENT
================================================== */

async function loadEngineSettings() {

    const selector = document.getElementById("engineMode");
    const result = document.getElementById("engineResult");

    const controller = createRequestController("engine");

    try {

        const data = await api("/api/engine", {
            signal: controller.signal
        });

        if (!isCurrentRequest("engine", controller)) {
            return;
        }

        if (selector) {
            selector.value = data.mode;
        }

        showEngineDescription(data);

    } catch (error) {

        if (!isCurrentRequest("engine", controller)) {
            return;
        }

        if (isCancelled(error)) {
            return;
        }

        if (result) {
            result.textContent = error.message;
        }

        console.error(
            "Failed to load engine settings:",
            error
        );

    } finally {

        finishRequest("engine", controller);

    }
}


/* ==================================================
   ENGINE DESCRIPTION
================================================== */

function showEngineDescription(data) {

    const result = document.getElementById("engineResult");

    if (!result || !data) {
        return;
    }

    result.textContent =
        `${data.mode}: ${data.description}`;

}


/* ==================================================
   UPDATE ENGINE MODE
================================================== */

async function updateEngineMode() {

    const selector = document.getElementById("engineMode");
    const result = document.getElementById("engineResult");

    if (!selector || !result) {
        console.error("Engine elements not found.");
        return;
    }

    const mode = selector.value;

    result.textContent =
        "Updating engine configuration...";

    try {

        const data = await api("/api/engine", {

            method: "POST",

            body: JSON.stringify({ mode })

        });

        showEngineDescription(data);

        await loadStatus();

    } catch (error) {

        result.textContent = error.message;

        console.error(
            "Engine update failed:",
            error
        );

    }

}

/* ==================================================
   VEHICLE CONFIGURATION
================================================== */

async function loadBolide() {

    const result = document.getElementById("bolideResult");

    if (!result) {
        return;
    }

    const controller = createRequestController("bolide");

    try {

        const data = await api("/api/bolide", {
            signal: controller.signal
        });

        if (!isCurrentRequest("bolide", controller)) {
            return;
        }

        if (!data.configured) {

            result.textContent =
                data.message || "Vehicle not configured.";

            return;
        }

        const engine = document.getElementById("bolideEngine");
        const chassis = document.getElementById("bolideChassis");
        const tires = document.getElementById("bolideTires");

        if (engine) engine.value = data.engine;
        if (chassis) chassis.value = data.chassis;
        if (tires) tires.value = data.tires;

        result.replaceChildren();

        const heading = createElement(
            "h3",
            "",
            "🏎️ ACTIVE VEHICLE CONFIGURATION"
        );

        const grid = createElement(
            "div",
            "result-grid"
        );

        const configurations = [

            ["ENGINE", data.engine],

            ["CHASSIS", data.chassis],

            [
                "TYRES",
                String(data.tires ?? "").toUpperCase()
            ]

        ];

        configurations.forEach(([label, value]) => {

            const item = document.createElement("div");

            const small = createElement(
                "small",
                "",
                label
            );

            const title = createElement(
                "h2",
                "",
                value
            );

            item.append(small, title);

            grid.appendChild(item);

        });

        result.append(heading, grid);

    } catch (error) {

        if (!isCurrentRequest("bolide", controller)) {
            return;
        }

        if (isCancelled(error)) {
            return;
        }

        result.textContent = error.message;

        console.error(
            "Failed to load vehicle:",
            error
        );

    } finally {

        finishRequest("bolide", controller);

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

        console.error(
            "Vehicle configuration elements not found."
        );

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

        showMessage(
            message,
            data.message || "Vehicle configuration saved.",
            "success-text"
        );

        await loadBolide();
        await loadStatus();

    } catch (error) {

        showMessage(
            message,
            error.message,
            "error-text"
        );

        console.error(
            "Failed to save vehicle:",
            error
        );

    }

}


/* ==================================================
   RACE SIMULATION INPUTS
================================================== */

function renderRaceInputs(drivers) {

    const container = document.getElementById("raceInputs");

    if (!container) {
        return;
    }

    container.replaceChildren();

    if (!Array.isArray(drivers)) {
        return;
    }

    drivers.forEach((driver, index) => {

        const label = createElement(
            "label",
            "",
            `${driver} — Lap time (seconds)`
        );

        const input = document.createElement("input");

        input.type = "number";
        input.step = "0.001";
        input.min = "0.001";
        input.max = "10000";
        input.required = true;
        input.id = `lapTime${index}`;
        input.placeholder = "Example: 90.250";

        input.setAttribute(
            "aria-label",
            `Lap time for ${driver}`
        );

        label.appendChild(input);

        container.appendChild(label);

    });

}


/* ==================================================
   RACE RESULT RENDERING
================================================== */

function renderRaceResults(results, track, country) {

    const result = document.getElementById("raceResult");

    if (!result) {
        return;
    }

    if (!Array.isArray(results)) {

        result.textContent = "Invalid race results.";

        return;
    }

    result.replaceChildren();

    const heading = createElement(
        "h3",
        "",
        "RACE RESULTS"
    );

    const trackInfo = createElement(
        "p",
        "",
        `${track || "Unknown"} — ${country || "Unknown"}`
    );

    const resultsContainer = createElement(
        "div",
        "race-results"
    );

    results.forEach(driver => {

        const row = createElement(
            "div",
            "race-result-row"
        );

        const position = createElement(
            "strong",
            "",
            `P${driver.position}`
        );

        const name = createElement(
            "span",
            "",
            driver.driver
        );

        const time = createElement(
            "strong",
            "",
            `${driver.time} s`
        );

        row.append(
            position,
            name,
            time
        );

        resultsContainer.appendChild(row);

    });

    const success = createElement(
        "p",
        "success-text",
        "RACE SIMULATION COMPLETED"
    );

    result.append(
        heading,
        trackInfo,
        resultsContainer,
        success
    );

}


/* ==================================================
   RACE SIMULATION
================================================== */

async function simulateRace() {

    const result = document.getElementById("raceResult");

    if (!result) {
        return;
    }

    if (raceInProgress) {
        return;
    }

    raceInProgress = true;

    result.textContent = "Checking simulator status...";

    try {

        // CHECK SIMULATOR INITIALIZATION

        const status = await api("/api/status");

        if (!status.initialized) {

            throw new Error(
                "Initialize the simulator before starting a race."
            );

        }

        // GET CURRENT DRIVERS

        const driverData = await api("/api/drivers");

        const drivers = Array.isArray(driverData.drivers)
            ? driverData.drivers
            : [];

        if (
            drivers.length < MIN_DRIVERS ||
            drivers.length > MAX_DRIVERS
        ) {

            throw new Error(
                "The team must contain between 3 and 5 drivers."
            );

        }

        // VALIDATE LAP TIMES

        const lapTimes = [];

        for (let index = 0; index < drivers.length; index++) {

            const input = document.getElementById(
                `lapTime${index}`
            );

            if (!input) {

                throw new Error(
                    "Race input fields not found. Reload the driver list."
                );

            }

            const rawValue = input.value.trim();

            const value = Number(rawValue);

            if (
                !rawValue ||
                !Number.isFinite(value) ||
                value < 0.001 ||
                value > 10000
            ) {

                throw new Error(
                    `Enter a valid lap time for ${drivers[index]}.`
                );

            }

            lapTimes.push(value);

        }

        // RUN RACE

        result.textContent = "Running race simulation...";

        const data = await api("/api/race", {

            method: "POST",

            body: JSON.stringify({
                lap_times: lapTimes
            })

        });

        if (!Array.isArray(data.results)) {

            throw new Error(
                "Invalid race results received."
            );

        }

        // DISPLAY RESULTS

        renderRaceResults(
            data.results,
            data.track,
            data.country
        );

        // UPDATE DASHBOARD

        await loadStatus();

    } catch (error) {

        result.textContent = error.message;

        console.error(
            "Race simulation failed:",
            error
        );

    } finally {

        raceInProgress = false;

    }

}

/* ==================================================
   LAST RACE HISTORY
================================================== */

function renderLastRace(race) {

    const result = document.getElementById("raceResult");

    if (!result) {
        return;
    }

    if (
        !race ||
        !Array.isArray(race.results)
    ) {

        result.textContent =
            "No previous race results available.";

        return;
    }

    result.replaceChildren();

    const heading = createElement(
        "h3",
        "",
        "LAST COMPLETED RACE"
    );

    const track = createElement(
        "p",
        "",
        `${race.track || "Unknown"} — ${race.country || "Unknown"}`
    );

    const rows = createElement(
        "div",
        "race-results"
    );

    race.results.forEach(driver => {

        const row = createElement(
            "div",
            "race-result-row"
        );

        row.append(

            createElement(
                "strong",
                "",
                `P${driver.position}`
            ),

            createElement(
                "span",
                "",
                driver.driver
            ),

            createElement(
                "strong",
                "",
                `${driver.time} s`
            )

        );

        rows.appendChild(row);

    });

    const notice = createElement(
        "p",
        "message",
        "Historical result. It may reflect an earlier team configuration."
    );

    result.append(
        heading,
        track,
        rows,
        notice
    );

}


/* ==================================================
   EVENT LISTENERS
================================================== */

function registerEventListeners() {

    // PAGE NAVIGATION

    document.querySelectorAll("[data-page]").forEach(button => {

        button.addEventListener("click", () => {

            showPage(button.dataset.page, button);

        });

    });


    // SIMULATOR INITIALIZATION

    document.querySelector(
        '[data-action="initialize-simulator"]'
    )?.addEventListener("click", initializeSimulator);


    // VEHICLE CONFIGURATION

    document.querySelector(
        '[data-action="save-bolide"]'
    )?.addEventListener("click", saveBolide);


    // DRIVER MANAGEMENT

    document.querySelector(
        '[data-action="add-driver"]'
    )?.addEventListener("click", addDriver);


    // FUEL STRATEGY

    document.querySelector(
        '[data-action="calculate-fuel"]'
    )?.addEventListener("click", calculateFuelStrategy);


    // TIRE STRATEGY

    document.querySelector(
        '[data-action="calculate-tire"]'
    )?.addEventListener("click", calculateTireStrategy);


    // ENGINE MANAGEMENT

    document.querySelector(
        '[data-action="update-engine"]'
    )?.addEventListener("click", updateEngineMode);


    // RACE SIMULATION

    document.querySelector(
        '[data-action="simulate-race"]'
    )?.addEventListener("click", simulateRace);


    // LAST RACE HISTORY

    document.getElementById("refreshLastRace")
        ?.addEventListener("click", loadStatus);

}


/* ==================================================
   APPLICATION INITIALIZATION
================================================== */

document.addEventListener(
    "DOMContentLoaded",
    async () => {

        console.log(
            "🏎️ Racing Simulator starting..."
        );

        // REGISTER ALL EVENT LISTENERS

        registerEventListeners();

        try {

            await Promise.all([

                loadStatus(),

                loadDrivers(),

                loadBolide()

            ]);

            console.log(
                "🏁 Racing Simulator initialized."
            );

        } catch (error) {

            console.error(
                "Application initialization failed:",
                error
            );

        }

    }
);

