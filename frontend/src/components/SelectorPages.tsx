import { Button, Space } from "antd";

export function SelectorPages({
  query,
  label,
}: {
  label?: string;
  query: {
    hasNextPage: boolean;
    isFetchingNextPage: boolean;
    isError: boolean;
    isFetchNextPageError: boolean;
    refetch: () => unknown;
    fetchNextPage: () => unknown;
  };
}) {
  if (!query.isError && !query.hasNextPage) return null;
  return (
    <Space wrap role={label ? "group" : undefined} aria-label={label}>
      {query.isError && !query.isFetchNextPageError && (
        <Button onClick={() => query.refetch()}>
          تلاش دوباره برای فهرست {label}
        </Button>
      )}
      {(query.hasNextPage || query.isFetchNextPageError) && (
        <Button
          loading={query.isFetchingNextPage}
          onClick={() => query.fetchNextPage()}
        >
          {query.isFetchNextPageError
            ? "تلاش دوباره برای صفحهٔ بعد"
            : "گزینه‌های بیشتر"}
          {label ? ` (${label})` : ""}
        </Button>
      )}
    </Space>
  );
}
