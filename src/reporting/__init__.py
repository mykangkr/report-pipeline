"""Report pipeline: read DB data -> render PDF -> (later) upload to SharePoint.

v1a (this step): read rows -> reportlab SimpleDocTemplate -> PDF bytes -> stage.
Pure-Python rendering so the same code runs locally and inside a Snowflake
Python stored procedure.
"""
