import { useInfiniteQuery } from "@tanstack/react-query";
import { useAccess, useSession } from "../auth/SessionContext";
import { endpoint } from "./queries";

type Page<T> = { items: T[]; next_cursor: string | null };

export function useSelector<T extends { id: string }>(
  path: string,
  enabled = true,
  paging: "cursor" | "after" = "cursor",
) {
  const { scope } = useAccess();
  const { api } = useSession();
  const [resource = path, query = ""] = path.split("?", 2);
  const params = Object.fromEntries(new URLSearchParams(query));
  const result = useInfiniteQuery({
    queryKey: [scope, path, "selector", paging],
    enabled,
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ signal, pageParam }): Promise<Page<T>> => {
      const url = endpoint(resource, {
        ...params,
        limit: "25",
        [paging]: pageParam,
      });
      if (paging === "cursor") return api<Page<T>>(url, { signal });
      const items = await api<T[]>(url, { signal });
      return {
        items,
        next_cursor: items.length === 25 ? (items.at(-1)?.id ?? null) : null,
      };
    },
    getNextPageParam: (page) => page.next_cursor ?? undefined,
  });
  return {
    ...result,
    items: result.data?.pages.flatMap((page) => page.items) ?? [],
  };
}
