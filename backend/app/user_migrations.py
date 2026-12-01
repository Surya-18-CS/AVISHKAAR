from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine


_USER_COLUMNS = {
    "is_approved": "BOOLEAN NOT NULL DEFAULT 1",
    "employee_id": "VARCHAR(4)",
    "phone": "VARCHAR(40)",
    "street_address": "VARCHAR(250)",
    "locality": "VARCHAR(120)",
    "city": "VARCHAR(100)",
    "taluk": "VARCHAR(100)",
    "district": "VARCHAR(100)",
    "state": "VARCHAR(100)",
}


def migrate_user_profile_schema(engine: Engine) -> None:
    if "users" not in set(inspect(engine).get_table_names()):
        return

    with engine.begin() as connection:
        columns = {column["name"] for column in inspect(connection).get_columns("users")}
        for column, sql_type in _USER_COLUMNS.items():
            if column not in columns:
                connection.execute(text(f"ALTER TABLE users ADD COLUMN {column} {sql_type}"))
        connection.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_users_employee_id ON users (employee_id)"
        ))
