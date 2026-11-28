import { DEFAULT_BACKEND, settings } from "./lib/api.js";

const form = document.getElementById("opts");
const saved = document.getElementById("saved");

const { backend, place } = await settings();
form.elements.backend.value = backend;
form.elements.place.value = place;

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  saved.textContent = "";
  let url;
  try {
    url = new URL(form.elements.backend.value.trim() || DEFAULT_BACKEND);
  } catch {
    saved.textContent = "That is not a valid address.";
    return;
  }
  const local = ["localhost", "127.0.0.1"].includes(url.hostname);
  if (!local && url.protocol !== "https:") {
    saved.textContent = "Use https for any address other than localhost.";
    return;
  }
  if (!local) {
    // Ask for access to this one host only (optional_host_permissions), on the user's click.
    const ok = await chrome.permissions.request({ origins: [`${url.origin}/*`] });
    if (!ok) {
      saved.textContent = "Permission was not given, so the address was not saved.";
      return;
    }
  }
  await chrome.storage.local.set({ backend: url.origin, place: form.elements.place.value.trim(), cached: null });
  saved.textContent = "Saved.";
});
