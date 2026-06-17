"""Register the report procedure in Snowflake via Snowpark.

    python scripts/deploy.py

This packages src/reporting, uploads it, and creates GENERATE_REPORT(stage_path).
It uses a named connection from ~/.snowflake/connections.toml — set CONNECTION
below to yours (or pass SNOWFLAKE_CONNECTION in the environment).

After it runs:
    CALL GENERATE_REPORT('@REPORT_STAGE/task_report.pdf');
    LIST @REPORT_STAGE;
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from snowflake.snowpark import Session  # noqa: E402
from snowflake.snowpark.types import StringType  # noqa: E402

from reporting.handler import main  # noqa: E402

CONNECTION = os.environ.get("SNOWFLAKE_CONNECTION", "default")
SRC = os.path.join(os.path.dirname(__file__), "..", "src", "reporting")


def deploy() -> None:
    session = Session.builder.config("connection_name", CONNECTION).create()
    try:
        session.sproc.register(
            func=main,
            name="GENERATE_REPORT",
            return_type=StringType(),
            input_types=[StringType()],
            replace=True,
            is_permanent=True,
            stage_location="@REPORT_STAGE",      # where the proc artifact lives
            packages=["snowflake-snowpark-python", "reportlab"],
            imports=[(SRC, "reporting")],        # upload our package alongside
        )
        print("registered GENERATE_REPORT(stage_path)")
    finally:
        session.close()


if __name__ == "__main__":
    deploy()
