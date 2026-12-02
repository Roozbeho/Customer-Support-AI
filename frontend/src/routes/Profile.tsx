import { Button, Card, Descriptions } from "antd";
import { useAccess, useSession } from "../auth/SessionContext";
import { PageHeader } from "../components/Page";

const roleNames: Record<string, string> = {
  super_admin: "مدیر سامانه",
  support_manager: "مدیر پشتیبانی",
  department_manager: "مدیر واحد",
  department_employee: "کارشناس واحد",
  ai_reviewer: "بازبین",
  auditor: "ممیز",
  ml_engineer: "مهندس یادگیری ماشین",
  integration_service: "سرویس یکپارچه‌سازی",
};

export default function Profile() {
  const { access } = useAccess();
  const session = useSession();
  return (
    <>
      <PageHeader title="حساب کاربری" />
      <Card>
        <Descriptions column={1}>
          <Descriptions.Item label="شناسهٔ کاربری">
            <bdi dir="ltr">{access.id}</bdi>
          </Descriptions.Item>
          <Descriptions.Item label="نقش‌ها">
            {access.roles.map((role) => roleNames[role] ?? role).join("، ") ||
              "بدون نقش"}
          </Descriptions.Item>
        </Descriptions>
        <Button onClick={() => void session.logout()}>خروج از حساب</Button>
      </Card>
    </>
  );
}
