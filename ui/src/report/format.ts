// Presentation only. Everything works on the exact decimal text; no binary floating point.

const GROUP = /\B(?=(\d{3})+(?!\d))/g;

/** "-1234567.50" -> "-1,234,567.50" with every digit preserved. */
export function groupDigits(decimal: string): string {
  const [whole, fraction] = decimal.split(".");
  const grouped = whole.replace(GROUP, ",");
  return fraction === undefined ? grouped : `${grouped}.${fraction}`;
}

/** A fraction as a percentage rounded half-even for display: "0.2251572286" -> "22.52%". */
export function percent(fraction: string, places = 2): string {
  const negative = fraction.startsWith("-");
  const [whole, decimals = ""] = fraction.replace("-", "").split(".");
  const shift = 2 + places; // x100, then keep `places` decimals
  const kept = BigInt(whole + decimals.padEnd(shift, "0").slice(0, shift));
  const rest = decimals.slice(shift).replace(/0+$/, "");
  const half = "5";
  const up = rest > half || (rest === half && kept % 2n === 1n);
  const digits = String(up ? kept + 1n : kept).padStart(places + 1, "0");
  const integer = digits.slice(0, digits.length - places);
  const tail = places ? `.${digits.slice(-places)}` : "";
  return `${negative ? "-" : ""}${groupDigits(integer)}${tail}%`;
}

/** UTC timestamps in a readable form. Other offsets are shown exactly as written. */
export function readableTime(timestamp: string): string {
  const utc = /^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2}:\d{2})(\.\d+)?(Z|\+00:00)$/.exec(timestamp);
  return utc ? `${utc[1]} ${utc[2]} UTC` : timestamp;
}

/** Only credential-free HTTPS links to sec.gov are clickable. Everything else stays plain text. */
export function secLink(url: string): string | null {
  let parsed: URL;
  try {
    parsed = new URL(url);
  } catch {
    return null;
  }
  const secHost = parsed.hostname === "sec.gov" || parsed.hostname.endsWith(".sec.gov");
  const plain = !parsed.username && !parsed.password && !parsed.port;
  return parsed.protocol === "https:" && secHost && plain ? parsed.href : null;
}
