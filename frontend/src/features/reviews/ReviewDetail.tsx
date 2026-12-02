import { useSelector } from "../../api/selector";
import { SelectorPages } from "../../components/SelectorPages";
import { useQueryClient } from "@tanstack/react-query";
import {
  Alert,
  Button,
  Card,
  Checkbox,
  Descriptions,
  Form,
  Input,
  InputNumber,
  Modal,
  Select,
  Space,
} from "antd";
import { useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiFailure, describeFailure } from "../../api/client";
import { historyPath, type HistoryResponse } from "../../api/history";
import { Paged } from "../../components/Paged";
import type { components } from "../../api/generated";
import { endpoint, useApiQuery, workspaceQuery } from "../../api/queries";
import { useAccess, useSession } from "../../auth/SessionContext";
import { PageHeader, QueryState } from "../../components/Page";
import { Status } from "../../components/Status";
import { digits, formatInstant } from "../../i18n/display";
import { timestamp } from "../calls/CallResults";
import { evidenceOffsets } from "./evidence";
import { reviewReasons } from "./Reviews";

const reviewWorkspacePath = (id: string) =>
  historyPath(
    "/api/v1/reviews/{review_id}/workspace",
    { review_id: id },
    { include_history: false, include_issues: false },
  );
type Workspace = HistoryResponse<"/api/v1/reviews/{review_id}/workspace">;
type Reviewer = components["schemas"]["ReviewerChoice"];
type Receipt = components["schemas"]["ReviewReceipt"];
type Action = Workspace["allowed_actions"][number];
type Disposition = Workspace["dispositions"][number];
type Evidence = components["schemas"]["Evidence"];
type Segment = components["schemas"]["TranscriptSegmentView"];
type Excerpt = components["schemas"]["Excerpt"];
type Fields = {
  reason: string;
  disposition: Disposition;
  issue_id?: string;
  reviewer_id?: string;
  title?: string;
  requested_action?: string;
  resolved?: boolean;
  primary?: string;
  supporting?: string[];
  priority?: number;
};

const labels: Record<Action, string> = {
  assign: "تعیین بازبین",
  approve: "تأیید پیشنهاد",
  correct: "اصلاح پیشنهاد",
  reject: "رد بازبینی",
};
const dispositions: Record<Disposition, string> = {
  new: "ایجاد تیکت",
  link: "پیوند به موضوع موجود",
  distinct: "ثبت موضوع مستقل",
  no_ticket: "بدون تیکت",
};
const invalidNewApproval = new Set([
  "alignment_review",
  "alignment_uncertain",
  "candidate_uncertain",
]);

function EvidencePicker({
  excerpts,
  chosen,
  onChange,
}: {
  excerpts: Excerpt[];
  chosen: Evidence[];
  onChange: (value: Evidence[]) => void;
}) {
  const [error, setError] = useState<string>();
  const items = useRef(new Map<number, HTMLTextAreaElement>());
  function add(row: Excerpt, index: number, entire: boolean) {
    const field = items.current.get(index);
    if (!field) return;
    try {
      const match = evidenceOffsets(
        row.text,
        entire ? 0 : field.selectionStart,
        entire ? row.text.length : field.selectionEnd,
        row.start_offset ?? 0,
      );
      if (
        chosen.some(
          (value) =>
            value.segment_id === row.segment_id &&
            value.start === match.start &&
            value.end === match.end,
        )
      )
        return;
      if (chosen.length >= 20) {
        setError("حداکثر ۲۰ شاهد می‌توانید انتخاب کنید.");
        return;
      }
      setError(undefined);
      onChange([...chosen, { segment_id: row.segment_id, ...match }]);
    } catch {
      setError("ابتدا بخشی از متن را انتخاب کنید.");
    }
  }
  return (
    <div className="evidence-picker">
      <h3>انتخاب شواهد</h3>
      {error && <Alert type="warning" title={error} />}
      {excerpts.map((row, index) => (
        <div key={`${row.segment_id}-${row.start_offset ?? 0}`}>
          <label htmlFor={`excerpt-${index}`}>
            شاهد {digits(index + 1)} ·{" "}
            <bdi dir="ltr">{timestamp(row.start_ms)}</bdi>
          </label>
          <textarea
            id={`excerpt-${index}`}
            readOnly
            rows={2}
            className="selectable-excerpt"
            value={row.text}
            ref={(node) => {
              if (node) items.current.set(index, node);
              else items.current.delete(index);
            }}
          />
          <Space wrap>
            <Button onClick={() => add(row, index, false)}>
              افزودن بخش انتخاب‌شده
            </Button>
            <Button onClick={() => add(row, index, true)}>
              افزودن کل شاهد
            </Button>
          </Space>
        </div>
      ))}
      <ul className="record-list">
        {chosen.map((row, index) => (
          <li key={`${row.segment_id}-${row.start}-${row.end}`}>
            شاهد {digits(index + 1)} · نویسه‌های {digits(row.start)} تا{" "}
            {digits(row.end)}
            <Button
              type="link"
              onClick={() =>
                onChange(chosen.filter((_, position) => position !== index))
              }
            >
              حذف شاهد
            </Button>
          </li>
        ))}
      </ul>
    </div>
  );
}

function ActionDialog({
  action,
  workspace,
  close,
  saved,
}: {
  action: Action;
  workspace: Workspace;
  close: () => void;
  saved: (receipt?: Receipt) => void;
}) {
  const { api } = useSession();
  const [form] = Form.useForm<Fields>();
  const [inFlight, setInFlight] = useState(false);
  const sending = useRef(false);
  const [failure, setFailure] = useState<string>();
  const [reference, setReference] = useState<string>();
  const [replay, setReplay] = useState<Fields>();
  const [blocked, setBlocked] = useState(false);
  const [fullContext, setFullContext] = useState(false);
  const [evidence, setEvidence] = useState<Evidence[]>([]);
  const [key] = useState(() => crypto.randomUUID());
  const command = `/api/v1/reviews/${workspace.review.id}`;
  const selected = Form.useWatch("disposition", form);
  const canCreate = selected === "new" || selected === "distinct";
  const choices = workspace.dispositions.filter(
    (value) =>
      action !== "approve" ||
      (value !== "new" && value !== "distinct") ||
      (!workspace.proposal?.resolved &&
        Boolean(workspace.proposal?.primary) &&
        !invalidNewApproval.has(workspace.review.reason_code)),
  );
  const reviewers = useSelector<Reviewer>(
    `${command}/eligible-reviewers`,
    action === "assign",
    "after",
  );
  const issuesOperation = "/api/v1/reviews/{review_id}/eligible-issues";
  const issues = useSelector<
    HistoryResponse<typeof issuesOperation>["items"][number]
  >(
    historyPath(issuesOperation, { review_id: workspace.review.id }),
    Boolean(workspace.call_id && selected === "link"),
  );

  async function submit(values: Fields, previousBody?: string) {
    if (sending.current || (blocked && !previousBody)) return;
    if (action === "correct" && !evidence.length && !previousBody) {
      setFailure("حداقل یک شاهد انتخاب کنید.");
      return;
    }
    const reason = values.reason.trim();
    const base = { expected_version: workspace.review.version, reason };
    const disposition = {
      disposition: values.disposition,
      ...(values.disposition === "link" ? { issue_id: values.issue_id } : {}),
    };
    const body =
      previousBody ??
      JSON.stringify(
        action === "assign"
          ? { ...base, reviewer_id: values.reviewer_id ?? null }
          : action === "reject"
            ? base
            : action === "approve"
              ? { ...base, ...disposition }
              : {
                  ...base,
                  ...disposition,
                  title: values.title?.trim(),
                  requested_action: values.requested_action?.trim() || null,
                  resolved: values.resolved ?? false,
                  evidence,
                  ...(canCreate
                    ? {
                        primary: values.primary,
                        supporting: values.supporting ?? [],
                        priority: values.priority,
                      }
                    : {}),
                },
      );
    setReplay(undefined);
    exactReplay.current = undefined;
    sending.current = true;
    setInFlight(true);
    setFailure(undefined);
    setReference(undefined);
    try {
      const result = await api<Receipt>(`${command}/${action}`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "Idempotency-Key": key },
        body,
      });
      saved(action === "assign" ? undefined : result);
    } catch (error) {
      setFailure(describeFailure(error));
      setReference(error instanceof ApiFailure ? error.reference : undefined);
      const uncertain = !(error instanceof ApiFailure) || error.status >= 500;
      const reconcileReceipt =
        action !== "assign" && (uncertain || [404, 409].includes(error.status));
      if (reconcileReceipt) {
        try {
          const receipt = await api<Receipt>(
            `${command}/receipt?action=${action}`,
            { headers: { "Idempotency-Key": key } },
          );
          saved(receipt);
          return;
        } catch {
          setBlocked(true);
        }
      }
      if (
        reconcileReceipt ||
        (action === "assign" &&
          (uncertain || [401, 403, 404, 409].includes(error.status)))
      ) {
        setBlocked(true);
        try {
          const latest = await api<Workspace>(
            reviewWorkspacePath(workspace.review.id),
          );
          if (
            uncertain &&
            latest.review.version === workspace.review.version &&
            latest.review.state === "OPEN" &&
            latest.allowed_actions.includes(action)
          ) {
            setReplay({ ...values });
            exactReplay.current = body;
          }
        } catch {
          setReplay(undefined);
        }
      }
    } finally {
      sending.current = false;
      setInFlight(false);
    }
  }
  const exactReplay = useRef<string>(undefined);
  return (
    <Modal
      title={labels[action]}
      open
      closable={!inFlight}
      keyboard={!inFlight}
      mask={{ closable: !inFlight }}
      onCancel={close}
      footer={[
        <Button key="close" disabled={inFlight} onClick={close}>
          {blocked ? "بازگشت و بررسی وضعیت" : "انصراف"}
        </Button>,
        <Button
          key="confirm"
          type="primary"
          loading={inFlight}
          disabled={blocked && !replay}
          onClick={() => {
            if (replay && exactReplay.current)
              void submit(replay, exactReplay.current);
            else form.submit();
          }}
        >
          {replay ? "ارسال دوبارهٔ همین تصمیم" : "تأیید و ثبت"}
        </Button>,
      ]}
    >
      {failure && (
        <Alert
          showIcon
          type="error"
          title={failure}
          description={
            <>
              {blocked && !replay && <p>وضعیت فعلی بازبینی را بررسی کنید.</p>}
              {reference && <bdi dir="ltr">{reference}</bdi>}
            </>
          }
        />
      )}
      <Form<Fields>
        form={form}
        layout="vertical"
        disabled={inFlight || blocked}
        onFinish={(values) => void submit(values)}
        initialValues={{
          disposition: choices[0],
          title: workspace.proposal?.title,
          requested_action: workspace.proposal?.requested_action,
          primary: workspace.proposal?.primary,
          supporting: workspace.proposal?.supporting,
          priority: workspace.proposal?.priority ?? 2,
          resolved: workspace.proposal?.resolved,
        }}
      >
        {action === "assign" && (
          <Form.Item name="reviewer_id" label="بازبین">
            <Select
              allowClear
              loading={reviewers.isPending}
              options={reviewers.items.map(({ id, display_name }) => ({
                value: id,
                label: display_name ?? id,
              }))}
            />
          </Form.Item>
        )}
        {action === "assign" && <SelectorPages query={reviewers} />}
        {(action === "approve" || action === "correct") && (
          <>
            <Form.Item
              name="disposition"
              label="نتیجهٔ ثبت"
              rules={[{ required: true, message: "نتیجه را انتخاب کنید" }]}
            >
              <Select
                options={choices.map((value) => ({
                  value,
                  label: dispositions[value],
                }))}
              />
            </Form.Item>
            {selected === "link" && (
              <Form.Item
                name="issue_id"
                label="موضوع موجود"
                rules={[
                  { required: true, message: "موضوع موجود را مشخص کنید" },
                ]}
              >
                {workspace.call_id ? (
                  <Select
                    loading={issues.isPending}
                    options={issues.items.map(({ id, number }) => ({
                      value: id,
                      label: `تیکت ${digits(number)}`,
                    }))}
                  />
                ) : (
                  <Input dir="ltr" />
                )}
              </Form.Item>
            )}
            {selected === "link" && workspace.call_id && (
              <SelectorPages query={issues} label="موضوع‌های موجود" />
            )}
          </>
        )}
        {action === "correct" && (
          <>
            <Form.Item
              name="title"
              label="عنوان اصلاح‌شده"
              rules={[
                {
                  required: true,
                  whitespace: true,
                  message: "عنوان را وارد کنید",
                },
              ]}
            >
              <Input maxLength={240} />
            </Form.Item>
            <Form.Item name="requested_action" label="درخواست اصلاح‌شده">
              <Input maxLength={240} />
            </Form.Item>
            <Form.Item name="resolved" valuePropName="checked">
              <Checkbox>موضوع حل شده است</Checkbox>
            </Form.Item>
            {canCreate && (
              <>
                <Form.Item
                  name="primary"
                  label="واحد اصلی"
                  rules={[
                    { required: true, message: "واحد اصلی را انتخاب کنید" },
                  ]}
                >
                  <Select
                    options={workspace.departments.map(({ code, name }) => ({
                      value: code,
                      label: name,
                    }))}
                  />
                </Form.Item>
                <Form.Item name="supporting" label="واحدهای همکار">
                  <Select
                    mode="multiple"
                    options={workspace.departments.map(({ code, name }) => ({
                      value: code,
                      label: name,
                    }))}
                  />
                </Form.Item>
                <Form.Item
                  name="priority"
                  label="اولویت"
                  rules={[{ required: true }]}
                >
                  <InputNumber min={1} max={5} />
                </Form.Item>
              </>
            )}
            {workspace.call_id && (
              <Checkbox
                checked={fullContext}
                onChange={(event) => setFullContext(event.target.checked)}
              >
                نمایش متن کامل برای انتخاب شاهد
              </Checkbox>
            )}
            {fullContext && workspace.call_id ? (
              <Paged<Segment>
                path={historyPath(
                  "/api/v1/calls/{call_id}/transcripts/segments",
                  { call_id: workspace.call_id },
                  { job_id: workspace.review.job_id },
                )}
                render={(segments) => (
                  <EvidencePicker
                    chosen={evidence}
                    onChange={setEvidence}
                    excerpts={segments.map((segment) => ({
                      segment_id: segment.id,
                      start_offset: 0,
                      end_offset: Array.from(segment.original_text).length,
                      start_ms: segment.start_ms,
                      end_ms: segment.end_ms,
                      text: segment.original_text,
                    }))}
                  />
                )}
              />
            ) : (
              <EvidencePicker
                chosen={evidence}
                onChange={setEvidence}
                excerpts={workspace.evidence}
              />
            )}
          </>
        )}
        <Form.Item
          name="reason"
          label="دلیل تصمیم"
          rules={[
            {
              required: true,
              whitespace: true,
              message: "دلیل تصمیم را بنویسید",
            },
          ]}
        >
          <Input.TextArea rows={3} maxLength={512} />
        </Form.Item>
      </Form>
    </Modal>
  );
}

function ReviewContent({
  workspace,
  onSave,
}: {
  workspace: Workspace;
  onSave: (receipt?: Receipt) => void;
}) {
  const [action, setAction] = useState<Action>();
  const [confirmedVersion, setConfirmedVersion] = useState<number>();
  const [historyOpen, setHistoryOpen] = useState(false);
  const historyOperation = "/api/v1/reviews/{review_id}/history";
  return (
    <>
      <Card>
        <div className="section-heading">
          <h2>
            {reviewReasons[workspace.review.reason_code] ?? "بازبینی پردازش"}
          </h2>
          <Status state={workspace.review.state} />
        </div>
        <p>{formatInstant(workspace.review.created_at)}</p>
        {workspace.call_id && (
          <Link
            to={endpoint(`/calls/${workspace.call_id}`, {
              job: workspace.review.job_id,
            })}
          >
            مشاهدهٔ تماس اصلی
          </Link>
        )}
        <Space className="upload-actions" wrap>
          {workspace.allowed_actions.map((item) => (
            <Button
              key={item}
              type={item === "approve" ? "primary" : "default"}
              danger={item === "reject"}
              onClick={() => {
                setConfirmedVersion(workspace.review.version);
                setAction(item);
              }}
            >
              {labels[item]}
            </Button>
          ))}
        </Space>
      </Card>
      <div className="detail-grid">
        <Card>
          <h2>شواهد اصلی</h2>
          {workspace.evidence.length ? (
            <ul className="transcript">
              {workspace.evidence.map((row) => (
                <li key={`${row.segment_id}-${row.start_offset}`}>
                  <bdi dir="ltr">{timestamp(row.start_ms)}</bdi>
                  <span dir="auto">{row.text}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p>شاهد تأییدشده برای این پیشنهاد در دسترس نیست.</p>
          )}
        </Card>
        <Card>
          <h2>پیشنهاد ثبت‌شده</h2>
          {workspace.proposal ? (
            <Descriptions column={1}>
              <Descriptions.Item label="عنوان">
                {workspace.proposal.title}
              </Descriptions.Item>
              {workspace.proposal.requested_action && (
                <Descriptions.Item label="درخواست">
                  {workspace.proposal.requested_action}
                </Descriptions.Item>
              )}
              {workspace.proposal.primary && (
                <Descriptions.Item label="واحد پیشنهادی">
                  <bdi>{workspace.proposal.primary}</bdi>
                </Descriptions.Item>
              )}
              {workspace.proposal.score != null && (
                <Descriptions.Item label="امتیاز مدل">
                  {digits(workspace.proposal.score)}
                </Descriptions.Item>
              )}
            </Descriptions>
          ) : (
            <p>پیشنهادی ثبت نشده است.</p>
          )}
        </Card>
      </div>
      {workspace.call_id && (
        <Card>
          <details
            onToggle={(event) => setHistoryOpen(event.currentTarget.open)}
          >
            <summary>تاریخچهٔ تصمیم‌ها</summary>
            {historyOpen && (
              <Paged<HistoryResponse<typeof historyOperation>["items"][number]>
                path={historyPath(historyOperation, {
                  review_id: workspace.review.id,
                })}
                render={(items) => (
                  <ul className="record-list">
                    {items.map((item) => (
                      <li key={item.id}>
                        <Status state={item.action} />
                        <time dateTime={item.created_at}>
                          {formatInstant(item.created_at)}
                        </time>
                        <p>
                          کنشگر <bdi className="record-id">{item.actor_id}</bdi>
                        </p>
                        <p dir="auto">{item.reason}</p>
                        {item.ticket_id && (
                          <Link to={`/tickets/${item.ticket_id}`}>
                            مشاهدهٔ تیکت
                          </Link>
                        )}
                      </li>
                    ))}
                  </ul>
                )}
              />
            )}
          </details>
        </Card>
      )}
      {action &&
        confirmedVersion === workspace.review.version &&
        workspace.allowed_actions.includes(action) && (
          <ActionDialog
            key={action}
            action={action}
            workspace={workspace}
            close={() => {
              setAction(undefined);
              onSave();
            }}
            saved={(receipt) => {
              setAction(undefined);
              onSave(receipt);
            }}
          />
        )}
    </>
  );
}

export default function ReviewDetail() {
  const { id } = useParams();
  const { scope } = useAccess();
  const cache = useQueryClient();
  const review = useApiQuery<Workspace>(
    reviewWorkspacePath(id ?? ""),
    Boolean(id),
  );
  const [receipt, setReceipt] = useState<Receipt>();
  return (
    <div className="page-stack">
      <PageHeader
        title="جزئیات بازبینی"
        parent={{ to: "/reviews", label: "صف بازبینی" }}
      />
      {receipt ? (
        <Alert
          showIcon
          type="success"
          title="تصمیم ثبت شد"
          description={<Status state={receipt.state} />}
          action={<Link to="/reviews">بازگشت به صف</Link>}
        />
      ) : (
        <QueryState {...review}>
          {(workspace) => (
            <ReviewContent
              key={workspace.review.id}
              workspace={workspace}
              onSave={(result) => {
                if (result) setReceipt(result);
                void cache.invalidateQueries({
                  ...workspaceQuery(
                    scope,
                    "/api/v1/reviews",
                    "/api/v1/calls",
                    "/api/v1/jobs",
                    "/api/v1/complaints",
                    "/api/v1/tickets",
                    "/api/v1/dashboard",
                  ),
                });
              }}
            />
          )}
        </QueryState>
      )}
    </div>
  );
}
