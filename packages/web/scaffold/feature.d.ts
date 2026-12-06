/** The files of a new feature, by file name (HIF-84). Throws on a name that is not kebab-case. */
export function featureFiles(name: string): Record<string, string>;
/** The entry to add to src/app/screens.tsx, formatted with the Prettier config at `where`. */
export function screenEntry(name: string, where?: string): Promise<string>;
/** Writes src/features/<name>/ under `src`; throws if it exists. Returns the folder. */
export function writeFeature(src: string, name: string): string;
