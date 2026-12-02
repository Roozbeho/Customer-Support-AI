import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, useLocation } from "react-router-dom";
import { expect, it } from "vitest";
import { ListFilters } from "./ListFilters";

function Location() {
  return <output>{useLocation().search}</output>;
}

it("clears the dependent department role while retaining the date cohort", async () => {
  const { container } = render(
    <MemoryRouter
      initialEntries={[
        "/tickets?department_id=sales&department_role=primary&created_since=2026-11-01",
      ]}
    >
      <ListFilters
        filters={[
          {
            key: "department_id",
            label: "واحد",
            options: [{ value: "sales", label: "فروش" }],
          },
          {
            key: "department_role",
            label: "نقش واحد",
            dependsOn: "department_id",
            options: [{ value: "primary", label: "اصلی" }],
          },
        ]}
      />
      <Location />
    </MemoryRouter>,
  );
  const clear = container.querySelector(".ant-select-clear");
  expect(clear).not.toBeNull();
  fireEvent.click(clear!);
  fireEvent.click(screen.getByRole("button", { name: "اعمال فیلتر" }));
  await waitFor(() =>
    expect(screen.getByRole("status")).toHaveTextContent(
      "?created_since=2026-11-01",
    ),
  );
});
