// import-x/no-cycle: a → b → a.
import { b } from "./b";

export const a = () => b;
