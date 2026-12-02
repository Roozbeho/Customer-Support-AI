import { useSelector } from "../../api/selector";
import { SelectorPages } from "../../components/SelectorPages";
import { useQueryClient } from "@tanstack/react-query";
import {
  Button,
  Card,
  Descriptions,
  InputNumber,
  Select,
  Space,
  Tag,
} from "antd";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { historyPath, type HistoryResponse } from "../../api/history";
import { Paged } from "../../components/Paged";
import type { components } from "../../api/generated";
import { endpoint, useApiQuery, workspaceQuery } from "../../api/queries";
import { permissions } from "../../auth/permissions";
import { useAccess, useSession } from "../../auth/SessionContext";
import { CommandDialog } from "../../components/CommandDialog";
import { PageHeader, QueryState } from "../../components/Page";
import { Status } from "../../components/Status";
import { digits, formatInstant, statusLabel } from "../../i18n/display";

type Workspace = HistoryResponse<"/api/v1/tickets/{ticket_id}/workspace">;
type Assignee = components["schemas"]["AssigneeChoice"];
type Department = components["schemas"]["Department"];
type Action = "assign" | "update" | "transition";
function History({ id }: { id: string }) {
  const operation = "/api/v1/tickets/{ticket_id}/history/page";
  type Item = HistoryResponse<typeof operation>["items"][number];
  return (
    <Card>
      <h2>تاریخچهٔ تیکت</h2>
      <Paged<Item>
        path={historyPath(operation, { ticket_id: id })}
        render={(rows) => (
          <ul className="record-list">
            {rows.map((event) => (
              <li key={event.id}>
                <Status state={event.state} />
                <time dateTime={event.created_at}>
                  {formatInstant(event.created_at)}
                </time>
                {event.reason && <p dir="auto">{event.reason}</p>}
              </li>
            ))}
          </ul>
        )}
      />
    </Card>
  );
}

function TicketActions({
  workspace,
  action,
  close,
}: {
  workspace: Workspace;
  action: Action;
  close: () => void;
}) {
  const { api } = useSession();
  const { scope } = useAccess();
  const cache = useQueryClient();
  const ticket = workspace.ticket;
  const path = `/api/v1/tickets/${ticket.id}`;
  const assignees = useSelector<Assignee>(
    `${path}/eligible-assignees`,
    action === "assign",
    "after",
  );
  const departments = useSelector<Department>(
    "/api/v1/departments?active=true",
    action === "update",
  );
  const [assignee, setAssignee] = useState(ticket.assignee_id ?? "unassigned");
  const [priority, setPriority] = useState(ticket.priority);
  const [primary, setPrimary] = useState(
    workspace.departments.find((item) => item.role === "PRIMARY")?.code,
  );
  const [supporting, setSupporting] = useState(
    workspace.departments
      .filter((item) => item.role === "SUPPORTING")
      .map((item) => item.code),
  );
  const [state, setState] =
    useState<Workspace["allowed_transitions"][number]>();
  const departmentOptions = departments.items.map(({ code, name }) => ({
    value: code,
    label: name,
  }));
  const choices = [
    { label: "بدون مسئول", value: "unassigned" },
    ...(assignees.items.map(({ id, display_name }) => ({
      value: id,
      label: display_name ?? id,
    })) ?? []),
  ];
  const slash = action === "update" ? "" : `/${action}`;
  const selectedAssignee = assignee === "unassigned" ? null : assignee;
  const assignmentChanged = selectedAssignee !== ticket.assignee_id;
  const initialPrimary = workspace.departments.find(
    (item) => item.role === "PRIMARY",
  )?.code;
  const initialSupporting = workspace.departments
    .filter((item) => item.role === "SUPPORTING")
    .map((item) => item.code);
  const routeChanged =
    primary !== initialPrimary ||
    [...supporting].sort().join() !== [...initialSupporting].sort().join();
  const updateAllowed =
    (!routeChanged || Boolean(primary && !supporting.includes(primary))) &&
    (routeChanged || priority !== ticket.priority);
  const ready =
    action === "transition"
      ? Boolean(state)
      : action === "assign"
        ? assignmentChanged &&
          (selectedAssignee === null ||
            choices.some((option) => option.value === selectedAssignee))
        : updateAllowed;
  const title =
    action === "assign"
      ? "واگذاری تیکت"
      : action === "transition"
        ? "تغییر وضعیت تیکت"
        : "ویرایش اولویت و واحدها";

  async function refresh() {
    await cache.invalidateQueries({
      ...workspaceQuery(
        scope,
        "/api/v1/tickets",
        "/api/v1/complaints",
        "/api/v1/dashboard",
      ),
      refetchType: "active",
    });
  }
  return (
    <CommandDialog
      title={title}
      ready={ready}
      onClose={close}
      onConflict={refresh}
      fields={
        <div className="dialog-fields">
          {action === "assign" && (
            <label>
              مسئول{" "}
              <Select
                aria-label="مسئول"
                value={assignee}
                onChange={setAssignee}
                loading={assignees.isPending}
                options={choices}
              />
            </label>
          )}
          {action === "transition" && (
            <label>
              وضعیت جدید{" "}
              <Select
                aria-label="وضعیت جدید"
                value={state}
                onChange={setState}
                options={workspace.allowed_transitions.map((value) => ({
                  value,
                  label: statusLabel(value),
                }))}
              />
            </label>
          )}
          {action === "update" && (
            <>
              <label>
                اولویت{" "}
                <InputNumber
                  aria-label="اولویت"
                  value={priority}
                  min={1}
                  max={5}
                  onChange={(value) => {
                    if (typeof value === "number") setPriority(value);
                  }}
                />
              </label>
              <label>
                واحد اصلی{" "}
                <Select
                  aria-label="واحد اصلی"
                  value={primary}
                  onChange={setPrimary}
                  loading={departments.isPending}
                  options={departmentOptions}
                />
              </label>
              <label>
                واحدهای همکار{" "}
                <Select
                  aria-label="واحدهای همکار"
                  mode="multiple"
                  value={supporting}
                  onChange={setSupporting}
                  loading={departments.isPending}
                  options={departmentOptions}
                />
              </label>
            </>
          )}
          {action === "assign" && <SelectorPages query={assignees} />}
          {action === "update" && <SelectorPages query={departments} />}
        </div>
      }
      confirm={async (reason, key) => {
        const body = {
          expected_version: ticket.version,
          reason,
          ...(action === "assign"
            ? { assignee_id: selectedAssignee }
            : action === "transition"
              ? { state }
              : {
                  ...(priority !== ticket.priority ? { priority } : {}),
                  ...(routeChanged ? { primary, supporting } : {}),
                }),
        };
        await api(`${path}${slash}`, {
          method: action === "update" ? "PATCH" : "POST",
          headers: {
            "Content-Type": "application/json",
            ...(action === "update" ? {} : { "Idempotency-Key": key }),
          },
          body: JSON.stringify(body),
        });
        await refresh();
      }}
    />
  );
}

function TicketContent({ workspace }: { workspace: Workspace }) {
  const [action, setAction] = useState<Action>();
  const [confirmedVersion, setConfirmedVersion] = useState<number>();
  const { access } = useAccess();
  const manager = permissions(access).manager;
  const ticket = workspace.ticket;
  const allowed = {
    assign: workspace.can_assign,
    transition: workspace.allowed_transitions.length > 0,
    update: workspace.can_edit,
  };
  return (
    <>
      <Card>
        <div className="section-heading">
          <h2>تیکت {digits(ticket.number)}</h2>
          <Status state={ticket.state} />
        </div>
        <Descriptions column={{ xs: 1, sm: 2 }}>
          <Descriptions.Item label="اولویت">
            {digits(ticket.priority)}
          </Descriptions.Item>
          <Descriptions.Item label="مسئول">
            {workspace.assignee?.display_name ??
              (ticket.assignee_id ? "مسئول تعیین شده" : "بدون مسئول")}
          </Descriptions.Item>
          <Descriptions.Item label="ایجاد">
            {formatInstant(ticket.created_at)}
          </Descriptions.Item>
          <Descriptions.Item label="آخرین تغییر">
            {formatInstant(ticket.updated_at)}
          </Descriptions.Item>
        </Descriptions>
        <Space wrap>
          {workspace.departments.map((dept) => (
            <Tag key={dept.id}>
              {dept.name} · {dept.role === "PRIMARY" ? "اصلی" : "همکار"}
            </Tag>
          ))}
        </Space>
        {manager && (
          <p>
            <Link to={endpoint(`/calls/${ticket.call_id}`, {})}>
              مشاهدهٔ تماس اصلی
            </Link>
          </p>
        )}
        <Space wrap className="upload-actions">
          {workspace.can_assign && (
            <Button
              onClick={() => {
                setConfirmedVersion(workspace.ticket.version);
                setAction("assign");
              }}
            >
              واگذاری
            </Button>
          )}
          {workspace.allowed_transitions.length > 0 && (
            <Button
              type="primary"
              onClick={() => {
                setConfirmedVersion(workspace.ticket.version);
                setAction("transition");
              }}
            >
              تغییر وضعیت
            </Button>
          )}
          {workspace.can_edit && (
            <Button
              onClick={() => {
                setConfirmedVersion(workspace.ticket.version);
                setAction("update");
              }}
            >
              ویرایش اولویت و واحدها
            </Button>
          )}
        </Space>
      </Card>
      <Card>
        <h2>شکایت‌ها و شواهد مرتبط</h2>
        <Paged<
          HistoryResponse<"/api/v1/tickets/{ticket_id}/complaints">["items"][number]
        >
          path={historyPath("/api/v1/tickets/{ticket_id}/complaints", {
            ticket_id: ticket.id,
          })}
          render={(items) => (
            <ul className="record-list">
              {items.map(({ id }, index) => (
                <li key={id}>
                  <Link to={`/complaints/${id}`}>
                    مشاهدهٔ شواهد شکایت {digits(index + 1)}
                  </Link>
                </li>
              ))}
            </ul>
          )}
        />
      </Card>
      <History id={ticket.id} />
      {action && confirmedVersion === ticket.version && allowed[action] && (
        <TicketActions
          key={action}
          action={action}
          workspace={workspace}
          close={() => setAction(undefined)}
        />
      )}
    </>
  );
}

export default function TicketDetail() {
  const { id } = useParams();
  const query = useApiQuery<Workspace>(
    historyPath(
      "/api/v1/tickets/{ticket_id}/workspace",
      { ticket_id: id ?? "" },
      { include_related_complaints: false },
    ),
    Boolean(id),
  );
  return (
    <div className="page-stack">
      <PageHeader
        title="جزئیات تیکت"
        parent={{ to: "/tickets", label: "تیکت‌ها" }}
      />
      <QueryState {...query}>
        {(workspace) => (
          <TicketContent key={workspace.ticket.id} workspace={workspace} />
        )}
      </QueryState>
    </div>
  );
}
