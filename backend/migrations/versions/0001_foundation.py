"""Create the v1 catalogue and isolated member and evaluator profiles."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_foundation"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    schema = op.get_context().opts["version_table_schema"]
    op.create_table('restaurants',
        sa.Column('id', sa.Text(), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('cuisine', sa.Text(), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('rating', sa.Numeric(precision=2, scale=1), nullable=False),
        sa.Column('open_hours', sa.Text(), nullable=False),
        sa.Column('is_open', sa.Boolean(), nullable=False),
        sa.Column('price_band', sa.SmallInteger(), nullable=False),
        sa.Column('city', sa.Text(), nullable=False),
        sa.Column('lat', sa.Numeric(precision=8, scale=5), nullable=False),
        sa.Column('lng', sa.Numeric(precision=8, scale=5), nullable=False),
        sa.CheckConstraint("city IN ('Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune')", name='city_valid'),
        sa.CheckConstraint("id ~ '^R[0-9]{3}$'", name='restaurant_id_format'),
        sa.CheckConstraint('lat BETWEEN -90 AND 90 AND lng BETWEEN -180 AND 180', name='coordinates_valid'),
        sa.CheckConstraint('price_band BETWEEN 1 AND 4', name='restaurant_price_band'),
        sa.CheckConstraint('rating BETWEEN 0 AND 5', name='restaurant_rating'),
        sa.PrimaryKeyConstraint('id'),
        schema=schema
    )
    op.create_index('ix_restaurants_search', 'restaurants', ['city', 'is_open', 'cuisine', sa.literal_column('rating DESC')], unique=False, schema=schema)
    op.create_table('users',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('kind', sa.Text(), nullable=False),
        sa.Column('email', sa.Text(), nullable=True),
        sa.Column('password_hash', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("(kind = 'member' AND email IS NOT NULL AND email = lower(btrim(email)) AND password_hash IS NOT NULL AND expires_at IS NULL) OR (kind = 'eval' AND email IS NULL AND password_hash IS NULL AND expires_at IS NOT NULL AND expires_at > created_at)", name='account_kind'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email'),
        schema=schema
    )
    op.create_index(op.f('ix_twiggy_users_expires_at'), 'users', ['expires_at'], unique=False, schema=schema)
    op.create_table('dishes',
        sa.Column('id', sa.Text(), nullable=False),
        sa.Column('restaurant_id', sa.Text(), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('veg_type', sa.Text(), nullable=False),
        sa.Column('jain_friendly', sa.Boolean(), nullable=False),
        sa.Column('spice_level', sa.SmallInteger(), nullable=False),
        sa.Column('allergens', postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column('price', sa.Integer(), nullable=False),
        sa.Column('prep_minutes', sa.Integer(), nullable=False),
        sa.Column('rating', sa.Numeric(precision=2, scale=1), nullable=False),
        sa.CheckConstraint("NOT jain_friendly OR veg_type = 'veg'", name='jain_veg'),
        sa.CheckConstraint("allergens <@ ARRAY['dairy', 'egg', 'gluten', 'peanut', 'shellfish', 'soy', 'tree_nut']::text[] AND array_position(allergens, NULL) IS NULL", name='known_allergens'),
        sa.CheckConstraint("id ~ '^D[0-9]{4}$'", name='dish_id_format'),
        sa.CheckConstraint("veg_type IN ('veg', 'egg', 'nonveg')", name='dish_diet'),
        sa.CheckConstraint('price > 0 AND prep_minutes > 0', name='dish_positive'),
        sa.CheckConstraint('rating BETWEEN 0 AND 5', name='dish_rating'),
        sa.CheckConstraint('spice_level BETWEEN 0 AND 5', name='dish_spice'),
        sa.ForeignKeyConstraint(['restaurant_id'], [f'{schema}.restaurants.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('restaurant_id', 'id', name='uq_menu_dish'),
        schema=schema
    )
    op.create_index('ix_dishes_menu', 'dishes', ['restaurant_id', 'veg_type', 'price'], unique=False, schema=schema)
    op.create_table('profiles',
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('address', sa.Text(), nullable=True),
        sa.Column('approximate_location', sa.Boolean(), nullable=False),
        sa.Column('diet', sa.Text(), nullable=False),
        sa.Column('allergens', postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column('budget', sa.Integer(), nullable=False),
        sa.Column('version', sa.Integer(), server_default='1', nullable=False),
        sa.Column('city', sa.Text(), nullable=False),
        sa.Column('lat', sa.Numeric(precision=8, scale=5), nullable=False),
        sa.Column('lng', sa.Numeric(precision=8, scale=5), nullable=False),
        sa.CheckConstraint("allergens <@ ARRAY['dairy', 'egg', 'gluten', 'peanut', 'shellfish', 'soy', 'tree_nut']::text[] AND array_position(allergens, NULL) IS NULL", name='known_allergens'),
        sa.CheckConstraint("approximate_location OR (address IS NOT NULL AND btrim(address) <> '')", name='profile_address'),
        sa.CheckConstraint("city IN ('Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune')", name='city_valid'),
        sa.CheckConstraint("diet IN ('veg', 'jain', 'eggetarian', 'nonveg')", name='profile_diet'),
        sa.CheckConstraint('budget > 0 AND version > 0', name='profile_positive'),
        sa.CheckConstraint('lat BETWEEN -90 AND 90 AND lng BETWEEN -180 AND 180', name='coordinates_valid'),
        sa.ForeignKeyConstraint(['user_id'], [f'{schema}.users.id'], ),
        sa.PrimaryKeyConstraint('user_id'),
        schema=schema
    )


def downgrade() -> None:
    raise RuntimeError("The foundation contains user data. Automatic removal is disabled.")
