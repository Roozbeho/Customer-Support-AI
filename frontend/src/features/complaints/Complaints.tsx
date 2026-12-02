import { Card, Tag } from "antd";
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
import { formatInstant } from "../../i18n/display";

type Complaint = components["schemas"]["Complaint"];
type Department = components["schemas"]["Department"];
const resolutions = [
  { value: "resolved", label: "حل شده" },
  { value: "unresolved", label: "حل نشده" },
  { value: "unknown", label: "وضعیت نامشخص" },
];

export default function Complaints() {
  const [search] = useSearchParams();
  const { access } = useAccess();
  const grants = permissions(access);
  const departments = useSelector<Department>(
    "/api/v1/departments?active=true",
    grants.manager || grants.department,
  );
  const path = endpoint(
    "/api/v1/complaints",
    onlyFilters(search, [
      "call_id",
      "job_id",
      "department_id",
      "resolution",
      "created_since",
      "created_before",
      "latest_run",
    ]),
  );
  return (
    <div className="page-stack">
      <PageHeader title="شکایت‌ها" />
      <ListFilters
        filters={[
          { key: "resolution", label: "وضعیت حل", options: resolutions },
          ...(grants.manager || grants.department
            ? [
                {
                  key: "department_id",
                  label: "واحد",
                  options: departments.items.map(({ id, name }) => ({
                    label: name,
                    value: id,
                  })),
                },
              ]
            : []),
        ]}
      />
      {grants.manager ||
        (grants.department && (
          <SelectorPages query={departments} label="واحدها" />
        ))}
      <Card>
        <Paged<Complaint>
          path={path}
          key={path}
          render={(items) => (
            <ul className="record-list">
              {items.map((complaint) => (
                <li key={complaint.id}>
                  <div className="section-heading">
                    <Link to={`/complaints/${complaint.id}`}>
                      {complaint.title}
                    </Link>
                    <Tag>
                      {complaint.approved ? "تأیید شده" : "پیشنهاد اولیه"}
                    </Tag>
                  </div>
                  {complaint.summary && <p dir="auto">{complaint.summary}</p>}
                  <time dateTime={complaint.created_at}>
                    {formatInstant(complaint.created_at)}
                  </time>
                </li>
              ))}
            </ul>
          )}
        />
      </Card>
    </div>
  );
}
