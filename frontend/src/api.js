import axios from "axios";

// Keep requests relative during local development so the same frontend URL works
// from desktop Chrome and from a phone on the same Wi-Fi through Vite's proxy.
const configuredBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim();

export const api = axios.create({
  baseURL: configuredBaseUrl || "",
  timeout: 10000,
});
