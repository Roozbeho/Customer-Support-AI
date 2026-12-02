import {
  CheckCircleOutlined,
  ClockCircleOutlined,
  CloseCircleOutlined,
  ExclamationCircleOutlined,
} from "@ant-design/icons";
import { Tag } from "antd";
import { statusLabel } from "../i18n/display";

export function Status({ state }: { state: string }) {
  const key = state.toUpperCase();
  if (["FAILED", "REJECTED"].includes(key))
    return (
      <Tag
        icon={<CloseCircleOutlined aria-hidden="true" />}
        className="support-status error-status"
      >
        {statusLabel(state)}
      </Tag>
    );
  if (
    [
      "SUCCEEDED",
      "COMPLETED",
      "RESOLVED",
      "APPROVED",
      "CORRECTED",
      "CLOSED",
    ].includes(key)
  )
    return (
      <Tag
        icon={<CheckCircleOutlined aria-hidden="true" />}
        className="support-status success-status"
      >
        {statusLabel(state)}
      </Tag>
    );
  if (["NEEDS_REVIEW", "WAITING_FOR_CUSTOMER"].includes(key))
    return (
      <Tag
        icon={<ExclamationCircleOutlined aria-hidden="true" />}
        className="support-status warning-status"
      >
        {statusLabel(state)}
      </Tag>
    );
  return (
    <Tag
      icon={<ClockCircleOutlined aria-hidden="true" />}
      className="support-status progress-status"
    >
      {statusLabel(state)}
    </Tag>
  );
}
