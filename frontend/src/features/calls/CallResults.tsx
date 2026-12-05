import { useQuery } from "@tanstack/react-query";
import { Button, Card, Descriptions, Empty, Tag } from "antd";
import { lazy, Suspense, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { historyPath, type HistoryResponse } from "../../api/history";
import type { components } from "../../api/generated";
import { endpoint, useApiQuery } from "../../api/queries";
import { useAccess, useSession } from "../../auth/SessionContext";
import { QueryState } from "../../components/Page";
import { Paged } from "../../components/Paged";
import { digits } from "../../i18n/display";

const RecordingPlayer = lazy(() => import("./RecordingPlayer"));
type Complaint = components["schemas"]["Complaint"];
type Predictions = components["schemas"]["RunPredictions"];
type Segment = components["schemas"]["TranscriptSegmentView"];
type TranscriptPage =
  HistoryResponse<"/api/v1/calls/{call_id}/transcripts/segments">;
type Artifact = components["schemas"]["ArtifactInfo"];
type RevisionPage =
  HistoryResponse<"/api/v1/complaints/{complaint_id}/revisions/page">;
type Excerpt = components["schemas"]["Excerpt"];

function HighlightedText({
  text,
  references,
}: {
  text: string;
  references: Excerpt[];
}) {
  if (!references.length) return text;
  const characters = Array.from(text);
  const ranges = references
    .map(
      (row) =>
        [row.start_offset ?? 0, row.end_offset ?? characters.length] as const,
    )
    .filter(
      ([start, end]) => start >= 0 && end <= characters.length && start < end,
    );
  const boundaries = [
    ...new Set([0, characters.length, ...ranges.flat()]),
  ].sort((a, b) => a - b);
  return boundaries.slice(0, -1).map((start, index) => {
    const end = boundaries[index + 1] ?? characters.length;
    const value = characters.slice(start, end).join("");
    return ranges.some(([left, right]) => start >= left && end <= right) ? (
      <mark key={start}>{value}</mark>
    ) : (
      <span key={start}>{value}</span>
    );
  });
}

const alignmentNames = {
  fixture: "هم‌ترازی آزمایشی",
  rerun: "اجرای مستقل مدل",
  reused: "بازاستفاده از تصمیم تماس",
  unavailable: "هم‌ترازی در دسترس نیست",
};
const outcomes: Record<string, string> = {
  complaint: "شکایت",
  no_complaint: "بدون شکایت",
  unknown: "نامشخص",
  insufficient_information: "اطلاعات ناکافی",
};
const summaryMessages = {
  pending: "در انتظار خلاصه‌سازی تماس",
  no_speech: "گفتاری برای خلاصه‌سازی یافت نشد",
  withheld: "ارسال متن این تماس برای خلاصه‌سازی مجاز نیست",
  failed: "خلاصه‌سازی این تماس انجام نشد",
  unavailable: "خلاصهٔ این پردازش موجود نیست",
};

export function timestamp(milliseconds: number) {
  const seconds = Math.trunc(milliseconds / 1000);
  return `${String(Math.trunc(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
}

function Provenance({ artifact }: { artifact: Artifact }) {
  return (
    <Descriptions size="small" column={1}>
      {artifact.model && (
        <Descriptions.Item label="مدل">
          <bdi>{artifact.model}</bdi>
        </Descriptions.Item>
      )}
      {artifact.model_version && (
        <Descriptions.Item label="نسخه">
          <bdi>{artifact.model_version}</bdi>
        </Descriptions.Item>
      )}
      {artifact.model_revision && (
        <Descriptions.Item label="بازبینی مدل">
          <bdi className="record-id">{artifact.model_revision}</bdi>
        </Descriptions.Item>
      )}
      {artifact.runtime?.device && (
        <Descriptions.Item label="دستگاه">
          <bdi>{artifact.runtime.device}</bdi>
        </Descriptions.Item>
      )}
      {artifact.runtime?.precision && (
        <Descriptions.Item label="دقت اجرا">
          <bdi>{artifact.runtime.precision}</bdi>
        </Descriptions.Item>
      )}
      {artifact.runtime?.inference_seconds != null && (
        <Descriptions.Item label="زمان استنتاج">
          {digits(artifact.runtime.inference_seconds)} ثانیه
        </Descriptions.Item>
      )}
      {artifact.execution_ms != null && (
        <Descriptions.Item label="زمان مرحله">
          {digits(artifact.execution_ms)} میلی‌ثانیه
        </Descriptions.Item>
      )}
    </Descriptions>
  );
}

export default function CallResults({
  callId,
  jobId,
  polling,
}: {
  callId: string;
  jobId: string;
  polling: boolean;
}) {
  const [seek, setSeek] = useState<{ target: number; revision: number }>();
  const [playing, setPlaying] = useState<number>();
  const [search, setSearch] = useSearchParams();
  const linkedId = search.get("complaint");
  const linked = useApiQuery<Complaint>(
    `/api/v1/complaints/${encodeURIComponent(linkedId ?? "")}`,
    Boolean(linkedId) && !polling,
  );
  const [selected, setComplaint] = useState<Complaint | null>();
  const linkedComplaint =
    linked.data?.call_id === callId && linked.data?.job_id === jobId
      ? linked.data
      : undefined;
  const complaint = selected === undefined ? linkedComplaint : selected;
  const revisions = useApiQuery<RevisionPage>(
    historyPath(
      "/api/v1/complaints/{complaint_id}/revisions/page",
      { complaint_id: complaint?.id ?? "" },
      { sort: "newest", limit: 1 },
    ),
    Boolean(complaint),
  );
  const evidence = revisions.data?.items[0];
  const start =
    complaint && complaint.id === linkedId
      ? (search.get("segment") ?? undefined)
      : undefined;

  function targetEvidence(complaintId?: string, segmentId?: string) {
    const next = new URLSearchParams(search);
    if (complaintId && segmentId) {
      next.set("complaint", complaintId);
      next.set("segment", segmentId);
    } else {
      next.delete("segment");
    }
    setSearch(next, { replace: true });
  }
  const transcriptPath = historyPath(
    "/api/v1/calls/{call_id}/transcripts/segments",
    { call_id: callId },
    { job_id: jobId, start_segment_id: start },
  );
  const { scope } = useAccess();
  const { api } = useSession();
  const predictionPath = endpoint(`/api/v1/calls/${callId}/predictions`, {
    job_id: jobId,
  });
  const prediction = useQuery({
    queryKey: [scope, predictionPath, polling ? "active" : "settled"],
    queryFn: ({ signal }) => api<Predictions>(predictionPath, { signal }),
    refetchInterval: (query) =>
      polling
        ? Math.min(30_000, 3_000 * 2 ** query.state.fetchFailureCount)
        : false,
  });
  function seekTo(time: number) {
    setSeek({ target: time, revision: (seek?.revision ?? 0) + 1 });
  }
  return (
    <>
      <Card>
        <h2>خلاصهٔ تماس</h2>
        <QueryState {...prediction}>
          {(result) =>
            result.summary ? (
              <>
                <ul>
                  {result.summary.highlights.map((text) => (
                    <li key={text} dir="auto">
                      {text}
                    </li>
                  ))}
                </ul>
                <details>
                  <summary>مشخصات خلاصه‌سازی</summary>
                  <Provenance artifact={result.summary.artifact} />
                  {result.summary.prompt_version && (
                    <p>
                      نسخهٔ دستور مدل <bdi>{result.summary.prompt_version}</bdi>
                    </p>
                  )}
                </details>
              </>
            ) : (
              <p role="status">
                {
                  summaryMessages[
                    result.summary_status &&
                    result.summary_status !== "available"
                      ? result.summary_status
                      : "unavailable"
                  ]
                }
              </p>
            )
          }
        </QueryState>
      </Card>
      <div className="detail-grid">
        <div className="page-stack">
          <Suspense
            fallback={<div role="status">در حال بارگیری پخش‌کننده</div>}
          >
            <RecordingPlayer callId={callId} seek={seek} onTime={setPlaying} />
          </Suspense>
          {!polling && (
            <Card>
              <h2>متن اصلی تماس</h2>
              {start && (
                <Button onClick={() => targetEvidence()}>ابتدای متن</Button>
              )}
              <Paged<Segment, TranscriptPage>
                key={transcriptPath}
                path={transcriptPath}
                render={(segments, { transcript }) =>
                  transcript && (
                    <>
                      {transcript.synthetic && <Tag>دادهٔ آزمایشی</Tag>}
                      {segments.length ? (
                        <ol className="transcript">
                          {segments.map((segment) => (
                            <li
                              key={segment.id}
                              className={
                                playing != null &&
                                playing >= segment.start_ms &&
                                playing < segment.end_ms
                                  ? "active-segment"
                                  : undefined
                              }
                            >
                              <Button
                                type="link"
                                onClick={() => seekTo(segment.start_ms)}
                                aria-label={`پخش از ${timestamp(segment.start_ms)}`}
                              >
                                <bdi dir="ltr">
                                  {timestamp(segment.start_ms)}
                                </bdi>
                              </Button>
                              {segment.time_source === "window_bound" && (
                                <Tag>زمان تقریبی</Tag>
                              )}
                              <div className="segment-copy">
                                <span dir="auto">
                                  <HighlightedText
                                    text={segment.original_text}
                                    references={
                                      evidence?.transcript_id === transcript.id
                                        ? evidence.evidence.filter(
                                            (reference) =>
                                              reference.segment_id ===
                                              segment.id,
                                          )
                                        : []
                                    }
                                  />
                                </span>
                                {evidence?.transcript_id === transcript.id &&
                                  evidence.evidence.some(
                                    (reference) =>
                                      reference.segment_id === segment.id,
                                  ) && <Tag>شاهد شکایت انتخاب‌شده</Tag>}
                              </div>
                            </li>
                          ))}
                        </ol>
                      ) : (
                        <Empty description="قطعهٔ گفتاری ثبت نشده است" />
                      )}
                      <details>
                        <summary>مشخصات تبدیل گفتار</summary>
                        <Provenance artifact={transcript.artifact} />
                      </details>
                    </>
                  )
                }
              />
            </Card>
          )}
        </div>
        {!polling && (
          <div className="page-stack">
            <Card>
              <h2>طبقه‌بندی تماس</h2>
              <QueryState {...prediction}>
                {(result) => (
                  <>
                    {result.synthetic && <Tag>دادهٔ آزمایشی</Tag>}
                    {result.classification ? (
                      <>
                        <p>
                          {outcomes[result.classification.outcome] ??
                            "نتیجهٔ نامشخص"}
                          {result.classification.requires_review
                            ? " · نیازمند بازبینی"
                            : ""}
                        </p>
                        {result.classification.primary && (
                          <p>
                            واحد پیشنهادی{" "}
                            <bdi>{result.classification.primary}</bdi>
                          </p>
                        )}
                        {result.classification.scores.length > 0 && (
                          <>
                            <h3>امتیازهای مدل</h3>
                            <ul>
                              {result.classification.scores.map(
                                ([code, value]) => (
                                  <li key={code}>
                                    <bdi>{code}</bdi> · {digits(value)}
                                  </li>
                                ),
                              )}
                            </ul>
                          </>
                        )}
                        <Provenance artifact={result.classification.artifact} />
                      </>
                    ) : (
                      <Empty description="نتیجهٔ طبقه‌بندی این پردازش موجود نیست" />
                    )}
                    <p>
                      شناسهٔ سیاست{" "}
                      <bdi className="record-id">{result.policy_id}</bdi>
                    </p>
                    {result.route_reason && (
                      <p>
                        دلیل بازبینی <bdi dir="ltr">{result.route_reason}</bdi>
                      </p>
                    )}
                  </>
                )}
              </QueryState>
            </Card>
            {complaint && (
              <Card>
                <h2>شواهد شکایت انتخاب‌شده</h2>
                <QueryState
                  {...revisions}
                  empty={!evidence && !revisions.isPending}
                >
                  {() =>
                    evidence?.transcript_id === complaint.transcript_id &&
                    evidence.evidence.length > 0 ? (
                      <ul className="transcript">
                        {evidence.evidence.map((row, index) => (
                          <li key={`${row.segment_id}-${row.start_offset}`}>
                            <Button
                              type="link"
                              onClick={() => {
                                targetEvidence(complaint.id, row.segment_id);
                                seekTo(row.start_ms);
                              }}
                              aria-label={`پخش شاهد ${digits(index + 1)}`}
                            >
                              <bdi dir="ltr">{timestamp(row.start_ms)}</bdi>
                            </Button>
                            <span dir="auto">{row.text}</span>
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <Empty description="شاهد تأییدشدهٔ این نسخه در دسترس نیست" />
                    )
                  }
                </QueryState>
              </Card>
            )}
            <Card>
              <h2>شکایت‌های این پردازش</h2>
              <Paged<Complaint>
                path={endpoint(`/api/v1/calls/${callId}/complaints`, {
                  job_id: jobId,
                })}
                render={(items) => (
                  <ul className="record-list">
                    {items.map((item) => {
                      const alignment = prediction.data?.alignment?.find(
                        (row) => row.extraction_id === item.extraction_id,
                      );
                      return (
                        <li key={item.id}>
                          <Link to={`/complaints/${item.id}`}>
                            {item.title}
                          </Link>
                          {item.summary && <p dir="auto">{item.summary}</p>}
                          <Button
                            type="link"
                            aria-pressed={complaint?.id === item.id}
                            onClick={() =>
                              setComplaint(
                                complaint?.id === item.id ? null : item,
                              )
                            }
                          >
                            نمایش شواهد
                          </Button>
                          {alignment ? (
                            <details>
                              <summary>
                                {alignmentNames[alignment.source]}
                              </summary>
                              {alignment.primary && (
                                <p>
                                  مسئول پیشنهادی <bdi>{alignment.primary}</bdi>
                                </p>
                              )}
                              {alignment.supporting.length > 0 && (
                                <p>
                                  واحدهای همکار{" "}
                                  <bdi>{alignment.supporting.join(", ")}</bdi>
                                </p>
                              )}
                              {alignment.score != null && (
                                <p>امتیاز مدل {digits(alignment.score)}</p>
                              )}
                              <p>
                                {alignment.valid_evidence
                                  ? "شاهد معتبر ثبت شده"
                                  : "اعتبار شاهد تأیید نشده است"}
                              </p>
                              {alignment.scores &&
                                alignment.scores.length > 0 && (
                                  <ul>
                                    {alignment.scores.map(([code, value]) => (
                                      <li key={code}>
                                        <bdi>{code}</bdi> · {digits(value)}
                                      </li>
                                    ))}
                                  </ul>
                                )}
                              {alignment.runtime && (
                                <p>
                                  <bdi>{alignment.runtime.device}</bdi> ·{" "}
                                  <bdi>{alignment.runtime.precision}</bdi>
                                  {alignment.runtime.inference_seconds !=
                                    null && (
                                    <>
                                      {" "}
                                      ·{" "}
                                      {digits(
                                        alignment.runtime.inference_seconds,
                                      )}{" "}
                                      ثانیه
                                    </>
                                  )}
                                </p>
                              )}
                              {alignment.reason && (
                                <p>
                                  دلیل بازبینی <bdi>{alignment.reason}</bdi>
                                </p>
                              )}
                            </details>
                          ) : (
                            <p>
                              هم‌ترازی ثبت‌شده برای این شکایت در دسترس نیست.
                            </p>
                          )}
                        </li>
                      );
                    })}
                  </ul>
                )}
              />
            </Card>
          </div>
        )}
      </div>
    </>
  );
}
