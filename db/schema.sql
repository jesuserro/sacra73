--liquibase formatted sql
-- SPDX-License-Identifier: Apache-2.0

--changeset sacra73:001-foundation
CREATE SCHEMA source;
CREATE SCHEMA scripture;

CREATE TABLE source.revision (
    source_id text NOT NULL CHECK (source_id <> ''),
    version text NOT NULL CHECK (version <> ''),
    sha256 text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    provenance_uri text NOT NULL CHECK (provenance_uri <> ''),
    PRIMARY KEY (source_id, version)
);

-- A missing decision conveys no publication permission.
CREATE TABLE source.publication_approval (
    source_id text NOT NULL,
    version text NOT NULL,
    format text NOT NULL CHECK (format <> ''),
    license text NOT NULL CHECK (license <> ''),
    reviewer text NOT NULL CHECK (reviewer <> ''),
    decided_on date NOT NULL,
    scope text NOT NULL CHECK (scope <> ''),
    PRIMARY KEY (source_id, version, format),
    FOREIGN KEY (source_id, version) REFERENCES source.revision
);

CREATE TABLE scripture.book (
    -- IDs in this table belong to the sacra73 namespace.
    book_id text PRIMARY KEY CHECK (book_id ~ '^[A-Z0-9]{3}$' AND book_id NOT IN ('ESG', 'DAG'))
);

CREATE TABLE scripture.canon_member (
    canon_id text NOT NULL CHECK (canon_id <> ''),
    book_id text NOT NULL REFERENCES scripture.book,
    position smallint NOT NULL CHECK (position > 0),
    testament text NOT NULL CHECK (testament IN ('OT', 'NT')),
    source_id text NOT NULL,
    source_version text NOT NULL,
    PRIMARY KEY (canon_id, book_id),
    UNIQUE (canon_id, position),
    FOREIGN KEY (source_id, source_version) REFERENCES source.revision
);

CREATE TABLE scripture.book_name (
    canon_id text NOT NULL,
    book_id text NOT NULL,
    language text NOT NULL CHECK (language <> ''),
    label text NOT NULL CHECK (btrim(label) <> ''),
    PRIMARY KEY (canon_id, book_id, language),
    FOREIGN KEY (canon_id, book_id) REFERENCES scripture.canon_member
);

CREATE TABLE scripture.versification (
    versification_id text NOT NULL CHECK (versification_id <> ''),
    version text NOT NULL CHECK (version <> ''),
    source_id text NOT NULL,
    source_version text NOT NULL,
    PRIMARY KEY (versification_id, version),
    FOREIGN KEY (source_id, source_version) REFERENCES source.revision
);

CREATE TABLE scripture.edition (
    edition_id text NOT NULL CHECK (edition_id <> ''),
    source_id text NOT NULL,
    source_version text NOT NULL,
    versification_id text NOT NULL,
    versification_version text NOT NULL,
    PRIMARY KEY (edition_id, source_id, source_version),
    UNIQUE (edition_id, source_id, source_version, versification_id, versification_version),
    FOREIGN KEY (source_id, source_version) REFERENCES source.revision,
    FOREIGN KEY (versification_id, versification_version) REFERENCES scripture.versification
);

CREATE TABLE scripture.chapter (
    versification_id text NOT NULL,
    version text NOT NULL,
    book_id text NOT NULL REFERENCES scripture.book,
    chapter integer NOT NULL CHECK (chapter > 0),
    PRIMARY KEY (versification_id, version, book_id, chapter),
    FOREIGN KEY (versification_id, version) REFERENCES scripture.versification
);

CREATE TABLE scripture.verse (
    versification_id text NOT NULL,
    version text NOT NULL,
    book_id text NOT NULL,
    chapter integer NOT NULL,
    verse integer NOT NULL CHECK (verse >= 0),
    -- Segment 0 denotes the whole verse. Positive values order segments.
    segment integer NOT NULL DEFAULT 0 CHECK (segment >= 0),
    PRIMARY KEY (versification_id, version, book_id, chapter, verse, segment),
    FOREIGN KEY (versification_id, version, book_id, chapter) REFERENCES scripture.chapter
);

CREATE TABLE scripture.verse_text (
    edition_id text NOT NULL,
    source_id text NOT NULL,
    source_version text NOT NULL,
    versification_id text NOT NULL,
    version text NOT NULL,
    book_id text NOT NULL,
    chapter integer NOT NULL,
    verse integer NOT NULL,
    segment integer NOT NULL,
    native_book text NOT NULL CHECK (native_book <> ''),
    native_chapter text NOT NULL CHECK (native_chapter <> ''),
    native_verse text NOT NULL CHECK (native_verse <> ''),
    native_segment text CHECK (native_segment <> ''),
    wording text NOT NULL CHECK (wording <> ''),
    PRIMARY KEY (edition_id, source_id, source_version, book_id, chapter, verse, segment),
    UNIQUE NULLS NOT DISTINCT
        (edition_id, source_id, source_version, native_book, native_chapter, native_verse, native_segment),
    FOREIGN KEY (edition_id, source_id, source_version, versification_id, version)
        REFERENCES scripture.edition (edition_id, source_id, source_version, versification_id, versification_version),
    FOREIGN KEY (versification_id, version, book_id, chapter, verse, segment) REFERENCES scripture.verse
);

CREATE TABLE scripture.passage (
    passage_id text NOT NULL CHECK (passage_id <> ''),
    versification_id text NOT NULL,
    version text NOT NULL,
    PRIMARY KEY (passage_id, versification_id, version),
    FOREIGN KEY (versification_id, version) REFERENCES scripture.versification
);

CREATE TABLE scripture.passage_span (
    passage_id text NOT NULL,
    versification_id text NOT NULL,
    version text NOT NULL,
    position integer NOT NULL CHECK (position > 0),
    book_id text NOT NULL,
    first_chapter integer NOT NULL,
    first_verse integer NOT NULL,
    first_segment integer NOT NULL,
    last_chapter integer NOT NULL,
    last_verse integer NOT NULL,
    last_segment integer NOT NULL,
    PRIMARY KEY (passage_id, versification_id, version, position),
    FOREIGN KEY (passage_id, versification_id, version) REFERENCES scripture.passage,
    FOREIGN KEY (versification_id, version, book_id, first_chapter, first_verse, first_segment)
        REFERENCES scripture.verse,
    FOREIGN KEY (versification_id, version, book_id, last_chapter, last_verse, last_segment)
        REFERENCES scripture.verse,
    CHECK ((first_chapter, first_verse, first_segment) <= (last_chapter, last_verse, last_segment))
);

CREATE TABLE scripture.passage_mapping (
    mapping_id text PRIMARY KEY CHECK (mapping_id <> ''),
    source_id text NOT NULL,
    source_version text NOT NULL,
    from_passage text NOT NULL,
    from_versification text NOT NULL,
    from_version text NOT NULL,
    to_passage text,
    to_versification text NOT NULL,
    to_version text NOT NULL,
    kind text NOT NULL CHECK (kind IN ('equivalent', 'split', 'join', 'omission', 'uncertain')),
    CHECK ((kind = 'omission') = (to_passage IS NULL)),
    FOREIGN KEY (source_id, source_version) REFERENCES source.revision,
    FOREIGN KEY (from_passage, from_versification, from_version) REFERENCES scripture.passage,
    FOREIGN KEY (to_versification, to_version) REFERENCES scripture.versification,
    FOREIGN KEY (to_passage, to_versification, to_version) REFERENCES scripture.passage
);

CREATE INDEX verse_text_coordinate ON scripture.verse_text
    (versification_id, version, book_id, chapter, verse, segment);
CREATE INDEX passage_mapping_from ON scripture.passage_mapping (from_passage, from_versification, from_version);
CREATE INDEX passage_mapping_to ON scripture.passage_mapping (to_passage, to_versification, to_version);

GRANT USAGE ON SCHEMA source, scripture TO s73_ingest;
GRANT SELECT, INSERT ON source.revision, source.publication_approval,
    scripture.book, scripture.canon_member, scripture.book_name TO s73_ingest;
GRANT USAGE ON SCHEMA scripture TO s73_reader;
GRANT SELECT ON scripture.book, scripture.canon_member, scripture.book_name TO s73_reader;

--changeset sacra73:002-native-scripture
CREATE TABLE source.ingestion_authorization (
    edition_id text NOT NULL,
    source_id text NOT NULL,
    source_version text NOT NULL,
    archive_sha256 text NOT NULL CHECK (archive_sha256 ~ '^[0-9a-f]{64}$'),
    title text NOT NULL CHECK (title <> ''),
    language text NOT NULL CHECK (language <> ''),
    edition_version text NOT NULL CHECK (edition_version <> ''),
    PRIMARY KEY (edition_id, source_id, source_version),
    FOREIGN KEY (edition_id, source_id, source_version) REFERENCES scripture.edition
);

CREATE TABLE scripture.native_book (
    edition_id text NOT NULL,
    source_id text NOT NULL,
    source_version text NOT NULL,
    native_book text NOT NULL CHECK (native_book <> ''),
    book_id text NOT NULL REFERENCES scripture.book,
    source_position integer NOT NULL CHECK (source_position > 0),
    member text NOT NULL CHECK (member <> ''),
    member_sha256 text NOT NULL CHECK (member_sha256 ~ '^[0-9a-f]{64}$'),
    PRIMARY KEY (edition_id, source_id, source_version, native_book),
    UNIQUE (edition_id, source_id, source_version, source_position),
    UNIQUE (edition_id, source_id, source_version, book_id),
    FOREIGN KEY (edition_id, source_id, source_version) REFERENCES source.ingestion_authorization
);

CREATE TABLE scripture.native_chapter (
    edition_id text NOT NULL,
    source_id text NOT NULL,
    source_version text NOT NULL,
    native_book text NOT NULL,
    chapter_label text NOT NULL CHECK (chapter_label <> ''),
    position integer NOT NULL CHECK (position > 0),
    PRIMARY KEY (edition_id, source_id, source_version, native_book, chapter_label),
    UNIQUE (edition_id, source_id, source_version, native_book, position),
    FOREIGN KEY (edition_id, source_id, source_version, native_book)
        REFERENCES scripture.native_book
);

CREATE TABLE scripture.native_unit (
    edition_id text NOT NULL,
    source_id text NOT NULL,
    source_version text NOT NULL,
    native_book text NOT NULL,
    chapter_label text NOT NULL,
    locator text NOT NULL CHECK (locator <> ''),
    verse_label text NOT NULL CHECK (verse_label <> ''),
    first_verse integer NOT NULL CHECK (first_verse >= 0),
    first_segment text NOT NULL,
    last_verse integer NOT NULL,
    last_segment text NOT NULL,
    position integer NOT NULL CHECK (position > 0),
    start_byte integer NOT NULL CHECK (start_byte >= 0),
    end_byte integer NOT NULL CHECK (end_byte > start_byte),
    wording text NOT NULL,
    PRIMARY KEY (edition_id, source_id, source_version, locator),
    UNIQUE (edition_id, source_id, source_version, native_book, position),
    UNIQUE (edition_id, source_id, source_version, native_book, chapter_label, verse_label),
    FOREIGN KEY (edition_id, source_id, source_version, native_book, chapter_label)
        REFERENCES scripture.native_chapter,
    CHECK ((first_verse, first_segment COLLATE "C") <= (last_verse, last_segment COLLATE "C"))
);

GRANT SELECT ON source.ingestion_authorization, scripture.edition TO s73_ingest;
GRANT SELECT, INSERT ON scripture.native_book, scripture.native_chapter,
    scripture.native_unit TO s73_ingest;

-- Added to the unpublished schema revision 2 before canonical activation.
CREATE TABLE scripture.native_structural_unit (
    edition_id text NOT NULL,
    source_id text NOT NULL,
    source_version text NOT NULL,
    native_book text NOT NULL,
    chapter_label text NOT NULL,
    locator text NOT NULL CHECK (locator <> ''),
    kind text NOT NULL,
    marker text NOT NULL,
    start_byte integer NOT NULL CHECK (start_byte >= 0),
    end_byte integer NOT NULL CHECK (end_byte > start_byte),
    wording text NOT NULL CHECK (wording <> ''),
    PRIMARY KEY (edition_id, source_id, source_version, locator),
    UNIQUE (edition_id, source_id, source_version, native_book, start_byte),
    FOREIGN KEY (edition_id, source_id, source_version, native_book, chapter_label)
        REFERENCES scripture.native_chapter,
    CHECK (
        (native_book = 'PSA' AND marker = 'd' AND
            ((chapter_label = '119' AND kind = 'psalm-acrostic-title')
             OR (chapter_label <> '119' AND kind = 'psalm-superscription')))
        OR (native_book = 'SIR' AND chapter_label = '51'
            AND marker = 'p' AND kind = 'sirach-prayer-heading')
    )
);

GRANT SELECT, INSERT ON scripture.native_structural_unit TO s73_ingest;

--changeset sacra73:003-native-outlines splitStatements:false
CREATE SCHEMA outline;

CREATE TABLE scripture.native_passage (
    passage_id text PRIMARY KEY CHECK (passage_id <> ''),
    edition_id text NOT NULL,
    source_id text NOT NULL,
    source_version text NOT NULL,
    UNIQUE (passage_id, edition_id, source_id, source_version),
    FOREIGN KEY (edition_id, source_id, source_version)
        REFERENCES source.ingestion_authorization
);

CREATE TABLE scripture.native_passage_span (
    passage_id text NOT NULL,
    position integer NOT NULL CHECK (position > 0),
    edition_id text NOT NULL,
    source_id text NOT NULL,
    source_version text NOT NULL,
    numbered_locator text,
    structural_locator text,
    PRIMARY KEY (passage_id, position),
    FOREIGN KEY (passage_id, edition_id, source_id, source_version)
        REFERENCES scripture.native_passage (passage_id, edition_id, source_id, source_version),
    FOREIGN KEY (edition_id, source_id, source_version, numbered_locator)
        REFERENCES scripture.native_unit,
    FOREIGN KEY (edition_id, source_id, source_version, structural_locator)
        REFERENCES scripture.native_structural_unit,
    CHECK (num_nonnulls(numbered_locator, structural_locator) = 1)
);

CREATE TABLE outline.identity (
    outline_id text PRIMARY KEY CHECK (outline_id <> ''),
    kind text NOT NULL CHECK (kind IN ('native', 'editorial'))
);

CREATE TABLE outline.revision (
    outline_id text NOT NULL REFERENCES outline.identity,
    revision integer NOT NULL CHECK (revision > 0),
    predecessor integer,
    content_sha256 text NOT NULL CHECK (content_sha256 ~ '^[0-9a-f]{64}$'),
    reason text NOT NULL CHECK (reason <> ''),
    reviewer text NOT NULL CHECK (reviewer <> ''),
    reviewed_on date NOT NULL,
    rights text NOT NULL CHECK (rights <> ''),
    PRIMARY KEY (outline_id, revision),
    FOREIGN KEY (outline_id, predecessor) REFERENCES outline.revision,
    CHECK ((revision = 1 AND predecessor IS NULL)
        OR (revision > 1 AND predecessor IS NOT NULL AND predecessor = revision - 1))
);

CREATE TABLE outline.section (
    outline_id text NOT NULL,
    revision integer NOT NULL,
    section_id text NOT NULL CHECK (section_id <> ''),
    position integer NOT NULL CHECK (position > 0),
    parent_position integer CHECK (parent_position > 0 AND parent_position < position),
    evidence jsonb NOT NULL CHECK (jsonb_typeof(evidence) = 'object' AND evidence <> '{}'),
    PRIMARY KEY (outline_id, revision, section_id),
    UNIQUE (outline_id, revision, position),
    FOREIGN KEY (outline_id, revision) REFERENCES outline.revision DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (outline_id, revision, parent_position)
        REFERENCES outline.section (outline_id, revision, position)
);

CREATE TABLE outline.title (
    outline_id text NOT NULL,
    revision integer NOT NULL,
    section_id text NOT NULL,
    language text NOT NULL CHECK (language <> ''),
    wording text NOT NULL CHECK (wording <> ''),
    PRIMARY KEY (outline_id, revision, section_id, language),
    FOREIGN KEY (outline_id, revision, section_id) REFERENCES outline.section
);

CREATE TABLE outline.section_passage (
    outline_id text NOT NULL,
    revision integer NOT NULL,
    section_id text NOT NULL,
    position integer NOT NULL CHECK (position > 0),
    passage_id text NOT NULL REFERENCES scripture.native_passage,
    start_basis text NOT NULL CHECK (start_basis IN ('explicit', 'inferred')),
    end_basis text NOT NULL CHECK (end_basis IN ('explicit', 'inferred')),
    PRIMARY KEY (outline_id, revision, section_id, position),
    FOREIGN KEY (outline_id, revision, section_id) REFERENCES outline.section
);

-- The exact archive member is resolved through native_book.
CREATE TABLE outline.marker (
    edition_id text NOT NULL,
    source_id text NOT NULL,
    source_version text NOT NULL,
    native_book text NOT NULL,
    start_byte integer NOT NULL CHECK (start_byte >= 0),
    end_byte integer NOT NULL CHECK (end_byte > start_byte),
    marker text NOT NULL CHECK (marker IN ('s1', 'ms1', 'is1', 'sp', 'toc1', 'd', 'p')),
    rights text NOT NULL CHECK (rights IN ('private-metadata', 'approved-native-text')),
    PRIMARY KEY (edition_id, source_id, source_version, native_book, start_byte),
    FOREIGN KEY (edition_id, source_id, source_version, native_book)
        REFERENCES scripture.native_book
);

CREATE FUNCTION outline.guard_accepted() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog AS $$
BEGIN
    IF TG_OP <> 'INSERT' THEN
        RAISE EXCEPTION 'outline and passage records are append-only';
    END IF;
    -- Serialize revisions and their children per outline, including competing
    -- repeatable-read writers. The no-op write also serves as a snapshot fence.
    UPDATE outline.identity SET kind = kind WHERE outline_id = NEW.outline_id;
    IF NOT FOUND THEN
        RAISE foreign_key_violation USING MESSAGE = 'missing outline identity';
    END IF;
    IF EXISTS (
        SELECT 1 FROM outline.revision r
        WHERE (r.outline_id, r.revision) = (NEW.outline_id, NEW.revision)
    ) THEN
        RAISE EXCEPTION 'accepted outline revision is immutable';
    END IF;
    IF TG_TABLE_NAME = 'revision' THEN
        IF EXISTS (
            SELECT 1 FROM outline.revision r
            WHERE (r.outline_id, r.revision, r.content_sha256) =
                (NEW.outline_id, NEW.predecessor, NEW.content_sha256)
        ) THEN
            RAISE EXCEPTION 'outline revision repeats its predecessor';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

CREATE FUNCTION outline.reject_mutation() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog AS $$
BEGIN
    RAISE EXCEPTION 'outline and passage records are append-only';
END;
$$;

CREATE FUNCTION outline.guard_span() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog AS $$
BEGIN
    -- Lock and version the passage row to serialize with section attachment.
    UPDATE scripture.native_passage SET passage_id = passage_id
        WHERE passage_id = NEW.passage_id;
    IF NOT FOUND THEN
        RAISE foreign_key_violation USING MESSAGE = 'missing native passage';
    END IF;
    IF EXISTS (SELECT 1 FROM outline.section_passage WHERE passage_id = NEW.passage_id) THEN
        RAISE EXCEPTION 'linked native passage is immutable';
    END IF;
    RETURN NEW;
END;
$$;

CREATE FUNCTION outline.guard_link() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog AS $$
BEGIN
    UPDATE scripture.native_passage SET passage_id = passage_id
        WHERE passage_id = NEW.passage_id;
    IF NOT EXISTS (
        SELECT 1 FROM scripture.native_passage_span WHERE passage_id = NEW.passage_id
    ) THEN
        RAISE EXCEPTION 'native passage must contain a span';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER revision_insert BEFORE INSERT ON outline.revision
    FOR EACH ROW EXECUTE FUNCTION outline.guard_accepted();
CREATE TRIGGER revision_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON outline.revision
    FOR EACH STATEMENT EXECUTE FUNCTION outline.reject_mutation();
CREATE TRIGGER section_guard BEFORE INSERT OR UPDATE OR DELETE ON outline.section
    FOR EACH ROW EXECUTE FUNCTION outline.guard_accepted();
CREATE TRIGGER title_guard BEFORE INSERT OR UPDATE OR DELETE ON outline.title
    FOR EACH ROW EXECUTE FUNCTION outline.guard_accepted();
CREATE TRIGGER section_passage_guard BEFORE INSERT OR UPDATE OR DELETE ON outline.section_passage
    FOR EACH ROW EXECUTE FUNCTION outline.guard_accepted();
CREATE TRIGGER section_passage_nonempty BEFORE INSERT ON outline.section_passage
    FOR EACH ROW EXECUTE FUNCTION outline.guard_link();
CREATE TRIGGER native_span_unlinked BEFORE INSERT ON scripture.native_passage_span
    FOR EACH ROW EXECUTE FUNCTION outline.guard_span();
CREATE TRIGGER native_span_immutable BEFORE UPDATE OR DELETE OR TRUNCATE
    ON scripture.native_passage_span FOR EACH STATEMENT EXECUTE FUNCTION outline.reject_mutation();
CREATE TRIGGER native_passage_update BEFORE UPDATE ON scripture.native_passage
    FOR EACH ROW WHEN (OLD IS DISTINCT FROM NEW) EXECUTE FUNCTION outline.reject_mutation();
CREATE TRIGGER outline_identity_update BEFORE UPDATE ON outline.identity
    FOR EACH ROW WHEN (OLD IS DISTINCT FROM NEW) EXECUTE FUNCTION outline.reject_mutation();
CREATE TRIGGER native_passage_delete BEFORE DELETE OR TRUNCATE ON scripture.native_passage
    FOR EACH STATEMENT EXECUTE FUNCTION outline.reject_mutation();
CREATE TRIGGER marker_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON outline.marker
    FOR EACH STATEMENT EXECUTE FUNCTION outline.reject_mutation();
CREATE TRIGGER section_truncate BEFORE TRUNCATE ON outline.section
    FOR EACH STATEMENT EXECUTE FUNCTION outline.reject_mutation();
CREATE TRIGGER title_truncate BEFORE TRUNCATE ON outline.title
    FOR EACH STATEMENT EXECUTE FUNCTION outline.reject_mutation();
CREATE TRIGGER link_truncate BEFORE TRUNCATE ON outline.section_passage
    FOR EACH STATEMENT EXECUTE FUNCTION outline.reject_mutation();

--changeset sacra73:004-connections splitStatements:false
-- Directed passage connections. Each revision is an immutable, reviewed set of
-- links between native passages of an ingested edition. A link records its
-- evidence and keeps unresolved targets explicit instead of dropping them.
CREATE SCHEMA connection;

CREATE TABLE connection.identity (
    dataset_id text PRIMARY KEY CHECK (dataset_id ~ '^s73\.xref\.[a-z0-9]+$')
);

CREATE TABLE connection.revision (
    dataset_id text NOT NULL REFERENCES connection.identity,
    revision integer NOT NULL CHECK (revision > 0),
    predecessor integer,
    content_sha256 text NOT NULL CHECK (content_sha256 ~ '^[0-9a-f]{64}$'),
    basis text NOT NULL CHECK (basis <> ''),
    coverage text NOT NULL CHECK (coverage IN ('partial', 'complete')),
    reason text NOT NULL CHECK (reason <> ''),
    reviewer text NOT NULL CHECK (reviewer <> ''),
    reviewed_on date NOT NULL,
    rights text NOT NULL CHECK (rights <> ''),
    PRIMARY KEY (dataset_id, revision),
    FOREIGN KEY (dataset_id, predecessor) REFERENCES connection.revision,
    CHECK ((revision = 1 AND predecessor IS NULL)
        OR (revision > 1 AND predecessor IS NOT NULL AND predecessor = revision - 1))
);

CREATE TABLE connection.link (
    dataset_id text NOT NULL,
    revision integer NOT NULL,
    -- Stable across revisions: a digest of the dataset, source range, target
    -- identity and relation, independent of position.
    link_id text NOT NULL,
    position integer NOT NULL CHECK (position > 0),
    direction text NOT NULL CHECK (direction = 'source-to-target'),
    relation text NOT NULL CHECK (relation IN ('explicit-quotation', 'explicit-reference')),
    source_passage text NOT NULL REFERENCES scripture.native_passage,
    target_passage text REFERENCES scripture.native_passage,
    -- Stable target identity: the mapped passage, or an explicit unresolved
    -- claim with its canon book when the source identifies one.
    target_key text NOT NULL CHECK (target_key <> ''),
    target_book text REFERENCES scripture.book,
    resolution text NOT NULL CHECK (resolution IN ('mapped', 'unresolved')),
    confidence text CHECK (confidence IN ('high', 'medium', 'low')),
    evidence jsonb NOT NULL CHECK (jsonb_typeof(evidence) = 'object' AND evidence <> '{}'),
    PRIMARY KEY (dataset_id, revision, link_id),
    UNIQUE (dataset_id, revision, position),
    UNIQUE (dataset_id, revision, source_passage, relation, target_key),
    FOREIGN KEY (dataset_id, revision) REFERENCES connection.revision DEFERRABLE INITIALLY DEFERRED,
    CHECK (link_id = dataset_id || '.' || right(link_id, 16) AND right(link_id, 16) ~ '^[0-9a-f]{16}$'),
    CHECK ((resolution = 'mapped') = (target_passage IS NOT NULL)),
    CHECK (CASE resolution
        WHEN 'mapped' THEN target_key = target_passage AND target_book IS NULL
        ELSE target_key = 'unresolved:' || coalesce(target_book, 'canon') || ':'
            || substring(target_key from '[^:]+$')
            AND target_key ~ '^unresolved:([A-Z0-9]{3}|canon):[a-z0-9]+(-[a-z0-9]+)*$'
    END),
    CHECK ((resolution = 'mapped') = (confidence IS NOT NULL)),
    CHECK (source_passage IS DISTINCT FROM target_passage)
);

CREATE INDEX link_target ON connection.link (target_passage);

CREATE FUNCTION connection.guard_accepted() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog AS $$
BEGIN
    IF TG_OP <> 'INSERT' THEN
        RAISE EXCEPTION 'connection records are append-only';
    END IF;
    -- Serialize revisions and their links per dataset.
    PERFORM 1 FROM connection.identity WHERE dataset_id = NEW.dataset_id FOR UPDATE;
    IF NOT FOUND THEN
        RAISE foreign_key_violation USING MESSAGE = 'missing connection identity';
    END IF;
    IF EXISTS (
        SELECT 1 FROM connection.revision r
        WHERE (r.dataset_id, r.revision) = (NEW.dataset_id, NEW.revision)
    ) THEN
        RAISE EXCEPTION 'accepted connection revision is immutable';
    END IF;
    IF TG_TABLE_NAME = 'revision' THEN
        IF EXISTS (
            SELECT 1 FROM connection.revision r
            WHERE (r.dataset_id, r.revision, r.content_sha256) =
                (NEW.dataset_id, NEW.predecessor, NEW.content_sha256)
        ) THEN
            RAISE EXCEPTION 'connection revision repeats its predecessor';
        END IF;
    END IF;
    IF TG_TABLE_NAME = 'link' THEN
        -- Lock the linked passages and require spans, as outline links do.
        PERFORM 1 FROM scripture.native_passage
            WHERE passage_id IN (NEW.source_passage, NEW.target_passage) FOR UPDATE;
        IF NOT EXISTS (
            SELECT 1 FROM scripture.native_passage_span WHERE passage_id = NEW.source_passage
        ) OR (NEW.target_passage IS NOT NULL AND NOT EXISTS (
            SELECT 1 FROM scripture.native_passage_span WHERE passage_id = NEW.target_passage
        )) THEN
            RAISE EXCEPTION 'native passage must contain a span';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER connection_revision_insert BEFORE INSERT ON connection.revision
    FOR EACH ROW EXECUTE FUNCTION connection.guard_accepted();
CREATE TRIGGER connection_link_guard BEFORE INSERT OR UPDATE OR DELETE ON connection.link
    FOR EACH ROW EXECUTE FUNCTION connection.guard_accepted();
CREATE TRIGGER connection_revision_immutable BEFORE UPDATE OR DELETE OR TRUNCATE
    ON connection.revision FOR EACH STATEMENT EXECUTE FUNCTION outline.reject_mutation();
CREATE TRIGGER connection_link_truncate BEFORE TRUNCATE ON connection.link
    FOR EACH STATEMENT EXECUTE FUNCTION outline.reject_mutation();
CREATE TRIGGER connection_identity_update BEFORE UPDATE ON connection.identity
    FOR EACH ROW WHEN (OLD IS DISTINCT FROM NEW) EXECUTE FUNCTION outline.reject_mutation();

-- A native passage linked by a connection is immutable as well.
CREATE OR REPLACE FUNCTION outline.guard_span() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog AS $$
BEGIN
    -- Lock and version the passage row to serialize with section attachment.
    UPDATE scripture.native_passage SET passage_id = passage_id
        WHERE passage_id = NEW.passage_id;
    IF NOT FOUND THEN
        RAISE foreign_key_violation USING MESSAGE = 'missing native passage';
    END IF;
    IF EXISTS (SELECT 1 FROM outline.section_passage WHERE passage_id = NEW.passage_id)
        OR EXISTS (
            SELECT 1 FROM connection.link
            WHERE NEW.passage_id IN (source_passage, target_passage)
        )
    THEN
        RAISE EXCEPTION 'linked native passage is immutable';
    END IF;
    RETURN NEW;
END;
$$;

--changeset sacra73:005-atlas-assertions splitStatements:false
CREATE SCHEMA atlas;

CREATE TABLE atlas.place (
    place_id text PRIMARY KEY CHECK (place_id ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
    name text NOT NULL CHECK (btrim(name) <> ''),
    kind text NOT NULL CHECK (kind ~ '^[a-z][a-z_]*$')
);
CREATE INDEX place_name ON atlas.place (name);

CREATE TABLE atlas.alias (
    place_id text REFERENCES atlas.place,
    name text CHECK (btrim(name) <> ''),
    language text CHECK (btrim(language) <> ''),
    source_id text NOT NULL,
    source_version text NOT NULL,
    PRIMARY KEY (place_id, name, language, source_id, source_version),
    FOREIGN KEY (source_id, source_version) REFERENCES source.revision
);
CREATE INDEX alias_name ON atlas.alias (name);

-- A position is two decimal degrees in longitude, latitude order.
CREATE FUNCTION atlas.valid_position(pos jsonb) RETURNS boolean
LANGUAGE plpgsql IMMUTABLE STRICT AS $$
BEGIN
    IF jsonb_typeof(pos) <> 'array' THEN RETURN false; END IF;
    IF jsonb_array_length(pos) <> 2
        OR jsonb_typeof(pos->0) <> 'number' OR jsonb_typeof(pos->1) <> 'number' THEN
        RETURN false;
    END IF;
    RETURN (pos->>0)::numeric BETWEEN -180 AND 180
        AND (pos->>1)::numeric BETWEEN -90 AND 90 AND pos <> '[0,0]'::jsonb;
END;
$$;

-- Test the path before casting to polygon. Check signed area, winding
-- and intersections between non-adjacent edges, including self-touching.
CREATE FUNCTION atlas.valid_path(coords jsonb, ring boolean, exterior boolean)
RETURNS boolean LANGUAGE plpgsql IMMUTABLE STRICT AS $$
DECLARE
    n integer;
    vertices point[] := '{}';
    p jsonb;
    prev jsonb;
    area numeric := 0;
    i integer;
    j integer;
BEGIN
    IF jsonb_typeof(coords) <> 'array' THEN RETURN false; END IF;
    n := jsonb_array_length(coords);
    IF n < 2 OR (ring AND (n < 4 OR coords->0 <> coords->-1)) THEN
        RETURN false;
    END IF;
    FOR p IN SELECT value FROM jsonb_array_elements(coords) LOOP
        IF NOT atlas.valid_position(p) OR p = prev THEN RETURN false; END IF;
        IF prev IS NOT NULL THEN
            IF abs((prev->>0)::numeric - (p->>0)::numeric) > 180 THEN RETURN false; END IF;
            area := area + (prev->>0)::numeric * (p->>1)::numeric
                         - (prev->>1)::numeric * (p->>0)::numeric;
        END IF;
        IF ring THEN
            vertices := array_append(vertices, point((p->>0)::float8, (p->>1)::float8));
        END IF;
        prev := p;
    END LOOP;
    IF NOT ring THEN RETURN true; END IF;
    IF area = 0 OR (area > 0) <> exterior THEN RETURN false; END IF;
    FOR i IN 1..n-1 LOOP
        IF vertices[i] ~= vertices[i+1] THEN RETURN false; END IF;
        FOR j IN i+2..n-1 LOOP
            IF i = 1 AND j = n-1 THEN CONTINUE; END IF;
            IF lseg(vertices[i], vertices[i+1]) ?# lseg(vertices[j], vertices[j+1]) THEN
                RETURN false;
            END IF;
        END LOOP;
    END LOOP;
    RETURN true;
END;
$$;

-- A conservative subset: holes strictly inside the shell, disjoint
-- holes and disjoint component shells. Reject ambiguous boundary contacts.
CREATE FUNCTION atlas.valid_geometry(geom jsonb) RETURNS boolean
LANGUAGE plpgsql IMMUTABLE STRICT AS $$
DECLARE
    shape text := geom->>'type';
    items jsonb := geom->'coordinates';
    item jsonb;
    ring jsonb;
    shell polygon;
    hole polygon;
    prior polygon;
    shells polygon[] := '{}';
    holes polygon[];
    vertices point[];
BEGIN
    IF jsonb_typeof(geom) <> 'object' THEN RETURN false; END IF;
    IF NOT (geom ?& ARRAY['type','coordinates'])
        OR geom - 'type' - 'coordinates' <> '{}'::jsonb
        OR jsonb_typeof(items) <> 'array' OR shape IS NULL THEN RETURN false; END IF;
    IF jsonb_array_length(items) = 0 THEN RETURN false; END IF;
    IF shape = 'Point' THEN RETURN atlas.valid_position(items); END IF;
    IF shape IN ('LineString','Polygon') THEN items := jsonb_build_array(items); END IF;
    FOR item IN SELECT value FROM jsonb_array_elements(items) LOOP
        CASE shape
        WHEN 'MultiPoint' THEN
            IF NOT atlas.valid_position(item) THEN RETURN false; END IF;
        WHEN 'LineString','MultiLineString' THEN
            IF NOT atlas.valid_path(item, false, false) THEN RETURN false; END IF;
        WHEN 'Polygon','MultiPolygon' THEN
            IF jsonb_typeof(item) <> 'array' THEN RETURN false; END IF;
            IF jsonb_array_length(item) = 0 THEN RETURN false; END IF;
            shell := NULL;
            holes := '{}';
            FOR ring IN SELECT value FROM jsonb_array_elements(item) LOOP
                IF NOT atlas.valid_path(ring, true, shell IS NULL) THEN RETURN false; END IF;
                SELECT array_agg(point((v->>0)::float8, (v->>1)::float8) ORDER BY idx)
                INTO vertices FROM jsonb_array_elements(ring) WITH ORDINALITY AS r(v, idx)
                WHERE idx < jsonb_array_length(ring);
                hole := polygon(path('(' || array_to_string(vertices, ',') || ')'));
                IF shell IS NULL THEN
                    FOREACH prior IN ARRAY shells LOOP
                        IF prior && hole THEN RETURN false; END IF;
                    END LOOP;
                    shell := hole;
                    shells := array_append(shells, shell);
                ELSE
                    IF NOT shell @> hole OR path(shell) ?# path(hole) THEN RETURN false; END IF;
                    FOREACH prior IN ARRAY holes LOOP
                        IF prior && hole THEN RETURN false; END IF;
                    END LOOP;
                    holes := array_append(holes, hole);
                END IF;
            END LOOP;
        ELSE RETURN false;
        END CASE;
    END LOOP;
    RETURN true;
END;
$$;

-- A null range records an unknown period. A missing endpoint is open.
CREATE DOMAIN atlas.year_interval AS numrange CHECK (
    NOT isempty(VALUE) AND NOT (lower_inf(VALUE) AND upper_inf(VALUE))
    AND (lower_inf(VALUE) OR (lower_inc(VALUE) AND abs(lower(VALUE)) < 'Infinity'::numeric))
    AND (upper_inf(VALUE) OR (upper_inc(VALUE) AND abs(upper(VALUE)) < 'Infinity'::numeric))
);

CREATE TABLE atlas.location (
    assertion_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    place_id text NOT NULL REFERENCES atlas.place,
    source_id text NOT NULL,
    source_version text NOT NULL,
    locator text NOT NULL CHECK (btrim(locator) <> ''),
    attribution text NOT NULL CHECK (btrim(attribution) <> ''),
    license text CHECK (btrim(license) <> ''),
    role text NOT NULL CHECK (role IN ('modern_representative','ancient_site','extent','course')),
    status text NOT NULL CHECK (status IN ('located','uncertain','unknown','unlocated')),
    reason text,
    period_label text CHECK (btrim(period_label) <> ''),
    -- Inclusive astronomical calendar years, open ends allowed.
    valid_years atlas.year_interval,
    geometry jsonb CHECK (atlas.valid_geometry(geometry)),
    accuracy_m numeric CHECK (accuracy_m > 0 AND accuracy_m < 'Infinity'::numeric),
    FOREIGN KEY (source_id, source_version) REFERENCES source.revision,
    CHECK (geometry IS NOT NULL OR (reason IS NOT NULL AND btrim(reason) <> '')),
    CHECK (status <> 'located' OR geometry IS NOT NULL),
    CHECK (status NOT IN ('unknown','unlocated') OR geometry IS NULL),
    CHECK (geometry IS NOT NULL OR accuracy_m IS NULL),
    CHECK (role <> 'modern_representative' OR geometry->>'type' = 'Point'),
    CHECK (lower(valid_years) = trunc(lower(valid_years))
        AND upper(valid_years) = trunc(upper(valid_years)))
);
CREATE INDEX location_place ON atlas.location (place_id, status);
CREATE INDEX location_source ON atlas.location (source_id, source_version);
CREATE INDEX location_period ON atlas.location USING gist (valid_years) WHERE valid_years IS NOT NULL;

-- The event slug belongs to the reviewed static Atlas. Multiple sources
-- may disagree. Never compare or convert values across axes implicitly.
CREATE TABLE atlas.event_time (
    assertion_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id text NOT NULL CHECK (event_id ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
    source_id text NOT NULL,
    source_version text NOT NULL,
    locator text NOT NULL CHECK (btrim(locator) <> ''),
    axis text CHECK (axis IN ('astronomical_gregorian','years_after_big_bang','years_before_1950')),
    years atlas.year_interval,
    month smallint,
    day smallint,
    precision text NOT NULL CHECK (precision IN ('unknown','year','month','day','fractional_year')),
    certainty text NOT NULL CHECK (certainty IN ('unknown','uncertain','approximate','asserted')),
    FOREIGN KEY (source_id, source_version) REFERENCES source.revision,
    CHECK ((years IS NULL) = (axis IS NULL)
        AND (years IS NULL) = (precision = 'unknown')
        AND (years IS NULL) = (certainty = 'unknown')),
    CHECK (axis = 'astronomical_gregorian' OR (month IS NULL AND day IS NULL
        AND lower(years) >= 0 AND upper(years) >= 0)),
    CHECK (precision = 'fractional_year' OR (lower(years) = trunc(lower(years))
        AND upper(years) = trunc(upper(years)))),
    CHECK (precision <> 'fractional_year' OR axis <> 'astronomical_gregorian'),
    CHECK ((month IS NOT NULL) = (precision IN ('month','day'))
        AND (day IS NOT NULL) = (precision = 'day')),
    CHECK (month IS NULL OR (month BETWEEN 1 AND 12 AND NOT lower_inf(years)
        AND lower(years) = upper(years))),
    CHECK (day BETWEEN 1 AND CASE
        WHEN month IN (4,6,9,11) THEN 30
        WHEN month = 2 THEN CASE WHEN mod(lower(years),400) = 0
            OR (mod(lower(years),4) = 0 AND mod(lower(years),100) <> 0) THEN 29 ELSE 28 END
        ELSE 31 END)
);
CREATE INDEX event_time_event ON atlas.event_time (event_id, axis);
CREATE INDEX event_time_source ON atlas.event_time (source_id, source_version);
CREATE INDEX event_time_years ON atlas.event_time USING gist (years) WHERE years IS NOT NULL;

--changeset sacra73:006-native-geometry splitStatements:false
-- Convert schema-5 JSONB GeoJSON to native geometry(Geometry,4326).
-- PostGIS must already exist; the image admin or an explicit admin
-- CREATE EXTENSION installs it. Application roles are not elevated.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'postgis') THEN
        RAISE EXCEPTION 'postgis extension is required before 006-native-geometry';
    END IF;
END;
$$;

CREATE FUNCTION atlas.valid_native_geometry(geom geometry) RETURNS boolean
LANGUAGE plpgsql IMMUTABLE STRICT
SET search_path = pg_catalog, public AS $$
DECLARE
    kind text;
    dumped record;
    i integer;
BEGIN
    IF ST_SRID(geom) <> 4326 OR ST_NDims(geom) <> 2 OR ST_Zmflag(geom) <> 0
        OR ST_IsEmpty(geom) OR NOT ST_IsValid(geom) THEN
        RETURN false;
    END IF;
    kind := GeometryType(geom);
    IF kind NOT IN (
        'POINT', 'LINESTRING', 'POLYGON',
        'MULTIPOINT', 'MULTILINESTRING', 'MULTIPOLYGON'
    ) THEN
        RETURN false;
    END IF;
    IF ST_XMin(geom) < -180 OR ST_XMax(geom) > 180
        OR ST_YMin(geom) < -90 OR ST_YMax(geom) > 90 THEN
        RETURN false;
    END IF;
    -- Keep the schema-5 placeholder ban: no vertex may be [0,0].
    FOR dumped IN SELECT (ST_DumpPoints(geom)).geom AS vertex LOOP
        IF ST_X(dumped.vertex) = 0 AND ST_Y(dumped.vertex) = 0 THEN
            RETURN false;
        END IF;
    END LOOP;
    -- Schema 5 also rejected antimeridian jumps and clockwise exteriors.
    IF EXISTS (
        SELECT 1
        FROM ST_DumpSegments(geom) AS seg
        WHERE abs(ST_X(ST_StartPoint(seg.geom)) - ST_X(ST_EndPoint(seg.geom))) > 180
           OR (
                ST_X(ST_StartPoint(seg.geom)) = ST_X(ST_EndPoint(seg.geom))
                AND ST_Y(ST_StartPoint(seg.geom)) = ST_Y(ST_EndPoint(seg.geom))
           )
    ) THEN
        RETURN false;
    END IF;
    IF kind IN ('POLYGON', 'MULTIPOLYGON') THEN
        IF ST_Area(geom) <= 0
            OR NOT ST_OrderingEquals(geom, ST_ForcePolygonCCW(geom)) THEN
            RETURN false;
        END IF;
        FOR dumped IN SELECT (ST_Dump(geom)).geom AS part LOOP
            FOR i IN 1..ST_NumInteriorRings(dumped.part) LOOP
                IF ST_Area(ST_MakePolygon(ST_InteriorRingN(dumped.part, i))) <= 0 THEN
                    RETURN false;
                END IF;
            END LOOP;
        END LOOP;
    END IF;
    RETURN true;
END;
$$;

ALTER TABLE atlas.location ADD COLUMN geom geometry(Geometry, 4326);

UPDATE atlas.location
SET geom = ST_SetSRID(ST_GeomFromGeoJSON(geometry::text), 4326)
WHERE geometry IS NOT NULL;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM atlas.location
        WHERE (geometry IS NULL) <> (geom IS NULL)
           OR (
                geometry IS NOT NULL AND (
                    geom IS NULL
                    OR NOT ST_IsValid(geom)
                    OR ST_SRID(geom) <> 4326
                    OR ST_NDims(geom) <> 2
                    OR GeometryType(geom) <> upper(geometry->>'type')
                    OR NOT ST_OrderingEquals(
                        geom,
                        ST_SetSRID(ST_GeomFromGeoJSON(geometry::text), 4326)
                    )
                    OR NOT atlas.valid_native_geometry(geom)
                )
           )
    ) THEN
        RAISE EXCEPTION 'native geometry conversion failed parity, SRID or validity';
    END IF;
END;
$$;

ALTER TABLE atlas.location DROP COLUMN geometry;
ALTER TABLE atlas.location RENAME COLUMN geom TO geometry;

ALTER TABLE atlas.location
    ADD CONSTRAINT location_geometry_native
        CHECK (geometry IS NULL OR atlas.valid_native_geometry(geometry)),
    ADD CONSTRAINT location_geometry_reason
        CHECK (geometry IS NOT NULL OR (reason IS NOT NULL AND btrim(reason) <> '')),
    ADD CONSTRAINT location_located_geometry
        CHECK (status <> 'located' OR geometry IS NOT NULL),
    ADD CONSTRAINT location_unknown_geometry
        CHECK (status NOT IN ('unknown', 'unlocated') OR geometry IS NULL),
    ADD CONSTRAINT location_accuracy_geometry
        CHECK (geometry IS NOT NULL OR accuracy_m IS NULL),
    ADD CONSTRAINT location_representative_point
        CHECK (
            role <> 'modern_representative'
            OR geometry IS NULL
            OR GeometryType(geometry) = 'POINT'
        );

CREATE INDEX location_geometry ON atlas.location USING gist (geometry)
    WHERE geometry IS NOT NULL;

DROP FUNCTION atlas.valid_geometry(jsonb);
DROP FUNCTION atlas.valid_path(jsonb, boolean, boolean);
DROP FUNCTION atlas.valid_position(jsonb);

--changeset sacra73:007-torres-native-storage splitStatements:false
-- Additive Torres Amat native storage. Existing WEBC rows keep their
-- raw USFM offsets. JSON projections may omit both offsets together.
ALTER TABLE scripture.native_unit
    ALTER COLUMN start_byte DROP NOT NULL,
    ALTER COLUMN end_byte DROP NOT NULL;
ALTER TABLE scripture.native_unit DROP CONSTRAINT native_unit_check;
ALTER TABLE scripture.native_unit
    ADD CONSTRAINT native_unit_offset_pair CHECK (
        (start_byte IS NULL AND end_byte IS NULL)
        OR (
            start_byte IS NOT NULL
            AND end_byte IS NOT NULL
            AND start_byte >= 0
            AND end_byte > start_byte
        )
    ),
    ADD CONSTRAINT native_unit_webc_offsets CHECK (
        edition_id <> 'webc'
        OR (start_byte IS NOT NULL AND end_byte IS NOT NULL)
    );

CREATE TABLE scripture.native_index_authorization (
    edition_id text NOT NULL,
    source_id text NOT NULL,
    source_version text NOT NULL,
    index_source_id text NOT NULL,
    index_source_version text NOT NULL,
    artifact_sha256 text NOT NULL CHECK (artifact_sha256 ~ '^[0-9a-f]{64}$'),
    schema_id text NOT NULL CHECK (schema_id <> ''),
    PRIMARY KEY (edition_id, source_id, source_version),
    FOREIGN KEY (edition_id, source_id, source_version)
        REFERENCES source.ingestion_authorization,
    FOREIGN KEY (index_source_id, index_source_version)
        REFERENCES source.revision
);

CREATE TABLE scripture.native_printed_book (
    edition_id text NOT NULL,
    source_id text NOT NULL,
    source_version text NOT NULL,
    native_book text NOT NULL,
    volume text NOT NULL CHECK (volume <> ''),
    printed_title jsonb NOT NULL CHECK (
        jsonb_typeof(printed_title) = 'array' AND printed_title <> '[]'::jsonb
    ),
    PRIMARY KEY (edition_id, source_id, source_version, native_book),
    FOREIGN KEY (edition_id, source_id, source_version, native_book)
        REFERENCES scripture.native_book
);

CREATE TABLE scripture.native_chapter_heading (
    edition_id text NOT NULL,
    source_id text NOT NULL,
    source_version text NOT NULL,
    native_book text NOT NULL,
    chapter_label text NOT NULL,
    heading text CHECK (heading IS NULL OR heading <> ''),
    argument text CHECK (argument IS NULL OR argument <> ''),
    first_locator text NOT NULL CHECK (first_locator <> ''),
    last_locator text NOT NULL CHECK (last_locator <> ''),
    PRIMARY KEY (edition_id, source_id, source_version, native_book, chapter_label),
    FOREIGN KEY (edition_id, source_id, source_version, native_book, chapter_label)
        REFERENCES scripture.native_chapter,
    FOREIGN KEY (edition_id, source_id, source_version, first_locator)
        REFERENCES scripture.native_unit,
    FOREIGN KEY (edition_id, source_id, source_version, last_locator)
        REFERENCES scripture.native_unit
);

CREATE TABLE scripture.native_chapter_part (
    edition_id text NOT NULL,
    source_id text NOT NULL,
    source_version text NOT NULL,
    native_book text NOT NULL,
    chapter_label text NOT NULL,
    position integer NOT NULL CHECK (position > 0),
    kind text NOT NULL CHECK (kind IN ('section', 'rubric', 'interior_heading')),
    label text CHECK (label IS NULL OR label <> ''),
    part_text text NOT NULL CHECK (part_text <> ''),
    anchor_locator text NOT NULL CHECK (anchor_locator <> ''),
    end_locator text CHECK (end_locator IS NULL OR end_locator <> ''),
    placement text NOT NULL CHECK (placement IN ('span', 'before', 'after')),
    PRIMARY KEY (
        edition_id, source_id, source_version, native_book, chapter_label, position
    ),
    FOREIGN KEY (edition_id, source_id, source_version, native_book, chapter_label)
        REFERENCES scripture.native_chapter,
    FOREIGN KEY (edition_id, source_id, source_version, anchor_locator)
        REFERENCES scripture.native_unit,
    FOREIGN KEY (edition_id, source_id, source_version, end_locator)
        REFERENCES scripture.native_unit,
    CHECK (
        (placement = 'span' AND end_locator IS NOT NULL)
        OR (placement <> 'span' AND end_locator IS NULL)
    )
);

CREATE TABLE scripture.native_book_paratext (
    edition_id text NOT NULL,
    source_id text NOT NULL,
    source_version text NOT NULL,
    native_book text NOT NULL,
    position integer NOT NULL CHECK (position > 0),
    kind text NOT NULL CHECK (kind IN ('advertencia', 'prologue', 'colophon')),
    heading jsonb NOT NULL CHECK (jsonb_typeof(heading) = 'array'),
    paragraphs jsonb NOT NULL CHECK (
        jsonb_typeof(paragraphs) = 'array' AND paragraphs <> '[]'::jsonb
    ),
    covers jsonb CHECK (covers IS NULL OR jsonb_typeof(covers) = 'array'),
    PRIMARY KEY (edition_id, source_id, source_version, native_book, position),
    FOREIGN KEY (edition_id, source_id, source_version, native_book)
        REFERENCES scripture.native_book
);

CREATE TABLE scripture.native_general_paratext (
    edition_id text NOT NULL,
    source_id text NOT NULL,
    source_version text NOT NULL,
    position integer NOT NULL CHECK (position > 0),
    paratext_id text NOT NULL CHECK (paratext_id <> ''),
    before_book text NOT NULL REFERENCES scripture.book,
    heading jsonb NOT NULL CHECK (
        jsonb_typeof(heading) = 'array' AND heading <> '[]'::jsonb
    ),
    paragraphs jsonb NOT NULL CHECK (
        jsonb_typeof(paragraphs) = 'array' AND paragraphs <> '[]'::jsonb
    ),
    PRIMARY KEY (edition_id, source_id, source_version, position),
    UNIQUE (edition_id, source_id, source_version, paratext_id),
    FOREIGN KEY (edition_id, source_id, source_version)
        REFERENCES source.ingestion_authorization
);

GRANT SELECT ON scripture.native_index_authorization TO s73_ingest;
GRANT SELECT, INSERT ON scripture.native_printed_book,
    scripture.native_chapter_heading, scripture.native_chapter_part,
    scripture.native_book_paratext, scripture.native_general_paratext
    TO s73_ingest;

--changeset sacra73:008-atlas-layers splitStatements:false
-- Persist the already approved character, event and place Atlas layers.
-- Historical changesets 001-007 stay unchanged. Reader grants stay unchanged.
ALTER TABLE atlas.place DROP CONSTRAINT place_kind_check;
ALTER TABLE atlas.place
    ADD CONSTRAINT place_kind_check CHECK (
        kind ~ '^[a-z][a-z_]*$'
        OR kind IN (
            'Ciudad', 'Aldea', 'Lugar de bautismo', 'Río', 'Lago',
            'Territorio', 'Región', 'Torrente', 'Monte'
        )
    );

ALTER TABLE atlas.location
    ADD COLUMN source_revision text
        CHECK (source_revision IS NULL OR btrim(source_revision) <> ''),
    ADD COLUMN retrieved_on date;

CREATE TABLE atlas.layer_authorization (
    layer text PRIMARY KEY CHECK (layer IN ('characters', 'events', 'places')),
    source_id text NOT NULL,
    source_version text NOT NULL,
    artifact_sha256 text NOT NULL CHECK (artifact_sha256 ~ '^[0-9a-f]{64}$'),
    approval_sha256 text NOT NULL CHECK (approval_sha256 ~ '^[0-9a-f]{64}$'),
    decision text NOT NULL CHECK (decision <> ''),
    schema_id text NOT NULL CHECK (schema_id <> ''),
    coverage text NOT NULL CHECK (coverage = 'partial'),
    FOREIGN KEY (source_id, source_version) REFERENCES source.revision
);

CREATE TABLE atlas.person (
    person_id text PRIMARY KEY CHECK (person_id ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
    name text NOT NULL CHECK (btrim(name) <> ''),
    source_id text NOT NULL,
    source_version text NOT NULL,
    position integer NOT NULL UNIQUE CHECK (position > 0),
    FOREIGN KEY (source_id, source_version) REFERENCES source.revision
);

CREATE TABLE atlas.person_alias (
    person_id text NOT NULL REFERENCES atlas.person,
    edition_id text NOT NULL CHECK (edition_id <> ''),
    alias text NOT NULL CHECK (btrim(alias) <> ''),
    PRIMARY KEY (person_id, edition_id, alias)
);

CREATE TABLE atlas.character_passage (
    person_id text NOT NULL REFERENCES atlas.person,
    position integer NOT NULL CHECK (position > 0),
    kind text NOT NULL CHECK (kind IN ('narrative', 'mention', 'retelling', 'quotation')),
    description text NOT NULL CHECK (btrim(description) <> ''),
    uncertainty text CHECK (uncertainty IS NULL OR btrim(uncertainty) <> ''),
    PRIMARY KEY (person_id, position)
);

CREATE TABLE atlas.character_range (
    person_id text NOT NULL,
    passage_position integer NOT NULL,
    edition_position smallint NOT NULL CHECK (edition_position IN (1, 2)),
    edition_id text NOT NULL,
    source_id text NOT NULL,
    source_version text NOT NULL,
    first_locator text NOT NULL CHECK (first_locator <> ''),
    last_locator text NOT NULL CHECK (last_locator <> ''),
    alias text CHECK (alias IS NULL OR btrim(alias) <> ''),
    PRIMARY KEY (person_id, passage_position, edition_position),
    FOREIGN KEY (person_id, passage_position)
        REFERENCES atlas.character_passage,
    FOREIGN KEY (edition_id, source_id, source_version, first_locator)
        REFERENCES scripture.native_unit,
    FOREIGN KEY (edition_id, source_id, source_version, last_locator)
        REFERENCES scripture.native_unit
);

CREATE TABLE atlas.event (
    event_id text PRIMARY KEY CHECK (event_id ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
    title text NOT NULL CHECK (btrim(title) <> ''),
    summary text NOT NULL CHECK (btrim(summary) <> ''),
    source_id text NOT NULL,
    source_version text NOT NULL,
    position integer NOT NULL UNIQUE CHECK (position > 0),
    FOREIGN KEY (source_id, source_version) REFERENCES source.revision
);

CREATE TABLE atlas.event_passage (
    event_id text NOT NULL REFERENCES atlas.event,
    position integer NOT NULL CHECK (position > 0),
    kind text NOT NULL CHECK (
        kind IN (
            'narrative', 'theology', 'comparison', 'retelling',
            'parallel', 'quotation'
        )
    ),
    description text NOT NULL CHECK (btrim(description) <> ''),
    PRIMARY KEY (event_id, position)
);

CREATE TABLE atlas.event_range (
    event_id text NOT NULL,
    passage_position integer NOT NULL,
    edition_position smallint NOT NULL CHECK (edition_position IN (1, 2)),
    edition_id text NOT NULL,
    source_id text NOT NULL,
    source_version text NOT NULL,
    first_locator text NOT NULL CHECK (first_locator <> ''),
    last_locator text NOT NULL CHECK (last_locator <> ''),
    PRIMARY KEY (event_id, passage_position, edition_position),
    FOREIGN KEY (event_id, passage_position) REFERENCES atlas.event_passage,
    FOREIGN KEY (edition_id, source_id, source_version, first_locator)
        REFERENCES scripture.native_unit,
    FOREIGN KEY (edition_id, source_id, source_version, last_locator)
        REFERENCES scripture.native_unit
);

CREATE TABLE atlas.event_role (
    event_id text NOT NULL,
    passage_position integer NOT NULL,
    position integer NOT NULL CHECK (position > 0),
    person_id text NOT NULL REFERENCES atlas.person,
    role text NOT NULL CHECK (btrim(role) <> ''),
    PRIMARY KEY (event_id, passage_position, position),
    FOREIGN KEY (event_id, passage_position) REFERENCES atlas.event_passage
);

-- Gospel links already stored can point at connection.link. A published Acts
-- link that is not yet loaded stays explicit deferred evidence, without a
-- fabricated connection row.
CREATE TABLE atlas.event_connection (
    event_id text NOT NULL,
    passage_position integer NOT NULL,
    link_id text NOT NULL CHECK (link_id <> ''),
    status text NOT NULL CHECK (status IN ('stored', 'deferred')),
    dataset_id text,
    revision integer,
    PRIMARY KEY (event_id, passage_position),
    FOREIGN KEY (event_id, passage_position) REFERENCES atlas.event_passage,
    FOREIGN KEY (dataset_id, revision, link_id) REFERENCES connection.link,
    CHECK (
        (status = 'stored' AND dataset_id IS NOT NULL AND revision IS NOT NULL)
        OR (status = 'deferred' AND dataset_id IS NULL AND revision IS NULL)
    )
);

CREATE TABLE atlas.place_profile (
    place_id text PRIMARY KEY REFERENCES atlas.place,
    summary text NOT NULL CHECK (btrim(summary) <> ''),
    status text NOT NULL CHECK (status IN ('located', 'uncertain', 'unknown', 'unlocated')),
    reason text CHECK (reason IS NULL OR btrim(reason) <> ''),
    source_id text NOT NULL,
    source_version text NOT NULL,
    position integer NOT NULL UNIQUE CHECK (position > 0),
    FOREIGN KEY (source_id, source_version) REFERENCES source.revision,
    CHECK (status = 'located' OR (reason IS NOT NULL AND btrim(reason) <> '')),
    CHECK (status <> 'located' OR reason IS NULL)
);

CREATE TABLE atlas.place_passage (
    place_id text NOT NULL REFERENCES atlas.place,
    position integer NOT NULL CHECK (position > 0),
    role text NOT NULL CHECK (btrim(role) <> ''),
    event_id text REFERENCES atlas.event,
    PRIMARY KEY (place_id, position)
);

CREATE TABLE atlas.place_range (
    place_id text NOT NULL,
    passage_position integer NOT NULL,
    edition_position smallint NOT NULL CHECK (edition_position IN (1, 2)),
    edition_id text NOT NULL,
    source_id text NOT NULL,
    source_version text NOT NULL,
    first_locator text NOT NULL CHECK (first_locator <> ''),
    last_locator text NOT NULL CHECK (last_locator <> ''),
    PRIMARY KEY (place_id, passage_position, edition_position),
    FOREIGN KEY (place_id, passage_position) REFERENCES atlas.place_passage,
    FOREIGN KEY (edition_id, source_id, source_version, first_locator)
        REFERENCES scripture.native_unit,
    FOREIGN KEY (edition_id, source_id, source_version, last_locator)
        REFERENCES scripture.native_unit
);

CREATE TABLE atlas.place_role (
    place_id text NOT NULL,
    passage_position integer NOT NULL,
    position integer NOT NULL CHECK (position > 0),
    person_id text NOT NULL REFERENCES atlas.person,
    role text NOT NULL CHECK (btrim(role) <> ''),
    PRIMARY KEY (place_id, passage_position, position),
    FOREIGN KEY (place_id, passage_position) REFERENCES atlas.place_passage
);

GRANT USAGE ON SCHEMA atlas TO s73_ingest;
GRANT USAGE ON SCHEMA public TO s73_ingest;
GRANT USAGE ON SCHEMA connection TO s73_ingest;
GRANT SELECT ON atlas.layer_authorization, connection.link TO s73_ingest;
GRANT SELECT, INSERT ON atlas.place, atlas.location, atlas.event_time,
    atlas.person, atlas.person_alias, atlas.character_passage, atlas.character_range,
    atlas.event, atlas.event_passage, atlas.event_range, atlas.event_role,
    atlas.event_connection, atlas.place_profile, atlas.place_passage,
    atlas.place_range, atlas.place_role
    TO s73_ingest;
