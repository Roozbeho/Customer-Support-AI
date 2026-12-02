import {
  AudioOutlined,
  AuditOutlined,
  FileTextOutlined,
  InboxOutlined,
} from "@ant-design/icons";
import { Button, Card, Empty, Form, Select, Table } from "antd";
import { lazy, Suspense } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useSelector } from "../../api/selector";
import { SelectorPages } from "../../components/SelectorPages";
import type { components } from "../../api/generated";
import { endpoint, useApiQuery } from "../../api/queries";
import { useAccess } from "../../auth/SessionContext";
import { permissions } from "../../auth/permissions";
import { GregorianDate, dateRule } from "../../components/GregorianDate";
import { PageHeader, QueryState } from "../../components/Page";
import { Status } from "../../components/Status";
import {
  defaultDateRange,
  digits,
  formatDay,
  statusLabel,
} from "../../i18n/display";

type DashboardData = components["schemas"]["Dashboard"];
type Department = components["schemas"]["Department"];
const Trend = lazy(() => import("./Trend"));
type Dates = { date_from: string; date_to: string; department_id?: string };

function OverviewFilters({
  dates,
  save,
}: {
  dates: Dates;
  save: (values: Dates) => void;
}) {
  const departments = useSelector<Department>(
    "/api/v1/departments?active=true",
  );
  return (
    <Form
      className="filters"
      layout="vertical"
      initialValues={dates}
      onFinish={save}
    >
      <Form.Item
        label="از تاریخ میلادی"
        name="date_from"
        rules={[
          { required: true, message: "تاریخ شروع را وارد کنید" },
          dateRule,
        ]}
      >
        <GregorianDate />
      </Form.Item>
      <Form.Item
        label="تا تاریخ میلادی"
        name="date_to"
        rules={[
          { required: true, message: "تاریخ پایان را وارد کنید" },
          dateRule,
        ]}
      >
        <GregorianDate />
      </Form.Item>
      <Form.Item label="واحد" name="department_id">
        <Select
          allowClear
          placeholder="همهٔ واحدهای مجاز"
          loading={departments.isPending}
          options={departments.items.map(({ id, name }) => ({
            value: id,
            label: name,
          }))}
        />
      </Form.Item>
      <SelectorPages query={departments} label="واحدها" />
      <Form.Item className="filter-submit">
        <Button type="primary" htmlType="submit">
          اعمال فیلتر
        </Button>
      </Form.Item>
    </Form>
  );
}

function Overview({
  data,
  department,
  departmentId,
  analysis,
}: {
  data: DashboardData;
  department: boolean;
  departmentId?: string;
  analysis: boolean;
}) {
  const created = {
    created_since: data.window_from,
    created_before: data.window_before,
  };
  const filter = { ...created, department_id: departmentId };
  const calls = {
    since: data.window_from,
    before: data.window_before,
    department_id: departmentId,
  };
  const t = data.tickets;
  const items = [
    ...(data.calls
      ? [
          {
            icon: <AudioOutlined />,
            label: "تماس‌ها",
            count: data.calls.total,
            href: endpoint("/calls", calls),
          },
        ]
      : []),
    ...(data.complaints
      ? [
          {
            icon: <FileTextOutlined />,
            label: "شکایت‌های آخرین پردازش",
            count: data.complaints.total,
            href: endpoint("/complaints", { ...filter, latest_run: "true" }),
          },
        ]
      : []),
    {
      icon: <InboxOutlined />,
      label: "تیکت‌ها",
      count: t.total,
      href: endpoint("/tickets", filter),
    },
    ...(data.reviews
      ? [
          {
            icon: <AuditOutlined />,
            label: "بازبینی‌های باز",
            count: data.reviews.states.OPEN ?? 0,
            href: endpoint("/reviews", { ...filter, state: "OPEN" }),
          },
        ]
      : []),
    ...(department
      ? [
          {
            icon: <InboxOutlined />,
            label: "واگذار شده به من",
            count: data.my_tickets,
            href: endpoint("/tickets", { ...filter, assignment: "mine" }),
          },
          {
            icon: <InboxOutlined />,
            label: "بدون مسئول",
            count: data.unassigned_tickets,
            href: endpoint("/tickets", { ...filter, assignment: "unassigned" }),
          },
        ]
      : []),
  ];
  const trend = data.calls ?? data.tickets;
  return (
    <>
      <p className="date-caption">
        {formatDay(data.date_from)} تا {formatDay(data.date_to)}، به وقت تهران
      </p>
      <div className="metric-grid">
        {items.map((item) => (
          <Link className="metric-card" key={item.label} to={item.href}>
            <span className="metric-icon">{item.icon}</span>
            <span>{item.label}</span>
            <strong>{digits(item.count)}</strong>
          </Link>
        ))}
      </div>
      <div className="detail-grid">
        <Card>
          <h2>{data.calls ? "روند دریافت تماس‌ها" : "روند ثبت تیکت‌ها"}</h2>
          {trend.total ? (
            <Suspense fallback={<div role="status">در حال بارگیری نمودار</div>}>
              <Trend points={trend.daily} />
            </Suspense>
          ) : (
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description="در این بازه داده‌ای ثبت نشده است"
            />
          )}
          <details>
            <summary>جدول روزانه</summary>
            <Table
              rowKey="day"
              pagination={false}
              size="small"
              dataSource={trend.daily}
              columns={[
                {
                  title: "تاریخ",
                  dataIndex: "day",
                  render: (day: string) => formatDay(day),
                },
                {
                  title: "تعداد",
                  dataIndex: "count",
                  render: (count: number) => digits(count),
                },
              ]}
            />
          </details>
        </Card>
        <Card>
          <h2>وضعیت فعلی تیکت‌ها</h2>
          {t.total ? (
            <ul className="distribution">
              {Object.entries(t.states).map(([state, count]) => (
                <li key={state}>
                  <Link to={endpoint("/tickets", { ...filter, state })}>
                    <Status state={state} />
                    <strong aria-label={`${digits(count)} تیکت`}>
                      {digits(count)}
                    </strong>
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description="تیکتی در این بازه نیست"
            />
          )}
          {data.calls && Object.keys(data.calls.states).length > 0 && (
            <details>
              <summary>وضعیت پردازش تماس‌ها</summary>
              <ul className="distribution">
                {Object.entries(data.calls.states).map(([state, count]) => (
                  <li key={state}>
                    <Link to={endpoint("/calls", { ...calls, state })}>
                      {statusLabel(state)} <strong>{digits(count)}</strong>
                    </Link>
                  </li>
                ))}
              </ul>
            </details>
          )}
        </Card>
      </div>
      {(analysis || department || data.workload.length > 0) && (
        <Card>
          <h2>توزیع تیکت‌ها میان واحدها</h2>
          <Table
            rowKey="department_id"
            pagination={false}
            dataSource={data.workload}
            scroll={{ x: "max-content" }}
            locale={{ emptyText: "موردی پیدا نشد" }}
            columns={[
              { title: "واحد", dataIndex: "name" },
              {
                title: "مسئول اصلی",
                render: (_, row) => (
                  <Link
                    to={endpoint("/tickets", {
                      ...created,
                      department_id: row.department_id,
                      department_role: "primary",
                    })}
                  >
                    {digits(row.primary)}
                  </Link>
                ),
              },
              ...(department
                ? [
                    {
                      title: "همکار",
                      render: (
                        _: unknown,
                        row: DashboardData["workload"][number],
                      ) => (
                        <Link
                          to={endpoint("/tickets", {
                            ...created,
                            department_id: row.department_id,
                            department_role: "supporting",
                          })}
                        >
                          {digits(row.supporting)}
                        </Link>
                      ),
                    },
                  ]
                : []),
            ]}
          />
        </Card>
      )}
      <p className="date-caption">
        بازه بر اساس زمان ضبط تماس و زمان ایجاد شکایت، تیکت و بازبینی است. شمارش
        تیکت‌ها وضعیت و واگذاری فعلی را نشان می‌دهد.
      </p>
    </>
  );
}

export default function Dashboard({
  mode = "home",
}: {
  mode?: "home" | "analysis" | "department";
}) {
  const [search, setSearch] = useSearchParams();
  const { access } = useAccess();
  const defaults = defaultDateRange();
  const dates: Dates = {
    date_from: search.get("date_from") || defaults.date_from,
    date_to: search.get("date_to") || defaults.date_to,
    department_id: search.get("department_id") ?? undefined,
  };
  const query = useApiQuery<DashboardData>(
    endpoint("/api/v1/dashboard", dates),
  );
  return (
    <div className="page-stack">
      <PageHeader
        title={
          mode === "analysis"
            ? "آمار و روندها"
            : mode === "department"
              ? "صف واحد"
              : "نمای کلی"
        }
      />
      <Card>
        <OverviewFilters
          key={search.toString()}
          dates={dates}
          save={(values) =>
            setSearch(
              Object.entries(values).filter(
                (entry): entry is [string, string] =>
                  typeof entry[1] === "string",
              ),
            )
          }
        />
      </Card>
      <QueryState {...query}>
        {(data) => (
          <Overview
            data={data}
            department={
              permissions(access).department && !permissions(access).manager
            }
            departmentId={dates.department_id}
            analysis={mode === "analysis"}
          />
        )}
      </QueryState>
    </div>
  );
}
