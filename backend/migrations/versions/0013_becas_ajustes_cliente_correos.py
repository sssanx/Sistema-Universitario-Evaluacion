"""Ajustes de cliente en Becas: fecha de reinscripción, montos asignados, edición controlada de documentos y PDF de orden."""

from alembic import op
import sqlalchemy as sa

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()
    insp = sa.inspect(conn)

    call_cols = [c["name"] for c in insp.get_columns("scholarship_calls")]
    if "fecha_reinscripcion" not in call_cols:
        op.add_column(
            "scholarship_calls",
            sa.Column(
                "fecha_reinscripcion",
                sa.String(120),
                nullable=False,
                server_default="lunes 31 de agosto de 2026",
            ),
        )

    app_cols = [c["name"] for c in insp.get_columns("scholarship_applications")]
    if "assigned_amount" not in app_cols:
        op.add_column("scholarship_applications", sa.Column("assigned_amount", sa.Float(), nullable=True))
    if "allow_doc_edit" not in app_cols:
        op.add_column(
            "scholarship_applications",
            sa.Column("allow_doc_edit", sa.Boolean(), nullable=False, server_default=sa.false()),
        )

    order_cols = [c["name"] for c in insp.get_columns("scholarship_payment_orders")]
    if "order_file_name" not in order_cols:
        op.add_column("scholarship_payment_orders", sa.Column("order_file_name", sa.String(200), nullable=True))
    if "order_stored_name" not in order_cols:
        op.add_column("scholarship_payment_orders", sa.Column("order_stored_name", sa.String(80), nullable=True))
    if "order_mime" not in order_cols:
        op.add_column("scholarship_payment_orders", sa.Column("order_mime", sa.String(80), nullable=True))


def downgrade():
    conn = op.get_bind()
    if conn.dialect.name == "sqlite":
        conn.execute(sa.text("PRAGMA foreign_keys=OFF"))
    with op.batch_alter_table("scholarship_payment_orders") as batch_op:
        batch_op.drop_column("order_mime")
        batch_op.drop_column("order_stored_name")
        batch_op.drop_column("order_file_name")
    with op.batch_alter_table("scholarship_applications") as batch_op:
        batch_op.drop_column("allow_doc_edit")
        batch_op.drop_column("assigned_amount")
    with op.batch_alter_table("scholarship_calls") as batch_op:
        batch_op.drop_column("fecha_reinscripcion")
    if conn.dialect.name == "sqlite":
        conn.execute(sa.text("PRAGMA foreign_keys=ON"))
