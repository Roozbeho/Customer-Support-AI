import { Card, Tag } from "antd";
import { Link, useSearchParams } from "react-router-dom";
import { useSelector } from "../../api/selector";
import { SelectorPages } from "../../components/SelectorPages";
import type { components } from "../../api/generated";
import { endpoint } from "../../api/queries";
import { ListFilters, onlyFilters } from "../../components/ListFilters";
import { PageHeader } from "../../components/Page";
import { Paged } from "../../components/Paged";
import { Status } from "../../components/Status";
import { digits, formatInstant, statusLabel } from "../../i18n/display";

type Ticket = components["schemas"]["Ticket"];
type Department = components["schemas"]["Department"];
const states = [
  "OPEN",
  "ASSIGNED",
  "IN_PROGRESS",
  "WAITING_FOR_CUSTOMER",
  "RESOLVED",
  "CLOSED",
  "REJECTED",
];

export default function Tickets() {
  const [search] = useSearchParams();
  const departments = useSelector<Department>(
    "/api/v1/departments?active=true",
  );
  const path = endpoint(
    "/api/v1/tickets",
    onlyFilters(search, [
      "number",
      "issue_id",
      "state",
      "department_id",
      "department_role",
      "priority",
      "created_since",
      "created_before",
      "assignment",
      "call_id",
    ]),
  );
  return (
    <div className="page-stack">
      <PageHeader title="تیکت‌ها" />
      <ListFilters
        filters={[
          {
            key: "number",
            label: "شمارهٔ تیکت",
            direction: "ltr",
            pattern: /^\d{1,15}$/,
          },
          {
            key: "state",
            label: "وضعیت",
            options: states.map((value) => ({
              value,
              label: statusLabel(value),
            })),
          },
          {
            key: "department_id",
            label: "واحد",
            options: departments.items.map(({ id, name }) => ({
              label: name,
              value: id,
            })),
          },
          {
            key: "department_role",
            label: "نقش واحد",
            dependsOn: "department_id",
            options: [
              { value: "primary", label: "اصلی" },
              { value: "supporting", label: "همکار" },
              { value: "any", label: "همه" },
            ],
          },
          {
            key: "priority",
            label: "اولویت",
            options: [1, 2, 3, 4, 5].map((value) => ({
              value: String(value),
              label: digits(value),
            })),
          },
          {
            key: "assignment",
            label: "واگذاری",
            options: [
              { value: "all", label: "همه" },
              { value: "mine", label: "واگذار شده به من" },
              { value: "unassigned", label: "بدون مسئول" },
            ],
          },
        ]}
      />
      <SelectorPages query={departments} label="واحدها" />
      <Card>
        <Paged<Ticket>
          key={path}
          path={path}
          render={(items) => (
            <ul className="record-list">
              {items.map((ticket) => (
                <li key={ticket.id}>
                  <div className="section-heading">
                    <Link to={`/tickets/${ticket.id}`}>
                      تیکت {digits(ticket.number)}
                    </Link>
                    <Status state={ticket.state} />
                  </div>
                  <Tag>اولویت {digits(ticket.priority)}</Tag>
                  <span>
                    {ticket.assignee_id ? "مسئول تعیین شده" : "بدون مسئول"}
                  </span>
                  <time
                    className="secondary-inline"
                    dateTime={ticket.created_at}
                  >
                    {formatInstant(ticket.created_at)}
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
