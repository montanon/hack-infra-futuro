// Vitest setup both apps load (`setupFiles: ["@hif/web/test-setup"]`).
import "@testing-library/jest-dom/vitest";

import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

// Without vitest globals, Testing Library cannot register its own cleanup: unmount here so
// one test's DOM never leaks into the next.
afterEach(cleanup);
