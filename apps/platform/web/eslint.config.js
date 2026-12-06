// The shared preset (ADR-0021). New code in app/ and features/ is checked by the folder levels;
// the map's older folders are tolerated, unchecked, until HIF-78 moves them into features/.
import { webConfig } from "@hif/web/eslint";

export default webConfig({
  root: import.meta.dirname,
  legacy: ["components", "map", "test"],
});
