// The shared preset (ADR-0020). Folder levels stay off until this app's files move into
// app/ and features/ (the follow-up to HIF-72, after the map lands).
import { webConfig } from "@hif/web/eslint";

export default webConfig({ root: import.meta.dirname, structure: false });
