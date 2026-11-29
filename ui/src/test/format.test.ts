import { describe, expect, it } from "vitest";
import { groupDigits, percent, readableTime, secLink } from "../report/format";

describe("display formatting", () => {
  it("groups digits without losing precision", () => {
    expect(groupDigits("133749000000")).toBe("133,749,000,000");
    expect(groupDigits("-25")).toBe("-25");
    expect(groupDigits("-1234567.890")).toBe("-1,234,567.890");
    expect(groupDigits("9007199254740993")).toBe("9,007,199,254,740,993");
  });

  it.each([
    ["0.2251572286", "22.52%"],
    ["-0.0004875905", "-0.05%"],
    ["0.1111111111", "11.11%"],
    ["0.1234500000", "12.34%"], // half-even: down to even
    ["0.1235500000", "12.36%"], // half-even: up to even
    ["0.1234500001", "12.35%"],
    ["0.9999999999", "100.00%"],
    ["0.0000000000", "0.00%"],
    ["-1.0000000000", "-100.00%"],
    ["12.345678", "1,234.57%"],
    ["2", "200.00%"],
  ])("shows %s as %s", (fraction, shown) => {
    expect(percent(fraction)).toBe(shown);
  });

  it("shortens only UTC timestamps", () => {
    expect(readableTime("2026-11-29T04:16:10.462588+00:00")).toBe("2026-11-29 04:16:10 UTC");
    expect(readableTime("2026-11-29T04:30:00-05:00")).toBe("2026-11-29T04:30:00-05:00");
  });
});

describe("external links", () => {
  it("allows HTTPS sec.gov addresses", () => {
    const url = "https://data.sec.gov/submissions/CIK0000789019.json";
    expect(secLink(url)).toBe(url);
    expect(secLink("https://www.sec.gov/")).toBe("https://www.sec.gov/");
  });

  it.each([
    "javascript:alert(1)",
    "data:text/html,<script>alert(1)</script>",
    "http://data.sec.gov/x",
    "https://data.sec.gov.example.com/x",
    "https://notsec.gov/x",
    "https://user@data.sec.gov/x",
    "https://data.sec.gov:8443/x",
    "fixture://sec_fixture/companyfacts.json",
    "//data.sec.gov/x",
    "not a url",
  ])("does not link %s", (url) => {
    expect(secLink(url)).toBeNull();
  });
});
