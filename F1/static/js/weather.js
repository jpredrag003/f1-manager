/* static/js/weather.js */


import { api, escapeHTML } from "./api.js";

export async function loadWeather() {
    const container = document.getElementById("weatherData");

    if (!container) return;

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
                        🔴 LIVE WEATHER OFFLINE
                    </div>

                    <button class="primary" id="weatherRetry">
                        ↻ RETRY CONNECTION
                    </button>
                </div>
            `;

            document.getElementById("weatherRetry")
                ?.addEventListener("click", loadWeather);

            return;
        }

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
                <button class="primary" id="weatherRetry">
                    ↻ RETRY
                </button>
            </div>
        `;

        document.getElementById("weatherRetry")
            ?.addEventListener("click", loadWeather);
    }
}
