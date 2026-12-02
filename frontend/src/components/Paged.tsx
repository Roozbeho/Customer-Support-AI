import { Button, Space } from "antd";
import { useState } from "react";
import type { ReactNode } from "react";
import { endpoint, useApiQuery } from "../api/queries";
import { QueryState } from "./Page";
import { digits } from "../i18n/display";

type Page<T> = { items: T[]; next_cursor: string | null };

export function Paged<T, Result extends Page<T> = Page<T>>({
  path,
  render,
}: {
  path: string;
  render: (items: T[], result: Result) => ReactNode;
}) {
  const [history, setHistory] = useState<string[]>([]);
  const [resource, query = ""] = path.split("?", 2);
  const params = Object.fromEntries(new URLSearchParams(query));
  const result = useApiQuery<Result>(
    endpoint(resource ?? path, {
      ...params,
      limit: "25",
      cursor: history.at(-1),
    }),
  );
  const next = result.data?.next_cursor;
  return (
    <>
      <QueryState {...result} empty={result.data?.items.length === 0}>
        {(data) => render(data.items, data)}
      </QueryState>
      {(history.length > 0 || Boolean(result.data?.items.length)) && (
        <Space className="pagination" role="navigation" aria-label="صفحه‌بندی">
          <Button
            disabled={!history.length}
            onClick={() => setHistory(history.slice(0, -1))}
          >
            صفحهٔ قبل
          </Button>
          <span aria-live="polite">صفحهٔ {digits(history.length + 1)}</span>
          <Button
            disabled={!next}
            onClick={() => {
              if (next) setHistory([...history, next]);
            }}
          >
            صفحهٔ بعد
          </Button>
        </Space>
      )}
    </>
  );
}
