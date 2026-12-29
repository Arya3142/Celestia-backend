"""Initial Celestia relational schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-29 00:00:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "planets",
        sa.Column("id", sa.String(length=40), primary_key=True),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("classification", sa.String(length=60), nullable=False),
        sa.Column("order_from_sun", sa.Integer(), nullable=False),
        sa.Column("mass_10e24_kg", sa.Float(), nullable=True),
        sa.Column("diameter_km", sa.Float(), nullable=True),
        sa.Column("density_kg_m3", sa.Float(), nullable=True),
        sa.Column("gravity_m_s2", sa.Float(), nullable=True),
        sa.Column("escape_velocity_km_s", sa.Float(), nullable=True),
        sa.Column("distance_from_sun_10e6_km", sa.Float(), nullable=True),
        sa.Column("distance_from_sun_au", sa.Float(), nullable=True),
        sa.Column("orbital_period_days", sa.Float(), nullable=True),
        sa.Column("rotation_period_hours", sa.Float(), nullable=True),
        sa.Column("axial_tilt_deg", sa.Float(), nullable=True),
        sa.Column("mean_temperature_c", sa.Float(), nullable=True),
        sa.Column("known_moons", sa.Integer(), nullable=True),
        sa.Column("has_rings", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("atmosphere_summary", sa.Text(), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("key_facts", sa.JSON(), nullable=False),
        sa.Column("image_url", sa.String(length=512), nullable=True),
        sa.Column("source_name", sa.String(length=160), nullable=False),
        sa.Column("source_url", sa.String(length=512), nullable=False),
        sa.Column("verification_status", sa.String(length=40), nullable=False),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("name", name="uq_planets_name"),
        sa.UniqueConstraint("order_from_sun", name="uq_planets_order_from_sun"),
    )
    op.create_index("ix_planets_name", "planets", ["name"])
    op.create_index("ix_planets_order_from_sun", "planets", ["order_from_sun"])
    op.create_index("ix_planets_classification", "planets", ["classification"])

    op.create_table(
        "dwarf_planets",
        sa.Column("id", sa.String(length=40), primary_key=True),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("region", sa.String(length=120), nullable=False),
        sa.Column("discovery_year", sa.Integer(), nullable=True),
        sa.Column("mean_radius_km", sa.Float(), nullable=True),
        sa.Column("mass_kg_scientific", sa.String(length=40), nullable=True),
        sa.Column("semi_major_axis_au", sa.Float(), nullable=True),
        sa.Column("orbital_period_years", sa.Float(), nullable=True),
        sa.Column("rotation_period_hours", sa.Float(), nullable=True),
        sa.Column("known_moons", sa.Integer(), nullable=True),
        sa.Column("has_rings", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("key_facts", sa.JSON(), nullable=False),
        sa.Column("image_url", sa.String(length=512), nullable=True),
        sa.Column("source_name", sa.String(length=160), nullable=False),
        sa.Column("source_url", sa.String(length=512), nullable=False),
        sa.Column("verification_status", sa.String(length=40), nullable=False),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("name", name="uq_dwarf_planets_name"),
    )
    op.create_index("ix_dwarf_planets_name", "dwarf_planets", ["name"])

    op.create_table(
        "missions",
        sa.Column("id", sa.String(length=80), primary_key=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("agency", sa.String(length=120), nullable=False, server_default="NASA"),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("mission_type", sa.String(length=80), nullable=False),
        sa.Column("launch_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("spacecraft", sa.String(length=180), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("objectives", sa.JSON(), nullable=False),
        sa.Column("achievements", sa.JSON(), nullable=False),
        sa.Column("image_url", sa.String(length=512), nullable=True),
        sa.Column("source_name", sa.String(length=160), nullable=False),
        sa.Column("source_url", sa.String(length=512), nullable=False),
        sa.Column("verification_status", sa.String(length=40), nullable=False),
        sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("name", name="uq_missions_name"),
    )
    op.create_index("ix_missions_name", "missions", ["name"])
    op.create_index("ix_missions_status", "missions", ["status"])
    op.create_index("ix_missions_mission_type", "missions", ["mission_type"])
    op.create_index("ix_missions_launch_date", "missions", ["launch_date"])
    op.create_index("ix_missions_status_type", "missions", ["status", "mission_type"])

    op.create_table(
        "mission_destinations",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("mission_id", sa.String(length=80), sa.ForeignKey("missions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("destination_id", sa.String(length=60), nullable=False),
        sa.Column("destination_name", sa.String(length=120), nullable=False),
        sa.Column("destination_kind", sa.String(length=40), nullable=False),
        sa.Column("is_primary", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("mission_id", "destination_id", name="uq_mission_destination"),
    )
    op.create_index("ix_mission_destinations_mission_id", "mission_destinations", ["mission_id"])
    op.create_index("ix_mission_destinations_destination_id", "mission_destinations", ["destination_id"])
    op.create_index("ix_mission_dest_name", "mission_destinations", ["destination_name"])

    op.create_table(
        "games",
        sa.Column("id", sa.String(length=60), primary_key=True),
        sa.Column("title", sa.String(length=140), nullable=False),
        sa.Column("category", sa.String(length=60), nullable=False),
        sa.Column("difficulty_levels", sa.JSON(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("abstraction_note", sa.Text(), nullable=False),
        sa.Column("max_score", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("title", name="uq_games_title"),
    )
    op.create_index("ix_games_category", "games", ["category"])

    op.create_table(
        "game_questions",
        sa.Column("id", sa.String(length=80), primary_key=True),
        sa.Column("game_id", sa.String(length=60), sa.ForeignKey("games.id", ondelete="CASCADE"), nullable=False),
        sa.Column("difficulty", sa.String(length=30), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("answer_key", sa.JSON(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("points", sa.Integer(), nullable=False, server_default="20"),
        sa.Column("source_name", sa.String(length=160), nullable=True),
        sa.Column("source_url", sa.String(length=512), nullable=True),
        sa.Column("sequence_order", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("game_id", "sequence_order", "difficulty", name="uq_game_question_seq"),
    )
    op.create_index("ix_game_questions_game_id", "game_questions", ["game_id"])
    op.create_index("ix_game_questions_difficulty", "game_questions", ["difficulty"])
    op.create_index("ix_game_questions_lookup", "game_questions", ["game_id", "difficulty"])

    op.create_table(
        "game_attempts",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("game_id", sa.String(length=60), sa.ForeignKey("games.id", ondelete="CASCADE"), nullable=False),
        sa.Column("owner_session_hash", sa.String(length=64), nullable=False),
        sa.Column("difficulty", sa.String(length=30), nullable=False),
        sa.Column("submitted_payload", sa.JSON(), nullable=False),
        sa.Column("evaluation_detail", sa.JSON(), nullable=False),
        sa.Column("server_score", sa.Integer(), nullable=False),
        sa.Column("max_possible_score", sa.Integer(), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_game_attempts_game_id", "game_attempts", ["game_id"])
    op.create_index("ix_game_attempts_owner_session_hash", "game_attempts", ["owner_session_hash"])
    op.create_index("ix_game_attempts_owner_game", "game_attempts", ["owner_session_hash", "game_id"])

    op.create_table(
        "simulations",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("owner_session_hash", sa.String(length=64), nullable=False),
        sa.Column("mission_name", sa.String(length=120), nullable=False),
        sa.Column("destination_id", sa.String(length=60), nullable=False),
        sa.Column("spacecraft_id", sa.String(length=60), nullable=False),
        sa.Column("power_system_id", sa.String(length=60), nullable=False),
        sa.Column("comms_system_id", sa.String(length=60), nullable=False),
        sa.Column("configuration_json", sa.JSON(), nullable=False),
        sa.Column("resource_summary_json", sa.JSON(), nullable=False),
        sa.Column("recommendations_json", sa.JSON(), nullable=False),
        sa.Column("budget_total", sa.Integer(), nullable=False),
        sa.Column("budget_used", sa.Integer(), nullable=False),
        sa.Column("outcome", sa.String(length=40), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("summary_explanation", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_simulations_owner_session_hash", "simulations", ["owner_session_hash"])
    op.create_index("ix_simulations_destination_id", "simulations", ["destination_id"])
    op.create_index("ix_simulations_outcome", "simulations", ["outcome"])
    op.create_index("ix_simulations_owner_created", "simulations", ["owner_session_hash", "created_at"])

    op.create_table(
        "simulation_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("simulation_id", sa.String(length=36), sa.ForeignKey("simulations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sequence_order", sa.Integer(), nullable=False),
        sa.Column("phase", sa.String(length=60), nullable=False),
        sa.Column("event_title", sa.String(length=160), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("outcome_note", sa.Text(), nullable=False),
        sa.Column("energy_delta", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("score_delta", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_simulation_events_simulation_id", "simulation_events", ["simulation_id"])

    op.create_table(
        "results",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("owner_session_hash", sa.String(length=64), nullable=False),
        sa.Column("result_type", sa.String(length=30), nullable=False),
        sa.Column("game_attempt_id", sa.String(length=36), sa.ForeignKey("game_attempts.id", ondelete="SET NULL"), nullable=True),
        sa.Column("simulation_id", sa.String(length=36), sa.ForeignKey("simulations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reference_id", sa.String(length=80), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("server_score", sa.Integer(), nullable=False),
        sa.Column("max_score", sa.Integer(), nullable=False),
        sa.Column("performance_tier", sa.String(length=40), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("details_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("game_attempt_id", name="uq_results_game_attempt_id"),
        sa.UniqueConstraint("simulation_id", name="uq_results_simulation_id"),
    )
    op.create_index("ix_results_owner_session_hash", "results", ["owner_session_hash"])
    op.create_index("ix_results_result_type", "results", ["result_type"])
    op.create_index("ix_results_reference_id", "results", ["reference_id"])
    op.create_index("ix_results_owner_type", "results", ["owner_session_hash", "result_type"])


def downgrade() -> None:
    op.drop_table("results")
    op.drop_table("simulation_events")
    op.drop_table("simulations")
    op.drop_table("game_attempts")
    op.drop_table("game_questions")
    op.drop_table("games")
    op.drop_table("mission_destinations")
    op.drop_table("missions")
    op.drop_table("dwarf_planets")
    op.drop_table("planets")
