import { beforeEach, describe, expect, it, vi } from "vitest";

import { caseFrameLoaders, participaLabel, vecinoWorkspace } from "./data";
import { CASE, CLOSED, OPEN, UPCOMING, withWindows } from "./testFixtures";

const client = vi.hoisted(() => ({
  getCase: vi.fn(),
  getProject: vi.fn(),
  listCaseDocuments: vi.fn(),
  listCases: vi.fn(),
  isFollowingCase: vi.fn(),
  setFollowingCase: vi.fn(),
  newIdempotencyKey: vi.fn(),
}));
const participation = vi.hoisted(() => ({
  getCaseParticipation: vi.fn(),
  submitObservation: vi.fn(),
}));
vi.mock("@/api/client", () => client);
vi.mock("@/api/participation", () => participation);

beforeEach(() => {
  vi.resetAllMocks();
  client.getCase.mockResolvedValue(CASE);
});

describe("the vecino's workspace", () => {
  it("says «Participa hasta …» on a case with an open citizen participation", async () => {
    participation.getCaseParticipation.mockResolvedValue(withWindows([CLOSED, OPEN]));
    const { source, nextMove } = vecinoWorkspace();
    const detail = await source.getCase(5, "citizen");
    expect(client.getCase).toHaveBeenCalledWith(5, "citizen");
    expect(nextMove(detail)).toEqual({ label: "Participa hasta el 20 de diciembre" });
  });

  it("asks nothing of the neighbour without an open citizen participation", async () => {
    participation.getCaseParticipation.mockResolvedValue(
      withWindows([CLOSED, UPCOMING, { ...OPEN, kind: "pcpi" }])
    );
    const { source, nextMove } = vecinoWorkspace();
    expect(nextMove(await source.getCase(5, "citizen"))).toBeNull();
  });

  it("still lists the case when its participation fails", async () => {
    participation.getCaseParticipation.mockRejectedValue(new Error("caído"));
    const { source, nextMove } = vecinoWorkspace();
    const detail = await source.getCase(5, "citizen");
    expect(detail).toEqual(CASE);
    expect(nextMove(detail)).toBeNull();
  });

  it("says «Participa ahora» when the open window gives no closing day", () => {
    expect(participaLabel(null)).toBe("Participa ahora");
  });

  it("follows through the notifications' calls", async () => {
    client.isFollowingCase.mockResolvedValue(true);
    const { source } = vecinoWorkspace();
    expect(await source.isFollowing(5)).toBe(true);
    await source.setFollowing(5, false);
    expect(client.setFollowingCase).toHaveBeenCalledWith(5, false);
  });
});

describe("the case frame's loaders", () => {
  it("read the case as the citizen", async () => {
    await caseFrameLoaders.getCase(5);
    expect(client.getCase).toHaveBeenCalledWith(5, "citizen");
  });
});
