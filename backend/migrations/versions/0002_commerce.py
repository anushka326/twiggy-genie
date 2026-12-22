"""Add isolated carts, single-use previews and order receipts."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0002_commerce"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    schema = op.get_context().opts["version_table_schema"]
    op.create_table('cart_requests',
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('request_id', sa.Uuid(), nullable=False),
        sa.Column('payload_digest', sa.Text(), nullable=False),
        sa.Column('resulting_version', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], [f'{schema}.users.id'], ),
        sa.PrimaryKeyConstraint('user_id', 'request_id'),
        schema=schema
    )
    op.create_table('carts',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('restaurant_id', sa.Text(), nullable=True),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('limits', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint('version >= 0', name='cart_version'),
        sa.ForeignKeyConstraint(['restaurant_id'], [f'{schema}.restaurants.id'], ),
        sa.ForeignKeyConstraint(['user_id'], [f'{schema}.users.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('id', 'restaurant_id', name='uq_cart_restaurant'),
        sa.UniqueConstraint('id', 'user_id', name='uq_cart_owner'),
        sa.UniqueConstraint('user_id'),
        schema=schema
    )
    op.create_table('cart_items',
        sa.Column('cart_id', sa.Uuid(), nullable=False),
        sa.Column('dish_id', sa.Text(), nullable=False),
        sa.Column('restaurant_id', sa.Text(), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.CheckConstraint('quantity BETWEEN 1 AND 99', name='cart_quantity'),
        sa.ForeignKeyConstraint(['cart_id', 'restaurant_id'], [f'{schema}.carts.id', f'{schema}.carts.restaurant_id'], ),
        sa.ForeignKeyConstraint(['restaurant_id', 'dish_id'], [f'{schema}.dishes.restaurant_id', f'{schema}.dishes.id'], ),
        sa.PrimaryKeyConstraint('cart_id', 'dish_id'),
        schema=schema
    )
    op.create_table('confirmations',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('cart_id', sa.Uuid(), nullable=False),
        sa.Column('cart_version', sa.Integer(), nullable=False),
        sa.Column('profile_version', sa.Integer(), nullable=False),
        sa.Column('snapshot', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('total', sa.Integer(), nullable=False),
        sa.Column('token_digest', sa.Text(), nullable=False),
        sa.Column('challenge_digest', sa.Text(), nullable=True),
        sa.Column('stage', sa.Text(), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('consumed_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("(stage = 'challenge') = (challenge_digest IS NOT NULL)", name='challenge_bound'),
        sa.CheckConstraint("(stage = 'consumed') = (consumed_at IS NOT NULL)", name='consumption_recorded'),
        sa.CheckConstraint("stage IN ('pending','challenge','consumed','invalidated')", name='confirmation_stage'),
        sa.CheckConstraint('total > 0 AND cart_version > 0 AND profile_version > 0', name='valid_confirmation'),
        sa.ForeignKeyConstraint(['cart_id', 'user_id'], [f'{schema}.carts.id', f'{schema}.carts.user_id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('id', 'user_id', name='uq_confirmation_owner'),
        sa.UniqueConstraint('token_digest'),
        schema=schema
    )
    op.create_index(op.f('ix_twiggy_confirmations_expires_at'), 'confirmations', ['expires_at'], unique=False, schema=schema)
    op.create_index('uq_cart_live_preview', 'confirmations', ['cart_id'], unique=True, schema=schema, postgresql_where=sa.text("stage IN ('pending', 'challenge')"))
    op.create_table('orders',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('confirmation_id', sa.Uuid(), nullable=False),
        sa.Column('restaurant_id', sa.Text(), nullable=False),
        sa.Column('address_snapshot', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('total', sa.Integer(), nullable=False),
        sa.Column('eta_minutes', sa.Integer(), nullable=False),
        sa.Column('status', sa.Text(), nullable=False),
        sa.Column('placed_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED')", name='order_status'),
        sa.CheckConstraint('total > 0 AND eta_minutes >= 0', name='order_amount'),
        sa.ForeignKeyConstraint(['confirmation_id', 'user_id'], [f'{schema}.confirmations.id', f'{schema}.confirmations.user_id'], ),
        sa.ForeignKeyConstraint(['restaurant_id'], [f'{schema}.restaurants.id'], ),
        sa.ForeignKeyConstraint(['user_id'], [f'{schema}.users.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('confirmation_id'),
        schema=schema
    )
    op.create_index('ix_orders_owner_time', 'orders', ['user_id', sa.literal_column('placed_at DESC')], unique=False, schema=schema)
    op.create_index('ix_orders_progress', 'orders', ['status', 'placed_at'], unique=False, schema=schema)
    op.create_table('order_events',
        sa.Column('order_id', sa.Uuid(), nullable=False),
        sa.Column('status', sa.Text(), nullable=False),
        sa.Column('occurred_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED')", name='event_status'),
        sa.ForeignKeyConstraint(['order_id'], [f'{schema}.orders.id'], ),
        sa.PrimaryKeyConstraint('order_id', 'status'),
        schema=schema
    )
    op.create_index('ix_events_order_time', 'order_events', ['order_id', 'occurred_at'], unique=False, schema=schema)
    op.create_table('order_items',
        sa.Column('order_id', sa.Uuid(), nullable=False),
        sa.Column('dish_id', sa.Text(), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.Column('unit_price', sa.Integer(), nullable=False),
        sa.Column('veg_type', sa.Text(), nullable=False),
        sa.Column('jain_friendly', sa.Boolean(), nullable=False),
        sa.Column('allergens', postgresql.ARRAY(sa.Text()), nullable=False),
        sa.CheckConstraint('quantity BETWEEN 1 AND 99 AND unit_price > 0', name='order_line_amount'),
        sa.ForeignKeyConstraint(['dish_id'], [f'{schema}.dishes.id'], ),
        sa.ForeignKeyConstraint(['order_id'], [f'{schema}.orders.id'], ),
        sa.PrimaryKeyConstraint('order_id', 'dish_id'),
        schema=schema
    )


def downgrade() -> None:
    raise RuntimeError("Automatic removal of order history is disabled.")
