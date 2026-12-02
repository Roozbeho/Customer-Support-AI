import { Alert, Button, Form, Input, Modal } from "antd";
import { useRef, useState } from "react";
import type { ReactNode } from "react";
import { ApiFailure, describeFailure } from "../api/client";

type Props = {
  title: string;
  fields?: ReactNode;
  ready?: boolean;
  confirm: (reason: string, key: string) => Promise<void>;
  onClose: () => void;
  onConflict: () => Promise<unknown>;
};

export function CommandDialog({
  title,
  fields,
  ready = true,
  confirm,
  onClose,
  onConflict,
}: Props) {
  const [form] = Form.useForm<{ reason: string }>();
  const [busy, setBusy] = useState(false);
  const sending = useRef(false);
  const [error, setError] = useState<string>();
  const [uncertain, setUncertain] = useState(false);
  const [conflict, setConflict] = useState(false);
  const [attempt] = useState(() => crypto.randomUUID());

  async function submit({ reason }: { reason: string }) {
    if (sending.current || uncertain || conflict || !ready) return;
    sending.current = true;
    setBusy(true);
    setError(undefined);
    try {
      await confirm(reason.trim(), attempt);
      onClose();
    } catch (failure) {
      setError(describeFailure(failure));
      if (failure instanceof ApiFailure && failure.status === 409) {
        setConflict(true);
        await onConflict().catch(() => undefined);
      } else if (!(failure instanceof ApiFailure) || failure.status >= 500) {
        setUncertain(true);
        await onConflict().catch(() => undefined);
      }
    } finally {
      sending.current = false;
      setBusy(false);
    }
  }

  return (
    <Modal
      title={title}
      open
      onCancel={onClose}
      closable={!busy}
      mask={{ closable: !busy }}
      keyboard={!busy}
      footer={[
        <Button key="close" disabled={busy} onClick={onClose}>
          {conflict || uncertain ? "بازگشت به وضعیت فعلی" : "انصراف"}
        </Button>,
        <Button
          key="submit"
          disabled={conflict || uncertain || !ready}
          loading={busy}
          type="primary"
          onClick={() => form.submit()}
        >
          تأیید و ثبت
        </Button>,
      ]}
    >
      {error && (
        <Alert
          showIcon
          type="error"
          title={error}
          description={
            uncertain
              ? "پاسخ قطعی دریافت نشد. وضعیت تازهٔ رکورد را بررسی کنید."
              : undefined
          }
        />
      )}
      <Form
        form={form}
        layout="vertical"
        disabled={busy || conflict || uncertain}
        onFinish={(fields) => void submit(fields)}
      >
        {fields}
        <Form.Item
          name="reason"
          label="دلیل"
          rules={[
            {
              required: true,
              whitespace: true,
              message: "دلیل این اقدام را بنویسید",
            },
          ]}
        >
          <Input.TextArea maxLength={512} rows={3} showCount />
        </Form.Item>
      </Form>
    </Modal>
  );
}
