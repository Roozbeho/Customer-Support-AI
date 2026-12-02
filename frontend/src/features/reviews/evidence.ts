export function evidenceOffsets(
  text: string,
  startUtf16: number,
  endUtf16: number,
  baseOffset: number,
) {
  function boundary(offset: number) {
    if (!Number.isInteger(offset) || offset < 0 || offset > text.length)
      throw new RangeError("Invalid text coordinates");
    const char = text.charCodeAt(offset);
    if (char >= 0xdc00 && char <= 0xdfff)
      throw new RangeError("Selection splits a Unicode character");
    return baseOffset + Array.from(text.slice(0, offset)).length;
  }
  const start = boundary(startUtf16);
  const end = boundary(endUtf16);
  if (end <= start) throw new RangeError("Select nonempty evidence");
  return { start, end };
}
