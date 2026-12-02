import { useSelector } from "../../api/selector";
import { SelectorPages } from "../../components/SelectorPages";
import { UploadOutlined } from "@ant-design/icons";
import {
  Alert,
  Button,
  Card,
  Form,
  Input,
  Popconfirm,
  Progress,
  Select,
  Space,
} from "antd";
import { useEffect, useEffectEvent, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  ApiFailure,
  describeFailure,
  registrationAbandonmentPath,
  registrationStatusPath,
} from "../../api/client";
import type {
  RegistrationAbandonmentResponse,
  RegistrationStatusResponse,
} from "../../api/client";
import type { components } from "../../api/generated";
import { endpoint } from "../../api/queries";
import { useAccess, useSession } from "../../auth/SessionContext";
import {
  GregorianDate,
  dateRule,
  validCalendarDate,
} from "../../components/GregorianDate";
import { PageHeader } from "../../components/Page";
import {
  digits,
  defaultDateRange,
  formatDay,
  tehranInstant,
} from "../../i18n/display";
import {
  ambiguousUpload,
  clearOperation,
  claimOperation,
  fileIssue,
  readOperation,
  registration,
  registrationStatus,
  waitForRegistrationRetry,
} from "./uploadOperation";

type Fields = { date: string; time: string; customer_id?: string };
type Registration = components["schemas"]["Registration"];
const manualSource = "7d295cdf-9df7-48ad-b032-827f503e7138";

export default function Upload() {
  const { access } = useAccess();
  const session = useSession();
  const customer = useSelector<components["schemas"]["Customer"]>(
    endpoint("/api/v1/customers", { source_id: manualSource }),
  );
  const [form] = Form.useForm<Fields>();
  const pickedDate = Form.useWatch("date", form);
  const [pending, setPending] = useState(() => readOperation(access.id));
  const [receipt, setReceipt] = useState<Registration>();
  const [file, setFile] = useState<{ audio: File; url: string }>();
  const [fileError, setFileError] = useState<string>();
  const [message, setMessage] = useState<string>();
  const [mode, setMode] = useState<
    "unchecked" | "absent" | "active" | "retryable"
  >("unchecked");
  const [busy, setBusy] = useState<"upload" | "check" | "abandon">();
  const [sent, setSent] = useState({ done: 0, total: 0 });
  const control = useRef<AbortController | null>(null);
  const cooldown = useRef<{ key: string; until: number }>(undefined);
  const currentPreview = useRef<string | undefined>(undefined);
  useEffect(
    () => () => {
      control.current?.abort();
      if (currentPreview.current) URL.revokeObjectURL(currentPreview.current);
    },
    [],
  );

  function pick(candidate?: File) {
    if (currentPreview.current) URL.revokeObjectURL(currentPreview.current);
    const error = candidate ? fileIssue(candidate) : undefined;
    const selected =
      candidate && !error
        ? { audio: candidate, url: URL.createObjectURL(candidate) }
        : undefined;
    currentPreview.current = selected?.url;
    setFileError(error);
    setFile(selected);
  }

  function accepted(key: string, value: Registration) {
    cooldown.current = undefined;
    clearOperation(access.id, key);
    setPending(undefined);
    setReceipt(value);
  }

  function abandoned(key: string) {
    cooldown.current = undefined;
    clearOperation(access.id, key);
    setPending(undefined);
    setMode("unchecked");
  }

  async function reconcile(key: string, initialDelay = 0) {
    setMode("unchecked");
    setBusy("check");
    setMessage(undefined);
    const check = new AbortController();
    control.current = check;
    function defer(seconds: number) {
      cooldown.current = { key, until: Date.now() + seconds * 1000 };
    }
    if (initialDelay > 0) defer(initialDelay);
    try {
      for (let attempt = 0; attempt < 3; attempt += 1) {
        if (cooldown.current?.key === key) {
          const remaining = (cooldown.current.until - Date.now()) / 1000;
          await waitForRegistrationRetry(remaining, check.signal);
          cooldown.current = undefined;
        }
        check.signal.throwIfAborted();
        try {
          const result = registrationStatus.parse(
            await session.api<RegistrationStatusResponse>(
              registrationStatusPath({
                client_reference: `ui-${key}`,
              }),
              { signal: check.signal },
            ),
          );
          check.signal.throwIfAborted();
          if (result.status === "accepted") {
            accepted(key, result.registration);
            return;
          }
          if (result.status === "retryable") {
            setMode("retryable");
            return;
          }
          if (result.status === "abandoned") {
            abandoned(key);
            return;
          }
          defer(result.retry_after_seconds ?? 2);
          setMode("active");
        } catch (error) {
          if (
            !(error instanceof ApiFailure) ||
            ![404, 429, 503].includes(error.status)
          )
            throw error;
          if (error.status === 404 && attempt === 2 && !error.retryAfter) {
            setMode("absent");
          } else {
            defer(error.retryAfter ?? 2);
          }
        }
      }
    } catch (error) {
      if (!check.signal.aborted) setMessage(describeFailure(error));
    } finally {
      if (!check.signal.aborted) {
        control.current = null;
        setBusy(undefined);
      }
    }
  }

  const restore = useEffectEvent(() => {
    if (control.current) return;
    const original = readOperation(access.id);
    if (original) void reconcile(original);
  });
  useEffect(() => {
    const start = setTimeout(() => restore(), 0);
    return () => clearTimeout(start);
  }, [access.id]);

  async function abandon(key: string) {
    if (control.current) return;
    const attempt = new AbortController();
    control.current = attempt;
    setBusy("abandon");
    try {
      const path = registrationAbandonmentPath({
        client_reference: `ui-${key}`,
      });
      const result = registrationStatus.parse(
        await session.api<RegistrationAbandonmentResponse>(path, {
          method: "POST",
          signal: attempt.signal,
        }),
      );
      if (attempt.signal.aborted) return;
      if (result.status === "accepted") accepted(key, result.registration);
      else if (result.status === "abandoned") abandoned(key);
      else setMode(result.status === "in_progress" ? "active" : "retryable");
    } catch (error) {
      if (!attempt.signal.aborted) {
        setMode("unchecked");
        setMessage(describeFailure(error));
      }
    } finally {
      if (control.current === attempt) {
        control.current = null;
        if (!attempt.signal.aborted) setBusy(undefined);
      }
    }
  }

  async function submit(values: Fields) {
    if (
      busy ||
      control.current ||
      (pending && !["absent", "retryable"].includes(mode))
    )
      return;
    if (!file || fileError) {
      setFileError(fileError ?? "ابتدا یک فایل صوتی انتخاب کنید.");
      return;
    }

    let recordedAt: string;
    try {
      recordedAt = tehranInstant(values.date, values.time);
    } catch {
      setMessage("تاریخ و زمان ضبط معتبر نیست.");
      return;
    }
    const attempt = new AbortController();
    control.current = attempt;
    let claim;
    try {
      claim = await claimOperation(access.id, pending);
    } catch (error) {
      control.current = null;
      setMessage(describeFailure(error));
      return;
    }
    if (attempt.signal.aborted) return;
    const { key, claimed } = claim;
    if (!claimed) {
      setPending(key);
      await reconcile(key);
      return;
    }
    const upload = new FormData();
    upload.set("audio", file.audio, file.audio.name);
    upload.set("recorded_at", recordedAt);
    upload.set("external_call_id", `ui-${key}`);
    if (values.customer_id) upload.set("customer_id", values.customer_id);
    setPending(key);
    setSent({ done: 0, total: 0 });
    setBusy("upload");
    setMessage(undefined);
    try {
      accepted(
        key,
        registration.parse(
          await session.upload(upload, key, attempt.signal, (done, total) =>
            setSent({ done, total }),
          ),
        ),
      );
      setBusy(undefined);
    } catch (error) {
      if (attempt.signal.aborted) return;
      if (
        ambiguousUpload(error) ||
        (error instanceof ApiFailure && error.status === 401)
      ) {
        await reconcile(
          key,
          error instanceof ApiFailure ? (error.retryAfter ?? 0) : 0,
        );
        if (
          error instanceof ApiFailure &&
          error.code === "idempotency_conflict"
        ) {
          setMessage(describeFailure(error));
        }
      } else {
        if (!pending) {
          cooldown.current = undefined;
          clearOperation(access.id, key);
          setPending(undefined);
        }
        setMessage(describeFailure(error));
        setBusy(undefined);
      }
    } finally {
      if (control.current === attempt) control.current = null;
    }
  }

  return (
    <div className="page-stack">
      <PageHeader
        title="بارگذاری تماس"
        parent={{ to: "/calls", label: "تماس‌ها" }}
      />
      {receipt ? (
        <Alert
          type="success"
          showIcon
          title="فایل ثبت شد و در صف پردازش است"
          action={
            <Link
              className="primary-link"
              to={`/calls/${receipt.call_id}?job=${receipt.job_id}`}
            >
              پیگیری پردازش
            </Link>
          }
        />
      ) : (
        <Card className="form-panel">
          <Space orientation="vertical" size="middle" className="fill-width">
            {pending && !busy && (
              <Alert
                type="warning"
                showIcon
                title={
                  mode === "active"
                    ? "ثبت تماس هنوز در جریان است"
                    : mode === "retryable"
                      ? "ثبت دوباره با همین شناسه ممکن است"
                      : "نتیجهٔ ثبت هنوز مشخص نیست"
                }
                description="وضعیت را بررسی کنید. برای تکرار همین ثبت، دقیقاً همان فایل، نام فایل و اطلاعات اولیه را انتخاب کنید."
                action={
                  <Space wrap>
                    <Button onClick={() => void reconcile(pending)}>
                      بررسی وضعیت ثبت
                    </Button>
                    {(mode === "absent" || mode === "retryable") && (
                      <Popconfirm
                        title="از ثبت قبلی صرف‌نظر شود؟"
                        description="سامانه ابتدا بررسی می‌کند که ثبت پذیرفته نشده باشد."
                        okText="صرف‌نظر"
                        cancelText="بازگشت"
                        onConfirm={() => void abandon(pending)}
                      >
                        <Button danger>صرف‌نظر از ثبت قبلی</Button>
                      </Popconfirm>
                    )}
                  </Space>
                }
              />
            )}
            {message && <Alert showIcon type="error" title={message} />}
            <Form<Fields>
              form={form}
              layout="vertical"
              disabled={Boolean(busy)}
              onFinish={(values) => void submit(values)}
              initialValues={{ date: defaultDateRange().date_to }}
            >
              <div
                className="upload-target"
                onDragOver={(event) => event.preventDefault()}
                onDrop={(event) => {
                  event.preventDefault();
                  if (busy) return;
                  if (event.dataTransfer.files.length !== 1)
                    setFileError("فقط یک فایل انتخاب کنید.");
                  else pick(event.dataTransfer.files[0]);
                }}
              >
                <UploadOutlined aria-hidden="true" />
                <label htmlFor="recording">فایل ضبط تماس</label>
                <input
                  id="recording"
                  aria-describedby="recording-limits"
                  type="file"
                  accept=".wav,.mp3,.ogg,.flac,.m4a"
                  disabled={Boolean(busy)}
                  onChange={(event) => pick(event.currentTarget.files?.[0])}
                />
                <span id="recording-limits">حداکثر ۳۲ مگابایت و ۱۵ دقیقه</span>
                {file && <bdi dir="ltr">{file.audio.name}</bdi>}
                {fileError && (
                  <span role="alert" className="form-error">
                    {fileError}
                  </span>
                )}
              </div>
              {file && (
                <audio
                  className="audio-player"
                  aria-label="پیش‌نمایش فایل صوتی"
                  controls
                  preload="metadata"
                  src={file.url}
                  onLoadedMetadata={(event) => {
                    if (
                      Number.isFinite(event.currentTarget.duration) &&
                      event.currentTarget.duration > 900
                    )
                      setFileError("مدت فایل نباید از ۱۵ دقیقه بیشتر باشد.");
                  }}
                />
              )}
              <div className="filters upload-fields">
                <Form.Item
                  name="date"
                  label="تاریخ میلادی ضبط"
                  rules={[
                    { required: true, message: "تاریخ ضبط را وارد کنید" },
                    dateRule,
                  ]}
                >
                  <GregorianDate />
                </Form.Item>
                <Form.Item
                  name="time"
                  label="زمان ضبط به وقت تهران"
                  rules={[{ required: true, message: "زمان ضبط را وارد کنید" }]}
                >
                  <Input type="time" dir="ltr" />
                </Form.Item>
                <Form.Item name="customer_id" label="مشتری">
                  <Select
                    allowClear
                    showSearch
                    placeholder="اختیاری"
                    loading={customer.isPending}
                    options={customer.items
                      .filter((item) => !item.archived_at)
                      .map((item) => ({
                        value: item.id,
                        label: item.display_name,
                      }))}
                  />
                </Form.Item>
                <SelectorPages query={customer} />
              </div>
              {pickedDate && validCalendarDate(pickedDate) && (
                <p className="date-caption">{formatDay(pickedDate)}</p>
              )}
              {customer.isError && (
                <p role="status">فهرست مشتری‌ها در دسترس نیست.</p>
              )}
              <Space className="upload-actions" wrap>
                <Button
                  type="primary"
                  htmlType="submit"
                  disabled={
                    Boolean(busy) ||
                    Boolean(pending && !["absent", "retryable"].includes(mode))
                  }
                >
                  {pending ? "ارسال دوبارهٔ همین ثبت" : "ثبت تماس"}
                </Button>
                {busy === "upload" && (
                  <Button
                    disabled={false}
                    onClick={() => {
                      control.current?.abort();
                      if (pending) void reconcile(pending);
                    }}
                  >
                    توقف ارسال
                  </Button>
                )}
              </Space>
            </Form>
            {busy === "upload" && (
              <div role="status">
                <Progress
                  percent={
                    sent.total ? Math.floor((sent.done / sent.total) * 100) : 0
                  }
                  format={(percent) => `٪${digits(percent ?? 0)}`}
                />
                {digits(sent.done)} بایت ارسال شد
              </div>
            )}
            {busy === "check" && (
              <Space wrap>
                <span role="status">در حال بررسی ثبت در سامانه</span>
                <Button
                  onClick={() => {
                    control.current?.abort();
                    control.current = null;
                    setMode("unchecked");
                    setBusy(undefined);
                  }}
                >
                  توقف بررسی
                </Button>
              </Space>
            )}
          </Space>
        </Card>
      )}
    </div>
  );
}
