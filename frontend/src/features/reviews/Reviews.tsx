import { Card } from "antd";
import { Link, useSearchParams } from "react-router-dom";
import { useSelector } from "../../api/selector";
import { SelectorPages } from "../../components/SelectorPages";
import type { components } from "../../api/generated";
import { endpoint } from "../../api/queries";
import { permissions } from "../../auth/permissions";
import { useAccess } from "../../auth/SessionContext";
import { ListFilters, onlyFilters } from "../../components/ListFilters";
import { PageHeader } from "../../components/Page";
import { Paged } from "../../components/Paged";
import { Status } from "../../components/Status";
import { formatInstant, statusLabel } from "../../i18n/display";

type Review = components["schemas"]["Review"];
type Department = components["schemas"]["Department"];
export const reviewReasons: Record<string, string> = {
  reprocess: "پردازش دوباره",
  invalid_evidence: "شاهد نامعتبر",
  decision_review: "نیازمند بررسی تصمیم مدل",
  low_confidence: "امتیاز پایین مدل",
  unmapped: "واحد مسئول نامشخص",
  missing_department_score: "امتیاز واحد در دسترس نیست",
  resolved: "موضوع حل‌شده",
  alignment_review: "نیازمند بررسی هم‌ترازی",
  alignment_uncertain: "هم‌ترازی نامطمئن",
  candidate_uncertain: "شکایت نامطمئن",
  no_speech: "گفتار شناسایی نشد",
  branch_disagreement: "اختلاف استخراج و طبقه‌بندی",
};

export default function Reviews() {
  const [search] = useSearchParams();
  const { access } = useAccess();
  const manager = permissions(access).manager;
  const departments = useSelector<Department>(
    "/api/v1/departments?active=true",
    manager,
  );
  const path = endpoint(
    "/api/v1/reviews",
    onlyFilters(search, [
      "job_id",
      "state",
      "reason_code",
      "department_id",
      "created_since",
      "created_before",
    ]),
  );
  return (
    <div className="page-stack">
      <PageHeader title="صف بازبینی" />
      <ListFilters
        filters={[
          ...(manager
            ? [
                {
                  key: "state",
                  label: "وضعیت",
                  options: ["OPEN", "APPROVED", "CORRECTED", "REJECTED"].map(
                    (value) => ({ value, label: statusLabel(value) }),
                  ),
                },
              ]
            : []),
          ...(manager
            ? [
                {
                  key: "department_id",
                  label: "واحد",
                  options: departments.items.map(({ id, name }) => ({
                    value: id,
                    label: name,
                  })),
                },
              ]
            : []),
          {
            key: "reason_code",
            label: "دلیل",
            options: Object.entries(reviewReasons).map(([value, label]) => ({
              value,
              label,
            })),
          },
        ]}
      />
      {manager && <SelectorPages query={departments} label="واحدها" />}
      <Card>
        <Paged<Review>
          key={path}
          path={path}
          render={(items) => (
            <ul className="record-list">
              {items.map((item) => (
                <li key={item.id}>
                  <div className="section-heading">
                    <Link to={`/reviews/${item.id}`}>
                      {reviewReasons[item.reason_code] ?? "بازبینی پردازش"}
                    </Link>
                    <Status state={item.state} />
                  </div>
                  <time dateTime={item.created_at}>
                    {formatInstant(item.created_at)}
                  </time>
                  {manager && (
                    <span className="secondary-inline">
                      {item.reviewer_id ? "بازبین تعیین شده" : "بدون بازبین"}
                    </span>
                  )}
                </li>
              ))}
            </ul>
          )}
        />
      </Card>
    </div>
  );
}
