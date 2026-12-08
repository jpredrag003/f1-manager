/* static/js/strategy.js */


import { api, escapeHTML } from "./api.js";

export async function calculateFuelStrategy() {
    const result = document.getElementById("fuelResult");

    const laps = Number(document.getElementById("fuelLaps").value);
    const fuelPerLap = Number(document.getElementById("fuelPerLap").value);
    const capacity = Number(document.getElementById("fuelCapacity").value);
    const reserve = Number(document.getElementById("fuelReserve").value);

    if (
        !Number.isInteger(laps) || laps <= 0 ||
        !Number.isFinite(fuelPerLap) || fuelPerLap <= 0 ||
        !Number.isFinite(capacity) || capacity <= 0 ||
        !Number.isFinite(reserve) || reserve < 0 || reserve > 100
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


export async function calculateTireStrategy() {
    const result = document.getElementById("tireResult");
    const chart = document.getElementById("tireChart");

    const compound = document.getElementById("tireCompound").value;
    const laps = Number(document.getElementById("tireLaps").value);
    const wear = Number(document.getElementById("tireWear").value);
    const factor = Number(document.getElementById("trackFactor").value);

    if (
        !Number.isInteger(laps) || laps <= 0 ||
        !Number.isFinite(wear) || wear <= 0 ||
        !Number.isFinite(factor) || factor <= 0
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

        result.innerHTML = `
            <div class="result-grid">
                <div>
                    <small>COMPOUND</small>
                    <h2>${escapeHTML(data.compound.toUpperCase())}</h2>
                </div>

                <div>
                    <small>FINAL TIRE WEAR</small>
                    <h2>${escapeHTML(Number(data.final_wear).toFixed(1))}%</h2>
                </div>

                <div>
                    <small>REMAINING LIFE</small>
                    <h2>${escapeHTML(Number(data.remaining_life).toFixed(1))}%</h2>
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
