/* static/js/weather.js */

/* static/js/weather.js */

import { api } from "./api.js";


// ==================================================
// WEATHER CONFIGURATION
// ==================================================

const WEATHER_TIMEOUT = 10000;


// ==================================================
// REQUEST MANAGEMENT
// ==================================================

let activeWeatherController = null;
let weatherRequestId = 0;


// ==================================================
// SAFE DOM HELPERS
// ==================================================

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


// ==================================================
// WEATHER ICONS
// ==================================================

const weatherIcons = {
    clear: "☀️",
    sunny: "☀️",
    clouds: "☁️",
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


// ==================================================
// WEATHER CONDITION HELPERS
// ==================================================

function getConditionText(conditions) {

    if (typeof conditions === "string") {
        return conditions;
    }

    if (
        conditions &&
        typeof conditions === "object"
    ) {

        return (
            conditions.description ||
            conditions.condition ||
            conditions.main ||
            "Unknown conditions"
        );
    }

    return "Unknown conditions";
}


function getWeatherIcon(conditionText) {

    const condition = String(
        conditionText
    ).toLowerCase().trim();

    if (weatherIcons[condition]) {
        return weatherIcons[condition];
    }

    if (condition.includes("thunder")) {
        return "⛈️";
    }

    if (condition.includes("storm")) {
        return "⛈️";
    }

    if (condition.includes("drizzle")) {
        return "🌦️";
    }

    if (condition.includes("rain")) {
        return "🌧️";
    }

    if (condition.includes("snow")) {
        return "❄️";
    }

    if (
        condition.includes("fog") ||
        condition.includes("mist")
    ) {
        return "🌫️";
    }

    if (condition.includes("wind")) {
        return "💨";
    }

    if (condition.includes("cloud")) {
        return "☁️";
    }

    if (
        condition.includes("sun") ||
        condition.includes("clear")
    ) {
        return "☀️";
    }

    return "🌤️";
}


// ==================================================
// WEATHER CARD
// ==================================================

function createWeatherCard(
    icon,
    label,
    value
) {

    const card = createElement(
        "div",
        "weather-card"
    );

    const iconElement = createElement(
        "span",
        "",
        icon
    );

    const small = createElement(
        "small",
        "",
        label
    );

    const heading = createElement(
        "h3",
        "",
        value
    );

    card.append(
        iconElement,
        small,
        heading
    );

    return card;
}


// ==================================================
// RETRY BUTTON
// ==================================================

function createRetryButton() {

    const button = createElement(
        "button",
        "primary",
        "↻ RETRY CONNECTION"
    );

    button.type = "button";

    button.id = "weatherRetry";

    button.addEventListener(
        "click",
        () => loadWeather()
    );

    return button;
}


// ==================================================
// WEATHER DASHBOARD HEADER
// ==================================================

function createWeatherHeader(
    icon,
    title,
    description,
    status
) {

    const main = createElement(
        "div",
        "weather-main"
    );

    const weatherIcon = createElement(
        "div",
        "weather-icon",
        icon
    );

    const heading = createElement(
        "h2",
        "",
        title
    );

    const paragraph = createElement(
        "p",
        "",
        description
    );

    const label = createElement(
        "span",
        "",
        status
    );

    main.append(
        weatherIcon,
        heading,
        paragraph,
        label
    );

    return main;
}


// ==================================================
// WEATHER GRID
// ==================================================

function createWeatherGrid(data) {

    const grid = createElement(
        "div",
        "weather-grid"
    );

    const cards = [

        [
            "🏁",
            "CIRCUIT",
            data.circuit ?? "--"
        ],

        [
            "🌍",
            "COUNTRY",
            data.country ?? "--"
        ],

        [
            "🌡️",
            "TEMPERATURE",
            `${data.temperature ?? "--"} °C`
        ],

        [
            "💧",
            "HUMIDITY",
            `${data.humidity ?? "--"} %`
        ],

        [
            "💨",
            "WIND SPEED",
            `${data.wind_speed ?? "--"} km/h`
        ],

        [
            "🌧️",
            "RAIN PROBABILITY",
            `${data.rain_probability ?? "--"} %`
        ]

    ];

    cards.forEach(([icon, label, value]) => {

        grid.appendChild(
            createWeatherCard(
                icon,
                label,
                value
            )
        );

    });

    return grid;
}


// ==================================================
// WEATHER ERROR DISPLAY
// ==================================================

function renderWeatherError(
    container,
    message
) {

    const dashboard = createElement(
        "div",
        "weather-dashboard"
    );

    const main = createWeatherHeader(
        "🌤️",
        "Weather Data Unavailable",
        message,
        "LIVE WEATHER OFFLINE"
    );

    const offline = createElement(
        "div",
        "weather-offline",
        "🔴 LIVE WEATHER OFFLINE"
    );

    dashboard.append(
        main,
        offline,
        createRetryButton()
    );

    container.replaceChildren(dashboard);
}


// ==================================================
// WEATHER SUCCESS DISPLAY
// ==================================================

function renderWeather(data, container) {

    const conditionText = getConditionText(
        data.conditions
    );

    const icon = getWeatherIcon(
        conditionText
    );

    const dashboard = createElement(
        "div",
        "weather-dashboard"
    );

    const main = createWeatherHeader(
        icon,
        `${data.temperature ?? "--"} °C`,
        conditionText,
        "LIVE TRACK WEATHER"
    );

    const grid = createWeatherGrid(data);

    dashboard.append(
        main,
        grid
    );

    container.replaceChildren(dashboard);
}


// ==================================================
// WEATHER LOADING DISPLAY
// ==================================================

function renderWeatherLoading(container) {

    const loading = createElement(
        "div",
        "weather-main",
        "Loading live weather data..."
    );

    container.replaceChildren(loading);
}


// ==================================================
// LOAD WEATHER
// ==================================================

export async function loadWeather() {

    const container = document.getElementById(
        "weatherData"
    );

    if (!container) {
        return;
    }

    // ----------------------------------------------
    // CANCEL PREVIOUS REQUEST
    // ----------------------------------------------

    if (activeWeatherController) {

        activeWeatherController.abort();

    }

    const controller = new AbortController();

    activeWeatherController = controller;

    const requestId = ++weatherRequestId;

    // ----------------------------------------------
    // LOADING STATE
    // ----------------------------------------------

    renderWeatherLoading(container);

    try {

        // ------------------------------------------
        // API REQUEST
        // ------------------------------------------

        const data = await api(
            "/api/weather",
            {
                signal: controller.signal,
                timeout: WEATHER_TIMEOUT
            }
        );

        // ------------------------------------------
        // IGNORE OUTDATED REQUESTS
        // ------------------------------------------

        if (
            requestId !== weatherRequestId ||
            controller.signal.aborted
        ) {
            return;
        }

        // ------------------------------------------
        // RESPONSE VALIDATION
        // ------------------------------------------

        if (
            !data ||
            typeof data !== "object"
        ) {

            throw new Error(
                "Invalid weather response."
            );
        }

        // ------------------------------------------
        // WEATHER UNAVAILABLE
        // ------------------------------------------

        if (data.available === false) {

            renderWeatherError(
                container,
                data.message ||
                "Live weather service is currently unavailable."
            );

            return;
        }

        // ------------------------------------------
        // WEATHER SUCCESS
        // ------------------------------------------

        renderWeather(
            data,
            container
        );

    } catch (error) {

        // ------------------------------------------
        // IGNORE OUTDATED REQUESTS
        // ------------------------------------------

        if (
            requestId !== weatherRequestId
        ) {
            return;
        }

        // ------------------------------------------
        // IGNORE CANCELLED REQUESTS
        // ------------------------------------------

        if (
            error.message === "Request was cancelled."
        ) {
            return;
        }

        // ------------------------------------------
        // DISPLAY ERROR
        // ------------------------------------------

        console.error(
            "Weather loading failed:",
            error
        );

        renderWeatherError(
            container,
            error.message ||
            "Unable to connect to weather service."
        );

    } finally {

        // ------------------------------------------
        // CLEANUP
        // ------------------------------------------

        if (
            requestId === weatherRequestId &&
            activeWeatherController === controller
        ) {

            activeWeatherController = null;

        }
    }
}
