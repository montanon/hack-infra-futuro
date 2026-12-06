import { describe, expect, it } from "vitest";

import type { CognitoConfig } from "@/api/cognito";
import type { Session } from "@/features/auth";

import { signInStatus } from "./signInStatus";

const config: CognitoConfig = {
  mode: "cognito",
  domain: "d",
  client_id: "c",
  region: "r",
  user_pool_id: "p",
};
const signedIn: Session = { kind: "signedIn", config, email: "persona@example.org" };

describe("signInStatus", () => {
  it("is signed in once a role is known, with the email to greet them by", () => {
    expect(signInStatus(signedIn, { status: "known", groups: ["vecino"] }, "vecino")).toEqual({
      kind: "signedIn",
      email: "persona@example.org",
    });
  });

  it("greets a demo role by the dev user's email", () => {
    const dev: Session = { kind: "dev", email: "dev@example.org" };
    expect(signInStatus(dev, { status: "known", groups: [] }, "titular")).toEqual({
      kind: "signedIn",
      email: "dev@example.org",
    });
  });

  it("tells signed-out, failed and disabled apart", () => {
    const out = { status: "signedOut" } as const;
    expect(signInStatus({ kind: "signedOut", config }, out, null)).toEqual({
      kind: "signedOut",
    });
    expect(signInStatus({ kind: "signInFailed", config, message: "m" }, out, null)).toEqual({
      kind: "failed",
      message: "m",
    });
    expect(signInStatus({ kind: "disabled" }, out, null)).toEqual({ kind: "disabled" });
  });

  it("is no role for a signed-in user in no role group, loading until /api/me answers", () => {
    expect(signInStatus(signedIn, { status: "known", groups: [] }, null)).toEqual({
      kind: "noRole",
    });
    expect(signInStatus(signedIn, { status: "loading" }, null)).toEqual({
      kind: "loading",
    });
    expect(signInStatus(signedIn, { status: "failed" }, null)).toEqual({
      kind: "unavailable",
    });
  });

  it("asks the dev user to pick a role instead of saying the account has none", () => {
    const dev: Session = { kind: "dev", email: "dev@example.org" };
    expect(signInStatus(dev, { status: "known", groups: [] }, null)).toEqual({
      kind: "pickRole",
    });
  });
});
