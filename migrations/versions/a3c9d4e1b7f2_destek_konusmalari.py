"""Destek (iletişim) konuşmaları: konusmalar.hayvan_id boş olabilir

İletişim sayfasından yöneticiye yazılan mesajlar bir ilana bağlı olmayan konuşmalarda
tutulur. Bu yüzden konusmalar.hayvan_id artık NULL olabilir.

Revision ID: a3c9d4e1b7f2
Revises: e7b1c0a2f5d3
Create Date: 2026-12-06
"""

import sqlalchemy as sa
from alembic import op

revision = "a3c9d4e1b7f2"
down_revision = "e7b1c0a2f5d3"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("konusmalar") as batch:
        batch.alter_column("hayvan_id", existing_type=sa.Integer(), nullable=True)


def downgrade():
    # İlana bağlı olmayan destek konuşmaları geri dönüşte silinir (mesajlar CASCADE ile gider)
    op.execute("DELETE FROM konusmalar WHERE hayvan_id IS NULL")
    with op.batch_alter_table("konusmalar") as batch:
        batch.alter_column("hayvan_id", existing_type=sa.Integer(), nullable=False)
