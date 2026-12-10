"""
Package:        Lib_PY/Canvas
Family:         Canvas
Description:    BEJSON 105 Canvas Templates and SVG Animation Studio Library Family.
Version:        1.1.0
Changelog:      1.1.0 (2026-11-22) add lib_bejson_Canvas_errors (630-649)
RELATIONAL_ID:  4a9c2817-3e4f-4d19-82a1-7e5b0c349d21
Author:         Elton Boehnen · boehnenelton2024@gmail.com · boehnenelton2024.pages.dev · github.com/boehnenelton
"""

from .lib_bejson_Canvas_errors import (
    E_CANVAS_CORE_VALIDATION_FAILED,
    E_CANVAS_INVALID_RECORDS_TYPE,
    E_CANVAS_INVALID_STAGE_DIMENSIONS,
    E_CANVAS_INVALID_OBJECT_BOUNDS,
    E_CANVAS_COLLISION_OVERLAP,
    E_CANVAS_INVALID_FRAME_SEQUENCE,
    E_CANVAS_TEMPLATE_NOT_FOUND,
    E_CANVAS_MFDB140_PACKAGE_INVALID,
    E_CANVAS_OBJECT_NOT_FOUND,
    E_CANVAS_BARRIER_OF_ENTRY_FAILED,
    ERROR_NAMES,
    CanvasValidationError,
)

from .lib_bejson_Canvas_canvas_schemas import (
    CANVAS_STUDIO_CONFIG_FIELDS,
    CANVAS_FRAME_SEQUENCE_FIELDS,
    build_field_map_105,
    create_canvas_config_105a,
    create_frame_sequence_105a,
    compute_frame_seek_points,
    validate_canvas_config,
    get_config_dict
)

from .lib_bejson_Canvas_canvas_templates import (
    CANVAS_TEMPLATE_CATALOG,
    resolve_template_root,
    list_canvas_templates,
    get_template_path,
    load_template,
    render_canvas_html,
    instantiate_stage_html
)

__all__ = [
    "E_CANVAS_CORE_VALIDATION_FAILED",
    "E_CANVAS_INVALID_RECORDS_TYPE",
    "E_CANVAS_INVALID_STAGE_DIMENSIONS",
    "E_CANVAS_INVALID_OBJECT_BOUNDS",
    "E_CANVAS_COLLISION_OVERLAP",
    "E_CANVAS_INVALID_FRAME_SEQUENCE",
    "E_CANVAS_TEMPLATE_NOT_FOUND",
    "E_CANVAS_MFDB140_PACKAGE_INVALID",
    "E_CANVAS_OBJECT_NOT_FOUND",
    "E_CANVAS_BARRIER_OF_ENTRY_FAILED",
    "ERROR_NAMES",
    "CanvasValidationError",
    "CANVAS_STUDIO_CONFIG_FIELDS",
    "CANVAS_FRAME_SEQUENCE_FIELDS",
    "build_field_map_105",
    "create_canvas_config_105a",
    "create_frame_sequence_105a",
    "compute_frame_seek_points",
    "validate_canvas_config",
    "get_config_dict",
    "CANVAS_TEMPLATE_CATALOG",
    "resolve_template_root",
    "list_canvas_templates",
    "get_template_path",
    "load_template",
    "render_canvas_html",
    "instantiate_stage_html"
]
