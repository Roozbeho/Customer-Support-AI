"""Idempotent bootstrap data for the local synthetic Keycloak realm."""

from sqlalchemy import insert, text
from sqlalchemy.dialects.postgresql import insert as pg_insert

from support_ai.auth import ROLES
from support_ai.catalog import CATALOG_LOCK, MANUAL_SOURCE, policy_department_query
from support_ai.persistence.database import sync_engine
from support_ai.persistence.schema_v1 import (
    departments,
    ingest_sources,
    policy_activation,
    roles,
    routing_policies,
    user_roles,
    users,
)
from support_ai.settings import Settings

DEPARTMENTS = (
    ("sales", "فروش", "ثبت سفارش و شرایط فروش"),
    ("finance", "مالی", "پرداخت، صورتحساب و بازگشت وجه"),
    ("logistics", "حمل‌ونقل", "تأخیر، مفقودی و آسیب حمل"),
    ("production", "تولید", "فرایند تولید محصول"),
    ("quality_control", "کنترل کیفیت", "نقص و مغایرت کیفی"),
    ("technical_support", "پشتیبانی فنی", "نصب، استفاده و عیب‌یابی"),
    ("after_sales", "خدمات پس از فروش", "گارانتی، تعمیر و تعویض"),
    ("warehouse", "انبار", "کسری اقلام و مغایرت محموله"),
    ("customer_relations", "امور مشتریان", "رفتار و کیفیت پاسخ‌گویی"),
    ("it", "فناوری اطلاعات", "وب‌سایت، حساب و سامانه‌ها"),
)
BOOTSTRAP_SUBJECT = "28465e35-1ef0-4752-9f55-9c08a7e21c05"


def main() -> None:
    config = Settings()
    if config.environment not in ("development", "test") or not config.mock_providers:
        raise SystemExit("The bootstrap command requires a local synthetic environment.")
    engine = sync_engine(config)
    try:
        with engine.begin() as connection:
            connection.execute(text("SELECT pg_advisory_xact_lock(481353, 2)"))
            connection.execute(
                pg_insert(roles).on_conflict_do_nothing(),
                [{"code": role} for role in sorted(ROLES)],
            )
            bootstrap = connection.scalar(
                pg_insert(users)
                .values(
                    issuer=config.oidc_issuer,
                    subject=BOOTSTRAP_SUBJECT,
                    client_id="support-browser",
                    display_name="Synthetic administrator",
                )
                .on_conflict_do_nothing()
                .returning(users.c.id)
            )
            if bootstrap is not None:
                connection.execute(
                    insert(user_roles).values(
                        user_id=bootstrap,
                        role_code="super_admin",
                    )
                )
            connection.execute(CATALOG_LOCK)
            connection.execute(
                pg_insert(ingest_sources)
                .values(id=MANUAL_SOURCE, code="manual")
                .on_conflict_do_nothing(),
            )
            connection.execute(
                pg_insert(departments).on_conflict_do_nothing(),
                [
                    {
                        "code": code,
                        "name": name,
                        "description": description,
                        "responsibilities": description,
                        "routing_instructions": "سیاست نمونه",
                    }
                    for code, name, description in DEPARTMENTS
                ],
            )
            definitions = connection.execute(policy_department_query()).mappings()
            policy = connection.scalar(
                pg_insert(routing_policies)
                .values(
                    revision=1,
                    snapshot={
                        "name": "سیاست نمونه",
                        "threshold": 0.8,
                        "departments": [dict(row, id=str(row["id"])) for row in definitions],
                    },
                )
                .on_conflict_do_nothing()
                .returning(routing_policies.c.id)
            )
            if policy is not None:
                connection.execute(
                    pg_insert(policy_activation)
                    .values(
                        singleton=True,
                        policy_id=policy,
                    )
                    .on_conflict_do_nothing()
                )
    finally:
        engine.dispose()
    print("Synthetic identities and application role codes initialized.")


if __name__ == "__main__":
    main()
