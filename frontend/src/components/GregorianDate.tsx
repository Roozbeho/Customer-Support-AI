import { Input } from "antd";
import type { InputProps } from "antd";
import type { Rule } from "antd/es/form";
import { nextDay } from "../i18n/display";

export function validCalendarDate(value: string) {
  try {
    nextDay(value, 0);
    return true;
  } catch {
    return false;
  }
}

export const dateRule: Rule = {
  async validator(_, value: unknown) {
    if (value && (typeof value !== "string" || !validCalendarDate(value))) {
      throw new Error("تاریخ میلادی را به شکل YYYY-MM-DD وارد کنید.");
    }
  },
};

export function GregorianDate(props: InputProps) {
  return (
    <Input
      {...props}
      type="text"
      inputMode="numeric"
      placeholder="YYYY-MM-DD"
      maxLength={10}
      dir="ltr"
    />
  );
}
