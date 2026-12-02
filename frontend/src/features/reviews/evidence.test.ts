import { expect, it } from "vitest";
import { evidenceOffsets } from "./evidence";

it("converts browser UTF-16 indices to original code points", () => {
  expect(evidenceOffsets("ن😀م", 1, 3, 10)).toEqual({ start: 11, end: 12 });
  expect(evidenceOffsets("ن😀م", 3, 4, 10)).toEqual({ start: 12, end: 13 });
});

it("rejects boundaries that split a surrogate pair or are empty", () => {
  expect(() => evidenceOffsets("ن😀م", 2, 4, 0)).toThrow();
  expect(() => evidenceOffsets("متن", 1, 1, 0)).toThrow();
});
