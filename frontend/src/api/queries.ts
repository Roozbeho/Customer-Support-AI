import { useQuery } from "@tanstack/react-query";
import { useAccess, useSession } from "../auth/SessionContext";

export function useApiQuery<T>(path: string, enabled = true) {
  const { scope } = useAccess();
  const { api } = useSession();
  return useQuery({
    queryKey: [scope, path],
    queryFn: ({ signal }) => api<T>(path, { signal }),
    enabled,
  });
}

export function endpoint(
  path: string,
  filters: Record<string, string | undefined>,
) {
  const query = new URLSearchParams();
  for (const [name, value] of Object.entries(filters)) {
    if (value) query.set(name, value);
  }
  return query.size ? `${path}?${query}` : path;
}

export function workspaceQuery(scope: string, ...paths: string[]) {
  return {
    queryKey: [scope],
    predicate: ({ queryKey }: { queryKey: readonly unknown[] }) => {
      const url = queryKey[1];
      if (typeof url !== "string") return false;
      const path = url.split("?", 1)[0];
      return paths.some(
        (prefix) => path === prefix || path?.startsWith(prefix + "/") === true,
      );
    },
  };
}
