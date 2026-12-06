/**
 * A colour token as `rgba(r, g, b, a)`, which MapLibre's paint can parse. The kit's colour tokens
 * are `light-dark(oklch(…), oklch(…))`: `getPropertyValue` returns that text unresolved, and
 * MapLibre parses neither function. A probe element resolves the token for the current theme;
 * one canvas pixel painted with it converts any colour space to sRGB bytes.
 */
export function tokenColour(token: string, doc: Document = document): string {
  const probe = doc.createElement("span");
  probe.style.color = `var(${token})`;
  doc.body.append(probe);
  const computed = getComputedStyle(probe).color;
  probe.remove();
  return toRgba(computed, doc);
}

function toRgba(colour: string, doc: Document): string {
  const canvas = doc.createElement("canvas");
  canvas.width = 1;
  canvas.height = 1;
  const pixel = canvas.getContext("2d", { willReadFrequently: true });
  if (pixel === null) throw new Error("No 2D canvas to resolve the map's colours.");
  pixel.fillStyle = colour;
  pixel.fillRect(0, 0, 1, 1);
  const [r = 0, g = 0, b = 0, a = 0] = pixel.getImageData(0, 0, 1, 1).data;
  return `rgba(${String(r)}, ${String(g)}, ${String(b)}, ${String(a / 255)})`;
}
