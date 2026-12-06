// The feature's only entry: app/ imports it from here (ADR-0021).
export { AuthControl, SignedIn } from "./AuthControl";
export { type Groups, type Session, signIn, useGroups, useSession } from "./data";
