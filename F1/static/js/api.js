
/* static/js/api.js */

// ==================================================
// API CONFIGURATION
// ==================================================

const DEFAULT_TIMEOUT = 10000;

const DEFAULT_HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json"
};


// ==================================================
// API REQUEST
// ==================================================

export async function api(url, options = {}) {

    if (
        typeof url !== "string" ||
        !url.trim()
    ) {
        throw new TypeError(
            "A valid API URL is required."
        );
    }

    const {
        timeout = DEFAULT_TIMEOUT,
        signal,
        ...fetchOptions
    } = options;

    if (
        !Number.isFinite(timeout) ||
        timeout <= 0
    ) {
        throw new TypeError(
            "Timeout must be a positive number."
        );
    }


    // ==================================================
    // REQUEST CONTROLLER
    // ==================================================

    const controller = new AbortController();

    let timedOut = false;

    let timeoutId = null;


    // ==================================================
    // EXTERNAL ABORT SUPPORT
    // ==================================================

    const abortHandler = () => {

        controller.abort();

    };

    if (signal?.aborted) {

        controller.abort();

    } else if (signal) {

        signal.addEventListener(
            "abort",
            abortHandler,
            { once: true }
        );

    }


    // ==================================================
    // TIMEOUT MANAGEMENT
    // ==================================================

    if (!controller.signal.aborted) {

        timeoutId = setTimeout(() => {

            timedOut = true;

            controller.abort();

        }, timeout);

    }


    // ==================================================
    // REQUEST HEADERS
    // ==================================================

    const headers = new Headers(
        DEFAULT_HEADERS
    );

    if (fetchOptions.headers) {

        const customHeaders = new Headers(
            fetchOptions.headers
        );

        customHeaders.forEach(
            (value, key) => {

                headers.set(
                    key,
                    value
                );

            }
        );

    }


    // ==================================================
    // FETCH REQUEST
    // ==================================================

    try {

        if (controller.signal.aborted) {

            throw new DOMException(
                "Request aborted.",
                "AbortError"
            );

        }

        const response = await fetch(
            url,
            {

                ...fetchOptions,

                headers,

                signal: controller.signal

            }
        );


        // ==================================================
        // RESPONSE CONTENT TYPE
        // ==================================================

        const contentType =
            response.headers.get("content-type") || "";

        if (
            !contentType
                .toLowerCase()
                .includes("application/json")
        ) {

            throw new Error(
                "Server returned an invalid response format."
            );

        }


        // ==================================================
        // JSON RESPONSE
        // ==================================================

        let data;

        try {

            data = await response.json();

        } catch {

            const error = new Error(
                "Invalid server response."
            );

            error.status_code = response.status;

            throw error;

        }


        // ==================================================
        // RESPONSE STRUCTURE VALIDATION
        // ==================================================

        if (
            data === null ||
            typeof data !== "object" ||
            Array.isArray(data)
        ) {

            throw new Error(
                "Invalid server response structure."
            );

        }


        // ==================================================
        // HTTP AND API ERROR HANDLING
        // ==================================================

        if (
            !response.ok ||
            data.success === false
        ) {

            const error = new Error(
                data.message || "Request failed."
            );

            error.status_code =
                data.status_code ?? response.status;

            throw error;

        }


        // ==================================================
        // SUCCESS RESPONSE
        // ==================================================

        return data;



    } catch (error) {

        // ==================================================
        // TIMEOUT ERROR HANDLING
        // ==================================================

        if (timedOut) {

            const timeoutError = new Error(
                `Request timed out after ${timeout} ms.`
            );

            timeoutError.name = "TimeoutError";
            timeoutError.code = "ETIMEDOUT";

            throw timeoutError;

        }


        // ==================================================
        // ABORT ERROR HANDLING
        // ==================================================

        if (
            error?.name === "AbortError" ||
            controller.signal.aborted
        ) {

            const abortError = new DOMException(
                "Request was aborted.",
                "AbortError"
            );

            throw abortError;

        }


        // ==================================================
        // GENERAL ERROR HANDLING
        // ==================================================

        throw error;

    } finally {

        // ==================================================
        // TIMEOUT CLEANUP
        // ==================================================

        if (timeoutId !== null) {

            clearTimeout(timeoutId);

        }


        // ==================================================
        // EVENT LISTENER CLEANUP
        // ==================================================

        signal?.removeEventListener(
            "abort",
            abortHandler
        );

    }
}



