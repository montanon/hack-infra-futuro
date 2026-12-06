import { webAppConfig } from "@hif/web/vite";

export default webAppConfig({ root: import.meta.dirname, port: 5174, apiPort: 8001 });
