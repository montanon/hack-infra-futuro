import "@hif/web/styles.css";

import { restoreTheme } from "@hif/web/ui";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "@hif/web/styles.css";

import { App } from "./app/App";

// Before the first render, so a remembered theme never flashes the other one.
restoreTheme();

const root = document.getElementById("root");
if (!root) throw new Error("#root is missing from index.html");

createRoot(root).render(
  <StrictMode>
    <App />
  </StrictMode>
);
