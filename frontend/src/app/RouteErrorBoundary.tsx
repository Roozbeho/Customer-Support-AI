import { Button, Result } from "antd";
import { Component } from "react";
import type { ReactNode } from "react";

export class RouteErrorBoundary extends Component<
  { children: ReactNode },
  { failed: boolean }
> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    return this.state.failed ? (
      <main className="session-screen">
        <Result
          status="error"
          title="بارگیری صفحه ممکن نبود"
          extra={
            <Button type="primary" onClick={() => location.reload()}>
              بارگیری دوباره
            </Button>
          }
        />
      </main>
    ) : (
      this.props.children
    );
  }
}
