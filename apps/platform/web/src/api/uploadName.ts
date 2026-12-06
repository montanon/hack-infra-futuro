// An upload's name as the API accepts it (POST /api/cases/{id}/documents, HIF-142).

// The API refuses a name longer than this with 422 (`max_length=255`, counted in characters).
const MAX_NAME = 255;

/** The name cut to MAX_NAME characters, keeping its extension: a long file name still uploads. */
export function fitName(name: string): string {
  const chars = Array.from(name); // code points, as the API counts them; never splits an emoji
  if (chars.length <= MAX_NAME) return name;
  const dot = name.lastIndexOf(".");
  const extension = dot > 0 ? Array.from(name.slice(dot)) : [];
  if (extension.length >= MAX_NAME) return chars.slice(0, MAX_NAME).join("");
  return chars.slice(0, MAX_NAME - extension.length).join("") + extension.join("");
}
