"""cached AI insights (analysis explanations, regional suggestions)

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-28 09:00:00
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None

JSON = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        'ai_insight',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('product_id', sa.Integer(), sa.ForeignKey('product.id', ondelete='CASCADE'), nullable=False),
        sa.Column('analysis_id', sa.Integer(), sa.ForeignKey('analysis_result.id', ondelete='CASCADE'),
                  nullable=False),
        sa.Column('kind', sa.String(length=20), nullable=False),
        sa.Column('region', sa.String(length=60), nullable=True),
        sa.Column('provider', sa.String(length=20), nullable=False),
        sa.Column('model', sa.String(length=60), nullable=False),
        sa.Column('payload', JSON, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("kind IN ('explanation', 'local_alternatives')", name='ck_ai_insight_kind'),
    )
    op.create_index('ix_ai_insight_product_id', 'ai_insight', ['product_id'])
    op.create_index('ix_ai_insight_lookup', 'ai_insight', ['analysis_id', 'kind', 'region'])


def downgrade() -> None:
    op.drop_index('ix_ai_insight_lookup', table_name='ai_insight')
    op.drop_index('ix_ai_insight_product_id', table_name='ai_insight')
    op.drop_table('ai_insight')
