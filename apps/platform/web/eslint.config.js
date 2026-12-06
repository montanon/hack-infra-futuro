// The shared preset (ADR-0021). Folder levels stay off until this app's files move into
// app/ and features/ (HIF-78, after the map lands).
import { webConfig } from "@hif/web/eslint";

export default webConfig({ root: import.meta.dirname, structure: false });
