-- Who. A function keeps its identity when its lines move; new code gives it a new version.
CREATE TABLE route (
  id     INTEGER PRIMARY KEY,
  method TEXT NOT NULL CHECK (method <> ''),
  path   TEXT NOT NULL CHECK (path LIKE '/%'),             -- the template: /users/{id}
  UNIQUE (method, path)
) STRICT;

CREATE TABLE function (
  id       INTEGER PRIMARY KEY,
  file     TEXT NOT NULL CHECK (file <> ''),               -- from the project's folder
  qualname TEXT NOT NULL CHECK (qualname <> ''),
  nth      INTEGER NOT NULL DEFAULT 1 CHECK (nth >= 1),    -- the same name defined again in the file
  UNIQUE (file, qualname, nth)
) STRICT;

CREATE TABLE function_version (
  id            INTEGER PRIMARY KEY,
  function_id   INTEGER NOT NULL REFERENCES function(id) ON DELETE CASCADE,
  code_hash     TEXT NOT NULL CHECK (code_hash <> ''),
  is_current    INTEGER NOT NULL CHECK (is_current IN (0, 1)),
  first_seen_at INTEGER NOT NULL CHECK (first_seen_at > 0),
  UNIQUE (function_id, code_hash)
) STRICT;
CREATE UNIQUE INDEX function_version_current ON function_version(function_id) WHERE is_current = 1;

-- What happened. Old runs are deleted.
CREATE TABLE payload (                                     -- a text is stored once, however many runs share it
  id     INTEGER PRIMARY KEY,
  sha256 BLOB NOT NULL UNIQUE CHECK (length(sha256) = 32),
  body   TEXT NOT NULL
) STRICT;

CREATE TABLE run (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,          -- never reused: the page asks for what came after the last one it has
  route_id     INTEGER NOT NULL REFERENCES route(id) ON DELETE RESTRICT,
  source       TEXT NOT NULL CHECK (source IN ('dashboard', 'http')),
  path         TEXT NOT NULL,                              -- as called: /users/42
  started_at   INTEGER NOT NULL CHECK (started_at > 0),    -- microseconds, UTC
  duration_us  INTEGER NOT NULL CHECK (duration_us >= 0),
  status       INTEGER,                                    -- NULL: no answer was started
  stopped      INTEGER NOT NULL CHECK (stopped IN (0, 1)), -- before its end, by the page or by a client that left
  traced       INTEGER NOT NULL CHECK (traced IN (0, 1)),  -- 0: the functions were not followed (another tool holds Python's monitoring)
  input_id     INTEGER REFERENCES payload(id) ON DELETE RESTRICT,
  output_id    INTEGER REFERENCES payload(id) ON DELETE RESTRICT,
  input_label  TEXT,                                       -- one word for each: ChatRequest, JSON, File, Nothing (kind_of_data.py)
  output_label TEXT,
  output_type  TEXT,
  output_size  INTEGER NOT NULL DEFAULT 0 CHECK (output_size >= 0),
  dropped      INTEGER NOT NULL DEFAULT 0 CHECK (dropped >= 0)      -- calls over the recorder's limit
) STRICT;
CREATE INDEX run_by_route ON run(route_id, id);
CREATE INDEX run_input    ON run(input_id);
CREATE INDEX run_output   ON run(output_id);

CREATE TABLE call (
  run_id      INTEGER NOT NULL REFERENCES run(id) ON DELETE CASCADE,
  step        INTEGER NOT NULL CHECK (step >= 0),          -- in order of start
  parent_step INTEGER CHECK (parent_step < step),          -- NULL: called by the framework
  version_id  INTEGER NOT NULL REFERENCES function_version(id) ON DELETE RESTRICT,
  order_no    INTEGER NOT NULL CHECK (order_no >= 1),      -- the number shown; calls that overlap share it
  via_package TEXT,                                        -- the library it was called through
  via_name    TEXT,
  start_us    INTEGER NOT NULL CHECK (start_us >= 0),
  duration_us INTEGER CHECK (duration_us >= 0),            -- NULL: still running when the run ended
  items       INTEGER CHECK (items >= 0),                  -- given by a generator
  input_id    INTEGER NOT NULL REFERENCES payload(id) ON DELETE RESTRICT,      -- JSON [{name, value}]
  output_id   INTEGER REFERENCES payload(id) ON DELETE RESTRICT,
  error_no    INTEGER,                                     -- the exception it ended with
  detail_id   INTEGER REFERENCES payload(id) ON DELETE RESTRICT,      -- JSON: its line of call, the values after each statement, errors it handled, what its lines sent
  PRIMARY KEY (run_id, step),
  FOREIGN KEY (run_id, parent_step) REFERENCES call(run_id, step),      -- no CASCADE: a deep recursion could not be deleted
  FOREIGN KEY (run_id, error_no) REFERENCES error(run_id, no) DEFERRABLE INITIALLY DEFERRED,
  CHECK ((via_package IS NULL) = (via_name IS NULL)),
  CHECK (error_no IS NULL OR output_id IS NULL)
) STRICT, WITHOUT ROWID;
CREATE INDEX call_by_version ON call(version_id);
CREATE INDEX call_input      ON call(input_id);
CREATE INDEX call_output     ON call(output_id) WHERE output_id IS NOT NULL;
CREATE INDEX call_detail     ON call(detail_id) WHERE detail_id IS NOT NULL;

CREATE TABLE error (                                       -- one exception, however many functions it crossed
  run_id      INTEGER NOT NULL REFERENCES run(id) ON DELETE CASCADE,
  no          INTEGER NOT NULL CHECK (no >= 1),
  exception   TEXT NOT NULL CHECK (exception <> ''),
  code        INTEGER,                                     -- the HTTP status it carries
  message     TEXT NOT NULL,
  statement   TEXT NOT NULL,                               -- the code it came out of
  raised_step INTEGER,                                     -- NULL: outside the project's functions
  caught_step INTEGER,                                     -- NULL: no function of the project handled it
  escaped     INTEGER NOT NULL CHECK (escaped IN (0, 1)),  -- 1: it left the app
  line        INTEGER,                                     -- the line it came out of
  PRIMARY KEY (run_id, no),
  FOREIGN KEY (run_id, raised_step) REFERENCES call(run_id, step),
  FOREIGN KEY (run_id, caught_step) REFERENCES call(run_id, step),
  CHECK (NOT (escaped = 1 AND caught_step IS NOT NULL))
) STRICT, WITHOUT ROWID;

CREATE TABLE external_call (
  run_id      INTEGER NOT NULL,
  step        INTEGER NOT NULL,
  line_offset INTEGER NOT NULL CHECK (line_offset >= 0),   -- from the first line of the function
  host        TEXT NOT NULL CHECK (host <> ''),
  port        INTEGER NOT NULL CHECK (port BETWEEN 0 AND 65535),      -- 0: a unix socket
  times       INTEGER NOT NULL DEFAULT 1 CHECK (times >= 1),          -- how many times the line ran and sent something there
  PRIMARY KEY (run_id, step, line_offset, host, port),
  FOREIGN KEY (run_id, step) REFERENCES call(run_id, step) ON DELETE CASCADE
) STRICT, WITHOUT ROWID;

-- What is known. Stays when the runs go.
CREATE TABLE fact (
  id            INTEGER PRIMARY KEY,
  route_id      INTEGER REFERENCES route(id) ON DELETE CASCADE,      -- about a route, or
  function_id   INTEGER REFERENCES function(id) ON DELETE CASCADE,   -- about a function
  version_id    INTEGER REFERENCES function_version(id) ON DELETE SET NULL,      -- the last version that showed it
  kind          TEXT NOT NULL CHECK (kind IN ('input', 'output', 'refused', 'raised', 'caught', 'external', 'call')),
  place         TEXT NOT NULL DEFAULT '',                  -- input, output, refused: body.items[].price; raised, caught: the statement; external: the host
  type          TEXT NOT NULL DEFAULT '',                  -- input, output, refused: str; raised, caught: the exception; call: the library it went through
  number        INTEGER NOT NULL DEFAULT 0,                -- output of a route, raised, caught: the status; external: the port
  callee_id     INTEGER REFERENCES function(id) ON DELETE CASCADE,
  declared      INTEGER NOT NULL DEFAULT 0 CHECK (declared IN (0, 1)),      -- the code already says it (declared.py): not news
  run_count     INTEGER NOT NULL DEFAULT 1 CHECK (run_count >= 1),
  first_seen_at INTEGER NOT NULL CHECK (first_seen_at > 0),
  last_seen_at  INTEGER NOT NULL,
  first_run_id  INTEGER REFERENCES run(id) ON DELETE SET NULL,
  CHECK ((route_id IS NULL) <> (function_id IS NULL)),
  CHECK ((kind = 'call') = (callee_id IS NOT NULL)),
  CHECK (kind = 'call' OR place <> ''),
  CHECK (kind IN ('call', 'external') OR type <> ''),
  CHECK (last_seen_at >= first_seen_at)
) STRICT;
CREATE UNIQUE INDEX fact_once ON fact(ifnull(function_id, 0), ifnull(route_id, 0), kind, place, type, number, ifnull(callee_id, 0));
CREATE INDEX fact_by_route ON fact(route_id) WHERE route_id IS NOT NULL;
CREATE INDEX fact_new_in   ON fact(first_run_id);

CREATE TABLE route_fact (                                  -- what is known about functions, seen while serving a route
  route_id INTEGER NOT NULL REFERENCES route(id) ON DELETE CASCADE,
  fact_id  INTEGER NOT NULL REFERENCES fact(id) ON DELETE CASCADE,
  PRIMARY KEY (route_id, fact_id)
) STRICT, WITHOUT ROWID;
CREATE INDEX route_fact_by_fact ON route_fact(fact_id);

CREATE TABLE call_version (                                -- every version of the caller that made a call
  fact_id    INTEGER NOT NULL REFERENCES fact(id) ON DELETE CASCADE,
  version_id INTEGER NOT NULL REFERENCES function_version(id) ON DELETE CASCADE,
  PRIMARY KEY (fact_id, version_id)
) STRICT, WITHOUT ROWID;
