-- =============================================================================
-- Kothrud Community Library — the database this course is built around.
--
-- Load it with:
--   psql -U postgres -d library -f schema.sql
--   psql -U postgres -d library -f seed.sql
--
-- Every query in every lesson runs against this data, so your output should
-- match the lesson's exactly.
-- =============================================================================

DROP TABLE IF EXISTS loans, book_categories, categories, books, authors, members CASCADE;

CREATE TABLE members (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name         text        NOT NULL,
  email        text        UNIQUE,
  phone        text,
  pincode      text,
  joined       date        NOT NULL,
  membership   text        NOT NULL DEFAULT 'standard'
                           CHECK (membership IN ('standard', 'student', 'senior')),
  date_of_birth date
);

CREATE TABLE authors (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name         text        NOT NULL,
  born         int,
  died         int,
  language     text
);

CREATE TABLE books (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  title        text        NOT NULL,
  author_id    bigint      NOT NULL REFERENCES authors(id),
  published    date,
  isbn         text        UNIQUE,
  copies       int         NOT NULL DEFAULT 1 CHECK (copies >= 0),
  price_paise  int         CHECK (price_paise >= 0),
  shelf        text
);

CREATE TABLE categories (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name         text        NOT NULL UNIQUE
);

CREATE TABLE book_categories (
  book_id      bigint      NOT NULL REFERENCES books(id) ON DELETE CASCADE,
  category_id  bigint      NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
  PRIMARY KEY (book_id, category_id)
);

CREATE TABLE loans (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  book_id      bigint      NOT NULL REFERENCES books(id),
  member_id    bigint      NOT NULL REFERENCES members(id),
  borrowed_on  date        NOT NULL,
  due_on       date        NOT NULL,
  returned_on  date,
  fine_paise   int         CHECK (fine_paise >= 0),
  CHECK (due_on >= borrowed_on),
  CHECK (returned_on IS NULL OR returned_on >= borrowed_on)
);
