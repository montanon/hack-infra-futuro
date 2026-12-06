import { describe, expect, it } from "vitest";

import { AWAITING } from "./fixtures";
import { titularNextMove } from "./nextMove";

type Move = (typeof AWAITING.enabled)[number];
const move = (event: Move["event"], missing: string[] = []): Move => ({
  event,
  to_state: "admitted",
  legal_source: "RSEIA art. 1",
  missing_guards: missing,
  inferred: false,
});

describe("the titular's «Te toca»", () => {
  it("says «Presentar la Adenda» when the kernel enables it", () => {
    expect(titularNextMove(AWAITING)).toEqual({ label: "Presentar la Adenda" });
  });

  it("puts the Adenda before other ordinary moves, whatever the API's order", () => {
    const c = { ...AWAITING, enabled: [move("publish_extract"), move("file_adenda")] };
    expect(titularNextMove(c)).toEqual({ label: "Presentar la Adenda" });
  });

  it("never counts withdrawing, an appeal or a move still waiting on something", () => {
    const c = {
      ...AWAITING,
      enabled: [move("withdraw"), move("file_reposicion"), move("publish_extract", ["is_eia"])],
    };
    expect(titularNextMove(c)).toBeNull();
  });
});
