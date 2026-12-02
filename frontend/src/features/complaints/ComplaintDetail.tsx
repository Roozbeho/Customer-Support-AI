import { Card, Descriptions, Empty, Tag } from "antd";
import { Link, useParams } from "react-router-dom";
import { historyPath, type HistoryResponse } from "../../api/history";
import type { components } from "../../api/generated";
import { endpoint, useApiQuery } from "../../api/queries";
import { permissions } from "../../auth/permissions";
import { useAccess } from "../../auth/SessionContext";
import { PageHeader, QueryState } from "../../components/Page";
import { digits, formatInstant } from "../../i18n/display";
import { timestamp } from "../calls/CallResults";

type Complaint = components["schemas"]["Complaint"];
type Revision = components["schemas"]["RevisionView"];

export function RevisionCard({
  revision,
  label,
}: {
  revision: Revision;
  label: string;
}) {
  return (
    <Card>
      <div className="section-heading">
        <h2>{label}</h2>
        <Tag>نسخهٔ {digits(revision.revision)}</Tag>
      </div>
      <Descriptions column={1}>
        <Descriptions.Item label="عنوان">{revision.title}</Descriptions.Item>
        {revision.requested_action && (
          <Descriptions.Item label="درخواست">
            {revision.requested_action}
          </Descriptions.Item>
        )}
        {revision.summary && (
          <Descriptions.Item label="خلاصه">
            {revision.summary}
          </Descriptions.Item>
        )}
        <Descriptions.Item label="زمان ثبت">
          {formatInstant(revision.created_at)}
        </Descriptions.Item>
        {revision.actor_id && (
          <Descriptions.Item label="شناسهٔ بازبین">
            <bdi className="record-id">{revision.actor_id}</bdi>
          </Descriptions.Item>
        )}
      </Descriptions>
      <h3>شواهد</h3>
      {revision.evidence.length ? (
        <ul className="transcript">
          {revision.evidence.map((item, index) => (
            <li key={`${item.segment_id}-${index}`}>
              <bdi dir="ltr">{timestamp(item.start_ms)}</bdi>
              <span dir="auto">{item.text}</span>
            </li>
          ))}
        </ul>
      ) : (
        <Empty
          image={Empty.PRESENTED_IMAGE_SIMPLE}
          description="شاهد تأییدشده برای این نسخه موجود نیست"
        />
      )}
    </Card>
  );
}

function ComplaintWorkspace({ complaint }: { complaint: Complaint }) {
  const { access } = useAccess();
  const grants = permissions(access);
  type Page =
    HistoryResponse<"/api/v1/complaints/{complaint_id}/revisions/page">;
  const path = "/api/v1/complaints/{complaint_id}/revisions/page";
  const ids = { complaint_id: complaint.id };
  const latest = useApiQuery<Page>(
    historyPath(path, ids, { sort: "newest", limit: 1 }),
  );
  const original = useApiQuery<Page>(
    historyPath(path, ids, { sort: "oldest", limit: 1 }),
    grants.manager,
  );
  return (
    <>
      <Card>
        <h2>{complaint.title}</h2>
        <div className="section-heading">
          {grants.manager && (
            <Link
              to={endpoint(`/calls/${complaint.call_id}`, {
                job: complaint.job_id,
                complaint: complaint.id,
                segment: latest.data?.items[0]?.evidence[0]?.segment_id,
              })}
            >
              مشاهدهٔ تماس و متن اصلی
            </Link>
          )}
          {grants.tickets && complaint.issue_id && (
            <Link to={endpoint("/tickets", { issue_id: complaint.issue_id })}>
              تیکت مرتبط
            </Link>
          )}
        </div>
      </Card>
      <QueryState {...latest} empty={latest.data?.items.length === 0}>
        {({ items: [current] }) =>
          current &&
          (grants.manager ? (
            <QueryState {...original} empty={original.data?.items.length === 0}>
              {({ items: [first] }) =>
                first && (
                  <div
                    className={
                      first.id !== current.id ? "detail-grid" : undefined
                    }
                  >
                    <RevisionCard
                      label={
                        first.id !== current.id
                          ? "نسخهٔ اولیه"
                          : "شواهد و جزئیات"
                      }
                      revision={first}
                    />
                    {first.id !== current.id && (
                      <RevisionCard
                        label="نسخهٔ بازبینی‌شده"
                        revision={current}
                      />
                    )}
                  </div>
                )
              }
            </QueryState>
          ) : (
            <RevisionCard label="شواهد و جزئیات" revision={current} />
          ))
        }
      </QueryState>
    </>
  );
}

export default function ComplaintDetail() {
  const { id } = useParams();
  const complaint = useApiQuery<Complaint>(
    `/api/v1/complaints/${encodeURIComponent(id ?? "")}`,
    Boolean(id),
  );
  return (
    <div className="page-stack">
      <PageHeader
        title="جزئیات شکایت"
        parent={{ to: "/complaints", label: "شکایت‌ها" }}
      />
      <QueryState {...complaint}>
        {(data) => <ComplaintWorkspace complaint={data} />}
      </QueryState>
    </div>
  );
}
