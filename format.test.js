import { describe, expect, it } from "vitest";
import { errorMessage, label } from "./format.js";

describe("format helpers", () => {
  it("turns keys into labels", () => expect(label("key_results")).toBe("Key results"));
  it("shows the server's message", () =>
    expect(errorMessage({ response: { status: 409, data: { detail: "Already uploaded." } } })).toBe("Already uploaded."));
  it("explains validation errors", () =>
    expect(
      errorMessage({ response: { status: 422, data: { detail: [{ loc: ["body", "password"], msg: "too short" }] } } }),
    ).toBe("Password: too short"));
  it("explains a stopped backend", () => expect(errorMessage({})).toMatch(/backend is running/));
});
