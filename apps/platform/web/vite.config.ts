import { webAppConfig } from "@hif/web/vite";

export default webAppConfig({
  root: import.meta.dirname,
  port: 5173,
  apiPort: 8000,
});
