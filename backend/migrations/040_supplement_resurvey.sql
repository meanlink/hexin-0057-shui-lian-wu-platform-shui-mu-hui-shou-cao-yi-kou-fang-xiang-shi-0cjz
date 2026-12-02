ALTER TABLE baffle_moves
    DROP CONSTRAINT baffle_moves_trial_ref_aim_cell_fkey,
    DROP CONSTRAINT baffle_moves_trial_ref_basin_code_fkey,
    ADD COLUMN surface_seq smallint NOT NULL DEFAULT 1;
ALTER TABLE spill_cells
    DROP CONSTRAINT spill_cells_trial_ref_basin_code_fkey,
    DROP CONSTRAINT spill_cells_pkey,
    ADD COLUMN surface_seq smallint NOT NULL DEFAULT 1,
    ADD PRIMARY KEY (trial_ref, surface_seq, cell_code);
ALTER TABLE spill_surfaces
    DROP CONSTRAINT spill_surfaces_trial_ref_basin_code_key,
    DROP CONSTRAINT spill_surfaces_pkey,
    ADD COLUMN surface_seq smallint NOT NULL DEFAULT 1,
    ADD COLUMN status text NOT NULL DEFAULT 'active',
    ADD PRIMARY KEY (trial_ref, surface_seq),
    ADD CHECK (status IN ('active', 'superseded'));
ALTER TABLE spill_cells
    ADD CONSTRAINT spill_cells_trial_ref_surface_seq_fkey
    FOREIGN KEY (trial_ref, surface_seq) REFERENCES spill_surfaces(trial_ref, surface_seq);
ALTER TABLE baffle_moves
    ADD CONSTRAINT baffle_moves_trial_ref_surface_seq_fkey
    FOREIGN KEY (trial_ref, surface_seq) REFERENCES spill_surfaces(trial_ref, surface_seq),
    ADD CONSTRAINT baffle_moves_trial_ref_surface_seq_aim_cell_fkey
    FOREIGN KEY (trial_ref, surface_seq, aim_cell) REFERENCES spill_cells(trial_ref, surface_seq, cell_code);
CREATE UNIQUE INDEX spill_surfaces_single_active
    ON spill_surfaces (trial_ref) WHERE status = 'active';
CREATE TABLE supplement_plans (
    trial_ref text PRIMARY KEY REFERENCES catchment_trials(ref),
    designated_cell text NOT NULL,
    baseline_seq smallint NOT NULL,
    crossed_count smallint NOT NULL CHECK (crossed_count >= 0),
    created_by text NOT NULL REFERENCES users(username),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (trial_ref, designated_cell),
    FOREIGN KEY (trial_ref, baseline_seq) REFERENCES spill_surfaces(trial_ref, surface_seq)
);
CREATE TABLE supplement_readings (
    trial_ref text PRIMARY KEY REFERENCES supplement_plans(trial_ref),
    cell_code text NOT NULL,
    ml numeric(6,2) NOT NULL CHECK (ml BETWEEN 0 AND 200),
    measured_by text NOT NULL REFERENCES users(username),
    measured_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (trial_ref, cell_code) REFERENCES supplement_plans(trial_ref, designated_cell)
);
