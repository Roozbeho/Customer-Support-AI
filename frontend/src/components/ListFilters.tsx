import { Button, Card, Form, Input, Select } from "antd";
import { useSearchParams } from "react-router-dom";

export type Filter = {
  key: string;
  label: string;
  options?: { label: string; value: string }[];
  direction?: "ltr";
  pattern?: RegExp;
  dependsOn?: string;
};

export function ListFilters({ filters }: { filters: Filter[] }) {
  const [form] = Form.useForm();
  const [search, setSearch] = useSearchParams();
  function save(values: Record<string, string | undefined>) {
    const next = new URLSearchParams(search);
    for (const { key } of filters) {
      const value = values[key]?.trim();
      if (value) next.set(key, value);
      else next.delete(key);
    }
    for (const { key, dependsOn } of filters) {
      if (dependsOn && !next.has(dependsOn)) next.delete(key);
    }
    setSearch(next);
  }
  return (
    <Card>
      <Form
        key={search.toString()}
        form={form}
        onValuesChange={(changed: Record<string, unknown>) => {
          for (const { key, dependsOn } of filters) {
            if (dependsOn && dependsOn in changed)
              form.setFieldValue(key, undefined);
          }
        }}
        className="filters"
        layout="vertical"
        initialValues={Object.fromEntries(search)}
        onFinish={save}
      >
        {filters.map(({ key, label, options, direction, pattern }) => (
          <Form.Item
            key={key}
            name={key}
            label={label}
            rules={
              pattern
                ? [{ pattern, message: "مقدار این فیلتر معتبر نیست." }]
                : undefined
            }
          >
            {options ? (
              <Select allowClear options={options} />
            ) : (
              <Input dir={direction} allowClear maxLength={100} />
            )}
          </Form.Item>
        ))}
        <Form.Item className="filter-submit">
          <Button type="primary" htmlType="submit">
            اعمال فیلتر
          </Button>
        </Form.Item>
        {search.size > 0 && (
          <Form.Item className="filter-submit">
            <Button type="link" onClick={() => setSearch({})}>
              حذف فیلترها
            </Button>
          </Form.Item>
        )}
      </Form>
    </Card>
  );
}

export function onlyFilters(search: URLSearchParams, allowed: string[]) {
  return Object.fromEntries(
    allowed.map((key) => [key, search.get(key) ?? undefined]),
  );
}
