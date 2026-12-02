import { useSelector } from "../../api/selector";
import { SelectorPages } from "../../components/SelectorPages";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, Card, Descriptions, Select, Space, Timeline } from "antd";
import { lazy, Suspense, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { ApiFailure } from "../../api/client";
import type { components } from "../../api/generated";
import { endpoint, useApiQuery, workspaceQuery } from "../../api/queries";
import { useAccess, useSession } from "../../auth/SessionContext";
import { CommandDialog } from "../../components/CommandDialog";
import { PageHeader, QueryState } from "../../components/Page";
import { Status } from "../../components/Status";
import { digits, formatInstant } from "../../i18n/display";

const CallResults = lazy(() => import("./CallResults"));

type Call = components["schemas"]["Call"];
type Job = components["schemas"]["Job"];
type Stage = components["schemas"]["Stage"];
const active = new Set(["QUEUED", "PROCESSING"]);
const stageOrder = [
  "validate_audio",
  "preprocess",
  "transcribe",
  "classify",
  "extract",
  "summarize",
  "route",
];
const stageNames: Record<string, string> = {
  validate_audio: "اعتبارسنجی فایل صوتی",
  preprocess: "آماده‌سازی فایل صوتی",
  transcribe: "تبدیل گفتار به متن",
  transcription: "تبدیل گفتار به متن",
  asr: "تبدیل گفتار به متن",
  classify: "طبقه‌بندی تماس",
  classification: "طبقه‌بندی تماس",
  extract: "استخراج شکایت",
  extraction: "استخراج شکایت",
  summarize: "خلاصه‌سازی",
  summarization: "خلاصه‌سازی",
  route: "تعیین واحد مسئول",
  routing: "تعیین واحد مسئول",
};
type Action = "cancel" | "retry" | "reprocess";

const actionLabels: Record<Action, string> = {
  cancel: "لغو پردازش",
  retry: "تلاش دوبارهٔ پردازش",
  reprocess: "پردازش دوبارهٔ تماس",
};

function StageHistory({ job, poll }: { job: Job; poll: boolean }) {
  const { scope } = useAccess();
  const { api } = useSession();
  const path = `/api/v1/jobs/${job.id}/stages`;
  const stages = useQuery({
    queryKey: [scope, path, poll ? "active" : "settled", job.version],
    queryFn: ({ signal }) => api<Stage[]>(path, { signal }),
    refetchInterval: (query) =>
      poll
        ? Math.min(30_000, 3_000 * 2 ** query.state.fetchFailureCount)
        : false,
  });
  return (
    <Card>
      <h2>مراحل پردازش</h2>
      <QueryState {...stages} empty={stages.data?.length === 0}>
        {(items) => (
          <Timeline
            items={items
              .filter((stage) => stage.name !== "diarize")
              .sort(
                (a, b) =>
                  stageOrder.indexOf(a.name) - stageOrder.indexOf(b.name),
              )
              .map((stage) => ({
                key: stage.id,
                children: (
                  <div className="stage-row">
                    <strong>{stageNames[stage.name] ?? "مرحلهٔ پردازش"}</strong>
                    <Status state={stage.state} />
                    {stage.attempt_count > 0 && (
                      <span>تلاش {digits(stage.attempt_count)}</span>
                    )}
                    {stage.error_code && (
                      <bdi dir="ltr">{stage.error_code}</bdi>
                    )}
                  </div>
                ),
              }))}
          />
        )}
      </QueryState>
    </Card>
  );
}

function Tracker({
  id,
  call,
  onNewJob,
}: {
  id: string;
  call: Call;
  onNewJob: (id: string) => void;
}) {
  const { scope } = useAccess();
  const { api } = useSession();
  const queries = useQueryClient();
  const [action, setAction] = useState<Action>();
  const [confirmedVersion, setConfirmedVersion] = useState<number>();
  const path = `/api/v1/jobs/${id}`;
  const job = useQuery({
    queryKey: [scope, path],
    queryFn: async ({ signal }) => {
      const row = await api<Job>(path, { signal });
      if (row.call_id !== call.id) throw new ApiFailure(404, "not_found");
      return row;
    },
    refetchInterval: (query) => {
      const { data, error, fetchFailureCount } = query.state;
      if (
        error instanceof ApiFailure &&
        error.status < 500 &&
        error.status !== 429
      )
        return false;
      if (data && !active.has(data.state)) return false;
      return Math.max(
        Math.min(30_000, 3_000 * 2 ** fetchFailureCount),
        error instanceof ApiFailure ? (error.retryAfter ?? 0) * 1000 : 0,
      );
    },
  });
  async function refresh() {
    await queries.invalidateQueries({
      ...workspaceQuery(
        scope,
        "/api/v1/calls",
        "/api/v1/jobs",
        "/api/v1/reviews",
        "/api/v1/dashboard",
      ),
      refetchType: "active",
    });
  }
  return (
    <QueryState {...job}>
      {(record) => {
        const allowed = {
          cancel: active.has(record.state),
          retry: record.state === "FAILED",
          reprocess:
            record.id === call.latest_job?.id &&
            !active.has(record.state) &&
            record.state !== "NEEDS_REVIEW",
        };
        return (
          <>
            <Card>
              <div className="section-heading">
                <h2>پردازش {digits(record.run_number)}</h2>
                <div role="status">
                  <Status state={record.state} />
                </div>
              </div>
              <Descriptions column={{ xs: 1, sm: 2 }}>
                <Descriptions.Item label="زمان ثبت">
                  {formatInstant(record.created_at)}
                </Descriptions.Item>
                {record.started_at && (
                  <Descriptions.Item label="شروع پردازش">
                    {formatInstant(record.started_at)}
                  </Descriptions.Item>
                )}
                {record.finished_at && (
                  <Descriptions.Item label="پایان پردازش">
                    {formatInstant(record.finished_at)}
                  </Descriptions.Item>
                )}
                {record.error_code && (
                  <Descriptions.Item label="کد خطا">
                    <bdi dir="ltr">{record.error_code}</bdi>
                  </Descriptions.Item>
                )}
              </Descriptions>
              <Space wrap>
                <Button onClick={() => void refresh()}>به‌روزرسانی</Button>
                {allowed.cancel && (
                  <Button
                    danger
                    onClick={() => {
                      setConfirmedVersion(record.version);
                      setAction("cancel");
                    }}
                  >
                    لغو پردازش
                  </Button>
                )}
                {allowed.retry && (
                  <Button
                    onClick={() => {
                      setConfirmedVersion(record.version);
                      setAction("retry");
                    }}
                  >
                    تلاش دوباره
                  </Button>
                )}
                {allowed.reprocess && (
                  <Button
                    onClick={() => {
                      setConfirmedVersion(record.version);
                      setAction("reprocess");
                    }}
                  >
                    پردازش دوباره
                  </Button>
                )}
              </Space>
            </Card>
            {active.has(record.state) && <StageHistory job={record} poll />}
            <Card>
              <Space wrap>
                <Link to={endpoint("/reviews", { job_id: record.id })}>
                  بازبینی‌های این پردازش
                </Link>
                <Link to={endpoint("/tickets", { call_id: call.id })}>
                  تیکت‌های تماس
                </Link>
              </Space>
            </Card>
            <Suspense fallback={<div role="status">در حال بارگیری نتایج</div>}>
              <CallResults
                callId={call.id}
                jobId={record.id}
                polling={active.has(record.state)}
              />
            </Suspense>
            {!active.has(record.state) && (
              <StageHistory job={record} poll={false} />
            )}
            {action &&
              confirmedVersion === record.version &&
              allowed[action] && (
                <CommandDialog
                  title={actionLabels[action]}
                  onClose={() => setAction(undefined)}
                  onConflict={refresh}
                  confirm={async (reason, key) => {
                    const url =
                      action === "reprocess"
                        ? `/api/v1/calls/${call.id}/reprocess`
                        : `${path}/${action}`;
                    const updated = await api<
                      Job | components["schemas"]["ReprocessResult"]
                    >(url, {
                      method: "POST",
                      headers: {
                        "Content-Type": "application/json",
                        "Idempotency-Key": key,
                      },
                      body: JSON.stringify({
                        reason,
                        expected_version: record.version,
                      }),
                    });
                    await refresh();
                    if ("job_id" in updated) onNewJob(updated.job_id);
                  }}
                />
              )}
          </>
        );
      }}
    </QueryState>
  );
}

function CallWorkspace({ call }: { call: Call }) {
  const [search, setSearch] = useSearchParams();
  const jobs = useSelector<Job>(endpoint("/api/v1/jobs", { call_id: call.id }));
  const selected = search.get("job") ?? call.latest_job?.id;
  function selectJob(value: string) {
    setSearch({ job: value });
  }
  return (
    <>
      <Card>
        <Descriptions column={{ xs: 1, sm: 2 }}>
          <Descriptions.Item label="شناسهٔ تماس">
            <bdi dir="ltr">{call.id}</bdi>
          </Descriptions.Item>
          <Descriptions.Item label="زمان ضبط">
            {formatInstant(call.recorded_at)}
          </Descriptions.Item>
          {call.customer_id && (
            <Descriptions.Item label="شناسهٔ مشتری">
              <bdi dir="ltr">{call.customer_id}</bdi>
            </Descriptions.Item>
          )}
        </Descriptions>
        <label className="run-selector">
          نوبت پردازش{" "}
          <Select
            aria-label="نوبت پردازش"
            value={selected}
            loading={jobs.isPending}
            onChange={selectJob}
            options={jobs.items.map((job) => ({
              value: job.id,
              label: `پردازش ${digits(job.run_number)}`,
            }))}
          />
        </label>
        <SelectorPages query={jobs} />
      </Card>
      {selected && (
        <Tracker
          key={selected}
          id={selected}
          call={call}
          onNewJob={selectJob}
        />
      )}
    </>
  );
}

export default function CallDetail() {
  const { id } = useParams();
  const query = useApiQuery<Call>(
    `/api/v1/calls/${encodeURIComponent(id ?? "")}`,
    Boolean(id),
  );
  return (
    <div className="page-stack">
      <PageHeader
        title="جزئیات تماس"
        parent={{ to: "/calls", label: "تماس‌ها" }}
      />
      <QueryState {...query}>
        {(call) => <CallWorkspace call={call} />}
      </QueryState>
    </div>
  );
}
