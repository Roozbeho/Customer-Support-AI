import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { ApiFailure } from "./api/client";
import { App } from "./app/App";
import { BrowserSession } from "./auth/session";
import { SessionContext } from "./auth/SessionContext";
import "./styles/main.css";

const root = document.getElementById("root");
if (!root) throw new Error("Missing application mount");
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: (count, error) =>
        count === 0 && (!(error instanceof ApiFailure) || error.status >= 500),
    },
    mutations: { retry: false },
  },
});
const session = new BrowserSession(queryClient);
createRoot(root).render(
  <QueryClientProvider client={queryClient}>
    <SessionContext value={session}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </SessionContext>
  </QueryClientProvider>,
);
void session.start();
