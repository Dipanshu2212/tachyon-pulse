import exec from "k6/execution";
import http from "k6/http";

const baseUrl = __ENV.PULSE_BASE_URL || "http://127.0.0.1:8000";
const probePath = __ENV.PULSE_PROBE || "/block";

export const options = {
  discardResponseBodies: true,
  summaryTrendStats: ["med", "p(95)", "p(99)"],
  scenarios: {
    steady: {
      executor: "constant-arrival-rate",
      rate: 40,
      timeUnit: "1s",
      duration: __ENV.PULSE_DURATION || "60s",
      preAllocatedVUs: 20,
      gracefulStop: "3s",
    },
  },
  thresholds: {
    dropped_iterations: ["count==0"],
    http_req_failed: ["rate==0"],
  },
};

export default function () {
  const path = exec.scenario.iterationInTest % 20 === 0 ? probePath : "/health";
  http.get(`${baseUrl}${path}`, { timeout: "2s", tags: { route: path } });
}
