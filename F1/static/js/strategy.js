
/* static/js/strategy.js */

import { api } from "./api.js";

import {
    RACE_LIMITS,
    REQUEST_TIMEOUT,
    MAX_FUEL_RESERVE,
    MAX_TIRE_WEAR
} from "./constants.js";


// ==================================================
// REQUEST MANAGEMENT
// ==================================================

const activeRequests = new Map();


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

    return (
        error?.message === "Request was cancelled." ||
        error?.name === "AbortError"
    );
}


// ==================================================
// SAFE DOM HELPERS
// ==================================================

function createElement(
    tag,
    className = "",
    text = ""
) {

    const element = document.createElement(tag);

    if (className) {
        element.className = className;
    }

    if (text !== "") {
        element.textContent = String(text);
    }

    return element;
}


function getElement(id) {

    return document.getElementById(id);
}


function getInputValue(id) {

    const element = getElement(id);

    if (!element || !("value" in element)) {

        throw new Error(
            `Required input element not found: ${id}`
        );
    }

    return String(element.value).trim();
}


// ==================================================
// INPUT HELPERS
// ==================================================

function parseNumber(value, name) {

    if (value === "") {
        throw new Error(`${name} is required.`);
    }

    const number = Number(value);

    if (!Number.isFinite(number)) {
        throw new Error(`${name} must be numeric.`);
    }

    return number;
}


function parseLaps(value) {

    const laps = parseNumber(value, "Laps");

    if (
        !Number.isInteger(laps) ||
        laps < RACE_LIMITS.MIN_LAPS ||
        laps > RACE_LIMITS.MAX_LAPS
    ) {

        throw new Error(
            `Laps must be between ${RACE_LIMITS.MIN_LAPS} and ${RACE_LIMITS.MAX_LAPS}.`
        );
    }

    return laps;
}


// ==================================================
// RESULT HELPERS
// ==================================================

function showMessage(
    element,
    message,
    type = ""
) {

    if (
        !element ||
        typeof element.replaceChildren !== "function"
    ) {
        return;
    }

    element.replaceChildren();

    element.textContent = String(message ?? "");

    element.className = type
        ? `message ${type}`
        : "message";
}


function showCalculationError(element, error) {

    console.error(
        "Strategy calculation failed:",
        error
    );

    showMessage(
        element,
        error?.message || "Calculation failed.",
        "error-text"
    );
}


// ==================================================
// RESULT GRID
// ==================================================

function createResultCard(label, value) {

    const item = createElement("div");

    const small = createElement(
        "small",
        "",
        label
    );

    const heading = createElement(
        "h2",
        "",
        value
    );

    item.append(
        small,
        heading
    );

    return item;
}


function createResultGrid(items) {

    const grid = createElement(
        "div",
        "result-grid"
    );

    items.forEach(([label, value]) => {

        grid.appendChild(
            createResultCard(label, value)
        );

    });

    return grid;
}


// ==================================================
// FUEL INPUT VALIDATION
// ==================================================

function getFuelParameters() {

    const laps = parseLaps(
        getInputValue("fuelLaps")
    );

    const fuelPerLap = parseNumber(
        getInputValue("fuelPerLap"),
        "Fuel per lap"
    );

    const capacity = parseNumber(
        getInputValue("fuelCapacity"),
        "Tank capacity"
    );

    const reserve = parseNumber(
        getInputValue("fuelReserve"),
        "Reserve"
    );

    if (fuelPerLap <= 0) {
        throw new Error(
            "Fuel per lap must be positive."
        );
    }

    if (capacity <= 0) {
        throw new Error(
            "Tank capacity must be positive."
        );
    }

    if (
        reserve < 0 ||
        reserve > MAX_FUEL_RESERVE
    ) {

        throw new Error(
            "Reserve must be between 0 and 100%."
        );
    }

    return {
        laps,
        fuelPerLap,
        capacity,
        reserve
    };
}


// ==================================================
// FUEL RESPONSE VALIDATION
// ==================================================

function validateFuelResponse(data) {

    if (!data || typeof data !== "object") {
        throw new Error(
            "Invalid fuel response received."
        );
    }

    const totalFuel = Number(data.total_fuel);

    const remainingFuel = Number(data.remaining_fuel);

    const shortage = Number(data.shortage);

    if (
        !Number.isFinite(totalFuel) ||
        !Number.isFinite(remainingFuel) ||
        !Number.isFinite(shortage)
    ) {

        throw new Error(
            "Server returned invalid fuel calculations."
        );
    }

    if (
        totalFuel < 0 ||
        shortage < 0
    ) {
        throw new Error(
            "Fuel calculations cannot contain negative values."
        );
    }

    return {
        totalFuel,
        remainingFuel,
        shortage
    };
}


// ==================================================
// FUEL RESULT RENDERING
// ==================================================


function renderFuelResult(data, result) {

    if (
        !result ||
        typeof result.replaceChildren !== "function"
    ) {
        return;
    }

    const {
        totalFuel,
        remainingFuel,
        shortage
    } = validateFuelResponse(data);

    const displayedRemainingFuel = remainingFuel;

    const grid = createResultGrid([

        [
            "TOTAL FUEL REQUIRED",
            `${totalFuel.toFixed(2)} kg`
        ],

        [
            "REMAINING FUEL",
            `${displayedRemainingFuel.toFixed(2)} kg`
        ],

        [
            "FUEL SHORTAGE",
            `${shortage.toFixed(2)} kg`
        ]

    ]);

    const status = createElement(
        "p",
        data.sufficient === false
            ? "error-text"
            : "success-text",
        data.sufficient === false
            ? `FUEL SHORTAGE: ${shortage.toFixed(2)} kg — INSUFFICIENT`
            : "SUFFICIENT"
    );

    result.replaceChildren(
        grid,
        status
    );
}



// ==================================================
// FUEL STRATEGY
// ==================================================

export async function calculateFuelStrategy() {

    const result = getElement("fuelResult");

    if (!result) {

        console.warn(
            "Fuel result element not found."
        );

        return;
    }

    let parameters;

    try {

        parameters = getFuelParameters();

    } catch (error) {

        showCalculationError(result, error);

        return;
    }

    const controller = createRequestController("fuel");

    showMessage(
        result,
        "Calculating fuel requirements..."
    );

    try {

        const data = await api(
            "/api/fuel",
            {
                method: "POST",

                signal: controller.signal,

                timeout: REQUEST_TIMEOUT,

                body: JSON.stringify({

                    laps: parameters.laps,

                    fuel_per_lap: parameters.fuelPerLap,

                    capacity: parameters.capacity,

                    reserve: parameters.reserve

                })
            }
        );

        if (!isCurrentRequest("fuel", controller)) {
            return;
        }

        renderFuelResult(data, result);

    } catch (error) {

        if (!isCurrentRequest("fuel", controller)) {
            return;
        }

        if (isCancelled(error)) {
            return;
        }

        showCalculationError(result, error);

    } finally {

        finishRequest("fuel", controller);

    }
}


// ==================================================
// TIRE INPUT VALIDATION
// ==================================================

function getTireParameters() {

    const compound = getInputValue(
        "tireCompound"
    ).toLowerCase();

    const laps = parseLaps(
        getInputValue("tireLaps")
    );

    const wear = parseNumber(
        getInputValue("tireWear"),
        "Base tire wear"
    );

    const factor = parseNumber(
        getInputValue("trackFactor"),
        "Track factor"
    );

    const allowedCompounds = [
        "soft",
        "medium",
        "hard",
        "intermediate",
        "wet"
    ];

    if (!allowedCompounds.includes(compound)) {
        throw new Error(
            "Select a valid tire compound."
        );
    }

    if (
        wear < 0 ||
        wear > MAX_TIRE_WEAR
    ) {
        throw new Error(
            "Tire wear must be between 0 and 100."
        );
    }

    if (factor <= 0) {
        throw new Error(
            "Track factor must be positive."
        );
    }

    return {
        compound,
        laps,
        wear,
        factor
    };
}


// ==================================================
// TIRE RESPONSE VALIDATION
// ==================================================

function validateTireResponse(data) {

    if (
        !data ||
        typeof data !== "object" ||
        !Array.isArray(data.history)
    ) {

        throw new Error(
            "Invalid tire simulation response."
        );
    }

    const finalWear = Number(data.final_wear);

    const remainingLife = Number(data.remaining_life);

    if (
        !Number.isFinite(finalWear) ||
        !Number.isFinite(remainingLife)
    ) {

        throw new Error(
            "Invalid tire wear values received from server."
        );
    }

    if (
        finalWear < 0 ||
        finalWear > MAX_TIRE_WEAR ||
        remainingLife < 0 ||
        remainingLife > MAX_TIRE_WEAR
    ) {

        throw new Error(
            "Tire wear values are outside the valid range."
        );
    }

    data.history.forEach(step => {

        if (
            !step ||
            !Number.isFinite(Number(step.lap)) ||
            !Number.isFinite(Number(step.wear_percent))
        ) {

            throw new Error(
                "Invalid tire wear history."
            );
        }

        if (
            Number(step.wear_percent) < 0 ||
            Number(step.wear_percent) > MAX_TIRE_WEAR
        ) {

            throw new Error(
                "Tire history contains invalid wear percentages."
            );
        }

    });

    return {
        finalWear,
        remainingLife
    };
}


// ==================================================
// TIRE CHART RENDERING
// ==================================================

function renderTireChart(history, chart) {

    if (
        !chart ||
        typeof chart.replaceChildren !== "function"
    ) {
        return;
    }

    chart.replaceChildren();

    history.forEach(step => {

        const bar = createElement(
            "div",
            "tire-bar"
        );

        const value = Math.min(
            MAX_TIRE_WEAR,
            Math.max(
                0,
                Number(step.wear_percent)
            )
        );

        const barValue = createElement(
            "div",
            "tire-bar-value"
        );

        barValue.style.height = `${value}%`;

        barValue.title =
            `Lap ${step.lap}: ${value.toFixed(1)}%`;

        const label = createElement(
            "small",
            "",
            step.lap
        );

        bar.append(
            barValue,
            label
        );

        chart.appendChild(bar);

    });
}


// ==================================================
// TIRE RESULT RENDERING
// ==================================================

function renderTireResult(data, result, chart) {

    if (
        !result ||
        typeof result.replaceChildren !== "function"
    ) {
        return;
    }

    const {
        finalWear,
        remainingLife
    } = validateTireResponse(data);

    const compound = String(
        data.compound || ""
    ).toUpperCase();

    const grid = createResultGrid([

        [
            "COMPOUND",
            compound
        ],

        [
            "FINAL TIRE WEAR",
            `${finalWear.toFixed(1)}%`
        ],

        [
            "REMAINING LIFE",
            `${remainingLife.toFixed(1)}%`
        ]

    ]);

    result.replaceChildren(grid);

    if (chart) {

        renderTireChart(
            data.history,
            chart
        );

    }
}


// ==================================================
// TIRE STRATEGY
// ==================================================

export async function calculateTireStrategy() {

    const result = getElement("tireResult");

    const chart = getElement("tireChart");

    if (!result) {

        console.warn(
            "Tire result element not found."
        );

        return;
    }

    let parameters;

    try {

        parameters = getTireParameters();

    } catch (error) {

        showCalculationError(result, error);

        return;
    }

    const controller = createRequestController("tires");

    showMessage(
        result,
        "Simulating tire degradation..."
    );

    if (
        chart &&
        typeof chart.replaceChildren === "function"
    ) {
        chart.replaceChildren();
    }

    try {

        const data = await api(
            "/api/tires",
            {
                method: "POST",

                signal: controller.signal,

                timeout: REQUEST_TIMEOUT,

                body: JSON.stringify({

                    compound: parameters.compound,

                    laps: parameters.laps,

                    base_wear_per_lap: parameters.wear,

                    track_factor: parameters.factor,

                    max_wear: MAX_TIRE_WEAR

                })
            }
        );

        if (!isCurrentRequest("tires", controller)) {
            return;
        }

        renderTireResult(
            data,
            result,
            chart
        );

    } catch (error) {

        if (!isCurrentRequest("tires", controller)) {
            return;
        }

        if (isCancelled(error)) {
            return;
        }

        showCalculationError(result, error);

        if (
            chart &&
            typeof chart.replaceChildren === "function"
        ) {
            chart.replaceChildren();
        }

    } finally {

        finishRequest("tires", controller);

    }
}



// ==================================================
// LAST RACE HISTORY
// ==================================================

export async function loadLastRace() {

    const container = getElement("lastRaceResult");

    if (
        !container ||
        typeof container.replaceChildren !== "function"
    ) {
        console.warn(
            "Last race result element not found."
        );

        return;
    }

    const controller = createRequestController(
        "lastRace"
    );

    showMessage(
        container,
        "Loading previous race results..."
    );

    try {

        const data = await api(
            "/api/race",
            {
                method: "GET",

                signal: controller.signal,

                timeout: REQUEST_TIMEOUT
            }
        );

        if (!isCurrentRequest("lastRace", controller)) {
            return;
        }

        if (!data?.success) {
            throw new Error(
                data?.message || "Unable to load race history."
            );
        }

        const race = data.last_race;

        if (
            !race ||
            !Array.isArray(race.results) ||
            race.results.length === 0
        ) {

            showMessage(
                container,
                "No previous race results available."
            );

            return;
        }

        const heading = createElement(
            "h3",
            "",
            "LAST COMPLETED RACE"
        );

        const trackInfo = createElement(
            "p",
            "",
            `${race.track || "Unknown"} — ${race.country || "Unknown"}`
        );

        const table = createElement(
            "table",
            "race-results-table"
        );

        const thead = createElement("thead");

        const header = createElement("tr");

        [
            "Position",
            "Driver",
            "Lap Time"
        ].forEach(label => {

            header.appendChild(
                createElement("th", "", label)
            );

        });

        thead.appendChild(header);

        const tbody = createElement("tbody");

        race.results.forEach(driver => {

            const row = createElement("tr");

            row.append(
                createElement(
                    "td",
                    "",
                    `P${driver.position ?? "-"}`
                ),

                createElement(
                    "td",
                    "",
                    driver.driver ?? "Unknown"
                ),

                createElement(
                    "td",
                    "",
                    `${driver.time ?? "-"} s`
                )
            );

            tbody.appendChild(row);

        });

        table.append(
            thead,
            tbody
        );

        const notice = createElement(
            "p",
            "message",
            "Historical result. It may reflect an earlier team configuration."
        );

        container.replaceChildren(
            heading,
            trackInfo,
            table,
            notice
        );

    } catch (error) {

        if (!isCurrentRequest("lastRace", controller)) {
            return;
        }

        if (isCancelled(error)) {
            return;
        }

        console.error(
            "Failed to load last race:",
            error
        );

        showMessage(
            container,
            error?.message || "Unable to load race history.",
            "error-text"
        );

    } finally {

        finishRequest(
            "lastRace",
            controller
        );

    }
}


// ==================================================
// BOLIDE TIRE SYNCHRONIZATION
// ==================================================

export async function loadBolideTire() {

    const tireSelect = getElement("tireCompound");

    const info = getElement("activeTireInfo");

    if (
        !tireSelect ||
        !("value" in tireSelect)
    ) {

        console.warn(
            "Tire compound element not found."
        );

        return;
    }

    const controller = createRequestController(
        "bolideTire"
    );

    try {

        const data = await api(
            "/api/bolide",
            {
                method: "GET",

                signal: controller.signal,

                timeout: REQUEST_TIMEOUT
            }
        );

        if (!isCurrentRequest("bolideTire", controller)) {
            return;
        }

        if (
            !data?.success ||
            !data.configured ||
            typeof data.tires !== "string"
        ) {

            if (info) {
                info.textContent =
                    "No saved vehicle tire configuration.";
            }

            return;
        }

        const compound = data.tires
            .trim()
            .toLowerCase();

        const allowedCompounds = [
            "soft",
            "medium",
            "hard",
            "intermediate",
            "wet"
        ];

        if (!allowedCompounds.includes(compound)) {

            throw new Error(
                "Invalid tire compound received from vehicle configuration."
            );
        }

        tireSelect.value = compound;

        if (info) {

            info.textContent =
                `Synchronized with Car Setup: ${compound.toUpperCase()}`;

        }

    } catch (error) {

        if (!isCurrentRequest("bolideTire", controller)) {
            return;
        }

        if (isCancelled(error)) {
            return;
        }

        console.error(
            "Bolide tire synchronization failed:",
            error
        );

        if (info) {

            info.textContent =
                error?.message || "Tire synchronization failed.";

        }

    } finally {

        finishRequest(
            "bolideTire",
            controller
        );

    }
}


// ==================================================
// STRATEGY EVENT LISTENERS
// ==================================================

document.addEventListener(
    "DOMContentLoaded",
    () => {

        const syncButton = getElement(
            "syncBolideTire"
        );

        const refreshButton = getElement(
            "refreshLastRace"
        );

        if (
            syncButton &&
            typeof syncButton.addEventListener === "function"
        ) {

            syncButton.addEventListener(
                "click",
                loadBolideTire
            );

        }

        if (
            refreshButton &&
            typeof refreshButton.addEventListener === "function"
        ) {

            refreshButton.addEventListener(
                "click",
                loadLastRace
            );

        }

    }
);
