"""cli_ext (lib_bejson_cli_ext_*) library family for cli_bejson, cli_mfdb, and cli_behtml.

Core (`lib/bejson_core_bundle.py`) remains strictly polyglot and untouched.
All BEJSON I/O, locking, validation, and atomic persistence flow through
`lib_bejson_cli_ext_core` -> compiled Core bundle.
"""

from .lib_bejson_cli_ext_core import (  # noqa: F401
    CORE_BUNDLE_PATH,
    E_EXT_CORE_PARITY_FAILED,
    E_EXT_GRID_DRIFT,
    E_EXT_GRID_ERROR,
    E_EXT_INVALID_ARGUMENT,
    E_EXT_JOURNAL_ERROR,
    E_EXT_NOT_FOUND,
    E_EXT_STATE_ERROR,
    EXIT_ERROR,
    EXIT_OK,
    EXIT_USAGE,
    EXIT_VALIDATION,
    FORBIDDEN_CORE_CLI_SYMBOLS,
    REFERENCE_CORE_BUNDLE_SHA256,
    VERSION,
    ExtError,
    atomic_write_json_strict,
    atomic_write_sf_strict,
    bj,
    check_core_parity,
    clear_chamber,
    find_core_cli_symbol_pollution,
    load_chamber_state,
    remove_rollback_journal,
    restore_rollback_journal,
    save_chamber_state,
    select_chamber,
    sha256_file,
    strip_transient_keys,
    write_rollback_journal,
)
from .lib_bejson_cli_ext_grid import (  # noqa: F401
    GridAxisField,
    GridCore,
    grid_core,
    grid_core_validate_in_memory,
    grid_core_write,
)
from .cli_bejson_ext import (  # noqa: F401
    SortSpec,
    apply_sort_persist,
    parse_batch_payload,
    parse_sort_specs,
    parse_typed_value,
    parse_where_clause,
    plan_upsert_match,
    record_matches_where,
    row_matches_where,
    sort_records_in_memory,
    sort_rows_in_memory,
)

__version__ = "1.0.0"
