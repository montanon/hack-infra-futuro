import { describe, expect, it } from "vitest";

import { parseRole, ROLE_ACTOR, roleFromGroups } from "./roles";
import { type Screen, visibleScreens } from "./screens";

const view = () => null;
const SCREENS: Screen[] = [
  { id: "mapa", label: "Mapa", view },
  { id: "vecino", label: "Vecino", view, roles: ["vecino"] },
  { id: "revision", label: "Revisión", view, roles: ["evaluador", "titular"] },
];

describe("roles from Cognito groups", () => {
  it("reads the role a group names, ignoring case and other groups", () => {
    expect(roleFromGroups(["operators", "Vecino"])).toBe("vecino");
    expect(roleFromGroups(["titular"])).toBe("titular");
  });

  it("gives no role for no groups or groups that name none", () => {
    expect(roleFromGroups([])).toBeNull();
    expect(roleFromGroups(["dev", "operators"])).toBeNull();
  });

  it("picks the evaluador first when a user is in several role groups", () => {
    expect(roleFromGroups(["vecino", "evaluador", "titular"])).toBe("evaluador");
  });

  it("maps each role to the kernel actor it acts as", () => {
    expect(ROLE_ACTOR).toEqual({ vecino: "citizen", evaluador: "sea", titular: "titular" });
  });

  it("parses only known role names", () => {
    expect(parseRole(" Titular ")).toBe("titular");
    expect(parseRole("admin")).toBeNull();
    expect(parseRole(null)).toBeNull();
  });
});

describe("visibleScreens", () => {
  it("shows a signed-out user only the screens with no roles", () => {
    expect(visibleScreens(SCREENS, null).map((s) => s.id)).toEqual(["mapa"]);
  });

  it("adds the screens a role is listed on, in order", () => {
    expect(visibleScreens(SCREENS, "vecino").map((s) => s.id)).toEqual(["mapa", "vecino"]);
    expect(visibleScreens(SCREENS, "titular").map((s) => s.id)).toEqual(["mapa", "revision"]);
  });
});
