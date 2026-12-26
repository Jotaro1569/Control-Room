// The room light. Runs before the page draws, so it never flashes the wrong one.
const LIGHTS = ["dim", "soft", "day"];
document.documentElement.dataset.light = LIGHTS.includes(localStorage.getItem("light")) ? localStorage.getItem("light") : "soft";
