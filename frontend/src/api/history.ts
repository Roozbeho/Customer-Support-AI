import type { paths } from "./generated";
import { endpoint } from "./queries";

type HistoryPath =
  | "/api/v1/calls/{call_id}/transcripts/segments"
  | "/api/v1/complaints/{complaint_id}/revisions/page"
  | "/api/v1/reviews/{review_id}/workspace"
  | "/api/v1/reviews/{review_id}/history"
  | "/api/v1/reviews/{review_id}/eligible-issues"
  | "/api/v1/tickets/{ticket_id}/workspace"
  | "/api/v1/tickets/{ticket_id}/history/page"
  | "/api/v1/tickets/{ticket_id}/complaints";

type Parameters<Path extends HistoryPath> = paths[Path]["get"]["parameters"];
export type HistoryResponse<Path extends HistoryPath> =
  paths[Path]["get"]["responses"][200]["content"]["application/json"];

export function historyPath<Path extends HistoryPath>(
  path: Path,
  ids: NoInfer<Parameters<Path>["path"]>,
  query?: NoInfer<Parameters<Path>["query"]>,
) {
  let resource: string = path;
  for (const [name, id] of Object.entries(ids)) {
    resource = resource.replace(`{${name}}`, encodeURIComponent(id));
  }
  return endpoint(
    resource,
    Object.fromEntries(
      Object.entries(query ?? {}).map(([name, value]) => [
        name,
        value === undefined ? undefined : String(value),
      ]),
    ),
  );
}
