import { useQueryClient } from "@tanstack/react-query";
import {
  Alert,
  Button,
  Card,
  Checkbox,
  Form,
  Input,
  Modal,
  Space,
  Tag,
} from "antd";
import { useRef, useState } from "react";
import { z } from "zod";
import { ApiFailure, describeFailure } from "../../api/client";
import type { components } from "../../api/generated";
import { endpoint, useApiQuery, workspaceQuery } from "../../api/queries";
import { permissions } from "../../auth/permissions";
import { useAccess, useSession } from "../../auth/SessionContext";
import { PageHeader, QueryState } from "../../components/Page";
import { Paged } from "../../components/Paged";
import { digits, formatInstant } from "../../i18n/display";

type Department = components["schemas"]["Department"];
type Fields = components["schemas"]["DepartmentCreate"];
type User = components["schemas"]["UserRecord"];
type Policy = components["schemas"]["Policy"];
type Audit = components["schemas"]["AuditEvent"];
const snapshotSchema = z.object({
  name: z.string().optional(),
  threshold: z.number().optional(),
  departments: z
    .array(z.object({ name: z.string(), code: z.string() }))
    .optional(),
});

function DepartmentEditor({
  initial,
  close,
}: {
  initial: Department | null;
  close: () => void;
}) {
  const { scope } = useAccess();
  const client = useQueryClient();
  const { api } = useSession();
  const [form] = Form.useForm<Fields>();
  const [busy, setBusy] = useState(false);
  const [blocked, setBlocked] = useState(false);
  const [error, setError] = useState<string>();
  const guard = useRef(false);
  const [key] = useState(() => crypto.randomUUID());
  async function submit(data: Fields) {
    if (guard.current || blocked) return;
    guard.current = true;
    setBusy(true);
    setError(undefined);
    try {
      const { code, ...fields } = data;
      await api(
        initial ? `/api/v1/departments/${initial.id}` : "/api/v1/departments",
        {
          method: initial ? "PATCH" : "POST",
          headers: {
            "Content-Type": "application/json",
            ...(initial ? {} : { "Idempotency-Key": key }),
          },
          body: JSON.stringify(
            initial
              ? { ...fields, expected_version: initial.version }
              : { code, ...fields },
          ),
        },
      );
      await client.invalidateQueries({
        ...workspaceQuery(
          scope,
          "/api/v1/departments",
          "/api/v1/dashboard",
          "/api/v1/audit-logs",
        ),
      });
      close();
    } catch (failure) {
      setError(describeFailure(failure));
      if (
        !(failure instanceof ApiFailure) ||
        [409, 429].includes(failure.status) ||
        failure.status >= 500
      ) {
        setBlocked(true);
        void client.invalidateQueries({
          ...workspaceQuery(
            scope,
            "/api/v1/departments",
            "/api/v1/dashboard",
            "/api/v1/audit-logs",
          ),
        });
      }
    } finally {
      guard.current = false;
      setBusy(false);
    }
  }
  return (
    <Modal
      title={initial ? "ویرایش واحد" : "ایجاد واحد"}
      open
      closable={!busy}
      mask={{ closable: !busy }}
      keyboard={!busy}
      onCancel={close}
      okText="ثبت"
      cancelText="انصراف"
      confirmLoading={busy}
      okButtonProps={{ disabled: blocked }}
      onOk={() => form.submit()}
    >
      {error && (
        <Alert
          showIcon
          type="error"
          title={error}
          description={
            blocked
              ? "پنجره را ببندید و آخرین وضعیت واحدها را بررسی کنید."
              : undefined
          }
        />
      )}
      <Form<Fields>
        form={form}
        layout="vertical"
        disabled={busy}
        initialValues={initial ?? { active: true }}
        onFinish={(value) => void submit(value)}
      >
        {!initial && (
          <Form.Item
            name="code"
            label="کد واحد"
            rules={[
              {
                required: true,
                pattern: /^[a-z][a-z0-9_]{1,47}$/,
                message: "کد واحد با حروف انگلیسی کوچک باشد",
              },
            ]}
          >
            <Input dir="ltr" maxLength={48} />
          </Form.Item>
        )}
        <Form.Item
          name="name"
          label="نام"
          rules={[
            { required: true, whitespace: true, message: "نام را وارد کنید" },
          ]}
        >
          <Input maxLength={240} />
        </Form.Item>
        {(
          [
            ["description", "توضیحات"],
            ["responsibilities", "مسئولیت‌ها"],
            ["routing_instructions", "راهنمای ارجاع"],
          ] as const
        ).map(([field, label]) => (
          <Form.Item
            key={field}
            name={field}
            label={label}
            rules={[
              {
                required: true,
                whitespace: true,
                message: `${label} را وارد کنید`,
              },
            ]}
          >
            <Input.TextArea rows={2} maxLength={4000} />
          </Form.Item>
        ))}
        <Form.Item name="active" valuePropName="checked">
          <Checkbox>واحد فعال است</Checkbox>
        </Form.Item>
      </Form>
    </Modal>
  );
}

function Departments() {
  const [edit, setEdit] = useState<Department | null | undefined>();
  return (
    <div className="page-stack">
      <div>
        <Button type="primary" onClick={() => setEdit(null)}>
          ایجاد واحد
        </Button>
      </div>
      <Paged<Department>
        path="/api/v1/departments"
        render={(items) => (
          <ul className="record-list">
            {items.map((item) => (
              <li key={item.id}>
                <div className="section-heading">
                  <strong>{item.name}</strong>
                  <Button onClick={() => setEdit(item)}>
                    ویرایش <span className="visually-hidden">{item.name}</span>
                  </Button>
                </div>
                <Tag>{item.active ? "فعال" : "غیرفعال"}</Tag>{" "}
                <bdi>{item.code}</bdi>
                <p dir="auto">{item.description}</p>
              </li>
            ))}
          </ul>
        )}
      />
      {edit !== undefined && (
        <DepartmentEditor initial={edit} close={() => setEdit(undefined)} />
      )}
    </div>
  );
}

function Users() {
  const [after, setAfter] = useState<string[]>([]);
  const query = useApiQuery<User[]>(
    endpoint("/api/v1/users", { after: after.at(-1) }),
  );
  const departments = useApiQuery<{ items: Department[] }>(
    "/api/v1/departments?limit=100",
  );
  return (
    <>
      <p>ایجاد حساب و تغییر نقش از مسیر مدیریت هویت سازمان انجام می‌شود.</p>
      <QueryState {...query} empty={query.data?.length === 0}>
        {(users) => (
          <>
            <ul className="record-list">
              {users.map((user) => (
                <li key={user.id}>
                  <div className="section-heading">
                    <strong>{user.display_name ?? "کاربر"}</strong>
                    <Tag>{user.active ? "فعال" : "غیرفعال"}</Tag>
                  </div>
                  <bdi className="record-id">{user.id}</bdi>
                  <dl className="admin-dl">
                    <dt>نقش‌ها</dt>
                    <dd>
                      {user.roles.length ? (
                        <bdi>{user.roles.join(", ")}</bdi>
                      ) : (
                        "بدون نقش"
                      )}
                    </dd>
                    <dt>واحدها</dt>
                    <dd>
                      {user.departments
                        .map(
                          (id) =>
                            departments.data?.items.find(
                              (item) => item.id === id,
                            )?.name ?? id,
                        )
                        .join("، ") || "بدون واحد"}
                    </dd>
                    <dt>دسترسی منبع</dt>
                    <dd>
                      {user.sources.length ? (
                        <bdi className="record-id">
                          {user.sources.join(", ")}
                        </bdi>
                      ) : (
                        "بدون دسترسی منبع"
                      )}
                    </dd>
                  </dl>
                </li>
              ))}
            </ul>
            <Space className="pagination">
              <Button
                disabled={!after.length}
                onClick={() => setAfter(after.slice(0, -1))}
              >
                صفحهٔ قبل
              </Button>
              <Button
                disabled={users.length !== 25}
                onClick={() => {
                  const last = users.at(-1);
                  if (last) setAfter([...after, last.id]);
                }}
              >
                صفحهٔ بعد
              </Button>
            </Space>
          </>
        )}
      </QueryState>
      {query.data?.length === 0 && after.length > 0 && (
        <Button onClick={() => setAfter(after.slice(0, -1))}>صفحهٔ قبل</Button>
      )}
    </>
  );
}

function Policies() {
  return (
    <Paged<Policy>
      path="/api/v1/routing-policies"
      render={(items) => (
        <ul className="record-list">
          {items.map((item) => {
            const parsed = snapshotSchema.safeParse(item.snapshot);
            const snapshot = parsed.success ? parsed.data : undefined;
            return (
              <li key={item.id}>
                <div className="section-heading">
                  <strong>
                    {snapshot?.name ?? `سیاست ${digits(item.revision)}`}
                  </strong>
                  <Tag>{item.active ? "فعال" : "غیرفعال"}</Tag>
                </div>
                <p>
                  نسخهٔ {digits(item.revision)} ·{" "}
                  {formatInstant(item.created_at)}
                </p>
                {snapshot?.threshold != null && (
                  <p>آستانهٔ ارجاع خودکار {digits(snapshot.threshold)}</p>
                )}
                <Space wrap>
                  {snapshot?.departments?.map((row) => (
                    <Tag key={row.code}>{row.name}</Tag>
                  ))}
                </Space>
              </li>
            );
          })}
        </ul>
      )}
    />
  );
}

function AuditLog() {
  const [action, setAction] = useState("");
  const [filter, setFilter] = useState("");
  const path = endpoint("/api/v1/audit-logs", { action: filter });
  return (
    <>
      <form
        className="audit-filter"
        onSubmit={(event) => {
          event.preventDefault();
          setFilter(action.trim());
        }}
      >
        <label htmlFor="audit-action">کد رویداد</label>
        <Input
          id="audit-action"
          dir="ltr"
          maxLength={96}
          value={action}
          onChange={(event) => setAction(event.target.value)}
        />
        <Button htmlType="submit">جست‌وجو</Button>
      </form>
      <Paged<Audit>
        key={path}
        path={path}
        render={(items) => (
          <ul className="record-list">
            {items.map((item) => (
              <li key={item.id}>
                <div className="section-heading">
                  <strong>
                    <bdi>{item.action}</bdi>
                  </strong>
                  <time dateTime={item.created_at}>
                    {formatInstant(item.created_at)}
                  </time>
                </div>
                <dl className="admin-dl">
                  <dt>منبع</dt>
                  <dd>
                    <bdi>{item.resource_type}</bdi>{" "}
                    <bdi className="record-id">{item.resource_id}</bdi>
                  </dd>
                  {item.actor_id && (
                    <>
                      <dt>کاربر</dt>
                      <dd>
                        <bdi className="record-id">{item.actor_id}</bdi>
                      </dd>
                    </>
                  )}
                  {item.correlation_id && (
                    <>
                      <dt>شناسهٔ درخواست</dt>
                      <dd>
                        <bdi className="record-id">{item.correlation_id}</bdi>
                      </dd>
                    </>
                  )}
                </dl>
              </li>
            ))}
          </ul>
        )}
      />
    </>
  );
}

export default function Admin() {
  const { access } = useAccess();
  const grants = permissions(access);
  const [section, setSection] = useState<string>();
  const items = [
    ...(grants.manager
      ? [
          { key: "departments", label: "واحدها", children: <Departments /> },
          { key: "policies", label: "سیاست‌های ارجاع", children: <Policies /> },
        ]
      : []),
    ...(grants.admin
      ? [{ key: "users", label: "کاربران", children: <Users /> }]
      : []),
    { key: "audit", label: "رویدادهای حسابرسی", children: <AuditLog /> },
  ];
  const selected = items.find(({ key }) => key === section) ?? items[0]!;
  return (
    <div className="page-stack">
      <PageHeader title="مدیریت" />
      <Card>
        <nav aria-label="بخش‌های مدیریت" className="admin-sections">
          {items.map(({ key, label }) => (
            <Button
              key={key}
              type={key === selected.key ? "primary" : "default"}
              aria-pressed={key === selected.key}
              onClick={() => setSection(key)}
            >
              {label}
            </Button>
          ))}
        </nav>
        <section key={selected.key} aria-label={selected.label}>
          {selected.children}
        </section>
      </Card>
    </div>
  );
}
