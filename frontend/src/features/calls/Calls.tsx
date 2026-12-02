import { useSelector } from "../../api/selector";
import { SelectorPages } from "../../components/SelectorPages";
import { UploadOutlined } from "@ant-design/icons";
import { Button, Card, Form, Input, Select, Table } from "antd";
import { Link, useSearchParams } from "react-router-dom";
import type { components } from "../../api/generated";
import { endpoint } from "../../api/queries";
import { useAccess } from "../../auth/SessionContext";
import { permissions } from "../../auth/permissions";
import { GregorianDate, dateRule } from "../../components/GregorianDate";
import { PageHeader } from "../../components/Page";
import { Paged } from "../../components/Paged";
import { Status } from "../../components/Status";
import {
  formatInstant,
  nextDay,
  statusLabel,
  tehranInstant,
} from "../../i18n/display";

type Call = components["schemas"]["Call"];
type Customer = components["schemas"]["Customer"];
type Department = components["schemas"]["Department"];
const states = [
  "QUEUED",
  "PROCESSING",
  "NEEDS_REVIEW",
  "COMPLETED",
  "FAILED",
  "CANCELLED",
];
const uuid = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i;

function tehranDate(value: string) {
  const instant = new Date(value);
  return Number.isNaN(instant.valueOf())
    ? ""
    : new Intl.DateTimeFormat("sv-SE", {
        timeZone: "Asia/Tehran",
        dateStyle: "short",
      }).format(instant);
}

type Filters = {
  call_id?: string;
  source_id?: string;
  department_id?: string;
  customer_id?: string;
  state?: string;
  sort?: string;
  first?: string;
  last?: string;
  since?: string;
  before?: string;
};

export default function Calls() {
  const { access } = useAccess();
  const { manager } = permissions(access);
  const [search, setSearch] = useSearchParams();
  const departments = useSelector<Department>(
    "/api/v1/departments?active=true",
    manager,
  );
  const customers = useSelector<Customer>("/api/v1/customers", manager);
  const filterKeys = [
    "call_id",
    "source_id",
    "department_id",
    "customer_id",
    "state",
    "sort",
    "since",
    "before",
  ];
  const filters = Object.fromEntries(
    filterKeys.map((key) => [key, search.get(key) ?? undefined]),
  );
  const path = endpoint("/api/v1/calls", filters);

  const cohortFirst =
    search.get("first") ??
    (filters.since ? tehranDate(filters.since) : undefined);
  const cohortLast =
    search.get("last") ??
    (filters.before && tehranDate(filters.before)
      ? nextDay(tehranDate(filters.before), -1)
      : undefined);

  function save(values: Filters) {
    const next = new URLSearchParams();
    for (const key of [
      "call_id",
      "source_id",
      "department_id",
      "customer_id",
      "state",
      "sort",
    ] as const) {
      if (values[key]) next.set(key, values[key].trim());
    }
    if (values.first) {
      next.set("first", values.first);
      next.set(
        "since",
        values.first === cohortFirst && filters.since
          ? filters.since
          : tehranInstant(values.first),
      );
    }
    if (values.last) {
      next.set("last", values.last);
      next.set(
        "before",
        values.last === cohortLast && filters.before
          ? filters.before
          : tehranInstant(nextDay(values.last)),
      );
    }
    setSearch(next);
  }

  return (
    <div className="page-stack">
      <PageHeader
        title="تماس‌ها"
        actions={
          manager && (
            <Link className="primary-link" to="/calls/new">
              <UploadOutlined aria-hidden="true" /> بارگذاری تماس
            </Link>
          )
        }
      />
      <Card>
        <Form<Filters>
          key={search.toString()}
          layout="vertical"
          className="filters"
          initialValues={{
            ...filters,
            first: cohortFirst,
            last: cohortLast,
          }}
          onFinish={save}
        >
          <Form.Item
            name="call_id"
            label="شناسهٔ تماس"
            rules={[{ pattern: uuid, message: "شناسهٔ کامل تماس را وارد کنید" }]}
          >
            <Input dir="ltr" allowClear />
          </Form.Item>
          <Form.Item
            name="source_id"
            label="شناسهٔ منبع"
            rules={[{ pattern: uuid, message: "شناسهٔ کامل منبع را وارد کنید" }]}
          >
            <Input dir="ltr" allowClear />
          </Form.Item>
          {manager && (
            <Form.Item name="state" label="وضعیت پردازش">
              <Select
                allowClear
                options={states.map((value) => ({
                  value,
                  label: statusLabel(value),
                }))}
              />
            </Form.Item>
          )}
          {manager && (
            <Form.Item name="department_id" label="واحد">
              <Select
                allowClear
                loading={departments.isPending}
                options={departments.items.map(({ id, name }) => ({
                  value: id,
                  label: name,
                }))}
              />
            </Form.Item>
          )}
          {manager && (
            <Form.Item name="customer_id" label="مشتری">
              <Select
                allowClear
                loading={customers.isPending}
                options={customers.items.map(({ id, display_name }) => ({
                  value: id,
                  label: display_name,
                }))}
              />
            </Form.Item>
          )}
          <Form.Item
            name="first"
            label="ضبط از تاریخ میلادی"
            rules={[dateRule]}
          >
            <GregorianDate />
          </Form.Item>
          <Form.Item name="last" label="ضبط تا تاریخ میلادی" rules={[dateRule]}>
            <GregorianDate />
          </Form.Item>
          <Form.Item name="sort" label="ترتیب ثبت">
            <Select
              allowClear
              placeholder="جدیدترین ابتدا"
              options={[
                { value: "newest", label: "جدیدترین ابتدا" },
                { value: "oldest", label: "قدیمی‌ترین ابتدا" },
              ]}
            />
          </Form.Item>
          <Form.Item className="filter-submit">
            <Button type="primary" htmlType="submit">
              جست‌وجو
            </Button>
          </Form.Item>
          {search.size > 0 && (
            <Form.Item className="filter-submit">
              <Button type="link" onClick={() => setSearch({})}>
                حذف فیلترها
              </Button>
            </Form.Item>
          )}
        </Form>
        {manager && <SelectorPages query={departments} label="واحدها" />}
        {manager && <SelectorPages query={customers} label="مشتریان" />}
      </Card>
      <Card>
        <Paged<Call>
          key={path}
          path={path}
          render={(items) => (
            <Table
              rowKey="id"
              pagination={false}
              scroll={{ x: "max-content" }}
              dataSource={items}
              columns={[
                {
                  title: "شناسهٔ تماس",
                  dataIndex: "id",
                  render: (id: string) =>
                    manager ? (
                      <Link to={`/calls/${id}`}>
                        <bdi dir="ltr">{id}</bdi>
                      </Link>
                    ) : (
                      <bdi dir="ltr">{id}</bdi>
                    ),
                },
                {
                  title: "زمان ضبط",
                  dataIndex: "recorded_at",
                  render: (value: string) => formatInstant(value),
                },
                {
                  title: "منبع",
                  dataIndex: "source_id",
                  render: (value: string) => <bdi dir="ltr">{value}</bdi>,
                },
                ...(manager
                  ? [
                      {
                        title: "آخرین پردازش",
                        render: (_: unknown, row: Call) =>
                          row.latest_job ? (
                            <Status state={row.latest_job.state} />
                          ) : (
                            "در دسترس نیست"
                          ),
                      },
                    ]
                  : []),
              ]}
            />
          )}
        />
      </Card>
    </div>
  );
}
